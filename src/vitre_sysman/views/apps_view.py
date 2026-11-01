# -*- coding: utf-8 -*-
"""
Vitre System Manager - Applications View
Displays active GUI and user applications with CPU, Memory, PID, status,
instant search filtering, and End Task confirmation dialog.
Built with native Vitre UI controls (VitreTableWidget, VitreSearchInput, VitreBadge, VitreButton).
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
    VitreSearchInput, VitreBadge, VitreButton, VitreTableWidget
)
from src.vitre_sysman.dialogs.confirm_dialog import SysmanConfirmDialog


class ApplicationsView(QWidget):
    """
    Shows running user applications with process termination capabilities.
    Modern Vitre UI architecture.
    """
    terminate_requested = Signal(int)  # (pid) for OS processes
    terminate_native_requested = Signal(str)  # (app_id) for native embedded apps

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("applicationsView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._apps_data: List[Dict[str, Any]] = []
        self._filter_query: str = ""

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = VitreLayout.vertical(parent=self, spacing=12, margins=(18, 16, 18, 16))

        # 1. Top Controls Bar (Search + Active Count Badge + End Task Action)
        top_bar = VitreLayout.horizontal(spacing=10, margins=0)
        top_bar.setSpacing(10)

        # Search Bar
        self.search_input = VitreSearchInput(
            placeholder=_("Search applications..."),
            parent=self,
            theme=self.theme
        )
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        # App Count Pill
        self.count_badge = VitreBadge(
            text=f"0 {_('Active Applications')}",
            variant="secondary",
            parent=self,
            theme=self.theme
        )
        self.count_badge.setFixedHeight(28)
        top_bar.addWidget(self.count_badge)

        # End Task Button
        self.btn_end_task = VitreButton(
            _("End Task"),
            variant="danger",
            size="sm",
            parent=self,
            theme=self.theme
        )
        self.btn_end_task.setFixedHeight(34)
        self.btn_end_task.setEnabled(False)
        self.btn_end_task.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_end_task.clicked.connect(self._on_end_task_clicked)
        top_bar.addWidget(self.btn_end_task)

        layout.addLayout(top_bar)

        # 2. Modern Frosted Applications Table
        self.table = VitreTableWidget(
            headers=[_("Applications"), "PID", "CPU %", _("Memory"), _("Running")],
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
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)

        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.table, 1)

    def set_applications(self, apps: List[Dict[str, Any]]):
        """Updates the table with refreshed application data."""
        self._apps_data = apps
        self._refresh_table()

    def _on_search_changed(self, text: str):
        self._filter_query = text.strip().lower()
        self._refresh_table()

    def _app_key(self, app: Dict[str, Any]) -> str:
        """Stable row selection key: app_id for native apps, pid+name for external apps."""
        app_id = str(app.get("app_id", "") or "").strip()
        if app_id:
            return f"app:{app_id.lower()}"
        return f"pid:{app.get('pid')}|{str(app.get('name', '')).lower()}"

    def _selected_key(self) -> Optional[str]:
        curr_row = self.table.currentRow()
        if 0 <= curr_row < self.table.rowCount():
            name_item = self.table.item(curr_row, 0)
            if name_item is not None:
                stored = name_item.data(Qt.UserRole)
                if stored:
                    return str(stored)
            pid_item = self.table.item(curr_row, 1)
            if pid_item is not None and name_item is not None:
                return f"pid:{pid_item.text()}|{name_item.text().lower()}"
        return None

    def _refresh_table(self):
        q = self._filter_query
        filtered = [
            a for a in self._apps_data
            if not q or q in a["name"].lower() or q in str(a["pid"])
        ]

        self.count_badge.setText(f"{len(filtered)} {_('Active Applications')}")

        selected_key = self._selected_key()
        try:
            v_scroll = self.table.verticalScrollBar().value()
            h_scroll = self.table.horizontalScrollBar().value()
        except Exception:
            v_scroll, h_scroll = 0, 0

        self.table.blockSignals(True)
        try:
            self.table.setRowCount(len(filtered))
            reselect_row = -1

            for row, app in enumerate(filtered):
                # Name + Vector Icon
                name_item = QTableWidgetItem(app["name"])
                name_item.setData(Qt.UserRole, self._app_key(app))
                icon_name = app.get("icon", "package")
                icon_col = SvgIconHelper.get_theme_color(icon_name, "#38bdf8")
                name_item.setIcon(SvgIconHelper.icon(icon_name, icon_col, 16))
                name_item.setFont(QFont("Inter", 9, QFont.Bold))

                # PID
                pid_item = QTableWidgetItem(str(app["pid"]))
                pid_item.setTextAlignment(Qt.AlignCenter)

                if self._app_key(app) == selected_key and reselect_row < 0:
                    reselect_row = row

                # CPU
                cpu_item = QTableWidgetItem(f"{app.get('cpu_percent', 0.0):.1f}%")
                cpu_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                # Memory
                mem_mb = app.get("mem_mb", 0.0)
                mem_text = f"{mem_mb:.1f} MB" if mem_mb < 1024 else f"{mem_mb/1024.0:.2f} GB"
                mem_item = QTableWidgetItem(mem_text)
                mem_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                # Status
                status_item = QTableWidgetItem(_(app.get("status", "Running")))
                status_item.setTextAlignment(Qt.AlignCenter)

                self.table.setItem(row, 0, name_item)
                self.table.setItem(row, 1, pid_item)
                self.table.setItem(row, 2, cpu_item)
                self.table.setItem(row, 3, mem_item)
                self.table.setItem(row, 4, status_item)
                self.table.setRowHeight(row, 36)

            if reselect_row >= 0:
                self.table.selectRow(reselect_row)
        finally:
            self.table.blockSignals(False)

        try:
            self.table.verticalScrollBar().setValue(v_scroll)
            self.table.horizontalScrollBar().setValue(h_scroll)
        except Exception:
            pass

    def _on_selection_changed(self):
        has_sel = len(self.table.selectedItems()) > 0
        self.btn_end_task.setEnabled(has_sel)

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
        if self.table.currentRow() < 0 and not self.table.selectedItems():
            return
        self._on_end_task_clicked()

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
                    self._on_end_task_clicked()
                    event.accept()
                    return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _on_end_task_clicked(self):
        curr_row = self.table.currentRow()
        if curr_row < 0:
            return
        pid_item = self.table.item(curr_row, 1)
        name_item = self.table.item(curr_row, 0)
        if not pid_item or not name_item:
            return

        pid = int(pid_item.text())
        name = name_item.text()

        entry = None
        selected_app_id = None
        try:
            stored = name_item.data(Qt.UserRole)
            if stored and str(stored).startswith("app:"):
                selected_app_id = str(stored)[4:]
        except Exception:
            selected_app_id = None

        for a in self._apps_data:
            try:
                a_app_id = str(a.get("app_id", "") or "")
                if selected_app_id and a_app_id and a_app_id.lower() == selected_app_id:
                    entry = a
                    break
                if not selected_app_id and int(a.get("pid", -1)) == pid and a.get("name") == name:
                    entry = a
                    if not a.get("native"):
                        break
            except Exception:
                continue

        # Use modern VitreDialog confirmation
        confirmed = SysmanConfirmDialog.confirm_end_task(
            parent=self.window(),
            name=name,
            pid=pid,
            app_id=selected_app_id,
        )

        if confirmed:
            if entry is not None and entry.get("native"):
                app_id = str(entry.get("app_id", "") or name)
                self.terminate_native_requested.emit(app_id)
            else:
                self.terminate_requested.emit(pid)

    def update_theme(self, theme):
        self.theme = theme
        self.setStyleSheet("QWidget#applicationsView { background: transparent; }")
        if hasattr(self.search_input, "update_theme"):
            self.search_input.update_theme(theme)
        if hasattr(self.count_badge, "update_theme"):
            self.count_badge.update_theme(theme)
        if hasattr(self.btn_end_task, "update_theme"):
            self.btn_end_task.update_theme(theme)
        if hasattr(self.table, "update_theme"):
            self.table.update_theme(theme)

    def retranslate_ui(self):
        self.search_input.setPlaceholderText(_("Search applications..."))
        self.btn_end_task.setText(_("End Task"))
        self.table.setHorizontalHeaderLabels([
            _("Applications"), "PID", "CPU %", _("Memory"), _("Running")
        ])


__all__ = ["ApplicationsView"]

