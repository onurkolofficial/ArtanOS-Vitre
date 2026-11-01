# -*- coding: utf-8 -*-
"""
Vitre System Manager - Services View
Displays system services (systemd units / background daemons) with status,
search filtering, and Start / Stop / Restart actions via SysmanConfirmDialog.
Built with native Vitre UI controls (VitreTableWidget, VitreSearchInput, VitreButton).
"""

from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QApplication
)
from src.vitre_ui import VitreLayout
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import (
    VitreSearchInput, VitreButton, VitreTableWidget
)
from src.vitre_sysman.dialogs.confirm_dialog import SysmanConfirmDialog


class ServicesView(QWidget):
    """
    Shows system services with lifecycle control buttons and confirmation dialogs.
    Modern Vitre UI architecture.
    """
    service_action_requested = Signal(str, str)  # (service_name, action: "start"|"stop"|"restart")

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("servicesView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._services_data: List[Dict[str, Any]] = []
        self._filter_query: str = ""

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = VitreLayout.vertical(parent=self, spacing=12, margins=(18, 16, 18, 16))

        # 1. Top Controls Bar
        top_bar = VitreLayout.horizontal(spacing=10, margins=0)
        top_bar.setSpacing(10)

        # Search Bar
        self.search_input = VitreSearchInput(
            placeholder=_("Search services..."),
            parent=self,
            theme=self.theme
        )
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        # Actions Row
        self.btn_start = VitreButton(
            _("Start"),
            variant="secondary",
            size="sm",
            parent=self,
            theme=self.theme
        )
        self.btn_start.setFixedHeight(34)
        self.btn_start.setEnabled(False)
        self.btn_start.setIcon(SvgIconHelper.icon("play", "#10b981", 12))
        self.btn_start.clicked.connect(lambda: self._on_action_clicked("start"))
        top_bar.addWidget(self.btn_start)

        self.btn_stop = VitreButton(
            _("Stop"),
            variant="danger",
            size="sm",
            parent=self,
            theme=self.theme
        )
        self.btn_stop.setFixedHeight(34)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_stop.clicked.connect(lambda: self._on_action_clicked("stop"))
        top_bar.addWidget(self.btn_stop)

        self.btn_restart = VitreButton(
            _("Restart"),
            variant="secondary",
            size="sm",
            parent=self,
            theme=self.theme
        )
        self.btn_restart.setFixedHeight(34)
        self.btn_restart.setEnabled(False)
        self.btn_restart.setIcon(SvgIconHelper.icon("refresh", "#38bdf8", 12))
        self.btn_restart.clicked.connect(lambda: self._on_action_clicked("restart"))
        top_bar.addWidget(self.btn_restart)

        layout.addLayout(top_bar)

        # 2. Modern Frosted Services Table
        self.table = VitreTableWidget(
            headers=[_("Services"), _("Running"), _("Description")],
            parent=self,
            theme=self.theme,
            radius=8.0
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)

        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)

        layout.addWidget(self.table, 1)

    def set_services(self, services: List[Dict[str, Any]]):
        self._services_data = services
        self._refresh_table()

    def _on_search_changed(self, text: str):
        self._filter_query = text.strip().lower()
        self._refresh_table()

    def _selected_service_name(self) -> Optional[str]:
        curr = self.table.currentRow()
        if 0 <= curr < self.table.rowCount():
            item = self.table.item(curr, 0)
            if item is not None:
                return item.text().strip()
        return None

    def _refresh_table(self):
        q = self._filter_query
        filtered = [
            s for s in self._services_data
            if not q or q in s["name"].lower() or q in s.get("description", "").lower()
        ]

        selected_service = self._selected_service_name()
        try:
            v_scroll = self.table.verticalScrollBar().value()
            h_scroll = self.table.horizontalScrollBar().value()
        except Exception:
            v_scroll, h_scroll = 0, 0

        self.table.blockSignals(True)
        try:
            self.table.setRowCount(len(filtered))
            reselect_row = -1

            for row, s in enumerate(filtered):
                name = s["name"]
                if name == selected_service:
                    reselect_row = row

                name_item = QTableWidgetItem(name)
                name_item.setFont(QFont("Inter", 9, QFont.Bold))
                name_item.setIcon(SvgIconHelper.icon("settings", "#38bdf8", 14))

                status = s.get("status", "Stopped")
                is_running = (status == "Running")
                status_item = QTableWidgetItem(_("Running") if is_running else _("Stopped"))
                status_item.setTextAlignment(Qt.AlignCenter)
                icon_col = "#10b981" if is_running else "#ef4444"
                status_item.setIcon(SvgIconHelper.icon("circle_dot" if is_running else "circle", icon_col, 10))

                desc_item = QTableWidgetItem(s.get("description", ""))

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

        # Use modern VitreDialog confirmation
        confirmed = SysmanConfirmDialog.confirm_service_action(
            parent=self.window(),
            service_name=service_name,
            action=action,
        )

        if confirmed:
            self.service_action_requested.emit(service_name, action)

    def _action_delete(self):
        """Triggered on DEL keypress."""
        try:
            fw = QApplication.focusWidget()
            if fw is not None and hasattr(fw, "hasFocus") and fw.hasFocus():
                from PySide6.QtWidgets import QLineEdit as _LE
                if isinstance(fw, _LE) and not fw.isReadOnly():
                    return
        except Exception:
            pass
        curr_row = self.table.currentRow()
        if curr_row < 0:
            return
        name_item = self.table.item(curr_row, 0)
        status_item = self.table.item(curr_row, 1)
        if not name_item:
            return
        service_name = name_item.text()

        is_running = True
        try:
            for s in self._services_data:
                if str(s.get("name", "")) == service_name:
                    is_running = (s.get("status") == "Running")
                    break
        except Exception:
            pass
        if not is_running:
            return

        confirmed = SysmanConfirmDialog.confirm_service_action(
            parent=self.window(),
            service_name=service_name,
            action="stop",
        )
        if confirmed:
            self.service_action_requested.emit(service_name, "stop")

    def keyPressEvent(self, event):
        try:
            if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace, Qt.Key.Key_Back):
                fw = QApplication.focusWidget()
                if fw is not None:
                    from PySide6.QtWidgets import QLineEdit as _LE
                    if isinstance(fw, _LE) and fw.hasFocus() and not fw.isReadOnly():
                        super().keyPressEvent(event)
                        return
                if self.table.currentRow() >= 0 or self.table.selectedItems():
                    self._action_delete()
                    event.accept()
                    return
        except Exception:
            pass
        super().keyPressEvent(event)

    def update_theme(self, theme):
        self.theme = theme
        self.setStyleSheet("QWidget#servicesView { background: transparent; }")
        if hasattr(self.search_input, "update_theme"):
            self.search_input.update_theme(theme)
        if hasattr(self.btn_start, "update_theme"):
            self.btn_start.update_theme(theme)
        if hasattr(self.btn_stop, "update_theme"):
            self.btn_stop.update_theme(theme)
        if hasattr(self.btn_restart, "update_theme"):
            self.btn_restart.update_theme(theme)
        if hasattr(self.table, "update_theme"):
            self.table.update_theme(theme)

    def retranslate_ui(self):
        self.search_input.setPlaceholderText(_("Search services..."))
        self.btn_start.setText(_("Start"))
        self.btn_stop.setText(_("Stop"))
        self.btn_restart.setText(_("Restart"))
        self.table.setHorizontalHeaderLabels([
            _("Services"), _("Running"), _("Description")
        ])


__all__ = ["ServicesView"]

