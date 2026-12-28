#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DokuZen Pro - Redaction Detector
====================================
Erkennt sensible Daten für Schwärzung.
"""

import os
import re
import tempfile
import unicodedata
from typing import Dict, Iterator, List, Optional, Set, Tuple
from dataclasses import dataclass
from pathlib import Path
from enum import Enum

from utils.logger import LoggerMixin, get_logger

_logger = get_logger(__name__)

try:
    from rapidfuzz import fuzz, process
    RAPIDFUZZ_AVAILABLE = True
except ImportError:
    RAPIDFUZZ_AVAILABLE = False


class SensitiveType(Enum):
    """Typen sensibler Daten."""
    NAME = "name"
    EMAIL = "email"
    PHONE = "phone"
    IBAN = "iban"
    DATE = "date"
    ADDRESS = "address"
    CUSTOM = "custom"


@dataclass
class Match:
    """Ein gefundener Treffer."""
    text: str
    start: int
    end: int
    type: SensitiveType
    confidence: float
    page: int = 0
    rects: Optional[List[Tuple[float, float, float, float]]] = None


# Mailadressen werden vom @ aus nach beiden Seiten gelesen, damit ein Zeilenumbruch darin möglich
# ist und lange Texte ohne Adresse nichts kosten.
_UMBRUCH = r"[\u00AD\u2010]?[ \t]*\r?\n[ \t]*"
_UMBRUCH_NACH = re.compile(_UMBRUCH)
_UMBRUCH_VOR = re.compile(_UMBRUCH + r"\Z")
_BUCHSTABEN = "A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F"
_VOR_DEM_AT = re.compile(rf"[{_BUCHSTABEN}0-9._%+-]")
_DOMAINTEIL = re.compile(rf"[{_BUCHSTABEN}0-9.-]*")
_DOMAIN = re.compile(rf"[{_BUCHSTABEN}0-9][{_BUCHSTABEN}0-9.-]*\.[{_BUCHSTABEN}]{{2,}}")
_WEITERE_ADRESSE = re.compile(rf"[{_BUCHSTABEN}0-9._%+-]*@")
_MIT_ENDUNG = re.compile(rf"[{_BUCHSTABEN}0-9-]\.[{_BUCHSTABEN}]{{2,}}")
# Bricht eine dieser Endungen um, gehört der Rest zur Adresse („co“ + „m“).
_TRENNBARE_ENDUNGEN = {"com", "net", "org", "info", "biz", "online", "shop", "email", "berlin", "bayern", "hamburg"}
# Nach diesen Endungen ist ein Punkt am Zeilenende das Satzende.
_ENDUNGEN = _TRENNBARE_ENDUNGEN | {"de", "at", "ch", "eu", "li", "lu", "fr", "it", "nl", "be", "uk", "us", "io", "test"}

# Ebenso nach jeder Endung aus zwei Buchstaben (Länder) und nach diesen.
_NEUE_ENDUNGEN = {"app", "dev", "cloud", "digital", "tech", "store", "care", "team", "koeln", "jetzt", "xyz"}
_NACH_CO = {"uk", "jp", "nz", "za", "kr", "il", "at", "in"}  # .co.uk, .ac.at
_NACH_COM = {"au", "br", "tr", "mx", "cn", "sg", "ar", "pl", "ua"}  # .com.au, .net.br
# Diese setzen die Domain nach einem Punkt nur fort, wenn sie allein stehen; „in Berlin“ beginnt einen Satz.
_AUCH_WOERTER = {"in", "info", "online", "shop", "email", "berlin", "bayern", "hamburg"}
_PFAD_ODER_PORT = re.compile(r"/|:\d")
_STEHT_ALLEIN = re.compile(r"[ \t]*(?:[\r\n,;)>\]]|\Z)")


def _mail_spans(text: str) -> Iterator[Tuple[int, int]]:
    """Anfang und Ende jeder Mailadresse, auch wenn sie über das Zeilenende geht."""
    bis = 0
    for at in re.finditer("@", text):
        start, ende = _local_start(text, at.start(), bis), _domain_end(text, at.end())
        if start is not None and ende is not None:
            yield start, ende
            bis = ende


def _word_before(text: str, ende: int, bis: int) -> Tuple[int, Optional[int]]:
    """Beginn der Adresszeichen vor ``ende`` und das erste Zeichen, mit dem eine Adresse anfangen kann."""
    start = ende
    while start > bis and _VOR_DEM_AT.match(text[start - 1]):
        start -= 1
    return start, next((i for i in range(start, ende) if text[i] not in ".%+-"), None)


def _local_start(text: str, at: int, bis: int) -> Optional[int]:
    umbruch = _UMBRUCH_VOR.search(text, max(bis, at - 200), at)
    start, anfang = _word_before(text, umbruch.start() if umbruch else at, bis)
    umbruch = _UMBRUCH_VOR.search(text, max(bis, start - 200), start)
    if anfang is None or umbruch is None:
        return anfang
    ende = umbruch.start()
    vorher, erstes = _word_before(text, ende, bis)
    if erstes is None:
        return anfang
    if (text[ende] in "\u00AD\u2010" or text[ende - 1] in "_+-" or text[start] in "._%+"
            or (text[ende - 1] == "." and _starts_address(text, vorher, erstes))):
        return erstes
    return anfang


def _starts_address(text: str, vorher: int, erstes: int) -> bool:
    """Ob „max.“ am Zeilenende eine Adresse beginnt und kein Satz endet, wie bei „Kontakt.“."""
    zeile = text[max(0, vorher - 200):vorher].rpartition("\n")[2].rstrip(" \t")
    if zeile and zeile[-1] in ":<([|":
        return True
    return (not zeile or zeile[-1] in ",;") and not text[erstes].isupper()


def _domain_end(text: str, pos: int) -> Optional[int]:
    in_klammern = "<" in text[max(0, pos - 200):pos].rpartition(">")[2]
    if umbruch := _UMBRUCH_NACH.match(text, pos):
        pos = umbruch.end()
    ende = _DOMAINTEIL.match(text, pos).end()
    domain, stellen = text[pos:ende], list(range(pos, ende))
    for _ in range(3):
        umbruch = _UMBRUCH_NACH.match(text, ende)
        if umbruch is None or _WEITERE_ADRESSE.match(text, umbruch.end()):
            break
        pos, ende = umbruch.end(), _DOMAINTEIL.match(text, umbruch.end()).end()
        teil = text[pos:ende]
        if domain.endswith(".") and _MIT_ENDUNG.search(domain) and _MIT_ENDUNG.search(teil) and _PFAD_ODER_PORT.match(text, ende):
            break  # darunter steht eine Webadresse
        if not (umbruch[0][0] in "\u00AD\u2010" or (in_klammern and teil and text[ende:ende + 1] == ">")
                or _continues(domain, teil, _STEHT_ALLEIN.match(text, ende) is not None)):
            break
        domain += text[pos:ende]
        stellen += range(pos, ende)
    fund = _DOMAIN.match(domain)
    return stellen[fund.end() - 1] + 1 if fund else None


def _continues(domain: str, teil: str, allein: bool) -> bool:
    """Ob ``teil`` am Anfang der nächsten Zeile die Domain fortsetzt; ``allein``: danach folgt kein Wort."""
    if not domain or not teil:
        return False
    klein, mit_endung = not teil[0].isupper(), bool(_MIT_ENDUNG.search(teil))
    *vorn, endung = domain.rstrip(".-").lower().split(".")
    fertig = bool(vorn) and len(endung) > 1
    if domain[-1] == ".":
        wort = teil.rstrip(".")
        passt = wort not in _AUCH_WOERTER or allein
        if fertig and (len(endung) == 2 or endung in _ENDUNGEN | _NEUE_ENDUNGEN):
            return ((endung in {"co", "ac"} and wort in _NACH_CO and passt)
                    or (endung in {"com", "net", "org"} and wort in _NACH_COM and allein))
        if fertig:  # sonst ist es der Punkt am Satzende
            return klein and not teil.startswith("www.") and (mit_endung or (wort in _ENDUNGEN and passt))
        return klein or mit_endung or teil.isupper()
    if domain[-1] == "-":
        return klein or mit_endung
    if teil[0] == ".":
        return teil[1:2].isalnum()
    if not vorn:
        return mit_endung
    return klein and (not fertig or endung + teil.rstrip(".") in _TRENNBARE_ENDUNGEN - {endung})


def _composed(text: str) -> Tuple[str, List[int]]:
    """Text mit zusammengesetzten Umlauten und je Zeichen die Stelle im ursprünglichen Text."""
    zeichen, stellen, start = [], [], 0
    while start < len(text):
        ende = start + 1
        while ende < len(text) and unicodedata.combining(text[ende]):
            ende += 1
        teil = unicodedata.normalize("NFC", text[start:ende])
        zeichen.append(teil)
        stellen += [start] * len(teil)
        start = ende
    return "".join(zeichen), [*stellen, len(text)]


def _term(word: str) -> str:
    return unicodedata.normalize("NFC", word.strip()).lower()


class RedactionDetector(LoggerMixin):
    """
    Erkennt sensible Daten in Text.
    
    Features:
    - Regex-basierte Erkennung (Email, Telefon, IBAN, etc.)
    - Blacklist-Wörter (exakt und fuzzy)
    - Whitelist (Ausnahmen)
    - Konfigurierbare Schwellwerte
    """
    
    # Regex-Patterns für deutsche Formate
    PATTERNS = {
        # Bugsweep 28 BUG-4 (PII-Leak): fuehrendes \b matcht VOR '+' nach Whitespace nie (non-word ->
        # non-word = keine Boundary) -> '+49'-Nummern wurden nie erkannt/geschwaerzt. (?<!\d) erfasst
        # zusaetzlich '+49' UND lockert die Boundary der 0/0049-Varianten (matcht jetzt auch z.B.
        # "abc0170...") -> mehr Treffer, für Redaction die sichere Richtung (eher mehr schwaerzen).
        SensitiveType.PHONE: r'(?<!\d)(?:\+49|0049|0)[\s\-/()]{0,2}(?:\d[\s\-/()]{0,2}){9,14}\b',
        SensitiveType.IBAN: r'\b[A-Z]{2}\d{2}[\s]?(?:\d{4}[\s]?){4}\d{2}\b',
        SensitiveType.DATE: r'\b\d{1,2}[.\-/]\d{1,2}[.\-/](?:\d{2}|\d{4})\b',
    }
    
    def __init__(self, fuzzy_threshold: int = 80):
        """
        Initialisiert den Detector.
        
        Args:
            fuzzy_threshold: Schwellwert für Fuzzy-Matching (0-100)
        """
        self._blacklist: Set[str] = set()
        self._whitelist: Set[str] = set()
        self._fuzzy_threshold = fuzzy_threshold
        self._compiled_patterns: Dict[SensitiveType, re.Pattern] = {}
        
        # Patterns kompilieren
        for type_, pattern in self.PATTERNS.items():
            self._compiled_patterns[type_] = re.compile(pattern, re.IGNORECASE)
        
        if not RAPIDFUZZ_AVAILABLE:
            self.logger.warning("rapidfuzz nicht installiert - Fuzzy-Matching deaktiviert")
    
    def load_blacklist(self, path: str) -> int:
        """
        Lädt Blacklist aus Datei.
        
        Args:
            path: Pfad zur Textdatei (ein Wort pro Zeile)
            
        Returns:
            Anzahl geladener Wörter
        """
        try:
            with open(path, "r", encoding="utf-8") as f:
                words = {_term(line) for line in f if line.strip()}
            self._blacklist.update(words)
            self.logger.info(f"Blacklist geladen: {len(words)} Wörter aus {path}")
            return len(words)
        except Exception as e:
            self.logger.error(f"Fehler beim Laden der Blacklist: {e}")
            return 0
    
    def load_whitelist(self, path: str) -> int:
        """Lädt Whitelist aus Datei."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                words = {_term(line) for line in f if line.strip()}
            self._whitelist.update(words)
            self.logger.info(f"Whitelist geladen: {len(words)} Wörter")
            return len(words)
        except Exception as e:
            self.logger.error(f"Fehler beim Laden der Whitelist: {e}")
            return 0
    
    def add_to_blacklist(self, words: List[str]):
        """Fügt Wörter zur Blacklist hinzu."""
        self._blacklist.update(map(_term, words))
    
    def add_to_whitelist(self, words: List[str]):
        """Fügt Wörter zur Whitelist hinzu."""
        self._whitelist.update(map(_term, words))
    
    def clear_blacklist(self):
        """Leert die Blacklist."""
        self._blacklist.clear()
    
    def clear_whitelist(self):
        """Leert die Whitelist."""
        self._whitelist.clear()
    
    def detect(self, text: str, page: int = 0,
               use_patterns: bool = True,
               use_blacklist: bool = True,
               use_fuzzy: bool = True,
               char_rects: Optional[List[Optional[Tuple[float, float, float, float]]]] = None) -> List[Match]:
        """
        Erkennt sensible Daten im Text.
        
        Args:
            text: Zu analysierender Text
            page: Seitennummer (für Referenz)
            use_patterns: Regex-Patterns verwenden
            use_blacklist: Blacklist-Wörter suchen
            use_fuzzy: Fuzzy-Matching für Blacklist
            char_rects: Optionale Liste von Bounding-Boxes pro Zeichen (len == len(text))
            
        Returns:
            Liste von Match-Objekten
        """
        matches: List[Match] = []
        original, stellen = text, None
        if not unicodedata.is_normalized("NFC", text):
            # „ü“ kann als „u“ mit eigenem Trema im Text stehen und wäre sonst ein anderes Wort.
            text, stellen = _composed(text)
        
        if use_patterns:
            matches.extend(self._detect_patterns(text, page))
        
        if use_blacklist and self._blacklist:
            # Die unscharfe Suche vergleicht nur Einzelwörter ab drei Zeichen. Mehrteilige
            # und kurze Begriffe findet nur die genaue Suche, deshalb läuft sie immer mit.
            matches.extend(self._detect_exact(text, page))
            if use_fuzzy and RAPIDFUZZ_AVAILABLE:
                matches.extend(self._detect_fuzzy(text, page))
        
        # Whitelist-Filterung
        matches = self._filter_whitelist(matches)
        
        # Duplikate entfernen (basierend auf Position)
        matches = self._deduplicate(matches)
        
        if stellen is not None:
            for m in matches:
                while m.end < len(text) and stellen[m.end] == stellen[m.end - 1]:
                    m.end += 1
                m.start, m.end = stellen[m.start], stellen[m.end]
                m.text = original[m.start:m.end]
            text = original

        # Falls char_rects übergeben wurden, präzise Rechtecke für jeden Match berechnen
        if char_rects and len(char_rects) == len(text):
            for m in matches:
                if 0 <= m.start < m.end <= len(char_rects):
                    matched_bboxes = [r for r in char_rects[m.start:m.end] if r is not None]
                    m.rects = char_bboxes_to_rects(matched_bboxes)

        return sorted(matches, key=lambda m: (m.page, m.start))
    
    def _detect_patterns(self, text: str, page: int) -> List[Match]:
        """Erkennt Patterns via Regex."""
        matches = []
        
        spans = [(SensitiveType.EMAIL, *span) for span in _mail_spans(text)]
        for type_, pattern in self._compiled_patterns.items():
            spans += [(type_, *m.span()) for m in pattern.finditer(text)]
        for type_, start, end in spans:
            matches.append(Match(
                text=text[start:end],
                start=start,
                end=end,
                type=type_,
                confidence=100.0,
                page=page
            ))

        return matches
    
    def _detect_exact(self, text: str, page: int) -> List[Match]:
        """Sucht exakte Blacklist-Treffer."""
        matches = []

        for word in self._blacklist:
            # Ganze Wörter; Leerzeichen im Begriff passen auch auf Zeilenumbrüche.
            muster = r"\s+".join(re.escape(teil) for teil in word.split())
            if not muster:
                continue
            for m in re.finditer(rf"(?<!\w){muster}(?!\w)", text, re.IGNORECASE):
                matches.append(Match(
                    text=m.group(),
                    start=m.start(),
                    end=m.end(),
                    type=SensitiveType.CUSTOM,
                    confidence=100.0,
                    page=page
                ))

        return matches

    def _detect_fuzzy(self, text: str, page: int) -> List[Match]:
        """Fuzzy-Matching für Blacklist.

        Hinweis: Fuzzy-Matching kann bei niedrigem Schwellwert falsche Treffer
        liefern. Für sicherheitskritische Anwendungen exaktes Matching bevorzugen
        (use_fuzzy=False in detect()).
        """
        matches = []

        # Text in Woerter mit ihren Positionen aufteilen
        for m in re.finditer(r'\b\w+\b', text):
            word = m.group()
            if len(word) < 3:  # Zu kurze Woerter ignorieren
                continue

            # Bestes Match in Blacklist suchen
            result = process.extractOne(
                word.lower(),
                self._blacklist,
                scorer=fuzz.ratio,
                score_cutoff=self._fuzzy_threshold
            )

            if result:
                match_word, score, _ = result
                # Position direkt aus dem Regex-Match verwenden (korrekt auch
                # bei mehrfach vorkommenden Woertern)
                pos = m.start()
                matches.append(Match(
                    text=text[pos:pos + len(word)],
                    start=pos,
                    end=pos + len(word),
                    type=SensitiveType.CUSTOM,
                    confidence=score,
                    page=page
                ))

        return matches
    
    def _filter_whitelist(self, matches: List[Match]) -> List[Match]:
        """Filtert Whitelist-Einträge heraus."""
        if not self._whitelist:
            return matches
        
        return [
            m for m in matches
            if self._as_term(m) not in self._whitelist
        ]
    
    @staticmethod
    def _as_term(match: Match) -> str:
        """Treffer ohne Zeilenumbruch, wie er in einer Wortliste steht."""
        if match.type == SensitiveType.EMAIL:
            return re.sub(_UMBRUCH, "", match.text).lower()
        return " ".join(match.text.split()).lower()

    def _deduplicate(self, matches: List[Match]) -> List[Match]:
        """Entfernt Treffer, die vollständig in einem anderen liegen.

        Überlappende Treffer bleiben beide erhalten, sonst bliebe ein Rest ungeschwärzt.
        Verschiedene Typen bleiben beide: Wird der umgebende Typ abgewählt, zählt der innere noch.
        """
        result: List[Match] = []
        cover: Optional[Match] = None
        for match in sorted(matches, key=lambda m: (m.page, m.start, -m.end)):
            contained = cover is not None and match.page == cover.page and match.end <= cover.end
            if contained and match.type == cover.type:
                continue
            result.append(match)
            if not contained:
                cover = match
        return result


