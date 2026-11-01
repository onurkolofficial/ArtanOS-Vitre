# -*- coding: utf-8 -*-
"""
Vitre System Manager - Startup View (Başlangıç)
Lists XDG autostart entries (system boot auto-start apps) with search
filtering and Enable / Disable actions.
Built with native Vitre UI controls (VitreTableWidget, VitreSearchInput, VitreButton).
"""

from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView
)
from src.vitre_ui import VitreLayout
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import (
    VitreSearchInput, VitreButton, VitreTableWidget
)


class StartupView(QWidget):
    """
    Shows autostart entries with enable/disable toggle buttons.
    Modern Vitre UI architecture.
    """
    startup_action_requested = Signal(str, bool)  # (entry_id, enabled)

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("startupView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._entries_data: List[Dict[str, Any]] = []
        self._filter_query: str = ""

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = VitreLayout.vertical(parent=self, spacing=12, margins=(18, 16, 18, 16))

        # 1. Top Controls Bar
        top_bar = VitreLayout.horizontal(spacing=10, margins=0)
        top_bar.setSpacing(10)

        self.search_input = VitreSearchInput(
            placeholder=_("Search startup..."),
            parent=self,
            theme=self.theme
        )
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        self.btn_enable = VitreButton(
            _("Enable"),
            variant="secondary",
            size="sm",
            parent=self,
            theme=self.theme
        )
        self.btn_enable.setFixedHeight(34)
        self.btn_enable.setEnabled(False)
        self.btn_enable.setIcon(SvgIconHelper.icon("play", "#10b981", 12))
        self.btn_enable.clicked.connect(lambda: self._on_action_clicked(True))
        top_bar.addWidget(self.btn_enable)

        self.btn_disable = VitreButton(
            _("Disable"),
            variant="danger",
            size="sm",
            parent=self,
            theme=self.theme
        )
        self.btn_disable.setFixedHeight(34)
        self.btn_disable.setEnabled(False)
        self.btn_disable.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_disable.clicked.connect(lambda: self._on_action_clicked(False))
        top_bar.addWidget(self.btn_disable)

        layout.addLayout(top_bar)

        # 2. Modern Frosted Startup Table
        self.table = VitreTableWidget(
            headers=[_("Startup"), _("Status"), _("Description")],
            parent=self,
            theme=self.theme,
            radius=8.0
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)

        layout.addWidget(self.table, 1)

    def set_entries(self, entries: List[Dict[str, Any]]):
        self._entries_data = list(entries or [])
        self._refresh_table()

    def _on_search_changed(self, text: str):
        self._filter_query = text.strip().lower()
        self._refresh_table()

    def _refresh_table(self):
        q = self._filter_query
        filtered = [
            e for e in self._entries_data
            if not q or q in str(e.get("name", "")).lower()
            or q in str(e.get("description", "")).lower()
            or q in str(e.get("exec", "")).lower()
        ]

        curr_row = self.table.currentRow()
        selected_id = None
        if 0 <= curr_row < self.table.rowCount():
            id_item = self.table.item(curr_row, 0)
            if id_item:
                selected_id = id_item.data(Qt.UserRole)
        try:
            v_scroll = self.table.verticalScrollBar().value()
            h_scroll = self.table.horizontalScrollBar().value()
        except Exception:
            v_scroll, h_scroll = 0, 0

        self.table.blockSignals(True)
        try:
            self.table.setRowCount(len(filtered))
            reselect_row = -1

            for row, e in enumerate(filtered):
                name_item = QTableWidgetItem(str(e.get("name", e.get("id", ""))))
                name_item.setFont(QFont("Inter", 9, QFont.Bold))
                name_item.setIcon(SvgIconHelper.icon(e.get("icon") or "app", "#38bdf8", 14))
                name_item.setData(Qt.UserRole, e.get("id", ""))

                if e.get("id") == selected_id and reselect_row < 0:
                    reselect_row = row

                is_enabled = bool(e.get("enabled", False))
                status_text = _("Enabled") if is_enabled else _("Disabled")
                status_item = QTableWidgetItem(status_text)
                status_item.setTextAlignment(Qt.AlignCenter)
                status_item.setForeground(QColor("#10b981" if is_enabled else "#ef4444"))

                desc = e.get("description") or e.get("exec", "")
                desc_item = QTableWidgetItem(str(desc))

                self.table.setItem(row, 0, name_item)
                self.table.setItem(row, 1, status_item)
                self.table.setItem(row, 2, desc_item)
                self.table.setRowHeight(row, 34)

            if reselect_row >= 0:
                self.table.selectRow(reselect_row)
        finally:
            self.table.blockSignals(False)

        try:
            self.table.verticalScrollBar().setValue(v_scroll)
            self.table.horizontalScrollBar().setValue(h_scroll)
        except Exception:
            pass
        self._on_selection_changed()

    def _current_entry(self) -> Dict[str, Any]:
        curr_row = self.table.currentRow()
        if curr_row < 0 or curr_row >= self.table.rowCount():
            return {}
        id_item = self.table.item(curr_row, 0)
        if not id_item:
            return {}
        entry_id = id_item.data(Qt.UserRole)
        for e in self._entries_data:
            if e.get("id") == entry_id:
                return e
        return {}

    def _on_selection_changed(self):
        entry = self._current_entry()
        has_sel = bool(entry)
        self.btn_enable.setEnabled(has_sel and not entry.get("enabled", False))
        self.btn_disable.setEnabled(has_sel and bool(entry.get("enabled", False)))

    def _on_action_clicked(self, enabled: bool):
        entry = self._current_entry()
        if not entry:
            return
        self.startup_action_requested.emit(str(entry.get("id", "")), bool(enabled))

    def update_theme(self, theme):
        self.theme = theme
        self.setStyleSheet("QWidget#startupView { background: transparent; }")
        if hasattr(self.search_input, "update_theme"):
            self.search_input.update_theme(theme)
        if hasattr(self.btn_enable, "update_theme"):
            self.btn_enable.update_theme(theme)
        if hasattr(self.btn_disable, "update_theme"):
            self.btn_disable.update_theme(theme)
        if hasattr(self.table, "update_theme"):
            self.table.update_theme(theme)

    def retranslate_ui(self):
        self.search_input.setPlaceholderText(_("Search startup..."))
        self.btn_enable.setText(_("Enable"))
        self.btn_disable.setText(_("Disable"))
        self.table.setHorizontalHeaderLabels([
            _("Startup"), _("Status"), _("Description")
        ])


__all__ = ["StartupView"]

