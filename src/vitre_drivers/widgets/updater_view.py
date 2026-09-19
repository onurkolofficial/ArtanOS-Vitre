# -*- coding: utf-8 -*-
"""
Vitre Drivers - Updater View (inline)
Sidebar "Güncelleyici" paneli: check / update / revert seçenekleri.
Üstte progressbar + %, altta yükleme durumu (log) inline.
Güncelleme sırasında ilgili butonlar ve (varsa) Geri kilitli.
"""

from typing import List
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QProgressBar, QTextEdit, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal, QSize

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class UpdaterView(QWidget):
    check_requested = Signal()
    update_all_requested = Signal()
    update_one_requested = Signal(str, str)  # package, id
    revert_requested = Signal(str, str)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._entries: List = []
        self._operation_running = False
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.update_theme(theme)
        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Header
        hdr = QVBoxLayout()
        hdr.setSpacing(4)
        self.lbl_title = QLabel(_("Updater"), self)
        self.lbl_title.setStyleSheet("font-size: 14px; font-weight: 800;")
        hdr.addWidget(self.lbl_title)
        self.lbl_sub = QLabel(_("Check and manage driver updates"), self)
        self.lbl_sub.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        hdr.addWidget(self.lbl_sub)
        root.addLayout(hdr)

        # Progress card (top) — always visible but 0% when idle
        self.card_progress = QFrame(self)
        self.card_progress.setObjectName("updaterProgressCard")
        cp = QVBoxLayout(self.card_progress)
        cp.setContentsMargins(12, 10, 12, 10)
        cp.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.lbl_progress_title = QLabel(_("Progress"), self.card_progress)
        self.lbl_progress_title.setStyleSheet("font-size: 11px; color: #94a3b8; font-weight: 600;")
        row.addWidget(self.lbl_progress_title, 1)
        self.lbl_pct = QLabel("%0", self.card_progress)
        self.lbl_pct.setFixedWidth(44)
        self.lbl_pct.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_pct.setStyleSheet("font-size: 12px; font-weight: 700; color: #38bdf8;")
        row.addWidget(self.lbl_pct)
        cp.addLayout(row)
        self.progress = QProgressBar(self.card_progress)
        self.progress.setFixedHeight(10)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet("QProgressBar { background: rgba(100,116,139,0.18); border-radius: 5px; } QProgressBar::chunk { background: #38bdf8; border-radius: 5px; }")
        cp.addWidget(self.progress)
        root.addWidget(self.card_progress)

        # Action buttons row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_check = QPushButton(_("Check for Updates"), self)
        self.btn_check.setFixedHeight(32)
        self.btn_check.setIcon(SvgIconHelper.icon("refresh", "#ffffff", 14))
        self.btn_check.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 8px; padding: 0 12px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
        self.btn_check.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_check.clicked.connect(lambda: self.check_requested.emit())
        btn_row.addWidget(self.btn_check)

        self.btn_update_all = QPushButton(_("Update All"), self)
        self.btn_update_all.setFixedHeight(32)
        self.btn_update_all.setIcon(SvgIconHelper.icon("download", "#0ea5e9", 14))
        self.btn_update_all.setStyleSheet("QPushButton { background: rgba(56,189,248,0.12); color: #0ea5e9; border: 1px solid rgba(56,189,248,0.25); border-radius: 8px; padding: 0 12px; font-weight: 600; } QPushButton:hover { background: rgba(56,189,248,0.20); }")
        self.btn_update_all.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_update_all.clicked.connect(lambda: self.update_all_requested.emit())
        btn_row.addWidget(self.btn_update_all)

        self.btn_revert = QPushButton(_("Roll Back"), self)
        self.btn_revert.setFixedHeight(32)
        self.btn_revert.setIcon(SvgIconHelper.icon("arrow_left", "#64748b", 14))
        self.btn_revert.setStyleSheet("QPushButton { background: rgba(100,116,139,0.10); color: #334155; border: 1px solid rgba(100,116,139,0.20); border-radius: 8px; padding: 0 12px; font-weight: 600; } QPushButton:hover { background: rgba(100,116,139,0.18); }")
        self.btn_revert.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_revert.clicked.connect(self._on_revert_clicked)
        btn_row.addWidget(self.btn_revert)

        btn_row.addStretch(1)
        root.addLayout(btn_row)

        # List wrapper (table + empty state share same stretch, prevents huge gap when empty)
        self.list_wrap = QFrame(self)
        self.list_wrap.setObjectName("updaterListWrap")
        self.list_wrap.setStyleSheet("QFrame#updaterListWrap { background: transparent; border: none; }")
        lw = QVBoxLayout(self.list_wrap)
        lw.setContentsMargins(0, 0, 0, 0)
        lw.setSpacing(0)
        self.table = QTableWidget(0, 4, self.list_wrap)
        self.table.setObjectName("updaterTable")
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.table.setHorizontalHeaderLabels([_("Device"), _("Package"), _("Version"), _("Operation")])
        self.table.horizontalHeader().setFixedHeight(32)
        self.table.setColumnWidth(0, 270)
        self.table.setColumnWidth(1, 150)
        self.table.setColumnWidth(2, 170)
        self.table.setColumnWidth(3, 165)
        lw.addWidget(self.table, 1)

        self.lbl_empty = QLabel(_("No updates — all drivers are up to date."), self.list_wrap)
        self.lbl_empty.setAlignment(Qt.AlignCenter)
        self.lbl_empty.setStyleSheet("color: #94a3b8; padding: 16px; font-size: 11.5px;")
        self.lbl_empty.hide()
        lw.addWidget(self.lbl_empty, 1)
        root.addWidget(self.list_wrap, 1)

        # Log view (bottom) — yükleme durumu: başlık yukarı, log yüksek ve esnek
        self.log_card = QFrame(self)
        self.log_card.setObjectName("logCard")
        lc = QVBoxLayout(self.log_card)
        lc.setContentsMargins(12, 10, 12, 10)
        lc.setSpacing(6)
        self.lbl_log_title = QLabel(_("Installation Status"), self.log_card)
        self.lbl_log_title.setStyleSheet("font-size: 11px; color: #94a3b8; font-weight: 600;")
        lc.addWidget(self.lbl_log_title)
        self.log_view = QTextEdit(self.log_card)
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(160)
        self.log_view.setMaximumHeight(260)
        self.log_view.setStyleSheet("QTextEdit { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: 8px; color: #e2e8f0; font-family: monospace; font-size: 11px; padding: 6px; }")
        self.log_view.setPlaceholderText(_("Update logs will appear here..."))
        lc.addWidget(self.log_view, 1)
        root.addWidget(self.log_card, 0)

        self._updatable_ids = []

    # ------------------------------------------------------------------ API
    def set_entries(self, entries: List):
        self._entries = list(entries or [])
        # filter update_available
        updatable = [e for e in self._entries if getattr(e, "status", "") == "update_available"]
        self._updatable_ids = [e.id for e in updatable]
        self.table.setRowCount(0)
        if not updatable:
            self.table.hide()
            self.lbl_empty.show()
            # compact list area, let log take more vertical space (azalt boşluk)
            try:
                self.list_wrap.setMaximumHeight(80)
                self.log_view.setMinimumHeight(200)
                self.log_view.setMaximumHeight(360)
            except Exception:
                pass
            # disable update_all if nothing
            self.btn_update_all.setEnabled(False and not self._operation_running)
            return
        # has updates → normal heights, show list
        try:
            self.list_wrap.setMaximumHeight(16777215)
            self.log_view.setMinimumHeight(160)
            self.log_view.setMaximumHeight(260)
        except Exception:
            pass
        self.lbl_empty.hide()
        self.table.show()
        self.table.setRowCount(len(updatable))
        for row, e in enumerate(updatable):
            it0 = QTableWidgetItem(e.name)
            try:
                it0.setIcon(SvgIconHelper.icon(e.icon or "driver", "#38bdf8", 14))
            except Exception:
                pass
            self.table.setItem(row, 0, it0)
            it1 = QTableWidgetItem(e.package or "—")
            self.table.setItem(row, 1, it1)
            ver = f"{e.version_current or '—'} → {e.version_available or '—'}"
            it2 = QTableWidgetItem(ver)
            self.table.setItem(row, 2, it2)
            # action cell — kompakt ama ferah (yükseklik arttırıldı, sığma düzeltildi)
            cell = QWidget(self.table)
            hl = QHBoxLayout(cell)
            hl.setContentsMargins(6, 4, 6, 4)
            hl.setSpacing(6)
            btn_u = QPushButton(_("Update"), cell)
            btn_u.setFixedHeight(26)
            btn_u.setMinimumWidth(74)
            btn_u.setStyleSheet("QPushButton { background: #f59e0b; color: white; border-radius: 7px; padding: 0 10px; font-size: 11px; font-weight: 600; } QPushButton:hover { background: #d97706; }")
            btn_u.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn_u.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.update_one_requested.emit(pkg, eid))
            btn_u.setEnabled(not self._operation_running)
            hl.addWidget(btn_u)
            btn_r = QPushButton(_("Undo"), cell)
            btn_r.setFixedHeight(26)
            btn_r.setMinimumWidth(60)
            btn_r.setStyleSheet("QPushButton { background: rgba(100,116,139,0.12); color: #475569; border: 1px solid rgba(100,116,139,0.20); border-radius: 7px; padding: 0 8px; font-size: 10px; font-weight: 600; } QPushButton:hover { background: rgba(100,116,139,0.20); }")
            btn_r.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn_r.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.revert_requested.emit(pkg, eid))
            btn_r.setEnabled(not self._operation_running)
            hl.addWidget(btn_r)
            hl.addStretch(1)
            self.table.setCellWidget(row, 3, cell)
            self.table.setRowHeight(row, 38)
        # update_all enabled if there is at least one and not running
        self.btn_update_all.setEnabled(len(updatable) > 0 and not self._operation_running)
        self.btn_revert.setEnabled(len(updatable) > 0 and not self._operation_running)

    def _on_revert_clicked(self):
        # Revert selected row or first updatable if none selected
        row = self.table.currentRow()
        if 0 <= row < self.table.rowCount() and row < len(self._updatable_ids):
            eid = self._updatable_ids[row]
            e = next((x for x in self._entries if x.id == eid), None)
            if e:
                self.revert_requested.emit(e.package or "", e.id)
                return
        # fallback to first
        if self._updatable_ids:
            e = next((x for x in self._entries if x.id == self._updatable_ids[0]), None)
            if e:
                self.revert_requested.emit(e.package or "", e.id)

    # ------------------------------------------------------------------ Inline progress helpers (üst progress + altta log)
    def set_busy(self, busy: bool):
        self._operation_running = busy
        for b in (self.btn_check, self.btn_update_all, self.btn_revert):
            b.setEnabled(not busy)
        # also disable per-row buttons
        for r in range(self.table.rowCount()):
            w = self.table.cellWidget(r, 3)
            if w:
                for child in w.findChildren(QPushButton):
                    child.setEnabled(not busy)
        if busy:
            self.progress.setValue(0)
            self.lbl_pct.setText("%0")
            self.log_view.clear()
        # sidebar navigation lock will be handled by parent (disable category changes) — we set flag via signal?

    def set_progress(self, value: int):
        try:
            v = max(0, min(100, int(value)))
            self.progress.setValue(v)
            self.lbl_pct.setText(f"%{v}")
        except Exception:
            pass

    def bump_progress(self, delta: int = 7):
        try:
            cur = self.progress.value()
            nxt = min(92, cur + delta) if self._operation_running else cur
            self.set_progress(nxt)
        except Exception:
            pass

    def append_log(self, text: str):
        try:
            self.log_view.append(text)
            self.bump_progress(5)
        except Exception:
            pass

    def finish_operation(self, success: bool, message: str):
        try:
            if success:
                self.set_progress(100)
            self.log_view.append(f"\n{'[✓]' if success else '[✗]'} {message}")
        except Exception:
            pass
        self.set_busy(False)

    def clear_log(self):
        self.log_view.clear()
        self.set_progress(0)

    # ------------------------------------------------------------------ Theme / i18n
    def update_theme(self, theme):
        self.theme = theme
        if not theme:
            return
        mode = getattr(theme, "mode", "dark")
        is_light = (mode == "light")
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.10)"
        self.card_progress.setStyleSheet(f"QFrame#updaterProgressCard {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}")
        self.log_card.setStyleSheet(f"QFrame#logCard {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}")
        self.lbl_title.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {theme.text};")
        self.lbl_sub.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        self.lbl_progress_title.setStyleSheet(f"font-size: 11px; color: {theme.text_muted}; font-weight: 600;")
        self.lbl_log_title.setStyleSheet(f"font-size: 11px; color: {theme.text_muted}; font-weight: 600;")
        self.lbl_empty.setStyleSheet(f"color: {theme.text_muted}; padding: 12px;")
        self.lbl_pct.setStyleSheet(f"font-size: 12px; font-weight: 700; color: #38bdf8;")
        # table — kompakt, ferah, yüksek satırlar
        hdr_bg = "rgba(0,0,0,0.04)" if is_light else "rgba(255,255,255,0.04)"
        self.table.setStyleSheet(f"""
            QTableWidget#updaterTable {{ background: transparent; border: 1px solid {border}; border-radius: 12px; }}
            QHeaderView::section {{ background: {hdr_bg}; color: {theme.text_secondary}; font-weight: 600; font-size: 11px; border: none; border-bottom: 1px solid {border}; padding: 6px 10px; }}
            QTableWidget::item {{ padding: 6px 10px; border-bottom: 1px solid {border}; color: {theme.text}; }}
            QTableWidget::item:selected {{ background: rgba(56,189,248,0.12); color: {theme.text}; }}
        """)

    def retranslate_ui(self):
        self.lbl_title.setText(_("Updater"))
        self.lbl_sub.setText(_("Check and manage driver updates"))
        self.lbl_progress_title.setText(_("Progress"))
        self.btn_check.setText(_("Check for Updates"))
        self.btn_update_all.setText(_("Update All"))
        self.btn_revert.setText(_("Roll Back"))
        self.lbl_log_title.setText(_("Installation Status"))
        self.log_view.setPlaceholderText(_("Update logs will appear here..."))
        self.lbl_empty.setText(_("No updates — all drivers are up to date."))
        headers = [_("Device"), _("Package"), _("Version"), _("Operation")]
        self.table.setHorizontalHeaderLabels(headers)
        # refresh rows translations? keep

