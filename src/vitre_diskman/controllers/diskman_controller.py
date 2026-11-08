# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Diskman Controller
Central controller coordinating block device detection, partition operations,
and asynchronous worker execution.
"""

from typing import List, Optional
from PySide6.QtCore import QObject, Signal

from src.vitre_diskman.core.models import DiskDrive, Partition, IsoImageInfo, WindowsCustomizationOptions
from src.vitre_diskman.core.backend import DiskManagerBackend, FlashIsoWorker


class DiskmanController(QObject):
    """
    Controller decoupling storage engine and hardware probing from UI widgets.
    """
    drives_updated = Signal(list)
    drive_selected = Signal(object)
    partition_selected = Signal(object)
    operation_started = Signal(str)
    operation_finished = Signal(bool, str)
    flash_progress = Signal(float, float, int, int)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.backend = DiskManagerBackend()
        self.drives: List[DiskDrive] = []
        self.current_drive: Optional[DiskDrive] = None
        self.current_partition: Optional[Partition] = None
        self._flash_worker: Optional[FlashIsoWorker] = None

    def refresh_drives(self):
        """Scans block devices and emits update."""
        self.drives = self.backend.get_drives(force_refresh=True)
        self.drives_updated.emit(self.drives)

        # Maintain or select first drive
        if self.current_drive:
            matched = self.backend.get_drive(self.current_drive.name)
            if matched:
                self.select_drive(matched)
                return
        if self.drives:
            self.select_drive(self.drives[0])
        else:
            self.current_drive = None
            self.current_partition = None
            self.drive_selected.emit(None)
            self.partition_selected.emit(None)

    def select_drive(self, drive: Optional[DiskDrive]):
        self.current_drive = drive
        self.drive_selected.emit(drive)
        if drive and drive.partitions:
            self.select_partition(drive.partitions[0])
        else:
            self.select_partition(None)

    def select_partition(self, partition: Optional[Partition]):
        self.current_partition = partition
        self.partition_selected.emit(partition)

    def mount_partition(self, part: Partition):
        ok, msg = self.backend.mount_partition(part)
        self.operation_finished.emit(ok, msg)
        if ok:
            self.refresh_drives()
        return ok, msg

    def unmount_partition(self, part: Partition):
        ok, msg = self.backend.unmount_partition(part)
        self.operation_finished.emit(ok, msg)
        if ok:
            self.refresh_drives()
        return ok, msg

    def delete_partition(self, drive: DiskDrive, part: Partition):
        ok, msg = self.backend.delete_partition(drive, part)
        self.operation_finished.emit(ok, msg)
        if ok:
            self.refresh_drives()
        return ok, msg

    def format_partition(self, part: Partition, fstype: str, label: str):
        ok, msg = self.backend.format_partition(part, fstype, label)
        self.operation_finished.emit(ok, msg)
        if ok:
            self.refresh_drives()
        return ok, msg

    def create_partition(self, drive: DiskDrive, size_bytes: int, fstype: str, label: str):
        ok, msg = self.backend.create_partition(drive, size_bytes, fstype, label)
        self.operation_finished.emit(ok, msg)
        if ok:
            self.refresh_drives()
        return ok, msg

    def flash_iso(
        self,
        iso_path: str,
        target_dev: str,
        iso_info: Optional[IsoImageInfo] = None,
        win_options: Optional[WindowsCustomizationOptions] = None
    ):
        if self._flash_worker and self._flash_worker.isRunning():
            return False

        self._flash_worker = FlashIsoWorker(
            iso_path=iso_path,
            target_dev=target_dev,
            iso_info=iso_info,
            win_options=win_options,
            parent=self,
        )
        self._flash_worker.progress.connect(self.flash_progress.emit)
        self._flash_worker.finished.connect(self._on_flash_finished)

        self.operation_started.emit("flash")
        self._flash_worker.start()
        return True

    def _on_flash_finished(self, success: bool, message: str):
        self.operation_finished.emit(success, message)
        self._flash_worker = None
        self.refresh_drives()

