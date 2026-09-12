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
from src.vitre_shell.qvitre.menu import QVitreMenu
from src.vitre_shell.services.auth_service import is_running_as_admin
from src.vitre_shell.i18n import _

RESIZE_MARGIN = 8


class TerminalTitleBar(QFrame):
    """
    Artan Linux Drag-Enabled Header Bar with tab integration and window actions.
    Supports native Wayland/X11/Windows dragging via startSystemMove,
    smooth proportional un-maximize on drag, and double-click to maximize.
    """
    def __init__(self, window: 'TerminalWindow', parent=None):
        super().__init__(parent)
        self.window = window
        self._is_dragging = False
        self._drag_start_pos: Optional[QPoint] = None
        self._window_start_pos: Optional[QPoint] = None
        self.setFixedHeight(38)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border-bottom: 1px solid rgba(255, 255, 255, 0.08);")

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.window.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        if not self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self._is_dragging = True
            self._drag_start_pos = curr_pos
            self._window_start_pos = self.window.pos()

        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            
            if self.window._is_maximized:
                # Proportional smooth un-maximize under cursor
                max_w = max(1, self.window.width())
                ratio_x = max(0.1, min(0.9, (curr_pos.x() - self.window.x()) / max_w))
                
                self.window._toggle_maximize()
                
                restored_w = self.window.width()
                new_x = int(curr_pos.x() - (restored_w * ratio_x))
                new_y = max(0, curr_pos.y() - 15)
                self.window.move(new_x, new_y)
                self._window_start_pos = QPoint(new_x, new_y)
                self._drag_start_pos = curr_pos

            delta = curr_pos - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            self.window.move(new_pos)
            wh = self.window.windowHandle()
            if wh:
                wh.setPosition(new_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._is_dragging = False
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.window._toggle_maximize()
            event.accept()

    def handle_titlebar_mouse_press(self, event: QMouseEvent):
        self.mousePressEvent(event)

    def handle_titlebar_mouse_move(self, event: QMouseEvent):
        self.mouseMoveEvent(event)

    def handle_titlebar_mouse_release(self, event: QMouseEvent):
        self.mouseReleaseEvent(event)

    def handle_titlebar_double_click(self, event: QMouseEvent):
        self.mouseDoubleClickEvent(event)


class TerminalWindow(QMainWindow):
    """
    Artan Linux Native Terminal Main Window with Frosted Glass Backdrop.
    """
    def __init__(self, initial_dir: str = "", start_command: str = "", parent=None):
        super().__init__(parent)
        self.config = terminal_config
        self.initial_dir = initial_dir
        self.start_command = start_command
        
        self.setMinimumSize(480, 320)
        self.resize(840, 520)

        # Window state
        self._is_maximized = False
        self._normal_geometry = self.geometry()
        self._drag_pos: Optional[QPoint] = None
        self._resizing = False
        self._resize_edge = 0  # Bitmask: 1=Left, 2=Right, 4=Top, 8=Bottom

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._init_ui()
        self._setup_shortcuts()
        self._apply_theme_style()

        # Subscribe to config changes
        self.config.subscribe(self._on_config_changed)

        # Subscribe to language changes
        try:
            from src.vitre_shell.i18n import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            from src.vitre_shell.i18n import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        super().closeEvent(event)

    def _init_ui(self):
        # Central Container
        self.central_widget = QWidget(self)
        self.central_widget.setObjectName("terminalCentralWidget")
        self.central_widget.setStyleSheet("QWidget#terminalCentralWidget { background: transparent; }")
        self.setCentralWidget(self.central_widget)

        self.root_layout = QVBoxLayout(self.central_widget)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # 1. Custom Frameless Titlebar with Tabs
        self.titlebar = TerminalTitleBar(self, self.central_widget)
        titlebar_layout = QHBoxLayout(self.titlebar)
        titlebar_layout.setContentsMargins(8, 0, 8, 0)
        titlebar_layout.setSpacing(6)

        # App Logo (Vector/Emoji/Image Terminal Icon)
        self.app_icon_lbl = QLabel()
        self.app_icon_lbl.setPixmap(IconHelper.pixmap("terminal", "#38bdf8", 16))
        self.app_icon_lbl.setFixedSize(18, 18)
        self.app_icon_lbl.setScaledContents(True)
        titlebar_layout.addWidget(self.app_icon_lbl)

        # VitreTabView holds TabBar + Terminals
        self.tab_view = VitreTabView(self)
        self.tab_view.tab_count_changed.connect(self._on_tab_count_changed)
        self.tab_view.all_tabs_closed.connect(self.close)
        self.tab_view.active_title_changed.connect(self._on_active_title_changed)
        self.tab_view.request_settings.connect(self.open_settings)

        # Attach tab_bar directly into titlebar
        self.tab_view.main_layout.removeWidget(self.tab_view.tab_bar)
        self.tab_view.tab_bar.set_window_handler(self.titlebar)
        titlebar_layout.addWidget(self.tab_view.tab_bar, 1)

        # Map action button references to tab_bar buttons (split removed)
        self.split_h_btn = None
        self.split_v_btn = None
        self.search_btn = self.tab_view.tab_bar.search_btn
        self.quick_cmd_btn = self.tab_view.tab_bar.quick_cmd_btn
        self.settings_btn = self.tab_view.tab_bar.settings_btn

        # Window Controls (—, □, ✕)
        self.min_btn = QPushButton()
        self.min_btn.setFixedSize(26, 26)
        self.min_btn.setIcon(IconHelper.icon("window_minimize", "#e2e8f0", 12))
        self.min_btn.setIconSize(QSize(12, 12))
        self.min_btn.setToolTip(_("Minimize"))
        self.min_btn.clicked.connect(self.showMinimized)
        self._style_header_btn(self.min_btn)
        titlebar_layout.addWidget(self.min_btn)

        self.max_btn = QPushButton()
        self.max_btn.setFixedSize(26, 26)
        self.max_btn.setIcon(IconHelper.icon("window_maximize", "#e2e8f0", 12))
        self.max_btn.setIconSize(QSize(12, 12))
        self.max_btn.setToolTip(_("Maximize (Alt+F10)"))
        self.max_btn.clicked.connect(self._toggle_maximize)
        self._style_header_btn(self.max_btn)
        titlebar_layout.addWidget(self.max_btn)

        self.close_btn = QPushButton()
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setIcon(IconHelper.icon("window_close", "#e2e8f0", 11))
        self.close_btn.setIconSize(QSize(11, 11))
        self.close_btn.setToolTip(_("Close (Alt+F4)"))
        self.close_btn.clicked.connect(self.close)
        self._style_close_btn(self.close_btn)
        titlebar_layout.addWidget(self.close_btn)

        self.root_layout.addWidget(self.titlebar)

        # Admin banner (only when running as root / elevated)
        self._is_admin = is_running_as_admin()
        if self._is_admin:
            self.admin_banner = QFrame(self.central_widget)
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
            self.root_layout.addWidget(self.admin_banner)

        # 2. Main Content Area (Tab View Stack)
        self.root_layout.addWidget(self.tab_view, 1)

        # Create initial tab
        self.tab_view.create_tab(command=self.start_command, working_dir=self.initial_dir, title="Terminal")

    def _style_header_btn(self, btn: QPushButton):
        btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.20);
                border-color: rgba(255, 255, 255, 0.35);
            }
            QPushButton:pressed {
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }
        """)

    def _style_close_btn(self, btn: QPushButton):
        btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.88);
                border-color: #ef4444;
            }
            QPushButton:pressed {
                background: #dc2626;
                border-color: #b91c1c;
            }
        """)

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
        theme_def = ThemeResolver.get_theme(self.config.theme_name, self.config.get("custom_theme"))
        bg = theme_def.get("background", "#0b0f19")
        top_rad = "0px" if self._is_maximized else "8px"
        self.titlebar.setStyleSheet(f"""
            TerminalTitleBar {{
                background: rgba(11, 15, 25, 0.75);
                border-top-left-radius: {top_rad};
                border-top-right-radius: {top_rad};
                border-bottom: 1px solid rgba(56, 189, 248, 0.2);
            }}
        """)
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

    def retranslate_ui(self):
        """Refreshes localized tooltips and propagates to tab view."""
        self.min_btn.setToolTip(_("Minimize"))
        if self.isMaximized() or getattr(self, "_is_maximized", False):
            self.max_btn.setToolTip(_("Restore (Alt+F10)"))
        else:
            self.max_btn.setToolTip(_("Maximize (Alt+F10)"))
        self.close_btn.setToolTip(_("Close (Alt+F4)"))
        if hasattr(self, "tab_view") and self.tab_view:
            self.tab_view.retranslate_ui()

    def _show_quick_commands_menu(self):
        """Displays quick execution commands popup."""
        menu = QVitreMenu(parent=self)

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
            base += f"  [{_("Administrator")}]"
        self.setWindowTitle(base)

    def start_window_drag(self, event: QMouseEvent):
        """Called by children to initiate window movement."""
        self.titlebar._is_dragging = True
        self.titlebar._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        self.titlebar._window_start_pos = self.pos()

    # --------------------------------------------------------------------------- #
    # Window Resizing, Dragging & Maximize
    # --------------------------------------------------------------------------- #
    def _toggle_maximize(self):
        """Toggles window maximized / restored state using native window manager states."""
        if self.isMaximized() or self._is_maximized:
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            is_max = self.isMaximized() or bool(self.windowState() & Qt.WindowState.WindowMaximized)
            self._is_maximized = is_max
            if is_max:
                self.max_btn.setIcon(IconHelper.icon("window_restore", "#e2e8f0", 12))
                self.max_btn.setToolTip(_("Restore (Alt+F10)"))
            else:
                self.max_btn.setIcon(IconHelper.icon("window_maximize", "#e2e8f0", 12))
                self.max_btn.setToolTip(_("Maximize (Alt+F10)"))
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

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.pos()
            edge = self._get_resize_edge(pos)
            if edge != 0:
                self._resizing = True
                self._resize_edge = edge
                self._drag_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            elif self.titlebar.geometry().contains(pos):
                self.start_window_drag(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.pos()
        if self._resizing:
            curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._perform_resize(curr_pos)
        else:
            edge = self._get_resize_edge(pos)
            self._update_cursor_for_edge(edge)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._resizing = False
        self._drag_pos = None
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def _get_resize_edge(self, pos: QPoint) -> int:
        if self._is_maximized:
            return 0
        edge = 0
        w, h = self.width(), self.height()
        if pos.x() <= RESIZE_MARGIN:
            edge |= 1  # Left
        elif pos.x() >= w - RESIZE_MARGIN:
            edge |= 2  # Right
        if pos.y() <= RESIZE_MARGIN:
            edge |= 4  # Top
        elif pos.y() >= h - RESIZE_MARGIN:
            edge |= 8  # Bottom
        return edge

    def _update_cursor_for_edge(self, edge: int):
        if edge in (1, 2):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edge in (4, 8):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif edge in (1 | 4, 2 | 8):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edge in (2 | 4, 1 | 8):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def _perform_resize(self, global_pos: QPoint):
        if not self._drag_pos:
            return
        dx = global_pos.x() - self._drag_pos.x()
        dy = global_pos.y() - self._drag_pos.y()
        self._drag_pos = global_pos

        geo = self.geometry()
        min_w, min_h = self.minimumWidth(), self.minimumHeight()

        if self._resize_edge & 1:  # Left
            new_w = max(min_w, geo.width() - dx)
            geo.setLeft(geo.right() - new_w)
        elif self._resize_edge & 2:  # Right
            geo.setWidth(max(min_w, geo.width() + dx))

        if self._resize_edge & 4:  # Top
            new_h = max(min_h, geo.height() - dy)
            geo.setTop(geo.bottom() - new_h)
        elif self._resize_edge & 8:  # Bottom
            geo.setHeight(max(min_h, geo.height() + dy))

        self.setGeometry(geo)

    def paintEvent(self, event):
        painter = QPainter(self)
        theme_def = ThemeResolver.get_theme(self.config.theme_name, self.config.get("custom_theme"))
        bg_hex = theme_def.get("background", "#0b0f19")
        opacity = self.config.opacity
        
        bg_qcol = QColor(bg_hex)
        tint = QColor(bg_qcol.red(), bg_qcol.green(), bg_qcol.blue(), int(opacity * 255))
        
        corner_r = 0 if self._is_maximized else 10
        border_col = QColor(56, 189, 248, 80) if not self._is_maximized else QColor(0, 0, 0, 0)
        
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border_col,
            corner_radius=corner_r,
            blur_enabled=self.config.blur_enabled
        )


def create_terminal_widget(initial_dir: str = "", start_command: str = "") -> QWidget:
    """Creates an embeddable VitreTabView terminal widget for VitreWindowContainer."""
    tab_view = VitreTabView()
    tab_view.create_tab(command=start_command, working_dir=initial_dir, title="Terminal")
    return tab_view


__all__ = ["TerminalWindow", "TerminalTitleBar", "create_terminal_widget"]
