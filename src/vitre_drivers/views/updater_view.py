# -*- coding: utf-8 -*-
"""
Vitre Drivers - Updater View
Integrated update manager featuring VitreProgressBar, batch controls, and live output logs.
"""

from typing import List, Optional
from PySide6.QtWidgets import (
    QWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QTextEdit
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from src.vitre_ui import (
    VitreLayout,
    VitreText,
    VitreButton,
    VitreCard,
    VitreProgressBar,
    VitreTableWidget,
    VitreBadge,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _


class UpdaterView(QWidget):
    """
    Driver update checking and automated installation view.
    """
    check_requested = Signal()
    update_all_requested = Signal()
    update_one_requested = Signal(str, str)  # package, id
    revert_requested = Signal(str, str)

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self._entries: List = []
        self._operation_running = False
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=12, margins=(16, 16, 16, 16))

        # Header
        hdr = VitreLayout.vertical(spacing=2)
        self.lbl_title = VitreText(_("Updater"), parent=self)
        self.lbl_title.setStyleSheet("font-size: 18px; font-weight: 800; background: transparent;")
        hdr.addWidget(self.lbl_title)

        self.lbl_sub = VitreText(_("Check and manage driver updates"), parent=self)
        self.lbl_sub.setStyleSheet("font-size: 12px; opacity: 0.75; background: transparent;")
        hdr.addWidget(self.lbl_sub)
        root.addLayout(hdr)

        # Progress Card
        self.card_progress = VitreCard(parent=self)
        cp_lay = VitreLayout.vertical(parent=self.card_progress, spacing=8, margins=(14, 12, 14, 12))

        row_top = VitreLayout.horizontal()
        self.lbl_prog_title = VitreText(_("Progress"), parent=self.card_progress)
        self.lbl_prog_title.setStyleSheet("font-size: 12px; font-weight: 600; opacity: 0.85;")
        row_top.addWidget(self.lbl_prog_title)
        row_top.addStretch(1)

        self.lbl_pct = VitreText("0%", parent=self.card_progress)
        self.lbl_pct.setStyleSheet("font-size: 13px; font-weight: 700; color: #38bdf8;")
        row_top.addWidget(self.lbl_pct)
        cp_lay.addLayout(row_top)

        self.progress_bar = VitreProgressBar(parent=self.card_progress)
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.set_range(0, 100)
        self.progress_bar.set_value(0)
        cp_lay.addWidget(self.progress_bar)

        root.addWidget(self.card_progress)

        # Action Buttons Row
        btn_row = VitreLayout.horizontal(spacing=10)

        self.btn_check = VitreButton(text=_("Check for Updates"), icon="refresh", variant="primary", parent=self)
        self.btn_check.setFixedHeight(34)
        self.btn_check.clicked.connect(lambda: self.check_requested.emit())
        btn_row.addWidget(self.btn_check)

        self.btn_update_all = VitreButton(text=_("Update All"), icon="download", variant="secondary", parent=self)
        self.btn_update_all.setFixedHeight(34)
        self.btn_update_all.clicked.connect(lambda: self.update_all_requested.emit())
        btn_row.addWidget(self.btn_update_all)

        btn_row.addStretch(1)
        root.addLayout(btn_row)

        # Updates Table
        self.table = VitreTableWidget(0, 5, parent=self)
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)

        headers = [_("Device"), _("Package"), _("Current"), _("Available"), _("Operation")]
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setFixedHeight(34)

        self.table.setColumnWidth(0, 240)
        self.table.setColumnWidth(1, 160)
        self.table.setColumnWidth(2, 130)
        self.table.setColumnWidth(3, 130)
        self.table.setColumnWidth(4, 150)

        root.addWidget(self.table, 1)

        # Log Output Console
        self.log_box = QTextEdit(self)
        self.log_box.setReadOnly(True)
        self.log_box.setFixedHeight(110)
        self.log_box.setStyleSheet("""
            QTextEdit {
                background: rgba(15, 23, 42, 0.7);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
                color: #e2e8f0;
                font-family: 'JetBrains Mono', 'Fira Code', monospace;
                font-size: 11px;
                padding: 6px;
            }
        """)
        root.addWidget(self.log_box)

    def set_entries(self, entries: List):
        self._entries = entries
        # Filter drivers with available updates or missing
        update_list = [e for e in entries if getattr(e, "status", "") in ("update_available", "missing")]
        self.table.setRowCount(len(update_list))

        for row, e in enumerate(update_list):
            item_dev = QTableWidgetItem(e.name)
            self.table.setItem(row, 0, item_dev)

            item_pkg = QTableWidgetItem(getattr(e, "package", "—") or "—")
            self.table.setItem(row, 1, item_pkg)

            item_curr = QTableWidgetItem(getattr(e, "version_current", "—") or "—")
            self.table.setItem(row, 2, item_curr)

            item_avail = QTableWidgetItem(getattr(e, "version_available", "—") or "—")
            self.table.setItem(row, 3, item_avail)

            cell = QWidget(self.table)
            cell.setStyleSheet("background: transparent;")
            hl = VitreLayout.horizontal(parent=cell, spacing=6, margins=(4, 4, 4, 4))

            btn_up = VitreButton(text=_("Update"), variant="primary", size="sm", parent=cell)
            btn_up.clicked.connect(lambda _, pkg=e.package, eid=e.id: self.update_one_requested.emit(pkg, eid))
            hl.addWidget(btn_up)
            hl.addStretch(1)

            self.table.setCellWidget(row, 4, cell)
            self.table.setRowHeight(row, 38)

    def set_progress(self, percent: int, text: str = ""):
        self.progress_bar.set_value(percent)
        self.lbl_pct.setText(f"{percent}%")
        if text:
            self.log_box.append(f"[{percent}%] {text}")

    def append_log(self, line: str):
        self.log_box.append(line)
        sb = self.log_box.verticalScrollBar()
        sb.setValue(sb.maximum())

    def set_running(self, running: bool):
        self._operation_running = running
        self.btn_check.setEnabled(not running)
        self.btn_update_all.setEnabled(not running)

    def retranslate_ui(self):
        self.lbl_title.setText(_("Updater"))
        self.lbl_sub.setText(_("Check and manage driver updates"))
        self.lbl_prog_title.setText(_("Progress"))
        self.btn_check.setText(_("Check for Updates"))
        self.btn_update_all.setText(_("Update All"))
        headers = [_("Device"), _("Package"), _("Current"), _("Available"), _("Operation")]
        self.table.setHorizontalHeaderLabels(headers)

