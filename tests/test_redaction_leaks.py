# -*- coding: utf-8 -*-
"""Geschwärzte Angaben dürfen auch neben dem Seitentext nicht übrig bleiben (Prüfung zu PR #19)."""
import sys
from pathlib import Path

import pytest

fitz = pytest.importorskip("fitz")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.batch_cli import batch_redact  # noqa: E402
from core.redaction.detector import RedactionApplier, RedactionDetector, SensitiveType  # noqa: E402

NAME = "Erika Beispielfrau"
MAIL = "erika@beispiel.test"


def _alles(pfad):
    """Gesamter lesbarer Inhalt der Datei: jedes Objekt, jeder Datenstrom, Text, Metadaten."""
    doc = fitz.open(str(pfad))
    teile = [str(doc.metadata), doc.get_xml_metadata(), str(doc.get_toc())]
    for xref in range(1, doc.xref_length()):
        teile += [doc.xref_object(xref), (doc.xref_stream(xref) or b"").decode("latin-1")]
    for seite in doc:
        teile += [seite.get_text(), str(seite.get_links()), str([a.info for a in seite.annots()])]
    doc.close()
    return "\n".join(teile).lower()


def _reste(pfad, *begriffe):
    alles = _alles(pfad)
    formen = lambda b: (b, b.encode("latin-1").hex(), b.encode("utf-16-be").hex(), b.encode("utf-16-be").decode("latin-1"))
    return [b for b in begriffe if any(f.lower() in alles for f in formen(b))]


def _pdf(pfad, zusatz=None):
    doc = fitz.open()
    seite = doc.new_page()
    seite.insert_text((60, 80), f"Kundin {NAME}, {MAIL}", fontsize=12)
    seite.insert_text((60, 700), "Dieser Satz bleibt.", fontsize=12)
    if zusatz:
        zusatz(doc, seite)
    doc.save(str(pfad))
    doc.close()
    return pfad


def _formularfeld(doc, seite):
    feld = fitz.Widget()
    feld.field_name, feld.field_type = "mail", fitz.PDF_WIDGET_TYPE_TEXT
    feld.rect, feld.field_value = fitz.Rect(60, 200, 300, 225), MAIL
    seite.add_widget(feld)


def _kommentare(doc, seite):
    seite.add_text_annot((400, 80), f"Rückfrage an {NAME}")
    seite.add_freetext_annot(fitz.Rect(60, 300, 300, 330), f"Notiz {NAME}")


def _link(doc, seite):
    seite.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(60, 400, 200, 420), "uri": f"mailto:{MAIL}"})


def _lesezeichen(doc, seite):
    doc.set_toc([[1, f"Akte {NAME}", 1]])


def _anhang(doc, seite):
    doc.embfile_add("akte.txt", f"{NAME} {MAIL}".encode(), filename=f"{NAME}.txt")


def _alternativtext(doc, seite):
    wurzel = doc.get_new_xref()
    doc.update_object(wurzel, f"<</Type/StructTreeRoot/K<</S/Figure/Alt({NAME})>>>>")
    doc.xref_set_key(doc.pdf_catalog(), "StructTreeRoot", f"{wurzel} 0 R")


def _ersatztext(doc, seite):
    # Ersatztext direkt im Seiteninhalt, wie ihn Textprogramme für Vorlesehilfen schreiben.
    strom = doc.get_new_xref()
    doc.update_object(strom, "<<>>")
    doc.update_stream(strom, f"/Span <</ActualText ({NAME})>> BDC 0 0 1 1 re f EMC".encode())
    doc.xref_set_key(seite.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in [*seite.get_contents(), strom]) + "]")


