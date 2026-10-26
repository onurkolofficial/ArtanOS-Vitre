# -*- coding: utf-8 -*-
"""
Vitre Terminal - Main Window & Embedded Widget Scaffold
Powered by Vitre UI (VitreWindow) and clean modular architecture.
Supports inline settings view navigation (similar to Vitre Notepad and Vitre Clock).
"""

import sys
import os
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QApplication, QFrame, QStackedWidget
)
from PySide6.QtCore import Qt, QPoint, QSize, Signal, QEvent
from PySide6.QtGui import (
    QCursor, QIcon, QKeySequence, QShortcut, QMouseEvent
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow, VitreTheme, VitreHeaderBar, SvgIconHelper
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_terminal.core.constants import (
    APP_ID, DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT
)
from src.vitre_terminal.data.storage.terminal_storage import terminal_storage
from src.vitre_terminal.controllers.terminal_controller import TerminalController
from src.vitre_terminal.views.main_view import TerminalMainView
from src.vitre_terminal.views.settings_view import TerminalSettingsView
from src.vitre_terminal.widgets.tab_view import VitreTabView


class VitreTerminalWindow(VitreWindow):
    """
    Standalone desktop window for Vitre Terminal powered by Vitre UI.
    Hosts the TerminalController, TerminalMainView, and inline TerminalSettingsView.
    """

    def __init__(
        self,
        initial_dir: str = "",
        start_command: str = "",
        initial_title: str = "",
        parent: Optional[QWidget] = None
    ):
        super().__init__(
            title=_("Terminal"),
            app_id=APP_ID,
            icon="terminal",
            width=DEFAULT_WIDTH,
            height=DEFAULT_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
            show_title=False,
            parent=parent
        )
        self.config = terminal_storage
        self.initial_dir = initial_dir
        self.start_command = start_command
        self.initial_title = initial_title

        self.controller = TerminalController(storage=self.config, parent=self)
        self._init_ui()
        self._setup_shortcuts()
        self._apply_theme_style()

        # Subscribe to storage changes
        self.config.subscribe(self._on_config_changed)

    def _init_ui(self):
        # 1. Stack for inline view switching (Terminal View vs Settings View)
        self.stack = QStackedWidget(self)
        self.stack.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("background: transparent;")

        # Page 0: Main Terminal View
        self.main_view = TerminalMainView(controller=self.controller, parent=self.stack)
        self.stack.addWidget(self.main_view)

        # Page 1: Inline Settings View
        self.settings_view = TerminalSettingsView(storage=self.config, parent=self.stack)
        self.settings_view.back_requested.connect(self.show_terminal)
        self.stack.addWidget(self.settings_view)

        self.set_content_widget(self.stack)

        # 2. Expose tab_view reference
        self.tab_view = self.main_view.tab_view
        self.tab_view.tab_count_changed.connect(self._on_tab_count_changed)
        self.tab_view.all_tabs_closed.connect(self.close)
        self.tab_view.active_title_changed.connect(self._on_active_title_changed)
        self.tab_view.request_settings.connect(self.show_settings)

        # 3. Mount tab_bar directly into the header bar center slot
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.header_bar.setCursor(Qt.CursorShape.ArrowCursor)
        self.tab_view.main_layout.removeWidget(self.tab_view.tab_bar)
        self.tab_view.tab_bar.set_window_handler(self.header_bar)
        self.header_bar.set_center_widget(self.tab_view.tab_bar)

        # 4. Connect quick command and search actions
        self.tab_view.tab_bar.quick_cmd_btn.clicked.connect(self._show_quick_commands_menu)
        self.tab_view.tab_bar.search_btn.clicked.connect(self._trigger_search)
        self.tab_view.tab_bar.settings_btn.clicked.connect(self.show_settings)

        # Create initial tab
        first_title = self.initial_title or _("Terminal")
        self.tab_view.create_tab(
            command=self.start_command,
            working_dir=self.initial_dir,
            title=first_title
        )

    def _setup_shortcuts(self):
        """Registers window-level accelerators."""
        QShortcut(QKeySequence("Ctrl+Shift+T"), self, lambda: self.main_view.create_tab())
        QShortcut(QKeySequence("Ctrl+Shift+W"), self, self.main_view.close_active_tab)
        QShortcut(QKeySequence("Ctrl+Page_Down"), self, self.main_view.switch_next_tab)
        QShortcut(QKeySequence("Ctrl+Page_Up"), self, self.main_view.switch_prev_tab)
        QShortcut(QKeySequence("Ctrl+,"), self, self.toggle_settings)
        QShortcut(QKeySequence("Ctrl+Shift+F"), self, self._trigger_search)
        QShortcut(QKeySequence("Alt+F10"), self, self._toggle_maximize)
        for i in range(1, 10):
            QShortcut(QKeySequence(f"Alt+{i}"), self, lambda idx=i-1: self.main_view.switch_to_tab_index(idx))

    def _apply_theme_style(self):
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.apply_palette(VitreTheme.current())
        try:
            from src.vitre_shell.core.blur import enable_window_blur, disable_window_blur
            if self.config.blur_enabled:
                enable_window_blur(self, APP_ID)
            else:
                disable_window_blur(self)
        except Exception:
            pass
        self.update()

    def _on_config_changed(self, key: str, value):
        if key in ("theme", "custom_theme", "opacity", "blur_enabled"):
            self._apply_theme_style()

    # -------------------------------------------------------------------------
    # Inline Settings View Navigation
    # -------------------------------------------------------------------------
    def show_settings(self):
        """Switches inline view to Settings."""
        self.header_bar.set_center_widget(None)
        self.settings_view.sync_from_storage()
        self.stack.setCurrentWidget(self.settings_view)

    def show_terminal(self):
        """Swaps inline view back to the active Terminal session."""
        self.header_bar.set_center_widget(self.tab_view.tab_bar)
        self.stack.setCurrentWidget(self.main_view)
        term = self.tab_view.get_active_terminal()
        if term:
            term.setFocus()

    def toggle_settings(self):
        """Toggles between Terminal workspace and Settings view."""
        if self.stack.currentWidget() == self.settings_view:
            self.show_terminal()
        else:
            self.show_settings()

    def open_settings(self):
        """Alias for show_settings."""
        self.show_settings()

    def _trigger_search(self):
        term = self.tab_view.get_active_terminal()
        if term:
            term.open_search()

    def _show_quick_commands_menu(self):
        """Displays quick execution commands popup."""
        menu = VitreMenu(parent=self)
        commands = self.controller.get_quick_commands()

        for item in commands:
            act = menu.addAction(item.title, lambda c=item.command: self._send_quick_cmd(c))
            act.setIcon(SvgIconHelper.icon(item.icon_name, "#38bdf8", 14))

        menu.exec(QCursor.pos())

    def _send_quick_cmd(self, cmd_str: str):
        term = self.tab_view.get_active_terminal()
        if term:
            term.pty.write(cmd_str.encode("utf-8"))

    def _on_tab_count_changed(self, count: int):
        if count == 0:
            self.close()

    def _on_active_title_changed(self, title: str):
        base = f"Vitre Terminal — {title}" if title else "Vitre Terminal"
        if getattr(self.main_view, "_is_admin", False):
            base += f"  [{_('Administrator')}]"
        self.setWindowTitle(base)

    def retranslate_ui(self, *args):
        super().retranslate_ui(*args)
        if hasattr(self, "main_view") and self.main_view:
            self.main_view.retranslate_ui()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            is_max = self._frosted_is_maximized()
            self._is_maximized = is_max
            self.header_bar.set_maximized(is_max)
            self._apply_theme_style()
        elif event.type() == QEvent.Type.ActivationChange:
            is_active = self.isActiveWindow()
            term = self.tab_view.get_active_terminal()
            if term:
                if is_active and term.hasFocus() and term.config.cursor_blink:
                    term.blink_timer.start(500)
                    term.cursor_state = True
                else:
                    term.blink_timer.stop()
                    term.cursor_state = False
                term.update()


def create_terminal_widget(initial_dir: str = "", start_command: str = "") -> QWidget:
    """Creates an embeddable VitreTabView terminal widget for VitreWindowContainer."""
    tab_view = VitreTabView()
    tab_view.create_tab(command=start_command, working_dir=initial_dir, title=_("Terminal"))
    return tab_view


__all__ = [
    "VitreTerminalWindow",
    "create_terminal_widget"
]
