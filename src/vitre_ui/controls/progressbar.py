# -*- coding: utf-8 -*-
"""
Vitre UI - VitreProgressBar (Modern Frosted Glass Progress Bar)
Features:
  - Sleek translucent track with subtle hairline border
  - Smooth theme-reactive gradient chunk fill (accent, success, warning, danger)
  - Responsive sizes: 'small' (6px), 'normal' (10px), 'large' (16px)
  - Full theme reactivity via VitreTheme subscription
  - Smooth indeterminate scanning animation when minimum == maximum == 0
  - 100% drop-in subclass of QProgressBar with VitreElementMixin
"""

from typing import Optional, Union
from PySide6.QtWidgets import QProgressBar, QWidget
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QLinearGradient, QFont
)

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin


class VitreProgressBar(QProgressBar, VitreElementMixin):
    """
    Modern theme-reactive frosted glass progress bar for Artan Linux native apps.
    Supports unique ID registration and querying via VitreProgressBar.getId("element_id").
    """

    SIZES = {
        "small": 6,
        "normal": 10,
        "large": 16,
    }

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        size: str = "normal",
        variant: str = "accent",
        radius: Optional[float] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._size_mode = size if size in self.SIZES else "normal"
        self._variant = variant  # 'accent', 'success', 'warning', 'danger'
        self._custom_height = self.SIZES[self._size_mode]
        self._radius = radius if radius is not None else (self._custom_height / 2.0)
        self._indeterminate_phase = 0.0

        self.setFixedHeight(self._custom_height)
        self.setTextVisible(self._size_mode == "large")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(20)  # ~50 FPS
        self._anim_timer.timeout.connect(self._on_anim_tick)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_size_mode(self, size: str):
        """Sets progress bar height: 'small', 'normal', 'large'."""
        if size in self.SIZES:
            self._size_mode = size
            self._custom_height = self.SIZES[size]
            self._radius = self._custom_height / 2.0
            self.setFixedHeight(self._custom_height)
            self.update()

    def set_variant(self, variant: str):
        """Sets semantic color variant: 'accent', 'success', 'warning', 'danger'."""
        self._variant = variant
        self.update()

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def set_range(self, minimum: int, maximum: int):
        """Snake_case alias for setRange."""
        self.setRange(minimum, maximum)

    def set_value(self, value: int):
        """Snake_case alias for setValue."""
        self.setValue(value)

    def _on_anim_tick(self):
        self._indeterminate_phase = (self._indeterminate_phase + 0.02) % 1.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())
        r = float(self._radius)
        rect = QRectF(0.5, 0.5, max(1.0, w - 1.0), max(1.0, h - 1.0))

        pal = getattr(self, "_palette", None) or VitreTheme.current()
        is_light = not getattr(pal, "is_dark", True)

        # 1. Background Track
        track_bg = QColor(0, 0, 0, 20) if is_light else QColor(255, 255, 255, 18)
        border_col = QColor(0, 0, 0, 35) if is_light else QColor(255, 255, 255, 30)

        painter.setPen(QPen(border_col, 1.0))
        painter.setBrush(QBrush(track_bg))
        painter.drawRoundedRect(rect, r, r)

        # 2. Color Gradient Resolution
        accent = pal.accent if hasattr(pal, "accent") else "#38bdf8"
        if self._variant == "success":
            col_start = QColor("#059669")
            col_end = QColor("#10b981")
        elif self._variant == "warning":
            col_start = QColor("#d97706")
            col_end = QColor("#f59e0b")
        elif self._variant == "danger":
            col_start = QColor("#dc2626")
            col_end = QColor("#ef4444")
        else:
            col_start = QColor("#0284c7") if is_light else QColor(accent)
            col_end = QColor("#38bdf8")

        # 3. Progress Chunk
        is_indet = (self.minimum() == 0 and self.maximum() == 0)

        if is_indet:
            if not self._anim_timer.isActive():
                self._anim_timer.start()
            chunk_w = max(40.0, w * 0.3)
            total_span = w + chunk_w
            chunk_x = -chunk_w + total_span * self._indeterminate_phase
            chunk_rect = QRectF(chunk_x, 1.0, chunk_w, max(1.0, h - 2.0))

            painter.save()
            # Clip to track bounds
            painter.setClipPath(self._get_clip_path(rect, r))
            grad = QLinearGradient(chunk_rect.left(), 0, chunk_rect.right(), 0)
            c1 = QColor(col_start); c1.setAlphaF(0.2)
            c2 = QColor(col_end); c2.setAlphaF(0.95)
            c3 = QColor(col_start); c3.setAlphaF(0.2)
            grad.setColorAt(0.0, c1)
            grad.setColorAt(0.5, c2)
            grad.setColorAt(1.0, c3)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(grad))
            painter.drawRoundedRect(chunk_rect, r, r)
            painter.restore()
        else:
            if self._anim_timer.isActive():
                self._anim_timer.stop()

            span = self.maximum() - self.minimum()
            val = max(self.minimum(), min(self.maximum(), self.value()))
            progress_ratio = (val - self.minimum()) / span if span > 0 else 0.0

            if progress_ratio > 0.0:
                fill_w = max(r * 2.0, w * progress_ratio)
                fill_w = min(w, fill_w)
                fill_rect = QRectF(0.5, 0.5, fill_w - 1.0, max(1.0, h - 1.0))

                grad = QLinearGradient(0, 0, fill_w, 0)
                grad.setColorAt(0.0, col_start)
                grad.setColorAt(1.0, col_end)

                painter.save()
                painter.setClipPath(self._get_clip_path(rect, r))
                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(grad))
                painter.drawRoundedRect(fill_rect, r, r)
                painter.restore()

        # 4. Optional Text Label
        if self.isTextVisible() and not is_indet and h >= 14:
            painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
            painter.setPen(QColor("#ffffff" if not is_light else "#0f172a"))
            text = self.text()
            painter.drawText(rect, Qt.AlignCenter, text)

        painter.end()

    def _get_clip_path(self, rect: QRectF, r: float):
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(rect, r, r)
        return path


__all__ = ["VitreProgressBar"]

