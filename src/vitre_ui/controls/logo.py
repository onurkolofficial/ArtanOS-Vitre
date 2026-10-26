# -*- coding: utf-8 -*-
"""
Vitre UI - VitreLogo & VitreSystemLogo (Scalable Artan Vector Delta Prism Logo)
High-DPI vector rendering of the official Artan Linux delta prism with
smooth radiant gradient fill and theme integration.
"""

from typing import Optional, List
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QBrush, QLinearGradient
)

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme
from src.vitre_ui.core.colors import Colors


class VitreLogo(QWidget, VitreElementMixin):
    """
    Renders the official Artan Linux vector delta prism logo with smooth radiant gradient.
    Scales smoothly to any desired dimension while preserving geometric aspect ratio.
    """

    def __init__(
        self,
        size: int = 24,
        parent: Optional[QWidget] = None,
        theme=None,
        gradient_colors: Optional[List[QColor]] = None,
        id: Optional[str] = None,
        **kwargs
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.logo_size = int(size)
        self.gradient_colors = gradient_colors
        self.setFixedSize(self.logo_size, self.logo_size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")

    def set_size(self, size: int):
        """Updates fixed dimensions of the logo."""
        self.logo_size = int(size)
        self.setFixedSize(self.logo_size, self.logo_size)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w = float(self.width())
        h = float(self.height())

        path = QPainterPath()
        # Outer delta prism triangle
        path.moveTo(w * 0.5, h * 0.06)
        path.lineTo(w * 0.08, h * 0.90)
        path.lineTo(w * 0.92, h * 0.90)
        path.closeSubpath()

        # Inner cutout triangle
        path.moveTo(w * 0.5, h * 0.32)
        path.lineTo(w * 0.74, h * 0.76)
        path.lineTo(w * 0.26, h * 0.76)
        path.closeSubpath()
        path.setFillRule(Qt.OddEvenFill)

        grad = QLinearGradient(0, 0, w, h)
        if self.gradient_colors and len(self.gradient_colors) >= 2:
            step = 1.0 / (len(self.gradient_colors) - 1)
            for i, col in enumerate(self.gradient_colors):
                grad.setColorAt(i * step, col)
        else:
            grad.setColorAt(0.0, QColor("#38bdf8"))
            grad.setColorAt(0.5, QColor("#2563eb"))
            grad.setColorAt(1.0, QColor("#6366f1"))

        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.NoPen)
        painter.drawPath(path)


# Compatibility Aliases
VitreSystemLogo = VitreLogo
ArtanSystemLogo = VitreLogo
