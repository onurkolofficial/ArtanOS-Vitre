# -*- coding: utf-8 -*-
"""
Vitre Drivers - Overview View
Summary dashboard view featuring Vitre UI stat cards, vendor badges, and quick actions.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, Signal

from src.vitre_ui import (
    VitreLayout,
    VitreText,
    VitreButton,
    VitreCard,
    VitreBanner,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.layouts.stat_card import DriverStatCard


class OverviewView(QWidget):
    """
    Overview page rendering hardware counts, driver readiness, and quick actions.
    """
    action_requested = Signal(str)  # "scan" | "update_all" | "open_gpu"

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=14, margins=(20, 20, 20, 20))

        # Title & Subtitle
        self.lbl_title = VitreText(_("System Drivers"), parent=self)
        self.lbl_title.setStyleSheet("font-size: 20px; font-weight: 800; background: transparent;")
        root.addWidget(self.lbl_title)

        self.lbl_sub = VitreText(_("View, install and update hardware drivers"), parent=self)
        self.lbl_sub.setStyleSheet("font-size: 12.5px; opacity: 0.75; background: transparent;")
        root.addWidget(self.lbl_sub)
        root.addSpacing(4)

        # 2x2 Grid of Stat Cards
        grid = VitreLayout.grid(spacing=12)
        self.card_total = DriverStatCard("harddrive", "0", _("Total Devices"), _("Detected hardware"), "#38bdf8", parent=self, theme=self.theme)
        self.card_active = DriverStatCard("check_circle", "0", _("Active"), _("Driver installed"), "#10b981", parent=self, theme=self.theme)
        self.card_update = DriverStatCard("download", "0", _("Update"), _("New version available"), "#f59e0b", parent=self, theme=self.theme)
        self.card_missing = DriverStatCard("shield", "0", _("Missing"), _("Driver not found"), "#ef4444", parent=self, theme=self.theme)

        grid.addWidget(self.card_total, 0, 0)
        grid.addWidget(self.card_active, 0, 1)
        grid.addWidget(self.card_update, 1, 0)
        grid.addWidget(self.card_missing, 1, 1)
        root.addLayout(grid)
        root.addSpacing(6)

        # Quick Actions Row
        actions_row = VitreLayout.horizontal(spacing=10)

        self.btn_scan = VitreButton(text=_("Rescan"), icon="refresh", variant="primary", parent=self)
        self.btn_scan.setFixedHeight(36)
        self.btn_scan.clicked.connect(lambda: self.action_requested.emit("scan"))
        actions_row.addWidget(self.btn_scan)

        self.btn_update_all = VitreButton(text=_("Update All"), icon="download", variant="secondary", parent=self)
        self.btn_update_all.setFixedHeight(36)
        self.btn_update_all.clicked.connect(lambda: self.action_requested.emit("update_all"))
        actions_row.addWidget(self.btn_update_all)

        self.btn_gpu = VitreButton(text=_("Graphics Settings"), icon="gpu", variant="secondary", parent=self)
        self.btn_gpu.setFixedHeight(36)
        self.btn_gpu.clicked.connect(lambda: self.action_requested.emit("open_gpu"))
        actions_row.addWidget(self.btn_gpu)

        actions_row.addStretch(1)
        root.addLayout(actions_row)
        root.addSpacing(6)

        # Information Banner
        self.banner = VitreBanner(
            text=_("Open source drivers are recommended; proprietary drivers may provide additional features."),
            variant="info",
            icon="info",
            parent=self,
        )
        root.addWidget(self.banner)

        root.addStretch(1)

    def set_stats(self, total: int, active: int, updates: int, missing: int):
        self.card_total.set_value(str(total))
        self.card_active.set_value(str(active))
        self.card_update.set_value(str(updates))
        self.card_missing.set_value(str(missing))

    def retranslate_ui(self):
        self.lbl_title.setText(_("System Drivers"))
        self.lbl_sub.setText(_("View, install and update hardware drivers"))
        self.card_total.retranslate(_("Total Devices"), _("Detected hardware"))
        self.card_active.retranslate(_("Active"), _("Driver installed"))
        self.card_update.retranslate(_("Update"), _("New version available"))
        self.card_missing.retranslate(_("Missing"), _("Driver not found"))
        self.btn_scan.setText(_("Rescan"))
        self.btn_update_all.setText(_("Update All"))
        self.btn_gpu.setText(_("Graphics Settings"))
        self.banner.set_text(_("Open source drivers are recommended; proprietary drivers may provide additional features."))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        for c in (self.card_total, self.card_active, self.card_update, self.card_missing):
            if hasattr(c, "update_theme"):
                c.update_theme(self.theme)

