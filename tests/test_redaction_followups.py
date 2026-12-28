#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Aufgeschobene Punkte der Schwärzung nach 1.0.2 (T-20261223-196340376). Alle Angaben sind erfunden."""

import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
fitz = pytest.importorskip("fitz")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.batch_cli import batch_redact  # noqa: E402
from core.redaction.detector import (  # noqa: E402
    RedactionDetector,
    SensitiveType,
    _entries,
    _mail_spans,
    has_unlinked_text,
)

NAME = "Erika Beispielfrau"


def _emails(text):
    return [m.text for m in RedactionDetector().detect(text) if m.type == SensitiveType.EMAIL]


def _everything(path):
    """Jedes Objekt und jeder Datenstrom der Datei als Text, Zeichenketten in Hex-Schreibweise aufgelöst."""
    with fitz.open(path) as doc:
        parts = [doc.xref_object(x) + (doc.xref_stream(x) or b"").decode("latin-1") for x in range(1, doc.xref_length())]
        text = "\n".join(parts + [page.get_text() for page in doc])
    return text + "\n".join(bytes.fromhex(h).decode("latin-1") for h in re.findall(r"<((?:[0-9A-Fa-f]{2})+)>", text))


def _pdf(path, add=None):
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((60, 80), f"Kundin {NAME}", fontsize=12)
        page.insert_text((60, 700), "Dieser Satz bleibt.", fontsize=12)
        if add:
            add(doc, page)
        doc.save(path)
    return path


# -- umgebrochene Adressen -------------------------------------------------------------


@pytest.mark.parametrize("address", [
    "erika.muster@bei-\nspiel.test",
    "erika.muster@\nbeispiel.test",
    "erika.muster\n@beispiel.test",
    "erika.muster@beispiel.\ntest",
    "erika.muster@beispiel\n.test",
    "erika.muster@beispi\nel.test",
    "erika.muster@mail.\nbeispiel.test",
    "erika.muster@beispiel.t\nest",
    "erika_\nmuster@beispiel.test",
    "erika\n.muster@beispiel.test",
    "erika.\nmuster@beispiel.test",
    "erika.muster@bei\u00ad \r\n spiel.test",
    "eri\u00ad\nka@beispiel.test",
    "Erika.\nMuster@beispiel.test",
    "erika.muster@mail.\nBeispiel.test",
    "erika.muster@beispiel.co\nm",
    "ERIKA@BEISPIEL.\nTEST",
    "erika@beispiel.co.\nuk",
    "erika@beispiel.co.\nin",
    "erika@beispiel.com.\nau",
    "erika@mail.beispiel.\ninfo",
    "erika@mail.beispiel.\nde",
    "erika@mail.abteilung.\nbeispiel.test",
    "erika@bei-\nspiel.\ntest",
    "jörg.müller@bücher.test",
])
def test_wrapped_address_is_found_completely(address):
    assert _emails(f"E-Mail: {address}, danke") == [address]


@pytest.mark.parametrize("before, after", [
    ("Dieser Satz bleibt.\n", ".\nDanach geht es weiter."),
    ("Kontakt\n", "\nTelefon 12"),
    ("Kontakt:\n", " \nweiter unten"),
    ("- Name\n", "\n- www.beispiel.test"),
    ("", ".\nDe"),
    ("Kontakt.\n", ".\nund weiter"),
    ("Rabatt 100%\n", "\nm"),
    ("Kontakt\n-", "1"),
])
def test_neighbouring_lines_are_not_taken(before, after):
    assert _emails(f"{before}erika@beispiel.test{after}") == ["erika@beispiel.test"]


@pytest.mark.parametrize("domain", ["beispiel.ai", "beispiel.co", "beispiel.app", "mail.beispiel.digital"])
def test_sentence_after_an_address_stays(domain):
    for word in ("bitte anrufen", "an die Redaktion", "in Berlin", "online bestellen", "www.beispiel.test",
                 "shop.beispiel.test"):
        assert _emails(f"Mail an info@{domain}.\n{word}") == [f"info@{domain}"]


