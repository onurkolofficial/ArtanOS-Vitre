"""
LinOS Desktop Environment - Session & Power Service
Interfaces with systemd-logind / systemctl for power actions and screen locking.
"""

import subprocess
import shutil
import logging
from ..core.event_bus import bus

logger = logging.getLogger("LinOS.Session")


class SessionService:
    def __init__(self):
        self._is_locked = False

    @property
    def is_locked(self) -> bool:
        return self._is_locked

    def lock_screen(self) -> None:
        self._is_locked = True
        bus.emit("lock_screen", {"locked": True})

    def unlock_screen(self, password: str = "") -> bool:
        # In a full PAM setup, verify against PAM. For testing/demo, accept password or empty
        self._is_locked = False
        bus.emit("lock_screen", {"locked": False})
        return True

    def power_off(self) -> None:
        logger.info("Executing System Power Off...")
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "poweroff"], check=False)

    def reboot(self) -> None:
        logger.info("Executing System Reboot...")
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "reboot"], check=False)

    def suspend(self) -> None:
        logger.info("Executing System Suspend...")
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "suspend"], check=False)

    def logout(self) -> None:
        logger.info("Executing Session Logout...")
        if shutil.which("loginctl"):
            subprocess.run(["loginctl", "terminate-session", "self"], check=False)
        bus.emit("session_logout", {})


session_service = SessionService()
