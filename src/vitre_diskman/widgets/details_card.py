# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Drive and Partition Details Cards
Renders structured hardware specs, partition filesystem parameters,
capacity metrics, and system status badges.
"""

from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_diskman.models import DiskDrive, Partition, format_bytes


class DriveOverviewCard(QFrame):
    """Card displaying physical disk attributes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("driveOverviewCard")
        self.setStyleSheet(
            "QFrame#driveOverviewCard { "
            "background: rgba(30, 41, 59, 0.45); "
            "border: 1px solid rgba(255, 255, 255, 0.08); "
            "border-radius: 12px; "
            "}"
        )
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Header: Icon + Drive Title + SMART badge
        top = QHBoxLayout()
        top.setSpacing(10)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("harddrive", "#38bdf8", 22))
        self.icon_lbl.setFixedSize(24, 24)
        top.addWidget(self.icon_lbl)

        v = QVBoxLayout()
        v.setSpacing(2)
        self.title_lbl = QLabel("Disk Bilgisi", self)
        self.title_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #f8fafc;")
        v.addWidget(self.title_lbl)

        self.sub_lbl = QLabel("/dev/sda • 0 GB", self)
        self.sub_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        v.addWidget(self.sub_lbl)
        top.addLayout(v, 1)

        self.smart_badge = QLabel("İyi", self)
        self.smart_badge.setStyleSheet(
            "background: rgba(16, 185, 129, 0.15); color: #10b981; "
            "border: 1px solid rgba(16, 185, 129, 0.35); border-radius: 6px; "
            "padding: 3px 10px; font-size: 11px; font-weight: 600;"
        )
        top.addWidget(self.smart_badge)
        layout.addLayout(top)

        # Grid of attributes: Type, Partition Scheme, Total Size, Unallocated
        grid = QGridLayout()
        grid.setContentsMargins(0, 4, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)

        def make_kv(row, col, k_text):
            k = QLabel(k_text, self)
            k.setStyleSheet("font-size: 11px; color: #94a3b8;")
            val = QLabel("-", self)
            val.setStyleSheet("font-size: 12px; font-weight: 600; color: #e2e8f0;")
            grid.addWidget(k, row * 2, col)
            grid.addWidget(val, row * 2 + 1, col)
            return val

        self.val_type = make_kv(0, 0, _("Arayüz / Tip"))
        self.val_table = make_kv(0, 1, _("Bölümleme Tablosu"))
        self.val_total = make_kv(0, 2, _("Toplam Kapasite"))
        self.val_free = make_kv(0, 3, _("Ayrılmamış Alan"))

        layout.addLayout(grid)

    def set_drive(self, drive: Optional[DiskDrive]):
        if not drive:
            self.title_lbl.setText("Sürücü Seçilmedi")
            self.sub_lbl.setText("-")
            return

        icon_name = "usb" if drive.is_removable else "harddrive"
        icon_col = "#10b981" if drive.is_removable else "#38bdf8"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, icon_col, 22))

        self.title_lbl.setText(drive.model)
        self.sub_lbl.setText(f"{drive.path} • {drive.display_size}")

        self.smart_badge.setText(drive.smart_status)
        self.val_type.setText(drive.drive_type)
        self.val_table.setText(drive.partition_table or "GPT")
        self.val_total.setText(drive.display_size)
        self.val_free.setText(format_bytes(drive.unallocated_bytes))


class PartitionDetailsCard(QFrame):
    """Card displaying attributes of the actively selected partition."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("partDetailsCard")
        self.setStyleSheet(
            "QFrame#partDetailsCard { "
            "background: rgba(30, 41, 59, 0.35); "
            "border: 1px solid rgba(255, 255, 255, 0.08); "
            "border-radius: 12px; "
            "}"
        )
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Header
        top = QHBoxLayout()
        top.setSpacing(8)

        self.part_icon = QLabel(self)
        self.part_icon.setPixmap(SvgIconHelper.pixmap("partition", "#38bdf8", 18))
        self.part_icon.setFixedSize(20, 20)
        top.addWidget(self.part_icon)

        self.part_name_lbl = QLabel("Bölüm Seçilmedi", self)
        self.part_name_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #f8fafc;")
        top.addWidget(self.part_name_lbl)

        self.fs_badge = QLabel("ext4", self)
        self.fs_badge.setStyleSheet(
            "background: rgba(56, 189, 248, 0.15); color: #38bdf8; "
            "border: 1px solid rgba(56, 189, 248, 0.3); border-radius: 6px; "
            "padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )
        top.addWidget(self.fs_badge)
        top.addStretch(1)

        self.flags_badge = QLabel("Sistem", self)
        self.flags_badge.setStyleSheet(
            "background: rgba(245, 158, 11, 0.15); color: #f59e0b; "
            "border: 1px solid rgba(245, 158, 11, 0.3); border-radius: 6px; "
            "padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )
        top.addWidget(self.flags_badge)
        layout.addLayout(top)

        # Metadata Grid
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)

        def make_kv(row, col, k_text):
            k = QLabel(k_text, self)
            k.setStyleSheet("font-size: 11px; color: #94a3b8;")
            val = QLabel("-", self)
            val.setStyleSheet("font-size: 12px; font-weight: 600; color: #e2e8f0;")
            grid.addWidget(k, row * 2, col)
            grid.addWidget(val, row * 2 + 1, col)
            return val

        self.val_label = make_kv(0, 0, _("Birim Etiketi"))
        self.val_mount = make_kv(0, 1, _("Bağlama Noktası"))
        self.val_size = make_kv(0, 2, _("Boyut"))
        self.val_used = make_kv(0, 3, _("Kullanılan / Boş"))

        layout.addLayout(grid)

    def set_partition(self, partition: Optional[Partition]):
        if not partition:
            self.part_name_lbl.setText("Bölüm Seçilmedi")
            self.fs_badge.setVisible(False)
            self.flags_badge.setVisible(False)
            self.val_label.setText("-")
            self.val_mount.setText("-")
            self.val_size.setText("-")
            self.val_used.setText("-")
            return

        self.fs_badge.setVisible(True)
        title = partition.label or partition.name if not partition.is_unallocated else "Ayrılmamış Alan"
        self.part_name_lbl.setText(f"{title} ({partition.path or 'Boş Alan'})")
        self.fs_badge.setText(partition.filesystem_display)

        # Flags badge
        if partition.is_system:
            self.flags_badge.setText("Sistem Kökü (/)")
            self.flags_badge.setVisible(True)
        elif partition.is_boot:
            self.flags_badge.setText("Önyükleme (EFI)")
            self.flags_badge.setVisible(True)
        else:
            self.flags_badge.setVisible(False)

        self.val_label.setText(partition.label or "(Etiketsiz)")
        self.val_mount.setText(partition.mount_point or "Bağlı Değil")
        self.val_size.setText(partition.display_size)

        if partition.is_unallocated:
            self.val_used.setText(f"Tümü Boş ({partition.display_size})")
        else:
            self.val_used.setText(f"{partition.display_used} / {partition.display_free} ({partition.usage_percent:.1f}%)")
