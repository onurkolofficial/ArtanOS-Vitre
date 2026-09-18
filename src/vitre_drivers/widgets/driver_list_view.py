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
    "active": ("#10b981", _("Aktif")),
    "update_available": ("#f59e0b", _("Güncelleme Var")),
    "missing": ("#ef4444", _("Eksik")),
    "error": ("#ef4444", _("Hata")),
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
        self.search.setPlaceholderText(_("Ara..."))
        self.search.setFixedHeight(30)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        hdr.addWidget(self.search, 1)

        self.btn_refresh = QPushButton(self)
        self.btn_refresh.setFixedSize(30, 30)
        self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", "#38bdf8", 14))
        self.btn_refresh.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_refresh.setToolTip(_("Yenile"))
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
        headers = [_("Aygıt"), _("Sürücü"), _("Sürüm"), _("Durum"), _("İşlem")]
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setFixedHeight(28)
        # Column widths
        self.table.setColumnWidth(0, 300)
        self.table.setColumnWidth(1, 160)
        self.table.setColumnWidth(2, 140)
        self.table.setColumnWidth(3, 130)
        self.table.setColumnWidth(4, 180)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.itemDoubleClicked.connect(lambda it: self._on_details(it.row()))
        root.addWidget(self.table, 1)

        # Empty placeholder
        self.empty = QLabel(_("Bu kategoride aygıt bulunamadı."), self)
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet("color: #94a3b8; padding: 16px;")
        self.empty.hide()
        root.addWidget(self.empty)

    def _category_title(self) -> str:
        titles = {
            "graphics": _("Grafik Kartları"),
            "network": _("Ağ Aygıtları"),
            "audio": _("Ses Aygıtları"),
            "other": _("Diğer Aygıtlar"),
            "all": _("Tüm Sürücüler"),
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

            # Actions placeholder - we render buttons via cell widgets
            # For performance, we add a small widget with buttons
            cell = QWidget(self.table)
            cell.setStyleSheet("background: transparent;")
            hl = QHBoxLayout(cell)
            hl.setContentsMargins(4, 2, 4, 2)
            hl.setSpacing(4)
            if e.status == "missing":
                btn = QPushButton(_("Yükle"), cell)
                btn.setFixedHeight(24)
                btn.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 6px; padding: 0 10px; font-size: 11px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
                btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
                btn.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.install_requested.emit(pkg, eid))
                hl.addWidget(btn)
            elif e.status == "update_available":
                btn = QPushButton(_("Güncelle"), cell)
                btn.setFixedHeight(24)
                btn.setStyleSheet("QPushButton { background: #f59e0b; color: white; border-radius: 6px; padding: 0 10px; font-size: 11px; font-weight: 600; } QPushButton:hover { background: #d97706; }")
                btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
                btn.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.update_requested.emit(pkg, eid))
                hl.addWidget(btn)
            elif e.status == "active" and e.package:
                btn = QPushButton(_("Kaldır"), cell)
                btn.setFixedHeight(24)
                btn.setStyleSheet("QPushButton { background: rgba(239,68,68,0.12); color: #ef4444; border: 1px solid rgba(239,68,68,0.25); border-radius: 6px; padding: 0 10px; font-size: 11px; font-weight: 600; } QPushButton:hover { background: rgba(239,68,68,0.20); }")
                btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
                btn.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.remove_requested.emit(pkg, eid))
                hl.addWidget(btn)
            # Details button always
            btn2 = QPushButton(cell)
            btn2.setFixedSize(24, 24)
            btn2.setIcon(SvgIconHelper.icon("info", "#64748b", 12))
            btn2.setToolTip(_("Ayrıntılar"))
            btn2.setStyleSheet("QPushButton { background: transparent; border: 1px solid transparent; border-radius: 6px; } QPushButton:hover { background: rgba(100,116,139,0.12); border-color: rgba(100,116,139,0.20); }")
            btn2.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn2.clicked.connect(lambda _, eid=e.id: self.details_requested.emit(eid))
            hl.addWidget(btn2)
            hl.addStretch(1)
            self.table.setCellWidget(row, 4, cell)
            self.table.setRowHeight(row, 30)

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
            self.empty.setText(_("Arama sonucu bulunamadı."))
            self.empty.show()
        else:
            if self.table.rowCount() == 0:
                self.empty.setText(_("Bu kategoride aygıt bulunamadı."))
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
        menu.add_action(_("Ayrıntılar"), lambda: self.details_requested.emit(e.id), icon_name="info")
        menu.addSeparator()
        if e.status == "missing":
            menu.add_action(_("Yükle"), lambda: self.install_requested.emit(e.package, e.id), icon_name="download")
        elif e.status == "update_available":
            menu.add_action(_("Güncelle"), lambda: self.update_requested.emit(e.package, e.id), icon_name="download")
        elif e.status == "active" and e.package:
            menu.add_action(_("Kaldır"), lambda: self.remove_requested.emit(e.package, e.id), icon_name="trash")
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _on_details(self, row: int):
        if 0 <= row < len(self._entries):
            self.details_requested.emit(self._entries[row].id)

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
        hdr_bg = "rgba(0,0,0,0.04)" if is_light else "rgba(255,255,255,0.04)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.08)"
        self.table.setStyleSheet(f"""
            QTableWidget#driversTable {{
                background: transparent; border: 1px solid {border}; border-radius: 10px;
            }}
            QHeaderView::section {{
                background: {hdr_bg}; color: {theme.text_secondary}; font-weight: 600; font-size: 11px;
                border: none; border-bottom: 1px solid {border}; padding: 4px 8px;
            }}
            QTableWidget::item {{
                padding: 4px 8px; border-bottom: 1px solid {border}; color: {theme.text};
            }}
            QTableWidget::item:selected {{
                background: rgba(56,189,248,0.12); color: {theme.text};
            }}
        """)
        self.empty.setStyleSheet(f"color: {theme.text_muted}; padding: 16px;")

    def retranslate_ui(self):
        self.lbl_cat.setText(self._category_title())
        self.search.setPlaceholderText(_("Ara..."))
        self.btn_refresh.setToolTip(_("Yenile"))
        headers = [_("Aygıt"), _("Sürücü"), _("Sürüm"), _("Durum"), _("İşlem")]
        self.table.setHorizontalHeaderLabels(headers)
        self.empty.setText(_("Bu kategoride aygıt bulunamadı."))
