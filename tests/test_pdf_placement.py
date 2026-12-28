#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Signatur und Anmerkungen in der Seitenansicht platzieren (T-20261203-337267054)."""

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
fitz = pytest.importorskip("pymupdf")
np = pytest.importorskip("numpy")

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from gui.dialogs.pdf_annotation_dialog import PDFAnnotationDialog  # noqa: E402
from gui.dialogs.pdf_pages_dialog import PDFPagesDialog  # noqa: E402
from gui.dialogs.signature_overlay_dialog import SignatureOverlayDialog  # noqa: E402
from gui.widgets.pdf_page_view import PdfPageView  # noqa: E402

LEFT, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


@pytest.fixture(autouse=True)
def boxes(monkeypatch):
    """Merkt sich Meldungen; Rückfragen werden mit `boxes.answer` beantwortet."""
    QApplication.instance() or QApplication([])

    class Boxes(list):
        answer = QMessageBox.StandardButton.Yes
    shown = Boxes()

    def record(kind):
        def show(_parent, _title, text, *_args):
            shown.append((kind, text))
            return shown.answer
        return show

    for kind in ("question", "information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, record(kind))
    return shown


@pytest.fixture
def pdf(tmp_path):
    """Drei Seiten; die zweite ist um 90 Grad gedreht."""
    path = tmp_path / "quelle.pdf"
    with fitz.open() as doc:
        for number in range(1, 4):
            doc.new_page(width=600, height=800).insert_text((300, 700), f"SEITE{number}")
        doc[1].set_rotation(90)
        doc.save(path)
    return str(path)


@pytest.fixture
def signature(tmp_path):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 40, 20))
    pix.set_rect(pix.irect, (255, 0, 0))
    path = tmp_path / "signatur.png"
    pix.save(path)
    return str(path)


def _pixels(path, page):
    with fitz.open(path) as doc:
        pix = doc[page].get_pixmap(alpha=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3).astype(int)


def _red(path, page):
    """Rahmen aller roten Pixel der angezeigten Seite."""
    pixels = _pixels(path, page)
    ys, xs = np.where((pixels[..., 0] > 180) & (pixels[..., 1] < 90) & (pixels[..., 2] < 90))
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if len(xs) else None


def _close(actual, expected, tolerance=2.5):
    return actual is not None and all(abs(a - b) <= tolerance for a, b in zip(actual, expected))


def _show(widget):
    widget.show()
    QApplication.processEvents()
    return widget


def _drag(view, start, end):
    """Zieht mit der Maus von `start` nach `end` (Punkte der angezeigten Seite)."""
    first, last = (view.to_widget(QPointF(*point)).toPoint() for point in (start, end))
    QTest.mousePress(view, LEFT, NONE, first)
    QTest.mouseMove(view, (first + last) / 2)
    QTest.mouseMove(view, last)
    QTest.mouseRelease(view, LEFT, NONE, last)


def _click(view, point):
    QTest.mouseClick(view, LEFT, NONE, view.to_widget(QPointF(*point)).toPoint())


def _corners(frame):
    return (frame.left(), frame.top(), frame.right(), frame.bottom())


@pytest.fixture
def view(pdf):
    view = PdfPageView()
    view.resize(500, 660)
    assert view.show_page(pdf, 0)
    view.set_frame(QRectF(100, 100, 200, 80))
    _show(view)
    yield view
    view.close()


def test_view_moves_and_draws_the_frame(view):
    placed = []
    view.placed.connect(placed.append)
    _click(view, (400, 500))
    assert _close(_corners(view.frame()), (300, 460, 500, 540))
    _drag(view, (400, 500), (150, 90))
    assert _close(_corners(view.frame()), (50, 50, 250, 130))
    _drag(view, (500, 700), (300, 600))
    assert _close(_corners(view.frame()), (300, 600, 500, 700))
    assert placed[-1] == view.frame()
    _drag(view, (400, 650), (590, 790))
    assert _close(_corners(view.frame()), (400, 700, 600, 800)) and view.frame_is_on_page()


