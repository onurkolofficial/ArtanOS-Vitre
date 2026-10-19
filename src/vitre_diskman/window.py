# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Main Window & In-Process Embedded Host
Integrates sidebar, drive overview, interactive partition strip map,
partition operations toolbar, detailed specs, and acrylic frosted glass backdrop.
"""

import os
import sys
from typing import Optional, List

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QScrollArea, QApplication
)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QColor, QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur
from src.vitre_shell.services.cursor_service import cursor_service

from src.vitre_diskman.models import DiskDrive, Partition, format_bytes
from src.vitre_diskman.backend import DiskManagerBackend
from src.vitre_diskman.widgets import (
    PartitionMapWidget, DiskmanSidebar, DriveOverviewCard,
    PartitionDetailsCard, PartitionTableView,
    CreatePartitionDialog, FormatPartitionDialog,
    ResizePartitionDialog, FlashIsoDialog
)
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class DiskmanContentWidget(QWidget):
    """
    Main Disk Manager widget embeddable inside VitreWindowContainer or VitreDiskmanWindow.
    """

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("diskmanContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.backend = DiskManagerBackend()
        self._current_drive: Optional[DiskDrive] = None
        self._current_partition: Optional[Partition] = None

        self._init_ui()
        self._connect_signals()

        # Initial load
        self.refresh_drives()

        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    def cleanup(self):
        """Cleanup hooks on widget close."""
        try:
            from src.vitre_locales import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass

    def retranslate_ui(self):
        """Dynamically re-translates UI elements when locale changes."""
        if hasattr(self, "map_hdr_lbl"):
            self.map_hdr_lbl.setText(_("Partition Map"))
        if hasattr(self, "t_hdr"):
            self.t_hdr.setText(_("Partition List"))
        if hasattr(self, "legend_unallocated"):
            self.legend_unallocated.setText(_("Unallocated"))
        if hasattr(self, "btn_new"):
            self.btn_new.setText(_("New Partition"))
        if hasattr(self, "btn_delete"):
            self.btn_delete.setText(_("Delete Partition"))
        if hasattr(self, "btn_format"):
            self.btn_format.setText(_("Format"))
        if hasattr(self, "btn_resize"):
            self.btn_resize.setText(_("Resize"))
        if hasattr(self, "btn_iso"):
            self.btn_iso.setText(_("Flash ISO"))
        self._update_action_buttons()
        if hasattr(self, "drive_card"):
            self.drive_card.retranslate_ui()
        if hasattr(self, "part_card"):
            self.part_card.retranslate_ui()
        if hasattr(self, "sidebar"):
            self.sidebar.retranslate_ui()
        if hasattr(self, "table_view"):
            self.table_view.retranslate_ui()
        self.refresh_drives()

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)


    def _init_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1. Left Sidebar
        self.sidebar = DiskmanSidebar(self)
        root.addWidget(self.sidebar)

        # Divider line
        v_sep = QFrame(self)
        v_sep.setFrameShape(QFrame.VLine)
        v_sep.setStyleSheet("background: rgba(255, 255, 255, 0.04); width: 1px;")
        root.addWidget(v_sep)

        # 2. Main Work Area (Scrollable)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")

        self.content_container = QWidget()
        self.content_container.setStyleSheet("background: transparent;")
        c_layout = QVBoxLayout(self.content_container)
        c_layout.setContentsMargins(18, 16, 18, 20)
        c_layout.setSpacing(12)

        # 2a. Drive Overview Card
        self.drive_card = DriveOverviewCard(self.content_container)
        c_layout.addWidget(self.drive_card)

        # 2b. Partition Map Header & Interactive Graphical Strip
        map_box = QVBoxLayout()
        map_box.setSpacing(8)

        map_hdr = QHBoxLayout()
        self.map_hdr_lbl = QLabel(_("Partition Map"), self.content_container)
        self.map_hdr_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px;")
        map_hdr.addWidget(self.map_hdr_lbl)
        map_hdr.addStretch(1)

        # Legend indicators
        def add_legend(color_hex, text):
            dot = QLabel("●", self.content_container)
            dot.setStyleSheet(f"color: {color_hex}; font-size: 11px;")
            lbl = QLabel(text, self.content_container)
            lbl.setStyleSheet("color: #94a3b8; font-size: 11px; margin-right: 8px;")
            map_hdr.addWidget(dot)
            map_hdr.addWidget(lbl)
            return lbl

        add_legend("#10b981", "ext4")
        add_legend("#0ea5e9", "NTFS")
        add_legend("#f59e0b", "FAT32")
        add_legend("#8b5cf6", "Btrfs")
        self.legend_unallocated = add_legend("#64748b", _("Unallocated"))
        map_box.addLayout(map_hdr)

        self.partition_map = PartitionMapWidget(self.content_container)
        map_box.addWidget(self.partition_map)
        c_layout.addLayout(map_box)

        # 2c. Partition Actions Toolbar
        self.toolbar = self._create_toolbar(self.content_container)
        c_layout.addWidget(self.toolbar)

        # 2d. Selected Partition Details Card
        self.part_card = PartitionDetailsCard(self.content_container)
        c_layout.addWidget(self.part_card)

        # 2e. Partition Table Header & Table View
        table_box = QVBoxLayout()
        table_box.setSpacing(8)
        self.t_hdr = QLabel(_("Partition List"), self.content_container)
        self.t_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px;")
        table_box.addWidget(self.t_hdr)

        self.table_view = PartitionTableView(self.content_container)
        self.table_view.setMinimumHeight(150)
        table_box.addWidget(self.table_view)
        c_layout.addLayout(table_box)


        c_layout.addStretch(1)

        scroll.setWidget(self.content_container)
        root.addWidget(scroll, 1)

    def _create_toolbar(self, parent) -> QFrame:
        bar = QFrame(parent)
        bar.setStyleSheet("""
            QFrame {
                background: rgba(30, 41, 59, 0.4);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 4px;
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 7px;
                color: #e2e8f0;
                font-size: 12px;
                font-weight: 600;
                padding: 5px 11px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
                border-color: rgba(255, 255, 255, 0.2);
            }
            QPushButton:disabled {
                background: rgba(255, 255, 255, 0.02);
                border-color: rgba(255, 255, 255, 0.04);
                color: #64748b;
            }
        """)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        # [Yeni Bölüm]
        self.btn_new = QPushButton(_("New Partition"), bar)
        self.btn_new.setIcon(SvgIconHelper.icon("folder_plus", "#38bdf8", 14))
        self.btn_new.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_new.clicked.connect(self._on_action_new)
        lay.addWidget(self.btn_new)

        # [Bölümü Sil]
        self.btn_delete = QPushButton(_("Delete Partition"), bar)
        self.btn_delete.setIcon(SvgIconHelper.icon("trash", "#ef4444", 14))
        self.btn_delete.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_delete.clicked.connect(self._on_action_delete)
        lay.addWidget(self.btn_delete)

        # [Biçimlendir]
        self.btn_format = QPushButton(_("Format"), bar)
        self.btn_format.setIcon(SvgIconHelper.icon("refresh", "#f59e0b", 14))
        self.btn_format.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_format.clicked.connect(self._on_action_format)
        lay.addWidget(self.btn_format)

        # [Boyutlandır]
        self.btn_resize = QPushButton(_("Resize"), bar)
        self.btn_resize.setIcon(SvgIconHelper.icon("sliders", "#a855f7", 14))
        self.btn_resize.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_resize.clicked.connect(self._on_action_resize)
        lay.addWidget(self.btn_resize)

        # [Bağla / Ayır]
        self.btn_mount = QPushButton(_("Mount / Unmount"), bar)
        self.btn_mount.setIcon(SvgIconHelper.icon("folder", "#10b981", 14))
        self.btn_mount.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_mount.clicked.connect(self._on_action_mount)
        lay.addWidget(self.btn_mount)

        lay.addStretch(1)

        # [ISO Yazdır]
        self.btn_iso = QPushButton(_("Flash ISO"), bar)
        self.btn_iso.setIcon(SvgIconHelper.icon("burn", "#0ea5e9", 14))
        self.btn_iso.setStyleSheet("""
            QPushButton {
                background: rgba(2, 132, 199, 0.25);
                border: 1px solid rgba(2, 132, 199, 0.5);
                color: #38bdf8;
                padding: 5px 12px;
            }
            QPushButton:hover {
                background: rgba(2, 132, 199, 0.45);
            }
        """)
        self.btn_iso.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_iso.clicked.connect(self._on_action_flash_iso)
        lay.addWidget(self.btn_iso)

        return bar

    def _connect_signals(self):
        self.sidebar.drive_selected.connect(self._on_drive_selected)
        self.sidebar.refresh_requested.connect(self.refresh_drives)
        self.sidebar.flash_iso_requested.connect(self._on_action_flash_iso)

        self.partition_map.partition_selected.connect(self._on_partition_selected)
        self.table_view.partition_selected.connect(self._on_partition_selected)
        self.table_view.action_requested.connect(self._on_table_action)

    def refresh_drives(self):
        """Scans drives and refreshes the entire view."""
        drives = self.backend.get_drives(force_refresh=True)
        cur_name = self._current_drive.name if self._current_drive else None
        self.sidebar.set_drives(drives, select_drive_name=cur_name)

    def _on_drive_selected(self, drive: DiskDrive):
        self._current_drive = drive
        self.drive_card.set_drive(drive)

        # Select first partition by default
        first_part = drive.partitions[0] if drive.partitions else None
        self._current_partition = first_part

        self.partition_map.set_drive(drive, selected_partition=first_part)
        self.table_view.set_drive(drive, selected_partition=first_part)
        self.part_card.set_partition(first_part)
        self._update_toolbar_state()

    def _on_partition_selected(self, partition: Partition):
        self._current_partition = partition
        self.part_card.set_partition(partition)
        self.partition_map.set_selected_partition(partition)
        self._update_toolbar_state()

    def _update_toolbar_state(self):
        p = self._current_partition
        d = self._current_drive

        if not d:
            self.btn_new.setEnabled(False)
            self.btn_delete.setEnabled(False)
            self.btn_format.setEnabled(False)
            self.btn_resize.setEnabled(False)
            self.btn_mount.setEnabled(False)
            return

        has_unallocated = (d.unallocated_bytes > 10 * 1024 * 1024)
        is_unalloc_selected = (p is not None and p.is_unallocated)

        self.btn_new.setEnabled(has_unallocated or is_unalloc_selected)

        if p and not p.is_unallocated:
            is_sys_root = (p.is_system or p.mount_point == "/")
            self.btn_delete.setEnabled(not is_sys_root)
            self.btn_format.setEnabled(not is_sys_root)
            self.btn_resize.setEnabled(True)
            self.btn_mount.setEnabled(not is_sys_root)
            self.btn_mount.setText(_("Disconnect") if p.is_mounted else _("Mount Partition"))
        else:
            self.btn_delete.setEnabled(False)
            self.btn_format.setEnabled(False)
            self.btn_resize.setEnabled(False)
            self.btn_mount.setEnabled(False)
            self.btn_mount.setText(_("Mount / Unmount"))

    # -------------------------------------------------------------------------
    # Actions & Operations
    # -------------------------------------------------------------------------

    def _on_table_action(self, action_name: str, part: Partition):
        self._current_partition = part
        self._update_toolbar_state()

        if action_name == "new":
            self._on_action_new()
        elif action_name == "delete":
            self._on_action_delete()
        elif action_name == "format":
            self._on_action_format()
        elif action_name == "resize":
            self._on_action_resize()
        elif action_name in ("mount", "unmount"):
            self._on_action_mount()

    def _on_action_new(self):
        if not self._current_drive:
            return
        max_mb = int(self._current_drive.unallocated_bytes / (1024 * 1024))
        if max_mb <= 0:
            VitreAlert.warning(self, _("Insufficient Space"), _("No unallocated space available on this drive to create a new partition."))
            return

        dlg = CreatePartitionDialog(self._current_drive, max_mb, self)
        if dlg.exec() == CreatePartitionDialog.Accepted:
            vals = dlg.get_values()
            ok, msg = self.backend.create_partition(
                self._current_drive.name,
                vals["size_mb"],
                vals["filesystem"],
                vals["label"]
            )
            if ok:
                VitreAlert.information(self, _("Operation Successful"), msg)
                self.refresh_drives()
            else:
                VitreAlert.critical(self, _("Operation Error"), msg)

    def _on_action_delete(self):
        p = self._current_partition
        if not p or p.is_unallocated:
            return
        if p.is_system or p.mount_point == "/":
            VitreAlert.warning(self, _("System Protected"), _("System root partition cannot be deleted!"))
            return

        res = VitreAlert.question(
            self,
            _("Birimi Sil"),
            f"'{p.name}' ({p.label or p.path}) birimini silmek istediğinize emin misiniz?\n\nBu işlem geri alınamaz ve birimdeki tüm veriler kaybolacaktır."
        )
        if res == VitreAlert.Yes:
            ok, msg = self.backend.delete_partition(p.path or p.name)
            if ok:
                VitreAlert.information(self, _("Operation Successful"), msg)
                self.refresh_drives()
            else:
                VitreAlert.critical(self, _("Error"), msg)

    def _on_action_format(self):
        p = self._current_partition
        if not p or p.is_unallocated:
            return
        if p.is_system or p.mount_point == "/":
            VitreAlert.warning(self, _("System Protected"), _("System root partition cannot be formatted!"))
            return

        dlg = FormatPartitionDialog(p, self)
        if dlg.exec() == FormatPartitionDialog.Accepted:
            vals = dlg.get_values()
            ok, msg = self.backend.format_partition(p.path or p.name, vals["filesystem"], vals["label"])
            if ok:
                VitreAlert.information(self, _("Format Successful"), msg)
                self.refresh_drives()
            else:
                VitreAlert.critical(self, _("Error"), msg)

    def _on_action_resize(self):
        p = self._current_partition
        if not p or p.is_unallocated:
            return
        curr_mb = int(p.size_bytes / (1024 * 1024))
        free_mb = int(self._current_drive.unallocated_bytes / (1024 * 1024)) if self._current_drive else 0
        max_mb = curr_mb + free_mb

        dlg = ResizePartitionDialog(p, max_mb, self)
        if dlg.exec() == ResizePartitionDialog.Accepted:
            new_mb = dlg.get_new_size_mb()
            ok, msg = self.backend.resize_partition(p.path or p.name, new_mb)
            if ok:
                VitreAlert.information(self, _("Resize Partition"), msg)
                self.refresh_drives()
            else:
                VitreAlert.critical(self, _("Error"), msg)

    def _on_action_mount(self):
        p = self._current_partition
        if not p or p.is_unallocated:
            return
        if p.is_mounted:
            ok, msg = self.backend.unmount_partition(p.path or p.name)
        else:
            ok, msg = self.backend.mount_partition(p.path or p.name)

        if ok:
            VitreAlert.information(self, _("Mount Status"), msg)
            self.refresh_drives()
        else:
            VitreAlert.critical(self, _("Error"), msg)

    def _on_action_flash_iso(self):
        drives = self.backend.get_drives()
        dlg = FlashIsoDialog(drives, preselected_drive=self._current_drive, theme=self.theme, parent=self)
        dlg.exec()

    def retranslate_ui(self, *args):
        """Retranslates all text strings across child widgets."""
        if hasattr(self, "btn_new") and self.btn_new:
            self.btn_new.setText(_("New Partition"))
        if hasattr(self, "btn_delete") and self.btn_delete:
            self.btn_delete.setText(_("Delete Partition"))
        if hasattr(self, "btn_format") and self.btn_format:
            self.btn_format.setText(_("Format"))
        if hasattr(self, "btn_resize") and self.btn_resize:
            self.btn_resize.setText(_("Resize"))
        if hasattr(self, "btn_mount") and self.btn_mount:
            self.btn_mount.setText(_("Mount / Unmount"))
        if hasattr(self, "btn_iso") and self.btn_iso:
            self.btn_iso.setText(_("Flash ISO"))

        if hasattr(self, "map_hdr_lbl") and self.map_hdr_lbl:
            self.map_hdr_lbl.setText(_("Partition Map"))
        if hasattr(self, "t_hdr") and self.t_hdr:
            self.t_hdr.setText(_("Partition List"))
        if hasattr(self, "legend_unallocated") and self.legend_unallocated:
            self.legend_unallocated.setText("■ " + _("Unallocated Space"))

        if hasattr(self, "sidebar") and self.sidebar:
            self.sidebar.retranslate_ui()
        if hasattr(self, "drive_card") and self.drive_card:
            self.drive_card.retranslate_ui()
        if hasattr(self, "part_card") and self.part_card:
            self.part_card.retranslate_ui()
        if hasattr(self, "table_view") and self.table_view:
            self.table_view.retranslate_ui()


class _DiskmanStandaloneTitleBar(QFrame):
    """Custom titlebar for the standalone VitreDiskmanWindow."""

    def __init__(self, window: 'VitreDiskmanWindow', parent=None):
        super().__init__(parent)
        self.window = window
        self.setFixedHeight(48)
        self.setObjectName("diskmanTitleBar")
        self.setStyleSheet("""
            QFrame#diskmanTitleBar {
                background: rgba(15, 23, 42, 0.7);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.18);
            }
            QPushButton#btnClose:hover {
                background: rgba(239, 68, 68, 0.88);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(6)

        # Icon + Title
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("harddrive", "#38bdf8", 16))
        layout.addWidget(self.icon_lbl)

        self.title_lbl = QLabel(_("Disk Manager"), self)
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #f1f5f9;")
        layout.addWidget(self.title_lbl)

        layout.addStretch(1)

        # Window controls
        self.btn_min = QPushButton(self)
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#ffffff", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(self.window.showMinimized)
        layout.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        self.btn_max = QPushButton(self)
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#ffffff", 12))
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_max.clicked.connect(self.window._toggle_maximize)
        layout.addWidget(self.btn_max, 0, Qt.AlignVCenter)

        self.btn_close = QPushButton(self)
        self.btn_close.setObjectName("btnClose")
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self.window.close)
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self._drag_pos = None

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            event.accept()
        elif event.button() == Qt.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.handle_titlebar_context_menu(gp)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_pos is not None and (event.buttons() & Qt.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_pos
            self.window.move(self.window.pos() + delta)
            self._drag_pos = curr
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.window._toggle_maximize()
            event.accept()


class VitreDiskmanWindow(FrostedGlassMixin, QMainWindow):
    """Standalone Application Window for Vitre Disk Manager."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Disk Manager") + " - Artan Linux")
        self._is_maximized = False
        self._normal_geometry = QRect()
        self.setMinimumSize(1040, 620)
        self.resize(1220, 700)

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        central = QWidget(self)
        central.setObjectName("diskmanCentral")
        central.setStyleSheet("QWidget#diskmanCentral { background: transparent; }")
        vbox = QVBoxLayout(central)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)
        self.setCentralWidget(central)

        self.titlebar = _DiskmanStandaloneTitleBar(self, central)
        vbox.addWidget(self.titlebar)

        self.content_widget = DiskmanContentWidget(parent=self)
        vbox.addWidget(self.content_widget, 1)
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "set_maximized"):
            self.titlebar.set_maximized(self._frosted_is_maximized())


    def showEvent(self, event):
        super().showEvent(event)
        enable_window_blur(self, "vitre-diskman")

    def retranslate_ui(self):
        """Dynamically updates window title and children on locale switch."""
        self.setWindowTitle(_("Disk Manager") + " - Artan Linux")
        if hasattr(self, "titlebar") and self.titlebar:
            self.titlebar.title_lbl.setText(_("Disk Manager"))
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.retranslate_ui()

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.cleanup()
        super().closeEvent(event)



def create_diskman_widget(theme=None) -> DiskmanContentWidget:
    """Factory creating an embedded disk manager widget for VitreWindowContainer."""
    return DiskmanContentWidget(theme=theme)
