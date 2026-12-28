#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Seiten im Dialog umordnen, drehen, löschen und speichern (T-20261203-337267054)."""

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
fitz = pytest.importorskip("pymupdf")

from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QDropEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox  # noqa: E402

from gui.dialogs.pdf_pages_dialog import PDFPagesDialog  # noqa: E402


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "quelle.pdf"
    with fitz.open() as doc:
        for number in range(1, 5):
            doc.new_page().insert_text((72, 72), f"SEITE{number}")
        doc[1].set_rotation(90)
        doc.save(path)
    return str(path)


@pytest.fixture
def boxes(monkeypatch):
    """Beantwortet Rückfragen mit Ja und merkt sich Meldungen."""
    shown = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, lambda _p, title, text, *a, kind=kind: shown.append((kind, text)))
    return shown


@pytest.fixture
def dialog(pdf, boxes):
    app = QApplication.instance() or QApplication([])
    dialog = PDFPagesDialog(pdf_path=pdf)
    dialog.show()
    app.processEvents()
    yield dialog
    dialog.close()


def _pages(path):
    with fitz.open(path) as doc:
        return [(page.get_text().split()[0], page.rotation) for page in doc]


def _labels(dialog):
    items = dialog._thumbnail_list
    return [items.item(row).text() for row in range(items.count())]


def _select(dialog, *rows):
    dialog._thumbnail_list.clearSelection()
    dialog._select_rows(list(rows))


def _drop(dialog, position, source=None):
    pages = dialog._thumbnail_list
    data = QMimeData()  # gehört nicht dem Ereignis, muss also bis zum Schluss leben
    event = QDropEvent(QPointF(position), pages.model().supportedDragActions(), data,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QEvent.Type.Drop)
    event.source = lambda: source or pages
    pages.dropEvent(event)
    return event.dropAction()


def test_dragging_changes_the_visible_and_the_saved_order(dialog, pdf, boxes):
    pages = dialog._thumbnail_list
    _select(dialog, 3)
    action = _drop(dialog, pages.visualItemRect(pages.item(0)).topLeft() + QPoint(2, 20))
    assert action == Qt.DropAction.CopyAction  # sonst entfernt Qt die gezogene Seite
    assert _labels(dialog) == ["Seite 1\n(Original: 4)", "Seite 2\n(Original: 1)",
                               "Seite 3\n(Original: 2)", "Seite 4\n(Original: 3)"]
    assert dialog._selected_rows() == [0]
    assert [page for page, _ in _pages(pdf)] == ["SEITE1", "SEITE2", "SEITE3", "SEITE4"]
    dialog._save()
    assert _pages(pdf) == [("SEITE4", 0), ("SEITE1", 0), ("SEITE2", 90), ("SEITE3", 0)]
    assert [kind for kind, _ in boxes] == ["information"]


def test_target_row_follows_the_lines_of_the_view(dialog):
    pages = dialog._thumbnail_list
    dialog.resize(800, 600)
    dialog._show_entries([entry for entry in dialog._entries for _ in range(4)])
    QApplication.processEvents()
    rects = [pages.visualItemRect(pages.item(row)) for row in range(pages.count())]
    second = next(row for row, rect in enumerate(rects) if rect.top() > rects[0].bottom())
    assert pages.target_row(rects[1].center() + QPoint(5, 0)) == 2
    assert pages.target_row(rects[1].center() - QPoint(5, 0)) == 1
    assert pages.target_row(rects[second - 1].center() + QPoint(5, 0)) == second
    assert pages.target_row(rects[second].center() - QPoint(5, 0)) == second
    assert pages.target_row(rects[-1].bottomRight() + QPoint(5, 50)) == len(rects)


def test_foreign_drops_are_ignored(dialog):
    before = list(dialog._entries)
    _select(dialog, 3)
    _drop(dialog, QPoint(5, 5), source=dialog)
    assert dialog._entries == before


