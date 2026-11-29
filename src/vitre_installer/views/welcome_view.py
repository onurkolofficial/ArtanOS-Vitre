# -*- coding: utf-8 -*-
"""
Step 1 View: Welcome to the ArtanOS Installation Wizard
Built 100% with Vitre UI components (VitreCard, VitreLayout.vertical,
VitreIcon, VitreText).
"""

from typing import Optional, Tuple
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreIcon,
    VitreText,
)
from src.vitre_installer.core.models import InstallConfig


class WelcomeStep(QWidget):
    """Step 1: Greeting and welcome message before the installation begins."""
    validity_changed = Signal(bool, str)

    def __init__(self, config: InstallConfig, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=16, margins=(48, 26, 48, 22))

        card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(36, 30, 36, 30),
            spacing=16,
            radius=18.0,
            id="installer_welcome_card",
        )
        card.add_stretch(1)

        card.add_widget(
            VitreIcon(icon="artan", size=88, variant="accent", parent=card),
            0,
            Qt.AlignHCenter,
        )

        self.title_lbl = VitreText(
            _("Welcome to ArtanOS"),
            size=26,
            weight="bold",
            variant="primary",
            align="center",
            parent=card,
        )
        card.add_widget(self.title_lbl)

        self.desc_lbl = VitreText(
            _("Thank you for choosing ArtanOS. This wizard will guide you through the installation step by step."),
            size="body",
            variant="secondary",
            align="center",
            wrap=True,
            parent=card,
        )
        card.add_widget(self.desc_lbl)

        # Gentle reminder card
        info_card = VitreCard(
            parent=card,
            variant="accent",
            orientation="horizontal",
            padding=(16, 12, 16, 12),
            spacing=12,
            radius=12.0,
            id="installer_welcome_info_card",
        )
        info_card.add_widget(
            VitreIcon(icon="alert", size=20, variant="warning", parent=info_card),
            0,
            Qt.AlignVCenter,
        )
        self.info_lbl = VitreText(
            _("Before you begin, make sure your important data is backed up."),
            size="caption",
            weight="medium",
            variant="primary",
            wrap=True,
            parent=info_card,
        )
        info_card.add_widget(self.info_lbl, 1)
        card.add_widget(info_card)

        self.hint_lbl = VitreText(
            _("You can go back and change your choices at any time before the installation begins."),
            size="caption",
            variant="muted",
            align="center",
            wrap=True,
            parent=card,
        )
        card.add_widget(self.hint_lbl)

        card.add_stretch(1)
        root.add_widget(card, 1)

    def is_valid(self) -> Tuple[bool, str]:
        return True, _("Welcome — click Next to continue.")

    def retranslate_ui(self):
        self.title_lbl.setText(_("Welcome to ArtanOS"))
        self.desc_lbl.setText(
            _("Thank you for choosing ArtanOS. This wizard will guide you through the installation step by step.")
        )
        self.info_lbl.setText(_("Before you begin, make sure your important data is backed up."))
        self.hint_lbl.setText(
            _("You can go back and change your choices at any time before the installation begins.")
        )


__all__ = ["WelcomeStep"]
