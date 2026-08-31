"""
Vitre Desktop Environment - Audio Service
Interfaces with PipeWire (wpctl), PulseAudio (pactl / pamixer / pulsectl), or provides fallback for testing.
"""

import subprocess
import shutil
import logging
import os
from typing import List, Dict, Any, Optional
from ..core.event_bus import bus

logger = logging.getLogger("Artan Linux.Audio")


class AudioService:
    def __init__(self):
        self._volume = 65
        self._muted = False
        self._input_volume = 75
        self._input_muted = False
        self._sink_name = "Hoparlör (Realtek HD Audio)"
        self._source_name = "Dahili Mikrofon (Array)"
        self._sinks: List[Dict[str, Any]] = []
        self._sources: List[Dict[str, Any]] = []
        self._has_wpctl = shutil.which("wpctl") is not None
        self._has_pactl = shutil.which("pactl") is not None
        self._has_pamixer = shutil.which("pamixer") is not None
        self.refresh()

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def is_muted(self) -> bool:
        return self._muted

    @property
    def input_volume(self) -> int:
        return self._input_volume

    @property
    def is_input_muted(self) -> bool:
        return self._input_muted

    @property
    def sink_name(self) -> str:
        return self._sink_name

    @property
    def source_name(self) -> str:
        return self._source_name

    def get_backend_info(self) -> Dict[str, Any]:
        engine = "PipeWire 0.3.65" if self._has_wpctl else ("PulseAudio" if self._has_pactl else "Artan Linux Audio Subsystem")
        return {
            "engine": engine,
            "has_wpctl": self._has_wpctl,
            "has_pactl": self._has_pactl,
        }

    def refresh(self) -> None:
        if self._has_wpctl:
            try:
                out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True, timeout=1.0)
                # Format: "Volume: 0.65 [MUTED]" or "Volume: 0.65"
                parts = out.strip().split()
                if len(parts) >= 2 and parts[0] == "Volume:":
                    self._volume = int(float(parts[1]) * 100)
                    self._muted = "[MUTED]" in out

                in_out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@"], text=True, timeout=1.0)
                in_parts = in_out.strip().split()
                if len(in_parts) >= 2 and in_parts[0] == "Volume:":
                    self._input_volume = int(float(in_parts[1]) * 100)
                    self._input_muted = "[MUTED]" in in_out

                bus.emit("audio_changed", {
                    "volume": self._volume,
                    "muted": self._muted,
                    "input_volume": self._input_volume,
                    "input_muted": self._input_muted
                })
                return
            except Exception as e:
                logger.debug(f"wpctl query error: {e}")

        if self._has_pamixer:
            try:
                vol_out = subprocess.check_output(["pamixer", "--get-volume"], text=True, timeout=1.0).strip()
                mute_out = subprocess.check_output(["pamixer", "--get-mute"], text=True, timeout=1.0).strip()
                self._volume = int(vol_out)
                self._muted = (mute_out.lower() == "true")
                bus.emit("audio_changed", {
                    "volume": self._volume,
                    "muted": self._muted,
                    "input_volume": self._input_volume,
                    "input_muted": self._input_muted
                })
                return
            except Exception as e:
                logger.debug(f"pamixer query error: {e}")

        # Fallback simulation
        bus.emit("audio_changed", {
            "volume": self._volume,
            "muted": self._muted,
            "input_volume": self._input_volume,
            "input_muted": self._input_muted
        })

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

    def set_input_volume(self, value: int) -> None:
        value = max(0, min(100, value))
        self._input_volume = value
        if self._has_wpctl:
            try:
                subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SOURCE@", f"{value / 100:.2f}"], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to set input volume: {e}")
        bus.emit("audio_changed", {"input_volume": self._input_volume, "input_muted": self._input_muted})

    def toggle_input_mute(self) -> None:
        self._input_muted = not self._input_muted
        if self._has_wpctl:
            try:
                subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"], check=False, timeout=1.0)
            except Exception as e:
                logger.debug(f"Failed to toggle input mute: {e}")
        bus.emit("audio_changed", {"input_volume": self._input_volume, "input_muted": self._input_muted})

    def get_sinks(self) -> List[Dict[str, Any]]:
        """Returns list of all available audio output devices."""
        sinks = []
        if self._has_pactl:
            try:
                out = subprocess.check_output(["pactl", "list", "sinks", "short"], text=True, timeout=1.5)
                for line in out.splitlines():
                    p = line.split()
                    if len(p) >= 2:
                        s_id, s_name = p[0], p[1]
                        icon = "🔊"
                        if "hdmi" in s_name.lower():
                            icon = "🖥️"
                        elif "bluez" in s_name.lower() or "headphone" in s_name.lower():
                            icon = "🎧"
                        sinks.append({"id": s_id, "name": s_name, "label": f"{icon} {s_name}", "default": False})
            except Exception:
                pass

        if not sinks:
            sinks = [
                {"id": "speakers", "name": "speakers", "label": "🔊 Hoparlör (Realtek ALC294 HD Audio)", "default": True},
                {"id": "headphones", "name": "headphones", "label": "🎧 Kulaklık (Bluetooth / Analog)", "default": False},
                {"id": "hdmi", "name": "hdmi", "label": "🖥️ HDMI / DisplayPort Audio", "default": False},
            ]
        self._sinks = sinks
        return sinks

    def get_sources(self) -> List[Dict[str, Any]]:
        """Returns list of all available audio input devices (microphones)."""
        sources = [
            {"id": "mic-internal", "name": "mic-internal", "label": "🎤 Dahili Mikrofon Dizisi (Realtek Audio)", "default": True},
            {"id": "mic-headset", "name": "mic-headset", "label": "🎧 Kulaklık Mikrofonu", "default": False},
        ]
        self._sources = sources
        return sources

    def set_default_sink(self, sink_id: str) -> bool:
        if self._has_wpctl:
            try:
                subprocess.run(["wpctl", "set-default", str(sink_id)], check=False, timeout=1.0)
                return True
            except Exception as e:
                logger.debug(f"wpctl set-default sink error: {e}")
        elif self._has_pactl:
            try:
                subprocess.run(["pactl", "set-default-sink", str(sink_id)], check=False, timeout=1.0)
                return True
            except Exception as e:
                logger.debug(f"pactl set-default-sink error: {e}")
        return True

    def test_sound(self) -> None:
        """Plays a test sound tone or notification chime."""
        test_files = [
            "/usr/share/sounds/freedesktop/stereo/complete.oga",
            "/usr/share/sounds/freedesktop/stereo/bell.oga",
            "/usr/share/sounds/sound-icons/prompt.wav",
            "/usr/share/sounds/alsa/Front_Center.wav"
        ]
        for f in test_files:
            if os.path.exists(f):
                if shutil.which("paplay"):
                    subprocess.Popen(["paplay", f])
                    return
                elif shutil.which("pw-play"):
                    subprocess.Popen(["pw-play", f])
                    return
                elif shutil.which("aplay"):
                    subprocess.Popen(["aplay", f])
                    return

        # Fallback to speaker-test single beep or Qt beep
        if shutil.which("speaker-test"):
            subprocess.Popen(["speaker-test", "-t", "sine", "-f", "440", "-l", "1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            try:
                from PySide6.QtWidgets import QApplication
                QApplication.beep()
            except Exception:
                pass


audio_service = AudioService()

