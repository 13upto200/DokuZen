#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DokuZen Pro - Seitenansicht zum Platzieren
==========================================
Zeigt eine PDF-Seite und darauf einen Rahmen, den der Nutzer mit Maus oder
Pfeiltasten setzt. Koordinaten sind Punkte der angezeigten Seite, Ursprung oben links.
"""

from typing import Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from translator import tr

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # PyMuPDF legacy import name
    except ImportError:
        fitz = None

RENDER_PIXELS = 1600  # längste Seite des gerenderten Bildes
MIN_DRAG = 4  # Pixel, ab denen eine Mausbewegung als Ziehen gilt


class PdfPageView(QWidget):
    """Seitenvorschau mit verschiebbarem Rahmen."""

    FRAME, POINT, LINE, ELLIPSE = "frame", "point", "line", "ellipse"

    placed = Signal(QRectF)  # nur bei Änderung durch den Nutzer
    page_step = Signal(int)  # Bild auf/ab: -1 oder +1

    def __init__(self, parent=None):
        super().__init__(parent)
        self._page_image: Optional[QPixmap] = None
        self._page_size = (0.0, 0.0)
        self._frame: Optional[QRectF] = None
        self._content: Optional[QPixmap] = None
        self._shape = self.FRAME
        self._press: Optional[QPointF] = None
        self._grab: Optional[QPointF] = None  # Abstand Maus zu Rahmenecke beim Verschieben
        self._dragging = False
        self.setMinimumSize(300, 380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(tr("Seitenansicht"))
        self.setAccessibleDescription(tr(
            "Klicken setzt den Rahmen an diese Stelle, Ziehen verschiebt ihn oder zieht einen neuen auf. "
            "Pfeiltasten verschieben ihn, mit Umschalt in größeren Schritten."))
        self.setToolTip(self.accessibleDescription())

    def sizeHint(self) -> QSize:
        return QSize(480, 660)

    # -- Inhalt --------------------------------------------------------

    def show_page(self, path: str, index: int) -> bool:
        """Zeigt eine Seite; bei Fehlern bleibt die Ansicht leer."""
        self._page_image, self._page_size = None, (0.0, 0.0)
        try:
            with fitz.open(path) as doc:
                page = doc[index]
                width, height = page.rect.width, page.rect.height
                zoom = RENDER_PIXELS / max(width, height)
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
            self._page_image = QPixmap.fromImage(image.copy())
            self._page_size = (width, height)
        except Exception:  # fehlende, beschädigte oder geschützte Datei
            pass
        self.update()
        return self._page_image is not None

    def clear(self):
        self._page_image, self._page_size = None, (0.0, 0.0)
        self.update()

    def page_size(self) -> tuple:
        return self._page_size

    def set_frame(self, frame: Optional[QRectF], shape: str = FRAME):
        """Setzt den Rahmen; None blendet ihn aus. Löst kein `placed` aus."""
        self._frame = QRectF(frame) if frame is not None else None
        self._shape = shape
        self.update()

    def frame(self) -> Optional[QRectF]:
        return QRectF(self._frame) if self._frame is not None else None

    def set_content(self, pixmap: Optional[QPixmap]):
        """Bild, das im Rahmen erscheint (z. B. die Signatur)."""
        self._content = pixmap if pixmap is not None and not pixmap.isNull() else None
        self.update()

    def frame_is_on_page(self) -> bool:
        """False, wenn ein Teil des Rahmens außerhalb der Seite läge."""
        if self._frame is None or self._page_image is None:
            return True
        # Ecken einzeln: QRectF.contains() verneint einen Rahmen ohne Breite und Höhe, etwa eine Notiz.
        page = QRectF(0, 0, *self._page_size).adjusted(-0.5, -0.5, 0.5, 0.5)
        return page.contains(self._frame.topLeft()) and page.contains(self._frame.bottomRight())

    # -- Umrechnung ----------------------------------------------------

    def _scale(self) -> float:
        width, height = self._page_size
        if not width or not height:
            return 0.0
        return min((self.width() - 12) / width, (self.height() - 12) / height)

    def _page_area(self) -> QRectF:
        scale = self._scale()
        width, height = self._page_size[0] * scale, self._page_size[1] * scale
        return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

    def to_widget(self, point: QPointF) -> QPointF:
        return self._page_area().topLeft() + point * self._scale()

    def to_page(self, position: QPointF) -> QPointF:
        point = (position - self._page_area().topLeft()) / self._scale()
        return QPointF(min(max(point.x(), 0.0), self._page_size[0]), min(max(point.y(), 0.0), self._page_size[1]))

    # -- Eingaben ------------------------------------------------------

    def _editable(self) -> bool:
        return self._page_image is not None and self._frame is not None and self._scale() > 0

    def _move_to(self, corner: QPointF):
        """Verschiebt den Rahmen und hält ihn auf der Seite."""
        x = min(max(corner.x(), 0.0), max(self._page_size[0] - self._frame.width(), 0.0))
        y = min(max(corner.y(), 0.0), max(self._page_size[1] - self._frame.height(), 0.0))
        self._place(QRectF(x, y, self._frame.width(), self._frame.height()))

    def _place(self, frame: QRectF):
        self._frame = frame
        self.update()
        self.placed.emit(QRectF(frame))

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self._editable():
            super().mousePressEvent(event)
            return
        self._press = event.position()
        point = self.to_page(self._press)
        inside = self._frame.contains(point) and self._shape != self.POINT
        self._grab = point - self._frame.topLeft() if inside else None
        self._dragging = False

    def mouseMoveEvent(self, event):
        if self._press is None or not self._editable():
            super().mouseMoveEvent(event)
            return
        if not self._dragging and (event.position() - self._press).manhattanLength() < MIN_DRAG:
            return
        self._dragging = True
        point = self.to_page(event.position())
        if self._grab is not None:
            self._move_to(point - self._grab)
        elif self._shape == self.POINT:
            self._move_to(point)
        else:
            self._place(QRectF(self.to_page(self._press), point).normalized())

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            super().mouseReleaseEvent(event)
            return
        if not self._dragging and self._grab is None and self._editable():
            point = self.to_page(event.position())
            if self._shape != self.POINT:  # der Rahmen kommt mit seiner Mitte an die Stelle
                point -= QPointF(self._frame.width() / 2, self._frame.height() / 2)
            self._move_to(point)
        self._press = self._grab = None
        self._dragging = False

    def keyPressEvent(self, event):
        steps = {
            Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
            Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1),
        }
        if event.key() in steps and self._editable():
            size = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            dx, dy = steps[event.key()]
            self._move_to(self._frame.topLeft() + QPointF(dx * size, dy * size))
        elif event.key() in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            self.page_step.emit(-1 if event.key() == Qt.Key.Key_PageUp else 1)
        else:
            super().keyPressEvent(event)

    # -- Zeichnen ------------------------------------------------------

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), self.palette().mid())
        if self._page_image is None:
            painter.setPen(self.palette().text().color())
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                             tr("Keine Seite zum Anzeigen"))
            return
        area = self._page_area()
        painter.drawPixmap(area, self._page_image, QRectF(self._page_image.rect()))
        if self._frame is None:
            return
        frame = QRectF(self.to_widget(self._frame.topLeft()), self._frame.size() * self._scale())
        color = QColor("#1565c0") if self.frame_is_on_page() else QColor("#c62828")
        painter.setPen(QPen(color, 2, Qt.PenStyle.DashLine))
        if self._shape == self.POINT:
            corner = frame.topLeft()
            painter.setPen(QPen(color, 2))
            painter.drawLine(corner - QPointF(9, 0), corner + QPointF(9, 0))
            painter.drawLine(corner - QPointF(0, 9), corner + QPointF(0, 9))
        elif self._shape == self.LINE:
            painter.drawLine(frame.topLeft(), frame.bottomRight())
        elif self._shape == self.ELLIPSE:
            painter.drawEllipse(frame)
        else:
            if self._content is not None:
                painter.drawPixmap(frame, self._content, QRectF(self._content.rect()))
            else:
                painter.fillRect(frame, QColor(21, 101, 192, 40))
            painter.drawRect(frame)
