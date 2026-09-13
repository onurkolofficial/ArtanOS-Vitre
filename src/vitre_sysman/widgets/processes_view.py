# -*- coding: utf-8 -*-
"""
Vitre System Manager - Processes View
Displays all running OS processes with PID, user, CPU %, Memory, status,
column sorting, real-time filtering, and End Process action.
"""

from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QApplication
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.alert import QVitreAlert
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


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

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("processesView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._processes_data: List[Dict[str, Any]] = []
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
        self.search_input.setPlaceholderText(_("Search processes..."))
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        # Process Count Pill
        self.count_badge = QLabel("0 " + _("All Processes"), self)
        self.count_badge.setObjectName("countBadge")
        top_bar.addWidget(self.count_badge)

        # End Process Button
        self.btn_end_proc = QPushButton(_("End Process"), self)
        self.btn_end_proc.setObjectName("btnEndTask")
        self.btn_end_proc.setFixedHeight(34)
        self.btn_end_proc.setEnabled(False)
        self.btn_end_proc.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_end_proc.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_end_proc.clicked.connect(self._on_end_process_clicked)
        top_bar.addWidget(self.btn_end_proc)

        layout.addLayout(top_bar)

        # 2. Processes Table
        self.table = QTableWidget(self)
        self.table.setObjectName("sysmanTable")
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "PID", _("Processes"), _("User"), "CPU %", _("Memory"), _("Running")
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setVisible(False)
        # Dosya yöneticisindeki gibi buzlu cam başlık (şeffaf + stilli arka plan)
        try:
            self.table.horizontalHeader().setAttribute(Qt.WA_StyledBackground, True)
            self.table.horizontalHeader().setAttribute(Qt.WA_TranslucentBackground, True)
        except Exception:
            pass
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)

        layout.addWidget(self.table, 1)

        # NOT: DEL için ayrıca QShortcut kullanılmıyor; keyPressEvent kabarcığı
        # + VitreWindowContainer iletimi yeterli. İkisi birden çift diyalog açar.

    def set_processes(self, processes: List[Dict[str, Any]]):
        self._processes_data = processes
        self._refresh_table()

    def _on_search_changed(self, text: str):
        self._filter_query = text.strip().lower()
        self._refresh_table()

    def _proc_key(self, proc: Dict[str, Any]) -> str:
        """Stabil seçim anahtarı: native satırlarda app_id, diğerlerinde pid."""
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

        # Preserve selection (stabil anahtarla; PID tek başına benzersiz
        # değildir çünkü native satırlar host PID'i paylaşır) + kaydırma konumu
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
            # Sıralama satırların görsel sırasını değiştirebileceğinden,
            # önceden hesaplanan indeksle değil stabil anahtarla yeniden seç.
            if selected_key is not None:
                for row in range(self.table.rowCount()):
                    item = self.table.item(row, 1)
                    if item is not None and str(item.data(Qt.UserRole) or "") == selected_key:
                        self.table.selectRow(row)
                        break
                    # Geri uyumluluk: UserRole yoksa PID ile eşleştir
                    if item is None:
                        pid_item = self.table.item(row, 0)
                        if pid_item is not None and f"pid:{pid_item.text()}" == selected_key:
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
        if not pid_item or not name_item:
            return

        try:
            pid = int(pid_item.text())
        except Exception:
            return
        name = name_item.text()

        # Native satırlar host PID'i paylaşır: pencere kapatma ile sonlandır.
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

        # Shared desktop confirm dialog (hareket ettirilebilir)
        alert = QVitreAlert.question(
            parent=self,
            title=_("End Process"),
            message=f"{name} (PID: {pid}) {_('Do you want to terminate this process?')}",
            theme=self.theme,
            ok_text=_("End Process"),
            danger=True,
            movable=True,
        )
        if entry is not None and entry.get("native"):
            app_id = str(entry.get("app_id", "") or name)
            alert.accepted.connect(lambda app_id=app_id: self.terminate_native_requested.emit(app_id))
        else:
            alert.accepted.connect(lambda pid=pid: self.terminate_requested.emit(pid))

    def _action_delete(self):
        """DEL tuşu / pencere kapsayıcısı için: seçili işlemi sonlandırma diyaloğu."""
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
            # Seçim yoksa diyalog açma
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
            QWidget#processesView {{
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
            QLabel#countBadge {{
                background: {"rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"};
                color: {"#0284c7" if is_light else "#38bdf8"};
                border: 1px solid {border_col};
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton#btnEndTask {{
                background: rgba(239, 68, 68, 0.15);
                border: 1px solid rgba(239, 68, 68, 0.35);
                color: #ef4444;
                border-radius: 6px;
                padding: 4px 14px;
                font-size: 11.5px;
                font-weight: 600;
            }}
            QPushButton#btnEndTask:hover {{
                background: rgba(239, 68, 68, 0.30);
                border-color: #ef4444;
            }}
            QPushButton#btnEndTask:disabled {{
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
        self.search_input.setPlaceholderText(_("Search processes..."))
        self.btn_end_proc.setText(_("End Process"))
        self.table.setHorizontalHeaderLabels([
            "PID", _("Processes"), _("User"), "CPU %", _("Memory"), _("Running")
        ])
