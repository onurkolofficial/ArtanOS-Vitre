"""
Vitre Desktop Environment - Screen Brightness & Night Light Service
Controls backlight brightness via brightnessctl or sysfs, and blue-light filter (Night Light) via gammastep / wlsunset.
"""

import subprocess
import shutil
import logging
from pathlib import Path
from typing import Optional, List
from ..core.event_bus import bus
from ..core.config import config

logger = logging.getLogger("ArtanOS.Brightness")


class BrightnessService:
    def __init__(self):
        self._brightness = int(config.get("display.brightness", 100))
        self._night_light_enabled = bool(config.get("display.nightLight", False))
        self._night_light_temp = int(config.get("display.nightLightTemp", 4500))
        self._hdr_enabled = bool(config.get("display.hdr", False))
        self._hdr_intensity = int(config.get("display.hdrIntensity", 75))
        self._has_brightnessctl = shutil.which("brightnessctl") is not None
        self._has_gammastep = shutil.which("gammastep") is not None
        self._has_wlsunset = shutil.which("wlsunset") is not None
        self._night_process = None
        self.refresh()
        try:
            config.subscribe(self._on_config_changed)
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value) -> None:
        if key_path == "display.brightness":
            try:
                new_val = max(5, min(100, int(value)))
            except Exception:
                return
            if new_val != self._brightness:
                self._brightness = new_val
                bus.emit("brightness_changed", {"brightness": self._brightness})
        elif key_path == "display.nightLight":
            new_on = bool(value)
            if new_on != self._night_light_enabled:
                self._night_light_enabled = new_on
                self._sync_night_light_process()
                bus.emit("night_light_changed", {"enabled": self._night_light_enabled, "temperature": self._night_light_temp})
        elif key_path == "display.nightLightTemp":
            try:
                new_temp = int(value)
            except Exception:
                return
            if new_temp != self._night_light_temp:
                self._night_light_temp = new_temp
                if self._night_light_enabled:
                    self._sync_night_light_process()
                bus.emit("night_light_changed", {"enabled": self._night_light_enabled, "temperature": self._night_light_temp})
        elif key_path == "display.hdr":
            new_hdr = bool(value)
            if new_hdr != self._hdr_enabled:
                self._hdr_enabled = new_hdr
                bus.emit("hdr_changed", {"enabled": self._hdr_enabled, "intensity": self._hdr_intensity})
        elif key_path == "display.hdrIntensity":
            try:
                new_int = max(10, min(100, int(value)))
            except Exception:
                return
            if new_int != self._hdr_intensity:
                self._hdr_intensity = new_int
                bus.emit("hdr_changed", {"enabled": self._hdr_enabled, "intensity": self._hdr_intensity})

    @property
    def brightness(self) -> int:
        return self._brightness

    @property
    def night_light_enabled(self) -> bool:
        return self._night_light_enabled

    @property
    def night_light_temp(self) -> int:
        return self._night_light_temp

    def refresh(self) -> None:
        if self._has_brightnessctl:
            try:
                out = subprocess.check_output(["brightnessctl", "get"], text=True, timeout=1.0).strip()
                max_out = subprocess.check_output(["brightnessctl", "max"], text=True, timeout=1.0).strip()
                if out.isdigit() and max_out.isdigit() and int(max_out) > 0:
                    self._brightness = int((int(out) / int(max_out)) * 100)
                    bus.emit("brightness_changed", {"brightness": self._brightness})
                    return
            except Exception as e:
                logger.debug(f"brightnessctl query error: {e}")

        # Check /sys/class/backlight
        backlight_dir = Path("/sys/class/backlight")
        if backlight_dir.exists():
            for b in backlight_dir.iterdir():
                try:
                    cur_f = b / "brightness"
                    max_f = b / "max_brightness"
                    if cur_f.exists() and max_f.exists():
                        cur = int(cur_f.read_text().strip())
                        mx = int(max_f.read_text().strip())
                        if mx > 0:
                            self._brightness = int((cur / mx) * 100)
                            bus.emit("brightness_changed", {"brightness": self._brightness})
                            return
                except Exception:
                    pass

        bus.emit("brightness_changed", {"brightness": self._brightness})

    @staticmethod
    def _run_command(command: List[str], timeout: float = 1.0) -> bool:
        """Runs a command and reports success by exit status (not by exception)."""
        try:
            result = subprocess.run(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=timeout,
            )
            return result.returncode == 0
        except Exception:
            return False

    def _apply_command(self, command: List[str]) -> bool:
        """Applies a backlight command, preferring the unprivileged path.

        ``brightnessctl`` normally works through a udev rule for the video
        group or a setuid helper; ``sudo -n`` is only a last resort.  The old
        code tried sudo first and, because a failed sudo returns non-zero
        instead of raising, never reached the plain command, so the panel
        brightness never changed while the OSD did.
        """
        if self._run_command(command):
            return True
        if shutil.which("sudo"):
            if self._run_command(["sudo", "-n"] + command):
                return True
        logger.debug("Brightness command failed: %s", " ".join(command))
        return False

    def _write_sysfs_brightness(self, value: int) -> bool:
        """Writes the backlight directly through sysfs when permitted."""
        backlight_dir = Path("/sys/class/backlight")
        if not backlight_dir.exists():
            return False
        wrote = False
        for b in backlight_dir.iterdir():
            try:
                max_f = b / "max_brightness"
                cur_f = b / "brightness"
                if max_f.exists() and cur_f.exists():
                    mx = int(max_f.read_text().strip())
                    target = max(1, int((value / 100) * mx))
                    cur_f.write_text(str(target))
                    wrote = True
            except Exception:
                pass
        return wrote

    def set_brightness(self, value: int, show_osd: bool = True) -> None:
        value = max(5, min(100, value))
        self._brightness = value
        applied = False
        if self._has_brightnessctl:
            applied = self._apply_command(["brightnessctl", "set", f"{value}%"])
        if not applied:
            # sysfs is a valid fallback when brightnessctl is missing or lacks
            # permission (and it is the only option on minimal images).
            self._write_sysfs_brightness(value)

        config.set("display.brightness", self._brightness)
        bus.emit("brightness_changed", {"brightness": self._brightness})
        if show_osd:
            bus.emit("osd_show", {"type": "brightness", "value": self._brightness})

    @property
    def hdr_enabled(self) -> bool:
        return self._hdr_enabled

    @property
    def hdr_intensity(self) -> int:
        return self._hdr_intensity

    def set_hdr_intensity(self, value: int) -> None:
        self._hdr_intensity = max(10, min(100, int(value)))
        config.set("display.hdrIntensity", self._hdr_intensity)
        bus.emit("hdr_changed", {"enabled": self._hdr_enabled, "intensity": self._hdr_intensity})

    def set_hdr(self, enabled: bool) -> None:
        self._hdr_enabled = bool(enabled)
        config.set("display.hdr", self._hdr_enabled)
        bus.emit("hdr_changed", {"enabled": self._hdr_enabled, "intensity": self._hdr_intensity})

    def _sync_night_light_process(self) -> None:
        """Starts or stops the optional external gamma helper for the current state."""
        if self._night_process:
            try:
                self._night_process.terminate()
            except Exception:
                pass
            self._night_process = None

        if self._night_light_enabled:
            if self._has_gammastep:
                try:
                    self._night_process = subprocess.Popen(
                        ["gammastep", "-O", str(self._night_light_temp)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )
                    return
                except Exception as e:
                    logger.debug(f"gammastep error: {e}")
            if self._has_wlsunset:
                try:
                    self._night_process = subprocess.Popen(
                        ["wlsunset", "-t", str(self._night_light_temp)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )
                    return
                except Exception as e:
                    logger.debug(f"wlsunset error: {e}")
            # The shell's NightLightOverlay is the primary filter on ArtanOS;
            # gamma helpers are optional fallbacks.
            logger.debug("Night light overlay active; no external gamma helper available.")
            return

        # Disabled: reset gamma left behind by a previously running helper.
        if self._has_gammastep:
            try:
                subprocess.run(["gammastep", "-x"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.0)
            except Exception:
                pass
        if self._has_wlsunset:
            try:
                subprocess.run(["wlsunset", "-x"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.0)
            except Exception:
                pass

    def apply_night_light(self, enabled: bool, temp_k: Optional[int] = None, persist: bool = True) -> None:
        """
        Applies the Night Light state and updates the gamma helper immediately.

        ``persist=False`` is used when the shell receives an IPC command after the
        Settings process has already written the canonical configuration.
        """
        self._night_light_enabled = bool(enabled)
        if temp_k is not None:
            self._night_light_temp = int(temp_k)

        if persist:
            config.set("display.nightLight", self._night_light_enabled)
            config.set("display.nightLightTemp", self._night_light_temp)

        self._sync_night_light_process()
        bus.emit("night_light_changed", {"enabled": self._night_light_enabled, "temperature": self._night_light_temp})

    def set_night_light(self, enabled: bool, temp_k: Optional[int] = None) -> None:
        self.apply_night_light(enabled, temp_k, persist=True)


brightness_service = BrightnessService()

