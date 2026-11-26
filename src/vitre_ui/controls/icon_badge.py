# -*- coding: utf-8 -*-
"""
Vitre UI - VitreIcon & VitreIconBadge (src/vitre_ui/controls/icon_badge.py)
Universal theme-reactive vector SVG icon and circular/rounded glass badge widget.
Eliminates raw QLabel + SvgIconHelper.pixmap() boilerplate across applications.
"""

from typing import Optional
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush
from PySide6.QtWidgets import QWidget

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.theme import VitreTheme, VitrePalette


class VitreIcon(QWidget, VitreElementMixin):
    """
    Theme-reactive vector SVG icon widget with optional frosted badge frame.
    Supports unique ID registration and querying via VitreIcon.getId("element_id").
    """

    def __init__(
        self,
        icon: str = "app",
        size: int = 20,
        icon_size: Optional[int] = None,
        variant: str = "accent",
        color: Optional[str] = None,
        badge: bool = False,
        radius: Optional[float] = None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self._icon_name = icon
        self._size = max(12, int(size))
        self._icon_size = int(icon_size) if icon_size is not None else (int(self._size * 0.56) if badge else self._size)
        self._variant = str(variant or "accent").lower()
        self._custom_color = color
        self._badge = bool(badge)
        self._radius = float(radius) if radius is not None else (self._size / 2.0)

        self.setFixedSize(self._size, self._size)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_icon(self, icon_name: str, variant: Optional[str] = None, color: Optional[str] = None):
        """Updates the displayed SVG icon name and optional color variant."""
        self._icon_name = icon_name
        if variant is not None:
            self._variant = str(variant).lower()
        if color is not None:
            self._custom_color = color
        self.update()
        return self

    def set_variant(self, variant: str):
        """Updates semantic color variant: 'accent', 'primary', 'secondary', 'success', 'warning', 'danger'."""
        self._variant = str(variant).lower()
        self.update()
        return self

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _resolve_colors(self):
        pal = getattr(self, "_palette", VitreTheme.current())
        if self._custom_color:
            fg = self._custom_color
        elif self._variant == "success":
            fg = "#34d399"
        elif self._variant == "warning":
            fg = "#f59e0b"
        elif self._variant == "danger":
            fg = "#f87171"
        elif self._variant == "primary":
            fg = pal.text_primary
        elif self._variant == "secondary":
            fg = pal.text_secondary
        else:
            fg = pal.accent

        qc = Colors.to_qcolor(fg)
        bg = QColor(qc.red(), qc.green(), qc.blue(), 42)
        border = QColor(qc.red(), qc.green(), qc.blue(), 155)
        return fg, bg, border

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        fg_hex, bg_col, border_col = self._resolve_colors()

        if self._badge:
            r = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
            path = QPainterPath()
            path.addRoundedRect(r, self._radius, self._radius)
            painter.fillPath(path, QBrush(bg_col))
            painter.setPen(QPen(border_col, 1.5))
            painter.drawPath(path)

        if self._icon_name:
            pm = SvgIconHelper.pixmap(self._icon_name, fg_hex, self._icon_size)
            if not pm.isNull():
                ox = (self.width() - self._icon_size) // 2
                oy = (self.height() - self._icon_size) // 2
                painter.drawPixmap(ox, oy, pm)
        painter.end()


class VitreIconBadge(VitreIcon):
    """Convenience subclass of VitreIcon with circular badge enabled by default."""

    def __init__(
        self,
        icon: str = "app",
        size: int = 48,
        icon_size: Optional[int] = None,
        variant: str = "accent",
        color: Optional[str] = None,
        radius: Optional[float] = None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(
            icon=icon,
            size=size,
            icon_size=icon_size,
            variant=variant,
            color=color,
            badge=True,
            radius=radius,
            parent=parent,
            id=id,
            **kwargs,
        )


__all__ = ["VitreIcon", "VitreIconBadge"]
