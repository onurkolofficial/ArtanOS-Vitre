# -*- coding: utf-8 -*-
"""
Vitre System Manager - Processes View
Displays all running OS processes with PID, user, CPU %, Memory, status,
column sorting, real-time filtering, and End Process confirmation dialog.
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


class NumericTableWidgetItem(QTableWidgetItem):
    """Sortable table item that compares values numerically instead of lexicographically."""
    def __init__(self, text: str, sort_key: float):
        super().__init__(text)
        self.sort_key = float(sort_key)

    def __lt__(self, other):
        if isinstance(other, NumericTableWidgetItem):
            return self.sort_key < other.sort_key
        return super().__lt__(other)


class ProcessesView(QWidget):
    """
    Shows detailed system processes with sorting and termination.
    Native (embedded) Vitre apps appear on top as process rows with their
    application names (marked `native`), mirroring the Applications tab.
    """
    terminate_requested = Signal(int)  # (pid)
    terminate_native_requested = Signal(str)  # (app_id) for native embedded apps

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("processesView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._processes_data: List[Dict[str, Any]] = []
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
            placeholder=_("Search processes..."),
            parent=self,
            theme=self.theme
        )
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        # Process Count Pill
        self.count_badge = VitreBadge(
            text=f"0 {_('All Processes')}",
            variant="secondary",
            parent=self,
            theme=self.theme
        )
        self.count_badge.setFixedHeight(28)
        top_bar.addWidget(self.count_badge)

        # End Process Button
        self.btn_end_proc = VitreButton(
            _("End Process"),
            variant="danger",
            size="sm",
            parent=self,
            theme=self.theme
        )
        self.btn_end_proc.setFixedHeight(34)
        self.btn_end_proc.setEnabled(False)
        self.btn_end_proc.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_end_proc.clicked.connect(self._on_end_process_clicked)
        top_bar.addWidget(self.btn_end_proc)

        layout.addLayout(top_bar)

        # 2. Modern Frosted Processes Table
        self.table = VitreTableWidget(
            headers=["PID", _("Processes"), _("User"), "CPU %", _("Memory"), _("Running")],
            parent=self,
            theme=self.theme,
            radius=8.0
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setSortingEnabled(True)

        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)

        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.table, 1)

    def set_processes(self, processes: List[Dict[str, Any]]):
        self._processes_data = processes
        self._refresh_table()

    def _on_search_changed(self, text: str):
        self._filter_query = text.strip().lower()
        self._refresh_table()

    def _proc_key(self, proc: Dict[str, Any]) -> str:
        """Stable selection key: app_id for native apps, pid for OS processes."""
        app_id = str(proc.get("app_id", "") or "").strip()
        if app_id:
            return f"app:{app_id.lower()}"
        return f"pid:{proc.get('pid')}"

    def _selected_key(self) -> Optional[str]:
        curr_row = self.table.currentRow()
        if 0 <= curr_row < self.table.rowCount():
            name_item = self.table.item(curr_row, 1)
            if name_item is not None:
                stored = name_item.data(Qt.UserRole)
                if stored:
                    return str(stored)
            pid_item = self.table.item(curr_row, 0)
            if pid_item is not None:
                return f"pid:{pid_item.text()}"
        return None

    def _refresh_table(self):
        q = self._filter_query
        filtered = [
            p for p in self._processes_data
            if not q or q in str(p.get("name", "")).lower()
            or q in str(p.get("app_id", "")).lower()
            or q in str(p["pid"]) or q in p.get("user", "").lower()
        ]

        self.count_badge.setText(f"{len(filtered)} {_('All Processes')}")

        selected_key = self._selected_key()
        try:
            v_scroll = self.table.verticalScrollBar().value()
            h_scroll = self.table.horizontalScrollBar().value()
        except Exception:
            v_scroll, h_scroll = 0, 0

        self.table.blockSignals(True)
        try:
            self.table.setSortingEnabled(False)
            self.table.setRowCount(len(filtered))

            for row, proc in enumerate(filtered):
                pid = proc["pid"]
                pid_item = NumericTableWidgetItem(str(pid), float(pid))
                pid_item.setTextAlignment(Qt.AlignCenter)

                name_item = QTableWidgetItem(proc["name"])
                name_item.setData(Qt.UserRole, self._proc_key(proc))
                name_item.setFont(QFont("Inter", 9, QFont.Bold))
                if proc.get("native"):
                    icon_name = str(proc.get("icon", "app") or "app")
                    try:
                        icon_col = SvgIconHelper.get_theme_color(icon_name, "#38bdf8")
                    except Exception:
                        icon_col = "#38bdf8"
                    name_item.setIcon(SvgIconHelper.icon(icon_name, icon_col, 14))
                else:
                    name_item.setIcon(SvgIconHelper.icon("terminal" if "sh" in proc["name"] else "cpu", "#64748b", 14))

                user_item = QTableWidgetItem(proc.get("user", "user"))
                user_item.setTextAlignment(Qt.AlignCenter)

                cpu_val = proc.get("cpu_percent", 0.0)
                cpu_item = NumericTableWidgetItem(f"{cpu_val:.1f}%", cpu_val)
                cpu_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                mem_mb = proc.get("mem_mb", 0.0)
                mem_text = f"{mem_mb:.1f} MB" if mem_mb < 1024 else f"{mem_mb/1024.0:.2f} GB"
                mem_item = NumericTableWidgetItem(mem_text, mem_mb)
                mem_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                status_item = QTableWidgetItem(_(proc.get("status", "Running")))
                status_item.setTextAlignment(Qt.AlignCenter)

                self.table.setItem(row, 0, pid_item)
                self.table.setItem(row, 1, name_item)
                self.table.setItem(row, 2, user_item)
                self.table.setItem(row, 3, cpu_item)
                self.table.setItem(row, 4, mem_item)
                self.table.setItem(row, 5, status_item)
                self.table.setRowHeight(row, 32)

            self.table.setSortingEnabled(True)

            if selected_key is not None:
                for row in range(self.table.rowCount()):
                    item = self.table.item(row, 1)
                    if item is not None and str(item.data(Qt.UserRole) or "") == selected_key:
                        self.table.selectRow(row)
                        break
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
        self.btn_end_proc.setEnabled(has_sel)

    def _on_end_process_clicked(self):
        curr_row = self.table.currentRow()
        if curr_row < 0:
            return
        pid_item = self.table.item(curr_row, 0)
        name_item = self.table.item(curr_row, 1)
        user_item = self.table.item(curr_row, 2)
        if not pid_item or not name_item:
            return

        try:
            pid = int(pid_item.text())
        except Exception:
            return
        name = name_item.text()
        user = user_item.text() if user_item else ""

        selected_app_id = None
        try:
            stored = name_item.data(Qt.UserRole)
            if stored and str(stored).startswith("app:"):
                selected_app_id = str(stored)[4:]
        except Exception:
            selected_app_id = None

        entry = None
        if selected_app_id:
            for p in self._processes_data:
                try:
                    if str(p.get("app_id", "") or "").lower() == selected_app_id:
                        entry = p
                        break
                except Exception:
                    continue

        # Use modern VitreDialog confirmation
        confirmed = SysmanConfirmDialog.confirm_end_process(
            parent=self.window(),
            name=name,
            pid=pid,
            user=user,
        )

        if confirmed:
            if entry is not None and entry.get("native"):
                app_id = str(entry.get("app_id", "") or name)
                self.terminate_native_requested.emit(app_id)
            else:
                self.terminate_requested.emit(pid)

    def _action_delete(self):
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
        if not self.btn_end_proc.isEnabled():
            if self.table.currentRow() < 0:
                return
        self._on_end_process_clicked()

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
                    self._on_end_process_clicked()
                    event.accept()
                    return
        except Exception:
            pass
        super().keyPressEvent(event)

    def update_theme(self, theme):
        self.theme = theme
        self.setStyleSheet("QWidget#processesView { background: transparent; }")
        if hasattr(self.search_input, "update_theme"):
            self.search_input.update_theme(theme)
        if hasattr(self.count_badge, "update_theme"):
            self.count_badge.update_theme(theme)
        if hasattr(self.btn_end_proc, "update_theme"):
            self.btn_end_proc.update_theme(theme)
        if hasattr(self.table, "update_theme"):
            self.table.update_theme(theme)

    def retranslate_ui(self):
        self.search_input.setPlaceholderText(_("Search processes..."))
        self.btn_end_proc.setText(_("End Process"))
        self.table.setHorizontalHeaderLabels([
            "PID", _("Processes"), _("User"), "CPU %", _("Memory"), _("Running")
        ])


__all__ = ["ProcessesView", "NumericTableWidgetItem"]

