"""
LinOS Settings - Interactive Multi-Monitor Arrangement Canvas
Allows users to visually position, re-order, drag, and magnetically snap displays.
"""

from PySide6.QtWidgets import QWidget, QFrame, QVBoxLayout, QLabel
from PySide6.QtCore import Qt, Signal, QPoint, QRect, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont


class DisplayArrangementCanvas(QWidget):
    """
    Interactive multi-monitor layout canvas with drag-and-drop and magnetic edge snapping.
    """
    display_selected = Signal(str)
    arrangement_changed = Signal()

    def __init__(self, displays_data: list, parent=None):
        super().__init__(parent)
        self.displays = displays_data
        self.selected_id = displays_data[0]["id"] if displays_data else ""
        self._dragging_id = None
        self._drag_start_pos = QPoint()
        self._drag_start_item_pos = QPoint()
        self._snap_guide_x = None
        self._snap_guide_y = None

        self.setFixedHeight(220)
        self.setMouseTracking(True)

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

        # Background grid
        w = self.width()
        h = self.height()
        painter.setPen(QPen(QColor(255, 255, 255, 25), 1))
        painter.setBrush(QColor(15, 23, 42, 180))
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 6, 6)

        # Draw grid dots
        painter.setPen(QPen(QColor(255, 255, 255, 18), 1.5))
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
            name_txt = disp.get("name", "Ekran")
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
                badge_rect = QRectF(dx + 6, dy + 6, 52, 14)
                painter.drawRoundedRect(badge_rect, 3, 3)
                painter.setPen(QColor("#ffffff"))
                font_badge = QFont(self.font().family(), 7, QFont.Bold)
                painter.setFont(font_badge)
                painter.drawText(badge_rect, Qt.AlignCenter, "ANA EKRAN")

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
                self.setCursor(Qt.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event):
        if self._dragging_id:
            delta = event.pos() - self._drag_start_pos
            target_disp = next((d for d in self.displays if d["id"] == self._dragging_id), None)
            if target_disp:
                new_x = max(10, min(self.width() - target_disp.get("width", 150) - 10, self._drag_start_item_pos.x() + delta.x()))
                new_y = max(10, min(self.height() - target_disp.get("height", 90) - 10, self._drag_start_item_pos.y() + delta.y()))

                # Magnetic Snapping to other displays
                snap_threshold = 12
                self._snap_guide_x = None
                self._snap_guide_y = None

                for other in self.displays:
                    if other["id"] == self._dragging_id:
                        continue
                    ox, oy = other.get("x", 40), other.get("y", 40)
                    ow, oh = other.get("width", 150), other.get("height", 90)

                    # Snap right edge of target to left edge of other
                    if abs((new_x + target_disp["width"]) - ox) < snap_threshold:
                        new_x = ox - target_disp["width"]
                        self._snap_guide_x = ox
                    # Snap left edge of target to right edge of other
                    elif abs(new_x - (ox + ow)) < snap_threshold:
                        new_x = ox + ow
                        self._snap_guide_x = ox + ow

                    # Snap top edge
                    if abs(new_y - oy) < snap_threshold:
                        new_y = oy
                        self._snap_guide_y = oy
                    # Snap bottom edge
                    elif abs((new_y + target_disp["height"]) - (oy + oh)) < snap_threshold:
                        new_y = oy + oh - target_disp["height"]
                        self._snap_guide_y = oy + oh

                target_disp["x"] = new_x
                target_disp["y"] = new_y
                self.update()
                self.arrangement_changed.emit()
            event.accept()
        else:
            disp = self._get_display_at(event.pos())
            self.setCursor(Qt.OpenHandCursor if disp else Qt.ArrowCursor)

    def mouseReleaseEvent(self, event):
        if self._dragging_id:
            self._dragging_id = None
            self._snap_guide_x = None
            self._snap_guide_y = None
            self.setCursor(Qt.ArrowCursor)
            self.update()
            event.accept()
