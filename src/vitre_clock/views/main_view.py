# -*- coding: utf-8 -*-
"""
Vitre Clock - Main Application Screen & Embedded Scaffold (ClockMainView)
Houses the top segmented navigation pill (Clock / Alarms / Stopwatch / Timer),
settings gear trigger, views stack, and coordinates user interactions with ClockController.
"""

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget
)
from PySide6.QtGui import QKeyEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreSegmentedControl, VitreButton, VitreTheme, VitrePalette
from src.vitre_clock.core.constants import (
    TAB_CLOCK, TAB_ALARM, TAB_STOPWATCH, TAB_TIMER,
    DEFAULT_WIDTH, DEFAULT_HEIGHT
)
from src.vitre_clock.controllers.clock_controller import ClockController
from .clock_view import ClockViewWidget
from .alarm_view import AlarmViewWidget
from .stopwatch_view import StopwatchViewWidget
from .timer_view import TimerViewWidget
from .settings_view import ClockSettingsView


class ClockMainView(QWidget):
    """
    Primary content widget for Vitre Clock.
    Runs standalone inside VitreClockWindow or embedded directly within
    the Vitre Desktop Window Manager.
    """

    tab_changed = Signal(str)

    DEFAULT_WIDTH = DEFAULT_WIDTH
    DEFAULT_HEIGHT = DEFAULT_HEIGHT

    def __init__(self, controller: Optional[ClockController] = None, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.controller = controller or ClockController(parent=self)
        self.theme = theme
        self.setObjectName("clockMainView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        # Connect controller tab events
        self.controller.tab_changed.connect(self._on_controller_tab_changed)

        # Connect locale updates
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def apply_palette(self, palette: VitrePalette):
        override = self.view_settings.get_theme_override() if hasattr(self, "view_settings") else "system"
        if override == "dark":
            effective_pal = VitreTheme.palette(is_dark=True)
        elif override == "light":
            effective_pal = VitreTheme.palette(is_dark=False)
        else:
            effective_pal = palette

        self._palette = effective_pal
        if hasattr(self, "nav_switcher") and self.nav_switcher:
            self.nav_switcher.apply_palette(effective_pal)
        if hasattr(self, "btn_settings") and self.btn_settings:
            self.btn_settings.apply_palette(effective_pal)
        if hasattr(self, "view_clock") and self.view_clock:
            self.view_clock.apply_palette(effective_pal)
        if hasattr(self, "view_alarm") and self.view_alarm:
            self.view_alarm.apply_palette(effective_pal)
        if hasattr(self, "view_stopwatch") and self.view_stopwatch:
            self.view_stopwatch.apply_palette(effective_pal)
        if hasattr(self, "view_timer") and self.view_timer:
            self.view_timer.apply_palette(effective_pal)
        if hasattr(self, "view_settings") and self.view_settings:
            self.view_settings.apply_palette(effective_pal)

    def _on_theme_override_changed(self, mode_key: str):
        if mode_key == "dark":
            pal = VitreTheme.palette(is_dark=True)
        elif mode_key == "light":
            pal = VitreTheme.palette(is_dark=False)
        else:
            pal = VitreTheme.current()
        self.apply_palette(pal)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # 1. Top Navigation Bar (Segmented Switcher + Settings Trigger)
        self.nav_bar = QWidget(self)
        nav_bar_layout = QHBoxLayout(self.nav_bar)
        nav_bar_layout.setContentsMargins(0, 0, 0, 0)
        nav_bar_layout.setSpacing(6)

        self.nav_switcher = VitreSegmentedControl(
            parent=self.nav_bar,
            segments=[
                (TAB_CLOCK, _("Clock"), "clock"),
                (TAB_ALARM, _("Alarms"), "alarm"),
                (TAB_STOPWATCH, _("Stopwatch"), "stopwatch"),
                (TAB_TIMER, _("Timer"), "timer"),
            ],
            default_key=self.controller.current_tab,
            radius=10.0,
            font_size=10,
            min_item_width=0,
            item_padding=4,
            equal_widths=True,
        )
        self.nav_switcher.current_changed.connect(self._on_switcher_tab_changed)
        nav_bar_layout.addWidget(self.nav_switcher, 1)

        self.btn_settings = VitreButton(self.nav_bar, variant="ghost", size="icon")
        self.btn_settings.setObjectName("btnClockSettings")
        self.btn_settings.setFixedSize(32, 30)
        self.btn_settings.set_icon_name("settings", 16)
        self.btn_settings.setToolTip(_("Ayarlar (Ctrl+,)"))
        self.btn_settings.setFocusPolicy(Qt.NoFocus)
        self.btn_settings.clicked.connect(self.toggle_settings)
        nav_bar_layout.addWidget(self.btn_settings)

        layout.addWidget(self.nav_bar)

        # 2. Main Stacked Pages
        self.pages_stack = QStackedWidget(self)
        self.pages_stack.setObjectName("clockPagesStack")
        self.pages_stack.setStyleSheet("background: transparent;")

        self.view_settings = ClockSettingsView(parent=self)
        initial_fmt = self.view_settings._settings.get("time_format", "24h")
        self.view_clock = ClockViewWidget(controller=self.controller, theme=self.theme, time_format=initial_fmt, parent=self)
        self.view_alarm = AlarmViewWidget(controller=self.controller.alarm_controller, theme=self.theme, parent=self)
        self.view_stopwatch = StopwatchViewWidget(controller=self.controller.stopwatch_controller, theme=self.theme, parent=self)
        self.view_timer = TimerViewWidget(controller=self.controller.timer_controller, theme=self.theme, parent=self)
        self.view_settings.back_requested.connect(self.hide_settings)
        self.view_settings.theme_override_changed.connect(self._on_theme_override_changed)
        self.view_settings.time_format_changed.connect(self._on_settings_time_format_changed)
        self.view_settings.clock_view_mode_changed.connect(self._on_settings_clock_mode_changed)

        self.pages_stack.addWidget(self.view_clock)      # Index 0 (TAB_CLOCK)
        self.pages_stack.addWidget(self.view_alarm)      # Index 1 (TAB_ALARM)
        self.pages_stack.addWidget(self.view_stopwatch)  # Index 2 (TAB_STOPWATCH)
        self.pages_stack.addWidget(self.view_timer)      # Index 3 (TAB_TIMER)
        self.pages_stack.addWidget(self.view_settings)   # Index 4 (Settings)

        layout.addWidget(self.pages_stack, 1)

        # Synchronize active stack page
        self._sync_stack_index(self.controller.current_tab)

    def _sync_stack_index(self, name: str):
        idx_map = {TAB_CLOCK: 0, TAB_ALARM: 1, TAB_STOPWATCH: 2, TAB_TIMER: 3}
        self.pages_stack.setCurrentIndex(idx_map.get(name, 0))

    def _on_switcher_tab_changed(self, tab_key: str):
        self.controller.set_tab(tab_key)
        self._sync_stack_index(tab_key)
        self.tab_changed.emit(tab_key)

    def _on_controller_tab_changed(self, tab_key: str):
        if self.nav_switcher.current() != tab_key:
            self.nav_switcher.set_current(tab_key)
        self._sync_stack_index(tab_key)
        self.tab_changed.emit(tab_key)

    def set_tab(self, name: str):
        """Switches the active tab view."""
        self.nav_switcher.set_current(name)

    def current_tab(self) -> str:
        """Returns the currently active tab name."""
        return self.nav_switcher.current()

    # -------------------------------------------------------------------------
    # Inline Settings Swapping
    # -------------------------------------------------------------------------
    def show_settings(self):
        """Swaps inline view to Settings."""
        if hasattr(self, "nav_bar") and self.nav_bar:
            self.nav_bar.hide()
        self.pages_stack.setCurrentWidget(self.view_settings)

    def hide_settings(self):
        """Swaps inline view back to current clock tab."""
        if hasattr(self, "nav_bar") and self.nav_bar:
            self.nav_bar.show()
        self._sync_stack_index(self.controller.current_tab)

    def _on_settings_time_format_changed(self, time_format: str):
        if hasattr(self, "view_clock") and self.view_clock:
            self.view_clock.set_time_format(time_format)

    def _on_settings_clock_mode_changed(self, mode_key: str):
        self.controller.set_display_mode(mode_key)
        if hasattr(self, "view_clock") and self.view_clock:
            if hasattr(self.view_clock, "mode_switcher") and self.view_clock.mode_switcher.current() != mode_key:
                self.view_clock.mode_switcher.set_current(mode_key)

    def toggle_settings(self):
        """Toggles between Clock tabs and Settings view."""
        if self.is_settings_open():
            self.hide_settings()
        else:
            self.show_settings()

    def is_settings_open(self) -> bool:
        """Returns True if the settings view is currently active."""
        return self.pages_stack.currentWidget() == self.view_settings

    def keyPressEvent(self, event: QKeyEvent):
        if event.modifiers() == Qt.ControlModifier and event.key() == Qt.Key_Comma:
            self.toggle_settings()
            event.accept()
            return
        if event.key() == Qt.Key_Escape and self.is_settings_open():
            self.hide_settings()
            event.accept()
            return
        super().keyPressEvent(event)

    def retranslate_ui(self):
        """Retranslates all text strings across all tabs."""
        cur = self.nav_switcher.current()
        self.nav_switcher.clear()
        self.nav_switcher.add_segment(TAB_CLOCK, _("Clock"), "clock")
        self.nav_switcher.add_segment(TAB_ALARM, _("Alarms"), "alarm")
        self.nav_switcher.add_segment(TAB_STOPWATCH, _("Stopwatch"), "stopwatch")
        self.nav_switcher.add_segment(TAB_TIMER, _("Timer"), "timer")
        self.nav_switcher.set_current(cur)

        if hasattr(self, "btn_settings") and self.btn_settings:
            self.btn_settings.setToolTip(_("Ayarlar (Ctrl+,)"))

        if hasattr(self.view_clock, "retranslate_ui"):
            self.view_clock.retranslate_ui()
        if hasattr(self.view_alarm, "retranslate_ui"):
            self.view_alarm.retranslate_ui()
        if hasattr(self.view_stopwatch, "retranslate_ui"):
            self.view_stopwatch.retranslate_ui()
        if hasattr(self.view_timer, "retranslate_ui"):
            self.view_timer.retranslate_ui()


# Backward compatibility alias
ClockContentWidget = ClockMainView

__all__ = ["ClockMainView", "ClockContentWidget"]