class RedactionApplier(LoggerMixin):
    """Wendet Schwärzungen auf PDFs an."""
    
    def __init__(self):
        # P0-Fix (Review 2026-07-23): Statistik der letzten redact_pdf()-Ausführung.
        # search_for() findet Treffer mit internen Leerzeichen/Zeilenumbruechen
        # (z.B. IBAN "DE89 3704 ...") oft NICHT -> ohne diese Statistik meldete
        # redact_pdf() unveraendert "True", obwohl einzelne Treffer NICHT
        # geschwaerzt wurden (stiller PII-Leak). Aufrufer koennen über
        # last_redaction_stats["missed"] prüfen, ob wirklich alle Treffer
        # geschwaerzt wurden, bevor sie Erfolg melden.
        self.last_redaction_stats: Dict[str, int] = {"total": 0, "redacted": 0, "missed": 0}
        self.last_error = ""  # Grund, falls redact_pdf() False liefert
        try:
            import fitz
            self._fitz = fitz
            self._available = True
        except ImportError:
            self._available = False
            self.logger.warning("PyMuPDF nicht verfügbar")

    def redact_pdf(self, input_path: str, output_path: str,
                   matches: List[Match],
                   redaction_color: Tuple[int, int, int] = (0, 0, 0)) -> bool:
        """
        Schwaerzt Textstellen in einer PDF.

        Args:
            input_path: Eingabe-PDF
            output_path: Ausgabe-PDF
            matches: Zu schwaerzende Stellen
            redaction_color: Farbe (R, G, B)

        Returns:
            True bei Erfolg (Datei wurde geschrieben). Prüft NICHT allein,
            ob wirklich jeder Treffer geschwaerzt wurde - dafuer nach dem
            Aufruf `last_redaction_stats["missed"]` auswerten.
        """
        self.last_redaction_stats = {"total": len(matches), "redacted": 0, "missed": 0}
        self.last_error = ""

        if not self._available:
            self.last_error = "PyMuPDF ist nicht verfügbar."
            return False

        doc = None
        temp_file = None
        try:
            doc = open_for_redaction(input_path)

            # Matches nach Seite gruppieren
            by_page: Dict[int, List[Match]] = {}
            for m in matches:
                by_page.setdefault(m.page, []).append(m)

            missed_examples: List[str] = []

            # Pro Seite schwaerzen
            for page_num, page_matches in by_page.items():
                if page_num < 1 or page_num > doc.page_count:
                    self.last_redaction_stats["missed"] += len(page_matches)
                    continue

                page = doc[page_num - 1]

                for match in page_matches:
                    # Präzise vorberechnete Rects verwenden oder per Textsuche neu lokalisieren
                    rects = match.rects
                    if not rects:
                        rects = page.search_for(match.text)

                    if rects:
                        self.last_redaction_stats["redacted"] += 1
                        for rect in rects:
                            page.add_redact_annot(rect, fill=redaction_color)
                    else:
                        # Treffer wurde NICHT im PDF lokalisiert (z.B. Text mit
                        # internen Leerzeichen/Zeilenumbruch) -> bleibt UNGESCHWAERZT.
                        self.last_redaction_stats["missed"] += 1
                        if len(missed_examples) < 5:
                            missed_examples.append(f"S.{page_num}:{match.text!r}")

                # Redactions anwenden
                page.apply_redactions()

            _remove_hidden_content(doc)

            # Erst vollständig in eine Nebendatei schreiben, dann austauschen. garbage und clean
            # entfernen die alten Seiteninhalte, die sonst als lose Objekte lesbar blieben.
            dst = Path(output_path).resolve()
            dst.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dst.parent, prefix="dokuzen_redact_", suffix=".tmp", delete=False) as tmp:
                temp_file = Path(tmp.name)
            doc.save(str(temp_file), garbage=4, deflate=True, clean=True)
            doc.close()
            doc = None
            os.replace(temp_file, dst)
            temp_file = None

            if self.last_redaction_stats["missed"]:
                self.logger.warning(
                    "PDF geschwaerzt, aber %d von %d Treffern wurden NICHT im "
                    "PDF gefunden und bleiben UNGESCHWAERZT: %s",
                    self.last_redaction_stats["missed"],
                    self.last_redaction_stats["total"],
                    ", ".join(missed_examples),
                )
            self.logger.info(f"PDF geschwaerzt: {output_path}")
            return True

        except Exception as e:
            self.last_error = str(e)
            self.logger.error(f"Schwaerzungsfehler: {e}")
            return False
        finally:
            if doc is not None:
                doc.close()
            if temp_file is not None:
                temp_file.unlink(missing_ok=True)


