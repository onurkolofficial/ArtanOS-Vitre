import os
import subprocess
import shutil
import logging
from ..core.event_bus import bus
from .auth_service import auth_service

logger = logging.getLogger("ArtanOS.Session")

# How long a single power command may block before we move on to the next
# fallback. Power helpers either succeed almost instantly or fail on
# permissions, so a short timeout keeps the UI responsive.
_CMD_TIMEOUT = 8


class SessionService:
    def __init__(self):
        self._is_locked = False

    @property
    def is_locked(self) -> bool:
        return self._is_locked

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _run(argv) -> bool:
        """Runs one command, returning True only when it exits successfully."""
        try:
            proc = subprocess.run(
                argv,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=_CMD_TIMEOUT,
            )
            return proc.returncode == 0
        except Exception as exc:  # FileNotFoundError, TimeoutExpired, ...
            logger.debug("Command failed %s: %s", argv, exc)
            return False

    def _try(self, commands, action: str) -> bool:
        """Tries each argv list in order and returns on the first success.

        A Debian live image ships a passwordless sudo rule for the live
        user, so `sudo -n systemctl ...` is the reliable path. `systemctl`
        on its own only works when polkit already grants the action, and
        the bare binaries are the last resort on non-systemd systems.
        """
        for argv in commands:
            if not argv:
                continue
            if shutil.which(argv[0]) is None:
                continue
            if self._run(argv):
                logger.info("%s succeeded via: %s", action, " ".join(argv))
                return True
        logger.warning("%s failed: no working method among %s", action, commands)
        try:
            bus.emit("power_action_failed", {"action": action})
        except Exception:
            pass
        return False

    def _login1(self, method: str) -> bool:
        """Last-resort D-Bus request to systemd-logind."""
        if shutil.which("dbus-send") is None:
            return False
        return self._run([
            "dbus-send", "--system", "--print-reply",
            "--dest=org.freedesktop.login1",
            "/org/freedesktop/login1",
            f"org.freedesktop.login1.Manager.{method}",
            "boolean:true",
        ])

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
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
            self._run(["dm-tool", "switch-to-greeter"])
        else:
            self.lock_screen()

    def power_off(self) -> None:
        logger.info("Executing System Power Off...")
        self._try([
            ["sudo", "-n", "systemctl", "poweroff", "-i"],
            ["sudo", "-n", "systemctl", "poweroff"],
            ["systemctl", "poweroff", "-i"],
            ["systemctl", "poweroff"],
            ["sudo", "-n", "/usr/sbin/poweroff"],
            ["sudo", "-n", "/sbin/poweroff"],
            ["sudo", "-n", "poweroff"],
            ["sudo", "-n", "/sbin/shutdown", "-h", "now"],
            ["poweroff"],
            ["loginctl", "poweroff"],
        ], "poweroff") or self._login1("PowerOff")

    def reboot(self) -> None:
        logger.info("Executing System Reboot...")
        self._try([
            ["sudo", "-n", "systemctl", "reboot", "-i"],
            ["sudo", "-n", "systemctl", "reboot"],
            ["systemctl", "reboot", "-i"],
            ["systemctl", "reboot"],
            ["sudo", "-n", "/usr/sbin/reboot"],
            ["sudo", "-n", "/sbin/reboot"],
            ["sudo", "-n", "reboot"],
            ["sudo", "-n", "/sbin/shutdown", "-r", "now"],
            ["reboot"],
            ["loginctl", "reboot"],
        ], "reboot") or self._login1("Reboot")

    def suspend(self) -> None:
        logger.info("Executing System Suspend...")
        self._try([
            ["sudo", "-n", "systemctl", "suspend", "-i"],
            ["sudo", "-n", "systemctl", "suspend"],
            ["systemctl", "suspend", "-i"],
            ["systemctl", "suspend"],
            ["loginctl", "suspend"],
        ], "suspend") or self._login1("Suspend")

    def logout(self) -> None:
        logger.info("Executing Session Logout...")
        bus.emit("session_logout", {})
        session_id = os.environ.get("XDG_SESSION_ID", "")
        user = os.environ.get("USER", "")
        commands = []
        if session_id:
            commands.append(["loginctl", "terminate-session", session_id])
        if user:
            commands.append(["loginctl", "terminate-user", user])
        if not self._try(commands, "logout") and user:
            # As a final fallback terminate the session leader so the
            # display manager / greeter can take over again.
            self._run(["pkill", "-TERM", "-u", user])


session_service = SessionService()
