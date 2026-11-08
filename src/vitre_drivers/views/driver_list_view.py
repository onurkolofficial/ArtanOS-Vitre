# -*- coding: utf-8 -*-
"""
Vitre Drivers - Driver List View
Tabular listing of hardware devices and drivers using VitreTableWidget and Vitre UI controls.
"""

from typing import List, Optional
from PySide6.QtWidgets import (
    QWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor

from src.vitre_ui import (
    VitreLayout,
    VitreText,
    VitreButton,
    VitreInput,
    VitreTableWidget,
    VitreBadge,
    VitreMenu,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_drivers.core.constants import STATUS_COLORS, STATUS_LABELS


class DriverListView(QWidget):
    """
    Category-filtered driver table with live search and inline operations.
    """
    install_requested = Signal(str, str)   # package, id
    remove_requested = Signal(str, str)
    update_requested = Signal(str, str)
    details_requested = Signal(str)

    def __init__(self, category: str = "graphics", theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.category = category
        self.theme = theme
        self._entries: List = []
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=10, margins=(16, 16, 16, 16))

        # Top bar: Title + Search input + Refresh button
        top_bar = VitreLayout.horizontal(spacing=10)

        self.lbl_cat = VitreText(self._category_title(), parent=self)
        self.lbl_cat.setStyleSheet("font-size: 16px; font-weight: 700; background: transparent;")
        top_bar.addWidget(self.lbl_cat)

        self.search = VitreInput(placeholder=_("Search..."), parent=self)
        self.search.setFixedHeight(34)
        self.search.textChanged.connect(self._filter)
        top_bar.addWidget(self.search, 1)

        self.btn_refresh = VitreButton(icon="refresh", variant="ghost", size="icon", parent=self)
        self.btn_refresh.setFixedSize(34, 34)
        self.btn_refresh.setToolTip(_("Refresh"))
        self.btn_refresh.clicked.connect(lambda: self.install_requested.emit("__refresh__", ""))
        top_bar.addWidget(self.btn_refresh)

        root.addLayout(top_bar)

        # Drivers Table
        self.table = VitreTableWidget(0, 5, parent=self)
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFocusPolicy(Qt.StrongFocus)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)

        headers = [_("Device"), _("Driver"), _("Version"), _("Status"), _("Operation")]
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setFixedHeight(34)

        self.table.setColumnWidth(0, 290)
        self.table.setColumnWidth(1, 150)
        self.table.setColumnWidth(2, 160)
        self.table.setColumnWidth(3, 140)
        self.table.setColumnWidth(4, 180)

        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.itemDoubleClicked.connect(lambda it: self._on_details(it.row()))
        root.addWidget(self.table, 1)

        # Empty state message
        self.empty = VitreText(_("No device found in this category."), align=Qt.AlignCenter, parent=self)
        self.empty.setStyleSheet("opacity: 0.6; font-size: 13px; padding: 24px;")
        self.empty.hide()
        root.addWidget(self.empty)

    def _category_title(self) -> str:
        titles = {
            "graphics": _("Graphics Cards"),
            "network": _("Network Devices"),
            "audio": _("Audio Devices"),
            "bluetooth": _("Bluetooth"),
            "processor": _("Processor"),
            "storage": _("Storage"),
            "monitors": _("Monitors"),
            "mouse_keyboard": _("Mouse and Keyboard"),
            "camera": _("Camera"),
            "power": _("Power"),
            "usb": _("USB"),
            "other": _("Other Devices"),
            "all": _("All Drivers"),
        }
        return titles.get(self.category, self.category.capitalize())

    def set_entries(self, entries: List):
        if self.category != "all":
            filtered = [e for e in entries if getattr(e, "category", "") == self.category]
        else:
            filtered = list(entries)
        self._entries = filtered
        self._populate(filtered)

    def _populate(self, entries: List):
        self.table.setRowCount(0)
        if not entries:
            self.empty.show()
            self.table.hide()
            return
        self.empty.hide()
        self.table.show()
        self.table.setRowCount(len(entries))

        for row, e in enumerate(entries):
            # 0. Device name + icon
            dev_item = QTableWidgetItem(f"{e.name}  ({e.pci_addr})" if getattr(e, "pci_addr", None) else e.name)
            try:
                dev_item.setIcon(SvgIconHelper.icon(getattr(e, "icon", "driver"), "#38bdf8", 16))
            except Exception:
                pass
            dev_item.setData(Qt.UserRole, e.id)
            self.table.setItem(row, 0, dev_item)

            # 1. Driver name
            drv = getattr(e, "current_driver", "") or "—"
            drv_item = QTableWidgetItem(drv)
            drv_item.setToolTip(f"{_('Package')}: {getattr(e, 'package', '—')}")
            self.table.setItem(row, 1, drv_item)

            # 2. Version
            ver_curr = getattr(e, "version_current", "") or "—"
            ver_avail = getattr(e, "version_available", "")
            ver_str = ver_curr
            if ver_avail and ver_avail != ver_curr:
                ver_str = f"{ver_curr} → {ver_avail}"
            ver_item = QTableWidgetItem(ver_str)
            self.table.setItem(row, 2, ver_item)

            # 3. Status Badge
            status_key = getattr(e, "status", "active")
            status_text = _(STATUS_LABELS.get(status_key, status_key))
            status_color = STATUS_COLORS.get(status_key, "#94a3b8")

            badge = VitreBadge(
                text=status_text,
                variant="success" if status_key == "active" else ("warning" if status_key == "update_available" else "danger"),
                parent=self.table,
            )
            badge_container = QWidget(self.table)
            badge_container.setStyleSheet("background: transparent;")
            bc_lay = VitreLayout.horizontal(parent=badge_container, margins=(6, 4, 6, 4))
            bc_lay.addWidget(badge, 0, Qt.AlignVCenter)
            bc_lay.addStretch(1)
            self.table.setCellWidget(row, 3, badge_container)

            # 4. Action Buttons
            cell = QWidget(self.table)
            cell.setStyleSheet("background: transparent;")
            hl = VitreLayout.horizontal(parent=cell, spacing=6, margins=(6, 4, 6, 4))

            if status_key == "missing":
                btn = VitreButton(text=_("Install"), variant="primary", size="sm", parent=cell)
                btn.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.install_requested.emit(pkg, eid))
                hl.addWidget(btn)
            elif status_key == "update_available":
                btn = VitreButton(text=_("Update"), variant="warning", size="sm", parent=cell)
                btn.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.update_requested.emit(pkg, eid))
                hl.addWidget(btn)

            btn_details = VitreButton(icon="info", variant="ghost", size="icon", parent=cell)
            btn_details.setFixedSize(28, 28)
            btn_details.setToolTip(_("Details"))
            btn_details.clicked.connect(lambda _, eid=e.id: self.details_requested.emit(eid))
            hl.addWidget(btn_details)
            hl.addStretch(1)

            self.table.setCellWidget(row, 4, cell)
            self.table.setRowHeight(row, 42)

        if self.search.text().strip():
            self._filter(self.search.text())

    def _filter(self, text: str):
        needle = text.strip().lower()
        for row in range(self.table.rowCount()):
            show = True
            if needle:
                dev = self.table.item(row, 0).text().lower() if self.table.item(row, 0) else ""
                drv = self.table.item(row, 1).text().lower() if self.table.item(row, 1) else ""
                show = (needle in dev or needle in drv)
            self.table.setRowHidden(row, not show)

        any_visible = any(not self.table.isRowHidden(r) for r in range(self.table.rowCount()))
        if self.table.rowCount() > 0 and not any_visible and needle:
            self.empty.setText(_("No search results found."))
            self.empty.show()
        else:
            if self.table.rowCount() == 0:
                self.empty.setText(_("No device found in this category."))
                self.empty.show()
            else:
                self.empty.hide()

    def _on_details(self, row: int):
        if row >= 0 and row < len(self._entries):
            e = self._entries[row]
            self.details_requested.emit(e.id)

    def _show_context_menu(self, pos):
        idx = self.table.indexAt(pos)
        if not idx.isValid():
            return
        row = idx.row()
        if row < 0 or row >= len(self._entries):
            return
        e = self._entries[row]
        menu = VitreMenu(theme=self.theme, parent=self.table)
        menu.add_action(_("Details"), lambda: self.details_requested.emit(e.id), icon_name="info")
        menu.addSeparator()
        if getattr(e, "status", "") == "missing":
            menu.add_action(_("Install"), lambda: self.install_requested.emit(e.package, e.id), icon_name="download")
        elif getattr(e, "status", "") == "update_available":
            menu.add_action(_("Update"), lambda: self.update_requested.emit(e.package, e.id), icon_name="refresh")
        menu.popup(self.table.viewport().mapToGlobal(pos))

    def retranslate_ui(self):
        self.lbl_cat.setText(self._category_title())
        self.search.setPlaceholderText(_("Search..."))
        self.btn_refresh.setToolTip(_("Refresh"))
        self.empty.setText(_("No device found in this category."))
        headers = [_("Device"), _("Driver"), _("Version"), _("Status"), _("Operation")]
        self.table.setHorizontalHeaderLabels(headers)