# === Hilfsfunktionen ===

def open_for_redaction(path: str):
    """Öffnet eine PDF so, dass alles Sichtbare normaler Seiteninhalt ist.

    Formularfelder und Kommentare tragen ihren Text zusätzlich in eigenen Objekten. Eine
    Schwärzung würde sie nur überdecken. Ausgeblendete Ebenen werden bis zum Speichern
    eingeblendet, sonst bliebe ihr Text unerkannt. Erkennung und Schwärzung nutzen denselben Zustand.
    """
    import fitz

    doc = fitz.open(path)
    try:
        _keep_annotation_layers(doc)
        doc.bake()
        art, ebenen = doc.xref_get_key(doc.pdf_catalog(), "OCProperties")
        # Übernommene Seiten können Ebenen mitbringen, die in keiner Ebenenverwaltung stehen.
        ebenen = _clear_layer_texts(doc, ebenen)
        if art != "null":
            doc.xref_set_key(doc.pdf_catalog(), "OCProperties", "null")
            # Neu öffnen, weil MuPDF den Ebenenzustand beim Öffnen festhält. Die Objektnummern bleiben gleich.
            daten = doc.tobytes()
            doc.close()
            doc = fitz.open("pdf", daten)
            doc.dokuzen_ebenen = ebenen
    except Exception:
        doc.close()
        raise
    return doc


