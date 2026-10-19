"""
Vitre Terminal - Main Application Window (Vitre Terminal)
A native PySide6 desktop terminal emulator with tabbed navigation, split panes,
live frosted glass blur backdrop, settings center, and Artan Linux design language.
"""

import sys
import os
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QMenu, QGraphicsScene, QGraphicsBlurEffect, QApplication,
    QFrame
)
from PySide6.QtCore import Qt, QPoint, QSize, QRect, Signal, QEvent
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QCursor, QIcon, QKeySequence, QShortcut,
    QMouseEvent, QGuiApplication
)

from src.vitre_terminal.config import terminal_config
from src.vitre_terminal.themes import ThemeResolver
from src.vitre_terminal.tab_view import VitreTabView
from src.vitre_terminal.settings_dialog import TerminalSettingsDialog
from src.vitre_terminal.icon_helper import IconHelper
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur, disable_window_blur
from src.vitre_ui import VitreWindow, VitreTheme
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_shell.services.auth_service import is_running_as_admin
from src.vitre_shell.core.i18n import _

RESIZE_MARGIN = 8


class TerminalWindow(VitreWindow):
    """
    Artan Linux Native Terminal Main Window powered by Vitre UI.
    """
    def __init__(self, initial_dir: str = "", start_command: str = "", parent=None):
        super().__init__(
            title=_("Terminal"),
            app_id="vitre-terminal",
            icon="terminal",
            width=840,
            height=520,
            min_width=480,
            min_height=320,
            show_title=False,
            parent=parent
        )
        self.config = terminal_config
        self.initial_dir = initial_dir
        self.start_command = start_command

        self._init_ui()
        self._setup_shortcuts()
        self._apply_theme_style()

        # Subscribe to config changes
        self.config.subscribe(self._on_config_changed)

    def _init_ui(self):
        # VitreTabView holds TabBar + Terminals
        self.tab_view = VitreTabView(self)
        self.tab_view.tab_count_changed.connect(self._on_tab_count_changed)
        self.tab_view.all_tabs_closed.connect(self.close)
        self.tab_view.active_title_changed.connect(self._on_active_title_changed)
        self.tab_view.request_settings.connect(self.open_settings)

        # Attach tab_bar directly into header bar center slot
        self.tab_view.main_layout.removeWidget(self.tab_view.tab_bar)
        self.tab_view.tab_bar.set_window_handler(self.header_bar)
        self.header_bar.set_center_widget(self.tab_view.tab_bar)

        # Map action button references to tab_bar buttons (split removed)
        self.split_h_btn = None
        self.split_v_btn = None
        self.search_btn = self.tab_view.tab_bar.search_btn
        self.quick_cmd_btn = self.tab_view.tab_bar.quick_cmd_btn
        self.settings_btn = self.tab_view.tab_bar.settings_btn

        # Compatibility aliases for header bar and window controls
        self.titlebar = self.header_bar
        self.min_btn = self.header_bar.controls.btn_min
        self.max_btn = self.header_bar.controls.btn_max
        self.close_btn = self.header_bar.controls.btn_close

        # Content container
        content_container = QWidget(self)
        content_lay = QVBoxLayout(content_container)
        content_lay.setContentsMargins(0, 0, 0, 0)
        content_lay.setSpacing(0)

        # Admin banner (only when running as root / elevated)
        self._is_admin = is_running_as_admin()
        if self._is_admin:
            self.admin_banner = QFrame(content_container)
            self.admin_banner.setObjectName("terminalAdminBanner")
            self.admin_banner.setFixedHeight(24)
            self.admin_banner.setStyleSheet(
                "QFrame#terminalAdminBanner { background: #dc2626; border-bottom: 1px solid #991b1b; }"
            )
            banner_layout = QHBoxLayout(self.admin_banner)
            banner_layout.setContentsMargins(12, 0, 12, 0)
            banner_layout.setSpacing(8)
            shield_lbl = QLabel(self.admin_banner)
            shield_lbl.setPixmap(IconHelper.pixmap("shield", "#ffffff", 13))
            shield_lbl.setFixedSize(13, 13)
            shield_lbl.setScaledContents(True)
            banner_layout.addWidget(shield_lbl)
            admin_lbl = QLabel(_("Administrator Terminal — Running with root privileges"), self.admin_banner)
            admin_lbl.setStyleSheet("color: #ffffff; font-weight: 600; font-size: 11px; background: transparent; border: none;")
            banner_layout.addWidget(admin_lbl)
            banner_layout.addStretch(1)
            hint_lbl = QLabel(_("Warning: All commands will execute as administrator"), self.admin_banner)
            hint_lbl.setStyleSheet("color: rgba(255,255,255,0.90); font-size: 10px; background: transparent; border: none;")
            banner_layout.addWidget(hint_lbl)
            content_lay.addWidget(self.admin_banner)

        content_lay.addWidget(self.tab_view, 1)
        self.set_content_widget(content_container)

        # Create initial tab
        self.tab_view.create_tab(command=self.start_command, working_dir=self.initial_dir, title="Terminal")

    def _setup_shortcuts(self):
        """Registers window-level accelerators."""
        QShortcut(QKeySequence("Ctrl+Shift+T"), self, lambda: self.tab_view.create_tab())
        QShortcut(QKeySequence("Ctrl+Shift+W"), self, lambda: self.tab_view.close_tab(self.tab_view.tab_bar.active_tab_id))
        QShortcut(QKeySequence("Ctrl+Page_Down"), self, self.tab_view.switch_next_tab)
        QShortcut(QKeySequence("Ctrl+Page_Up"), self, self.tab_view.switch_prev_tab)
        QShortcut(QKeySequence("Ctrl+,"), self, self.open_settings)
        QShortcut(QKeySequence("Ctrl+Shift+F"), self, self._trigger_search)
        QShortcut(QKeySequence("Alt+F10"), self, self._toggle_maximize)
        for i in range(1, 10):
            QShortcut(QKeySequence(f"Alt+{i}"), self, lambda idx=i-1: self.tab_view.switch_to_tab_index(idx))

    def showEvent(self, event):
        super().showEvent(event)
        if self.config.blur_enabled:
            enable_window_blur(self, "vitre-terminal")

    def moveEvent(self, event):
        super().moveEvent(event)
        if self.config.blur_enabled:
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._is_maximized:
            self._normal_geometry = self.geometry()
        if self.config.blur_enabled:
            self.update()

    def _apply_theme_style(self):
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.apply_palette(VitreTheme.current())
        if self.config.blur_enabled:
            enable_window_blur(self, "vitre-terminal")
        else:
            disable_window_blur(self)
        self.update()

    def _on_config_changed(self, key: str, value):
        if key in ("theme", "custom_theme", "opacity", "blur_enabled"):
            self._apply_theme_style()

    def open_settings(self):
        """Displays the non-modal Settings window (focus loss no longer hides/blocks)."""
        try:
            if hasattr(self, '_settings_dlg') and self._settings_dlg is not None:
                try:
                    if self._settings_dlg.isVisible():
                        self._settings_dlg.raise_()
                        self._settings_dlg.activateWindow()
                        return
                except RuntimeError:
                    pass
        except Exception:
            pass
        # Look up parent container if available
        container = None
        curr = self
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    container = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        dlg = TerminalSettingsDialog(container or self)
        self._settings_dlg = dlg
        if container and hasattr(container, "register_child_dialog"):
            container.register_child_dialog(dlg, is_modal=False)
        dlg.show()
        try:
            dlg.raise_()
            dlg.activateWindow()
        except Exception:
            pass

    def _trigger_search(self):
        term = self.tab_view.get_active_terminal()
        if term:
            term.open_search()

    def retranslate_ui(self, *args):
        """Refreshes localized tooltips and propagates to tab view."""
        super().retranslate_ui(*args)
        if hasattr(self, "tab_view") and self.tab_view:
            self.tab_view.retranslate_ui()

    def _show_quick_commands_menu(self):
        """Displays quick execution commands popup."""
        menu = VitreMenu(parent=self)

        commands = [
            (_("System Resources (top / htop)"), "htop\n" if os.name != "nt" else "Get-Process\n", "sliders"),
            (_("Disk Usage (df -h)"), "df -h\n" if os.name != "nt" else "Get-PSDrive\n", "folder"),
            (_("Memory Status (free -m)"), "free -m\n" if os.name != "nt" else "Get-CimInstance Win32_OperatingSystem\n", "battery"),
            (_("Network Info (ip addr)"), "ip addr\n" if os.name != "nt" else "ipconfig\n", "network"),
            (_("System Information (uname -a / neofetch)"), "uname -a\n" if os.name != "nt" else "systeminfo\n", "info"),
            (_("Clear Screen (clear)"), "clear\n" if os.name != "nt" else "cls\n", "refresh"),
        ]

        for title, cmd, icon_name in commands:
            act = menu.addAction(title, lambda c=cmd: self._send_quick_cmd(c))
            act.setIcon(IconHelper.icon(icon_name, "#38bdf8", 14))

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
        if getattr(self, "_is_admin", False):
            base += f"  [{_('Administrator')}]"
        self.setWindowTitle(base)

    def start_window_drag(self, event: QMouseEvent):
        """Called by children to initiate window movement."""
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.mousePressEvent(event)

    # --------------------------------------------------------------------------- #
    # Window Resizing, Dragging & Maximize
    # --------------------------------------------------------------------------- #
    def _toggle_maximize(self):
        """Toggles window maximized / restored state using native window manager states."""
        super()._toggle_maximize()
        self._apply_theme_style()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            is_max = self._frosted_is_maximized()
            self._is_maximized = is_max
            self.header_bar.set_maximized(is_max)
            self._apply_theme_style()
        elif event.type() == QEvent.Type.ActivationChange:
            # Propagate activation to active terminal so cursor hides when window inactive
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
    tab_view.create_tab(command=start_command, working_dir=initial_dir, title="Terminal")
    return tab_view


VitreTerminalWindow = TerminalWindow

__all__ = ["TerminalWindow", "VitreTerminalWindow", "TerminalTitleBar", "create_terminal_widget"]
