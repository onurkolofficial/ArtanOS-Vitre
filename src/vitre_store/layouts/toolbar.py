# -*- coding: utf-8 -*-
"""
Vitre Store - Header Toolbar Layout
Hosts navigation history (Back / Forward), active view title, and refresh action.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreLayout,
    VitreButton,
    VitreText,
    VitreCard,
)


class StoreToolbar(VitreCard):
    """
    Store top toolbar hosting navigation history, active view title, and reload action.
    """
    back_requested = Signal()
    forward_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.theme = theme
        self.setObjectName("storeToolbar")
        self.setFixedHeight(48)
        self.setStyleSheet("""
            QFrame#storeToolbar {
                background: rgba(15, 23, 42, 0.45);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 0px;
            }
        """)

        self._init_ui()

    def _init_ui(self):
        layout = VitreLayout.horizontal(parent=self, spacing=8, margins=(12, 4, 14, 4))

        # 1. Back / Forward Navigation Buttons
        self.btn_back = VitreButton(icon_name="arrow_left", variant="ghost", parent=self)
        self.btn_back.setFixedSize(30, 30)
        self.btn_back.setToolTip(_("Back"))
        self.btn_back.setEnabled(False)
        self.btn_back.clicked.connect(self.back_requested.emit)
        layout.addWidget(self.btn_back)

        self.btn_forward = VitreButton(icon_name="arrow_right", variant="ghost", parent=self)
        self.btn_forward.setFixedSize(30, 30)
        self.btn_forward.setToolTip(_("Forward"))
        self.btn_forward.setEnabled(False)
        self.btn_forward.clicked.connect(self.forward_requested.emit)
        layout.addWidget(self.btn_forward)

        # 2. View Title
        self.title_lbl = VitreText(_("Discover"), parent=self)
        self.title_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #f8fafc; background: transparent; padding-left: 6px;")
        layout.addWidget(self.title_lbl)

        layout.addStretch(1)

        # 3. Refresh Action
        self.btn_refresh = VitreButton(icon_name="refresh", variant="ghost", parent=self)
        self.btn_refresh.setFixedSize(32, 32)
        self.btn_refresh.setToolTip(_("Refresh Catalog"))
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        layout.addWidget(self.btn_refresh)

    def set_title(self, text: str):
        self.title_lbl.setText(text)

    def set_history_state(self, can_back: bool, can_forward: bool):
        self.btn_back.setEnabled(can_back)
        self.btn_forward.setEnabled(can_forward)

    def retranslate_ui(self):
        self.btn_back.setToolTip(_("Back"))
        self.btn_forward.setToolTip(_("Forward"))
        self.btn_refresh.setToolTip(_("Refresh Catalog"))

