# -*- coding: utf-8 -*-
"""
Step 4 View: User Account, Hostname, Password & Autologin Configuration
Built 100% with Vitre UI components (VitreCard, VitreLayout.horizontal / vertical,
VitreIcon, VitreText, VitreInput, VitreCheckbox).
"""

import re
from typing import Optional, Tuple
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget, QLineEdit

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreIcon,
    VitreText,
    VitreInput,
    VitreCheckbox,
)
from src.vitre_installer.core.models import InstallConfig


class UserStep(QWidget):
    """Step 4: User account and computer identity setup."""
    validity_changed = Signal(bool, str)

    def __init__(self, config: InstallConfig, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self._username_manually_edited = False
        self._hostname_manually_edited = False
        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=12, margins=(24, 16, 24, 12))

        card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(20, 16, 20, 16),
            spacing=12,
            id="installer_user_card",
        )

        # Header
        hdr = VitreLayout.horizontal(spacing=10)
        hdr.add_widget(VitreIcon(icon="user", size=22, variant="accent", parent=card))
        self.title_lbl = VitreText(
            _("Create Your User Account"),
            size="subtitle",
            weight="bold",
            variant="primary",
            parent=card,
        )
        hdr.add_widget(self.title_lbl, 1)
        card.add_layout(hdr)

        # Row 1: Full Name & Username
        row1 = VitreLayout.horizontal(spacing=14)

        col_full = VitreLayout.vertical(spacing=4)
        self.lbl_fullname = VitreText(_("Your Full Name:"), size="caption", weight="semibold", variant="secondary", parent=card)
        col_full.add_widget(self.lbl_fullname)
        self.inp_fullname = VitreInput(placeholder=_("e.g. Onur Kol"), parent=card, id="installer_inp_fullname")
        self.inp_fullname.setFixedHeight(36)
        self.inp_fullname.textChanged.connect(self._on_fullname_changed)
        col_full.add_widget(self.inp_fullname)
        row1.add_layout(col_full, 1)

        col_user = VitreLayout.vertical(spacing=4)
        self.lbl_username = VitreText(_("Username (login account):"), size="caption", weight="semibold", variant="secondary", parent=card)
        col_user.add_widget(self.lbl_username)
        self.inp_username = VitreInput(placeholder=_("e.g. onur"), parent=card, id="installer_inp_username")
        self.inp_username.setFixedHeight(36)
        self.inp_username.textEdited.connect(self._on_username_edited)
        self.inp_username.textChanged.connect(self._validate_and_sync)
        col_user.add_widget(self.inp_username)
        row1.add_layout(col_user, 1)

        card.add_layout(row1)

        # Row 2: Computer Name (Hostname)
        col_host = VitreLayout.vertical(spacing=4)
        self.lbl_hostname = VitreText(_("Computer Name (Hostname on network):"), size="caption", weight="semibold", variant="secondary", parent=card)
        col_host.add_widget(self.lbl_hostname)
        self.inp_hostname = VitreInput(placeholder="artan-pc", text=self.cfg.hostname, parent=card, id="installer_inp_hostname")
        self.inp_hostname.setFixedHeight(36)
        self.inp_hostname.textEdited.connect(self._on_hostname_edited)
        self.inp_hostname.textChanged.connect(self._validate_and_sync)
        col_host.add_widget(self.inp_hostname)
        card.add_layout(col_host)

        # Row 3: Password & Confirm Password
        row3 = VitreLayout.horizontal(spacing=14)

        col_pw1 = VitreLayout.vertical(spacing=4)
        self.lbl_pw1 = VitreText(_("Password:"), size="caption", weight="semibold", variant="secondary", parent=card)
        col_pw1.add_widget(self.lbl_pw1)
        self.inp_pw1 = VitreInput(placeholder=_("Enter a strong password"), parent=card, id="installer_inp_pw1")
        self.inp_pw1.setEchoMode(QLineEdit.Password)
        self.inp_pw1.setFixedHeight(36)
        self.inp_pw1.textChanged.connect(self._validate_and_sync)
        col_pw1.add_widget(self.inp_pw1)
        row3.add_layout(col_pw1, 1)

        col_pw2 = VitreLayout.vertical(spacing=4)
        self.lbl_pw2 = VitreText(_("Confirm Password:"), size="caption", weight="semibold", variant="secondary", parent=card)
        col_pw2.add_widget(self.lbl_pw2)
        self.inp_pw2 = VitreInput(placeholder=_("Repeat password"), parent=card, id="installer_inp_pw2")
        self.inp_pw2.setEchoMode(QLineEdit.Password)
        self.inp_pw2.setFixedHeight(36)
        self.inp_pw2.textChanged.connect(self._validate_and_sync)
        col_pw2.add_widget(self.inp_pw2)
        row3.add_layout(col_pw2, 1)

        card.add_layout(row3)

        # Password status & Autologin checkbox
        self.pw_hint_lbl = VitreText("", size="caption", weight="medium", variant="accent", parent=card)
        card.add_widget(self.pw_hint_lbl)

        self.chk_autologin = VitreCheckbox(
            _("Log in automatically without asking for a password at boot"),
            checked=self.cfg.autologin,
            parent=card,
            id="installer_chk_autologin",
        )
        self.chk_autologin.toggled.connect(self._on_autologin_toggled)
        card.add_widget(self.chk_autologin)

        card.add_stretch(1)
        root.add_widget(card, 1)

    @staticmethod
    def _slugify(text: str) -> str:
        tr_map = str.maketrans("ğüşıöçĞÜŞİÖÇ", "gusiocgusioc")
        s = text.translate(tr_map).lower().strip()
        parts = re.findall(r"[a-z0-9]+", s)
        return parts[0] if parts else ""

    def _on_fullname_changed(self, text: str):
        self.cfg.full_name = text.strip()
        slug = self._slugify(text)
        if not self._username_manually_edited and slug:
            self.inp_username.setText(slug)
            if not self._hostname_manually_edited:
                self.inp_hostname.setText(f"{slug}-artan")
        self._validate_and_sync()

    def _on_username_edited(self, text: str):
        self._username_manually_edited = bool(text.strip())
        if not self._hostname_manually_edited and text.strip():
            self.inp_hostname.setText(f"{text.strip().lower()}-artan")

    def _on_hostname_edited(self, text: str):
        self._hostname_manually_edited = bool(text.strip())

    def _on_autologin_toggled(self, checked: bool):
        self.cfg.autologin = bool(checked)

    def _validate_and_sync(self):
        self.cfg.full_name = self.inp_fullname.text().strip()
        self.cfg.username = self.inp_username.text().strip().lower()
        self.cfg.hostname = self.inp_hostname.text().strip().lower()
        self.cfg.password = self.inp_pw1.text()

        ok, msg = self.is_valid()
        self.validity_changed.emit(ok, msg)

    def is_valid(self) -> Tuple[bool, str]:
        u = self.inp_username.text().strip()
        h = self.inp_hostname.text().strip()
        p1 = self.inp_pw1.text()
        p2 = self.inp_pw2.text()

        if not u:
            self.pw_hint_lbl.setText(_("Please enter a username (e.g. 'onur')."))
            self.pw_hint_lbl.set_variant("secondary")
            return False, _("Username is required.")
        if not re.match(r"^[a-z_][a-z0-9_-]{0,30}$", u):
            self.pw_hint_lbl.setText(_("Username must start with a lowercase letter and contain only a-z, 0-9, -, _."))
            self.pw_hint_lbl.set_variant("danger")
            return False, _("Invalid username format.")
        if u == "root":
            self.pw_hint_lbl.setText(_("'root' is reserved. Choose a personal username."))
            self.pw_hint_lbl.set_variant("danger")
            return False, _("Username cannot be 'root'.")
        if not h or not re.match(r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,62}$", h):
            self.pw_hint_lbl.setText(_("Hostname must contain only letters, digits, and hyphens."))
            self.pw_hint_lbl.set_variant("danger")
            return False, _("Invalid hostname.")
        if not p1:
            self.pw_hint_lbl.setText(_("Please enter a password for your user account."))
            self.pw_hint_lbl.set_variant("secondary")
            return False, _("Password is required.")
        if p1 != p2:
            self.pw_hint_lbl.setText(_("Passwords do not match."))
            self.pw_hint_lbl.set_variant("danger")
            return False, _("Passwords do not match.")

        strength = _("Strong") if len(p1) >= 8 else _("Acceptable")
        self.pw_hint_lbl.setText(f"✓ {_('Account ready')}: {u}@{h} ({_('Password')}: {strength})")
        self.pw_hint_lbl.set_variant("success")
        return True, f"{_('User')}: {u}@{h}"

    def retranslate_ui(self):
        self.title_lbl.setText(_("Create Your User Account"))
        self.lbl_fullname.setText(_("Your Full Name:"))
        self.inp_fullname.setPlaceholderText(_("e.g. Onur Kol"))
        self.lbl_username.setText(_("Username (login account):"))
        self.inp_username.setPlaceholderText(_("e.g. onur"))
        self.lbl_hostname.setText(_("Computer Name (Hostname on network):"))
        self.lbl_pw1.setText(_("Password:"))
        self.inp_pw1.setPlaceholderText(_("Enter a strong password"))
        self.lbl_pw2.setText(_("Confirm Password:"))
        self.inp_pw2.setPlaceholderText(_("Repeat password"))
        self.chk_autologin.setText(_("Log in automatically without asking for a password at boot"))
        self._validate_and_sync()


__all__ = ["UserStep"]
