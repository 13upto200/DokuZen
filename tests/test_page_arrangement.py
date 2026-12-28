#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Seiten umsortieren, drehen, löschen und duplizieren (T-20261203-337267054)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
fitz = pytest.importorskip("pymupdf")

from core.pdf import page_arrangement as pa  # noqa: E402


@pytest.fixture
def pdf(tmp_path):
    doc = fitz.open()
    for i in range(4):
        doc.new_page().insert_text((72, 72), f"SEITE{i + 1}")
    doc[1].set_rotation(90)
    doc[1].add_text_annot((100, 100), "Notiz")
    for number in (1, 2):
        field = fitz.Widget()
        field.field_name, field.field_value = f"feld{number}", f"WERT{number + 1}"
        field.field_type, field.rect = fitz.PDF_WIDGET_TYPE_TEXT, fitz.Rect(100, 200, 300, 220)
        doc[number].add_widget(field)
    doc.set_toc([[1, "A", 1], [1, "B", 2], [1, "C", 3], [1, "D", 4]])
    doc.set_metadata({"title": "Titel"})
    path = tmp_path / "quelle.pdf"
    doc.save(path)
    doc.close()
    return str(path)


def _pages(path):
    with fitz.open(path) as doc:
        return [(page.get_text().split()[0], page.rotation) for page in doc]


def _order(entries):
    return [entry.source for entry in entries]


@pytest.mark.parametrize(
    ("rows", "target", "order", "selection"),
    [
        ([0], 3, [1, 2, 0, 3], [2]),
        ([3], 0, [3, 0, 1, 2], [0]),
        ([0, 2], 4, [1, 3, 0, 2], [2, 3]),
        ([1, 2], 2, [0, 1, 2, 3], [1, 2]),
        ([0, 3], 2, [1, 0, 3, 2], [1, 2]),
    ],
)
def test_move(rows, target, order, selection):
    entries, selected = pa.move(pa.original_order(4), rows, target)
    assert (_order(entries), selected) == (order, selection)


def test_saved_file_has_the_new_order_and_keeps_the_rest(pdf, tmp_path):
    entries, _ = pa.move(pa.original_order(4), [3], 0)
    out = str(tmp_path / "neu.pdf")
    pa.save_arranged(pdf, entries, out)
    assert _pages(out) == [("SEITE4", 0), ("SEITE1", 0), ("SEITE2", 90), ("SEITE3", 0)]
    with fitz.open(out) as doc:
        assert [(title, page) for _level, title, page in doc.get_toc()] == [("A", 2), ("B", 3), ("C", 4), ("D", 1)]
        assert doc.metadata["title"] == "Titel"
        assert [annot.info["content"] for annot in doc[2].annots()] == ["Notiz"]
        assert [field.field_value for field in doc[2].widgets()] == ["WERT2"]


def test_rotation_is_added_and_a_copy_is_independent(pdf, tmp_path):
    entries, copies = pa.duplicate(pa.original_order(4), [1])
    assert copies == [2]
    entries = pa.rotate(entries, copies, 90)
    entries = pa.rotate(entries, [0], -90)
    out = str(tmp_path / "neu.pdf")
    pa.save_arranged(pdf, entries, out)
    assert _pages(out)[:4] == [("SEITE1", 270), ("SEITE2", 90), ("SEITE2", 180), ("SEITE3", 0)]


def test_deleting_a_copy_keeps_the_original(pdf):
    entries, copies = pa.duplicate(pa.original_order(4), [1])
    assert _order(pa.remove(entries, copies)) == [0, 1, 2, 3]


@pytest.fixture
def chapters(tmp_path):
    path = tmp_path / "kapitel.pdf"
    with fitz.open() as doc:
        for _ in range(5):
            doc.new_page()
        place = {"kind": fitz.LINK_GOTO, "page": 2, "to": fitz.Point(50, 200), "zoom": 1.5, "bold": True}
        doc.set_toc([[1, "K1", 1], [2, "U1", 3, place], [3, "UU", 4],
                     [2, "Netz", -1, {"kind": fitz.LINK_URI, "uri": "https://beispiel.test"}],
                     [1, "K2", 2], [2, "U2", 2], [1, "K3", 5]])
        doc.save(path)
    return str(path)


