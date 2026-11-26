# -*- coding: utf-8 -*-
"""
Vitre Installer - Bottom Navigation & Validation Footer Bar (InstallerNavFooter)
Built purely with VitreCard, VitreLayout.horizontal, VitreIcon, VitreText, and VitreButton.
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreIcon,
    VitreText,
    VitreButton,
)


class InstallerNavFooter(VitreCard):
    """Fixed bottom navigation bar displaying step status, Back, and Next/Install buttons."""
    back_clicked = Signal()
    next_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(
            parent=parent,
            variant="subtle",
            radius=12.0,
            id="installer_nav_footer",
        )
        self.setFixedHeight(58)
        self._init_ui()

    def _init_ui(self):
        lay = VitreLayout.horizontal(self, spacing=12, margins=(24, 10, 24, 10))

        self.status_icon = VitreIcon(icon="info", size=16, variant="accent", parent=self)
        lay.add_widget(self.status_icon, 0, Qt.AlignVCenter)

        self.status_text = VitreText("", size="caption", weight="medium", variant="secondary", parent=self)
        lay.add_widget(self.status_text, 1, Qt.AlignVCenter)

        self.btn_back = VitreButton(f"<  {_('Back')}", variant="secondary", parent=self, id="installer_btn_back")
        self.btn_back.setFixedSize(116, 36)
        self.btn_back.clicked.connect(self.back_clicked.emit)
        lay.add_widget(self.btn_back, 0)

        self.btn_next = VitreButton(f"{_('Next')}  >", variant="primary", parent=self, id="installer_btn_next")
        self.btn_next.setFixedSize(136, 36)
        self.btn_next.clicked.connect(self.next_clicked.emit)
        lay.add_widget(self.btn_next, 0)

    def set_status(self, is_valid: bool, message: str):
        self.status_text.setText(message)
        if is_valid:
            self.status_icon.set_icon("check", variant="accent")
            self.status_text.set_variant("secondary")
        else:
            self.status_icon.set_icon("alert", variant="warning")
            self.status_text.set_variant("warning")
