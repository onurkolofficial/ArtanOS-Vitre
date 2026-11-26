# -*- coding: utf-8 -*-
"""
Vitre Installer - Orchestration Controller (InstallerController)
Coordinates state transitions, step validation, disk probing, and asynchronous
installation worker lifecycle between views and core engine.
"""

from typing import List, Optional
from PySide6.QtCore import QObject, Signal

from src.vitre_diskman.core.models import DiskDrive
from src.vitre_installer.core.models import InstallConfig
from src.vitre_installer.core.engine import InstallerBackend, InstallationWorker


class InstallerController(QObject):
    """Central controller bridging VitreInstallerWindow views and InstallerBackend."""
    disks_updated = Signal(list)
    install_started = Signal()
    install_progress = Signal(float, str)
    install_phase_changed = Signal(int)
    install_log_line = Signal(str)
    install_succeeded = Signal(str)
    install_failed = Signal(str)

    def __init__(self, config: Optional[InstallConfig] = None, simulate: bool = False, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.cfg = config or InstallConfig()
        self.simulate = simulate
        self.backend = InstallerBackend()
        self.worker: Optional[InstallationWorker] = None
        self._is_installing = False

    @property
    def is_installing(self) -> bool:
        return self._is_installing

    def refresh_disks(self, force: bool = False) -> List[DiskDrive]:
        drives = self.backend.get_candidate_disks(force_refresh=force)
        self.disks_updated.emit(drives)
        return drives

    def apply_keyboard_layout(self, layout: str, variant: str = ""):
        self.backend.apply_live_keyboard_layout(layout, variant)

    def start_installation(self):
        if self._is_installing:
            return
        self._is_installing = True
        self.install_started.emit()

        self.worker = InstallationWorker(self.cfg, simulate=self.simulate, parent=self)
        self.worker.progress.connect(self.install_progress.emit)
        self.worker.phase_changed.connect(self.install_phase_changed.emit)
        self.worker.log_line.connect(self.install_log_line.emit)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.start()

    def _on_worker_finished(self, ok: bool, msg: str):
        self._is_installing = False
        if ok:
            self.install_succeeded.emit(msg)
        else:
            self.install_failed.emit(msg)

    def switch_to_live_session(self):
        if not self._is_installing:
            self.backend.switch_to_live_session()

    def reboot_system(self):
        self.backend.reboot_system()

    def poweroff_system(self):
        self.backend.poweroff_system()
