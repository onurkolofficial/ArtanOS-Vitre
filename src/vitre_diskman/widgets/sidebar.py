# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Drives Sidebar
Displays physical disks and removable USB storage devices in categorized
groups with real-time capacity and health indicators.
"""

from typing import List, Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_diskman.models import DiskDrive, format_bytes


class DriveItemWidget(QFrame):
    """Interactive drive card in the sidebar."""
    clicked = Signal(object)

    def __init__(self, drive: DiskDrive, is_selected: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("driveItemCard")
        self.drive = drive
        self._is_selected = is_selected
        self.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self._init_ui()
        self._apply_style()

    def set_selected(self, selected: bool):
        self._is_selected = selected
        self._apply_style()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        # Top row: Icon + Model + Size badge
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        icon_name = "usb" if self.drive.is_removable else "harddrive"
        icon_color = "#38bdf8" if not self.drive.is_removable else "#10b981"
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, icon_color, 20))
        self.icon_lbl.setFixedSize(22, 22)
        top_row.addWidget(self.icon_lbl)

        info_box = QVBoxLayout()
        info_box.setContentsMargins(0, 0, 0, 0)
        info_box.setSpacing(2)

        self.model_lbl = QLabel(self.drive.model, self)
        self.model_lbl.setObjectName("driveItemTitle")
        self.model_lbl.setStyleSheet("font-weight: 600; font-size: 13px; color: #f8fafc; border: none; background: transparent;")
        info_box.addWidget(self.model_lbl)

        self.path_lbl = QLabel(f"{self.drive.path} • {self.drive.drive_type}", self)
        self.path_lbl.setObjectName("driveItemSub")
        self.path_lbl.setStyleSheet("font-size: 11px; color: #94a3b8; border: none; background: transparent;")
        info_box.addWidget(self.path_lbl)

        top_row.addLayout(info_box, 1)

        # Capacity badge
        self.size_badge = QLabel(self.drive.display_size, self)
        self.size_badge.setStyleSheet(
            "background: rgba(255, 255, 255, 0.04); "
            "border: 1px solid rgba(255, 255, 255, 0.06); "
            "color: #cbd5e1; font-size: 11px; font-weight: 600; "
            "padding: 2px 7px; border-radius: 6px;"
        )
        self.size_badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        top_row.addWidget(self.size_badge)

        layout.addLayout(top_row)

        # Bottom row: Usage progress bar
        self.bar_bg = QFrame(self)
        self.bar_bg.setFixedHeight(3)
        self.bar_bg.setStyleSheet("background: rgba(255, 255, 255, 0.04); border: none; border-radius: 1.5px;")
        bar_layout = QHBoxLayout(self.bar_bg)
        bar_layout.setContentsMargins(0, 0, 0, 0)

        self.bar_fill = QFrame(self.bar_bg)
        self.bar_fill.setFixedHeight(3)
        fill_pct = self.drive.usage_percent
        fill_col = "#38bdf8" if fill_pct < 85 else "#ef4444"
        self.bar_fill.setStyleSheet(f"background: {fill_col}; border: none; border-radius: 1.5px;")

        bar_layout.addWidget(self.bar_fill)
        bar_layout.addStretch(1)

        layout.addWidget(self.bar_bg)

    def _apply_style(self):
        if self._is_selected:
            self.setStyleSheet(
                "QFrame#driveItemCard { "
                "background: rgba(56, 189, 248, 0.14); "
                "border: 1px solid rgba(56, 189, 248, 0.45); "
                "border-radius: 10px; "
                "} "
                "QFrame#driveItemCard QLabel { "
                "border: none; "
                "background: transparent; "
                "}"
            )
        else:
            self.setStyleSheet(
                "QFrame#driveItemCard { "
                "background: rgba(255, 255, 255, 0.02); "
                "border: 1px solid rgba(255, 255, 255, 0.04); "
                "border-radius: 10px; "
                "} "
                "QFrame#driveItemCard:hover { "
                "background: rgba(255, 255, 255, 0.05); "
                "border-color: rgba(255, 255, 255, 0.08); "
                "} "
                "QFrame#driveItemCard QLabel { "
                "border: none; "
                "background: transparent; "
                "}"
            )

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.drive)
        super().mousePressEvent(event)


class DiskmanSidebar(QWidget):
    """Sidebar managing the drives list and quick creation actions."""
    drive_selected = Signal(object)
    flash_iso_requested = Signal()
    refresh_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(315)
        self._drives: List[DiskDrive] = []
        self._selected_drive: Optional[DiskDrive] = None
        self._items: List[DriveItemWidget] = []

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 14, 12, 14)
        layout.setSpacing(10)

        # Header Title
        hdr = QHBoxLayout()
        hdr.setContentsMargins(4, 0, 4, 0)
        self.hdr_lbl = QLabel(_("Drives"), self)
        self.hdr_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.5px;")
        hdr.addWidget(self.hdr_lbl)
        hdr.addStretch(1)

        self.btn_refresh = QPushButton(self)
        self.btn_refresh.setFixedSize(26, 26)
        self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", "#94a3b8", 13))
        self.btn_refresh.setIconSize(QSize(13, 13))
        self.btn_refresh.setToolTip(_("Refresh"))

        self.btn_refresh.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_refresh.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 6px; } "
            "QPushButton:hover { background: rgba(255, 255, 255, 0.08); }"
        )
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        hdr.addWidget(self.btn_refresh)
        layout.addLayout(hdr)

        # Scrollable Drive List
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")

        self.list_container = QWidget()
        self.list_container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch(1)

        scroll.setWidget(self.list_container)
        layout.addWidget(scroll, 1)

        # Bottom Tools: "ISO Yazdır / Önyükleme Diski"
        sep = QFrame(self)
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background: rgba(255, 255, 255, 0.04); height: 1px;")
        layout.addWidget(sep)

        self.btn_flash = QPushButton(_("Flash ISO (Bootable USB)"), self)
        self.btn_flash.setFixedHeight(36)
        self.btn_flash.setIcon(SvgIconHelper.icon("burn", "#ffffff", 15))
        self.btn_flash.setIconSize(QSize(15, 15))
        self.btn_flash.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_flash.setStyleSheet(
            "QPushButton { "
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9); "
            "color: #ffffff; font-weight: 600; font-size: 12px; "
            "border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.15); "
            "padding: 0 12px; text-align: center; "
            "} "
            "QPushButton:hover { "
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7); "
            "border-color: rgba(255, 255, 255, 0.3); "
            "} "
            "QPushButton:pressed { background: #075985; }"
        )
        self.btn_flash.clicked.connect(self.flash_iso_requested.emit)
        layout.addWidget(self.btn_flash)

    def retranslate_ui(self):
        """Updates static labels in the sidebar when locale changes."""
        if hasattr(self, "hdr_lbl"):
            self.hdr_lbl.setText(_("Drives"))
        if hasattr(self, "btn_refresh"):
            self.btn_refresh.setToolTip(_("Refresh"))
        if hasattr(self, "btn_flash"):
            self.btn_flash.setText(_("Flash ISO (Bootable USB)"))

    def set_drives(self, drives: List[DiskDrive], select_drive_name: Optional[str] = None):

        """Populates the sidebar with drives."""
        self._drives = drives
        # Clear existing items
        for item in self._items:
            self.list_layout.removeWidget(item)
            item.deleteLater()
        self._items = []

        # Find selection target
        target_drive = None
        if select_drive_name:
            for d in drives:
                if d.name == select_drive_name or d.path == select_drive_name:
                    target_drive = d
                    break
        if not target_drive and drives:
            target_drive = drives[0]

        self._selected_drive = target_drive

        # Insert items before stretch
        for i, drive in enumerate(drives):
            is_sel = (target_drive is not None and drive.name == target_drive.name)
            item = DriveItemWidget(drive, is_selected=is_sel, parent=self.list_container)
            item.clicked.connect(self._on_item_clicked)
            self.list_layout.insertWidget(i, item)
            self._items.append(item)

        if target_drive:
            self.drive_selected.emit(target_drive)

    def _on_item_clicked(self, drive: DiskDrive):
        self._selected_drive = drive
        for it in self._items:
            it.set_selected(it.drive.name == drive.name)
        self.drive_selected.emit(drive)