@pytest.mark.parametrize("after", ["portal.beispiel.test/kontakt", "portal.beispiel.test:8080", "beispiel.test/a"])
@pytest.mark.parametrize("domain", ["beispiel.xyz", "beispiel.unbekannt", "beispiel.test"])
def test_web_address_below_a_mail_address_stays(domain, after):
    assert _emails(f"Mail an info@{domain}.\n{after}") == [f"info@{domain}"]


def test_colon_after_a_wrapped_address_is_only_punctuation():
    assert _emails("erika@mail.abteilung.\nbeispiel.test: Danke") == ["erika@mail.abteilung.\nbeispiel.test"]


@pytest.mark.parametrize("address", ["info@beispiel.com.\nau", "info@beispiel.de.\nshop", "info@beispiel.unbe\nkannt"])
def test_brackets_mark_the_whole_address(address):
    assert _emails(f"Kontakt <{address}> ab Montag") == [address]
    assert _emails("Kontakt <info@beispiel.com.\nau pair>") == ["info@beispiel.com"]


@pytest.mark.parametrize("second", ["m@beispiel.test", "max.muster@beispiel.test", "m_1@bei-\nspiel.test"])
@pytest.mark.parametrize("first", ["info@beispiel.co", "info@beispiel.t", "info@beispiel.test"])
def test_addresses_below_each_other_stay_separate(first, second):
    assert _emails(f"{first}\n{second}")[-1] == second


@pytest.mark.parametrize("text", ["Treffen @\nBahnhof. Ende", "a@b\nc d", "Preis 3.\n4 Stück", "x@\n\ny.test"])
def test_line_break_makes_no_address(text):
    assert _emails(text) == []


def test_allowed_address_stays_allowed_when_wrapped():
    detector = RedactionDetector()
    detector.add_to_whitelist(["info@beispiel.test"])
    assert detector.detect("info@bei\nspiel.test") == []


def test_wrapped_address_alone_on_its_lines():
    assert _emails("erika.\nmuster@beispiel.test") == ["erika.\nmuster@beispiel.test"]


@pytest.mark.parametrize("text", ["a-" * 50000, "a." * 50000 + "@", "@" + "a.1" * 30000, "a@" * 50000, " " * 50000 + "@"])
def test_long_lines_do_not_slow_the_mail_search_down(text):
    start = time.perf_counter()
    assert list(_mail_spans(text)) == []
    assert time.perf_counter() - start < 5  # quadratisch wären es Minuten


def test_long_text_without_an_address_is_searched_quickly():
    RedactionDetector().detect(("a-" * 200 + "\n") * 50 + "." * 5000 + ("b." * 100 + "\n") * 50)


def test_wrapped_address_disappears_from_the_file(tmp_path):
    source, target = tmp_path / "in.pdf", tmp_path / "out.pdf"
    _pdf(source, lambda _doc, page: page.insert_text((60, 300), ["Mail: erika.muster@bei-", "spiel.test und mehr"]))
    assert batch_redact(source, target).success
    text = _everything(target)
    assert "erika.muster" not in text and "spiel.test" not in text and "und mehr" in text


# -- zerlegte Umlaute ------------------------------------------------------------------


@pytest.mark.parametrize("text_form, term_form", [("NFD", "NFC"), ("NFC", "NFD"), ("NFD", "NFD")])
@pytest.mark.parametrize("fuzzy", [False, True])
def test_decomposed_umlauts_are_found_at_the_right_place(text_form, term_form, fuzzy):
    text = unicodedata.normalize(text_form, "Größe: Jörg Müller übt")
    detector = RedactionDetector()
    detector.add_to_blacklist([unicodedata.normalize(term_form, "Jörg Müller")])
    match = detector.detect(text, use_fuzzy=fuzzy)[0]
    assert unicodedata.normalize("NFC", match.text) == "Jörg Müller"
    assert text[match.start:match.end] == match.text


