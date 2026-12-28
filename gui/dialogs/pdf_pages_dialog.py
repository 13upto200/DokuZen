#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DokuZen Pro - PDF Pages Dialog
===================================
Seitenverwaltung mit Drag & Drop und Thumbnails.
"""

from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFileDialog, QMessageBox,
    QMenu, QProgressDialog, QInputDialog, QGroupBox,
    QAbstractItemView
)
from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QAction, QIcon, QKeySequence, QPainter, QPen, QPixmap, QTransform

from core.pdf import page_arrangement
from core.pdf.page_arrangement import PageEntry
from translator import tr
from utils.logger import LoggerMixin

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False


class ThumbnailListWidget(QListWidget):
    """
    Seiten-Thumbnails, die sich mit der Maus umordnen lassen.

    Die Liste ordnet nichts selbst um, sondern meldet Zeilen und Ziel. So bleibt
    die Anordnung im Dialog die einzige Quelle für Anzeige und Datei.
    """

    pages_moved = Signal(list, int)  # gezogene Zeilen, Zielzeile (davor einfügen)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setIconSize(QSize(120, 170))
        self.setSpacing(10)
        self.setMovement(QListWidget.Movement.Static)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)

        # Drag & Drop
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self._target: Optional[int] = None

    def target_row(self, position: QPoint) -> int:
        """Zeile, vor der eine an `position` losgelassene Seite landet."""
        for row in range(self.count()):
            rect = self.visualItemRect(self.item(row))
            if position.y() > rect.bottom():
                continue
            if position.y() < rect.top() or position.x() < rect.center().x():
                return row
        return self.count()

    def _set_target(self, row: Optional[int]):
        self._target = row
        self.viewport().update()

    def dragEnterEvent(self, event):
        if event.source() is self:
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.source() is not self:
            event.ignore()
            return
        super().dragMoveEvent(event)  # rollt am Rand weiter
        self._set_target(self.target_row(event.position().toPoint()))
        event.accept()

    def dragLeaveEvent(self, event):
        super().dragLeaveEvent(event)
        self._set_target(None)

    def dropEvent(self, event):
        """Meldet das Ziel. Als Kopie beendet, damit Qt die gezogenen Einträge nicht entfernt."""
        self._set_target(None)
        if event.source() is not self:
            event.ignore()
            return
        rows = sorted(self.row(item) for item in self.selectedItems())
        target = self.target_row(event.position().toPoint())
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.stopAutoScroll()
        self.setState(QAbstractItemView.State.NoState)
        if rows:
            self.pages_moved.emit(rows, target)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._target is None or not self.count():
            return
        after_last = self._target >= self.count()
        rect = self.visualItemRect(self.item(self.count() - 1 if after_last else self._target))
        x = rect.right() + 4 if after_last else rect.left() - 4
        painter = QPainter(self.viewport())
        painter.setPen(QPen(self.palette().highlight().color(), 3))
        painter.drawLine(x, rect.top(), x, rect.bottom())


class PDFPagesDialog(QDialog, LoggerMixin):
    """
    Dialog zur Verwaltung von PDF-Seiten.

    Features:
    - Thumbnail-Übersicht aller Seiten
    - Umordnen mit der Maus, per Tastatur (Alt+Pfeil) oder über eine Zielposition
    - Seiten löschen, extrahieren, drehen
    - Seiten duplizieren
    - Mehrfachauswahl
    """

    def __init__(self, parent=None, pdf_path: str = None):
        super().__init__(parent)

        self._pdf_path: Optional[str] = None
        self._loaded_state: Optional[tuple] = None
        self._doc = None
        self._entries: List[PageEntry] = []  # Aktuelle Anordnung
        self._thumbnails: Dict[int, QPixmap] = {}  # Original-Index -> Vorschaubild

        self._setup_ui()

        if pdf_path:
            self._load_pdf(pdf_path)

    def _setup_ui(self):
        """Erstellt die UI."""
        self.setWindowTitle("PDF-Seiten verwalten")
        self.setMinimumSize(800, 600)
        self.resize(1000, 700)

        layout = QVBoxLayout(self)

        # Toolbar
        toolbar = QHBoxLayout()

        btn_open = QPushButton("PDF öffnen...")
        btn_open.clicked.connect(self._on_open)
        toolbar.addWidget(btn_open)

        self._pdf_label = QLabel("Keine PDF geladen")
        self._pdf_label.setStyleSheet("font-style: italic;")
        toolbar.addWidget(self._pdf_label)

        toolbar.addStretch()

        # Seiten-Info
        self._page_info = QLabel("")
        toolbar.addWidget(self._page_info)

        layout.addLayout(toolbar)

        # Thumbnail-Liste
        self._thumbnail_list = ThumbnailListWidget()
        self._thumbnail_list.pages_moved.connect(self._move_pages)
        self._thumbnail_list.setAccessibleName(tr("PDF-Seiten in neuer Reihenfolge"))
        self._thumbnail_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._thumbnail_list.customContextMenuRequested.connect(self._show_context_menu)
        self._thumbnail_list.itemSelectionChanged.connect(self._update_selection_info)
        layout.addWidget(self._thumbnail_list)

        self._list_actions = []
        for text, keys, handler in (
            (tr("Nach vorn"), "Alt+Left", lambda: self._shift_selected(-1)),
            (tr("Nach hinten"), "Alt+Right", lambda: self._shift_selected(1)),
            (tr("An Position verschieben..."), "Ctrl+M", self._move_to_position),
        ):
            action = QAction(text, self._thumbnail_list)
            action.setShortcut(QKeySequence(keys))
            action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
            action.triggered.connect(lambda _checked=False, run=handler: run())
            self._thumbnail_list.addAction(action)
            self._list_actions.append(action)

        # Aktions-Leiste
        actions_group = QGroupBox("Aktionen")
        actions_layout = QHBoxLayout(actions_group)

        for action, sign in zip(self._list_actions[:2], ("◀", "▶")):
            button = QPushButton(f"{sign} {action.text()}")
            button.setToolTip(action.shortcut().toString(QKeySequence.SequenceFormat.NativeText))
            button.clicked.connect(action.trigger)
            actions_layout.addWidget(button)

        btn_rotate_left = QPushButton("↺ Links drehen")
        btn_rotate_left.clicked.connect(lambda: self._rotate_selected(-90))
        actions_layout.addWidget(btn_rotate_left)

        btn_rotate_right = QPushButton("↻ Rechts drehen")
        btn_rotate_right.clicked.connect(lambda: self._rotate_selected(90))
        actions_layout.addWidget(btn_rotate_right)

        btn_delete = QPushButton("🗑 Löschen")
        btn_delete.clicked.connect(self._delete_selected)
        actions_layout.addWidget(btn_delete)

        btn_extract = QPushButton("📤 Extrahieren...")
        btn_extract.clicked.connect(self._extract_selected)
        actions_layout.addWidget(btn_extract)

        btn_duplicate = QPushButton("📋 Duplizieren")
        btn_duplicate.clicked.connect(self._duplicate_selected)
        actions_layout.addWidget(btn_duplicate)

        actions_layout.addStretch()

        # Auswahl-Info
        self._selection_label = QLabel("Keine Auswahl")
        actions_layout.addWidget(self._selection_label)

        layout.addWidget(actions_group)

        # Buttons unten
        btn_layout = QHBoxLayout()

        btn_reset = QPushButton("Zurücksetzen")
        btn_reset.clicked.connect(self._reset_changes)
        btn_layout.addWidget(btn_reset)

        btn_layout.addStretch()

        btn_save_as = QPushButton("Speichern unter...")
        btn_save_as.clicked.connect(self._save_as)
        btn_layout.addWidget(btn_save_as)

        btn_save = QPushButton("Speichern")
        btn_save.clicked.connect(self._save)
        btn_layout.addWidget(btn_save)

        btn_close = QPushButton("Schließen")
        btn_close.clicked.connect(self.reject)
        btn_layout.addWidget(btn_close)

        layout.addLayout(btn_layout)

    def _on_open(self):
        """Öffnet eine PDF-Datei."""
        path, _ = QFileDialog.getOpenFileName(
            self, "PDF öffnen", "",
            "PDF-Dateien (*.pdf)"
        )
        if path:
            self._load_pdf(path)

    def _load_pdf(self, path: str):
        """Lädt eine PDF-Datei."""
        if not PYMUPDF_AVAILABLE:
            QMessageBox.critical(self, "Fehler", "PyMuPDF nicht verfügbar!")
            return

        if not path or not Path(path).exists() or not Path(path).is_file():
            return

        try:
            state = self._file_state(path)
            doc = fitz.open(path)
            if doc.needs_pass:
                doc.close()
                QMessageBox.warning(self, tr("Kennwort erforderlich"), tr(
                    "Diese PDF ist mit einem Kennwort geschützt. Bitte zuerst eine Fassung ohne Kennwort speichern."))
                return

            # Vorherige schließen
            if self._doc is not None:
                self._doc.close()

            self._doc = doc
            self._pdf_path = path
            self._loaded_state = state
            self._pdf_label.setText(Path(path).name)

            # Reset
            self._thumbnails = {}
            self._show_entries(page_arrangement.original_order(len(self._doc)))

        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"PDF konnte nicht geladen werden:\n{e}")

    def _thumbnail(self, source: int) -> QPixmap:
        """Vorschaubild einer Originalseite, einmal gerendert."""
        if source not in self._thumbnails:
            page = self._doc[source]
            scale = 240 / max(page.rect.width, page.rect.height, 1)
            pixmap = QPixmap()
            pixmap.loadFromData(page.get_pixmap(matrix=fitz.Matrix(scale, scale)).tobytes("ppm"))
            self._thumbnails[source] = pixmap
        return self._thumbnails[source]

    def _render_missing(self, entries: List[PageEntry]):
        """Rendert fehlende Vorschaubilder; nach einem Abbruch bleiben die übrigen leer."""
        missing = sorted({entry.source for entry in entries} - self._thumbnails.keys())
        if not missing:
            return
        progress = QProgressDialog("Lade Vorschau...", "Abbrechen", 0, len(missing), self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        for i, source in enumerate(missing):
            if progress.wasCanceled():
                self._thumbnails.update(dict.fromkeys(missing[i:], QPixmap()))
                break
            progress.setValue(i)
            self._thumbnail(source)
        progress.setValue(len(missing))

    def _show_entries(self, entries: List[PageEntry], selected: Optional[List[int]] = None):
        """Übernimmt eine Anordnung und zeigt sie so, wie sie gespeichert würde."""
        if self._doc is None:
            return
        self._render_missing(entries)
        self._entries = list(entries)

        scroll = self._thumbnail_list.verticalScrollBar().value()
        self._thumbnail_list.clear()
        for number, entry in enumerate(entries, start=1):
            pixmap = self._thumbnail(entry.source)
            if entry.rotation and not pixmap.isNull():
                pixmap = pixmap.transformed(QTransform().rotate(entry.rotation))
            label = f"{tr('Seite')} {number}"
            original = f"{tr('Original')}: {entry.source + 1}"
            item = QListWidgetItem(QIcon(pixmap), f"{label}\n({original})" if entry.source + 1 != number else label)
            item.setData(Qt.ItemDataRole.UserRole, entry.source)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, f"{label}, {original}")
            page = self._doc[entry.source]
            item.setToolTip(f"{label} ({original})\n"
                            f"Größe: {page.rect.width:.0f} x {page.rect.height:.0f}")
            self._thumbnail_list.addItem(item)

        self._thumbnail_list.verticalScrollBar().setValue(scroll)
        self._select_rows(selected or [])
        self._update_page_info()

    def _select_rows(self, rows: List[int]):
        if rows:
            self._thumbnail_list.setCurrentRow(rows[0])
            self._thumbnail_list.scrollToItem(self._thumbnail_list.item(rows[0]))
        for row in rows:
            self._thumbnail_list.item(row).setSelected(True)
        self._update_selection_info()

    def _update_page_info(self):
        """Aktualisiert die Seiten-Info."""
        if self._doc is None:
            self._page_info.setText("")
            return

        self._page_info.setText(f"{len(self._entries)} Seiten (Original: {len(self._doc)})")

    def _update_selection_info(self):
        """Aktualisiert die Auswahl-Info."""
        selected = self._thumbnail_list.selectedItems()
        if selected:
            self._selection_label.setText(f"{len(selected)} Seite(n) ausgewählt")
        else:
            self._selection_label.setText("Keine Auswahl")

    def _move_pages(self, rows: List[int], target: int):
        """Verschiebt Seiten vor die Zielzeile."""
        self._show_entries(*page_arrangement.move(self._entries, rows, target))

    def _shift_selected(self, step: int):
        """Verschiebt die Auswahl um eine Stelle nach vorn oder hinten."""
        rows = self._selected_rows()
        if not rows:
            return
        target = rows[0] - 1 if step < 0 else rows[-1] + 2
        if 0 <= target <= len(self._entries):
            self._move_pages(rows, target)

    def _move_to_position(self):
        """Fragt nach der neuen Seitennummer der Auswahl."""
        rows = self._selected_rows()
        if not rows:
            return
        last = len(self._entries) - len(rows) + 1
        number, ok = QInputDialog.getInt(
            self, tr("An Position verschieben..."), tr("Neue Seitennummer:"), rows[0] + 1, 1, last)
        if ok:
            others = [row for row in range(len(self._entries)) if row not in rows]
            self._move_pages(rows, others[number - 1] if number <= len(others) else len(self._entries))

    def _show_context_menu(self, position):
        """Zeigt Kontextmenü."""
        item = self._thumbnail_list.itemAt(position)
        if not item:
            return

        menu = QMenu(self._thumbnail_list)

        menu.addActions(self._list_actions)
        menu.addSeparator()

        action_rotate_left = menu.addAction("↺ Nach links drehen")
        action_rotate_left.triggered.connect(lambda: self._rotate_selected(-90))

        action_rotate_right = menu.addAction("↻ Nach rechts drehen")
        action_rotate_right.triggered.connect(lambda: self._rotate_selected(90))

        menu.addSeparator()

        action_delete = menu.addAction("🗑 Löschen")
        action_delete.triggered.connect(self._delete_selected)

        action_extract = menu.addAction("📤 Extrahieren...")
        action_extract.triggered.connect(self._extract_selected)

        action_duplicate = menu.addAction("📋 Duplizieren")
        action_duplicate.triggered.connect(self._duplicate_selected)

        menu.addSeparator()

        action_goto = menu.addAction("Gehe zu Seite...")
        action_goto.triggered.connect(self._goto_page)

        menu.exec(self._thumbnail_list.mapToGlobal(position))

    def _selected_rows(self) -> List[int]:
        """Gibt die ausgewählten Zeilen in sichtbarer Reihenfolge zurück."""
        return sorted(self._thumbnail_list.row(item) for item in self._thumbnail_list.selectedItems())

    def _rotate_selected(self, angle: int):
        """Dreht ausgewählte Seiten."""
        rows = self._selected_rows()
        if rows:
            self._show_entries(page_arrangement.rotate(self._entries, rows, angle), rows)

    def _delete_selected(self):
        """Löscht ausgewählte Seiten."""
        rows = self._selected_rows()
        if not rows:
            return

        # Mindestens eine Seite muss bleiben
        if len(rows) >= len(self._entries):
            QMessageBox.warning(self, "Fehler", "Mindestens eine Seite muss erhalten bleiben!")
            return

        reply = QMessageBox.question(
            self, "Seiten löschen",
            f"{len(rows)} Seite(n) wirklich löschen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self._show_entries(page_arrangement.remove(self._entries, rows))

    def _extract_selected(self):
        """Extrahiert ausgewählte Seiten in neue PDF."""
        rows = self._selected_rows()
        if not rows:
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Seiten extrahieren", "",
            "PDF-Dateien (*.pdf)"
        )

        if not path:
            return

        if self._is_source(path):
            QMessageBox.warning(self, "Fehler", tr("Bitte eine andere Datei als das Original wählen."))
            return

        try:
            self._require_unchanged()
            page_arrangement.extract_pages(self._pdf_path, [self._entries[row] for row in rows], path)

            QMessageBox.information(
                self, "Extrahiert",
                f"{len(rows)} Seite(n) extrahiert nach:\n{path}"
            )

        except Exception as e:
            QMessageBox.critical(self, "Fehler", str(e))

    @staticmethod
    def _file_state(path: str) -> tuple:
        stat = Path(path).stat()
        return stat.st_mtime_ns, stat.st_size

    def _require_unchanged(self):
        """Die Anordnung gilt nur für die Seiten, die beim Öffnen in der Datei standen."""
        if self._file_state(self._pdf_path) != self._loaded_state:
            raise ValueError(tr(
                "Die PDF wurde inzwischen außerhalb dieses Fensters geändert. "
                "Bitte erneut öffnen und die Seiten neu anordnen."))

    def _is_source(self, path: str) -> bool:
        return bool(self._pdf_path) and Path(path).resolve() == Path(self._pdf_path).resolve()

    def _duplicate_selected(self):
        """Dupliziert ausgewählte Seiten."""
        rows = self._selected_rows()
        if rows:
            self._show_entries(*page_arrangement.duplicate(self._entries, rows))

    def _goto_page(self):
        """Springt zu einer bestimmten Seite."""
        if self._doc is None:
            return

        page_num, ok = QInputDialog.getInt(
            self, "Gehe zu Seite",
            "Seitennummer:",
            1, 1, len(self._entries)
        )

        if ok:
            self._thumbnail_list.clearSelection()
            self._select_rows([page_num - 1])

    def _reset_changes(self):
        """Setzt alle Änderungen zurück."""
        if self._doc is None:
            return

        reply = QMessageBox.question(
            self, "Zurücksetzen",
            "Alle Änderungen verwerfen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self._show_entries(page_arrangement.original_order(len(self._doc)))

    def _save(self):
        """Speichert Änderungen in Original-Datei."""
        if not self._pdf_path:
            return

        reply = QMessageBox.question(
            self, "Speichern",
            f"Original-Datei überschreiben?\n{self._pdf_path}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self._save_to_file(self._pdf_path)

    def _save_as(self):
        """Speichert unter neuem Namen."""
        if self._doc is None:
            return

        default_name = ""
        if self._pdf_path:
            p = Path(self._pdf_path)
            default_name = f"{p.stem}_bearbeitet.pdf"

        path, _ = QFileDialog.getSaveFileName(
            self, "Speichern unter", default_name,
            "PDF-Dateien (*.pdf)"
        )

        if path:
            self._save_to_file(path)

    def _save_to_file(self, path: str):
        """Speichert die bearbeitete PDF."""
        # BUGSWEEP-34 (KRIT): in Temp-Datei schreiben statt direkt nach `path`. Bei In-Place-Save
        # ist `path` die Datei, die self._doc noch GEOEFFNET haelt; tmp + atomarer Replace loest das.
        tmp = Path(str(path) + ".tmp")
        same = self._is_source(path)
        try:
            self._require_unchanged()
            page_arrangement.save_arranged(self._pdf_path, self._entries, str(tmp))

            # Bei In-Place-Save das offene Quell-Dokument schließen (gibt das File-Handle frei),
            # dann atomar ersetzen. closeEvent toleriert self._doc == None.
            if same and self._doc is not None:
                self._doc.close()
                self._doc = None
            tmp.replace(path)

        except Exception as e:
            tmp.unlink(missing_ok=True)
            if self._doc is None:  # Original ist unverändert: weiterarbeiten statt alles zu verlieren
                self._doc = fitz.open(self._pdf_path)
            QMessageBox.critical(self, "Fehler", str(e))
            return

        QMessageBox.information(
            self, "Gespeichert",
            f"PDF gespeichert:\n{path}"
        )
        self.accept()

    def closeEvent(self, event):
        """Cleanup beim Schließen."""
        if self._doc is not None:
            self._doc.close()
        super().closeEvent(event)
