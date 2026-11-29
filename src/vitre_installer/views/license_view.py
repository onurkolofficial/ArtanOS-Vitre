# -*- coding: utf-8 -*-
"""
Step 2 View: License Agreement
Built 100% with Vitre UI components (VitreCard, VitreLayout.vertical /
horizontal, VitreIcon, VitreText, VitreCheckbox, VitreLogView).
"""

from pathlib import Path
from typing import Optional, Tuple
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreIcon,
    VitreText,
    VitreCheckbox,
    VitreLogView,
)
from src.vitre_installer.core.models import InstallConfig


def _load_license_text() -> str:
    """Loads the GPL-3.0 license text from the project or the Debian system path."""
    candidates = [
        Path(__file__).resolve().parents[3] / "LICENSE",
        Path("/usr/share/common-licenses/GPL-3"),
        Path("/usr/share/common-licenses/GPL-3.0"),
    ]
    for path in candidates:
        try:
            if path.is_file():
                return path.read_text(encoding="utf-8")
        except Exception:
            continue
    return _(
        "ArtanOS is free software: you can redistribute it and/or modify it under the terms of the "
        "GNU General Public License as published by the Free Software Foundation, either version 3 "
        "of the License, or (at your option) any later version. ArtanOS is distributed in the hope "
        "that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of "
        "MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE."
    )


class LicenseStep(QWidget):
    """Step 2: Displays the GPL-3.0 license agreement and requires acceptance."""
    validity_changed = Signal(bool, str)

    def __init__(self, config: InstallConfig, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self._license_text = _load_license_text()
        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=12, margins=(24, 14, 24, 12))

        card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(18, 14, 18, 14),
            spacing=10,
            id="installer_license_card",
        )

        # Header
        hdr = VitreLayout.horizontal(spacing=10)
        hdr.add_widget(VitreIcon(icon="document", size=22, variant="accent", parent=card))
        hdr_col = VitreLayout.vertical(spacing=2)
        self.title_lbl = VitreText(
            _("License Agreement"),
            size="subtitle",
            weight="bold",
            variant="primary",
            parent=card,
        )
        hdr_col.add_widget(self.title_lbl)
        self.subtitle_lbl = VitreText(
            _("Please read the following license agreement carefully. You must accept its terms to continue."),
            size="caption",
            variant="secondary",
            wrap=True,
            parent=card,
        )
        hdr_col.add_widget(self.subtitle_lbl)
        hdr.add_layout(hdr_col, 1)
        card.add_layout(hdr)

        # Scrollable license text
        self.license_view = VitreLogView(parent=card, id="installer_license_text")
        self.license_view.set_text(self._license_text)
        card.add_widget(self.license_view, 1)

        # Acceptance checkbox
        self.chk_accept = VitreCheckbox(
            _("I have read and accept the terms of the GNU General Public License v3."),
            checked=self.cfg.license_accepted,
            parent=card,
            id="installer_chk_accept_license",
        )
        self.chk_accept.toggled.connect(self._on_accept_toggled)
        card.add_widget(self.chk_accept)

        root.add_widget(card, 1)

    def _on_accept_toggled(self, checked: bool):
        self.cfg.license_accepted = bool(checked)
        ok, msg = self.is_valid()
        self.validity_changed.emit(ok, msg)

    def is_valid(self) -> Tuple[bool, str]:
        if not self.cfg.license_accepted:
            return False, _("You must accept the license agreement to continue.")
        return True, _("License agreement accepted.")

    def retranslate_ui(self):
        self.title_lbl.setText(_("License Agreement"))
        self.subtitle_lbl.setText(
            _("Please read the following license agreement carefully. You must accept its terms to continue.")
        )
        self.chk_accept.setText(_("I have read and accept the terms of the GNU General Public License v3."))


__all__ = ["LicenseStep"]