def test_whole_letter_is_covered_when_a_term_ends_with_an_umlaut():
    text = unicodedata.normalize("NFD", "Frau Fü geht")
    detector = RedactionDetector()
    detector.add_to_blacklist(["Fü"])
    boxes = [(float(i), 0.0, i + 1.0, 10.0) for i in range(len(text))]
    match = detector.detect(text, use_fuzzy=False, char_rects=boxes)[0]
    assert match.text == "Fu\u0308" and match.rects == [(5.0, 0.0, 8.0, 10.0)]


# -- ausgeblendete Ebenen --------------------------------------------------------------


def _field(page):
    widget = fitz.Widget()
    widget.field_name, widget.field_type = "a", fitz.PDF_WIDGET_TYPE_TEXT
    widget.rect, widget.field_value, widget.fill_color = fitz.Rect(60, 200, 300, 225), "Intern", (1, 0, 0)
    page.add_widget(widget)
    return next(page.widgets()).xref


def _checkbox(page):
    widget = fitz.Widget()
    widget.field_name, widget.field_type = "b", fitz.PDF_WIDGET_TYPE_CHECKBOX
    widget.rect, widget.field_value, widget.fill_color = fitz.Rect(60, 200, 100, 240), True, (1, 0, 0)
    page.add_widget(widget)
    return next(page.widgets()).xref


def _comment(page):
    return page.add_freetext_annot(fitz.Rect(60, 200, 300, 230), "Intern", fill_color=(1, 0, 0)).xref


@pytest.mark.parametrize("create", [_field, _checkbox, _comment])
@pytest.mark.parametrize("visible", [True, False])
def test_comment_or_field_keeps_the_state_of_its_layer(tmp_path, create, visible):
    def add(doc, page):
        layer = doc.add_ocg("Notizen", on=visible)
        doc.xref_set_key(create(page), "OC", f"{layer} 0 R")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert batch_redact(source, target).success
    red = []
    for path in (source, target):
        with fitz.open(path) as doc:
            samples = doc[0].get_pixmap(alpha=False).samples
            red.append(sum(r > 200 and g < 80 for r, g in zip(samples[::3], samples[1::3])))
    assert red[0] == red[1] and bool(red[0]) is visible


@pytest.mark.parametrize("create", [_field, _checkbox, _comment])
@pytest.mark.parametrize("outer", [True, False])
@pytest.mark.parametrize("inner", [True, False])
def test_hidden_stays_hidden_when_the_appearance_has_its_own_layer(tmp_path, create, outer, inner):
    def add(doc, page):
        xref = create(page)
        doc.xref_set_key(xref, "OC", f"{doc.add_ocg('Notizen', on=outer)} 0 R")
        layer = doc.add_ocg("Darstellung", on=inner)
        for form in {int(n) for n in re.findall(r"(\d+) 0 R", doc.xref_get_key(xref, "AP")[1])}:
            if not doc.xref_is_stream(form):
                continue
            doc.xref_set_key(form, "OC", f"{layer} 0 R")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert batch_redact(source, target).success
    with fitz.open(target) as doc:
        samples = doc[0].get_pixmap(alpha=False).samples
    red = any(r > 200 and g < 80 for r, g in zip(samples[::3], samples[1::3]))
    assert red is (outer and inner)
    assert batch_redact(source, target, terms=["Intern"]).success
    assert "Intern" not in _everything(target)


# -- eigene Einträge -------------------------------------------------------------------


def _extend(doc, xref, entries):
    stream = doc.xref_stream(xref) if doc.xref_is_stream(xref) else None
    doc.update_object(xref, doc.xref_object(xref, compressed=True)[:-2] + entries + ">>")
    if stream is not None:
        doc.update_stream(xref, stream)


OWN = f"/Firma#20Kunde({NAME})/a#2Fb<</c({NAME})>>/d#28[1 ({NAME})]"


