# -*- coding: utf-8 -*-
"""
Vitre System Manager - Applications View
Displays active GUI and user applications with CPU, Memory, PID, status,
instant search filtering, and End Task action.
"""

from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFrame,
    QApplication
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QFont

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.alert import QVitreAlert
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class ApplicationsView(QWidget):
    """
    Shows running user applications with process termination capabilities.
    """
    terminate_requested = Signal(int)  # (pid) for OS processes
    terminate_native_requested = Signal(str)  # (app_id) for native embedded apps

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("applicationsView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._apps_data: List[Dict[str, Any]] = []
        self._filter_query: str = ""

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # 1. Top Controls Bar (Search + Active Count + End Task Action)
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)

        # Search Bar
        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("sysmanSearchInput")
        self.search_input.setPlaceholderText(_("Search applications..."))
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._on_search_changed)
        top_bar.addWidget(self.search_input, 1)

        # App Count Pill
        self.count_badge = QLabel("0 " + _("Active Applications"), self)
        self.count_badge.setObjectName("countBadge")
        top_bar.addWidget(self.count_badge)

        # End Task Button
        self.btn_end_task = QPushButton(_("End Task"), self)
        self.btn_end_task.setObjectName("btnEndTask")
        self.btn_end_task.setFixedHeight(34)
        self.btn_end_task.setEnabled(False)
        self.btn_end_task.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_end_task.setIcon(SvgIconHelper.icon("window_close", "#ef4444", 12))
        self.btn_end_task.clicked.connect(self._on_end_task_clicked)
        top_bar.addWidget(self.btn_end_task)

        layout.addLayout(top_bar)

        # 2. Applications Table
        self.table = QTableWidget(self)
        self.table.setObjectName("sysmanTable")
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            _("Applications"), "PID", "CPU %", _("Memory"), _("Running")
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
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)

        layout.addWidget(self.table, 1)

        # NOT: DEL için ayrıca QShortcut kullanılmıyor; keyPressEvent kabarcığı
        # + VitreWindowContainer iletimi yeterli. İkisi birden çift diyalog açar.

    def set_applications(self, apps: List[Dict[str, Any]]):
        """Updates the table with refreshed application data."""
        self._apps_data = apps
        self._refresh_table()

    def _on_search_changed(self, text: str):
        self._filter_query = text.strip().lower()
        self._refresh_table()

    def _app_key(self, app: Dict[str, Any]) -> str:
        """Stabil seçim anahtarı: native uygulamalarda app_id, diğerlerinde pid+isim.

        Native (gömülü) uygulamaların tamamı aynı host PID'i paylaştığı için
        yalnız PID ile eşleştirme yapmak seçimi her yenilemede aynı PID'li
        son satıra (en alttaki eşleşmeye) kaydırır.
        """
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
            # Eski satırlar (UserRole yoksa) için geri uyumluluk
            pid_item = self.table.item(curr_row, 1)
            if pid_item is not None and name_item is not None:
                return f"pid:{pid_item.text()}|{name_item.text().lower()}"
            if pid_item is not None:
                return f"pid:{pid_item.text()}|"
        return None

    def _refresh_table(self):
        # Filter data
        q = self._filter_query
        filtered = [
            a for a in self._apps_data
            if not q or q in a["name"].lower() or q in str(a["pid"])
        ]

        self.count_badge.setText(f"{len(filtered)} {_('Active Applications')}")

        # Seçimi + kaydırma konumunu koru (saniyelik yenilemede zıplamayı önler)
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
                # Name + Icon (themed icon-pack color for native apps)
                name_item = QTableWidgetItem(app["name"])
                name_item.setData(Qt.UserRole, self._app_key(app))
                icon_name = app.get("icon", "package")
                icon_col = SvgIconHelper.get_theme_color(icon_name, "#38bdf8")
                name_item.setIcon(SvgIconHelper.icon(icon_name, icon_col, 16))
                name_item.setFont(QFont("Inter", 9, QFont.Bold))

                # PID
                pid_item = QTableWidgetItem(str(app["pid"]))
                pid_item.setTextAlignment(Qt.AlignCenter)

                if self._app_key(app) == selected_key:
                    # Anahtar benzersiz olduğundan ilk eşleşme doğru satırdır
                    if reselect_row < 0:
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

        # Kaydırma konumunu geri yükle (seçim değişse bile görünüm zıplamasın)
        try:
            self.table.verticalScrollBar().setValue(v_scroll)
            self.table.horizontalScrollBar().setValue(h_scroll)
        except Exception:
            pass

    def _on_selection_changed(self):
        has_sel = len(self.table.selectedItems()) > 0
        self.btn_end_task.setEnabled(has_sel)

    def _action_delete(self):
        """DEL tuşu / pencere kapsayıcısı için: seçili uygulamanın diyaloğu."""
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

        # Native embedded apps share the shell process: close their windows
        # instead of killing a PID. PID tek başına ayırt edici değildir
        # (tüm native uygulamalar aynı host PID'i paylaşır), bu yüzden
        # satırda saklanan app_id (UserRole) esas alınır.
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

        # Shared desktop confirm dialog (hareket ettirilebilir)
        alert = QVitreAlert.question(
            parent=self,
            title=_("End Task"),
            message=f"{name} (PID: {pid}) {_('Do you want to end this application task?')}",
            theme=self.theme,
            ok_text=_("End Task"),
            danger=True,
            movable=True,
        )
        if entry is not None:
            app_id = str(entry.get("app_id", "") or name)
            alert.accepted.connect(lambda app_id=app_id: self.terminate_native_requested.emit(app_id))
        else:
            alert.accepted.connect(lambda pid=pid: self.terminate_requested.emit(pid))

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
            QWidget#applicationsView {{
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
        self.search_input.setPlaceholderText(_("Search applications..."))
        self.btn_end_task.setText(_("End Task"))
        self.table.setHorizontalHeaderLabels([
            _("Applications"), "PID", "CPU %", _("Memory"), _("Running")
        ])
