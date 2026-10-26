# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Package Installation & Removal Engine
Executes elevated apt/dpkg commands with real-time log streaming and progress reporting.
"""

import sys
import time
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QThread, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_debinstaller.core.constants import InstallAction
from src.vitre_debinstaller.data.models.package_model import DebPackage


class InstallWorker(QThread):
    """
    Worker thread that executes package installation, reinstallation, or removal.
    Streams stdout/stderr lines and emits percentage progress.
    """
    started_signal = Signal()
    progress_signal = Signal(int, str)    # (percent: 0-100, status_message)
    log_signal = Signal(str)             # (log_line)
    finished_signal = Signal(bool, str)  # (success, result_message)

    def __init__(
        self,
        package: DebPackage,
        action: str = InstallAction.INSTALL,
        simulate: bool = False,
        is_simulation: bool = False,
        parent=None
    ):
        super().__init__(parent)
        self.package = package
        self.action = action
        self.simulate = simulate or is_simulation or (not sys.platform.startswith("linux"))
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        self.started_signal.emit()
        deb_path = self.package.file_path
        pkg_name = self.package.package_name

        if self.simulate:
            self._run_simulation()
            return

        # Real Linux Execution
        try:
            if self.action in (InstallAction.INSTALL, InstallAction.REINSTALL):
                self._execute_install(deb_path)
            elif self.action == InstallAction.REMOVE:
                self._execute_remove(pkg_name)
            else:
                self.finished_signal.emit(False, _("Unknown action: {action}", action=self.action))
        except Exception as e:
            self.finished_signal.emit(False, str(e))

    def _execute_install(self, deb_path: Path):
        self.progress_signal.emit(10, _("Preparing package installation..."))
        self.log_signal.emit(f"[Vitre] Installing package: {deb_path.name}")

        # Choose best installer: apt-get with pkexec
        if shutil.which("apt-get"):
            cmd = ["pkexec", "apt-get", "install", "-y", "--allow-downgrades", str(deb_path)]
        else:
            cmd = ["pkexec", "dpkg", "-i", str(deb_path)]

        self.log_signal.emit(f"[Command] {' '.join(cmd)}")
        self.progress_signal.emit(25, _("Installing and resolving dependencies..."))

        success, output = self._run_subprocess(cmd)
        if not success and shutil.which("apt-get") and "dpkg" in cmd:
            # Attempt to fix broken dependencies with apt-get -f install
            self.log_signal.emit("[Vitre] Resolving missing dependencies via apt-get -f install...")
            fix_cmd = ["pkexec", "apt-get", "install", "-f", "-y"]
            fix_ok, _ = self._run_subprocess(fix_cmd)
            success = fix_ok

        if success:
            self.progress_signal.emit(100, _("Installation completed successfully!"))
            msg = _("Package '{name}' was installed successfully.", name=self.package.package_name)
            self.finished_signal.emit(True, msg)
        else:
            self.progress_signal.emit(100, _("Installation failed."))
            msg = _("Installation failed. Please review the terminal log for details.")
            self.finished_signal.emit(False, msg)

    def _execute_remove(self, pkg_name: str):
        self.progress_signal.emit(10, _("Preparing package removal..."))
        self.log_signal.emit(f"[Vitre] Removing package: {pkg_name}")

        cmd = ["pkexec", "apt-get", "remove", "-y", pkg_name]
        self.log_signal.emit(f"[Command] {' '.join(cmd)}")
        self.progress_signal.emit(40, _("Removing package files..."))

        success, output = self._run_subprocess(cmd)
        if success:
            self.progress_signal.emit(100, _("Removal completed successfully!"))
            msg = _("Package '{name}' was removed successfully.", name=pkg_name)
            self.finished_signal.emit(True, msg)
        else:
            self.progress_signal.emit(100, _("Removal failed."))
            msg = _("Failed to remove package '{name}'.", name=pkg_name)
            self.finished_signal.emit(False, msg)

    def _run_subprocess(self, cmd: list) -> tuple:
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1
            )
            full_output = []
            pct = 30
            for line in process.stdout:
                if self._cancelled:
                    process.terminate()
                    return False, "Cancelled"
                line_str = line.rstrip()
                full_output.append(line_str)
                self.log_signal.emit(line_str)
                # Parse progress indicators if available
                if "Setting up" in line_str or "Unpacking" in line_str:
                    pct = min(90, pct + 10)
                    self.progress_signal.emit(pct, line_str)

            process.wait()
            return process.returncode == 0, "\n".join(full_output)
        except Exception as e:
            self.log_signal.emit(f"[Error] {e}")
            return False, str(e)

    def _run_simulation(self):
        """Simulation mode for development and testing environments."""
        action_name = "Installing" if self.action != InstallAction.REMOVE else "Removing"
        steps = [
            (15, _("Verifying package archive integrity..."), f"Reading {self.package.package_name}..."),
            (35, _("Checking system dependencies..."), f"Resolving {len(self.package.depends)} dependencies..."),
            (60, _("Unpacking files and binaries..."), f"Extracting {len(self.package.file_list)} files..."),
            (85, _("Configuring package scripts..."), f"Running post-installation trigger for {self.package.package_name}..."),
            (100, _("Operation completed successfully!"), f"Status: OK ({self.package.package_name} {self.package.version})"),
        ]

        self.log_signal.emit(f"=== Vitre Package Installer ({action_name}) ===")
        self.log_signal.emit(f"Package: {self.package.package_name} ({self.package.version})")
        self.log_signal.emit(f"Architecture: {self.package.architecture}")

        for pct, status_msg, log_msg in steps:
            if self._cancelled:
                self.finished_signal.emit(False, _("Operation cancelled by user."))
                return
            time.sleep(0.08)
            self.progress_signal.emit(pct, status_msg)
            self.log_signal.emit(log_msg)

        if self.action == InstallAction.REMOVE:
            msg = _("Package '{name}' was removed successfully.", name=self.package.package_name)
        else:
            msg = _("Package '{name}' was installed successfully.", name=self.package.package_name)
        self.finished_signal.emit(True, msg)