@pytest.mark.parametrize("place", ["catalog", "page", "pages", "form", "image", "font", "font details"])
def test_own_entries_disappear_and_the_page_looks_the_same(tmp_path, place):
    def add(doc, page):
        with fitz.open() as other:
            other.new_page(width=100, height=50).insert_text((10, 30), "Formular")
            page.show_pdf_page(fitz.Rect(60, 300, 260, 400), other, 0)
        pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 8, 8))
        pixmap.set_rect(pixmap.irect, (0, 128, 0))
        page.insert_image(fitz.Rect(60, 450, 100, 490), pixmap=pixmap)
        page.insert_font("eigene", fontbuffer=fitz.Font("helv").buffer)
        page.insert_text((60, 600), "Eigene Schrift", fontname="eigene")
        found = {"catalog": [doc.pdf_catalog()], "page": [page.xref],
                 "pages": [int(doc.xref_get_key(page.xref, "Parent")[1].split()[0])],
                 "form": [x for x in range(1, doc.xref_length()) if doc.xref_get_key(x, "Subtype")[1] == "/Form"],
                 "image": [x for x in range(1, doc.xref_length()) if doc.xref_get_key(x, "Subtype")[1] == "/Image"],
                 "font": [x for x in range(1, doc.xref_length()) if doc.xref_get_key(x, "Type")[1] == "/Font"],
                 "font details": [x for x in range(1, doc.xref_length())
                                  if doc.xref_get_key(x, "Type")[1] == "/FontDescriptor"]}
        assert found[place]
        for xref in found[place]:
            _extend(doc, xref, OWN)

    source, plain = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert "Firma#20Kunde" in _everything(source)
    result = batch_redact(source, plain, terms=[NAME])
    assert result.success, result.error
    assert NAME not in _everything(plain) and "Kunde" not in _everything(plain)
    with fitz.open(source) as before, fitz.open(plain) as after:
        clip = fitz.Rect(0, 100, 595, 842)
        assert before[0].get_pixmap(clip=clip).samples == after[0].get_pixmap(clip=clip).samples


def test_alternative_text_at_an_image_disappears_and_the_image_stays(tmp_path):
    def add(doc, page):
        pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 32, 32))
        pixmap.set_rect(pixmap.irect, (0, 128, 0))
        page.insert_image(fitz.Rect(60, 450, 100, 490), stream=pixmap.tobytes("jpeg"))
        image = page.get_images()[0][0]
        assert doc.xref_get_key(image, "Filter")[1] == "/DCTDecode"
        doc.xref_set_key(image, "Alt", f"({NAME})")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert batch_redact(source, target, terms=[NAME]).success
    assert NAME not in _everything(target)
    with fitz.open(target) as doc:
        assert doc[0].get_pixmap().pixel(80, 470)[1] > 100 > doc[0].get_pixmap().pixel(80, 470)[0]


def test_entries_are_split_at_the_top_level():
    text = r"<</A/B/C[/D(x\)y(z))]/E<</F<41>>>/G 1 0 R/H#20I(>>)/J null>>"
    assert _entries(text) == [("A", "/B"), ("C", r"[/D(x\)y(z))]"), ("E", "<</F<41>>>"), ("G", " 1 0 R"),
                              ("H I", "(>>)"), ("J", " null")]


def test_unusual_type_in_the_layer_list_is_cleared(tmp_path):
    def add(doc, page):
        layer = doc.add_ocg("Entwurf", on=False)
        page.insert_text((60, 500), "Versteckt", oc=layer)
        person = doc.get_new_xref()
        doc.update_object(person, f"<</Type/Sonstiges/Name({NAME})>>")
        doc.xref_set_key(layer, "Usage", f"<</User {person} 0 R>>")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert batch_redact(source, target, terms=[NAME]).success
    assert NAME not in _everything(target)


