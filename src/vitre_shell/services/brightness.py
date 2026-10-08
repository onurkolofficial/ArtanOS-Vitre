"""
Vitre Desktop Environment - Screen Brightness & Night Light Service
Controls backlight brightness via brightnessctl or sysfs, and blue-light filter (Night Light) via gammastep / wlsunset.
"""

import subprocess
import shutil
import logging
from pathlib import Path
from typing import Optional
from ..core.event_bus import bus
from ..core.config import config

logger = logging.getLogger("Artan Linux.Brightness")


class BrightnessService:
    def __init__(self):
        self._brightness = int(config.get("display.brightness", 75))
        self._night_light_enabled = bool(config.get("display.nightLight", False))
        self._night_light_temp = int(config.get("display.nightLightTemp", 4500))
        self._hdr_enabled = bool(config.get("display.hdr", False))
        self._hdr_intensity = int(config.get("display.hdrIntensity", 75))
        self._has_brightnessctl = shutil.which("brightnessctl") is not None
        self._has_gammastep = shutil.which("gammastep") is not None
        self._has_wlsunset = shutil.which("wlsunset") is not None
        self._night_process = None
        self.refresh()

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

    def set_brightness(self, value: int, show_osd: bool = True) -> None:
        value = max(5, min(100, value))
        self._brightness = value
        if self._has_brightnessctl:
            try:
                subprocess.run(["brightnessctl", "set", f"{value}%"], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"brightnessctl set error: {e}")
        else:
            # Try sysfs direct write if permitted
            backlight_dir = Path("/sys/class/backlight")
            if backlight_dir.exists():
                for b in backlight_dir.iterdir():
                    try:
                        max_f = b / "max_brightness"
                        cur_f = b / "brightness"
                        if max_f.exists() and cur_f.exists():
                            mx = int(max_f.read_text().strip())
                            target = max(1, int((value / 100) * mx))
                            cur_f.write_text(str(target))
                    except Exception:
                        pass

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

    def set_night_light(self, enabled: bool, temp_k: int = 4500) -> None:
        self._night_light_enabled = bool(enabled)
        self._night_light_temp = int(temp_k)
        config.set("display.nightLight", self._night_light_enabled)
        config.set("display.nightLightTemp", self._night_light_temp)

        if self._night_process:
            try:
                self._night_process.terminate()
                self._night_process = None
            except Exception:
                pass

        if self._night_light_enabled:
            if self._has_gammastep:
                try:
                    self._night_process = subprocess.Popen(["gammastep", "-O", str(temp_k)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception as e:
                    logger.debug(f"gammastep error: {e}")
            elif self._has_wlsunset:
                try:
                    self._night_process = subprocess.Popen(["wlsunset", "-t", str(temp_k)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception as e:
                    logger.debug(f"wlsunset error: {e}")
        else:
            # Reset gamma
            if self._has_gammastep:
                try:
                    subprocess.run(["gammastep", "-x"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception:
                    pass

        bus.emit("night_light_changed", {"enabled": self._night_light_enabled, "temperature": self._night_light_temp})


brightness_service = BrightnessService()

