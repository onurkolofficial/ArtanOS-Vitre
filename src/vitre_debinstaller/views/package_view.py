# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Package Details & Action View (DebPackageDetailsView)
Powered by Vitre UI components: VitreCard, VitreBadge, VitreButton, and VitreTabWidget.
Provides metadata overview, dependency inspection, file search, and live execution streaming.
"""

from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QWidget,
    QProgressBar, QPlainTextEdit, QLineEdit, QListWidget,
    QListWidgetItem, QSizePolicy, QMessageBox
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon, QFont, QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreBadge, VitreTabWidget, VitreMessageBox, SvgIconHelper,
    VitreLayout, VitreText
)
from src.vitre_debinstaller.core.constants import DebStatus, InstallAction
from src.vitre_debinstaller.data.models.package_model import DebPackage
from src.vitre_debinstaller.data.storage.installer_storage import deb_installer_storage


class DebPackageDetailsView(QWidget):
    """
    Displays full details of the loaded Debian package and handles install/remove lifecycle.
    """
    installation_completed = Signal(bool, str)  # (success, message)
    open_another_requested = Signal()
    close_window_requested = Signal()

    def __init__(self, controller=None, storage=None, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.storage = storage or deb_installer_storage
        self.package: Optional[DebPackage] = None
        self._active_action: str = ""
        self._init_ui()

        if self.controller:
            self._connect_controller()

    def _connect_controller(self):
        self.controller.package_loaded.connect(self.set_package)
        self.controller.operation_started.connect(self._on_operation_started)
        self.controller.operation_progress.connect(self._on_operation_progress)
        self.controller.operation_log.connect(self._on_operation_log)
        self.controller.operation_finished.connect(self._on_operation_finished)

    def _init_ui(self):
        root_layout = VitreLayout.vertical(self, spacing=14, margins=(20, 16, 20, 16))

        # -------------------------------------------------------------
        # 1. Header Card (Icon, Name, Version, Status, Actions)
        # -------------------------------------------------------------
        self.header_card = VitreCard(self)
        self.header_card.setObjectName("debHeaderCard")
        header_layout = VitreLayout.horizontal(self.header_card, spacing=16, margins=(18, 16, 18, 16))

        # Big Icon Box
        self.icon_frame = VitreCard(self.header_card, radius=14.0)
        self.icon_frame.setFixedSize(68, 68)
        self.icon_frame.setStyleSheet("""
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 14px;
        """)
        icon_box_layout = VitreLayout.vertical(self.icon_frame, spacing=0, margins=(0, 0, 0, 0))
        icon_box_layout.setAlignment(Qt.AlignCenter)
        self.pkg_icon = VitreText(parent=self.icon_frame)
        self.pkg_icon.setPixmap(SvgIconHelper.pixmap("package", color="#38bdf8", size=36))
        icon_box_layout.addWidget(self.pkg_icon)
        header_layout.addWidget(self.icon_frame)

        # Metadata Layout (Title + Badges)
        meta_layout = VitreLayout.vertical(spacing=6)

        self.name_lbl = VitreText(parent=self.header_card, size="title", weight="bold")
        self.name_lbl.setStyleSheet("font-size: 20px; font-weight: 700; color: #f8fafc;")
        meta_layout.addWidget(self.name_lbl)

        # Badges Row
        badges_layout = VitreLayout.horizontal(spacing=8)

        self.version_badge = VitreBadge("v1.0.0", variant="neutral", parent=self.header_card)
        badges_layout.addWidget(self.version_badge)

        self.arch_badge = VitreBadge("ALL", variant="neutral", parent=self.header_card)
        badges_layout.addWidget(self.arch_badge)

        self.status_badge = VitreBadge(_("Not Installed"), variant="info", parent=self.header_card)
        badges_layout.addWidget(self.status_badge)

        badges_layout.addStretch()
        meta_layout.addLayout(badges_layout)
        header_layout.addLayout(meta_layout, 1)

        # Right Action Buttons
        self.actions_layout = VitreLayout.vertical(spacing=6)
        self.actions_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.primary_btn = VitreButton(
            text=_("Install Package"),
            icon="download",
            variant="primary",
            size="medium",
            parent=self.header_card
        )
        self.primary_btn.setMinimumWidth(150)
        self.primary_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.primary_btn.clicked.connect(self._on_primary_action)
        self.actions_layout.addWidget(self.primary_btn)

        self.remove_btn = VitreButton(
            text=_("Remove Package"),
            icon="trash",
            variant="danger",
            size="small",
            parent=self.header_card
        )
        self.remove_btn.setMinimumWidth(150)
        self.remove_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.remove_btn.clicked.connect(self._on_remove_action)
        self.actions_layout.addWidget(self.remove_btn)

        header_layout.addLayout(self.actions_layout)
        root_layout.addWidget(self.header_card)

        # -------------------------------------------------------------
        # 2. Progress / Status Bar Card (Visible during operation)
        # -------------------------------------------------------------
        self.progress_card = VitreCard(self)
        self.progress_card.setObjectName("debProgressCard")
        prog_layout = VitreLayout.vertical(self.progress_card, spacing=10, margins=(18, 14, 18, 14))

        prog_head = VitreLayout.horizontal()
        self.prog_msg_lbl = VitreText(_("Preparing installation..."), parent=self.progress_card, size="body", weight="semibold")
        self.prog_msg_lbl.setStyleSheet("color: #f8fafc; font-weight: 600; font-size: 13px;")
        prog_head.addWidget(self.prog_msg_lbl)

        self.prog_pct_lbl = VitreText("0%", parent=self.progress_card, variant="accent", size="body", weight="bold")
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

        # Result Action Bar
        self.result_box = QWidget(self.progress_card)
        res_layout = VitreLayout.horizontal(self.result_box, spacing=10, margins=(0, 4, 0, 0))

        self.launch_btn = VitreButton(
            text=_("Launch Application"),
            icon="play",
            variant="success",
            size="small",
            parent=self.result_box
        )
        self.launch_btn.clicked.connect(self._on_launch_app)
        res_layout.addWidget(self.launch_btn)

        self.done_btn = VitreButton(
            text=_("Done"),
            variant="secondary",
            size="small",
            parent=self.result_box
        )
        self.done_btn.clicked.connect(self._on_done_clicked)
        res_layout.addWidget(self.done_btn)

        self.toggle_log_btn = VitreButton(
            text=_("Show Details"),
            variant="ghost",
            size="small",
            parent=self.result_box
        )
        self.toggle_log_btn.clicked.connect(self._toggle_terminal_log)
        res_layout.addStretch()
        res_layout.addWidget(self.toggle_log_btn)
        prog_layout.addWidget(self.result_box)

        # Collapsible Terminal Log
        self.log_edit = QPlainTextEdit(self.progress_card)
        self.log_edit.setReadOnly(True)
        self.log_edit.setFixedHeight(120)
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
        # 3. Tabbed Content: Overview & Included Files
        # -------------------------------------------------------------
        self.tabs = VitreTabWidget(show_new_button=False, parent=self)

        # Tab 1: Overview
        self.overview_tab = QWidget()
        overview_layout = VitreLayout.vertical(self.overview_tab, spacing=12, margins=(8, 12, 8, 8))

        # Metrics Card
        self.metrics_card = VitreCard(self.overview_tab)
        mc_layout = VitreLayout.horizontal(self.metrics_card, margins=(16, 12, 16, 12))

        self.stat_size = self._create_stat_item(_("Download Size"), "--")
        mc_layout.addLayout(self.stat_size)

        self.stat_inst_size = self._create_stat_item(_("Installed Space"), "--")
        mc_layout.addLayout(self.stat_inst_size)

        self.stat_section = self._create_stat_item(_("Category / Section"), "--")
        mc_layout.addLayout(self.stat_section)

        self.stat_maintainer = self._create_stat_item(_("Maintainer"), "--")
        mc_layout.addLayout(self.stat_maintainer)

        overview_layout.addWidget(self.metrics_card)

        # Description Card
        self.desc_card = VitreCard(self.overview_tab)
        desc_layout = VitreLayout.vertical(self.desc_card, spacing=6, margins=(16, 14, 16, 14))

        self.desc_summary = VitreText("", parent=self.desc_card, size="body", weight="semibold", wrap=True)
        self.desc_summary.setStyleSheet("font-size: 13px; font-weight: 600; color: #f8fafc;")
        desc_layout.addWidget(self.desc_summary)

        self.desc_body = VitreText("", parent=self.desc_card, variant="secondary", size="caption", wrap=True)
        self.desc_body.setStyleSheet("font-size: 12px; color: #94a3b8; line-height: 1.4;")
        desc_layout.addWidget(self.desc_body)
        overview_layout.addWidget(self.desc_card)

        # Dependencies Card
        self.deps_card = VitreCard(self.overview_tab)
        deps_layout = VitreLayout.vertical(self.deps_card, spacing=6, margins=(16, 12, 16, 12))

        self.deps_head = VitreText(_("Required Dependencies"), parent=self.deps_card, size="caption", weight="bold")
        self.deps_head.setStyleSheet("font-size: 12px; font-weight: 700; color: #cbd5e1;")
        deps_layout.addWidget(self.deps_head)

        self.deps_lbl = VitreText("", parent=self.deps_card, variant="secondary", size="caption", wrap=True)
        self.deps_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        deps_layout.addWidget(self.deps_lbl)
        overview_layout.addWidget(self.deps_card)

        overview_layout.addStretch()
        self.tabs.add_tab(self.overview_tab, _("Overview"), closable=False)

        # Tab 2: Included Files
        self.files_tab = QWidget()
        files_layout = VitreLayout.vertical(self.files_tab, spacing=10, margins=(8, 12, 8, 8))

        # Search Bar
        search_row = VitreLayout.horizontal()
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

        self.file_count_lbl = VitreText(_("{n} files").format(n=0), parent=self.files_tab, variant="secondary", size="caption")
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
        self.tabs.add_tab(self.files_tab, _("Installed Files"), closable=False)

        root_layout.addWidget(self.tabs, 1)

    def _create_stat_item(self, title: str, initial_value: str) -> VitreLayout:
        l = VitreLayout.vertical(spacing=2)
        lbl_t = VitreText(title, variant="muted", size="small", weight="semibold")
        lbl_t.setStyleSheet("font-size: 10px; font-weight: 600; color: #64748b; text-transform: uppercase;")
        lbl_v = VitreText(initial_value, size="body", weight="bold")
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
        self.version_badge.setText(f"v{package.version}")
        self.arch_badge.setText(package.architecture.upper())

        # Status & Action Buttons
        self._update_status_and_actions()

        # Metrics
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
            self.deps_card.show()
        else:
            self.deps_lbl.setText(_("No external dependencies required."))
            self.deps_card.show()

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
            self.status_badge.setText(_("Not Installed"))
            self.status_badge.set_variant("info")
            self.primary_btn.setText(_("Install Package"))
            self.primary_btn.set_icon("download")
            self.primary_btn.set_variant("primary")
            self.remove_btn.hide()

        elif pkg.status == DebStatus.INSTALLED_SAME:
            self.status_badge.setText(f"{_('Installed')} (v{pkg.installed_version})")
            self.status_badge.set_variant("success")
            self.primary_btn.setText(_("Reinstall"))
            self.primary_btn.set_icon("refresh_cw")
            self.primary_btn.set_variant("secondary")
            self.remove_btn.show()

        elif pkg.status == DebStatus.INSTALLED_OLDER:
            self.status_badge.setText(f"{_('Update Available')} ({pkg.installed_version} → {pkg.version})")
            self.status_badge.set_variant("success")
            self.primary_btn.setText(_("Upgrade Package"))
            self.primary_btn.set_icon("arrow_up_circle")
            self.primary_btn.set_variant("primary")
            self.remove_btn.show()

        elif pkg.status == DebStatus.INSTALLED_NEWER:
            self.status_badge.setText(f"{_('Newer Version Installed')} ({pkg.installed_version})")
            self.status_badge.set_variant("warning")
            self.primary_btn.setText(_("Downgrade Package"))
            self.primary_btn.set_icon("arrow_down_circle")
            self.primary_btn.set_variant("warning")
            self.remove_btn.show()

    def _filter_files(self, query: str):
        q = query.strip().lower()
        for i in range(self.files_list.count()):
            item = self.files_list.item(i)
            item.setHidden(q not in item.text().lower())

    def _on_primary_action(self):
        if not self.package:
            return
        if self.controller:
            self.controller.start_install()

    def _on_remove_action(self):
        if not self.package:
            return
        if self.storage.get("confirm_removal", True):
            reply = VitreMessageBox.question(
                self,
                _("Confirm Package Removal"),
                _("Are you sure you want to remove '{name}'?", name=self.package.package_name),
                VitreMessageBox.Yes | VitreMessageBox.No
            )
            if reply != VitreMessageBox.Yes:
                return

        if self.controller:
            self.controller.start_remove()

    def _on_operation_started(self, action: str):
        self._active_action = str(action or "")
        self.primary_btn.setEnabled(False)
        self.remove_btn.setEnabled(False)
        self.progress_card.show()
        self.result_box.hide()
        self.progress_bar.setValue(0)
        self.prog_pct_lbl.setText("0%")
        self.prog_msg_lbl.setText(_("Starting operation..."))
        self.log_edit.clear()

    def _on_operation_progress(self, pct: int, msg: str):
        self.progress_bar.setValue(pct)
        self.prog_pct_lbl.setText(f"{pct}%")
        self.prog_msg_lbl.setText(msg)

    def _on_operation_log(self, line: str):
        self.log_edit.appendPlainText(line)

    def _on_operation_finished(self, success: bool, msg: str):
        self.primary_btn.setEnabled(True)
        self.remove_btn.setEnabled(True)
        self.result_box.show()

        if success:
            self.prog_msg_lbl.setText(msg)
            self.prog_msg_lbl.setStyleSheet("color: #34d399; font-weight: 700; font-size: 13px;")
            if self.package and self.package.desktop_entry:
                self.launch_btn.show()
            else:
                self.launch_btn.hide()

            self._update_status_and_actions()

            # Automatic behavior checks
            if self.storage.get("auto_launch_desktop", False) and self.package and self.package.desktop_entry:
                self._on_launch_app()

            if self.storage.get("auto_close_on_success", False):
                self.close_window_requested.emit()
        else:
            self.prog_msg_lbl.setText(msg)
            self.prog_msg_lbl.setStyleSheet("color: #f87171; font-weight: 700; font-size: 13px;")
            self.launch_btn.hide()
            self.log_edit.show()
            self.toggle_log_btn.setText(_("Hide Details"))

        # Desktop notification so the result is visible when the window is in
        # the background (package managers are often used while doing other work).
        try:
            from src.vitre_shell.services.notifications import send_ipc_notification
            pkg_name = self.package.package_name if self.package else ""
            version = self.package.version if self.package else ""
            is_remove = self._active_action == InstallAction.REMOVE
            if success:
                summary = _("Package Removed") if is_remove else _("Package Installed")
                body = f"{pkg_name} {version}".strip() or msg
                icon = "trash" if is_remove else "package"
            else:
                summary = _("Package Operation Failed")
                body = msg or pkg_name
                icon = "warning"
            send_ipc_notification(
                app_name=_("Package Installer"),
                summary=summary,
                body=body,
                icon=icon,
                timeout_ms=6000,
                urgency=1 if success else 2,
                app_id="vitre-debinstaller",
                desktop_entry="vitre-debinstaller",
                sound=True,
            )
        except Exception:
            pass

        self.installation_completed.emit(success, msg)

    def _toggle_terminal_log(self):
        if self.log_edit.isVisible():
            self.log_edit.hide()
            self.toggle_log_btn.setText(_("Show Details"))
        else:
            self.log_edit.show()
            self.toggle_log_btn.setText(_("Hide Details"))

    def _on_launch_app(self):
        if self.controller:
            self.controller.launch_installed_application()

    def _on_done_clicked(self):
        self.progress_card.hide()
        self.open_another_requested.emit()
