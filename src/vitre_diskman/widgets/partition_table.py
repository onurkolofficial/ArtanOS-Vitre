# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Partition Table View
Presents a crisp, styled table displaying each partition on the selected drive
with capacity meters, file systems, mount points, and context actions.
"""

from typing import List, Optional
from PySide6.QtWidgets import (
    QTableWidget, QTableWidgetItem, QHeaderView, QWidget,
    QHBoxLayout, QLabel, QFrame, QMenu
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QAction

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_diskman.models import DiskDrive, Partition, format_bytes


class PartitionTableView(QTableWidget):
    """Compact table for partition enumeration and selection."""
    partition_selected = Signal(object)
    action_requested = Signal(str, object)  # action_name, Partition

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(7)
        self.setHorizontalHeaderLabels([
            _("Device"), _("Label"), _("File System"),
            _("Size"), _("Usage"), _("Mount Point"), _("Status")
        ])

        self._partitions: List[Partition] = []
        self._init_ui()

    def retranslate_ui(self):
        """Updates header labels and row contents when language changes."""
        self.setHorizontalHeaderLabels([
            _("Device"), _("Label"), _("File System"),
            _("Size"), _("Usage"), _("Mount Point"), _("Status")
        ])
        if hasattr(self, "_current_drive") and self._current_drive:
            self.set_drive(self._current_drive, getattr(self, "_current_selected_partition", None))

    def _init_ui(self):

        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectRows)
        self.setSelectionMode(QTableWidget.SingleSelection)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(36)
        self.setFocusPolicy(Qt.NoFocus)

        header = self.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)

        self.setStyleSheet("""
            QTableWidget {
                background: rgba(30, 41, 59, 0.25);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                color: #f1f5f9;
                gridline-color: transparent;
                selection-background-color: rgba(56, 189, 248, 0.2);
            }
            QTableWidget::item {
                padding: 6px 10px;
                border-bottom: 1px solid rgba(255, 255, 255, 0.04);
            }
            QTableWidget::item:selected {
                background: rgba(56, 189, 248, 0.22);
                color: #ffffff;
            }
            QHeaderView::section {
                background: rgba(15, 23, 42, 0.6);
                color: #94a3b8;
                font-weight: 600;
                font-size: 11px;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                padding: 7px 10px;
                border: none;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)

        self.itemSelectionChanged.connect(self._on_selection_changed)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    def set_drive(self, drive: Optional[DiskDrive], selected_partition: Optional[Partition] = None):
        """Populates the table with partitions from the given drive."""
        self._current_drive = drive
        self._current_selected_partition = selected_partition
        self.clearContents()
        if not drive:
            self.setRowCount(0)
            self._partitions = []
            return

        self._partitions = drive.get_layout_slices()
        self.setRowCount(len(self._partitions))

        selected_row = -1
        for row, p in enumerate(self._partitions):
            # 0. Device name
            dev_text = p.path or p.name if not p.is_unallocated else _("Unallocated")
            item_dev = QTableWidgetItem(dev_text)
            item_dev.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            if p.is_unallocated:
                item_dev.setForeground(QColor(148, 163, 184))
            self.setItem(row, 0, item_dev)

            # 1. Label
            item_lbl = QTableWidgetItem(p.label or "-")
            item_lbl.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.setItem(row, 1, item_lbl)

            # 2. Filesystem
            item_fs = QTableWidgetItem(p.filesystem_display)
            item_fs.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.setItem(row, 2, item_fs)

            # 3. Size
            item_sz = QTableWidgetItem(p.display_size)
            item_sz.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.setItem(row, 3, item_sz)

            # 4. Usage
            if p.is_unallocated:
                usage_str = _("Free")
            else:
                usage_str = f"{p.display_used} ({p.usage_percent:.0f}%)"
            item_usage = QTableWidgetItem(usage_str)
            item_usage.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.setItem(row, 4, item_usage)

            # 5. Mount point
            item_mnt = QTableWidgetItem(p.mount_point or "-")
            item_mnt.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.setItem(row, 5, item_mnt)

            # 6. Status / Flags
            flags = []
            if p.is_system:
                flags.append(_("System"))
            if p.is_boot:
                flags.append(_("Boot"))
            if p.is_mounted:
                flags.append(_("Connected"))
            if p.read_only:
                flags.append(_("Read-Only"))
            status_text = ", ".join(flags) if flags else (_("Unallocated") if p.is_unallocated else _("Ready"))
            item_stat = QTableWidgetItem(status_text)
            item_stat.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.setItem(row, 6, item_stat)

            if selected_partition and (
                (selected_partition.path and selected_partition.path == p.path) or
                (selected_partition.name and selected_partition.name == p.name)
            ):
                selected_row = row

        if selected_row >= 0:
            self.selectRow(selected_row)
        elif self.rowCount() > 0:
            self.selectRow(0)

    def _on_selection_changed(self):
        rows = self.selectionModel().selectedRows()
        if rows:
            row = rows[0].row()
            if 0 <= row < len(self._partitions):
                self.partition_selected.emit(self._partitions[row])

    def _show_context_menu(self, pos):
        item = self.itemAt(pos)
        if not item:
            return
        row = item.row()
        if row < 0 or row >= len(self._partitions):
            return

        part = self._partitions[row]
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background: #0f172a;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 4px;
                color: #f8fafc;
            }
            QMenu::item {
                padding: 6px 14px;
                border-radius: 6px;
            }
            QMenu::item:selected {
                background: #0284c7;
            }
        """)

        if part.is_unallocated:
            act_new = menu.addAction(_("Create New Partition..."))
            act_new.triggered.connect(lambda: self.action_requested.emit("new", part))
        else:
            if part.is_mounted:
                act_umount = menu.addAction(_("Unmount (Detach)"))
                act_umount.triggered.connect(lambda: self.action_requested.emit("unmount", part))
            else:
                act_mount = menu.addAction(_("Mount Partition"))
                act_mount.triggered.connect(lambda: self.action_requested.emit("mount", part))

            menu.addSeparator()

            act_format = menu.addAction(_("Format..."))
            act_format.triggered.connect(lambda: self.action_requested.emit("format", part))

            act_resize = menu.addAction(_("Resize..."))
            act_resize.triggered.connect(lambda: self.action_requested.emit("resize", part))

            menu.addSeparator()

            act_del = menu.addAction(_("Birimi Sil"))
            act_del.triggered.connect(lambda: self.action_requested.emit("delete", part))

        menu.exec(self.mapToGlobal(pos))