@pytest.mark.parametrize("text", [NAME, ""])
def test_text_in_a_fill_pattern_disappears_and_its_drawing_stays(tmp_path, text):
    def add(doc, page):
        font = next(x for x in range(1, doc.xref_length()) if doc.xref_get_key(x, "Type")[1] == "/Font")
        pattern = doc.get_new_xref()
        doc.update_object(pattern, "<</Type/Pattern/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 150 50]"
                                   f"/XStep 150/YStep 50/Resources<</Font<</F {font} 0 R>>>>>>")
        doc.update_stream(pattern, b"1 0 0 rg 0 0 150 5 re f BT /F 12 Tf 5 20 Td (" + text.encode() + b") Tj ET", new=True)
        resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
        doc.xref_set_key(resources, "Pattern", f"<</P0 {pattern} 0 R>>")
        content = page.get_contents()[-1]
        doc.update_stream(content, doc.xref_stream(content) + b"\n/Pattern cs /P0 scn 0 300 300 100 re f")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert batch_redact(source, target, terms=[NAME]).success
    assert NAME not in _everything(target)
    with fitz.open(target) as doc:
        samples = doc[0].get_pixmap(alpha=False).samples
        assert len(doc) == 1 and any(r > 200 and g < 80 for r, g in zip(samples[::3], samples[1::3]))


def test_alternative_text_in_a_fill_pattern_disappears(tmp_path):
    def add(doc, page):
        pattern = doc.get_new_xref()
        doc.update_object(pattern, "<</Type/Pattern/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 9 9]"
                                   "/XStep 9/YStep 9/Resources<<>>>>")
        doc.update_stream(pattern, f"/Span<</ActualText({NAME})>>BDC 1 0 0 rg 0 0 5 5 re f EMC".encode(), new=True)
        resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
        doc.xref_set_key(resources, "Pattern", f"<</P0 {pattern} 0 R>>")
        content = page.get_contents()[-1]
        doc.update_stream(content, doc.xref_stream(content) + b"\n/Pattern cs /P0 scn 0 300 300 100 re f")

    target = tmp_path / "out.pdf"
    assert batch_redact(_pdf(tmp_path / "in.pdf", add), target, terms=[NAME]).success
    assert NAME not in _everything(target)


@pytest.mark.parametrize("variant", ["", "own object", "nested", "no resources", "alpha"])
def test_text_in_a_soft_mask_disappears_and_the_masked_drawing_stays(tmp_path, variant):
    def add(doc, page):
        def new(entries, stream=None):
            xref = doc.get_new_xref()
            doc.update_object(xref, f"<<{entries}>>")
            if stream is not None:
                doc.update_stream(xref, stream.encode(), new=True)
            return xref

        form = "/Type/XObject/Subtype/Form/BBox[0 0 595 842]/Group<</S/Transparency/CS/DeviceGray>>"
        font = new("/Type/Font/Subtype/Type1/BaseFont/Helvetica")
        group = new(form + ("" if variant == "no resources" else f"/Resources<</Font<</F1 {font} 0 R>>>>"),
                    f"1 g 0 0 595 842 re f BT /F1 20 Tf 0 g 60 542 Td ({NAME}) Tj ET")
        if variant == "nested":
            group = new(form + f"/Resources<</XObject<</I {group} 0 R>>>>", "q /I Do Q")
        mask = f"/Type/Mask/S/{'Alpha' if variant == 'alpha' else 'Luminosity'}/G {group} 0 R"
        state = new(f"/Type/ExtGState/SMask {new(mask)} 0 R" if variant == "own object"
                    else f"/Type/ExtGState/SMask<<{mask}>>")
        resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
        doc.xref_set_key(resources, "ExtGState", f"<</GM {state} 0 R>>")
        content = page.get_contents()[-1]
        doc.update_stream(content, doc.xref_stream(content) + b"\nq /GM gs 1 0 0 rg 40 520 300 60 re f Q")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    with fitz.open(source) as doc:
        assert doc[0].get_text().count(NAME) == 2
    assert batch_redact(source, target, terms=[NAME]).success
    assert NAME not in _everything(target)
    with fitz.open(target) as doc:
        assert len(doc) == 1 and "Dieser Satz bleibt." in doc[0].get_text()
        assert doc[0].get_pixmap().pixel(320, 310) == (255, 0, 0)


