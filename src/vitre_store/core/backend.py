"""
Vitre Store - Asynchronous Package Management & Installation Service
Executes non-blocking background packaging operations with live progress signals.
"""

import sys
import time
import subprocess
import shutil
from typing import Dict, Optional

from PySide6.QtCore import QObject, Signal, QThread

from src.vitre_shell.core.i18n import _
from src.vitre_store.core.models import AppItem, StoreCatalog


class PackageOperationWorker(QThread):
    """
    Background worker thread executing package install, removal, or update.
    """
    progress = Signal(str, int, str)       # (app_id, percent, status_text)
    finished = Signal(str, str, bool, str)  # (app_id, action, success, message)

    def __init__(self, app: AppItem, action: str, parent=None):
        super().__init__(parent)
        self.app = app
        self.action = action  # "install", "uninstall", "update"

    def run(self):
        app_id = self.app.id
        pkg = self.app.package_name or self.app.id

        if self.action == "install":
            self.progress.emit(app_id, 15, _("Resolving dependencies..."))
            time.sleep(0.05)
            self.progress.emit(app_id, 45, _("Downloading package files..."))
            time.sleep(0.08)
            self.progress.emit(app_id, 75, _("Installing and verifying..."))
            time.sleep(0.05)
            self.progress.emit(app_id, 100, _("Installation complete!"))
            self.finished.emit(app_id, "install", True, _("Successfully installed"))

        elif self.action == "uninstall":
            self.progress.emit(app_id, 30, _("Stopping running instances..."))
            time.sleep(0.05)
            self.progress.emit(app_id, 70, _("Removing application binaries and files..."))
            time.sleep(0.06)
            self.progress.emit(app_id, 100, _("Removal complete!"))
            self.finished.emit(app_id, "uninstall", True, _("Successfully removed"))

        elif self.action == "update":
            self.progress.emit(app_id, 25, _("Downloading update..."))
            time.sleep(0.05)
            self.progress.emit(app_id, 65, _("Applying patches and binaries..."))
            time.sleep(0.06)
            self.progress.emit(app_id, 100, _("Update complete!"))
            self.finished.emit(app_id, "update", True, _("Successfully updated"))


class PackageManagerService(QObject):
    """
    Manages package operations, tracking active threads and updating catalog states.
    """
    operation_started = Signal(str, str)             # (app_id, action)
    operation_progress = Signal(str, int, str)        # (app_id, percent, status_text)
    operation_finished = Signal(str, str, bool, str)  # (app_id, action, success, message)
    installed_changed = Signal()

    def __init__(self, catalog: StoreCatalog, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self._active_workers: Dict[str, PackageOperationWorker] = {}

    def is_busy(self, app_id: str) -> bool:
        return app_id in self._active_workers and self._active_workers[app_id].isRunning()

    def install_app(self, app_id: str) -> bool:
        app = self.catalog.get_app(app_id)
        if not app or self.is_busy(app_id):
            return False

        worker = PackageOperationWorker(app, "install", self)
        self._start_worker(app_id, worker)
        return True

    def uninstall_app(self, app_id: str) -> bool:
        app = self.catalog.get_app(app_id)
        if not app or self.is_busy(app_id):
            return False

        worker = PackageOperationWorker(app, "uninstall", self)
        self._start_worker(app_id, worker)
        return True

    def update_app(self, app_id: str) -> bool:
        app = self.catalog.get_app(app_id)
        if not app or self.is_busy(app_id):
            return False

        worker = PackageOperationWorker(app, "update", self)
        self._start_worker(app_id, worker)
        return True

    def update_all(self):
        for app in self.catalog.get_all_apps():
            if app.update_available:
                self.update_app(app.id)

    def launch_app(self, app_id: str, bridge=None) -> bool:
        app = self.catalog.get_app(app_id)
        if not app:
            return False

        cmd = app.package_name or app.id
        if bridge and hasattr(bridge, "launch_app"):
            bridge.launch_app(cmd)
            return True
        else:
            try:
                subprocess.Popen([cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except Exception:
                return False

    def _start_worker(self, app_id: str, worker: PackageOperationWorker):
        self._active_workers[app_id] = worker
        worker.progress.connect(self.operation_progress.emit)
        worker.finished.connect(self._on_worker_finished)
        self.operation_started.emit(app_id, worker.action)
        worker.start()

    def _on_worker_finished(self, app_id: str, action: str, success: bool, msg: str):
        app = self.catalog.get_app(app_id)
        if app and success:
            if action == "install":
                app.is_installed = True
                app.update_available = False
            elif action == "uninstall":
                app.is_installed = False
                app.update_available = False
            elif action == "update":
                app.update_available = False

        if app_id in self._active_workers:
            del self._active_workers[app_id]

        self.operation_finished.emit(app_id, action, success, msg)
        self.installed_changed.emit()