def has_unlinked_text(path: str) -> bool:
    """Prüft, ob Seitentext in Objekten steht, die zu keiner Seite mehr gehören.

    So bleibt geschwärzter Text aus Versionen vor 1.0.2 lesbar, ohne dass ihn ein Programm
    anzeigt oder die Suche ihn findet. Beim Schwärzen entfällt er aus der neuen Datei.
    """
    import fitz

    with fitz.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass:
            return False
        offen, verknuepft = [doc.pdf_trailer(compressed=True)], set()
        while offen:
            # ohne Zeichenketten, denn auch ein Titel kann „12 0 R“ lauten
            for xref in map(int, re.findall(r"(\d+) \d+ R\b", _EBENENTEXT.sub("", offen.pop()))):
                if xref not in verknuepft and 0 < xref < doc.xref_length():
                    verknuepft.add(xref)
                    offen.append(doc.xref_object(xref, compressed=True))
        return any(
            _ZEIGT_TEXT.search(_without_comments(doc.xref_stream(xref) or b""))
            for xref in range(1, doc.xref_length())
            if xref not in verknuepft and doc.xref_is_stream(xref)
        )


def _without_comments(inhalt: bytes) -> bytes:
    """Datenstrom ohne Kommentare; ein % in einer Zeichenkette, auch in einer verschachtelten, bleibt."""
    teile, start, pos, tiefe = [], 0, 0, 0
    while fund := _KLAMMER_ODER_PROZENT.search(inhalt, pos):
        pos, zeichen = fund.end(), fund[0]
        if zeichen == b"%" and not tiefe:
            teile.append(inhalt[start:fund.start()])
            start = pos = _ZEILENENDE.search(inhalt, pos).start()
        elif zeichen in b"()":
            tiefe = max(0, tiefe + (1 if zeichen == b"(" else -1))
    return b" ".join([*teile, inhalt[start:]])


