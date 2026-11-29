"""
Vitre Store - Asynchronous Package Management & Installation Service
Executes non-blocking background packaging operations with live progress signals.
Supports real Debian APT (.deb) installation via apt-get on Linux,
with a safe simulation fallback on other platforms.
"""

import os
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

    On Linux with apt-get available it performs a real package operation by
    streaming apt-get output and reporting progress. On other platforms it
    falls back to a short simulation so the UI keeps working.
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

        if sys.platform.startswith("linux") and shutil.which("apt-get"):
            self._run_apt(app_id, pkg)
        else:
            self._simulate(app_id, pkg)

    # ------------------------------------------------------------------
    # Real package management via apt-get (Debian / Ubuntu)
    # ------------------------------------------------------------------
    def _run_apt(self, app_id: str, pkg: str):
        env = os.environ.copy()
        env["DEBIAN_FRONTEND"] = "noninteractive"
        env["APT_GET_ASSUME_YES"] = "1"

        if self.action == "install":
            cmd = ["apt-get", "install", "-y", pkg]
        elif self.action == "uninstall":
            cmd = ["apt-get", "remove", "-y", pkg]
        elif self.action == "update":
            cmd = ["apt-get", "install", "--only-upgrade", "-y", pkg]
        else:
            self.finished.emit(app_id, self.action, False, _("Unknown operation"))
            return

        self.progress.emit(app_id, 5, _("Reading package lists..."))

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                env=env,
                bufsize=1,
            )
        except FileNotFoundError:
            self.finished.emit(app_id, self.action, False, _("apt-get not found on this system"))
            return
        except PermissionError:
            self.finished.emit(
                app_id, self.action, False,
                _("Permission denied. Run the store as root/administrator."),
            )
            return
        except OSError as exc:
            self.finished.emit(app_id, self.action, False, str(exc))
            return

        phase = "start"
        pct = 10
        for raw in proc.stdout:
            line = raw.strip()
            if not line:
                continue
            pct, phase = self._apt_phase(line, phase, pct)
            self.progress.emit(app_id, pct, self._status_text(phase))

        rc = proc.wait()

        if rc == 0:
            self.progress.emit(app_id, 100, self._done_text())
            self.finished.emit(app_id, self.action, True, self._success_msg())
        else:
            self.progress.emit(app_id, pct, _("Operation failed"))
            self.finished.emit(
                app_id, self.action, False,
                _("Package manager returned error code {0}.").format(rc),
            )

    def _apt_phase(self, line: str, phase: str, pct: int):
        low = line.lower()
        if phase == "start":
            if "reading package lists" in low or "reading state information" in low:
                return 20, "lists"
        if phase in ("start", "lists"):
            if "building dependency tree" in low or "reading state information" in low:
                return 35, "deps"
        if phase in ("start", "lists", "deps"):
            if "need to get" in low:
                return 50, "download"
        if phase in ("start", "lists", "deps", "download"):
            if low.startswith("get:") or "fetched" in low:
                return min(75, pct + 4), "download"
        if phase in ("start", "lists", "deps", "download"):
            if "unpacking" in low or "preparing to unpack" in low:
                return 85, "install"
        if phase in ("start", "lists", "deps", "download", "install"):
            if "setting up" in low:
                return 95, "setup"
        return pct, phase

    def _status_text(self, phase: str) -> str:
        return {
            "start": _("Reading package lists..."),
            "lists": _("Reading package lists..."),
            "deps": _("Resolving dependencies..."),
            "download": _("Downloading package files..."),
            "install": _("Installing and verifying..."),
            "setup": _("Configuring package..."),
        }.get(phase, _("Working..."))

    def _done_text(self) -> str:
        return {
            "install": _("Installation complete!"),
            "uninstall": _("Removal complete!"),
            "update": _("Update complete!"),
        }.get(self.action, _("Done."))

    def _success_msg(self) -> str:
        return {
            "install": _("Successfully installed {0}.").format(self.app.name),
            "uninstall": _("Successfully removed {0}.").format(self.app.name),
            "update": _("Successfully updated {0}.").format(self.app.name),
        }.get(self.action, _("Operation completed."))

    # ------------------------------------------------------------------
    # Fallback simulation (Windows / macOS / no apt-get)
    # ------------------------------------------------------------------
    def _simulate(self, app_id: str, pkg: str):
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

    def check_for_updates(self):
        self.catalog.check_for_updates()
        self.installed_changed.emit()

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
