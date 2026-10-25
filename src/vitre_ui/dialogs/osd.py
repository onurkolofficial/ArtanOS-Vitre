# -*- coding: utf-8 -*-
"""
Vitre UI - VitreOSD (On-Screen Display for Volume and Brightness)
Hardware-accelerated frosted glass on-screen level indicator for ArtanOS native desktop.

Features:
- Frosted-glass acrylic surface with wallpaper blur crop, noise grain, and specular glass border
- Fluent entry and exit slide/fade animations via WidgetAnimator
- Hardware level bar with smooth theme-accent gradient and muted state styling
- Dynamic light/dark theme adaptation and live EventBus responsiveness
- Center-bottom placement above dock/panel with soft drop shadow
"""

from typing import Optional, Dict, Any
from PySide6.QtWidgets import (
    QWidget, QLabel, QHBoxLayout, QVBoxLayout, QFrame, QApplication,
    QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, QPoint, QRectF
)
from PySide6.QtGui import (
    QColor, QPainter, QPainterPath, QPen, QBrush, QLinearGradient
)

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.animation import WidgetAnimator
from src.vitre_ui.surfaces.base import VitreSurface

try:
    from src.vitre_shell.core.i18n import _
except Exception:
    def _(text: str) -> str:
        return text

try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None


def _resolve_osd_colors(theme=None, palette=None):
    """Resolves semantic text, muted, and accent colors for OSD."""
    pal = palette or VitreTheme.current()
    is_dark = getattr(pal, "is_dark", True)
    if theme and hasattr(theme, "mode"):
        is_dark = (str(theme.mode).lower() != "light")

    if is_dark:
        text_pri = getattr(theme, "text", None) or getattr(pal, "text_primary", "#ffffff")
        text_sec = getattr(theme, "text_secondary", None) or getattr(pal, "text_secondary", "#94a3b8")
        accent = getattr(theme, "accent", None) or getattr(pal, "accent", "#38bdf8")
        groove_bg = QColor(255, 255, 255, 30)
    else:
        raw_pri = getattr(theme, "text", None)
        if raw_pri and str(raw_pri).lower() in ("#ffffff", "#fff", "white", "rgb(255,255,255)"):
            text_pri = getattr(pal, "text_primary", "#0f172a")
        else:
            text_pri = raw_pri or getattr(pal, "text_primary", "#0f172a")

        raw_sec = getattr(theme, "text_secondary", None)
        if raw_sec and str(raw_sec).lower() in ("#94a3b8", "rgba(255, 255, 255, 0.7)"):
            text_sec = getattr(pal, "text_secondary", "#475569")
        else:
            text_sec = raw_sec or getattr(pal, "text_secondary", "#475569")

        accent = getattr(theme, "accent", None) or getattr(pal, "accent", "#0284c7")
        groove_bg = QColor(0, 0, 0, 20)

    return text_pri, text_sec, accent, groove_bg, is_dark


class VitreLevelBar(QWidget):
    """
    Antialiased, hardware-styled progress level indicator bar for VitreOSD.
    Renders rounded groove and smooth accent gradient fill.
    """
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(8)
        self.setMinimumWidth(120)
        self._value = 0
        self._muted = False
        self._accent = "#38bdf8"
        self._groove_bg = QColor(255, 255, 255, 30)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def setValue(self, val: int):
        self._value = max(0, min(100, int(val)))
        self.update()

    def value(self) -> int:
        return self._value

    def setMuted(self, muted: bool):
        self._muted = bool(muted)
        self.update()

    def setColors(self, accent: str, groove_bg: QColor):
        self._accent = accent
        self._groove_bg = groove_bg
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        radius = h / 2.0

        # 1. Background Groove
        groove_rect = QRectF(0.0, 0.0, w, h)
        groove_path = QPainterPath()
        groove_path.addRoundedRect(groove_rect, radius, radius)
        painter.fillPath(groove_path, QBrush(self._groove_bg))

        # 2. Level Fill
        pct = float(self._value) / 100.0
        fill_w = max(0.0, min(w, w * pct))

        if fill_w > 0.0:
            fill_rect = QRectF(0.0, 0.0, fill_w, h)
            fill_path = QPainterPath()
            fill_path.addRoundedRect(fill_rect, radius, radius)

            if self._muted:
                painter.fillPath(fill_path, QBrush(QColor(239, 68, 68, 180)))
            else:
                grad = QLinearGradient(0.0, 0.0, fill_w, 0.0)
                accent_q = Colors.to_qcolor(self._accent)
                brighter = accent_q.lighter(125)
                grad.setColorAt(0.0, accent_q)
                grad.setColorAt(1.0, brighter)
                painter.fillPath(fill_path, QBrush(grad))

        painter.end()


