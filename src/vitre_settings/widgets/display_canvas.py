"""
Vitre Settings - Interactive Multi-Monitor Arrangement Canvas
Allows users to visually position, re-order, drag, and magnetically snap displays.
"""

from PySide6.QtWidgets import QWidget, QFrame, QVBoxLayout, QLabel
from PySide6.QtCore import Qt, Signal, QPoint, QRect, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from src.vitre_settings.theme_helper import get_theme_tokens
from src.vitre_locales import _


class DisplayArrangementCanvas(QWidget):
    """
    Interactive multi-monitor layout canvas with drag-and-drop and magnetic edge snapping.
    """
    display_selected = Signal(str)
    arrangement_changed = Signal()

    def __init__(self, displays_data: list, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.displays = displays_data
        self.selected_id = displays_data[0]["id"] if displays_data else ""
        self._dragging_id = None
        self._drag_start_pos = QPoint()
        self._drag_start_item_pos = QPoint()
        self._snap_guide_x = None
        self._snap_guide_y = None

        self.setFixedHeight(220)
        self.setMouseTracking(True)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.update()

    def set_displays(self, displays: list, selected_id: str = ""):
        self.displays = displays
        if selected_id:
            self.selected_id = selected_id
        self.update()

    def set_selected(self, disp_id: str):
        self.selected_id = disp_id
        self.update()
        self.display_selected.emit(disp_id)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # Background grid
        w = self.width()
        h = self.height()
        bg_col = QColor(241, 245, 249, 255) if is_light else QColor(15, 23, 42, 180)
        border_col = QColor(0, 0, 0, 30) if is_light else QColor(255, 255, 255, 25)
        dot_col = QColor(0, 0, 0, 20) if is_light else QColor(255, 255, 255, 18)

        painter.setPen(QPen(border_col, 1))
        painter.setBrush(bg_col)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 8, 8)

        # Draw grid dots
        painter.setPen(QPen(dot_col, 1.5))
        for x in range(16, w - 8, 16):
            for y in range(16, h - 8, 16):
                painter.drawPoint(x, y)

        # Draw magnetic snap guide lines
        if self._snap_guide_x is not None:
            painter.setPen(QPen(QColor("#38bdf8"), 2, Qt.DashLine))
            painter.drawLine(self._snap_guide_x, 0, self._snap_guide_x, h)

        if self._snap_guide_y is not None:
            painter.setPen(QPen(QColor("#38bdf8"), 2, Qt.DashLine))
            painter.drawLine(0, self._snap_guide_y, w, self._snap_guide_y)

        # Draw display blocks
        for disp in self.displays:
            dx = disp.get("x", 40)
            dy = disp.get("y", 40)
            dw = disp.get("width", 150)
            dh = disp.get("height", 90)
            is_selected = (disp["id"] == self.selected_id)
            is_primary = disp.get("isPrimary", False)

            rect = QRectF(dx, dy, dw, dh)

            # Block background
            bg_color = QColor("#2563eb") if is_selected else QColor("#3b82f6")
            border_color = QColor("#ffffff") if is_selected else QColor("#60a5fa")
            pen_width = 3.0 if is_selected else 1.5

            painter.setPen(QPen(border_color, pen_width))
            painter.setBrush(QBrush(bg_color))
            painter.drawRoundedRect(rect, 6, 6)

            # Top header stripe for external displays
            if disp.get("num", 1) >= 2:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(255, 255, 255, 70))
                painter.drawRoundedRect(QRectF(dx + 1, dy + 1, dw - 2, 6), 3, 3)

            # Display number
            painter.setPen(QColor("#ffffff"))
            font = QFont(self.font().family(), 24, QFont.Bold)
            painter.setFont(font)
            num_rect = QRectF(dx, dy + 10, dw, 36)
            painter.drawText(num_rect, Qt.AlignCenter, str(disp.get("num", 1)))

            # Display name
            font_small = QFont(self.font().family(), 9, QFont.DemiBold)
            painter.setFont(font_small)
            label_rect = QRectF(dx + 6, dy + dh - 36, dw - 12, 16)
            name_txt = disp.get("name") or _("Display")
            painter.drawText(label_rect, Qt.AlignCenter | Qt.TextSingleLine, name_txt)

            # Resolution & Hz
            font_micro = QFont(self.font().family(), 8)
            painter.setFont(font_micro)
            painter.setPen(QColor(255, 255, 255, 210))
            res_txt = f"{disp.get('resolution', '')} @ {disp.get('refreshRate', '')}"
            res_rect = QRectF(dx + 4, dy + dh - 18, dw - 8, 14)
            painter.drawText(res_rect, Qt.AlignCenter | Qt.TextSingleLine, res_txt)

            # Primary display badge
            if is_primary:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(0, 0, 0, 140))
                font_badge = QFont(self.font().family(), 7, QFont.Bold)
                painter.setFont(font_badge)
                fm = painter.fontMetrics()
                pri_txt = _("PRIMARY")
                bw = max(56, fm.horizontalAdvance(pri_txt) + 12)
                badge_rect = QRectF(dx + 6, dy + 6, bw, 15)
                painter.drawRoundedRect(badge_rect, 3, 3)
                painter.setPen(QColor("#ffffff"))
                painter.drawText(badge_rect, Qt.AlignCenter, pri_txt)

    def _get_display_at(self, pos: QPoint):
        for disp in reversed(self.displays):
            rect = QRect(disp.get("x", 40), disp.get("y", 40), disp.get("width", 150), disp.get("height", 90))
            if rect.contains(pos):
                return disp
        return None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            disp = self._get_display_at(event.pos())
            if disp:
                self.set_selected(disp["id"])
                self._dragging_id = disp["id"]
                self._drag_start_pos = event.pos()
                self._drag_start_item_pos = QPoint(disp.get("x", 40), disp.get("y", 40))
            else:
                self._dragging_id = None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging_id and (event.buttons() & Qt.LeftButton):
            disp = next((d for d in self.displays if d["id"] == self._dragging_id), None)
            if disp:
                delta = event.pos() - self._drag_start_pos
                new_x = self._drag_start_item_pos.x() + delta.x()
                new_y = self._drag_start_item_pos.y() + delta.y()

                # Constrain inside canvas
                new_x = max(10, min(self.width() - disp.get("width", 150) - 10, new_x))
                new_y = max(10, min(self.height() - disp.get("height", 90) - 10, new_y))

                # Magnetic edge snapping against other monitors
                self._snap_guide_x = None
                self._snap_guide_y = None
                SNAP_THRESHOLD = 14

                for other in self.displays:
                    if other["id"] == disp["id"]:
                        continue
                    ox = other.get("x", 40)
                    oy = other.get("y", 40)
                    ow = other.get("width", 150)
                    oh = other.get("height", 90)

                    # Snap left to other right
                    if abs(new_x - (ox + ow)) < SNAP_THRESHOLD:
                        new_x = ox + ow
                        self._snap_guide_x = ox + ow
                    # Snap right to other left
                    elif abs((new_x + disp.get("width", 150)) - ox) < SNAP_THRESHOLD:
                        new_x = ox - disp.get("width", 150)
                        self._snap_guide_x = ox
                    # Snap top alignment
                    if abs(new_y - oy) < SNAP_THRESHOLD:
                        new_y = oy
                        self._snap_guide_y = oy
                    # Snap bottom alignment
                    elif abs((new_y + disp.get("height", 90)) - (oy + oh)) < SNAP_THRESHOLD:
                        new_y = (oy + oh) - disp.get("height", 90)
                        self._snap_guide_y = oy + oh

                disp["x"] = new_x
                disp["y"] = new_y
                self.update()
        else:
            # Change cursor if hovering over a block
            disp = self._get_display_at(event.pos())
            if disp:
                self.setCursor(Qt.OpenHandCursor)
            else:
                self.unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging_id:
            self._dragging_id = None
            self._snap_guide_x = None
            self._snap_guide_y = None
            self.update()
            self.arrangement_changed.emit()
        super().mouseReleaseEvent(event)
