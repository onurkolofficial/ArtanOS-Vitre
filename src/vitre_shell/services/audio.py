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
from ..core.config import config

logger = logging.getLogger("ArtanOS.Audio")


class AudioService:
    def __init__(self):
        self._volume = int(config.get("audio.volume", 70))
        self._muted = bool(config.get("audio.muted", False))
        self._input_volume = int(config.get("audio.inputVolume", 75))
        self._input_muted = bool(config.get("audio.inputMuted", False))
        self._sink_name = "System Audio Output"
        self._source_name = "System Microphone"
        self._sinks: List[Dict[str, Any]] = []
        self._sources: List[Dict[str, Any]] = []
        self._has_wpctl = shutil.which("wpctl") is not None
        self._has_pactl = shutil.which("pactl") is not None
        self._has_pamixer = shutil.which("pamixer") is not None
        # If in WSLg or PulseServer is active, default to pactl instead of failing wpctl
        self._wpctl_active = self._has_wpctl and not bool(os.environ.get("PULSE_SERVER"))
        self.refresh()
        try:
            config.subscribe(self._on_config_changed)
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value) -> None:
        if key_path == "audio.volume":
            try:
                v = max(0, min(150, int(value)))
            except Exception:
                return
            if v != self._volume:
                self._volume = v
                bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
        elif key_path == "audio.muted":
            m = bool(value)
            if m != self._muted:
                self._muted = m
                bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
        elif key_path == "audio.inputVolume":
            try:
                iv = max(0, min(100, int(value)))
            except Exception:
                return
            if iv != self._input_volume:
                self._input_volume = iv
                bus.emit("audio_changed", {"input_volume": self._input_volume, "input_muted": self._input_muted})
        elif key_path == "audio.inputMuted":
            im = bool(value)
            if im != self._input_muted:
                self._input_muted = im
                bus.emit("audio_changed", {"input_volume": self._input_volume, "input_muted": self._input_muted})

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
        if self._wpctl_active:
            engine = "PipeWire (wpctl)"
        elif self._has_pactl:
            engine = "PulseAudio (pactl)"
        elif self._has_pamixer:
            engine = "PulseAudio (pamixer)"
        else:
            engine = "ArtanOS Audio Subsystem"
        return {
            "engine": engine,
            "has_wpctl": self._has_wpctl,
            "has_pactl": self._has_pactl,
        }


    def refresh(self) -> None:
        if self._wpctl_active:
            try:
                out = subprocess.check_output(
                    ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=1.0
                )
                # Format: "Volume: 0.65 [MUTED]" or "Volume: 0.65"
                parts = out.strip().split()
                if len(parts) >= 2 and parts[0] == "Volume:":
                    self._volume = int(float(parts[1]) * 100)
                    self._muted = "[MUTED]" in out

                in_out = subprocess.check_output(
                    ["wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=1.0
                )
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
                self._wpctl_active = False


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

        if self._has_pactl:
            try:
                import re
                vol_out = subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], text=True, timeout=1.0)
                m = re.search(r'/\s*(\d+)%\s*/', vol_out)
                if m:
                    self._volume = int(m.group(1))

                mute_out = subprocess.check_output(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], text=True, timeout=1.0)
                self._muted = ("yes" in mute_out.lower())

                try:
                    in_vol = subprocess.check_output(["pactl", "get-source-volume", "@DEFAULT_SOURCE@"], text=True, timeout=1.0)
                    in_m = re.search(r'/\s*(\d+)%\s*/', in_vol)
                    if in_m:
                        self._input_volume = int(in_m.group(1))

                    in_mute = subprocess.check_output(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"], text=True, timeout=1.0)
                    self._input_muted = ("yes" in in_mute.lower())
                except Exception:
                    pass

                bus.emit("audio_changed", {
                    "volume": self._volume,
                    "muted": self._muted,
                    "input_volume": self._input_volume,
                    "input_muted": self._input_muted
                })
                return
            except Exception as e:
                logger.debug(f"pactl query error: {e}")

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
        # wpctl/pamixer/pactl genellikle izin gerektirir; sudo ile dene, sonra düz
        if self._wpctl_active:
            try:
                subprocess.run(["sudo", "-n", "wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{value / 100:.2f}"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{value / 100:.2f}"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to set volume via wpctl: {e}")
        elif self._has_pamixer:
            try:
                subprocess.run(["sudo", "-n", "pamixer", "--set-volume", str(value)], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["pamixer", "--set-volume", str(value)], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to set volume via pamixer: {e}")
        elif self._has_pactl:
            try:
                subprocess.run(["sudo", "-n", "pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{value}%"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{value}%"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to set volume via pactl: {e}")

        try:
            config.set("audio.volume", self._volume)
        except Exception:
            pass
        bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
        if show_osd:
            bus.emit("osd_show", {"type": "volume", "value": self._volume, "muted": self._muted})

    def toggle_mute(self, show_osd: bool = True) -> None:
        self._muted = not self._muted
        if self._wpctl_active:
            try:
                subprocess.run(["sudo", "-n", "wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to toggle mute via wpctl: {e}")
        elif self._has_pamixer:
            try:
                subprocess.run(["sudo", "-n", "pamixer", "-t"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["pamixer", "-t"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to toggle mute via pamixer: {e}")
        elif self._has_pactl:
            try:
                subprocess.run(["sudo", "-n", "pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to toggle mute via pactl: {e}")

        try:
            config.set("audio.muted", self._muted)
        except Exception:
            pass
        bus.emit("audio_changed", {"volume": self._volume, "muted": self._muted})
        if show_osd:
            bus.emit("osd_show", {"type": "volume", "value": self._volume, "muted": self._muted})

    def set_input_volume(self, value: int) -> None:
        value = max(0, min(100, value))
        self._input_volume = value
        if self._wpctl_active:
            try:
                subprocess.run(["sudo", "-n", "wpctl", "set-volume", "@DEFAULT_AUDIO_SOURCE@", f"{value / 100:.2f}"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SOURCE@", f"{value / 100:.2f}"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to set input volume: {e}")
        elif self._has_pactl:
            try:
                subprocess.run(["sudo", "-n", "pactl", "set-source-volume", "@DEFAULT_SOURCE@", f"{value}%"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["pactl", "set-source-volume", "@DEFAULT_SOURCE@", f"{value}%"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to set input volume via pactl: {e}")
        bus.emit("audio_changed", {"input_volume": self._input_volume, "input_muted": self._input_muted})

    def toggle_input_mute(self) -> None:
        self._input_muted = not self._input_muted
        if self._wpctl_active:
            try:
                subprocess.run(["sudo", "-n", "wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to toggle input mute: {e}")
        elif self._has_pactl:
            try:
                subprocess.run(["sudo", "-n", "pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
            except Exception:
                try:
                    subprocess.run(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", "toggle"], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                except Exception as e:
                    logger.debug(f"Failed to toggle input mute via pactl: {e}")
        bus.emit("audio_changed", {"input_volume": self._input_volume, "input_muted": self._input_muted})

    def _parse_wpctl_section(self, section_header: str) -> List[Dict[str, Any]]:
        """Parses a section ('Sinks:', 'Sources:', or 'Streams:') from `wpctl status`."""
        items: List[Dict[str, Any]] = []
        if not self._has_wpctl:
            return items
        try:
            import re
            out = subprocess.check_output(
                ["wpctl", "status"], stderr=subprocess.DEVNULL, text=True, timeout=1.5
            )
            in_audio = False
            in_sec = False
            for raw in out.splitlines():
                line = raw.strip()
                if line.startswith("Audio"):
                    in_audio = True
                    continue
                if in_audio and line.startswith("Video"):
                    break
                if not in_audio:
                    continue
                cleaned = line.lstrip("├─└│ ").strip()
                if cleaned.startswith(section_header):
                    in_sec = True
                    continue
                if in_sec:
                    if not cleaned or cleaned.endswith(":"):
                        break
                    is_def = cleaned.startswith("*")
                    if is_def:
                        cleaned = cleaned[1:].strip()
                    m = re.match(r"^(\d+)\.\s+(.+?)(?:\s+\[vol:\s*([0-9.]+)(?:\s+MUTED)?\])?$", cleaned)
                    if m:
                        item_id, label, vol_s = m.group(1), m.group(2).strip(), m.group(3)
                        vol_pct = int(float(vol_s) * 100) if vol_s else self._volume
                        items.append({
                            "id": item_id,
                            "name": label,
                            "label": label,
                            "default": is_def,
                            "volume": vol_pct,
                        })
        except Exception as e:
            logger.debug(f"wpctl status parse error ({section_header}): {e}")
        return items

    def get_sinks(self) -> List[Dict[str, Any]]:
        """Returns list of real available audio output devices."""
        sinks = []
        for entry in self._parse_wpctl_section("Sinks:"):
            s_name = entry["label"]
            icon_name = "volume_high"
            if "hdmi" in s_name.lower():
                icon_name = "display"
            elif "bluez" in s_name.lower() or "headphone" in s_name.lower() or "headset" in s_name.lower():
                icon_name = "headphones"
            entry["icon"] = icon_name
            if entry.get("default"):
                self._sink_name = s_name
            sinks.append(entry)

        if not sinks and self._has_pactl:
            try:
                out = subprocess.check_output(["pactl", "list", "sinks", "short"], stderr=subprocess.DEVNULL, text=True, timeout=1.5)
                for line in out.splitlines():
                    p = line.split()
                    if len(p) >= 2:
                        s_id, s_name = p[0], p[1]
                        icon_name = "volume_high"
                        if "hdmi" in s_name.lower():
                            icon_name = "display"
                        elif "bluez" in s_name.lower() or "headphone" in s_name.lower():
                            icon_name = "headphones"
                        sinks.append({"id": s_id, "name": s_name, "label": s_name, "icon": icon_name, "default": False})
            except Exception:
                pass

        if not sinks:
            sinks = [
                {"id": "@DEFAULT_AUDIO_SINK@", "name": "default_sink", "label": self._sink_name, "icon": "volume_high", "default": True},
            ]
        self._sinks = sinks
        return sinks

    def get_sources(self) -> List[Dict[str, Any]]:
        """Returns list of real available audio input devices (microphones)."""
        sources = []
        for entry in self._parse_wpctl_section("Sources:"):
            s_name = entry["label"]
            icon_name = "headphones" if ("headset" in s_name.lower() or "bluez" in s_name.lower()) else "mic"
            entry["icon"] = icon_name
            if entry.get("default"):
                self._source_name = s_name
            sources.append(entry)

        if not sources and self._has_pactl:
            try:
                out = subprocess.check_output(["pactl", "list", "sources", "short"], stderr=subprocess.DEVNULL, text=True, timeout=1.5)
                for line in out.splitlines():
                    p = line.split()
                    if len(p) >= 2 and ".monitor" not in p[1]:
                        s_id, s_name = p[0], p[1]
                        sources.append({"id": s_id, "name": s_name, "label": s_name, "icon": "mic", "default": False})
            except Exception:
                pass

        if not sources:
            sources = [
                {"id": "@DEFAULT_AUDIO_SOURCE@", "name": "default_source", "label": self._source_name, "icon": "mic", "default": True},
            ]
        self._sources = sources
        return sources

    def get_app_streams(self) -> List[Dict[str, Any]]:
        """Returns active application audio streams from PipeWire/PulseAudio without demo entries."""
        streams: List[Dict[str, Any]] = []
        for entry in self._parse_wpctl_section("Streams:"):
            streams.append({
                "kind": entry["id"],
                "id": entry["id"],
                "name": entry["label"],
                "comment": "PipeWire Audio Stream",
                "icon": "volume_high",
                "has_badge": True,
                "volume": entry.get("volume", self._volume),
            })
        return streams

    def set_default_sink(self, sink_id: str) -> bool:
        if self._wpctl_active:
            try:
                subprocess.run(["wpctl", "set-default", str(sink_id)], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                return True
            except Exception as e:
                logger.debug(f"wpctl set-default sink error: {e}")
        elif self._has_pactl:
            try:
                subprocess.run(["pactl", "set-default-sink", str(sink_id)], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                return True
            except Exception as e:
                logger.debug(f"pactl set-default-sink error: {e}")
        return True

    def set_default_source(self, source_id: str) -> bool:
        if self._wpctl_active:
            try:
                subprocess.run(["wpctl", "set-default", str(source_id)], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                return True
            except Exception as e:
                logger.debug(f"wpctl set-default source error: {e}")
        elif self._has_pactl:
            try:
                subprocess.run(["pactl", "set-default-source", str(source_id)], stderr=subprocess.DEVNULL, check=False, timeout=1.0)
                return True
            except Exception as e:
                logger.debug(f"pactl set-default source error: {e}")
        return True

        return True

    def play_sound(self, sound_type: str) -> bool:
        """
        Plays a synthesized system sound effect from app.js synthesizer:
        types: 'test', 'chime', 'startup', 'notification', 'click', 'alert', 'trash', 'device', 'app'
        """
        if self._muted or self._volume == 0:
            return False
        from .sound_synthesizer import sound_synthesizer
        vol_fraction = max(0.0, min(1.5, self._volume / 100.0))
        return sound_synthesizer.play(sound_type, master_volume=vol_fraction)

    def play_test_sound(self) -> None:
        """Alias for playing test tone."""
        self.test_sound()

    def play_sound_file(self, sound_file: str) -> None:
        """Plays a preview sound, mapping known sound file names to synthesized tones."""
        file_map = {
            "desktop-login.oga": "startup",
            "message-new-instant.oga": "notification",
            "dialog-warning.oga": "alert",
            "trash": "trash",
            "click": "click",
            "device": "device",
            "chime": "chime",
            "test": "test",
        }
        mapped = file_map.get(sound_file.lower())
        if mapped:
            self.play_sound(mapped)
            return

        # If an actual file exists, play it
        if os.path.exists(sound_file):
            if shutil.which("pw-play"):
                subprocess.Popen(["pw-play", sound_file])
                return
            elif shutil.which("paplay"):
                subprocess.Popen(["paplay", sound_file])
                return

        # Fallback to test chime
        self.play_sound("test")

    def start_mic_test(self) -> None:
        """Triggers audio test sound for microphone preview."""
        self.play_sound("device")

    def restart_pipewire(self) -> None:
        """Restarts user PipeWire and WirePlumber daemon services."""
        if shutil.which("systemctl"):
            try:
                subprocess.run(
                    ["systemctl", "--user", "restart", "pipewire", "wireplumber"],
                    stderr=subprocess.DEVNULL,
                    check=False,
                    timeout=2.0
                )
            except Exception as e:
                logger.debug(f"restart_pipewire error: {e}")
        self._wpctl_active = self._has_wpctl
        self.refresh()


    def test_sound(self) -> None:
        """Plays a test sound tone or notification chime."""
        if self.play_sound("test"):
            return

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


