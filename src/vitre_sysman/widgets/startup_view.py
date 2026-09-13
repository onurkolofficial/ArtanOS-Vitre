# -*- coding: utf-8 -*-
"""
Vitre System Manager - Startup View (Başlangıç)
Lists XDG autostart entries (system boot auto-start apps) with search
filtering and Enable / Disable actions.
"""

from typing import List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class StartupView(QWidget):
    """
    Shows autostart entries with enable/disable toggle buttons.
    """
    startup_action_requested = Signal(str, bool)  # (entry_id, enabled)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("startupView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._entries_data: List[Dict[str, Any]] = []
        self._filter_query: str = ""

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # 1. Top Controls Bar
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("sysmanSearchInput")
        self.search_input.setPlaceholderText(_("Search startup..."))
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        self.btn_enable = QPushButton(_("Enable"), self)
        self.btn_enable.setObjectName("btnServiceAction")
        self.btn_enable.setFixedHeight(34)
        self.btn_enable.setEnabled(False)
        self.btn_enable.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_enable.setIcon(SvgIconHelper.icon("play", "#10b981", 12))
        self.btn_enable.clicked.connect(lambda: self._on_action_clicked(True))
        top_bar.addWidget(self.btn_enable)

        self.btn_disable = QPushButton(_("Disable"), self)
        self.btn_disable.setObjectName("btnServiceAction")
        self.btn_disable.setFixedHeight(34)
        self.btn_disable.setEnabled(False)
        self.btn_disable.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_disable.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_disable.clicked.connect(lambda: self._on_action_clicked(False))
        top_bar.addWidget(self.btn_disable)

        layout.addLayout(top_bar)

        # 2. Startup Table
        self.table = QTableWidget(self)
        self.table.setObjectName("sysmanTable")
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels([
            _("Startup"), _("Status"), _("Description")
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        # Dosya yöneticisindeki gibi buzlu cam başlık (şeffaf + stilli arka plan)
        try:
            self.table.horizontalHeader().setAttribute(Qt.WA_StyledBackground, True)
            self.table.horizontalHeader().setAttribute(Qt.WA_TranslucentBackground, True)
        except Exception:
            pass
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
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

                if e.get("id") == selected_id:
                    if reselect_row < 0:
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
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg_col = "rgba(255, 255, 255, 0.7)" if is_light else "rgba(15, 23, 42, 0.35)"
        border_col = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.10)"
        text_col = "#0f172a" if is_light else "#f8fafc"
        sel_bg = "rgba(14, 165, 233, 0.20)" if is_light else "rgba(56, 189, 248, 0.22)"
        # Dosya yöneticisi (FilesListView) başlık paletiyle birebir uyum
        hdr_bg = "rgba(241, 245, 249, 0.75)" if is_light else "rgba(15, 23, 42, 0.55)"
        hdr_hover_bg = "rgba(255, 255, 255, 0.90)" if is_light else "rgba(30, 41, 59, 0.70)"
        hdr_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = "rgba(15, 23, 42, 0.75)" if is_light else "rgba(255, 255, 255, 0.70)"

        self.setStyleSheet(f"""
            QWidget#startupView {{
                background: transparent;
            }}
            QLineEdit#sysmanSearchInput {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 7px;
                padding: 4px 10px;
                color: {text_col};
                font-size: 12px;
            }}
            QLineEdit#sysmanSearchInput:focus {{
                border: 1px solid #38bdf8;
            }}
            QPushButton#btnServiceAction {{
                background: {"rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"};
                border: 1px solid {border_col};
                color: {text_col};
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 11.5px;
                font-weight: 600;
            }}
            QPushButton#btnServiceAction:hover {{
                background: {"rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.14)"};
                border-color: #38bdf8;
            }}
            QPushButton#btnServiceAction:disabled {{
                background: transparent;
                border-color: {border_col};
                color: rgba(148, 163, 184, 0.5);
            }}
            QTableWidget#sysmanTable {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_col};
                gridline-color: transparent;
                selection-background-color: {sel_bg};
                selection-color: {text_col};
            }}
            QHeaderView {{
                background-color: {hdr_bg};
                border: none;
                border-bottom: 1px solid {hdr_border};
            }}
            QHeaderView::section {{
                background-color: {hdr_bg};
                border: none;
                border-bottom: 1px solid {hdr_border};
                border-right: 1px solid {hdr_border};
                padding: 6px 12px;
                font-weight: 600;
                font-size: 12px;
                color: {hdr_col};
            }}
            QHeaderView::section:hover {{
                background-color: {hdr_hover_bg};
                color: {text_col};
            }}
            QTableWidget::item {{
                padding: 4px 10px;
                border-bottom: 1px solid {"rgba(0, 0, 0, 0.03)" if is_light else "rgba(255, 255, 255, 0.03)"};
            }}
        """)

    def retranslate_ui(self):
        self.search_input.setPlaceholderText(_("Search startup..."))
        self.btn_enable.setText(_("Enable"))
        self.btn_disable.setText(_("Disable"))
        self.table.setHorizontalHeaderLabels([
            _("Startup"), _("Status"), _("Description")
        ])
