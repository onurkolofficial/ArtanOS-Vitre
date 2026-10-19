# -*- coding: utf-8 -*-
"""
Vitre Clock - Main Window and Embedded Content Widget
Houses the segmented tab switcher (Saat / Alarm / Kronometre / Zamanlayıcı),
views stack, and frameless window container.
"""

from typing import Optional

from PySide6.QtCore import Qt, QSize, QPoint, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget, QSizePolicy
)
from PySide6.QtGui import QCursor, QIcon, QMouseEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag

from .widgets.clock_view import ClockViewWidget
from .widgets.alarm_view import AlarmViewWidget
from .widgets.stopwatch_view import StopwatchViewWidget
from .widgets.timer_view import TimerViewWidget


class ClockContentWidget(QWidget):
    """
    Core clock widget for Vitre Clock.
    Runs standalone inside VitreClockWindow or embedded directly
    within the Vitre Desktop Window Manager.
    """

    tab_changed = Signal(str)

    DEFAULT_WIDTH = 400
    DEFAULT_HEIGHT = 580

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("clockContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)

        self._is_dark: bool = True
        self._detect_theme()

        self._init_ui()

        # Connect language changes
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def _detect_theme(self):
        try:
            from src.vitre_shell.core.config import config
            mode = config.get("theme.mode", "dark")
            self._is_dark = (mode == "dark")
        except Exception:
            self._is_dark = True

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # 1. Top Segmented Navigation Tab Bar
        self.nav_container = QFrame()
        self.nav_container.setObjectName("clockNavContainer")
        self.nav_container.setStyleSheet("""
            QFrame#clockNavContainer {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 10px;
                padding: 2px;
            }
            QPushButton {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 8px;
                padding: 6px 10px;
                color: #94a3b8;
                font-size: 11.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                color: #f1f5f9;
                background: rgba(255, 255, 255, 0.05);
            }
            QPushButton:checked {
                background: rgba(56, 189, 248, 0.20);
                border-color: rgba(56, 189, 248, 0.40);
                color: #38bdf8;
                font-weight: 700;
            }
        """)

        nav_layout = QHBoxLayout(self.nav_container)
        nav_layout.setContentsMargins(2, 2, 2, 2)
        nav_layout.setSpacing(4)

        # Tab 1: Clock
        self.btn_tab_clock = QPushButton(_("Clock"))
        self.btn_tab_clock.setCheckable(True)
        self.btn_tab_clock.setChecked(True)
        self.btn_tab_clock.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_tab_clock.setIcon(SvgIconHelper.icon("clock", "#38bdf8", 14))
        self.btn_tab_clock.setIconSize(QSize(14, 14))
        self.btn_tab_clock.clicked.connect(lambda: self.set_tab("clock"))
        nav_layout.addWidget(self.btn_tab_clock)

        # Tab 2: Alarm
        self.btn_tab_alarm = QPushButton(_("Alarms"))
        self.btn_tab_alarm.setCheckable(True)
        self.btn_tab_alarm.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_tab_alarm.setIcon(SvgIconHelper.icon("alarm", "#94a3b8", 14))
        self.btn_tab_alarm.setIconSize(QSize(14, 14))
        self.btn_tab_alarm.clicked.connect(lambda: self.set_tab("alarm"))
        nav_layout.addWidget(self.btn_tab_alarm)

        # Tab 3: Stopwatch
        self.btn_tab_stopwatch = QPushButton(_("Stopwatch"))
        self.btn_tab_stopwatch.setCheckable(True)
        self.btn_tab_stopwatch.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_tab_stopwatch.setIcon(SvgIconHelper.icon("stopwatch", "#94a3b8", 14))
        self.btn_tab_stopwatch.setIconSize(QSize(14, 14))
        self.btn_tab_stopwatch.clicked.connect(lambda: self.set_tab("stopwatch"))
        nav_layout.addWidget(self.btn_tab_stopwatch)

        # Tab 4: Timer
        self.btn_tab_timer = QPushButton(_("Timer"))
        self.btn_tab_timer.setCheckable(True)
        self.btn_tab_timer.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_tab_timer.setIcon(SvgIconHelper.icon("timer", "#94a3b8", 14))
        self.btn_tab_timer.setIconSize(QSize(14, 14))
        self.btn_tab_timer.clicked.connect(lambda: self.set_tab("timer"))
        nav_layout.addWidget(self.btn_tab_timer)

        layout.addWidget(self.nav_container)

        # 2. Main Stacked Pages
        self.pages_stack = QStackedWidget()
        self.pages_stack.setObjectName("clockPagesStack")
        self.pages_stack.setStyleSheet("background: transparent;")

        self.view_clock = ClockViewWidget(theme=self.theme, parent=self)
        self.view_alarm = AlarmViewWidget(theme=self.theme, parent=self)
        self.view_stopwatch = StopwatchViewWidget(theme=self.theme, parent=self)
        self.view_timer = TimerViewWidget(theme=self.theme, parent=self)

        self.pages_stack.addWidget(self.view_clock)      # Index 0
        self.pages_stack.addWidget(self.view_alarm)      # Index 1
        self.pages_stack.addWidget(self.view_stopwatch)  # Index 2
        self.pages_stack.addWidget(self.view_timer)      # Index 3

        layout.addWidget(self.pages_stack, 1)

    def set_tab(self, name: str):
        """Switches the active tab view."""
        self.btn_tab_clock.setChecked(name == "clock")
        self.btn_tab_alarm.setChecked(name == "alarm")
        self.btn_tab_stopwatch.setChecked(name == "stopwatch")
        self.btn_tab_timer.setChecked(name == "timer")

        # Update icons to highlight active
        acc = "#38bdf8"
        mut = "#94a3b8"
        self.btn_tab_clock.setIcon(SvgIconHelper.icon("clock", acc if name == "clock" else mut, 14))
        self.btn_tab_alarm.setIcon(SvgIconHelper.icon("alarm", acc if name == "alarm" else mut, 14))
        self.btn_tab_stopwatch.setIcon(SvgIconHelper.icon("stopwatch", acc if name == "stopwatch" else mut, 14))
        self.btn_tab_timer.setIcon(SvgIconHelper.icon("timer", acc if name == "timer" else mut, 14))

        idx_map = {"clock": 0, "alarm": 1, "stopwatch": 2, "timer": 3}
        self.pages_stack.setCurrentIndex(idx_map.get(name, 0))
        self.tab_changed.emit(name)

    def retranslate_ui(self):
        """Retranslates all text strings across all tabs."""
        self.btn_tab_clock.setText(_("Clock"))
        self.btn_tab_alarm.setText(_("Alarms"))
        self.btn_tab_stopwatch.setText(_("Stopwatch"))
        self.btn_tab_timer.setText(_("Timer"))

        if hasattr(self.view_clock, "retranslate_ui"):
            self.view_clock.retranslate_ui()
        if hasattr(self.view_alarm, "retranslate_ui"):
            self.view_alarm.retranslate_ui()
        if hasattr(self.view_stopwatch, "retranslate_ui"):
            self.view_stopwatch.retranslate_ui()
        if hasattr(self.view_timer, "retranslate_ui"):
            self.view_timer.retranslate_ui()


class _ClockTitleBar(QWidget):
    """Custom frameless window titlebar for standalone mode."""

    def __init__(self, window: QMainWindow, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("clockTitleBar")
        self.setFixedHeight(48)
        self._drag_pos = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        # Icon
        icon_lbl = QLabel()
        icon_lbl.setPixmap(SvgIconHelper.pixmap("clock", "#38bdf8", 16))
        icon_lbl.setFixedSize(16, 16)
        layout.addWidget(icon_lbl)

        # Title
        self.title_lbl = QLabel(_("Clock") + " - Artan Linux")
        self.title_lbl.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 700;")
        layout.addWidget(self.title_lbl)
        layout.addStretch(1)

        # Minimize Button
        self.btn_min = QPushButton()
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#ffffff", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_min.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
            QPushButton:hover { background: rgba(255, 255, 255, 0.18); }
        """)
        self.btn_min.clicked.connect(self.window.showMinimized)
        layout.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        # Close Button
        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
            QPushButton:hover { background: rgba(239, 68, 68, 0.88); }
        """)
        self.btn_close.clicked.connect(self.window.close)
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self.setStyleSheet("""
            QWidget#clockTitleBar {
                background: transparent;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.handle_titlebar_context_menu(gp)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.window.move(self.window.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        self._drag_pos = None
        e.accept()


class VitreClockWindow(FrostedGlassMixin, QMainWindow):
    """Standalone desktop window hosting _ClockTitleBar and ClockContentWidget."""

    def __init__(self, initial_tab: str = "clock", parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Clock") + " - Artan Linux")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(ClockContentWidget.DEFAULT_WIDTH, ClockContentWidget.DEFAULT_HEIGHT)
        self.setMinimumSize(360, 520)

        self._init_ui()
        if initial_tab and initial_tab != "clock":
            self.content_widget.set_tab(initial_tab)
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "title_bar", None))

    def _init_ui(self):
        central = QWidget(self)
        central.setObjectName("clockCentralWidget")
        central.setStyleSheet("""
            QWidget#clockCentralWidget { background: transparent; }
        """)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        # Titlebar
        self.title_bar = _ClockTitleBar(self, central)
        layout.addWidget(self.title_bar)

        # Main Content Widget
        self.content_widget = ClockContentWidget(parent=central)
        layout.addWidget(self.content_widget, 1)

        try:
            enable_window_blur(self)
        except Exception:
            pass


def create_clock_widget(theme=None) -> ClockContentWidget:
    """Factory function for creating an embedded Clock widget in the Window Manager."""
    return ClockContentWidget(theme=theme)