_KLAMMER_ODER_PROZENT = re.compile(rb"\\.|[()%]", re.DOTALL)
_ZEILENENDE = re.compile(rb"[\r\n]|\Z")
_ZEIGT_TEXT = re.compile(rb"[)\]>]\s*(?:T[jJ]\b|['\"](?=\s|$))")


def _keep_annotation_layers(doc) -> None:
    """Überträgt die Ebene von Kommentaren und Formularfeldern auf deren Darstellung.

    bake() übernimmt nur die Darstellung. Ohne diesen Schritt würde Ausgeblendetes sichtbar.
    """
    for page in doc:
        for xref, *_ in page.annot_xrefs():
            art, ebene = doc.xref_get_key(xref, "OC")
            if art == "null":
                continue
            art, bild = doc.xref_get_key(xref, "AP/N")
            if art == "xref" and not doc.xref_is_stream(int(bild.split()[0])):
                art, bild = "dict", doc.xref_object(int(bild.split()[0]), compressed=True)
            if art == "dict":  # je Zustand eine Darstellung, etwa bei Ankreuzfeldern
                zustand = doc.xref_get_key(xref, "AS")[1]
                bild = next((wert for name, wert in _entries(bild) if name == _decoded(zustand)), "")
            if not re.fullmatch(r"\d+ \d+ R", bild.strip()):
                continue
            # Eine Hülle um die Darstellung trägt die Ebene des Kommentars. So bleibt deren eigene Ebene
            # erhalten, und sichtbare Kommentare mit derselben Darstellung ändern sich nicht.
            innen, huelle = doc.get_new_xref(), doc.get_new_xref()
            alt = int(bild.split()[0])
            form = [e for e in _entries(doc.xref_object(alt, compressed=True)) if e[0] in _FORM]
            _replace_object(doc, innen, [e for e in form if e[0] != "Matrix"], doc.xref_stream_raw(alt))
            _replace_object(doc, huelle, [
                ("Type", "/XObject"), ("Subtype", "/Form"), *(e for e in form if e[0] in {"BBox", "Matrix"}),
                ("Resources", f"<</XObject<</Inhalt {innen} 0 R>>>>"), ("OC", ebene)], b"/Inhalt Do")
            doc.xref_set_key(xref, "AP", f"<</N {huelle} 0 R>>")


# Ersatztexte für Vorlesehilfen stehen in Objekten (/Alt, /ActualText) und in Markierungen
# direkt im Seiteninhalt. /OC bleibt, sonst würden ausgeblendete Ebenen sichtbar.
_TEXT = r"\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>"
# (?<!<): eine leere Angabe <<>> ist kein Text
_EBENENTEXT = re.compile(r"\((?:\\.|[^\\()])*\)|(?<!<)<[0-9A-Fa-f\s]*>", re.DOTALL)
_ERSATZTEXT = re.compile(rf"/(?:ActualText|Alt)\s*(?:{_TEXT}|\d+ \d+ R)", re.DOTALL)
_NAME = r"[^\s<>()\[\]{}/%]+"
_ANGABEN = rf"<<(?:{_TEXT}|[^()<>])*>>"
for _ in range(4):  # verschachtelte Angaben, tiefer als in echten Dateien üblich
    _ANGABEN = rf"<<(?:{_TEXT}|{_ANGABEN}|[^()<>])*>>"
