"""
LinOS Desktop Environment - Audio Service
Interfaces with PipeWire (wpctl), PulseAudio (pamixer / pulsectl), or provides mock for testing.
"""

import subprocess
import shutil
import logging
from ..core.event_bus import bus

logger = logging.getLogger("LinOS.Audio")


class AudioService:
    def __init__(self):
        self._volume = 65
        self._muted = False
        self._sink_name = "Default Output"
        self._has_wpctl = shutil.which("wpctl") is not None
        self._has_pamixer = shutil.which("pamixer") is not None
        self.refresh()

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def is_muted(self) -> bool:
        return self._muted

    @property
    def sink_name(self) -> str:
        return self._sink_name

    def refresh(self) -> None:
        if self._has_wpctl:
            try:
                out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True, timeout=1.0)
                # Output format: "Volume: 0.65 [MUTED]" or "Volume: 0.65"
                parts = out.strip().split()
                if len(parts) >= 2 and parts[0] == "Volume:":
                    self._volume = int(float(parts[1]) * 100)
                    self._muted = "[MUTED]" in out
                    bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
                    return
            except Exception as e:
                logger.debug(f"wpctl query error: {e}")

        if self._has_pamixer:
            try:
                vol_out = subprocess.check_output(["pamixer", "--get-volume"], text=True, timeout=1.0).strip()
                mute_out = subprocess.check_output(["pamixer", "--get-mute"], text=True, timeout=1.0).strip()
                self._volume = int(vol_out)
                self._muted = (mute_out.lower() == "true")
                bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
                return
            except Exception as e:
                logger.debug(f"pamixer query error: {e}")

    def set_volume(self, value: int, show_osd: bool = True) -> None:
        value = max(0, min(150, value))
        self._volume = value
        if self._has_wpctl:
            try:
                subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{value / 100:.2f}"], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to set volume via wpctl: {e}")
        elif self._has_pamixer:
            try:
                subprocess.run(["pamixer", "--set-volume", str(value)], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to set volume via pamixer: {e}")

        bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
        if show_osd:
            bus.emit("osd_show", {"type": "volume", "value": self._volume, "muted": self._muted})

    def toggle_mute(self, show_osd: bool = True) -> None:
        self._muted = not self._muted
        if self._has_wpctl:
            try:
                subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to toggle mute via wpctl: {e}")
        elif self._has_pamixer:
            try:
                subprocess.run(["pamixer", "-t"], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to toggle mute via pamixer: {e}")

        bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
        if show_osd:
            bus.emit("osd_show", {"type": "volume", "value": self._volume, "muted": self._muted})


audio_service = AudioService()
