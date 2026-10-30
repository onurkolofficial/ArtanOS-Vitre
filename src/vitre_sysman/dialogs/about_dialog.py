# -*- coding: utf-8 -*-
"""
Vitre System Manager - About Dialog
Modern, theme-reactive, frosted-glass acrylic About dialog presenting system telemetry overview.
"""

import sys
import os
import platform
from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreDialog, VitreButton, VitreCard, SvgIconHelper
)
from src.vitre_sysman.core.constants import APP_ID, APP_VERSION


class SysmanAboutDialog(VitreDialog):
    """
    Standard native About dialog for Artan Linux System Manager.
    Displays app branding, version info, developer attribution, and host platform summary.
    """

    def __init__(self, parent: Optional[QWidget] = None, theme=None, **kwargs):
        super().__init__(
            title=_("About"),
            icon_name="info",
            parent=parent,
            modal=True,
            theme=theme,
            **kwargs,
        )

        self.setMinimumWidth(440)
        self.setMaximumWidth(520)

        self._build_content()
        self.adjustSize()

    def _build_content(self):
        # 1. Branding Header Card
        brand_card = VitreCard(parent=self.content_widget, radius=12.0)
        card_l = QHBoxLayout(brand_card)
        card_l.setContentsMargins(16, 16, 16, 16)
        card_l.setSpacing(16)

        # Vector Logo
        logo_lbl = QLabel(brand_card)
        logo_lbl.setFixedSize(52, 52)
        logo_lbl.setAlignment(Qt.AlignCenter)
        logo_lbl.setPixmap(SvgIconHelper.pixmap("sysman", "#38bdf8", 44))
        card_l.addWidget(logo_lbl)

        # Title & Subtitle
        text_box = QVBoxLayout()
        text_box.setSpacing(3)

        title_lbl = QLabel(_("System Manager"), brand_card)
        title_lbl.setFont(QFont("Inter", 14, QFont.Bold))
        text_box.addWidget(title_lbl)

        ver_lbl = QLabel(f"v{APP_VERSION} · Vitre Edition", brand_card)
        ver_lbl.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: 600;")
        text_box.addWidget(ver_lbl)

        desc_lbl = QLabel(
            _("System processes, hardware resources, active applications and services monitor."),
            brand_card
        )
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.75); font-size: 11.5px;")
        text_box.addWidget(desc_lbl)

        card_l.addLayout(text_box, 1)
        self.content_layout.addWidget(brand_card)

        # 2. System Architecture Card
        specs_card = VitreCard(parent=self.content_widget, radius=10.0)
        specs_l = QVBoxLayout(specs_card)
        specs_l.setContentsMargins(14, 12, 14, 12)
        specs_l.setSpacing(6)

        def _add_spec_row(label: str, value: str):
            row = QHBoxLayout()
            row.setSpacing(8)
            l_lbl = QLabel(label, specs_card)
            l_lbl.setStyleSheet("color: rgba(148, 163, 184, 0.9); font-size: 11.5px;")
            r_lbl = QLabel(value, specs_card)
            r_lbl.setFont(QFont("Inter", 11, QFont.DemiBold))
            row.addWidget(l_lbl)
            row.addStretch(1)
            row.addWidget(r_lbl)
            specs_l.addLayout(row)

        _add_spec_row(_("Operating System:"), "Artan Linux (Vitre DE)")
        _add_spec_row(_("Compositor:"), "Arvit Wayland Compositor (wlroots 0.18)")
        _add_spec_row(_("CPU Architecture:"), platform.machine())
        _add_spec_row(_("Logical Cores:"), str(os.cpu_count() or 4))

        self.content_layout.addWidget(specs_card)

        # 3. Close Button
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(0, 8, 0, 0)
        btn_layout.addStretch(1)

        btn_close = VitreButton(
            _("Close"),
            variant="primary",
            size="md",
            parent=self.content_widget
        )
        btn_close.clicked.connect(self.accept)
        btn_close.setDefault(True)
        btn_close.setFocus()
        btn_layout.addWidget(btn_close)

        self.content_layout.addLayout(btn_layout)

    @classmethod
    def show_about(cls, parent: Optional[QWidget] = None) -> None:
        """Instantiates and executes the modal SysmanAboutDialog."""
        dlg = cls(parent=parent)
        dlg.exec()


__all__ = ["SysmanAboutDialog"]

