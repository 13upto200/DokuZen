#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DokuZen Pro - Seitenanordnung
=============================
Reihenfolge, Drehung, Löschen und Duplizieren von PDF-Seiten als einfache Liste,
unabhängig von der Oberfläche.
"""

from dataclasses import dataclass, replace
from typing import Iterable, List, Tuple

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # PyMuPDF legacy import name
    except ImportError:
        fitz = None


@dataclass(frozen=True)
class PageEntry:
    """Eine Seite im Ergebnis: Index im Original und zusätzliche Drehung."""

    source: int
    rotation: int = 0


def original_order(page_count: int) -> List[PageEntry]:
    return [PageEntry(i) for i in range(page_count)]


def move(entries: List[PageEntry], rows: Iterable[int], target: int) -> Tuple[List[PageEntry], List[int]]:
    """
    Verschiebt die Zeilen `rows` vor die Zeile `target` (`len(entries)` = ans Ende).

    Returns:
        Neue Liste und die neuen Zeilen der verschobenen Seiten.
    """
    chosen = sorted(set(rows))
    rest = [entry for row, entry in enumerate(entries) if row not in chosen]
    position = target - sum(row < target for row in chosen)
    result = rest[:position] + [entries[row] for row in chosen] + rest[position:]
    return result, list(range(position, position + len(chosen)))


def rotate(entries: List[PageEntry], rows: Iterable[int], angle: int) -> List[PageEntry]:
    chosen = set(rows)
    return [
        replace(entry, rotation=(entry.rotation + angle) % 360) if row in chosen else entry
        for row, entry in enumerate(entries)
    ]


def remove(entries: List[PageEntry], rows: Iterable[int]) -> List[PageEntry]:
    chosen = set(rows)
    return [entry for row, entry in enumerate(entries) if row not in chosen]


def duplicate(entries: List[PageEntry], rows: Iterable[int]) -> Tuple[List[PageEntry], List[int]]:
    """Fügt Kopien hinter der letzten gewählten Zeile ein; liefert auch deren Zeilen."""
    chosen = sorted(set(rows))
    if not chosen:
        return list(entries), []
    position = chosen[-1] + 1
    result = entries[:position] + [entries[row] for row in chosen] + entries[position:]
    return result, list(range(position, position + len(chosen)))


# Lesezeichen mit eigenem Ziel außerhalb der Seiten bleiben auch ohne Unterpunkte.
_OWN_TARGET = {fitz.LINK_URI, fitz.LINK_LAUNCH, fitz.LINK_NAMED, fitz.LINK_GOTOR}


def _remaining_bookmarks(toc: list, positions: dict) -> list:
    """
    Lesezeichen für die neue Anordnung; `positions` ordnet Originalseiten der neuen Seitenzahl zu.

    Fehlt die Seite eines übergeordneten Lesezeichens, führt es zum ersten erhaltenen Unterpunkt.
    Webadressen und Überschriften ohne Seite entfallen nur mit der Seite, unter der sie stehen.
    """
    parents, path = [], []
    for level, *_ in toc:
        path = path[:level - 1]
        parents.append(path[-1] if path else None)
        path.append(len(parents) - 1)

    targets = {}  # Eintrag -> Eintrag, dessen Seite er öffnet
    for row, entry in enumerate(toc):
        if entry[2] in positions:
            targets[row] = row
            parent = parents[row]
            while parent is not None:
                if toc[parent][2] not in positions:
                    targets.setdefault(parent, row)
                parent = parents[parent]

    gone, without_page = set(), set()  # mit einer Seite entfallen / ohne Seite, aber zu behalten
    for row, (_level, _title, page, dest) in enumerate(toc):
        parent = parents[row]
        if parent in gone or (page >= 1 and row not in targets):
            gone.add(row)
        elif page < 1 and (row not in parents or dest["kind"] in _OWN_TARGET):
            while row is not None:
                without_page.add(row)
                row = parents[row]

    result = []
    for row, (level, title, page, dest) in enumerate(toc):
        keep = row in targets or row in without_page
        if row in targets and page >= 1:
            target = toc[targets[row]]
            page = positions[target[2]]
            place = {key: target[3][key] for key in ("to", "zoom") if key in target[3]}
            dest = {**dest, **place, "kind": fitz.LINK_GOTO, "page": page - 1}
        if keep:
            result.append([level, title, page, dest])
    return result


def save_arranged(source_path: str, entries: List[PageEntry], target_path: str) -> None:
    """
    Schreibt das Dokument mit der neuen Anordnung.

    Lesezeichen, Metadaten, Formularfelder und Verschlüsselung bleiben erhalten.
    `target_path` darf nicht die Quelldatei sein.
    """
    doc = fitz.open(source_path)
    try:
        toc = doc.get_toc(simple=False)
        order = []
        used = set()
        for entry in entries:
            number = entry.source
            if number in used:  # eine eigene Kopie, sonst teilen sich beide die Drehung
                doc.fullcopy_page(number)
                number = doc.page_count - 1
            used.add(entry.source)
            order.append(number)
        doc.select(order)
        # select() entfernt mit einem Lesezeichen auch alle Unterpunkte, selbst wenn deren Seiten bleiben.
        positions = {}
        for position, entry in enumerate(entries, 1):
            positions.setdefault(entry.source + 1, position)
        bookmarks = _remaining_bookmarks(toc, positions)
        if [entry[:3] for entry in bookmarks] != doc.get_toc():
            doc.set_toc(bookmarks)
        for position, entry in enumerate(entries):
            if entry.rotation:
                page = doc[position]
                page.set_rotation((page.rotation + entry.rotation) % 360)
        # garbage: gelöschte Seiten sollen nicht in der Datei zurückbleiben
        doc.save(target_path, garbage=3, deflate=True, encryption=fitz.PDF_ENCRYPT_KEEP)
    finally:
        doc.close()


def extract_pages(source_path: str, entries: List[PageEntry], target_path: str) -> None:
    """Schreibt nur die genannten Seiten in ein neues Dokument ohne Angaben des Originals."""
    source = fitz.open(source_path)
    target = fitz.open()
    try:
        for entry in entries:
            target.insert_pdf(source, from_page=entry.source, to_page=entry.source)
            if entry.rotation:
                page = target[-1]
                page.set_rotation((page.rotation + entry.rotation) % 360)
        target.save(target_path, garbage=3, deflate=True)
    finally:
        target.close()
        source.close()
