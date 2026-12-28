#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DokuZen Pro - Signatur-Overlay-Dialog
=======================================
Bild (PNG/JPG) als Unterschrift auf einer PDF-Seite platzieren.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox,
    QFormLayout, QPushButton, QLabel, QLineEdit,
    QSpinBox, QDoubleSpinBox, QCheckBox, QFileDialog,
    QMessageBox, QWidget, QComboBox
)
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPixmap

from utils.logger import LoggerMixin
from core.pdf.signature import SignatureOverlay, PYMUPDF_AVAILABLE
from gui.widgets.pdf_page_view import PdfPageView
from translator import tr


# Voreingestellte Positionen (werden beim Anwenden auf die tatsächliche
# Seitengröße skaliert; Werte in PDF-Punkten, Basis A4 595 × 842)
_PRESETS = {
    "Unten links (Standard)": {"x": 50.0, "y_from_bottom": 100.0},
    "Unten Mitte":             {"x": None,  "y_from_bottom": 100.0},   # x wird berechnet
    "Unten rechts":            {"x": None,  "y_from_bottom": 100.0},   # x wird berechnet
    "Benutzerdefiniert":       None,
}


class SignatureOverlayDialog(QDialog, LoggerMixin):
    """
    Dialog zum Einbetten einer Signatur-Grafik (PNG/JPG) in ein PDF.

    Der Nutzer wählt:
    - Eingabe-PDF und Signatur-Bild
    - Zielseite (1-basiert)
    - Position: Voreinstellung, Klick oder Ziehen in der Seitenansicht, Zahlenwerte
    - Breite und Höhe (in PDF-Punkten; A4 = ca. 595 × 842 pt)
    - Ob das Seitenverhältnis des Bildes beibehalten werden soll
    - Ausgabe-PDF
    """

    def __init__(self, parent=None, pdf_path: Optional[str] = None):
        super().__init__(parent)
        self._setup_ui()
        if pdf_path:
            self._input_pdf.setText(pdf_path)
            self._suggest_output(pdf_path)

    # ------------------------------------------------------------------
    # UI-Aufbau
    # ------------------------------------------------------------------

    def _setup_ui(self):
        """Erstellt alle Bedienelemente."""
        self.setWindowTitle("Signatur-Overlay einbetten")
        self.setMinimumSize(880, 600)
        self.resize(1080, 720)

        columns = QHBoxLayout(self)
        layout = QVBoxLayout()
        columns.addLayout(layout, 2)
        preview = QVBoxLayout()
        columns.addLayout(preview, 3)
        self._page_view = PdfPageView()
        preview.addWidget(self._page_view)
        self._placement_label = QLabel()
        self._placement_label.setWordWrap(True)
        preview.addWidget(self._placement_label)

        # --- Dateien ---
        files_group = QGroupBox("Dateien")
        files_form = QFormLayout(files_group)

        # Eingabe-PDF
        pdf_row = QHBoxLayout()
        self._input_pdf = QLineEdit()
        self._input_pdf.setPlaceholderText("PDF auswählen …")
        self._input_pdf.textChanged.connect(self._update_page_count)
        pdf_row.addWidget(self._input_pdf)
        btn_pdf = QPushButton("…")
        btn_pdf.setFixedWidth(30)
        btn_pdf.clicked.connect(self._browse_input_pdf)
        pdf_row.addWidget(btn_pdf)
        files_form.addRow("Eingabe-PDF:", pdf_row)

        # Signatur-Bild
        sig_row = QHBoxLayout()
        self._input_sig = QLineEdit()
        self._input_sig.setPlaceholderText("Signaturbild (PNG / JPG) auswählen …")
        sig_row.addWidget(self._input_sig)
        btn_sig = QPushButton("…")
        btn_sig.setFixedWidth(30)
        btn_sig.clicked.connect(self._browse_signature)
        sig_row.addWidget(btn_sig)
        files_form.addRow("Signatur-Bild:", sig_row)

        # Zielseite
        self._page_spin = QSpinBox()
        self._page_spin.setRange(1, 9999)
        self._page_spin.setValue(1)
        self._page_count_label = QLabel("(PDF noch nicht geladen)")
        page_row = QHBoxLayout()
        page_row.addWidget(self._page_spin)
        page_row.addWidget(self._page_count_label)
        page_row.addStretch()
        files_form.addRow("Zielseite:", page_row)

        layout.addWidget(files_group)

        # --- Position & Größe ---
        pos_group = QGroupBox("Position && Größe  (1 Punkt ≈ 1/72 Zoll; A4 ≈ 595 × 842 pt)")
        pos_form = QFormLayout(pos_group)

        # Voreinstellung
        self._preset_combo = QComboBox()
        self._preset_combo.addItems(list(_PRESETS.keys()))
        self._preset_combo.currentTextChanged.connect(self._on_preset_changed)
        pos_form.addRow("Voreinstellung:", self._preset_combo)

        # X
        self._x_spin = QDoubleSpinBox()
        self._x_spin.setRange(0.0, 5000.0)
        self._x_spin.setValue(50.0)
        self._x_spin.setSuffix(" pt")
        self._x_spin.setDecimals(1)
        pos_form.addRow("X (von links):", self._x_spin)

        # Y
        self._y_auto_check = QCheckBox("Automatisch (50 pt vom unteren Seitenrand)")
        self._y_auto_check.setChecked(True)
        self._y_auto_check.stateChanged.connect(self._on_y_auto_changed)
        pos_form.addRow("Y (von oben):", self._y_auto_check)

        self._y_spin = QDoubleSpinBox()
        self._y_spin.setRange(0.0, 5000.0)
        self._y_spin.setValue(720.0)
        self._y_spin.setSuffix(" pt")
        self._y_spin.setDecimals(1)
        self._y_spin.setEnabled(False)
        pos_form.addRow("", self._y_spin)

        # Breite
        self._width_spin = QDoubleSpinBox()
        self._width_spin.setRange(10.0, 2000.0)
        self._width_spin.setValue(200.0)
        self._width_spin.setSuffix(" pt")
        self._width_spin.setDecimals(1)
        pos_form.addRow("Breite:", self._width_spin)

        # Höhe
        self._height_spin = QDoubleSpinBox()
        self._height_spin.setRange(5.0, 2000.0)
        self._height_spin.setValue(80.0)
        self._height_spin.setSuffix(" pt")
        self._height_spin.setDecimals(1)
        pos_form.addRow("Höhe:", self._height_spin)

        # Seitenverhältnis
        self._aspect_check = QCheckBox("Seitenverhältnis des Bildes beibehalten")
        self._aspect_check.setChecked(True)
        pos_form.addRow("", self._aspect_check)

        self._detect_existing_check = QCheckBox("Vorher prüfen, ob bereits eine Signatur vorhanden ist")
        self._detect_existing_check.setChecked(True)
        pos_form.addRow("", self._detect_existing_check)

        layout.addWidget(pos_group)

        # --- Ausgabe ---
        output_group = QGroupBox("Ausgabe")
        output_form = QFormLayout(output_group)

        out_row = QHBoxLayout()
        self._output_pdf = QLineEdit()
        self._output_pdf.setPlaceholderText("Ausgabe-PDF …")
        out_row.addWidget(self._output_pdf)
        btn_out = QPushButton("…")
        btn_out.setFixedWidth(30)
        btn_out.clicked.connect(self._browse_output_pdf)
        out_row.addWidget(btn_out)
        output_form.addRow("Ausgabe-PDF:", out_row)

        layout.addWidget(output_group)

        # --- Hinweis ---
        hint = QLabel(
            "Hinweis: PNG-Bilder mit transparentem Hintergrund werden "
            "korrekt übertragen. Das Original-PDF bleibt unverändert."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666; font-size: 11px; padding: 4px;")
        layout.addWidget(hint)

        layout.addStretch()

        # --- Buttons ---
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton("Abbrechen")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)
        self._btn_apply = QPushButton("Signatur einbetten")
        self._btn_apply.setStyleSheet("font-weight: bold; padding: 6px 16px;")
        self._btn_apply.clicked.connect(self._on_apply)
        btn_row.addWidget(self._btn_apply)
        layout.addLayout(btn_row)

        # Initialen Preset-Zustand anwenden
        self._on_preset_changed(self._preset_combo.currentText())

        for spin in (self._x_spin, self._y_spin, self._width_spin, self._height_spin):
            spin.valueChanged.connect(self._refresh_placement)
        self._aspect_check.toggled.connect(self._refresh_placement)
        self._y_auto_check.toggled.connect(self._refresh_placement)
        self._input_sig.textChanged.connect(self._on_signature_changed)
        self._page_spin.valueChanged.connect(self._show_page)
        self._page_view.placed.connect(self._on_placed)
        self._page_view.page_step.connect(self._page_spin.stepBy)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _browse_input_pdf(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Eingabe-PDF wählen", "", "PDF-Dateien (*.pdf)"
        )
        if path:
            self._input_pdf.setText(path)
            self._suggest_output(path)

    def _suggest_output(self, path: str):
        """Schlägt eine Ausgabedatei neben dem Original vor."""
        self._output_pdf.setText(str(Path(path).with_name(f"{Path(path).stem}_signiert.pdf")))

    def _browse_signature(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Signaturbild wählen", "",
            "Bildformate (*.png *.jpg *.jpeg);;PNG (*.png);;JPEG (*.jpg *.jpeg)"
        )
        if path:
            self._input_sig.setText(path)

    def _browse_output_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Ausgabe-PDF wählen", "", "PDF-Dateien (*.pdf)"
        )
        if path:
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            self._output_pdf.setText(path)

    def _update_page_count(self):
        """Aktualisiert die Seitenanzahl-Anzeige nach PDF-Auswahl."""
        pdf_path = self._input_pdf.text().strip()
        if not pdf_path or not Path(pdf_path).is_file():
            self._page_count_label.setText("(PDF noch nicht geladen)")
            self._show_page()
            return
        if not PYMUPDF_AVAILABLE:
            return
        try:
            import fitz
            doc = fitz.open(pdf_path)
            count = doc.page_count
            doc.close()
            self._page_count_label.setText(f"von {count} Seite(n)")
            self._page_spin.setMaximum(count)
        except Exception:
            self._page_count_label.setText("(Fehler beim Lesen)")
        self._show_page()

    def _on_y_auto_changed(self, state: int):
        """Aktiviert/Deaktiviert den Y-Spinner je nach Auto-Checkbox."""
        self._y_spin.setEnabled(not self._y_auto_check.isChecked())

    def _on_preset_changed(self, preset_name: str):
        """Reagiert auf Voreinstellungs-Wechsel."""
        is_custom = preset_name == "Benutzerdefiniert"
        self._x_spin.setEnabled(is_custom)
        self._y_auto_check.setEnabled(is_custom)
        self._y_spin.setEnabled(is_custom and not self._y_auto_check.isChecked())

        if not is_custom:
            preset = _PRESETS.get(preset_name)
            if preset and preset.get("x") is not None:
                self._x_spin.setValue(preset["x"])
        self._refresh_placement()

    def _resolve_position(
        self, page_width: float, page_height: float, sig_width: float, sig_height: float
    ):
        """
        Berechnet x, y aus der gewählten Voreinstellung und der Seitengröße.

        Returns:
            Tuple (x, y) in PDF-Punkten
        """
        preset_name = self._preset_combo.currentText()
        y_from_bottom = 100.0  # Standard-Abstand vom Seitenrand

        if preset_name == "Benutzerdefiniert":
            x = self._x_spin.value()
            y = None if self._y_auto_check.isChecked() else self._y_spin.value()
            return x, y

        preset = _PRESETS.get(preset_name, {})
        bottom_offset = preset.get("y_from_bottom", y_from_bottom) if preset else y_from_bottom
        y = page_height - sig_height - bottom_offset

        if preset_name == "Unten links (Standard)":
            x = 50.0
        elif preset_name == "Unten Mitte":
            x = (page_width - sig_width) / 2.0
        elif preset_name == "Unten rechts":
            x = page_width - sig_width - 50.0
        else:
            x = 50.0

        return x, y

    def _placement(self) -> QRectF:
        """Rahmen der Signatur auf der angezeigten Seite, so wie sie eingebettet wird."""
        page_width, page_height = self._page_view.page_size()
        if not page_width:
            page_width, page_height = 595.0, 842.0
        width, height = self._width_spin.value(), self._height_spin.value()
        signature = self._input_sig.text().strip()
        if self._aspect_check.isChecked() and Path(signature).is_file():
            width, height = SignatureOverlay().fitted_size(signature, width, height)
        x, y = self._resolve_position(page_width, page_height, width, height)
        if y is None:
            y = page_height - height - 50.0
        return QRectF(x, y, width, height)

    def _refresh_placement(self):
        """Zeigt die eingestellte Position in der Seitenansicht."""
        frame = self._placement()
        self._page_view.set_frame(frame)
        if not self._page_view.page_size()[0]:
            self._placement_label.setText("")
        elif self._page_view.frame_is_on_page():
            self._placement_label.setText(
                f"{tr('Seite')} {self._page_spin.value()}: X {frame.x():.0f}, Y {frame.y():.0f}, "
                f"{frame.width():.0f} × {frame.height():.0f} pt")
        else:
            self._placement_label.setText(tr("Achtung: Der Rahmen liegt teilweise außerhalb der Seite."))

    def _show_page(self):
        path = self._input_pdf.text().strip()
        if Path(path).is_file():
            self._page_view.show_page(path, self._page_spin.value() - 1)
        else:
            self._page_view.clear()
        self._refresh_placement()

    def _on_signature_changed(self, path: str):
        self._page_view.set_content(QPixmap(path.strip()) if Path(path.strip()).is_file() else None)
        self._refresh_placement()

    def _on_placed(self, frame: QRectF):
        """Übernimmt eine in der Seitenansicht gewählte Stelle in die Zahlenfelder."""
        fields = (
            (self._x_spin, frame.x()), (self._y_spin, frame.y()),
            (self._width_spin, frame.width()), (self._height_spin, frame.height()),
        )
        self._preset_combo.setCurrentText("Benutzerdefiniert")
        self._y_auto_check.setChecked(False)
        for spin, value in fields:
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        self._refresh_placement()

    def _confirm_despite_hint(self, term: str) -> bool:
        """Ein Wort wie „Unterschrift“ steht auch über leeren Zeilen, daher entscheidet der Nutzer."""
        answer = QMessageBox.question(
            self, tr("Signatur bereits vorhanden?"),
            tr("Auf der Zielseite steht „{term}“. Vielleicht ist sie schon unterschrieben.").format(term=term)
            + "\n\n" + tr("Signatur trotzdem einfügen?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _on_apply(self):
        """Führt das Einbetten durch."""
        pdf_path = self._input_pdf.text().strip()
        sig_path = self._input_sig.text().strip()
        output_path = self._output_pdf.text().strip()

        # Eingabe-Validierung
        if not pdf_path:
            QMessageBox.warning(self, "Fehler", "Bitte eine Eingabe-PDF auswählen.")
            return
        if not Path(pdf_path).is_file():
            QMessageBox.warning(self, "Fehler", f"PDF nicht gefunden:\n{pdf_path}")
            return
        if not sig_path:
            QMessageBox.warning(self, "Fehler", "Bitte ein Signaturbild auswählen.")
            return
        if not Path(sig_path).is_file():
            QMessageBox.warning(self, "Fehler", f"Signaturbild nicht gefunden:\n{sig_path}")
            return
        if not output_path:
            QMessageBox.warning(self, "Fehler", "Bitte einen Ausgabepfad angeben.")
            return

        page_index = self._page_spin.value() - 1  # 1-basiert → 0-basiert
        keep_aspect = self._aspect_check.isChecked()

        frame = self._placement()

        # Signatur einbetten
        self._btn_apply.setEnabled(False)
        self._btn_apply.setText("Einbetten …")

        overlay = SignatureOverlay()
        if self._detect_existing_check.isChecked():
            hint = overlay.detect_existing_signature(pdf_path, page_index=page_index)
            if hint.found and not self._confirm_despite_hint(hint.matched_term):
                self._btn_apply.setEnabled(True)
                self._btn_apply.setText("Signatur einbetten")
                return
        result = overlay.embed_signature_checked(
            pdf_path=pdf_path,
            signature_path=sig_path,
            output_path=output_path,
            page_index=page_index,
            x=frame.x(),
            y=frame.y(),
            width=frame.width(),
            height=frame.height(),
            keep_aspect=keep_aspect,
            skip_if_present=False,
        )

        self._btn_apply.setEnabled(True)
        self._btn_apply.setText("Signatur einbetten")

        if result.success:
            QMessageBox.information(
                self, "Erfolg",
                f"Signatur wurde erfolgreich eingebettet.\n\nDatei: {output_path}"
            )
            self.accept()
        else:
            QMessageBox.critical(
                self, "Fehler",
                "Signatur konnte nicht eingebettet werden.\n"
                "Bitte Protokoll (logs/dokuzen.log) prüfen."
            )
