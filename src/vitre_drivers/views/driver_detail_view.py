# -*- coding: utf-8 -*-
"""
Vitre Drivers - Driver Detail View
In-depth device inspector and driver operation manager using Vitre UI components.
"""

from typing import Optional, List
from PySide6.QtWidgets import QWidget, QScrollArea, QFrame, QTextEdit
from PySide6.QtCore import Qt, Signal

from src.vitre_ui import (
    VitreLayout,
    VitreText,
    VitreButton,
    VitreCard,
    VitreBadge,
    VitreSwitch,
    VitreSelectBox,
    VitreTabWidget,
    apply_vitre_scrollbar_style,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.core.driver_detector import DriverEntry


class DriverDetailView(QWidget):
    """
    Detailed hardware inspector, settings adjuster, and driver operation surface.
    """
    back_requested = Signal()
    install_requested = Signal(str, str)   # package, id
    remove_requested = Signal(str, str)
    update_requested = Signal(str, str)

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.entry: Optional[DriverEntry] = None
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=12, margins=(16, 16, 16, 16))

        # Top Bar: Back button + Device Title + Status Badge
        top_bar = VitreLayout.horizontal(spacing=10)

        self.btn_back = VitreButton(text=_("Back"), icon="chevron_left", variant="secondary", parent=self)
        self.btn_back.setFixedHeight(34)
        self.btn_back.clicked.connect(self.back_requested.emit)
        top_bar.addWidget(self.btn_back)

        self.lbl_dev_name = VitreText("", parent=self)
        self.lbl_dev_name.setStyleSheet("font-size: 16px; font-weight: 700; background: transparent;")
        top_bar.addWidget(self.lbl_dev_name)

        self.badge_status = VitreBadge(text="", variant="neutral", parent=self)
        top_bar.addWidget(self.badge_status)

        top_bar.addStretch(1)
        root.addLayout(top_bar)

        # Tab widget for sections
        self.tabs = VitreTabWidget(parent=self)

        # Tab 1: Overview
        tab_info = QWidget()
        lay_info = VitreLayout.vertical(parent=tab_info, spacing=10, margins=(12, 12, 12, 12))

        self.card_info = VitreCard(parent=tab_info)
        c_lay = VitreLayout.vertical(parent=self.card_info, spacing=8, margins=(16, 14, 16, 14))

        self.info_rows = {}
        for key, label in [
            ("vendor", _("Vendor")),
            ("category", _("Category")),
            ("driver", _("Active Driver")),
            ("package", _("Package")),
            ("version", _("Version")),
            ("pci", _("PCI Address")),
            ("device_id", _("Device ID")),
            ("source", _("License")),
        ]:
            r_lay = VitreLayout.horizontal(spacing=12)
            lbl_k = VitreText(label, parent=self.card_info)
            lbl_k.setFixedWidth(130)
            lbl_k.setStyleSheet("opacity: 0.7; font-size: 12px; font-weight: 600;")
            lbl_v = VitreText("—", parent=self.card_info)
            lbl_v.setStyleSheet("font-size: 12px;")
            r_lay.addWidget(lbl_k)
            r_lay.addWidget(lbl_v, 1)
            c_lay.addLayout(r_lay)
            self.info_rows[key] = lbl_v

        lay_info.addWidget(self.card_info)
        lay_info.addStretch(1)
        self.tabs.addTab(tab_info, _("Overview"))

        # Tab 2: Operations
        tab_ops = QWidget()
        lay_ops = VitreLayout.vertical(parent=tab_ops, spacing=12, margins=(12, 12, 12, 12))

        self.card_ops = VitreCard(parent=tab_ops)
        ops_lay = VitreLayout.vertical(parent=self.card_ops, spacing=12, margins=(16, 16, 16, 16))

        ops_title = VitreText(_("Driver Actions"), parent=self.card_ops)
        ops_title.setStyleSheet("font-size: 14px; font-weight: 700;")
        ops_lay.addWidget(ops_title)

        ops_desc = VitreText(_("Perform maintenance operations on this hardware driver."), parent=self.card_ops)
        ops_desc.setStyleSheet("font-size: 12px; opacity: 0.75;")
        ops_lay.addWidget(ops_desc)

        btn_row = VitreLayout.horizontal(spacing=10)
        self.btn_install = VitreButton(text=_("Install Driver"), icon="download", variant="primary", parent=self.card_ops)
        self.btn_install.clicked.connect(self._on_install)
        btn_row.addWidget(self.btn_install)

        self.btn_update = VitreButton(text=_("Update Driver"), icon="refresh", variant="warning", parent=self.card_ops)
        self.btn_update.clicked.connect(self._on_update)
        btn_row.addWidget(self.btn_update)

        self.btn_remove = VitreButton(text=_("Remove Driver"), icon="trash", variant="danger", parent=self.card_ops)
        self.btn_remove.clicked.connect(self._on_remove)
        btn_row.addWidget(self.btn_remove)

        btn_row.addStretch(1)
        ops_lay.addLayout(btn_row)

        lay_ops.addWidget(self.card_ops)
        lay_ops.addStretch(1)
        self.tabs.addTab(tab_ops, _("Operations"))

        root.addWidget(self.tabs, 1)

    def set_entry(self, entry: DriverEntry):
        self.entry = entry
        if not entry:
            return

        self.lbl_dev_name.setText(entry.name)

        status_key = getattr(entry, "status", "active")
        self.badge_status.setText(status_key.replace("_", " ").capitalize())
        self.badge_status.set_variant("success" if status_key == "active" else ("warning" if status_key == "update_available" else "danger"))

        self.info_rows["vendor"].setText(getattr(entry, "vendor", "—") or "—")
        self.info_rows["category"].setText(getattr(entry, "category", "—").capitalize() or "—")
        self.info_rows["driver"].setText(getattr(entry, "current_driver", "—") or "—")
        self.info_rows["package"].setText(getattr(entry, "package", "—") or "—")
        self.info_rows["version"].setText(getattr(entry, "version_current", "—") or "—")
        self.info_rows["pci"].setText(getattr(entry, "pci_addr", "—") or "—")
        self.info_rows["device_id"].setText(getattr(entry, "device_id", "—") or "—")
        self.info_rows["source"].setText(_("Open Source") if getattr(entry, "is_open_source", True) else _("Proprietary"))

        # Operation buttons state
        has_pkg = bool(getattr(entry, "package", None))
        self.btn_install.setEnabled(has_pkg and status_key == "missing")
        self.btn_update.setEnabled(has_pkg and status_key == "update_available")
        self.btn_remove.setEnabled(has_pkg and status_key == "active")

    def _on_install(self):
        if self.entry and self.entry.package:
            self.install_requested.emit(self.entry.package, self.entry.id)

    def _on_update(self):
        if self.entry and self.entry.package:
            self.update_requested.emit(self.entry.package, self.entry.id)

    def _on_remove(self):
        if self.entry and self.entry.package:
            self.remove_requested.emit(self.entry.package, self.entry.id)

    def retranslate_ui(self):
        self.btn_back.setText(_("Back"))
        self.tabs.setTabText(0, _("Overview"))
        self.tabs.setTabText(1, _("Operations"))
        self.btn_install.setText(_("Install Driver"))
        self.btn_update.setText(_("Update Driver"))
        self.btn_remove.setText(_("Remove Driver"))