_MARKIERUNG = re.compile(rf"(/(?!OC\b){_NAME})\s*(?:{_ANGABEN}|/{_NAME})\s*(BDC|DP)\b".encode(), re.DOTALL)

# Alles, was zur Darstellung nötig ist. Andere Einträge können Angaben enthalten und entfallen.
_KATALOG = {"Type", "Version", "Extensions", "Pages", "OCProperties", "Lang", "PageLayout", "PageMode",
            "ViewerPreferences", "OutputIntents"}
_SEITE = {"Type", "Parent", "Resources", "Contents", "Group", "Rotate", "UserUnit",
          "MediaBox", "CropBox", "BleedBox", "TrimBox", "ArtBox"}
_SEITENBAUM = {"Type", "Parent", "Kids", "Count", "Resources", "MediaBox", "CropBox", "Rotate"}
_FORM = {"Type", "Subtype", "FormType", "BBox", "Matrix", "Resources", "Group", "OC",
         "Length", "Filter", "DecodeParms"}
_BILD = {"Type", "Subtype", "Width", "Height", "ColorSpace", "BitsPerComponent", "Intent", "ImageMask", "Mask",
         "Decode", "Interpolate", "SMask", "SMaskInData", "Matte", "OC", "Length", "Filter", "DecodeParms"}
_SCHRIFT = {"Type", "Subtype", "Name", "BaseFont", "FirstChar", "LastChar", "Widths", "FontDescriptor", "Encoding",
            "ToUnicode", "DescendantFonts", "CIDSystemInfo", "DW", "W", "DW2", "W2", "CIDToGIDMap", "FontBBox",
            "FontMatrix", "CharProcs", "Resources"}
_SCHRIFTANGABEN = {"Type", "FontName", "FontFamily", "FontStretch", "FontWeight", "Flags", "FontBBox", "ItalicAngle",
                   "Ascent", "Descent", "Leading", "CapHeight", "XHeight", "StemV", "StemH", "AvgWidth", "MaxWidth",
                   "MissingWidth", "FontFile", "FontFile2", "FontFile3", "CharSet", "Style", "Lang", "FD", "CIDSet"}
# Diese Objekte gehören nie zur Ebenenverwaltung, auch wenn ein Eintrag auf sie zeigt.
_KEINE_EBENE = {"/Catalog", "/Pages", "/Page", "/Annot", "/Font", "/FontDescriptor", "/Encoding", "/XObject",
                "/Pattern", "/ExtGState", "/StructTreeRoot", "/StructElem", "/Sig"}
_BAUSTEIN = re.compile(r"\s+|<<|>>|[\[\]]|<[0-9A-Fa-f\s]*>|/[^\s<>()\[\]{}/%]*|[^\s<>()\[\]{}/%]+")


def _decoded(name: str) -> str:
    """Name ohne Schrägstrich, Sonderzeichen wie #20 aufgelöst."""
    return re.sub(r"#([0-9A-Fa-f]{2})", lambda m: chr(int(m[1], 16)), name.strip().removeprefix("/"))


def _string_end(objekt: str, pos: int) -> int:
    """Stelle hinter der Zeichenkette, die bei ``pos`` mit einer Klammer beginnt."""
    offen = 0
    while True:
        offen += {"(": 1, ")": -1}.get(objekt[pos], 0)
        pos += 2 if objekt[pos] == "\\" else 1
        if not offen:
            return pos


def _without_strings(objekt: str) -> str:
    """Objekt mit geleerten Zeichenketten. Deren Inhalt kann wie ein Eintrag aussehen, etwa „/SMask <<“."""
    teile, pos = [], 0
    while (start := objekt.find("(", pos)) >= 0:
        teile.append(objekt[pos:start] + "()")
        pos = _string_end(objekt, start)
    return "".join(teile) + objekt[pos:]


def _entries(objekt: str) -> List[Tuple[str, str]]:
    """Einträge der obersten Ebene eines Verzeichnisses als (Name, Wert im Rohtext).

    xref_set_key() lehnt Namen mit Leerzeichen ab und versteht Schrägstriche als Pfad.
    """
    eintraege: List[List[str]] = []
    pos, tiefe = objekt.index("<<") + 2, 0
    while pos < len(objekt):
        if objekt[pos] == "(":
            start, pos = pos, _string_end(objekt, pos)
            teil = objekt[start:pos]
        else:
            fund = _BAUSTEIN.match(objekt, pos)
            if fund is None:
                raise ValueError(f"Unlesbares PDF-Objekt an Stelle {pos}")
            teil, pos = fund.group(), fund.end()
        if teil == ">>" and not tiefe:
            break
        if teil[0] == "/" and not tiefe and (not eintraege or eintraege[-1][1].strip()):
            eintraege.append([teil, ""])
            continue
        tiefe += {"<<": 1, "[": 1, ">>": -1, "]": -1}.get(teil, 0)
        eintraege[-1][1] += teil
    return [(_decoded(name), wert) for name, wert in eintraege]


def _keep_entries(doc, xref: int, erlaubt=None) -> None:
    """Entfernt Einträge, die nicht in ``erlaubt`` stehen, ohne Vorgabe nur bekannte Zusatzangaben."""
    objekt = doc.xref_object(xref, compressed=True)
    if not objekt.startswith("<<"):
        return
    eintraege = _entries(objekt)
    bleibt = [(name, wert) for name, wert in eintraege
              if (name in erlaubt if erlaubt else name not in {"Metadata", "PieceInfo", "AF"})]
    if len(bleibt) < len(eintraege):
        _replace_object(doc, xref, bleibt)