def test_view_keyboard(view):
    steps = []
    view.page_step.connect(steps.append)
    QTest.keyClick(view, Qt.Key.Key_Right)
    QTest.keyClick(view, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    assert view.frame().topLeft() == QPointF(101, 90)
    QTest.keyClick(view, Qt.Key.Key_PageDown)
    assert steps == [1]


def test_view_without_a_page_ignores_input(view, tmp_path):
    before = view.frame()
    assert not view.show_page(str(tmp_path / "fehlt.pdf"), 0)
    QTest.mouseClick(view, LEFT, NONE)
    QTest.keyClick(view, Qt.Key.Key_Left)
    assert view.frame() == before


@pytest.fixture
def signing(pdf, signature):
    dialog = SignatureOverlayDialog(pdf_path=pdf)
    dialog._input_sig.setText(signature)
    _show(dialog)
    yield dialog
    dialog.close()


@pytest.mark.parametrize("page", [1, 2])
def test_signature_lands_where_the_view_shows_it(signing, page):
    signing._page_spin.setValue(page)
    signing._aspect_check.setChecked(False)
    _drag(signing._page_view, (450, 450), (250, 350))
    assert signing._preset_combo.currentText() == "Benutzerdefiniert"
    shown = _corners(signing._page_view.frame())
    assert _close(shown, (250, 350, 450, 450))
    signing._on_apply()
    target = signing._output_pdf.text()
    assert _close(_red(target, page - 1), shown)
    assert all(_red(target, other) is None for other in range(3) if other != page - 1)


def test_presets_and_numbers_move_the_preview(signing):
    signing._preset_combo.setCurrentText("Unten rechts")
    first = signing._page_view.frame()
    assert first.right() == 550 and str(round(first.x())) in signing._placement_label.text()
    signing._page_spin.setValue(2)  # quer: 800 x 600
    assert signing._page_view.frame().right() == 750
    signing._aspect_check.setChecked(False)
    signing._width_spin.setValue(300)
    assert signing._page_view.frame().width() == 300


def test_frame_outside_the_page_is_reported(signing):
    signing._preset_combo.setCurrentText("Benutzerdefiniert")
    signing._y_auto_check.setChecked(False)
    signing._x_spin.setValue(580)
    assert "außerhalb" in signing._placement_label.text()


def test_word_on_the_page_asks_instead_of_skipping(signing, pdf, boxes):
    with fitz.open(pdf) as doc:
        doc[0].insert_text((50, 600), "Unterschrift: ________")
        doc.saveIncr()
    signing._detect_existing_check.setChecked(True)
    boxes.answer = QMessageBox.StandardButton.No
    signing._on_apply()
    assert [kind for kind, _ in boxes] == ["question"] and not Path(signing._output_pdf.text()).exists()
    boxes.answer = QMessageBox.StandardButton.Yes
    signing._on_apply()
    assert _red(signing._output_pdf.text(), 0)


@pytest.fixture
def annotating(pdf):
    dialog = _show(PDFAnnotationDialog(pdf_path=pdf))
    dialog._page_spin.setValue(2)
    yield dialog
    dialog.close()


@pytest.mark.parametrize("tab", [0, 2, 3, 4])
def test_annotations_land_where_the_view_shows_them(annotating, pdf, tab):
    annotating._tab_widget.setCurrentIndex(tab)
    empty = _pixels(pdf, 1)
    _drag(annotating._page_view, (600, 400), (400, 300))
    shown = _corners(annotating._page_view.frame())
    assert _close(shown, (400, 300, 600, 400))
    annotating._add_current_annotation()
    ys, xs = np.where(np.abs(_pixels(pdf, 1) - empty).sum(-1) > 30)
    assert shown[0] - 20 <= xs.min() and xs.max() <= shown[2] + 20
    assert shown[1] - 20 <= ys.min() and ys.max() <= shown[3] + 20
    assert annotating._annotator.get_annotations(pdf)[0].page_index == 1


def test_note_is_placed_by_a_click(annotating, pdf):
    annotating._tab_widget.setCurrentIndex(1)
    annotating._note_text.setPlainText("Hinweis")
    empty = _pixels(pdf, 1)
    _click(annotating._page_view, (500, 200))
    annotating._add_current_annotation()
    ys, xs = np.where(np.abs(_pixels(pdf, 1) - empty).sum(-1) > 30)
    assert _close((xs.min(), ys.min()), (500, 200))


def test_note_on_the_page_gives_no_warning(annotating):
    annotating._tab_widget.setCurrentIndex(1)
    _click(annotating._page_view, (400, 300))
    assert annotating._page_view.frame_is_on_page()
    annotating._note_x.setValue(annotating._note_x.maximum())
    assert not annotating._page_view.frame_is_on_page()


def test_search_text_hides_the_frame(annotating):
    annotating._marker_search_text.setText("SEITE2")
    assert annotating._page_view.frame() is None
    annotating._marker_search_text.clear()
    assert annotating._page_view.frame() is not None


def test_missing_search_text_adds_nothing(annotating, pdf, boxes):
    annotating._marker_search_text.setText("gibt es nicht")
    annotating._add_current_annotation()
    assert annotating._annotator.get_annotations(pdf) == []
    assert [kind for kind, _ in boxes] == ["information"]


def test_missing_search_text_keeps_an_existing_output(annotating, tmp_path, boxes):
    target = tmp_path / "vorhanden.pdf"
    target.write_bytes(b"fremd")
    annotating._radio_new_file.setChecked(True)
    annotating._output_path.setText(str(target))
    annotating._marker_search_text.setText("gibt es nicht")
    annotating._add_current_annotation()
    assert target.read_bytes() == b"fremd" and [kind for kind, _ in boxes] == ["information"]


def test_new_file_is_shown_after_it_was_created(annotating, pdf, tmp_path):
    source = Path(pdf).read_bytes()
    target = tmp_path / "neu.pdf"
    annotating._radio_new_file.setChecked(True)
    annotating._output_path.setText(str(target))
    annotating._tab_widget.setCurrentIndex(4)
    annotating._add_current_annotation()
    annotating._add_current_annotation()
    assert len(annotating._loaded_annotations) == 2 and Path(pdf).read_bytes() == source
    annotating._output_path.setText(str(tmp_path / "andere.pdf"))
    assert annotating._loaded_annotations == []


def test_existing_output_is_only_replaced_after_a_question(annotating, tmp_path, boxes):
    target = tmp_path / "vorhanden.pdf"
    target.write_bytes(b"fremd")
    annotating._radio_new_file.setChecked(True)
    annotating._output_path.setText(str(target))
    boxes.answer = QMessageBox.StandardButton.No
    annotating._add_current_annotation()
    assert target.read_bytes() == b"fremd" and boxes[0][0] == "question"


def test_reorder_place_save_and_reopen(pdf, signature, tmp_path):
    """Abnahme: Seite verschieben, Anmerkung und Signatur platzieren, speichern, neu öffnen."""
    pages = PDFPagesDialog(pdf_path=pdf)
    pages._select_rows([1])
    pages._shift_selected(-1)
    pages._save()

    notes = _show(PDFAnnotationDialog(pdf_path=pdf))
    notes._page_spin.setValue(3)
    notes._tab_widget.setCurrentIndex(4)
    _drag(notes._page_view, (100, 100), (300, 200))
    notes._add_current_annotation()
    notes.close()

    signing = SignatureOverlayDialog(pdf_path=pdf)
    signing._input_sig.setText(signature)
    _show(signing)
    signing._page_spin.setValue(1)  # die verschobene, gedrehte Seite
    _click(signing._page_view, (400, 300))
    placed = _corners(signing._page_view.frame())
    signing._on_apply()
    signing.close()

    with fitz.open(signing._output_pdf.text()) as doc:
        assert [page.get_text().split()[0] for page in doc] == ["SEITE2", "SEITE1", "SEITE3"]
        assert [page.rotation for page in doc] == [90, 0, 0]
        assert [len(list(page.annots())) for page in doc] == [0, 0, 1]
        assert _close(tuple(next(doc[2].annots()).rect), (100, 100, 300, 200), 4)
    assert _close(_red(signing._output_pdf.text(), 0), placed)