def test_pages_can_be_moved_without_a_mouse(dialog, monkeypatch):
    order = lambda: [entry.source for entry in dialog._entries]  # noqa: E731
    forward, back, to_position = dialog._list_actions
    _select(dialog, 1, 2)
    back.trigger()
    assert order() == [0, 3, 1, 2] and dialog._selected_rows() == [2, 3]
    back.trigger()
    assert order() == [0, 3, 1, 2]
    forward.trigger()
    forward.trigger()
    forward.trigger()
    assert order() == [1, 2, 0, 3] and dialog._selected_rows() == [0, 1]
    for number, expected in ((3, [0, 3, 1, 2]), (2, [0, 1, 2, 3]), (1, [1, 2, 0, 3])):
        monkeypatch.setattr(QInputDialog, "getInt", lambda *a, n=number: (n, True))
        to_position.trigger()
        assert order() == expected


def test_rotating_deleting_and_duplicating(dialog, pdf, tmp_path, monkeypatch, boxes):
    _select(dialog, 1)
    dialog._duplicate_selected()
    dialog._rotate_selected(90)  # nur die Kopie ist ausgewählt
    _select(dialog, 0)
    dialog._delete_selected()
    _select(dialog, 3)
    dialog._delete_selected()
    assert dialog._page_info.text() == "3 Seiten (Original: 4)"
    target = tmp_path / "neu.pdf"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    dialog._save_as()
    assert _pages(target) == [("SEITE2", 90), ("SEITE2", 180), ("SEITE3", 0)]
    assert len(_pages(pdf)) == 4


def test_last_page_cannot_be_deleted(dialog, boxes):
    dialog._thumbnail_list.selectAll()
    dialog._delete_selected()
    assert len(dialog._entries) == 4 and boxes[0][0] == "warning"


def test_extracting_never_overwrites_the_original(dialog, pdf, monkeypatch, boxes):
    before = Path(pdf).read_bytes()
    _select(dialog, 0)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (pdf, ""))
    dialog._extract_selected()
    assert Path(pdf).read_bytes() == before and boxes[0][0] == "warning"


def test_failed_save_keeps_file_and_arrangement(dialog, pdf, monkeypatch, boxes):
    before = Path(pdf).read_bytes()
    _select(dialog, 3)
    dialog._shift_selected(-1)

    def denied(self, _target):
        raise PermissionError("gesperrt")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", denied)
        dialog._save()
    assert Path(pdf).read_bytes() == before and list(Path(pdf).parent.iterdir()) == [Path(pdf)]
    assert boxes[-1][0] == "critical"
    dialog._save()
    assert [page for page, _ in _pages(pdf)] == ["SEITE1", "SEITE2", "SEITE4", "SEITE3"]


def test_locked_pdf_is_explained(dialog, pdf, tmp_path, boxes):
    locked = tmp_path / "zu.pdf"
    with fitz.open(pdf) as doc:
        doc.save(locked, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="a", user_pw="b")
    dialog._load_pdf(str(locked))
    assert "Kennwort" in boxes[-1][1] and dialog._pdf_path == pdf and len(dialog._entries) == 4


def test_arrangement_is_not_applied_to_a_changed_file(dialog, pdf, tmp_path, monkeypatch, boxes):
    _select(dialog, 0)
    dialog._delete_selected()
    with fitz.open() as other:
        other.new_page().insert_text((72, 72), "ANDERS")
        Path(pdf).write_bytes(other.tobytes())
    changed, target = Path(pdf).read_bytes(), tmp_path / "neu.pdf"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    del boxes[:]
    dialog._save()
    dialog._save_as()
    _select(dialog, 0)
    dialog._extract_selected()
    assert [kind for kind, text in boxes if "geändert" in text] == ["critical"] * 3
    assert Path(pdf).read_bytes() == changed and not target.exists()
    dialog._load_pdf(pdf)
    dialog._save_as()
    assert _pages(target) == [("ANDERS", 0)]