def _replace_object(doc, xref: int, eintraege: List[Tuple[str, str]], strom: Optional[bytes] = None) -> None:
    """Schreibt ein Verzeichnis neu und behält dessen Datenstrom, den update_object() verwerfen kann."""
    if strom is None and doc.xref_is_stream(xref):
        strom = doc.xref_stream_raw(xref)
    doc.update_object(xref, "<<" + "".join(f"/{_encoded(name)} {wert}" for name, wert in eintraege) + ">>")
    if strom is not None:
        doc.update_stream(xref, strom, compress=False, new=True)
        for name, wert in eintraege:  # der Strom ist noch gepackt, update_stream() hat das ausgetragen
            if name in {"Filter", "DecodeParms"}:
                doc.xref_set_key(xref, name, wert)


def _encoded(name: str) -> str:
    return re.sub(r"[^!-~]|[#<>()\[\]{}/%]", lambda m: f"#{ord(m[0]):02X}", name)


def _clear_layer_texts(doc, ebenen: str) -> str:
    """Leert Namen, Gruppenüberschriften und Zusatzangaben aller Ebenen, gibt den Eintrag der Verwaltung zurück."""
    arten = {xref: doc.xref_get_key(xref, "Type")[1] for xref in range(1, doc.xref_length())}
    einzelne = [xref for xref, art in arten.items() if art == "/OCG"]
    ebenen = _EBENENTEXT.sub("()", ebenen)
    offen, gesehen = [ebenen, *(f"{xref} 0 R" for xref in einzelne)], set()
    while offen:
        for xref in map(int, re.findall(r"(\d+) \d+ R\b", offen.pop())):
            # Nur Angaben zu Ebenen, keine Seiten, Schriften oder Datenströme.
            if xref in gesehen or xref not in arten or arten[xref] in _KEINE_EBENE or doc.xref_is_stream(xref):
                continue
            gesehen.add(xref)
            objekt = doc.xref_object(xref, compressed=True)
            neu = _EBENENTEXT.sub("()", objekt)
            if neu != objekt:
                doc.update_object(xref, neu)
            offen.append(neu)
    for nummer, xref in enumerate(einzelne, 1):
        doc.xref_set_key(xref, "Name", f"(Ebene {nummer})")
    return ebenen


def _remove_hidden_content(doc) -> None:
    """Entfernt, was neben dem Seiteninhalt noch Angaben enthalten kann."""
    # Anhänge, Links, Skripte, Vorschaubilder und Metadaten. Die OCR-Textebene bleibt,
    # geschwärzte Stellen sind darin bereits entfernt.
    doc.scrub(hidden_text=False, redactions=False)
    doc.set_toc([])
    _remove_unsearched_text(doc)
    erlaubt = {doc.pdf_catalog(): _KATALOG, **{page.xref: _SEITE for page in doc}}
    seiteninhalte = {xref for page in doc for xref in page.get_contents()}
    for xref in range(1, doc.xref_length()):
        art, unterart = (doc.xref_get_key(xref, name)[1] for name in ("Type", "Subtype"))
        _keep_entries(doc, xref, erlaubt.get(xref) or (
            {"/Pages": _SEITENBAUM, "/Font": _SCHRIFT, "/FontDescriptor": _SCHRIFTANGABEN}.get(art)
            or {"/Form": _FORM, "/Image": _BILD}.get(unterart)))
        objekt = doc.xref_object(xref, compressed=True)
        if (neu := _ERSATZTEXT.sub("", objekt)) != objekt:
            if neu.startswith("<<"):
                _replace_object(doc, xref, _entries(neu))
            else:
                doc.update_object(xref, neu)
        if xref in seiteninhalte or doc.xref_is_xobject(xref) or (
                doc.xref_is_stream(xref) and doc.xref_get_key(xref, "PatternType")[1] == "1"):
            inhalt = doc.xref_stream(xref) or b""
            neu = _MARKIERUNG.sub(lambda m: m[1] + (b" BMC" if m[2] == b"BDC" else b" MP"), inhalt)
            if neu != inhalt:
                doc.update_stream(xref, neu)
    if ebenen := getattr(doc, "dokuzen_ebenen", None):
        doc.xref_set_key(doc.pdf_catalog(), "OCProperties", ebenen)


def _nested_dicts(doc, name: str) -> List[Tuple[int, List[Tuple[str, str]]]]:
    """Alle Verzeichnisse unter dem Eintrag ``name``, jeweils mit der Nummer des Objekts, in dem er steht."""
    funde = []
    for xref in range(1, doc.xref_length()):
        objekt = _without_strings(doc.xref_object(xref, compressed=True))
        for fund in re.finditer(rf"/{name}\s*(?:<<|(\d+) \d+ R\b)", objekt):
            if fund[1] is None:
                wert = objekt[fund.start():]
            elif 0 < int(fund[1]) < doc.xref_length():
                wert = _without_strings(doc.xref_object(int(fund[1]), compressed=True))
            else:  # Verweis ins Leere
                continue
            # Bei Bildern ist die weiche Maske selbst ein Bild, das hier ohne passende Einträge bleibt.
            if "<<" in wert:
                funde.append((xref, _entries(wert)))
    return funde


def _reference(wert: str) -> Optional[int]:
    ziel = re.fullmatch(r"\s*(\d+) \d+ R\s*", wert)
    return int(ziel[1]) if ziel else None


