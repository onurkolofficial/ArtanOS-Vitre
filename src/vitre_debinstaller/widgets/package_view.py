# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Package Details & Action View
Displays inspected package information, dependencies, file tree,
and provides asynchronous installation with live log stream.
"""

from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QTabWidget, QScrollArea, QPlainTextEdit, QProgressBar, QLineEdit,
    QListWidget, QListWidgetItem, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon, QFont

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_debinstaller.models import DebPackage, DebStatus
from src.vitre_debinstaller.installer import InstallWorker, InstallAction


class PackageDetailsWidget(QWidget):
    """
    Displays full details of the loaded Debian package and handles install/remove lifecycle.
    """
    installation_completed = Signal(bool, str)  # (success, message)
    open_another_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.package: Optional[DebPackage] = None
        self.worker: Optional[InstallWorker] = None
        self._init_ui()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 16, 18, 16)
        root_layout.setSpacing(14)

        # -------------------------------------------------------------
        # 1. Header Card (Icon, Name, Version, Status, Actions)
        # -------------------------------------------------------------
        self.header_card = QFrame(self)
        self.header_card.setObjectName("headerCard")
        self.header_card.setStyleSheet("""
            QFrame#headerCard {
                background: rgba(15, 23, 42, 0.65);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 14px;
            }
        """)
        header_layout = QHBoxLayout(self.header_card)
        header_layout.setContentsMargins(18, 16, 18, 16)
        header_layout.setSpacing(16)

        # Big Icon
        self.icon_frame = QFrame(self.header_card)
        self.icon_frame.setFixedSize(68, 68)
        self.icon_frame.setStyleSheet("""
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 14px;
        """)
        icon_box_layout = QVBoxLayout(self.icon_frame)
        icon_box_layout.setAlignment(Qt.AlignCenter)
        icon_box_layout.setContentsMargins(0, 0, 0, 0)
        self.pkg_icon = QLabel(self.icon_frame)
        self.pkg_icon.setPixmap(SvgIconHelper.pixmap("package", color="#38bdf8", size=36))
        icon_box_layout.addWidget(self.pkg_icon)
        header_layout.addWidget(self.icon_frame)

        # Middle Details
        meta_layout = QVBoxLayout()
        meta_layout.setSpacing(4)

        self.name_lbl = QLabel(self.header_card)
        self.name_lbl.setStyleSheet("font-size: 20px; font-weight: 700; color: #f8fafc;")
        meta_layout.addWidget(self.name_lbl)

        # Pill Tags Row (Version, Arch, Status)
        pills_layout = QHBoxLayout()
        pills_layout.setSpacing(8)

        self.version_pill = QLabel(self.header_card)
        self.version_pill.setStyleSheet("""
            background: rgba(255, 255, 255, 0.08);
            color: #cbd5e1;
            font-size: 11px;
            font-weight: 600;
            padding: 3px 8px;
            border-radius: 6px;
        """)
        pills_layout.addWidget(self.version_pill)

        self.arch_pill = QLabel(self.header_card)
        self.arch_pill.setStyleSheet("""
            background: rgba(255, 255, 255, 0.08);
            color: #94a3b8;
            font-size: 11px;
            font-weight: 600;
            padding: 3px 8px;
            border-radius: 6px;
        """)
        pills_layout.addWidget(self.arch_pill)

        self.status_pill = QLabel(self.header_card)
        pills_layout.addWidget(self.status_pill)
        pills_layout.addStretch()

        meta_layout.addLayout(pills_layout)
        header_layout.addLayout(meta_layout, 1)

        # Right Action Buttons
        self.actions_layout = QVBoxLayout()
        self.actions_layout.setSpacing(6)
        self.actions_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.primary_btn = QPushButton(self.header_card)
        self.primary_btn.setCursor(Qt.PointingHandCursor)
        self.primary_btn.setFixedHeight(38)
        self.primary_btn.setMinimumWidth(140)
        self.primary_btn.clicked.connect(self._on_primary_action)
        self.actions_layout.addWidget(self.primary_btn)

        self.remove_btn = QPushButton(_("Remove Package"), self.header_card)
        self.remove_btn.setCursor(Qt.PointingHandCursor)
        self.remove_btn.setFixedHeight(32)
        self.remove_btn.setStyleSheet("""
            QPushButton {
                background: rgba(239, 68, 68, 0.15);
                color: #f87171;
                border: 1px solid rgba(239, 68, 68, 0.3);
                border-radius: 8px;
                font-size: 12px;
                font-weight: 600;
                padding: 0 12px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.25);
                color: #ffffff;
            }
        """)
        self.remove_btn.clicked.connect(self._on_remove_action)
        self.actions_layout.addWidget(self.remove_btn)

        header_layout.addLayout(self.actions_layout)
        root_layout.addWidget(self.header_card)

        # -------------------------------------------------------------
        # 2. Progress / Status Bar Card (Visible during install)
        # -------------------------------------------------------------
        self.progress_card = QFrame(self)
        self.progress_card.setObjectName("progressCard")
        self.progress_card.setStyleSheet("""
            QFrame#progressCard {
                background: rgba(15, 23, 42, 0.85);
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 12px;
            }
        """)
        prog_layout = QVBoxLayout(self.progress_card)
        prog_layout.setContentsMargins(16, 12, 16, 12)
        prog_layout.setSpacing(8)

        prog_head = QHBoxLayout()
        self.prog_msg_lbl = QLabel(_("Preparing installation..."), self.progress_card)
        self.prog_msg_lbl.setStyleSheet("color: #f8fafc; font-weight: 600; font-size: 13px;")
        prog_head.addWidget(self.prog_msg_lbl)

        self.prog_pct_lbl = QLabel("0%", self.progress_card)
        self.prog_pct_lbl.setStyleSheet("color: #38bdf8; font-weight: 700; font-size: 13px;")
        prog_head.addWidget(self.prog_pct_lbl)
        prog_layout.addLayout(prog_head)

        self.progress_bar = QProgressBar(self.progress_card)
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background: rgba(255, 255, 255, 0.08);
                border-radius: 4px;
                border: none;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                border-radius: 4px;
            }
        """)
        prog_layout.addWidget(self.progress_bar)

        # Result Row (Success / Launch / Done buttons)
        self.result_box = QWidget(self.progress_card)
        res_layout = QHBoxLayout(self.result_box)
        res_layout.setContentsMargins(0, 4, 0, 0)
        res_layout.setSpacing(10)

        self.launch_btn = QPushButton(_("Launch Application"), self.result_box)
        self.launch_btn.setCursor(Qt.PointingHandCursor)
        self.launch_btn.setFixedHeight(34)
        self.launch_btn.setStyleSheet("""
            QPushButton {
                background: #10b981;
                color: #ffffff;
                font-weight: 600;
                font-size: 13px;
                border-radius: 8px;
                padding: 0 16px;
            }
            QPushButton:hover { background: #059669; }
        """)
        self.launch_btn.clicked.connect(self._on_launch_app)
        res_layout.addWidget(self.launch_btn)

        self.done_btn = QPushButton(_("Done"), self.result_box)
        self.done_btn.setCursor(Qt.PointingHandCursor)
        self.done_btn.setFixedHeight(34)
        self.done_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.1);
                color: #f8fafc;
                font-weight: 600;
                font-size: 13px;
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 8px;
                padding: 0 16px;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.18); }
        """)
        self.done_btn.clicked.connect(self._on_done_clicked)
        res_layout.addWidget(self.done_btn)

        self.toggle_log_btn = QPushButton(_("Show Details"), self.result_box)
        self.toggle_log_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_log_btn.setFixedHeight(34)
        self.toggle_log_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #94a3b8;
                font-size: 12px;
                border: none;
                padding: 0 8px;
            }
            QPushButton:hover { color: #f8fafc; }
        """)
        self.toggle_log_btn.clicked.connect(self._toggle_terminal_log)
        res_layout.addStretch()
        res_layout.addWidget(self.toggle_log_btn)
        prog_layout.addWidget(self.result_box)

        # Collapsible Terminal Log Area
        self.log_edit = QPlainTextEdit(self.progress_card)
        self.log_edit.setReadOnly(True)
        self.log_edit.setFixedHeight(110)
        self.log_edit.setFont(QFont("Monospace", 9))
        self.log_edit.setStyleSheet("""
            QPlainTextEdit {
                background: rgba(2, 6, 23, 0.9);
                color: #38bdf8;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 8px;
            }
        """)
        self.log_edit.hide()
        prog_layout.addWidget(self.log_edit)

        self.progress_card.hide()
        root_layout.addWidget(self.progress_card)

        # -------------------------------------------------------------
        # 3. Tabbed Content (Overview & Included Files)
        # -------------------------------------------------------------
        self.tabs = QTabWidget(self)
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                background: rgba(15, 23, 42, 0.45);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 12px;
                padding: 12px;
            }
            QTabBar::tab {
                background: transparent;
                color: #94a3b8;
                font-weight: 600;
                font-size: 13px;
                padding: 8px 18px;
                border-bottom: 2px solid transparent;
            }
            QTabBar::tab:selected {
                color: #38bdf8;
                border-bottom: 2px solid #38bdf8;
            }
            QTabBar::tab:hover {
                color: #f8fafc;
            }
        """)

        # Tab 1: Overview Tab
        self.overview_tab = QWidget()
        overview_layout = QVBoxLayout(self.overview_tab)
        overview_layout.setContentsMargins(8, 8, 8, 8)
        overview_layout.setSpacing(12)

        # Stats Matrix (Size, Installed Size, Section, Maintainer)
        self.stats_grid = QFrame(self.overview_tab)
        self.stats_grid.setStyleSheet("""
            background: rgba(255, 255, 255, 0.03);
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.05);
        """)
        sg_layout = QHBoxLayout(self.stats_grid)
        sg_layout.setContentsMargins(12, 10, 12, 10)

        self.stat_size = self._create_stat_item(_("Download Size"), "--")
        sg_layout.addLayout(self.stat_size)

        self.stat_inst_size = self._create_stat_item(_("Installed Space"), "--")
        sg_layout.addLayout(self.stat_inst_size)

        self.stat_section = self._create_stat_item(_("Category / Section"), "--")
        sg_layout.addLayout(self.stat_section)

        self.stat_maintainer = self._create_stat_item(_("Maintainer"), "--")
        sg_layout.addLayout(self.stat_maintainer)

        overview_layout.addWidget(self.stats_grid)

        # Description Card
        desc_box = QFrame(self.overview_tab)
        desc_box.setStyleSheet("""
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 8px;
        """)
        desc_layout = QVBoxLayout(desc_box)
        desc_layout.setContentsMargins(14, 12, 14, 12)
        desc_layout.setSpacing(6)

        self.desc_summary = QLabel(desc_box)
        self.desc_summary.setWordWrap(True)
        self.desc_summary.setStyleSheet("font-size: 13px; font-weight: 600; color: #f8fafc;")
        desc_layout.addWidget(self.desc_summary)

        self.desc_body = QLabel(desc_box)
        self.desc_body.setWordWrap(True)
        self.desc_body.setStyleSheet("font-size: 12px; color: #94a3b8; line-height: 1.4;")
        desc_layout.addWidget(self.desc_body)
        overview_layout.addWidget(desc_box)

        # Dependencies Card
        self.deps_box = QFrame(self.overview_tab)
        self.deps_box.setStyleSheet("""
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 8px;
        """)
        deps_layout = QVBoxLayout(self.deps_box)
        deps_layout.setContentsMargins(14, 10, 14, 10)
        deps_layout.setSpacing(6)

        self.deps_head = QLabel(_("Required Dependencies"), self.deps_box)
        self.deps_head.setStyleSheet("font-size: 12px; font-weight: 700; color: #cbd5e1;")
        deps_layout.addWidget(self.deps_head)

        self.deps_lbl = QLabel(self.deps_box)
        self.deps_lbl.setWordWrap(True)
        self.deps_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        deps_layout.addWidget(self.deps_lbl)
        overview_layout.addWidget(self.deps_box)

        overview_layout.addStretch()
        self.tabs.addTab(self.overview_tab, _("Overview"))

        # Tab 2: Included Files Tab
        self.files_tab = QWidget()
        files_layout = QVBoxLayout(self.files_tab)
        files_layout.setContentsMargins(8, 8, 8, 8)
        files_layout.setSpacing(8)

        # Search Bar
        search_row = QHBoxLayout()
        self.file_search = QLineEdit(self.files_tab)
        self.file_search.setPlaceholderText(_("Search installed files..."))
        self.file_search.setFixedHeight(34)
        self.file_search.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 0 10px;
                color: #f8fafc;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #38bdf8;
            }
        """)
        self.file_search.textChanged.connect(self._filter_files)
        search_row.addWidget(self.file_search)

        self.file_count_lbl = QLabel(_("{n} files").format(n=0), self.files_tab)
        self.file_count_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        search_row.addWidget(self.file_count_lbl)
        files_layout.addLayout(search_row)

        self.files_list = QListWidget(self.files_tab)
        self.files_list.setStyleSheet("""
            QListWidget {
                background: rgba(2, 6, 23, 0.4);
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 8px;
                color: #cbd5e1;
                font-family: Monospace;
                font-size: 11px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 4px 8px;
                border-radius: 4px;
            }
            QListWidget::item:hover {
                background: rgba(56, 189, 248, 0.1);
            }
        """)
        files_layout.addWidget(self.files_list)
        self.tabs.addTab(self.files_tab, _("Installed Files"))

        root_layout.addWidget(self.tabs, 1)

    def _create_stat_item(self, title: str, initial_value: str) -> QVBoxLayout:
        l = QVBoxLayout()
        l.setSpacing(2)
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748b; text-transform: uppercase;")
        lbl_v = QLabel(initial_value)
        lbl_v.setStyleSheet("font-size: 13px; font-weight: 700; color: #f8fafc;")
        l.addWidget(lbl_t)
        l.addWidget(lbl_v)
        return l

    def set_package(self, package: DebPackage):
        """Populates all view widgets with inspected package data."""
        self.package = package
        self.progress_card.hide()
        self.log_edit.clear()
        self.log_edit.hide()
        self.toggle_log_btn.setText(_("Show Details"))
        self.result_box.hide()

        # Header Details
        self.name_lbl.setText(package.package_name)
        self.version_pill.setText(f"v{package.version}")
        self.arch_pill.setText(package.architecture.upper())

        # Status & Action Buttons
        self._update_status_and_actions()

        # Stats
        self.stat_size.itemAt(1).widget().setText(package.formatted_file_size)
        self.stat_inst_size.itemAt(1).widget().setText(package.formatted_installed_size)
        self.stat_section.itemAt(1).widget().setText(package.section.capitalize())
        maintainer_short = package.maintainer.split("<")[0].strip() or _("Unknown")
        self.stat_maintainer.itemAt(1).widget().setText(maintainer_short)

        # Description
        self.desc_summary.setText(package.short_description or package.package_name)
        self.desc_body.setText(package.long_description or _("No extended description provided."))

        # Dependencies
        if package.depends:
            self.deps_lbl.setText(", ".join(package.depends))
            self.deps_box.show()
        else:
            self.deps_lbl.setText(_("No external dependencies required."))
            self.deps_box.show()

        # File List
        self.files_list.clear()
        for f in package.file_list:
            item = QListWidgetItem(f)
            self.files_list.addItem(item)
        self.file_count_lbl.setText(_("{n} files").format(n=len(package.file_list)))
        self.tabs.setTabText(1, f"{_('Installed Files')} ({len(package.file_list)})")

    def retranslate_ui(self):
        self.remove_btn.setText(_("Remove Package"))
        self.launch_btn.setText(_("Launch Application"))
        self.done_btn.setText(_("Done"))
        if hasattr(self, "log_edit") and self.log_edit.isVisible():
            self.toggle_log_btn.setText(_("Hide Details"))
        else:
            self.toggle_log_btn.setText(_("Show Details"))

        self.stat_size.itemAt(0).widget().setText(_("Download Size"))
        self.stat_inst_size.itemAt(0).widget().setText(_("Installed Space"))
        self.stat_section.itemAt(0).widget().setText(_("Category / Section"))
        self.stat_maintainer.itemAt(0).widget().setText(_("Maintainer"))

        if hasattr(self, "deps_head"):
            self.deps_head.setText(_("Required Dependencies"))
        self.tabs.setTabText(0, _("Overview"))
        self.file_search.setPlaceholderText(_("Search installed files..."))

        if self.package:
            self._update_status_and_actions()
            if not self.package.long_description:
                self.desc_body.setText(_("No extended description provided."))
            if not self.package.depends:
                self.deps_lbl.setText(_("No external dependencies required."))
            maintainer_short = self.package.maintainer.split("<")[0].strip() or _("Unknown")
            self.stat_maintainer.itemAt(1).widget().setText(maintainer_short)
            self.file_count_lbl.setText(_("{n} files").format(n=len(self.package.file_list)))
            self.tabs.setTabText(1, f"{_('Installed Files')} ({len(self.package.file_list)})")
        else:
            self.file_count_lbl.setText(_("{n} files").format(n=0))
            self.tabs.setTabText(1, _("Installed Files"))

    def _update_status_and_actions(self):
        pkg = self.package
        if not pkg:
            return

        if pkg.status == DebStatus.NOT_INSTALLED:
            self.status_pill.setText(_("Not Installed"))
            self.status_pill.setStyleSheet("""
                background: rgba(56, 189, 248, 0.15);
                color: #38bdf8;
                font-size: 11px;
                font-weight: 600;
                padding: 3px 8px;
                border-radius: 6px;
            """)
            self.primary_btn.setText(_("Install Package"))
            self.primary_btn.setStyleSheet(self._primary_button_style("#0284c7", "#0ea5e9"))
            self.remove_btn.hide()

        elif pkg.status == DebStatus.INSTALLED_SAME:
            self.status_pill.setText(f"{_('Installed')} (v{pkg.installed_version})")
            self.status_pill.setStyleSheet("""
                background: rgba(16, 185, 129, 0.15);
                color: #34d399;
                font-size: 11px;
                font-weight: 600;
                padding: 3px 8px;
                border-radius: 6px;
            """)
            self.primary_btn.setText(_("Reinstall"))
            self.primary_btn.setStyleSheet(self._primary_button_style("#059669", "#10b981"))
            self.remove_btn.show()

        elif pkg.status == DebStatus.INSTALLED_OLDER:
            self.status_pill.setText(f"{_('Update Available')} ({pkg.installed_version} → {pkg.version})")
            self.status_pill.setStyleSheet("""
                background: rgba(16, 185, 129, 0.2);
                color: #10b981;
                font-size: 11px;
                font-weight: 700;
                padding: 3px 8px;
                border-radius: 6px;
            """)
            self.primary_btn.setText(_("Upgrade Package"))
            self.primary_btn.setStyleSheet(self._primary_button_style("#059669", "#10b981"))
            self.remove_btn.show()

        elif pkg.status == DebStatus.INSTALLED_NEWER:
            self.status_pill.setText(f"{_('Newer Version Installed')} ({pkg.installed_version})")
            self.status_pill.setStyleSheet("""
                background: rgba(245, 158, 11, 0.2);
                color: #fbbf24;
                font-size: 11px;
                font-weight: 600;
                padding: 3px 8px;
                border-radius: 6px;
            """)
            self.primary_btn.setText(_("Downgrade Package"))
            self.primary_btn.setStyleSheet(self._primary_button_style("#d97706", "#f59e0b"))
            self.remove_btn.show()

    def _primary_button_style(self, c1: str, c2: str) -> str:
        return f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {c1}, stop:1 {c2});
                color: #ffffff;
                font-size: 13px;
                font-weight: 700;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 0 16px;
            }}
            QPushButton:hover {{
                border: 1px solid rgba(255, 255, 255, 0.3);
            }}
            QPushButton:disabled {{
                background: rgba(255, 255, 255, 0.1);
                color: #64748b;
                border: none;
            }}
        """

    def _filter_files(self, query: str):
        q = query.strip().lower()
        for i in range(self.files_list.count()):
            item = self.files_list.item(i)
            item.setHidden(q not in item.text().lower())

    def _on_primary_action(self):
        if not self.package:
            return
        action = InstallAction.INSTALL if self.package.status == DebStatus.NOT_INSTALLED else InstallAction.REINSTALL
        self._start_operation(action)

    def _on_remove_action(self):
        if not self.package:
            return
        self._start_operation(InstallAction.REMOVE)

    def _start_operation(self, action: str):
        self.primary_btn.setEnabled(False)
        self.remove_btn.setEnabled(False)
        self.progress_card.show()
        self.result_box.hide()
        self.progress_bar.setValue(0)
        self.prog_pct_lbl.setText("0%")
        self.prog_msg_lbl.setText(_("Starting operation..."))
        self.log_edit.clear()

        self.worker = InstallWorker(self.package, action=action, parent=self)
        self.worker.progress_signal.connect(self._on_worker_progress)
        self.worker.log_signal.connect(self._on_worker_log)
        self.worker.finished_signal.connect(self._on_worker_finished)
        self.worker.start()

    def _on_worker_progress(self, pct: int, msg: str):
        self.progress_bar.setValue(pct)
        self.prog_pct_lbl.setText(f"{pct}%")
        self.prog_msg_lbl.setText(msg)

    def _on_worker_log(self, line: str):
        self.log_edit.appendPlainText(line)

    def _on_worker_finished(self, success: bool, msg: str):
        self.primary_btn.setEnabled(True)
        self.remove_btn.setEnabled(True)
        self.result_box.show()

        if success:
            self.prog_msg_lbl.setText(msg)
            self.prog_msg_lbl.setStyleSheet("color: #34d399; font-weight: 700; font-size: 13px;")
            # Show launch button if desktop entry was detected
            if self.package.desktop_entry:
                self.launch_btn.show()
            else:
                self.launch_btn.hide()
            # Update internal status
            if self.worker and self.worker.action == InstallAction.REMOVE:
                self.package.status = DebStatus.NOT_INSTALLED
                self.package.installed_version = None
            else:
                self.package.status = DebStatus.INSTALLED_SAME
                self.package.installed_version = self.package.version
            self._update_status_and_actions()
        else:
            self.prog_msg_lbl.setText(msg)
            self.prog_msg_lbl.setStyleSheet("color: #f87171; font-weight: 700; font-size: 13px;")
            self.launch_btn.hide()
            # Automatically show log on error
            self.log_edit.show()
            self.toggle_log_btn.setText(_("Hide Details"))

        self.installation_completed.emit(success, msg)

    def _toggle_terminal_log(self):
        if self.log_edit.isVisible():
            self.log_edit.hide()
            self.toggle_log_btn.setText(_("Show Details"))
        else:
            self.log_edit.show()
            self.toggle_log_btn.setText(_("Hide Details"))

    def _on_launch_app(self):
        if self.package and self.package.desktop_entry:
            try:
                from src.vitre_files.operations import FileOperations
                FileOperations.open_item(Path(self.package.desktop_entry), parent=self)
            except Exception:
                pass

    def _on_done_clicked(self):
        self.progress_card.hide()
        self.open_another_requested.emit()