@pytest.mark.parametrize("title", ["siehe /SMask <<", "siehe /SMask 9999 0 R", r"a \) \( /SMask <<", "/CharProcs <<"])
def test_text_that_looks_like_an_entry_does_not_stop_the_redaction(tmp_path, title):
    def add(doc, page):
        form = doc.get_new_xref()
        doc.update_object(form, "<</Type/XObject/Subtype/Form/BBox[0 0 9 9]"
                                f"/Resources<</Properties<</P<</Titel({title})>>>>>>>>")
        doc.update_stream(form, b"0 0 5 5 re f", new=True)
        resources = int(doc.xref_get_key(page.xref, "Resources")[1].split()[0])
        doc.xref_set_key(resources, "XObject", f"<</F {form} 0 R>>")

    target = tmp_path / "out.pdf"
    assert batch_redact(_pdf(tmp_path / "in.pdf", add), target, terms=[NAME]).success
    assert NAME not in _everything(target)


@pytest.mark.parametrize("width", ["12000 0 d0", "12000 0 0 -300 12000 1000 d1"])
@pytest.mark.parametrize("drawn, stays", [(NAME, False), ("Eva", False), ("E", True), ("ffi", True)])
def test_words_drawn_by_a_type3_glyph_disappear_and_letters_stay(tmp_path, width, drawn, stays):
    def add(doc, page):
        def new(entries, stream=None):
            xref = doc.get_new_xref()
            doc.update_object(xref, f"<<{entries}>>")
            if stream is not None:
                doc.update_stream(xref, stream.encode(), new=True)
            return xref

        helvetica = new("/Type/Font/Subtype/Type1/BaseFont/Helvetica")
        glyph = new("", f"{width}\n0 700 9000 100 re f BT /H 1000 Tf ({drawn}) Tj ET")
        font = new("/Type/Font/Subtype/Type3/FontBBox[0 -300 12000 1000]/FontMatrix[.001 0 0 .001 0 0]"
                   "/FirstChar 65/LastChar 65/Widths[12000]/Encoding<</Type/Encoding/Differences[65/a]>>"
                   f"/CharProcs<</a {glyph} 0 R>>/Resources<</Font<</H {helvetica} 0 R>>>>")
        doc.xref_set_key(int(doc.xref_get_key(page.xref, "Resources")[1].split()[0]), "Font/T3", f"{font} 0 R")
        content = page.get_contents()[-1]
        doc.update_stream(content, doc.xref_stream(content) + b"\nBT /T3 20 Tf 60 300 Td (A) Tj ET")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert batch_redact(source, target, terms=[NAME]).success
    assert (f"({drawn})" in _everything(target)) == stays
    with fitz.open(target) as doc:
        assert len(doc) == 1
        dark = doc[0].get_pixmap(clip=(59, 520, 320, 550), alpha=False).samples
        assert min(dark) < 80  # der Balken des Zeichens bleibt


def test_transparent_image_looks_the_same(tmp_path):
    def add(_doc, page):
        pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 32, 32), True)
        pixmap.set_rect(pixmap.irect, (0, 64, 0, 128))
        page.insert_image(fitz.Rect(60, 450, 100, 490), pixmap=pixmap)

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert "/SMask" in _everything(source)
    assert batch_redact(source, target, terms=[NAME]).success
    clip = fitz.Rect(0, 400, 595, 842)
    with fitz.open(source) as before, fitz.open(target) as after:
        assert before[0].get_pixmap(clip=clip).samples == after[0].get_pixmap(clip=clip).samples


# -- früher geschwärzte Dateien --------------------------------------------------------


@pytest.fixture
def old_redaction(tmp_path):
    """So speicherten Versionen vor 1.0.2: ohne die alten Seiteninhalte zu entfernen."""
    path = tmp_path / "alt.pdf"
    with fitz.open(_pdf(tmp_path / "quelle.pdf")) as doc:
        page = doc[0]
        for rect in page.search_for(NAME):
            page.add_redact_annot(rect, fill=(0, 0, 0))
        page.apply_redactions()
        doc.save(path)
    assert NAME in _everything(path)
    return path


def test_leftover_text_is_reported_and_removed(tmp_path, old_redaction):
    target = tmp_path / "neu.pdf"
    assert has_unlinked_text(str(old_redaction))
    result = batch_redact(old_redaction, target)
    assert result.success and "vor 1.0.2" in result.details["hinweis"]
    assert NAME not in _everything(target) and not has_unlinked_text(str(target))