def _ersatztext_in_form(doc, seite):
    # Eingebettete Seite (Form-XObject) mit benannter Eigenschaft und Unicode-Ersatztext.
    quelle = fitz.open()
    eingebettet = quelle.new_page(width=100, height=100)
    eingebettet.insert_text((5, 50), "Einbettung", fontsize=8)
    seite.show_pdf_page(fitz.Rect(300, 300, 400, 400), quelle, 0)
    form = next(x for x in range(1, doc.xref_length()) if doc.xref_is_xobject(x))
    hexa = NAME.encode("utf-16").hex()
    art, wert = doc.xref_get_key(form, "Resources")
    ziel, pfad = (int(wert.split()[0]), "Properties") if art == "xref" else (form, "Resources/Properties")
    doc.xref_set_key(ziel, pfad, f"<</MC0 <</ActualText <{hexa}>>>>>")
    doc.update_stream(form, b"/Span /MC0 BDC\n" + doc.xref_stream(form) + b"\nEMC")


def _seitenmetadaten(doc, seite):
    meta = doc.get_new_xref()
    doc.update_object(meta, "<</Type/Metadata/Subtype/XML>>")
    doc.update_stream(meta, f"<x>{NAME}</x>".encode())
    doc.xref_set_key(seite.xref, "Metadata", f"{meta} 0 R")


def _ausserhalb_des_beschnitts(doc, seite):
    seite.insert_text((60, 20), f"Oben {NAME}, {MAIL}", fontsize=10)
    seite.set_cropbox(fitz.Rect(0, 50, seite.rect.width, seite.rect.height))


def _ausgeblendete_ebene(doc, seite):
    ebene = doc.add_ocg(f"Notizen {NAME}", on=False)
    seite.insert_text((60, 500), f"Versteckt {NAME}, {MAIL}", oc=ebene)


def _markierungspunkt(doc, seite):
    strom = doc.get_new_xref()
    doc.update_object(strom, "<<>>")
    doc.update_stream(strom, f"/Span <</A <</B <</C <</D ({NAME})>>>>>>>> DP".encode())
    doc.xref_set_key(seite.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in [*seite.get_contents(), strom]) + "]")


def _eigene_eintraege(doc, seite):
    doc.xref_set_key(doc.pdf_catalog(), "PageLabels", f"<</Nums [0 <</P ({NAME})>>]>>")
    doc.xref_set_key(doc.pdf_catalog(), "OpenAction", f"<</S/URI/URI(mailto:{MAIL})>>")
    doc.xref_set_key(seite.xref, "Firma_Kunde", f"({NAME})")


@pytest.mark.parametrize("zusatz", [
    None, _ausserhalb_des_beschnitts, _ausgeblendete_ebene, _markierungspunkt, _eigene_eintraege, _formularfeld, _kommentare, _link, _lesezeichen, _anhang, _alternativtext, _ersatztext,
    _ersatztext_in_form, _seitenmetadaten,
])
def test_nothing_left_next_to_page_text(tmp_path, zusatz):
    quelle, ziel = _pdf(tmp_path / "in.pdf", zusatz), tmp_path / "out.pdf"
    assert _reste(quelle, NAME, MAIL) == [NAME, MAIL], "Die Prüfung muss die Angaben in der Quelle finden"
    ergebnis = batch_redact(quelle, ziel, terms=[NAME])
    assert ergebnis.success, ergebnis.error
    assert _reste(ziel, NAME, MAIL) == []
    assert "dieser satz bleibt." in _alles(ziel)


