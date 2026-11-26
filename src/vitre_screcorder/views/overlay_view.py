# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Area Selection Overlay (views/overlay_view.py)
Provides a fullscreen overlay for drawing a crop rectangle over a frozen, pristine
desktop screen capture on Wayland (Arvit) and X11.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QRect, QPoint, QTimer, Signal
from PySide6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QBrush,
    QPainterPath,
    QCursor,
    QFont,
    QPixmap,
    QRegion,
)
from PySide6.QtWidgets import QWidget, QApplication

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_screcorder.core.capturer import screenshot_engine
from src.vitre_screcorder.controllers.recorder_controller import RecorderController


class VitreAreaOverlay(QWidget, VitreElementMixin):
    """
    Fullscreen frozen-frame overlay enabling crisp rubberband area selection.
    """

    area_selected = Signal(QRect)
    screenshot_taken = Signal(str)
    selection_cancelled = Signal()

    def __init__(
        self,
        mode: str = "screenshot",
        source_pixmap: Optional[QPixmap] = None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = "screc_area_overlay",
    ):
        super().__init__(parent)
        self.init_element(id)
        self.mode = mode
        self.setWindowTitle("[Vitre System Dialog] Vitre Screen Capture Area")
        self._start_pos: QPoint = QPoint()
        self._current_pos: QPoint = QPoint()
        self._is_drawing = False
        self._bar_geometry: Optional[QRect] = None
        self._arvit_overlay_token: Optional[str] = None

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Dialog
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

        if source_pixmap and not source_pixmap.isNull():
            self._screen_pixmap = source_pixmap
        else:
            self._screen_pixmap = screenshot_engine.capture_freeze_frame()

        self._sync_geometry()

    def set_bar_geometry(self, rect: Optional[QRect]) -> None:
        """Sets the bounding box of the top HUD bar to avoid stealing clicks over buttons."""
        self._bar_geometry = rect
        self._apply_bar_mask()

    def _apply_bar_mask(self) -> None:
        """Masks out the HUD bar region so clicks pass through to the bar buttons underneath."""
        if not self._bar_geometry or self._bar_geometry.isNull():
            self.clearMask()
            return
        overlay_geo = self.geometry()
        if overlay_geo.isNull():
            self.clearMask()
            return
        # Map bar geometry (screen coords) into overlay widget coordinates
        bar_in_overlay = QRect(
            self._bar_geometry.x() - overlay_geo.x(),
            self._bar_geometry.y() - overlay_geo.y(),
            self._bar_geometry.width(),
            self._bar_geometry.height(),
        ).intersected(self.rect())
        if bar_in_overlay.isNull() or bar_in_overlay.isEmpty():
            self.clearMask()
            return
        full_region = QRegion(self.rect())
        bar_region = QRegion(bar_in_overlay)
        self.setMask(full_region.subtracted(bar_region))

    def update_source_pixmap(self, new_pixmap: Optional[QPixmap], mode: str = "screenshot") -> None:
        """Refreshes the frozen background pixmap and resets selection state."""
        self.mode = mode
        if new_pixmap and not new_pixmap.isNull():
            self._screen_pixmap = new_pixmap
        else:
            self._screen_pixmap = QPixmap()
        self._start_pos = QPoint()
        self._current_pos = QPoint()
        self._is_drawing = False
        self._sync_geometry()
        self.update()

    def _sync_geometry(self) -> None:
        screens = QApplication.screens()
        if screens:
            all_geo = QRect()
            for s in screens:
                all_geo = all_geo.united(s.geometry())
            if not all_geo.isNull():
                self.setGeometry(all_geo)
                self.showFullScreen()
                self._apply_bar_mask()
                return
        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())
            self.showFullScreen()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_geometry()
        self._sync_compositor()
        QTimer.singleShot(30, self._sync_compositor)

    def _sync_compositor(self) -> None:
        geo = self.geometry()
        RecorderController.sync_compositor_window(
            self,
            geo.x(),
            geo.y(),
            token_attr="_arvit_overlay_token",
            match_hints=("capture area", "vitre-screcorder"),
            enable_blur=False,
            focus=False,
        )

    def get_selected_rect(self) -> QRect:
        if self._start_pos.isNull() and self._current_pos.isNull():
            return QRect()
        x = min(self._start_pos.x(), self._current_pos.x())
        y = min(self._start_pos.y(), self._current_pos.y())
        w = abs(self._current_pos.x() - self._start_pos.x())
        h = abs(self._current_pos.y() - self._start_pos.y())
        return QRect(x, y, w, h)

    def _pos_over_bar(self, pos: QPoint) -> bool:
        """True when a widget-local point lies over the floating HUD bar.

        ``_bar_geometry`` is stored in global screen coordinates while mouse
        positions are widget-local, so the point must be mapped first.
        """
        if not self._bar_geometry or self._bar_geometry.isNull():
            return False
        try:
            gp = self.mapToGlobal(pos)
        except Exception:
            gp = pos
        return self._bar_geometry.contains(gp)

    def _crop_frozen(self, rect: QRect) -> Optional[QPixmap]:
        """Crops ``rect`` (overlay-local) from the frozen screen pixmap.

        Uses the overlay's own size for the scale so it works regardless of
        the logical/physical resolution or display scaling reported by Qt.
        """
        pm = self._screen_pixmap
        if pm is None or pm.isNull() or self.width() <= 1 or self.height() <= 1:
            return None
        sx = pm.width() / float(self.width())
        sy = pm.height() / float(self.height())
        crop = QRect(
            int(round(rect.x() * sx)),
            int(round(rect.y() * sy)),
            max(1, int(round(rect.width() * sx))),
            max(1, int(round(rect.height() * sy))),
        ).intersected(pm.rect())
        if crop.width() <= 1 or crop.height() <= 1:
            return None
        cropped = pm.copy(crop)
        return cropped if not cropped.isNull() else None

    def mousePressEvent(self, event) -> None:
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        # Never intercept clicks that target the floating HUD control bar
        if self._pos_over_bar(pos):
            event.ignore()
            return

        if event.button() == Qt.MouseButton.RightButton:
            self._is_drawing = False
            self.hide()
            self.selection_cancelled.emit()
            self.close()
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self._is_drawing = True
            self._start_pos = pos
            self._current_pos = pos
            self.update()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        if not self._is_drawing:
            if self._pos_over_bar(pos):
                self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
                event.ignore()
                return
            self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

        if self._is_drawing:
            self._current_pos = pos
            self.update()
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()

        if not self._is_drawing and self._pos_over_bar(pos):
            event.ignore()
            return

        if self._is_drawing and event.button() == Qt.MouseButton.LeftButton:
            self._is_drawing = False
            self._current_pos = pos
            rect = self.get_selected_rect()

            if rect.width() >= 10 and rect.height() >= 10:
                self.hide()
                if self.mode == "screenshot":
                    QApplication.processEvents()
                    saved = None
                    # 1. Crop directly from the frozen frame the user is
                    #    looking at; independent of Qt's screen geometry.
                    cropped = self._crop_frozen(rect)
                    if cropped is not None and not cropped.isNull():
                        saved = screenshot_engine.save_pixmap(cropped)
                    # 2. Fall back to the engine's own capture path.
                    if saved is None:
                        saved = screenshot_engine.capture_area(
                            rect,
                            source_pixmap=self._screen_pixmap if not self._screen_pixmap.isNull() else None,
                        )
                    if saved:
                        self.screenshot_taken.emit(str(saved))
                    else:
                        # Capture failed (e.g. WSLg without wlr-screencopy):
                        # still emit so the HUD bar closes instead of staying open.
                        self.screenshot_taken.emit("")
                    self.area_selected.emit(rect)
                else:
                    self.area_selected.emit(rect)
                self.close()
            else:
                self._start_pos = QPoint()
                self._current_pos = QPoint()
                self.update()

            event.accept()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._is_drawing = False
            self.hide()
            self.selection_cancelled.emit()
            self.close()
            event.accept()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # 1. Base pristine captured screen (scaled cleanly to logical widget rect)
        if not self._screen_pixmap.isNull():
            painter.drawPixmap(self.rect(), self._screen_pixmap)

        rect = self.get_selected_rect()

        if rect.isValid() and rect.width() > 1 and rect.height() > 1:
            # 2. Dim outside selection
            dim_path = QPainterPath()
            dim_path.addRect(self.rect())
            sel_path = QPainterPath()
            sel_path.addRect(rect)
            outer_dim = dim_path.subtracted(sel_path)
            painter.fillPath(outer_dim, QColor(10, 16, 28, 140))

            # 3. Cyan selection bounding box
            pen = QPen(QColor(56, 189, 248, 240), 2.0)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect)

            # 4. Dimension badge
            dim_text = f"{rect.width()} × {rect.height()} px"
            font = QFont("Inter, sans-serif", 10, QFont.Weight.Bold)
            painter.setFont(font)
            badge_w = 110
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
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, dim_text)
        else:
            # Subtle overall dimming
            painter.fillRect(self.rect(), QColor(10, 16, 28, 100))

            # Centered helper prompt at bottom of screen
            font = QFont("Inter, sans-serif", 11, QFont.Weight.DemiBold)
            painter.setFont(font)
            hint_text = _("Drag with left mouse button to select area • Press ESC to cancel")
            fm = painter.fontMetrics()
            pill_w = fm.horizontalAdvance(hint_text) + 32
            pill_h = 36
            pill_x = (self.width() - pill_w) // 2
            pill_y = max(60, self.height() - 75)
            pill_rect = QRect(pill_x, pill_y, pill_w, pill_h)

            painter.setPen(QPen(QColor(56, 189, 248, 140), 1.0))
            painter.setBrush(QBrush(QColor(15, 23, 42, 220)))
            painter.drawRoundedRect(pill_rect, 10, 10)
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, hint_text)

        painter.end()


__all__ = [
    "VitreAreaOverlay",
]
