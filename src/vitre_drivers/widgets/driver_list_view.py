# -*- coding: utf-8 -*-
"""
Vitre Drivers - Driver List View (QTable)
Shows driver rows with vendor badge, version pills, status, and actions.
"""

from typing import List
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QLineEdit, QMenu
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QAction

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


STATUS_STYLES = {
    "active": ("#10b981", _("Active")),
    "update_available": ("#f59e0b", _("Update Available")),
    "missing": ("#ef4444", _("Missing")),
    "error": ("#ef4444", _("Error")),
}


class DriverListView(QWidget):
    install_requested = Signal(str, str)   # package, id
    remove_requested = Signal(str, str)
    update_requested = Signal(str, str)
    details_requested = Signal(str)

    def __init__(self, category: str = "graphics", theme=None, parent=None):
        super().__init__(parent)
        self.category = category
        self.theme = theme
        self._entries: List = []
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.update_theme(theme)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        # Header: title + search + refresh
        hdr = QHBoxLayout()
        hdr.setSpacing(8)
        self.lbl_cat = QLabel(self._category_title(), self)
        self.lbl_cat.setStyleSheet("font-size: 14px; font-weight: 700;")
        hdr.addWidget(self.lbl_cat)

        self.search = QLineEdit(self)
        self.search.setPlaceholderText(_("Search..."))
        self.search.setFixedHeight(30)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        hdr.addWidget(self.search, 1)

        self.btn_refresh = QPushButton(self)
        self.btn_refresh.setObjectName("refreshBtn")
        self.btn_refresh.setFixedSize(30, 30)
        self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", "#38bdf8", 14))
        self.btn_refresh.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_refresh.setToolTip(_("Refresh"))
        self.btn_refresh.clicked.connect(lambda: self.install_requested.emit("__refresh__", ""))
        hdr.addWidget(self.btn_refresh)

        root.addLayout(hdr)

        # Table
        self.table = QTableWidget(0, 5, self)
        self.table.setObjectName("driversTable")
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
        self.table.horizontalHeader().setFixedHeight(32)
        # Column widths — kompakt ama butonlar sığacak şekilde genişletildi
        self.table.setColumnWidth(0, 285)
        self.table.setColumnWidth(1, 155)
        self.table.setColumnWidth(2, 165)
        self.table.setColumnWidth(3, 135)
        self.table.setColumnWidth(4, 195)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.itemDoubleClicked.connect(lambda it: self._on_details(it.row()))
        root.addWidget(self.table, 1)

        # Empty placeholder
        self.empty = QLabel(_("No device found in this category."), self)
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet("color: #94a3b8; padding: 16px;")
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
        return titles.get(self.category, self.category)

    def set_entries(self, entries: List):
        # Filter by category if not 'all'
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
            # Device column: icon + name + pci
            dev_item = QTableWidgetItem(f"{e.name}  ({e.pci_addr})" if e.pci_addr else e.name)
            try:
                dev_item.setIcon(SvgIconHelper.icon(e.icon or "driver", "#38bdf8", 16))
            except Exception:
                pass
            dev_item.setData(Qt.UserRole, e.id)
            self.table.setItem(row, 0, dev_item)

            drv = e.current_driver or "—"
            drv_item = QTableWidgetItem(drv)
            drv_item.setToolTip(f"Paket: {e.package or '—'}")
            self.table.setItem(row, 1, drv_item)

            ver = e.version_current or "—"
            if e.version_available and e.version_available != e.version_current:
                ver = f"{ver} → {e.version_available}"
            ver_item = QTableWidgetItem(ver)
            ver_item.setToolTip(f"Mevcut: {e.version_current or '—'}\nUygun: {e.version_available or '—'}")
            self.table.setItem(row, 2, ver_item)

            status_color, status_text = STATUS_STYLES.get(e.status, ("#94a3b8", e.status))
            st_item = QTableWidgetItem(status_text)
            st_item.setForeground(QColor(status_color))
            st_item.setData(Qt.UserRole, e.status)
            self.table.setItem(row, 3, st_item)

            # Actions — kompakt ama ferah: yükseklik arttırıldı, sığmayan butonlar düzeltildi
            cell = QWidget(self.table)
            cell.setStyleSheet("background: transparent;")
            hl = QHBoxLayout(cell)
            hl.setContentsMargins(6, 4, 6, 4)
            hl.setSpacing(6)
            if e.status == "missing":
                btn = QPushButton(_("Install"), cell)
                btn.setFixedHeight(26)
                btn.setMinimumWidth(72)
                btn.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 7px; padding: 0 12px; font-size: 11px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
                btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
                btn.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.install_requested.emit(pkg, eid))
                hl.addWidget(btn)
            elif e.status == "update_available":
                btn = QPushButton(_("Update"), cell)
                btn.setFixedHeight(26)
                btn.setMinimumWidth(78)
                btn.setStyleSheet("QPushButton { background: #f59e0b; color: white; border-radius: 7px; padding: 0 12px; font-size: 11px; font-weight: 600; } QPushButton:hover { background: #d97706; }")
                btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
                btn.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.update_requested.emit(pkg, eid))
                hl.addWidget(btn)
            elif e.status == "active" and e.package:
                # Kaldır butonu listelerden kaldırıldı — yalnızca detay İşlemler sekmesinde
                pass
            # Details button always
            btn2 = QPushButton(cell)
            btn2.setFixedSize(26, 26)
            btn2.setIcon(SvgIconHelper.icon("info", "#64748b", 13))
            btn2.setToolTip(_("Details"))
            btn2.setStyleSheet("QPushButton { background: transparent; border: 1px solid transparent; border-radius: 7px; } QPushButton:hover { background: rgba(100,116,139,0.12); border-color: rgba(100,116,139,0.20); }")
            btn2.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn2.clicked.connect(lambda _, eid=e.id: self.details_requested.emit(eid))
            hl.addWidget(btn2)
            hl.addStretch(1)
            self.table.setCellWidget(row, 4, cell)
            self.table.setRowHeight(row, 38)

        # Apply search filter if text present
        if self.search.text().strip():
            self._filter(self.search.text())

    def _filter(self, text: str):
        needle = text.strip().lower()
        for row in range(self.table.rowCount()):
            show = True
            if needle:
                # check device name, driver, status
                dev = self.table.item(row, 0).text().lower() if self.table.item(row, 0) else ""
                drv = self.table.item(row, 1).text().lower() if self.table.item(row, 1) else ""
                show = (needle in dev or needle in drv)
            self.table.setRowHidden(row, not show)
        # toggle empty visibility when all hidden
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

    def _show_context_menu(self, pos):
        idx = self.table.indexAt(pos)
        if not idx.isValid():
            return
        row = idx.row()
        if row < 0 or row >= len(self._entries):
            return
        e = self._entries[row]
        from src.vitre_shell.qvitre.menu import QVitreMenu
        menu = QVitreMenu(theme=self.theme, parent=self.table)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        # Details
        menu.add_action(_("Details"), lambda: self.details_requested.emit(e.id), icon_name="info")
        menu.addSeparator()
        if e.status == "missing":
            menu.add_action(_("Install"), lambda: self.install_requested.emit(e.package, e.id), icon_name="download")
        elif e.status == "update_available":
            menu.add_action(_("Update"), lambda: self.update_requested.emit(e.package, e.id), icon_name="download")
        elif e.status == "active" and e.package:
            menu.add_action(_("Remove"), lambda: self.remove_requested.emit(e.package, e.id), icon_name="trash")
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _on_details(self, row: int):
        if 0 <= row < len(self._entries):
            self.details_requested.emit(self._entries[row].id)

    def _combo_qss(self, theme) -> str:
        if not theme:
            return ""
        is_light = getattr(theme, "mode", "dark") == "light"
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.12)"
        menu_bg = getattr(theme, "menu_bg", "#ffffff" if is_light else "rgba(18,22,34,0.96)")
        # unified SelectBox styling - popup matches panel design, no black glitch
        return f"""
            QComboBox {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 4px 8px 4px 10px;
                color: {theme.text};
                min-height: 22px;
            }}
            QComboBox:hover {{ border-color: rgba(56,189,248,0.35); }}
            QComboBox:focus {{ border-color: #38bdf8; }}
            QComboBox::drop-down {{ border: none; width: 22px; }}
            QComboBox::down-arrow {{ width: 10px; height: 10px; }}
            QComboBox QAbstractItemView {{
                background: {menu_bg};
                border: 1px solid {border};
                border-radius: 8px;
                selection-background-color: #38bdf8;
                selection-color: white;
                outline: none;
                padding: 4px;
            }}
            QComboBox QAbstractItemView::item {{
                min-height: 26px;
                padding: 4px 8px;
                border-radius: 6px;
                color: {theme.text};
            }}
            QComboBox QAbstractItemView::item:selected {{
                background: #38bdf8;
                color: white;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background: {"rgba(0,0,0,0.06)" if is_light else "rgba(255,255,255,0.08)"};
            }}
        """

    def update_theme(self, theme):
        self.theme = theme
        if not theme:
            return
        mode = getattr(theme, "mode", "dark")
        is_light = (mode == "light")
        self.lbl_cat.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {theme.text};")
        self.search.setStyleSheet(f"""
            QLineEdit {{
                background: {"rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"};
                border: 1px solid {"rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.12)"};
                border-radius: 8px; padding: 0 10px; color: {theme.text};
            }}
            QLineEdit:focus {{ border-color: #38bdf8; }}
        """)
        # yenile butonu - glass tasarım ile uyumlu
        refresh_bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        refresh_border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.12)"
        refresh_hover = "rgba(0,0,0,0.06)" if is_light else "rgba(255,255,255,0.10)"
        self.btn_refresh.setStyleSheet(f"""
            QPushButton#refreshBtn {{
                background: {refresh_bg};
                border: 1px solid {refresh_border};
                border-radius: 8px;
            }}
            QPushButton#refreshBtn:hover {{
                background: {refresh_hover};
                border-color: rgba(56,189,248,0.35);
            }}
            QPushButton#refreshBtn:pressed {{
                background: {"rgba(0,0,0,0.10)" if is_light else "rgba(255,255,255,0.14)"};
            }}
        """)
        hdr_bg = "rgba(0,0,0,0.04)" if is_light else "rgba(255,255,255,0.04)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.08)"
        self.table.setStyleSheet(f"""
            QTableWidget#driversTable {{
                background: transparent; border: 1px solid {border}; border-radius: 12px;
            }}
            QHeaderView::section {{
                background: {hdr_bg}; color: {theme.text_secondary}; font-weight: 600; font-size: 11px;
                border: none; border-bottom: 1px solid {border}; padding: 6px 10px;
            }}
            QTableWidget::item {{
                padding: 6px 10px; border-bottom: 1px solid {border}; color: {theme.text};
            }}
            QTableWidget::item:selected {{
                background: rgba(56,189,248,0.12); color: {theme.text};
            }}
        """)
        self.empty.setStyleSheet(f"color: {theme.text_muted}; padding: 16px;")

    def retranslate_ui(self):
        self.lbl_cat.setText(self._category_title())
        self.search.setPlaceholderText(_("Search..."))
        self.btn_refresh.setToolTip(_("Refresh"))
        headers = [_("Device"), _("Driver"), _("Version"), _("Status"), _("Operation")]
        self.table.setHorizontalHeaderLabels(headers)
        self.empty.setText(_("No device found in this category."))
