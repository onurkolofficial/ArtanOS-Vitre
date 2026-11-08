# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Main Application Window & Content View
Integrates sidebar, drive overview card, interactive partition map strip,
partition operations toolbar, detailed partition card, and table view.
Derived from VitreWindow for frosted glass aesthetic and smooth lifecycle.
"""

from typing import Optional, List
from PySide6.QtWidgets import QWidget, QScrollArea, QFrame
from PySide6.QtCore import Qt, QSize, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreWindow,
    VitreLayout,
    VitreCard,
    VitreText,
    VitreButton,
    apply_vitre_scrollbar_style,
)
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_diskman.core.models import DiskDrive, Partition, format_bytes
from src.vitre_diskman.controllers.diskman_controller import DiskmanController
from src.vitre_diskman.layouts import (
    DiskmanSidebar,
    DriveOverviewCard,
    PartitionDetailsCard,
    PartitionMapWidget,
    PartitionTableView,
)
from src.vitre_diskman.views.dialogs import (
    CreatePartitionDialog,
    FormatPartitionDialog,
    ResizePartitionDialog,
    FlashIsoDialog,
)


class DiskmanContentWidget(QWidget):
    """
    Main Disk Manager content widget embeddable inside VitreWindowContainer or VitreDiskmanWindow.
    """

    def __init__(self, controller: Optional[DiskmanController] = None, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("diskmanContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.controller = controller or DiskmanController(parent=self)
        self._current_drive: Optional[DiskDrive] = None
        self._current_partition: Optional[Partition] = None

        self._init_ui()
        self._connect_signals()

        # Subscribe to locale switch
        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

        # Initial drive scan
        self.controller.refresh_drives()

    def cleanup(self):
        """Cleanup subscriptions on close."""
        try:
            from src.vitre_locales import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass

    def _init_ui(self):
        root = VitreLayout.horizontal(parent=self, spacing=0, margins=0)

        # 1. Left Sidebar
        self.sidebar = DiskmanSidebar(theme=self.theme, parent=self)
        root.addWidget(self.sidebar, 0)

        # Divider line
        divider = VitreCard(parent=self)
        divider.setFixedWidth(1)
        divider.setStyleSheet("background: rgba(255, 255, 255, 0.08); border: none;")
        root.addWidget(divider, 0)

        # 2. Main Work Area (Scrollable)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")
        apply_vitre_scrollbar_style(scroll)

        self.content_container = QWidget()
        self.content_container.setStyleSheet("background: transparent;")
        c_layout = VitreLayout.vertical(parent=self.content_container, spacing=12, margins=(18, 16, 18, 20))

        # 2a. Drive Overview Card
        self.drive_card = DriveOverviewCard(parent=self.content_container)
        c_layout.addWidget(self.drive_card)

        # 2b. Partition Map Header & Interactive Graphical Strip
        map_box = VitreLayout.vertical(spacing=8)

        map_hdr = VitreLayout.horizontal(spacing=8)
        self.map_hdr_lbl = VitreText(_("Partition Map"), parent=self.content_container)
        self.map_hdr_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px; background: transparent;")
        map_hdr.addWidget(self.map_hdr_lbl)
        map_hdr.addStretch(1)

        def add_legend(color_hex, text):
            dot = VitreText("●", parent=self.content_container)
            dot.setStyleSheet(f"color: {color_hex}; font-size: 11px; background: transparent;")
            lbl = VitreText(text, parent=self.content_container)
            lbl.setStyleSheet("color: #94a3b8; font-size: 11px; margin-right: 8px; background: transparent;")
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
        self.part_card = PartitionDetailsCard(parent=self.content_container)
        c_layout.addWidget(self.part_card)

        # 2e. Partition Table Header & Table View
        table_box = VitreLayout.vertical(spacing=8)
        self.t_hdr = VitreText(_("Partition List"), parent=self.content_container)
        self.t_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px; background: transparent;")
        table_box.addWidget(self.t_hdr)

        self.table_view = PartitionTableView(parent=self.content_container)
        self.table_view.setMinimumHeight(150)
        table_box.addWidget(self.table_view)
        c_layout.addLayout(table_box)

        c_layout.addStretch(1)
        scroll.setWidget(self.content_container)
        root.addWidget(scroll, 1)

    def _create_toolbar(self, parent: QWidget) -> VitreCard:
        bar = VitreCard(parent=parent)
        bar.setStyleSheet("""
            QFrame {
                background: rgba(30, 41, 59, 0.4);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
            }
        """)
        lay = VitreLayout.horizontal(parent=bar, spacing=6, margins=(6, 6, 6, 6))

        # [Yeni Bölüm]
        self.btn_new = VitreButton(text=_("New Partition"), icon_name="folder_plus", variant="ghost", parent=bar)
        self.btn_new.clicked.connect(self._on_action_new)
        lay.addWidget(self.btn_new)

        # [Bölümü Sil]
        self.btn_delete = VitreButton(text=_("Delete Partition"), icon_name="trash", variant="ghost", parent=bar)
        self.btn_delete.clicked.connect(self._on_action_delete)
        lay.addWidget(self.btn_delete)

        # [Biçimlendir]
        self.btn_format = VitreButton(text=_("Format"), icon_name="refresh", variant="ghost", parent=bar)
        self.btn_format.clicked.connect(self._on_action_format)
        lay.addWidget(self.btn_format)

        # [Boyutlandır]
        self.btn_resize = VitreButton(text=_("Resize"), icon_name="sliders", variant="ghost", parent=bar)
        self.btn_resize.clicked.connect(self._on_action_resize)
        lay.addWidget(self.btn_resize)

        # [Bağla / Ayır]
        self.btn_mount = VitreButton(text=_("Mount / Unmount"), icon_name="folder", variant="ghost", parent=bar)
        self.btn_mount.clicked.connect(self._on_action_mount)
        lay.addWidget(self.btn_mount)

        lay.addStretch(1)

        # [ISO Yazdır]
        self.btn_iso = VitreButton(text=_("Flash ISO"), icon_name="burn", variant="accent", parent=bar)
        self.btn_iso.clicked.connect(self._on_action_flash_iso)
        lay.addWidget(self.btn_iso)

        return bar

    def _connect_signals(self):
        # Controller bindings
        self.controller.drives_updated.connect(self._on_drives_updated)
        self.controller.drive_selected.connect(self._on_drive_selected)
        self.controller.partition_selected.connect(self._on_partition_selected)
        self.controller.operation_finished.connect(self._on_operation_finished)

        # Sidebar user interactions
        self.sidebar.drive_selected.connect(self.controller.select_drive)
        self.sidebar.refresh_requested.connect(self.controller.refresh_drives)
        self.sidebar.flash_iso_requested.connect(self._on_action_flash_iso)

        # Map and table user interactions
        self.partition_map.partition_selected.connect(self.controller.select_partition)
        self.table_view.partition_selected.connect(self.controller.select_partition)
        self.table_view.action_requested.connect(self._on_table_action)

    def _on_drives_updated(self, drives: List[DiskDrive]):
        cur_name = self._current_drive.name if self._current_drive else None
        self.sidebar.set_drives(drives, select_drive_name=cur_name)

    def _on_drive_selected(self, drive: Optional[DiskDrive]):
        self._current_drive = drive
        self.drive_card.set_drive(drive)
        first_part = drive.partitions[0] if (drive and drive.partitions) else None
        self._current_partition = first_part
        self.partition_map.set_drive(drive, selected_partition=first_part)
        self.table_view.set_drive(drive, selected_partition=first_part)
        self.part_card.set_partition(first_part)
        self._update_toolbar_state()

    def _on_partition_selected(self, partition: Optional[Partition]):
        self._current_partition = partition
        self.part_card.set_partition(partition)
        self.partition_map.set_selected_partition(partition)
        self._update_toolbar_state()

    def _on_operation_finished(self, ok: bool, msg: str):
        if not ok:
            VitreAlert.critical(self, _("Operation Error"), msg)
        else:
            VitreAlert.information(self, _("Operation Successful"), msg)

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

    def _on_table_action(self, action_name: str, part: Partition):
        self.controller.select_partition(part)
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
            self.controller.create_partition(
                self._current_drive,
                vals["size_mb"] * 1024 * 1024,
                vals["filesystem"],
                vals["label"]
            )

    def _on_action_delete(self):
        p = self._current_partition
        d = self._current_drive
        if not p or not d or p.is_unallocated:
            return
        if p.is_system or p.mount_point == "/":
            VitreAlert.warning(self, _("System Protected"), _("System root partition cannot be deleted!"))
            return

        res = VitreAlert.question(
            self,
            _("Birimi Sil"),
            f"'{p.name}' ({p.label or p.path}) {_('birimini silmek istediğinize emin misiniz? Tüm veriler kaybolacaktır.')}"
        )
        if res == VitreAlert.Yes:
            self.controller.delete_partition(d, p)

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
            self.controller.format_partition(p, vals["filesystem"], vals["label"])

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
            ok, msg = self.controller.backend.resize_partition(p.path or p.name, new_mb)
            if ok:
                VitreAlert.information(self, _("Resize Partition"), msg)
                self.controller.refresh_drives()
            else:
                VitreAlert.critical(self, _("Error"), msg)

    def _on_action_mount(self):
        p = self._current_partition
        if not p or p.is_unallocated:
            return
        if p.is_mounted:
            self.controller.unmount_partition(p)
        else:
            self.controller.mount_partition(p)

    def _on_action_flash_iso(self):
        dlg = FlashIsoDialog(self.controller.drives, preselected_drive=self._current_drive, theme=self.theme, parent=self)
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
            self.legend_unallocated.setText(_("Unallocated"))

        if hasattr(self, "sidebar") and self.sidebar:
            self.sidebar.retranslate_ui()
        if hasattr(self, "drive_card") and self.drive_card:
            self.drive_card.retranslate_ui()
        if hasattr(self, "part_card") and self.part_card:
            self.part_card.retranslate_ui()
        if hasattr(self, "table_view") and self.table_view:
            self.table_view.retranslate_ui()


class VitreDiskmanWindow(VitreWindow):
    """Standalone Application Window for Vitre Disk Manager."""

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Disk Manager"),
            icon="harddrive",
            width=1180,
            height=680,
            min_width=920,
            min_height=560,
            resizable=True,
            parent=parent,
        )
        self.theme = theme
        self.content_widget = DiskmanContentWidget(theme=theme, parent=self)
        self.set_content_widget(self.content_widget)

    @property
    def sidebar(self):
        return self.content_widget.sidebar

    @property
    def controller(self):
        return self.content_widget.controller

    def retranslate_ui(self):
        """Updates window title and child views on locale changes."""
        self.set_title(_("Disk Manager"))
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.retranslate_ui()

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            self.content_widget.cleanup()
        super().closeEvent(event)


def create_diskman_widget(theme=None) -> DiskmanContentWidget:
    """Factory creating an embedded disk manager widget for VitreWindowContainer."""
    return DiskmanContentWidget(theme=theme)