@pytest.mark.parametrize("eigenes_objekt", [False, True])
def test_layer_list_texts_are_cleared_and_state_is_kept(tmp_path, eigenes_objekt):
    def ebenen(doc, seite):
        aus, an = doc.add_ocg(NAME, on=False), doc.add_ocg("Sichtbar", on=True)
        seite.insert_text((60, 300), "Zusatz aus", oc=aus)
        seite.insert_text((60, 330), "Zusatz an", oc=an)
        katalog = doc.pdf_catalog()
        doc.xref_set_key(katalog, "OCProperties/D/Name", f"({NAME})")
        doc.xref_set_key(katalog, "OCProperties/D/Order",
                         f"[({NAME} \\(privat\\)) [{aus} 0 R] <{NAME.encode().hex()}> [{an} 0 R]]")
        info = doc.get_new_xref()
        doc.update_object(info, f"<</Creator({NAME})/Leer<<>>/Subtype/Artwork>>")
        person = doc.get_new_xref()
        doc.update_object(person, f"<</Type/Ind/Name({NAME})>>")
        doc.xref_set_key(aus, "Usage", f"<</CreatorInfo {info} 0 R/User {person} 0 R>>")
        if eigenes_objekt:
            neu = doc.get_new_xref()
            doc.update_object(neu, doc.xref_get_key(katalog, "OCProperties")[1])
            doc.xref_set_key(katalog, "OCProperties", f"{neu} 0 R")

    quelle, ziel = _pdf(tmp_path / "in.pdf", ebenen), tmp_path / "out.pdf"
    ergebnis = batch_redact(quelle, ziel, terms=[NAME])
    assert ergebnis.success, ergebnis.error
    assert _reste(ziel, NAME) == []
    with fitz.open(str(ziel)) as doc:
        assert {o["name"]: o["on"] for o in doc.get_ocgs().values()} == {"Ebene 1": False, "Ebene 2": True}
        assert "Zusatz an" in doc[0].get_text() and "Zusatz aus" not in doc[0].get_text()


def test_layer_name_of_merged_pages_is_cleared(tmp_path):
    quelle, gemischt, ziel = _pdf(tmp_path / "in.pdf", _ausgeblendete_ebene), tmp_path / "gemischt.pdf", tmp_path / "out.pdf"
    with fitz.open() as neu, fitz.open(str(quelle)) as alt:
        neu.insert_pdf(alt)
        assert neu.xref_get_key(neu.pdf_catalog(), "OCProperties")[0] == "null", "Der Fall ohne Ebenenverwaltung fehlt"
        neu.save(str(gemischt))
    assert batch_redact(gemischt, ziel, terms=[NAME]).success
    assert _reste(ziel, NAME) == []


def test_hidden_layer_stays_hidden_and_page_looks_the_same(tmp_path):
    quelle, ziel = tmp_path / "in.pdf", tmp_path / "out.pdf"
    doc = fitz.open()
    seite = doc.new_page()
    seite.insert_text((60, 80), "Sichtbarer Text")
    seite.insert_text((60, 200), "Ausgeblendet", oc=doc.add_ocg("Entwurf", on=False))
    doc.save(str(quelle))
    doc.close()
    assert batch_redact(quelle, ziel).success
    bilder = []
    for pfad in (quelle, ziel):
        with fitz.open(str(pfad)) as d:
            bilder.append(d[0].get_pixmap().samples)
    assert bilder[0] == bilder[1]


def test_name_with_ligature_is_found(tmp_path):
    schrift = fitz.Font("notos") if "notos" in fitz.fitz_fontdescriptors else fitz.Font("helv")
    if not schrift.has_glyph(0xFB00):
        pytest.skip("Keine Schrift mit Ligaturen vorhanden")
    doc = fitz.open()
    seite = doc.new_page()
    seite.insert_font(fontname="F1", fontbuffer=schrift.buffer)
    seite.insert_text((60, 80), "Frau Ho\ufb00mann kommt", fontname="F1")
    doc.save(str(tmp_path / "in.pdf"))
    doc.close()
    ergebnis = batch_redact(tmp_path / "in.pdf", tmp_path / "out.pdf", terms=["Hoffmann"])
    assert ergebnis.success and ergebnis.details["redacted_count"] == 1
    assert _reste(tmp_path / "out.pdf", "Hoffmann") == []


def test_date_is_found_when_only_dates_are_selected(tmp_path):
    doc = fitz.open()
    doc.new_page().insert_text((60, 80), "Termin 01/02/2024 10:30")
    doc.save(str(tmp_path / "in.pdf"))
    doc.close()
    ergebnis = batch_redact(tmp_path / "in.pdf", tmp_path / "out.pdf", sensitive_types=["date"])
    assert ergebnis.details["redacted_count"] == 1
    assert _reste(tmp_path / "out.pdf", "01/02/2024") == []


