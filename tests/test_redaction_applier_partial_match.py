#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests für RedactionApplier.redact_pdf() — Statistik über nicht gefundene Treffer.

Bugfix (Review 2026-07-23, P0 Privacy):
    page.search_for(match.text) findet Treffer mit internen Leerzeichen oder
    Zeilenumbrüchen (z.B. IBAN "DE89 3704 ...") häufig NICHT. Bisher gab
    redact_pdf() in diesem Fall trotzdem `True` zurück, obwohl der Treffer im
    Ergebnis-PDF ungeschwärzt blieb -- ein stiller PII-Leak. Jetzt zählt
    RedactionApplier mit, wie viele Treffer tatsächlich lokalisiert wurden,
    und stellt das Ergebnis über `last_redaction_stats` sowie eine
    Logger-Warnung bereit.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _make_match(text, page=1):
    from core.redaction.detector import Match, SensitiveType
    return Match(text=text, start=0, end=len(text), type=SensitiveType.CUSTOM,
                 confidence=100.0, page=page)


class TestRedactionApplierPartialMatch(unittest.TestCase):

    def setUp(self):
        import fitz
        from core.redaction.detector import RedactionApplier

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = str(Path(tmp.name) / "input.pdf")
        self.dst = str(Path(tmp.name) / "output.pdf")
        doc = fitz.open()
        doc.new_page().insert_text((60, 80), "max@example.com und a@b.de")
        doc.save(self.src)
        doc.close()
        self.applier = RedactionApplier()
        self.applier._logger = MagicMock()

    def test_missed_match_is_counted_and_logged(self):
        """Ein Treffer ohne Fundstelle wird als 'missed' gezählt und geloggt,
        das Gesamtergebnis bleibt aber True (Datei wurde geschrieben)."""
        matches = [_make_match("max@example.com"), _make_match("DE89 3704 0044 0532 0130 00")]

        self.assertTrue(self.applier.redact_pdf(self.src, self.dst, matches))
        self.assertEqual(self.applier.last_redaction_stats, {"total": 2, "redacted": 1, "missed": 1})
        self.applier._logger.warning.assert_called_once()
        self.assertTrue(Path(self.dst).exists())

    def test_all_matches_found_reports_zero_missed(self):
        """Wenn alle Treffer lokalisiert werden, bleibt 'missed' bei 0 und es
        wird keine Warnung geloggt."""
        matches = [_make_match("max@example.com"), _make_match("a@b.de")]

        self.assertTrue(self.applier.redact_pdf(self.src, self.dst, matches))
        self.assertEqual(self.applier.last_redaction_stats, {"total": 2, "redacted": 2, "missed": 0})
        self.applier._logger.warning.assert_not_called()

    def test_stats_reset_on_each_call(self):
        """last_redaction_stats wird bei jedem Aufruf frisch berechnet, nicht
        über mehrere redact_pdf()-Aufrufe hinweg akkumuliert."""
        self.applier.redact_pdf(self.src, self.dst, [_make_match("fehlt")])
        self.applier.redact_pdf(self.src, self.dst, [_make_match("max@example.com"), _make_match("a@b.de")])

        self.assertEqual(self.applier.last_redaction_stats, {"total": 2, "redacted": 2, "missed": 0})


if __name__ == "__main__":
    unittest.main()
