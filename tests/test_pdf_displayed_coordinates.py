#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Signatur und Anmerkungen landen dort, wo die angezeigte Seite sie zeigt (T-20261203-337267054)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
fitz = pytest.importorskip("pymupdf")
np = pytest.importorskip("numpy")

from core.pdf.annotations import AnnotationColor, PDFAnnotator  # noqa: E402
from core.pdf.signature import SignatureOverlay  # noqa: E402

RECT = (100.0, 50.0, 200.0, 100.0)
RED = AnnotationColor(1.0, 0.0, 0.0)


@pytest.fixture(params=[(r, c) for c in (False, True) for r in (0, 90, 180, 270)], ids=str)
def pdf(request, tmp_path):
    rotation, cropped = request.param
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    if cropped:
        page.set_cropbox(fitz.Rect(30, 40, 560, 700))
    page.set_rotation(rotation)
    path = tmp_path / "seite.pdf"
    doc.save(path)
    doc.close()
    return str(path)


def _pixels(path):
    with fitz.open(path) as doc:
        pix = doc[0].get_pixmap(alpha=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3).astype(int)


def _box(mask):
    ys, xs = np.where(mask)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def _ink(path):
    return _box(_pixels(path).sum(-1) < 700)


@pytest.fixture
def signature(tmp_path):
    """Links rot, rechts blau: So fällt auch eine gedrehte Signatur auf."""
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 40, 20))
    pix.set_rect(pix.irect, (0, 0, 255))
    pix.set_rect(fitz.IRect(0, 0, 20, 20), (255, 0, 0))
    path = tmp_path / "signatur.png"
    pix.save(path)
    return str(path)


def test_signature_is_upright_at_the_displayed_position(pdf, signature):
    assert SignatureOverlay().embed_signature(pdf, signature, pdf, x=100, y=50, width=100, height=50)
    pixels = _pixels(pdf)
    assert _ink(pdf) == (100, 50, 200, 100)
    assert _box((pixels[..., 0] > 180) & (pixels[..., 2] < 120)) == (100, 50, 150, 100)


def test_signature_without_fixed_proportions_fills_the_frame(pdf, signature):
    assert SignatureOverlay().embed_signature(
        pdf, signature, pdf, x=100, y=50, width=100, height=90, keep_aspect=False)
    assert _ink(pdf) == (100, 50, 200, 140)


@pytest.mark.parametrize(
    ("add", "tolerance"),
    [
        (lambda a, p: a.add_highlight(p, p, 0, RECT, RED), 20),
        (lambda a, p: a.add_underline(p, p, 0, RECT, RED), 20),
        (lambda a, p: a.add_strikeout(p, p, 0, RECT, RED), 20),
        (lambda a, p: a.add_squiggly(p, p, 0, RECT, RED), 20),
        (lambda a, p: a.add_rect(p, p, 0, RECT, RED), 2),
        (lambda a, p: a.add_circle(p, p, 0, RECT, RED), 2),
        (lambda a, p: a.add_line(p, p, 0, RECT[:2], RECT[2:], RED), 2),
        (lambda a, p: a.add_ink(p, p, 0, [[RECT[:2], RECT[2:]]], RED), 2),
        (lambda a, p: a.add_freetext(p, p, 0, RECT, "Hallo"), 2),
        (lambda a, p: a.add_stamp(p, p, 0, RECT), 2),
        (lambda a, p: a.add_text_note(p, p, 0, RECT[:2], "Notiz"), 2),
    ],
    ids=["highlight", "underline", "strikeout", "squiggly", "rect", "circle", "line", "ink", "freetext", "stamp", "note"],
)
def test_annotation_stays_inside_the_displayed_frame(pdf, add, tolerance):
    annotator = PDFAnnotator()
    assert add(annotator, pdf)
    x0, y0, x1, y1 = _ink(pdf)
    assert x0 >= 100 - tolerance and y0 >= 50 - tolerance and x1 <= 200 + tolerance and y1 <= 100 + tolerance
    listed = annotator.get_annotations(pdf)[0].rect
    assert abs(listed[0] - x0) <= 30 and abs(listed[1] - y0) <= 60


def test_stamp_and_text_are_upright(pdf, tmp_path):
    annotator = PDFAnnotator()
    assert annotator.add_stamp(pdf, pdf, 0, RECT)
    x0, y0, x1, y1 = _ink(pdf)
    assert x1 - x0 == 100 and 20 < y1 - y0 < 35  # quer liegend und in voller Breite

    plain = tmp_path / "ungedreht.pdf"
    with fitz.open() as doc:
        doc.new_page(width=600, height=800)
        doc.save(plain)
    assert annotator.add_stamp(str(plain), str(plain), 0, RECT)
    frame = np.s_[62:88, 100:200]
    assert np.abs(_pixels(pdf)[frame] - _pixels(plain)[frame]).mean() < 12


def test_underline_of_found_text_follows_the_text(pdf):
    """Die Linie liegt an der Grundlinie, auch wenn der Text auf der gedrehten Seite quer läuft."""
    with fitz.open(pdf) as doc:
        page = doc[0]
        page.insert_text((150, 150), "Suchwort", fontsize=20)
        doc.saveIncr()
        quads = [quad * page.rotation_matrix for quad in page.search_for("Suchwort", quads=True)]
    assert len(quads) == 1
    assert PDFAnnotator().add_underline(pdf, pdf, 0, quads[0], RED)
    with fitz.open(pdf) as doc:
        page = doc[0]
        page.set_rotation(0)
        pix = page.get_pixmap(alpha=False)
    pixels = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3).astype(int)
    x0, y0, x1, y1 = _box((pixels[..., 0] > 180) & (pixels[..., 1] < 120))
    assert x1 - x0 > 70 and y1 - y0 <= 4 and 148 <= y0 <= 160
