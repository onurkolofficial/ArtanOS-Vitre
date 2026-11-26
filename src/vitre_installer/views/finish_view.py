# -*- coding: utf-8 -*-
"""
Step 6 View: Installation Complete View (Restart Now or Switch to Live System)
Built 100% with Vitre UI components (VitreCard, VitreLayout.horizontal / vertical,
VitreIconBadge, VitreText, VitreButton).
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreIconBadge,
    VitreText,
    VitreButton,
)
from src.vitre_installer.core.models import InstallConfig


class FinishStep(QWidget):
    """Step 6: Final completion screen with Reboot and Live Session options."""
    reboot_requested = Signal()
    live_session_requested = Signal()

    def __init__(self, config: InstallConfig, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self._summary_msg = ""
        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=16, margins=(32, 24, 32, 20))

        card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(28, 28, 28, 28),
            spacing=14,
            radius=16.0,
            id="installer_finish_card",
        )
        card.add_stretch(1)

        # Success Circular Icon Badge (VitreIconBadge)
        ico_badge = VitreIconBadge(
            icon="check",
            size=64,
            icon_size=34,
            variant="success",
            parent=card,
            id="installer_finish_badge",
        )
        card.add_widget(ico_badge, 0, Qt.AlignHCenter)

        self.title_lbl = VitreText(
            _("ArtanOS Installation Completed!"),
            size="title",
            weight="bold",
            variant="primary",
            align="center",
            parent=card,
        )
        card.add_widget(self.title_lbl)

        self.desc_lbl = VitreText(
            "",
            size="body",
            variant="secondary",
            align="center",
            wrap=True,
            parent=card,
        )
        card.add_widget(self.desc_lbl)

        # GRUB Menu & Snapshot Info Card
        grub_card = VitreCard(
            parent=card,
            variant="accent",
            orientation="vertical",
            padding=(14, 10, 14, 10),
            radius=10.0,
            id="installer_finish_grub_card",
        )
        self.grub_info_lbl = VitreText(
            "",
            size="caption",
            weight="semibold",
            variant="accent",
            align="center",
            wrap=True,
            parent=grub_card,
        )
        grub_card.add_widget(self.grub_info_lbl)
        card.add_widget(grub_card)

        card.add_spacer(height=8, stretch=0)

        # Action Buttons: Restart Now & Switch to Live System
        btn_row = VitreLayout.horizontal(spacing=14)
        btn_row.add_stretch(1)

        self.btn_live = VitreButton(
            _("Switch to Live System"),
            icon="desktop",
            variant="secondary",
            parent=card,
            id="installer_btn_switch_live",
        )
        self.btn_live.setFixedSize(210, 40)
        self.btn_live.clicked.connect(self.live_session_requested.emit)
        btn_row.add_widget(self.btn_live)

        self.btn_reboot = VitreButton(
            _("Restart Now"),
            icon="refresh",
            variant="primary",
            parent=card,
            id="installer_btn_reboot_now",
        )
        self.btn_reboot.setFixedSize(210, 40)
        self.btn_reboot.clicked.connect(self.reboot_requested.emit)
        btn_row.add_widget(self.btn_reboot)

        btn_row.add_stretch(1)
        card.add_layout(btn_row)

        card.add_stretch(1)
        root.add_widget(card, 1)

    def set_completion_details(self, summary_msg: str = ""):
        self._summary_msg = summary_msg
        self.retranslate_ui()

    def retranslate_ui(self):
        self.title_lbl.setText(_("ArtanOS Installation Completed!"))
        base = self._summary_msg or _(
            "ArtanOS and the Vitre Desktop Environment have been installed to your computer."
        )
        extra = _("Please remove the installation USB medium when restarting your computer.")
        self.desc_lbl.setText(f"{base}\n{extra}")

        if self.cfg.filesystem == "btrfs":
            self.grub_info_lbl.setText(
                _("GRUB2 Boot Menu configured with: ArtanOS • ArtanOS Safe Mode • Backup Snapshot (@snapshots) • Recovery")
            )
        else:
            self.grub_info_lbl.setText(
                _("GRUB2 Boot Menu configured with: ArtanOS • ArtanOS Safe Mode • Backup Snapshot • Recovery")
            )
        self.btn_live.setText(_("Switch to Live System"))
        self.btn_reboot.setText(_("Restart Now"))


__all__ = ["FinishStep"]
