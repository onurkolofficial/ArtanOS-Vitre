import subprocess
import shutil
import logging
from ..core.event_bus import bus
from .auth_service import auth_service

logger = logging.getLogger("Artan Linux.Session")


class SessionService:
    def __init__(self):
        self._is_locked = False

    @property
    def is_locked(self) -> bool:
        return self._is_locked

    def lock_screen(self) -> None:
        self._is_locked = True
        bus.emit("lock_screen", {"locked": True})

    def unlock_screen(self, password: str = "", username: str = "") -> bool:
        """Validates password via PAM and unlocks screen if authenticated."""
        target_user = username or auth_service.get_current_username()
        ok = auth_service.authenticate(target_user, password)
        if ok:
            self._is_locked = False
            bus.emit("lock_screen", {"locked": False, "username": target_user})
            return True
        return False

    def switch_user(self) -> None:
        """Locks the screen and prompts for user selection or initiates Display Manager switch."""
        logger.info("Switching user session...")
        bus.emit("switch_user", {})
        if shutil.which("dm-tool"):
            subprocess.run(["dm-tool", "switch-to-greeter"], check=False)
        else:
            self.lock_screen()

    def power_off(self) -> None:
        logger.info("Executing System Power Off...")
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "poweroff"], check=False)
        elif shutil.which("poweroff"):
            subprocess.run(["poweroff"], check=False)

    def reboot(self) -> None:
        logger.info("Executing System Reboot...")
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "reboot"], check=False)
        elif shutil.which("reboot"):
            subprocess.run(["reboot"], check=False)

    def suspend(self) -> None:
        logger.info("Executing System Suspend...")
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "suspend"], check=False)

    def logout(self) -> None:
        logger.info("Executing Session Logout...")
        bus.emit("session_logout", {})
        if shutil.which("loginctl"):
            subprocess.run(["loginctl", "terminate-session", "self"], check=False)


session_service = SessionService()