class VitreOSD(VitreSurface):
    """
    Standardized Vitre UI On-Screen Display (OSD) for Volume and Brightness adjustments.
    Inherits from VitreSurface to use real-time wallpaper blur, noise grain, and specular glass border.
    """
    def __init__(self, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(theme=theme, radius=16.0, parent=parent, id=id or "vitreOSD", **kwargs)
        self.setObjectName("osd")
        self.setFixedSize(360, 84)
        self.animator = WidgetAnimator(self)
        self.hide()

        # Drop shadow effect
        try:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(28)
            shadow.setColor(QColor(0, 0, 0, 140))
            shadow.setOffset(0, 6)
            self.setGraphicsEffect(shadow)
        except Exception:
            pass

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # Top row: icon + title + percentage
        top = QHBoxLayout()
        top.setSpacing(10)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(24, 24)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        top.addWidget(self.icon_lbl)

        self.title_lbl = QLabel("", self)
        self.title_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent;")
        top.addWidget(self.title_lbl)

        top.addStretch(1)

        self.percent_lbl = QLabel("", self)
        self.percent_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.percent_lbl.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent; min-width: 44px;")
        top.addWidget(self.percent_lbl)
        root.addLayout(top)

        # Bottom row: Custom Level Progress Bar
        self.bar = VitreLevelBar(self)
        root.addWidget(self.bar)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._hide_animated)

        # Live theme subscription
        try:
            VitreTheme.subscribe(self._on_palette_changed)
        except Exception:
            pass
        if bus is not None:
            try:
                bus.subscribe("theme_changed", self._on_theme_changed)
                bus.subscribe("theme_mode_changed", self._on_theme_changed)
            except Exception:
                pass

    def _on_palette_changed(self, _palette=None):
        self.update()

    def _on_theme_changed(self, new_theme=None):
        if new_theme and not isinstance(new_theme, str):
            self.theme = new_theme
        self.update()

    def _hide_animated(self):
        end_pos = QPoint(self.x(), self.y() + 8)
        self.animator.animate_hide(end_pos=end_pos, duration=160)

    def show_osd(self, data: dict):
        """Displays or updates the OSD card with volume or brightness data."""
        if not isinstance(data, dict):
            return

        typ = str(data.get("type", "volume")).lower()
        val = int(data.get("value", 0))
        muted = bool(data.get("muted", False))

        text_pri, text_sec, accent, groove_bg, is_dark = _resolve_osd_colors(self.theme)

        # Configure level bar colors
        self.bar.setColors(accent, groove_bg)

        if typ == "volume":
            self.bar.setMuted(muted)
            if muted or val == 0:
                icon_name = "volume_mute"
                self.title_lbl.setText(_("Volume muted"))
                self.percent_lbl.setText(_("Muted"))
                self.bar.setValue(0)
                icon_color = "#ef4444" if not is_dark else "#f87171"
            elif val < 40:
                icon_name = "volume_low"
                self.title_lbl.setText(_("Volume"))
                self.percent_lbl.setText(f"%{val}")
                self.bar.setValue(val)
                icon_color = accent
            else:
                icon_name = "volume_high"
                self.title_lbl.setText(_("Volume"))
                self.percent_lbl.setText(f"%{val}")
                self.bar.setValue(val)
                icon_color = accent

            self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, icon_color, 22))
        else:
            # brightness
            self.bar.setMuted(False)
            self.title_lbl.setText(_("Brightness"))
            self.percent_lbl.setText(f"%{val}")
            self.bar.setValue(val)
            sun_color = "#f59e0b" if is_dark else "#d97706"
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("sun", sun_color, 22))

        # Typography styling
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {text_pri}; background: transparent;")
        self.percent_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {text_sec}; background: transparent; min-width: 44px;")

        # Calculate positioning: centered horizontally, floating above dock/bottom area
        desktop = self.window() or self.parentWidget()
        dock_h = 72
        if desktop and hasattr(desktop, "dock") and desktop.dock and hasattr(desktop.dock, "height"):
            try:
                dock_h = desktop.dock.height()
            except Exception:
                dock_h = 72

        x = (desktop.width() - self.width()) // 2 if desktop and desktop.width() > 0 else 100
        y = (desktop.height() - self.height() - dock_h - 24) if desktop and desktop.height() > 0 else 100
        start_pos = QPoint(x, y + 14)
        end_pos = QPoint(x, y)

        self._hide_timer.stop()
        self._hide_timer.start(1800)

        if not self.isVisible() or self.animator.is_closing:
            self.animator.animate_show(start_pos, end_pos, duration=180)
        else:
            self.move(end_pos)
            self.raise_()
            self.update()


# Backward compatibility alias
OSD = VitreOSD

__all__ = [
    "VitreOSD",
    "VitreLevelBar",
    "OSD",
]