def test_title_with_an_object_number_does_not_hide_leftovers(old_redaction):
    with fitz.open(old_redaction) as doc:
        numbers = " ".join(f"{xref} 0 R" for xref in range(1, doc.xref_length()))
        doc.set_metadata({"title": numbers})
        doc.saveIncr()
    assert has_unlinked_text(str(old_redaction))


def test_comment_in_a_stream_is_no_text(tmp_path):
    with fitz.open(_pdf(tmp_path / "quelle.pdf")) as doc:
        loose = doc.get_new_xref()
        doc.update_object(loose, "<<>>")
        doc.update_stream(loose, b"0 0 5 5 re f % (nur Kommentar) Tj\n", new=True)
        doc.save(tmp_path / "in.pdf")
    assert not has_unlinked_text(str(tmp_path / "in.pdf"))


@pytest.mark.parametrize("inhalt", [
    b"BT (Rabatt 20% (netto)) Tj ET", b"BT (a (b) 20%) Tj ET", b"BT (a \\( 20%) Tj ET", b"% (\nBT (Text) Tj ET"])
def test_percent_sign_in_a_string_is_no_comment(tmp_path, inhalt):
    with fitz.open(_pdf(tmp_path / "quelle.pdf")) as doc:
        loose = doc.get_new_xref()
        doc.update_object(loose, "<<>>")
        doc.update_stream(loose, inhalt, new=True)
        doc.save(tmp_path / "in.pdf")
    assert has_unlinked_text(str(tmp_path / "in.pdf"))


def test_nested_brackets_do_not_keep_replacement_text(tmp_path):
    def add(doc, page):
        page.insert_text((60, 300), "Sichtbar", fontsize=12)
        xref = page.get_contents()[-1]
        doc.update_stream(xref, f"/Span <</ActualText (Frau ({NAME}) hier)>> BDC\n".encode()
                          + doc.xref_stream(xref) + b"\nEMC")

    source, target = _pdf(tmp_path / "in.pdf", add), tmp_path / "out.pdf"
    assert batch_redact(source, target).success
    assert "Frau (" not in _everything(target) and "Sichtbar" in _everything(target)


def test_ordinary_file_is_not_reported(tmp_path):
    source = _pdf(tmp_path / "in.pdf", lambda _doc, page: (_comment(page), _field(page)))
    with fitz.open(source) as doc:
        doc[0].insert_text((60, 600), "Nachtrag")
        doc.saveIncr()
    assert not has_unlinked_text(str(source))
    assert "1.0.2" not in batch_redact(source, tmp_path / "out.pdf").details["hinweis"]


def test_dialog_warns_and_cleans_without_a_selected_match(tmp_path, old_redaction, monkeypatch):
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

    from gui.dialogs.redaction_dialog import RedactionDialog

    app = QApplication.instance() or QApplication([])
    shown, target = [], tmp_path / "neu.pdf"
    for kind in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, kind, lambda _p, title, text, *a: shown.append(title))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    dialog = RedactionDialog(initial_file=str(old_redaction))
    try:
        dialog._on_scan()
        assert shown == ["Nicht mehr angezeigter Text"] and dialog._btn_redact.isEnabled()
        dialog._on_redact()
        assert shown[1:] == ["Erfolg"] and NAME not in _everything(target)
        dialog._input_path.setText(str(target))
        assert not dialog._btn_redact.isEnabled()
        dialog._on_scan()
        assert len(shown) == 2 and not dialog._btn_redact.isEnabled()
    finally:
        dialog.close()
        app.processEvents()


def test_failure_names_its_reason(tmp_path, monkeypatch):
    from core.redaction import detector

    def broken(_doc):
        raise ValueError("Beispielgrund")

    monkeypatch.setattr(detector, "_remove_hidden_content", broken)
    result = batch_redact(_pdf(tmp_path / "in.pdf"), tmp_path / "out.pdf")
    assert not result.success and "Beispielgrund" in result.error