@pytest.mark.parametrize(("pages", "toc"), [
    # K1 führt jetzt zum ersten erhaltenen Unterpunkt
    ([4, 2, 3, 1], [[1, "K1", 2], [2, "U1", 2], [3, "UU", 3], [2, "Netz", -1], [1, "K2", 4], [2, "U2", 4], [1, "K3", 1]]),
    ([3, 4], [[1, "K1", 1], [2, "U1", 1], [3, "UU", 1], [2, "Netz", -1], [1, "K3", 2]]),
    ([4], [[1, "K3", 1]]),
    ([1, 0, 1, 2, 3, 4], [[1, "K1", 2], [2, "U1", 4], [3, "UU", 5], [2, "Netz", -1], [1, "K2", 1], [2, "U2", 1],
                          [1, "K3", 6]]),
])
def test_bookmarks_of_remaining_pages_stay(chapters, tmp_path, pages, toc):
    target = str(tmp_path / "neu.pdf")
    pa.save_arranged(chapters, [pa.PageEntry(page) for page in pages], target)
    with fitz.open(target) as doc:
        assert doc.get_toc() == toc
        for _level, title, _page, dest in doc.get_toc(simple=False):
            if title == "U1" and 2 in pages:
                assert dest["to"] == fitz.Point(50, 200) and dest["zoom"] == 1.5 and dest["bold"]
            if title == "Netz":
                assert dest["uri"] == "https://beispiel.test"


@pytest.mark.parametrize(("pages", "titles"), [
    ([1, 0], ["Links", "Netz 1", "Netz 2", "Teil", "S1", "Netz 3", "S2"]),
    ([1], ["Links", "Netz 1", "Netz 2", "Teil", "Netz 3", "S2"]),
    ([0], ["Links", "Netz 1", "Netz 2", "Teil", "S1", "Netz 3"]),  # Netz 4 gehört zu S2
])
def test_web_bookmarks_only_go_with_their_page(tmp_path, pages, titles):
    source, target = str(tmp_path / "netz.pdf"), str(tmp_path / "neu.pdf")

    def web(level, title):
        return [level, title, -1, {"kind": fitz.LINK_URI, "uri": f"https://beispiel.test/{title[-1]}"}]

    with fitz.open() as doc:
        for _ in range(2):
            doc.new_page()
        doc.set_toc([[1, "Links", -1], web(2, "Netz 1"), web(2, "Netz 2"),
                     [1, "Teil", -1], [2, "S1", 1], web(2, "Netz 3"), [1, "S2", 2], web(2, "Netz 4")])
        doc.save(source)
    pa.save_arranged(source, [pa.PageEntry(page) for page in pages], target)
    with fitz.open(target) as doc:
        found = doc.get_toc(simple=False)
    assert [entry[1] for entry in found if entry[1] != "Netz 4"] == titles
    assert ("Netz 4" in [entry[1] for entry in found]) == (1 in pages)
    for _level, title, _page, dest in found:
        if title.startswith("Netz"):
            assert dest["uri"] == f"https://beispiel.test/{title[-1]}"


@pytest.mark.parametrize("under_page", [False, True])
def test_web_bookmark_stays_when_the_page_below_it_goes(tmp_path, under_page):
    source, target = str(tmp_path / "netz.pdf"), str(tmp_path / "neu.pdf")
    first = [[1, "S1", 1]] if under_page else []
    level = 2 if under_page else 1
    with fitz.open() as doc:
        for _ in range(2):
            doc.new_page()
        doc.set_toc([*first, [level, "Netz", -1, {"kind": fitz.LINK_URI, "uri": "https://beispiel.test/"}],
                     [level + 1, "S2", 2], [1, "Gruppe", -1], [2, "S2 noch einmal", 2]])
        doc.save(source)
    pa.save_arranged(source, [pa.PageEntry(0)], target)
    with fitz.open(target) as doc:
        found = doc.get_toc(simple=False)
    assert [entry[:3] for entry in found] == [*first, [level, "Netz", -1]]  # die leere Gruppe entfällt
    assert found[-1][3]["uri"] == "https://beispiel.test/"


