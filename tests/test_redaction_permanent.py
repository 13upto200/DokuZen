# -*- coding: utf-8 -*-
"""Geschwärzte Daten dürfen in keinem Objekt der gespeicherten PDF übrig bleiben (T-20261223-522822801)."""
import sys
from pathlib import Path

import pytest

fitz = pytest.importorskip("fitz")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.redaction.detector import Match, RedactionApplier, SensitiveType  # noqa: E402

GEHEIM = ["Erika Beispielfrau", "DE02120300000000202051", "erika@beispiel.test"]


def _quelle(pfad):
    doc = fitz.open()
    seite = doc.new_page()
    for i, text in enumerate([*GEHEIM, "Dieser Satz bleibt."]):
        seite.insert_text((60, 80 + 30 * i), text, fontsize=14)
    doc.set_metadata({"title": f"Akte {GEHEIM[0]}"})
    doc.save(str(pfad))
    doc.close()
    return str(pfad)


def _reste(pfad):
    """Durchsucht jedes Objekt der Datei, auch nicht mehr verknüpfte, und die Metadaten."""
    doc = fitz.open(str(pfad))
    roh = str(doc.metadata) + doc.get_xml_metadata()
    for xref in range(1, doc.xref_length()):
        roh += doc.xref_object(xref) + (doc.xref_stream(xref) or b"").decode("latin-1").lower()
    text = "".join(seite.get_text() for seite in doc)
    doc.close()
    funde = [g for g in GEHEIM if g in roh + text or g.lower() in roh or g.encode("latin-1").hex() in roh]
    return funde, text


def _matches():
    return [Match(text=g, start=0, end=len(g), type=SensitiveType.CUSTOM, confidence=100.0, page=1) for g in GEHEIM]


@pytest.mark.parametrize("in_place", [False, True])
def test_redacted_data_is_gone_from_file(tmp_path, in_place):
    quelle = _quelle(tmp_path / "quelle.pdf")
    ziel = quelle if in_place else str(tmp_path / "ziel.pdf")
    assert RedactionApplier().redact_pdf(quelle, ziel, _matches())
    funde, text = _reste(ziel)
    assert funde == []
    assert "Dieser Satz bleibt." in text


def test_check_detects_plain_save(tmp_path):
    """Negativkontrolle: Ohne Bereinigung findet die Prüfung die Reste."""
    doc = fitz.open(_quelle(tmp_path / "quelle.pdf"))
    for g in GEHEIM:
        for rect in doc[0].search_for(g):
            doc[0].add_redact_annot(rect)
    doc[0].apply_redactions()
    doc.save(str(tmp_path / "alt.pdf"))
    doc.close()
    assert _reste(tmp_path / "alt.pdf")[0] == GEHEIM
