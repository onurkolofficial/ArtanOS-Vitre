"""
LinOS Desktop Environment - Screen Brightness Service
Controls backlight brightness via brightnessctl or sysfs.
"""

import subprocess
import shutil
import logging
from ..core.event_bus import bus

logger = logging.getLogger("LinOS.Brightness")


class BrightnessService:
    def __init__(self):
        self._brightness = 75  # 0 - 100
        self._has_brightnessctl = shutil.which("brightnessctl") is not None
        self.refresh()

    @property
    def brightness(self) -> int:
        return self._brightness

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

        bus.emit("brightness_changed", {"brightness": self._brightness})

    def set_brightness(self, value: int, show_osd: bool = True) -> None:
        value = max(5, min(100, value))
        self._brightness = value
        if self._has_brightnessctl:
            try:
                subprocess.run(["brightnessctl", "set", f"{value}%"], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"brightnessctl set error: {e}")

        bus.emit("brightness_changed", {"brightness": self._brightness})
        if show_osd:
            bus.emit("osd_show", {"type": "brightness", "value": self._brightness})


brightness_service = BrightnessService()