@pytest.mark.parametrize("action", [
    "<</S/GoToR/F(andere.pdf)/D[1/XYZ 10 20 0]>>", "<</S/GoToR/F(andere.pdf)/D(kapitel)>>",
    "<</S/Launch/F(plan.txt)>>", "<</S/Named/N/NextPage>>", "<</S/URI/URI(https://beispiel.test/#a)>>"])
@pytest.mark.parametrize("indirect", [False, True])
def test_other_bookmark_actions_are_kept_word_for_word(tmp_path, action, indirect):
    source, target = str(tmp_path / "aktion.pdf"), str(tmp_path / "neu.pdf")
    with fitz.open() as doc:
        for _ in range(3):
            doc.new_page()
        doc.set_toc([[1, "S1", 1], [1, "Oben", -1], [2, "S2", 2], [1, "Blatt", -1]])
        for _level, title, _page, dest in doc.get_toc(simple=False):
            if title in ("Oben", "Blatt"):
                value = action
                if indirect:
                    number = doc.get_new_xref()
                    doc.update_object(number, action)
                    value = f"{number} 0 R"
                doc.xref_set_key(dest["xref"], "A", value)
        doc.save(source)

    def read(path):
        with fitz.open(path) as doc:
            toc, actions = pa._bookmarks(doc)
            return [(entry[1], actions.get(row)) for row, entry in enumerate(toc)]

    before = dict(read(source))
    pa.save_arranged(source, [pa.PageEntry(0), pa.PageEntry(2)], target)
    assert before["Oben"] and read(target) == [("S1", None), ("Oben", before["Oben"]), ("Blatt", before["Blatt"])]


def test_bookmarks_that_cannot_be_read_are_not_removed(tmp_path):
    source, target = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    with fitz.open() as doc:
        doc.new_page()
        doc.set_toc([[1, "Anfang", 1], [1, "Andere", -1]])
        other = doc.get_toc(simple=False)[1][3]["xref"]
        doc.xref_set_key(other, "A", "<</S/GoToR/F(andere.pdf)/D[1/XYZ 10 20 0]>>")
        doc.save(source)
    with fitz.open(source) as doc:
        assert doc.get_toc() == []  # Seite 2 der anderen Datei gibt es hier nicht
    pa.save_arranged(source, [pa.PageEntry(0), pa.PageEntry(0)], target)
    with fitz.open(target) as doc:
        objects = "".join(doc.xref_object(xref, compressed=True) for xref in range(1, doc.xref_length()))
    assert "/Title(Anfang)" in objects and "/F(andere.pdf)" in objects


def _everything(path):
    with fitz.open(path) as doc:
        parts = [doc.xref_object(x) for x in range(1, doc.xref_length())]
        parts += [doc.xref_stream(x).decode("latin-1") for x in range(1, doc.xref_length()) if doc.xref_is_stream(x)]
    return "\n".join(parts)


def test_deleted_page_leaves_nothing_behind(pdf, tmp_path):
    before = _everything(pdf)
    assert "WERT3" in before
    out = str(tmp_path / "neu.pdf")
    pa.save_arranged(pdf, pa.remove(pa.original_order(4), [2]), out)
    after = _everything(out)
    assert "WERT3" not in after and "feld2" not in after and "WERT2" in after
    assert "SEITE3" not in "".join(text for text, _rotation in _pages(out))


def test_extract_uses_the_visible_order_and_rotation(pdf, tmp_path):
    out = str(tmp_path / "teil.pdf")
    pa.extract_pages(pdf, [pa.PageEntry(3), pa.PageEntry(1, 90)], out)
    assert _pages(out) == [("SEITE4", 0), ("SEITE2", 180)]
    with fitz.open(out) as doc:
        assert not doc.metadata["title"] and doc.get_toc() == []


def test_password_protection_is_kept(pdf, tmp_path):
    locked, out = str(tmp_path / "zu.pdf"), str(tmp_path / "neu.pdf")
    with fitz.open(pdf) as doc:
        doc.save(locked, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="besitzer", user_pw="")
    pa.save_arranged(locked, pa.move(pa.original_order(4), [0], 4)[0], out)
    with fitz.open(out) as doc:
        assert doc.metadata["encryption"] and doc[3].get_text().startswith("SEITE1")