def test_custom_term_is_redacted_on_its_own(tmp_path):
    """--redact-terms wirkte nicht: Der Begriff landete als einzelne Buchstaben in der Sperrliste."""
    ziel = tmp_path / "out.pdf"
    ergebnis = batch_redact(_pdf(tmp_path / "in.pdf"), ziel, terms=["Beispielfrau"])
    assert ergebnis.success
    assert _reste(ziel, "Beispielfrau") == []


@pytest.mark.parametrize("begriff,text", [
    ("Firma XY", "Rechnung an Firma XY vom Mai"), ("Max Muster", "Herr Max\nMuster wohnt hier"),
    ("Li", "Frau Li kommt"), ("Müller-Schmidt", "Frau Müller-Schmidt kommt"),
])
def test_phrases_and_short_names_are_found(begriff, text):
    detector = RedactionDetector()
    detector.add_to_blacklist([begriff])
    assert [m.text.replace("\n", " ") for m in detector.detect(text)] == [begriff]


def test_short_term_does_not_hit_inside_words():
    detector = RedactionDetector()
    detector.add_to_blacklist(["Rot"])
    # Die unscharfe Suche darf Ähnliches wie „Brot“ zusätzlich vorschlagen.
    assert detector.detect("Brot und Karotten", use_fuzzy=False) == []


def test_own_terms_survive_type_filter(tmp_path):
    ziel = tmp_path / "out.pdf"
    ergebnis = batch_redact(_pdf(tmp_path / "in.pdf"), ziel, terms=[NAME], sensitive_types=["email"])
    assert ergebnis.success
    assert _reste(ziel, NAME, MAIL) == []


def test_overlap_keeps_longer_match_and_own_terms():
    detector = RedactionDetector()
    detector.add_to_blacklist(["John Smith", "John", "0761 1234567"])
    treffer = detector.detect("John Smith, Tel. 0761 1234567", use_fuzzy=False)
    assert "John Smith" in [m.text for m in treffer]
    assert SensitiveType.CUSTOM in [m.type for m in treffer if m.start > 11]


@pytest.mark.parametrize("nummer", ["0170/1234567", "(0761) 1234567", "+49 (0)761 1234567", "0170 1234567"])
def test_common_german_phone_formats(nummer):
    treffer = [m for m in RedactionDetector().detect(f"Tel. {nummer}, bitte") if m.type is SensitiveType.PHONE]
    assert len(treffer) == 1 and treffer[0].text.rstrip(" ").endswith("1234567")


def test_failed_overwrite_reports_error_and_leaves_no_temp_file(tmp_path, monkeypatch):
    quelle = _pdf(tmp_path / "in.pdf")
    vorher = quelle.read_bytes()

    def gesperrt(*_):
        raise PermissionError("Datei ist geöffnet")

    monkeypatch.setattr("core.redaction.detector.os.replace", gesperrt)
    assert RedactionApplier().redact_pdf(str(quelle), str(quelle), []) is False
    assert quelle.read_bytes() == vorher
    assert [p.name for p in tmp_path.iterdir()] == ["in.pdf"]


def test_match_on_missing_page_counts_as_missed(tmp_path):
    from core.redaction.detector import Match
    applier = RedactionApplier()
    treffer = Match(text=NAME, start=0, end=5, type=SensitiveType.CUSTOM, confidence=100.0, page=9)
    applier.redact_pdf(str(_pdf(tmp_path / "in.pdf")), str(tmp_path / "out.pdf"), [treffer])
    assert applier.last_redaction_stats["missed"] == 1


def test_no_hits_is_reported_and_metadata_is_removed(tmp_path):
    doc = fitz.open()
    doc.new_page().insert_text((60, 80), "Nur harmloser Text")
    doc.set_metadata({"author": NAME})
    doc.save(str(tmp_path / "in.pdf"))
    doc.close()
    ergebnis = batch_redact(tmp_path / "in.pdf", tmp_path / "out.pdf")
    assert ergebnis.success and "Keine Treffer" in ergebnis.details["hinweis"]
    assert _reste(tmp_path / "out.pdf", NAME) == []