def _remove_unsearched_text(doc) -> None:
    """Entfernt Text aus Füllmustern, weichen Masken und den Zeichnungen von Type-3-Schriften.

    Die Suche findet ihn dort meist nicht, und eine Schwärzung der Seite erreicht ihn nicht.
    Er bliebe also stehen, obwohl die Seite geschwärzt aussieht.
    """
    # Je Datenstrom die Mittel, mit denen er gezeichnet wird.
    stroeme = {xref: doc.xref_get_key(xref, "Resources") for xref in range(1, doc.xref_length())
               if doc.xref_get_key(xref, "PatternType")[1] == "1"}
    for _, maske in _nested_dicts(doc, "SMask"):
        if (gruppe := _reference(dict(maske).get("G", ""))) and gruppe < doc.xref_length():
            stroeme[gruppe] = doc.xref_get_key(gruppe, "Resources")
    zeichen = {}
    for schrift, zeichnungen in _nested_dicts(doc, "CharProcs"):
        for _, wert in zeichnungen:
            if (xref := _reference(wert)) and xref < doc.xref_length():
                zeichen[xref] = doc.xref_get_key(schrift, "Resources")
    for xref, (art, mittel) in {**stroeme, **zeichen}.items():
        if not doc.xref_is_stream(xref):
            continue
        inhalt = doc.xref_stream(xref) or b""
        # Eine Zeichnung beginnt mit ihrer Breite, die an erster Stelle bleiben muss.
        breite = re.match(rb"\s*(?:[-+.\d]+\s+){2,6}d[01]\b", inhalt) if xref in zeichen else None
        if breite:
            inhalt = inhalt[breite.end():]
        # Eine Hilfsseite mit demselben Inhalt, denn MuPDF bearbeitet nur Seiten.
        seite = doc.new_page()
        strom = doc.get_new_xref()
        doc.update_object(strom, "<<>>")
        doc.update_stream(strom, inhalt, new=True)
        doc.xref_set_key(seite.xref, "Contents", f"{strom} 0 R")
        doc.xref_set_key(seite.xref, "Resources", mittel if art != "null" else "<<>>")
        seite = doc.reload_page(seite)
        text = "".join(extract_page_text_and_char_rects(seite)[0].split())
        # Ein einzelner Buchstabe oder eine Ligatur ist gewöhnliche Schrift und muss lesbar bleiben.
        if text and not (xref in zeichen and (len(text) == 1 or re.fullmatch("[fijlt]{2,3}", text))):
            grenze = 1e6
            seite.add_redact_annot((-grenze, -grenze, grenze, grenze), fill=False)
            seite.apply_redactions(images=0, graphics=0, text=0)
            doc.update_stream(xref, (breite[0] + b"\n" if breite else b"") + seite.read_contents())
            if xref in stroeme:  # die Mittel einer Schrift gelten für alle ihre Zeichen
                doc.xref_set_key(xref, "Resources", doc.xref_get_key(seite.xref, "Resources")[1])
        doc.delete_page(seite.number)


def char_bboxes_to_rects(char_bboxes: List[Tuple[float, float, float, float]]) -> List[Tuple[float, float, float, float]]:
    """
    Fügt eine Liste von Zeichen-Bounding-Boxes (x0, y0, x1, y1) zu zeilenbasierten
    Rechtecken (min_x0, min_y0, max_x1, max_y1) zusammen.
    """
    if not char_bboxes:
        return []
    lines: List[List[Tuple[float, float, float, float]]] = []
    current_line: List[Tuple[float, float, float, float]] = []
    for bbox in char_bboxes:
        if not bbox:
            continue
        if not current_line:
            current_line.append(bbox)
        else:
            prev = current_line[-1]
            y0_diff = abs(bbox[1] - prev[1])
            y1_diff = abs(bbox[3] - prev[3])
            if y0_diff < 4 and y1_diff < 4:
                current_line.append(bbox)
            else:
                lines.append(current_line)
                current_line = [bbox]
    if current_line:
        lines.append(current_line)

    rects: List[Tuple[float, float, float, float]] = []
    for line in lines:
        x0 = min(b[0] for b in line)
        y0 = min(b[1] for b in line)
        x1 = max(b[2] for b in line)
        y1 = max(b[3] for b in line)
        rects.append((x0, y0, x1, y1))
    return rects


def extract_page_text_and_char_rects(page) -> Tuple[str, List[Optional[Tuple[float, float, float, float]]]]:
    """
    Extrahiert Text und zeichenweise Bounding-Boxes (x0, y0, x1, y1) aus einer
    PyMuPDF-Seite (fitz.Page).
    
    Returns:
        Tuple (text_str, char_rects) mit len(text_str) == len(char_rects).
    """
    try:
        import fitz

        # Auch Text außerhalb des Beschnitts, er wird beim Aufheben wieder sichtbar.
        # Ligaturen einzeln, sonst findet „Hoffmann“ das Zeichen „ff“ nicht.
        flags = fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_MEDIABOX_CLIP & ~fitz.TEXT_PRESERVE_LIGATURES
        raw = page.get_text("rawdict", clip=fitz.INFINITE_RECT(), flags=flags)
    except Exception:
        return page.get_text(), []

    text_chars: List[str] = []
    char_rects: List[Optional[Tuple[float, float, float, float]]] = []

    for b in raw.get("blocks", []):
        if "lines" not in b:
            continue
        for l in b["lines"]:
            for s in l["spans"]:
                for c in s["chars"]:
                    ch = c.get("c", "")
                    bbox = c.get("bbox", None)
                    text_chars.append(ch)
                    char_rects.append(bbox)
            text_chars.append("\n")
            char_rects.append(None)

    text_str = "".join(text_chars)
    return text_str, char_rects


def detect_sensitive_data(text: str, blacklist_path: Optional[str] = None) -> List[Match]:
    """Schnelle Erkennung sensibler Daten."""
    detector = RedactionDetector()
    if blacklist_path:
        detector.load_blacklist(blacklist_path)
    return detector.detect(text)


def redact_pdf(input_path: str, output_path: str,
               blacklist_path: Optional[str] = None) -> bool:
    """Schwaerzt sensible Daten in einer PDF."""
    # Text extrahieren
    doc = None
    try:
        doc = open_for_redaction(input_path)

        detector = RedactionDetector()
        if blacklist_path:
            detector.load_blacklist(blacklist_path)

        all_matches = []
        for i, page in enumerate(doc):
            text, char_rects = extract_page_text_and_char_rects(page)
            matches = detector.detect(text, page=i + 1, char_rects=char_rects)
            all_matches.extend(matches)

    except Exception as e:
        _logger.error(f"Schwärzungs-Fehler in redact_pdf: {e}")
        return False
    finally:
        if doc is not None:
            doc.close()

    # Auch ohne Treffer: verborgene Inhalte und Metadaten entfernen.
    return RedactionApplier().redact_pdf(input_path, output_path, all_matches)
