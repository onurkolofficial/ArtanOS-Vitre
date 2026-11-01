# -*- coding: utf-8 -*-
"""
Vitre Terminal - Main View (TerminalMainView)
Primary application screen view containing tab navigation, terminal workspaces, and admin status banner.
"""

from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QFrame
)
from src.vitre_ui import VitreLayout, VitreLabel, VitreText
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_shell.services.auth_service import is_running_as_admin
from src.vitre_terminal.controllers.terminal_controller import TerminalController
from src.vitre_terminal.widgets.tab_view import VitreTabView
from src.vitre_ui.core.svgicons import SvgIconHelper


class TerminalMainView(QWidget):
    """
    Main workspace view hosting the terminal tabs, admin badge, and embedded workspace.
    """
    request_settings = Signal()
    all_tabs_closed = Signal()

    def __init__(self, controller: Optional[TerminalController] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.controller = controller or TerminalController(parent=self)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")

        self._init_ui()
        self._wire_controller()

    def _init_ui(self):
        layout = VitreLayout.vertical(parent=self, spacing=0, margins=0)

        # 1. Administrator Warning Banner (Only displayed when running elevated / root)
        self._is_admin = is_running_as_admin()
        if self._is_admin:
            self.admin_banner = QFrame(self)
            self.admin_banner.setObjectName("terminalAdminBanner")
            self.admin_banner.setFixedHeight(24)
            self.admin_banner.setStyleSheet(
                "QFrame#terminalAdminBanner { background: #dc2626; border-bottom: 1px solid #991b1b; }"
            )
            banner_layout = VitreLayout.horizontal(parent=self.admin_banner, spacing=8, margins=(12, 0, 12, 0))

            shield_lbl = VitreLabel(parent=self.admin_banner)
            shield_lbl.setPixmap(SvgIconHelper.pixmap("shield", "#ffffff", 13))
            shield_lbl.setFixedSize(13, 13)
            shield_lbl.setScaledContents(True)
            banner_layout.addWidget(shield_lbl)

            admin_lbl = VitreText(_("Administrator Terminal — Running with root privileges"), size=11, weight="semibold", color="#ffffff", parent=self.admin_banner)
            admin_lbl.setStyleSheet("background: transparent; border: none;")
            banner_layout.addWidget(admin_lbl)

            banner_layout.addStretch(1)

            hint_lbl = VitreText(_("Warning: All commands will execute as administrator"), size=10, color="rgba(255,255,255,0.90)", parent=self.admin_banner)
            hint_lbl.setStyleSheet("color: rgba(255,255,255,0.90); font-size: 10px; background: transparent; border: none;")
            banner_layout.addWidget(hint_lbl)

            layout.addWidget(self.admin_banner)

        # 2. Tab View Container
        self.tab_view = VitreTabView(self)
        self.tab_view.request_settings.connect(self.request_settings.emit)
        self.tab_view.all_tabs_closed.connect(self.all_tabs_closed.emit)
        layout.addWidget(self.tab_view, 1)

    def _wire_controller(self):
        # Forward tab bar events to controller
        tb = self.tab_view.tab_bar
        tb.new_tab_requested.connect(lambda: self.controller.create_tab())
        tb.close_tab_requested.connect(self.controller.close_tab)
        tb.tab_selected.connect(self.controller.switch_tab)
        tb.duplicate_tab_requested.connect(self.controller.duplicate_tab)
        tb.close_other_tabs_requested.connect(self.controller.close_other_tabs)
        tb.close_right_tabs_requested.connect(self.controller.close_right_tabs)

    def create_tab(self, command: str = "", working_dir: str = "", title: str = "Terminal"):
        return self.tab_view.create_tab(command=command, working_dir=working_dir, title=title)

    def close_active_tab(self):
        if self.tab_view.tab_bar.active_tab_id:
            self.tab_view.close_tab(self.tab_view.tab_bar.active_tab_id)

    def switch_next_tab(self):
        self.tab_view.switch_next_tab()

    def switch_prev_tab(self):
        self.tab_view.switch_prev_tab()

    def switch_to_tab_index(self, index: int):
        self.tab_view.switch_to_tab_index(index)

    def retranslate_ui(self):
        if hasattr(self, "tab_view") and self.tab_view:
            self.tab_view.retranslate_ui()
