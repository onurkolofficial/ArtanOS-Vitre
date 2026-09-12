# -*- coding: utf-8 -*-
"""
Vitre System Manager - Services View
Displays system services (systemd units / background daemons) with status,
search filtering, and Start / Stop / Restart actions.
"""

from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QMessageBox
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class ServicesView(QWidget):
    """
    Shows system services with lifecycle control buttons.
    """
    service_action_requested = Signal(str, str)  # (service_name, action: "start"|"stop"|"restart")

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("servicesView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._services_data: List[Dict[str, Any]] = []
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

        # Search Bar
        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("sysmanSearchInput")
        self.search_input.setPlaceholderText(_("Search services..."))
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        # Actions Row
        self.btn_start = QPushButton(_("Start"), self)
        self.btn_start.setObjectName("btnServiceAction")
        self.btn_start.setFixedHeight(34)
        self.btn_start.setEnabled(False)
        self.btn_start.setIcon(SvgIconHelper.icon("play", "#10b981", 12))
        self.btn_start.clicked.connect(lambda: self._on_action_clicked("start"))
        top_bar.addWidget(self.btn_start)

        self.btn_stop = QPushButton(_("Stop"), self)
        self.btn_stop.setObjectName("btnServiceAction")
        self.btn_stop.setFixedHeight(34)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_stop.clicked.connect(lambda: self._on_action_clicked("stop"))
        top_bar.addWidget(self.btn_stop)

        self.btn_restart = QPushButton(_("Restart"), self)
        self.btn_restart.setObjectName("btnServiceAction")
        self.btn_restart.setFixedHeight(34)
        self.btn_restart.setEnabled(False)
        self.btn_restart.setIcon(SvgIconHelper.icon("refresh", "#38bdf8", 12))
        self.btn_restart.clicked.connect(lambda: self._on_action_clicked("restart"))
        top_bar.addWidget(self.btn_restart)

        layout.addLayout(top_bar)

        # 2. Services Table
        self.table = QTableWidget(self)
        self.table.setObjectName("sysmanTable")
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels([
            _("Services"), _("Running"), _("Description")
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

    def set_services(self, services: List[Dict[str, Any]]):
        self._services_data = services
        self._refresh_table()

    def _on_search_changed(self, text: str):
        self._filter_query = text.strip().lower()
        self._refresh_table()

    def _refresh_table(self):
        q = self._filter_query
        filtered = [
            s for s in self._services_data
            if not q or q in s["name"].lower() or q in s.get("description", "").lower()
        ]

        curr_row = self.table.currentRow()
        selected_name = None
        if 0 <= curr_row < self.table.rowCount():
            name_item = self.table.item(curr_row, 0)
            if name_item:
                selected_name = name_item.text()

        self.table.setRowCount(len(filtered))
        reselect_row = -1

        for row, s in enumerate(filtered):
            name = s["name"]
            name_item = QTableWidgetItem(name)
            name_item.setFont(QFont("Inter", 9, QFont.Bold))
            name_item.setIcon(SvgIconHelper.icon("settings", "#38bdf8", 14))

            if name == selected_name:
                reselect_row = row

            is_running = (s.get("status") == "Running")
            status_text = _("Running") if is_running else _("Stopped")
            status_item = QTableWidgetItem(status_text)
            status_item.setTextAlignment(Qt.AlignCenter)
            if is_running:
                status_item.setForeground(QColor("#10b981"))
            else:
                status_item.setForeground(QColor("#ef4444"))

            desc_item = QTableWidgetItem(s.get("description", ""))

            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, status_item)
            self.table.setItem(row, 2, desc_item)
            self.table.setRowHeight(row, 34)

        if reselect_row >= 0:
            self.table.selectRow(reselect_row)

    def _on_selection_changed(self):
        has_sel = len(self.table.selectedItems()) > 0
        self.btn_start.setEnabled(has_sel)
        self.btn_stop.setEnabled(has_sel)
        self.btn_restart.setEnabled(has_sel)

    def _on_action_clicked(self, action: str):
        curr_row = self.table.currentRow()
        if curr_row < 0:
            return
        name_item = self.table.item(curr_row, 0)
        if not name_item:
            return
        service_name = name_item.text()
        self.service_action_requested.emit(service_name, action)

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
            QWidget#servicesView {{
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
        self.search_input.setPlaceholderText(_("Search services..."))
        self.btn_start.setText(_("Start"))
        self.btn_stop.setText(_("Stop"))
        self.btn_restart.setText(_("Restart"))
        self.table.setHorizontalHeaderLabels([
            _("Services"), _("Running"), _("Description")
        ])
