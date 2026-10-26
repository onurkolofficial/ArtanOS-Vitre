# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Application Controller (DebInstallerController)
Coordinates Debian package parsing, installation/removal workers, history tracking, and state events.
"""

from pathlib import Path
from typing import Optional, Union, List

from PySide6.QtCore import QObject, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_debinstaller.core.constants import InstallAction, DebStatus
from src.vitre_debinstaller.core.extractor import DebExtractor
from src.vitre_debinstaller.core.installer import InstallWorker
from src.vitre_debinstaller.data.models.package_model import DebPackage
from src.vitre_debinstaller.data.storage.installer_storage import (
    DebInstallerStorage, deb_installer_storage
)


class DebInstallerController(QObject):
    """
    Core Controller for Vitre Package Installer.
    Decouples UI views from background operations and storage.
    """
    package_loaded = Signal(object)             # (DebPackage)
    package_cleared = Signal()
    operation_started = Signal(str)             # (action)
    operation_progress = Signal(int, str)       # (percent, status_message)
    operation_log = Signal(str)                # (log_line)
    operation_finished = Signal(bool, str)     # (success, result_message)
    error_occurred = Signal(str)               # (error_message)

    def __init__(
        self,
        storage: Optional[DebInstallerStorage] = None,
        parent: Optional[QObject] = None
    ):
        super().__init__(parent)
        self.storage = storage or deb_installer_storage
        self.current_package: Optional[DebPackage] = None
        self._current_worker: Optional[InstallWorker] = None

    @property
    def is_busy(self) -> bool:
        """Indicates if an installation or removal job is actively running."""
        return self._current_worker is not None and self._current_worker.isRunning()

    def load_package(self, path: Union[str, Path]) -> Optional[DebPackage]:
        """Inspects and loads a .deb file."""
        p = Path(path).resolve()
        if not p.exists() or not p.is_file():
            err = _("Package file not found: {file}", file=str(p))
            self.error_occurred.emit(err)
            return None

        try:
            pkg = DebExtractor.parse_deb(p)
            self.current_package = pkg
            self.storage.add_recent_package(p)
            self.package_loaded.emit(pkg)
            return pkg
        except Exception as e:
            err = _("Could not read package '{file}': {error}", file=p.name, error=str(e))
            self.error_occurred.emit(err)
            return None

    def clear_package(self) -> None:
        """Clears active package and returns to drop zone state."""
        self.current_package = None
        self.package_cleared.emit()

    def start_install(self, simulate_override: Optional[bool] = None) -> bool:
        """Initiates package installation or upgrade based on current status."""
        if not self.current_package:
            return False
        action = InstallAction.INSTALL if self.current_package.status == DebStatus.NOT_INSTALLED else InstallAction.REINSTALL
        return self.start_operation(action, simulate_override=simulate_override)

    def start_remove(self, simulate_override: Optional[bool] = None) -> bool:
        """Initiates package removal."""
        return self.start_operation(InstallAction.REMOVE, simulate_override=simulate_override)

    def start_operation(self, action: str, simulate_override: Optional[bool] = None) -> bool:
        """Executes an operation asynchronously."""
        if self.is_busy:
            return False
        if not self.current_package:
            return False

        simulate = simulate_override if simulate_override is not None else bool(self.storage.get("simulate_mode", False))

        self._current_worker = InstallWorker(
            package=self.current_package,
            action=action,
            simulate=simulate,
            parent=self
        )

        self._current_worker.started_signal.connect(lambda: self.operation_started.emit(action))
        self._current_worker.progress_signal.connect(self._on_worker_progress)
        self._current_worker.log_signal.connect(self._on_worker_log)
        self._current_worker.finished_signal.connect(self._on_worker_finished)

        self._current_worker.start()
        return True

    def cancel_operation(self) -> None:
        """Requests cancellation of running worker."""
        if self._current_worker and self._current_worker.isRunning():
            self._current_worker.cancel()

    def _on_worker_progress(self, pct: int, msg: str) -> None:
        self.operation_progress.emit(pct, msg)

    def _on_worker_log(self, line: str) -> None:
        self.operation_log.emit(line)

    def _on_worker_finished(self, success: bool, msg: str) -> None:
        if self.current_package and success and self._current_worker:
            if self._current_worker.action == InstallAction.REMOVE:
                self.current_package.status = DebStatus.NOT_INSTALLED
                self.current_package.installed_version = None
            else:
                self.current_package.status = DebStatus.INSTALLED_SAME
                self.current_package.installed_version = self.current_package.version

        self.operation_finished.emit(success, msg)

    def launch_installed_application(self) -> bool:
        """Attempts to launch installed application desktop file."""
        if not self.current_package or not self.current_package.desktop_entry:
            return False
        try:
            from src.vitre_files.operations import FileOperations
            FileOperations.open_item(Path(self.current_package.desktop_entry))
            return True
        except Exception:
            return False

    def get_recent_packages(self) -> List[Path]:
        """Returns existing recent packages from storage."""
        raw_list = self.storage.get("recent_packages", [])
        valid: List[Path] = []
        for r in raw_list:
            p = Path(r)
            if p.exists() and p.is_file():
                valid.append(p)
        return valid
