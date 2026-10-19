# -*- coding: utf-8 -*-
"""
Vitre Drivers - Driver Operations (APT install/remove/update)
Runs via pkexec apt-get with QThread worker, emits progress signals.
"""

import os
import sys
import time
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import QThread, Signal
from src.vitre_shell.core.i18n import _


@dataclass
class OperationResult:
    success: bool
    message: str
    package: str = ""
    action: str = ""  # install / remove / update


class DriverOperations:
    """High-level helper. Real work delegated to OperationWorker thread."""

    @staticmethod
    def is_apt_available() -> bool:
        return shutil.which("apt-get") is not None

    @staticmethod
    def build_command(package: str, action: str) -> list:
        action = action.lower()
        if action == "install":
            return ["apt-get", "install", "-y", package]
        if action == "remove":
            return ["apt-get", "remove", "-y", package]
        if action == "update":
            # update = install latest candidate
            return ["apt-get", "install", "-y", "--only-upgrade", package]
        if action in ("revert", "downgrade"):
            # eski sürüme dön: allow downgrade
            return ["apt-get", "install", "-y", "--allow-downgrades", package]
        if action == "check":
            return ["apt-get", "update"]
        return ["apt-get", "install", "-y", package]

    @staticmethod
    def dry_run_message(package: str, action: str) -> str:
        return _("[Simulation] {action} {package} — will be executed with pkexec on live system.").format(action=action, package=package)


class OperationWorker(QThread):
    progress = Signal(str)          # log line
    finished_result = Signal(object) # OperationResult

    def __init__(self, package: str, action: str, parent=None):
        super().__init__(parent)
        self.package = package
        self.action = action
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        pkg = self.package
        act = self.action
        # If not Linux or no pkexec/apt, simulate
        if sys.platform == "win32" or not shutil.which("apt-get"):
            for i in range(3):
                if self._cancel:
                    break
                self.progress.emit(_("Simulating: {act} {pkg} ({i}/3)...").format(act=act, pkg=pkg, i=i+1))
                time.sleep(0.5)
            self.progress.emit(DriverOperations.dry_run_message(pkg, act))
            self.finished_result.emit(OperationResult(True, _("Simulation successful"), pkg, act))
            return

        cmd = DriverOperations.build_command(pkg, act)
        # Prefer pkexec if available and not root
        use_pkexec = shutil.which("pkexec") is not None and os.geteuid() != 0
        if use_pkexec:
            cmd = ["pkexec"] + cmd

        self.progress.emit(_("Command: {cmd}").format(cmd=' '.join(cmd)))
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            for line in proc.stdout:
                if self._cancel:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    break
                self.progress.emit(line.rstrip())
            proc.wait(timeout=300)
            if proc.returncode == 0:
                self.finished_result.emit(OperationResult(True, _("{pkg} {act} successful").format(pkg=pkg, act=act), pkg, act))
            else:
                self.finished_result.emit(OperationResult(False, _("{pkg} {act} failed (code {code})").format(pkg=pkg, act=act, code=proc.returncode), pkg, act))
        except Exception as e:
            self.finished_result.emit(OperationResult(False, str(e), pkg, act))
