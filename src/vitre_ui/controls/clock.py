# -*- coding: utf-8 -*-
"""
Vitre UI - VitreClockWidget (Desktop Panel Clock & Date Control)
Hardware-accelerated digital clock and calendar flyout trigger.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QTimer, QDateTime, Signal
from PySide6.QtGui import QCursor

from src.vitre_ui.core.theme import VitreTheme, VitrePalette, ThemeMode
from src.vitre_ui.controls.button import VitreButton
from src.vitre_shell.core.i18n import _


class VitreClockWidget(VitreButton):
    """
    Modern desktop panel clock and date widget.
    Features:
    - Real-time 1-second interval timer for hour/minute/second updates
    - 12h / 24h format and seconds toggle from config
    - Full localization support via vitre_locales
    - Glass hover highlight and active state tracking (e.g. while calendar is open)
    - Full theme reactivity across light/dark transitions
    """
    def __init__(self, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(
            text="",
            variant="ghost",
            size="md",
            theme=theme,
            parent=parent,
            id=id or kwargs.pop("id", None)
        )
        self.setObjectName("clockWidget")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setCheckable(True)
        self._is_open = False
        self.setToolTip(_("Calendar & Clock"))

        # 1-second tick timer
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        # Connect to event bus for real-time format, config, theme and locale updates
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("clock_format_changed", self._on_format_changed)
            bus.subscribe("config_changed", self._on_config_changed)
            bus.subscribe("theme_changed", self._on_theme_changed)
            bus.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_vitre_theme_changed)
        except Exception:
            pass

        self._tick()
        self._sync_visual_style()

    def closeEvent(self, event):
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    @property
    def is_open(self) -> bool:
        return self._is_open

    @is_open.setter
    def is_open(self, val: bool):
        self.set_open(val)

    @property
    def active(self) -> bool:
        return self._is_open

    @active.setter
    def active(self, val: bool):
        self.set_open(val)

    def set_open(self, is_open: bool):
        self._is_open = bool(is_open)
        self.setChecked(self._is_open)
        self._sync_visual_style()
        self.update()

    def set_active(self, active: bool):
        self.set_open(active)

    def _on_format_changed(self, *args):
        self._tick()

    def _on_language_changed(self, *args):
        try:
            self.setToolTip(_("Calendar & Clock"))
        except Exception:
            pass
        self._tick()

    def _on_config_changed(self, key=None, val=None, *args):
        if key is None or any(k in str(key).lower() for k in ("clock", "date", "panel", "time", "seconds")):
            self._tick()

    def _on_theme_changed(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        self.update_theme(self.theme)

    def _on_vitre_theme_changed(self, pal: VitrePalette):
        self.update_theme()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        self._sync_visual_style()
        self._tick()
        self.update()

    def _sync_visual_style(self):
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        is_dark = pal.is_dark if pal else True
        if self.theme and hasattr(self.theme, "mode"):
            is_dark = (str(self.theme.mode).lower() != "light")

        if is_dark:
            text_col = getattr(self.theme, "text", None) or getattr(pal, "text_primary", "#ffffff")
            hover_bg = "rgba(255, 255, 255, 0.12)"
            active_bg = "rgba(255, 255, 255, 0.20)"
            border_col = "rgba(255, 255, 255, 0.16)"
        else:
            raw_text = getattr(self.theme, "text", None)
            if raw_text and str(raw_text).lower() in ("#ffffff", "#fff", "white", "rgb(255,255,255)"):
                text_col = getattr(pal, "text_primary", "#0f172a")
            else:
                text_col = raw_text or getattr(pal, "text_primary", "#0f172a")
            hover_bg = "rgba(0, 0, 0, 0.07)"
            active_bg = "rgba(0, 0, 0, 0.12)"
            border_col = "rgba(0, 0, 0, 0.10)"

        bg_css = active_bg if self._is_open else "transparent"
        border_css = border_col if self._is_open else "transparent"

        self.setStyleSheet(f"""
            QPushButton#clockWidget {{
                background-color: {bg_css};
                border: 1px solid {border_css};
                border-radius: 8px;
                color: {text_col};
                font-size: 12.5px;
                font-weight: 600;
                padding: 2px 10px;
            }}
            QPushButton#clockWidget:hover {{
                background-color: {hover_bg};
                border: 1px solid {border_col};
            }}
            QPushButton#clockWidget:pressed, QPushButton#clockWidget:checked {{
                background-color: {active_bg};
                border: 1px solid {border_col};
            }}
        """)

    def _tick(self):
        try:
            now = QDateTime.currentDateTime()
            try:
                from src.vitre_shell.core.config import config
                show_sec = bool(config.get("panel.showSeconds", False))
                clock_fmt = str(config.get("panel.clockFormat", "24h"))
                date_fmt = str(config.get("panel.dateFormat", "dd.MM.yyyy"))
            except Exception:
                show_sec = bool(self.theme.config.get("panel.showSeconds", False)) if hasattr(self.theme, "config") else False
                clock_fmt = str(self.theme.config.get("panel.clockFormat", "24h")) if hasattr(self.theme, "config") else "24h"
                date_fmt = str(self.theme.config.get("panel.dateFormat", "dd.MM.yyyy")) if hasattr(self.theme, "config") else "dd.MM.yyyy"

            if clock_fmt == "12h":
                time_format = "hh:mm:ss AP" if show_sec else "hh:mm AP"
            else:
                time_format = "HH:mm:ss" if show_sec else "HH:mm"

            try:
                from src.vitre_locales import format_localized_date, format_localized_time
                date_str = format_localized_date(now, date_fmt)
                time_str = format_localized_time(now, time_format)
            except Exception:
                date_str = now.toString("dd.MM.yyyy")
                time_str = now.toString(time_format)

            self.setText(f"{time_str}  ·  {date_str}")
        except Exception:
            pass


# Legacy alias
ClockWidget = VitreClockWidget

__all__ = ["VitreClockWidget", "ClockWidget"]
