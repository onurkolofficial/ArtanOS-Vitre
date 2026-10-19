"""
Dimming Scrim and Area Selection Overlay for Vitre Screen Recorder & Saver.
Provides:
1. DimmingScrimOverlay: Solid/flat dark dimming sheet when HUD opens. Disappears when recording or selection starts.
2. AreaSelectionOverlay: Fullscreen transparent layer with Arrow cursor. Right-click (or left-click) drag draws rubberband crop frame.
"""

from PySide6.QtCore import Qt, QRect, QPoint, Signal
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QPainterPath, QCursor, QFont
)
from PySide6.QtWidgets import QWidget, QApplication

from src.vitre_shell.core.i18n import _


class DimmingScrimOverlay(QWidget):
    """
    Flat dark dimming overlay displayed behind the floating HUD bar.
    Dismissed automatically when recording or area selection starts.
    Clicking the scrim closes the HUD (emits clicked).
    """
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # When embedded as child of Desktop, use Widget flag; otherwise Tool
        if parent is not None:
            self.setWindowFlags(Qt.Widget | Qt.FramelessWindowHint)
        else:
            self.setWindowFlags(
                Qt.FramelessWindowHint |
                Qt.WindowStaysOnTopHint |
                Qt.Tool |
                Qt.BypassWindowManagerHint
            )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._update_geometry()

    def _update_geometry(self):
        # If parent exists, cover parent rect; otherwise cover primary screen
        try:
            if self.parentWidget() is not None:
                self.setGeometry(self.parentWidget().rect())
                return
        except Exception:
            pass
        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())

    def paintEvent(self, event):
        painter = QPainter(self)
        # Flat dark solid dimming scrim (rgba(10, 15, 25, 175))
        painter.fillRect(self.rect(), QColor(10, 15, 25, 175))
        painter.end()

    def mousePressEvent(self, event):
        # Emit clicked to close HUD, prevent clicks falling through
        try:
            self.clicked.emit()
        except Exception:
            pass
        event.accept()


class AreaSelectionOverlay(QWidget):
    """
    Fullscreen transparent layer allowing user to draw a selection rectangle
    using right-click or left-click dragging. Mouse cursor is set to Arrow.
    """
    area_selected = Signal(QRect)
    selection_cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        # Requirement: Mouse pointer must be an Arrow (ok)
        self.setCursor(QCursor(Qt.ArrowCursor))

        self._start_pos: QPoint = QPoint()
        self._current_pos: QPoint = QPoint()
        self._is_drawing = False

        self._update_geometry()

    def _update_geometry(self):
        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())

    def get_selected_rect(self) -> QRect:
        if self._start_pos.isNull() and self._current_pos.isNull():
            return QRect()
        x = min(self._start_pos.x(), self._current_pos.x())
        y = min(self._start_pos.y(), self._current_pos.y())
        w = abs(self._current_pos.x() - self._start_pos.x())
        h = abs(self._current_pos.y() - self._start_pos.y())
        return QRect(x, y, w, h)

    def mousePressEvent(self, event):
        # Support both RightButton and LeftButton for seamless interaction
        if event.button() in (Qt.RightButton, Qt.LeftButton):
            self._is_drawing = True
            self._start_pos = event.pos()
            self._current_pos = event.pos()
            self.update()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._is_drawing:
            self._current_pos = event.pos()
            self.update()
            event.accept()

    def mouseReleaseEvent(self, event):
        if self._is_drawing and event.button() in (Qt.RightButton, Qt.LeftButton):
            self._is_drawing = False
            self._current_pos = event.pos()
            rect = self.get_selected_rect()
            self.hide()
            if rect.width() >= 6 and rect.height() >= 6:
                self.area_selected.emit(rect)
            else:
                self.selection_cancelled.emit()
            self.close()
            event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self._is_drawing = False
            self.hide()
            self.selection_cancelled.emit()
            self.close()
            event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)

        rect = self.get_selected_rect()

        if rect.isValid() and rect.width() > 1 and rect.height() > 1:
            # 1. Dim background outside the selection
            dim_path = QPainterPath()
            dim_path.addRect(self.rect())
            sel_path = QPainterPath()
            sel_path.addRect(rect)
            outer_dim = dim_path.subtracted(sel_path)
            painter.fillPath(outer_dim, QColor(0, 0, 0, 120))

            # 2. Translucent cyan tint inside selection
            painter.fillRect(rect, QColor(56, 189, 248, 25))

            # 3. Vitre Cyan Bounding Box Border (2px)
            pen = QPen(QColor(56, 189, 248, 230), 2.0)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(rect)

            # 4. Dimension Badge (e.g. 1280 × 720 px)
            dim_text = f"{rect.width()} × {rect.height()} px"
            font = QFont("Inter, sans-serif", 10, QFont.Bold)
            painter.setFont(font)
            badge_w = 120
            badge_h = 24
            badge_x = rect.x() + (rect.width() - badge_w) // 2
            badge_y = rect.y() + rect.height() + 8
            if badge_y + badge_h > self.height() - 10:
                badge_y = max(10, rect.y() - badge_h - 8)

            badge_rect = QRect(badge_x, badge_y, badge_w, badge_h)
            painter.setPen(QPen(QColor(56, 189, 248, 120), 1.0))
            painter.setBrush(QBrush(QColor(15, 23, 42, 220)))
            painter.drawRoundedRect(badge_rect, 6, 6)

            painter.setPen(QColor(255, 255, 255))
            painter.drawText(badge_rect, Qt.AlignCenter, dim_text)
        else:
            # Subtle dimming when starting
            painter.fillRect(self.rect(), QColor(0, 0, 0, 75))

            # Centered helper prompt inside a frosted pill badge
            font = QFont("Inter, -apple-system, sans-serif", 12, QFont.DemiBold)
            painter.setFont(font)
            hint_text = _("Click and drag with right or left button to select area (ESC: Cancel)")
            fm = painter.fontMetrics()
            pill_w = fm.horizontalAdvance(hint_text) + 36
            pill_h = 36
            pill_x = (self.width() - pill_w) // 2
            pill_y = 75
            pill_rect = QRect(pill_x, pill_y, pill_w, pill_h)

            painter.setPen(QPen(QColor(56, 189, 248, 140), 1.0))
            painter.setBrush(QBrush(QColor(15, 23, 42, 220)))
            painter.drawRoundedRect(pill_rect, 10, 10)

            painter.setPen(QColor(255, 255, 255))
            painter.drawText(pill_rect, Qt.AlignCenter, hint_text)

        painter.end()
