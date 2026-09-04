"""
Vitre Desktop Environment - Native Sound Synthesizer
Directly replicates the Web Audio API synthesized sound generator from .BackupWeb app.js playSound(type).
Synthesizes high-fidelity 16-bit PCM WAV audio in memory without external audio file dependencies.
Supports: test/chime, startup, notification, click, alert, trash, device, and app tones.
"""

import os
import sys
import math
import struct
import io
import wave
import tempfile
import shutil
import subprocess
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger("Artan Linux.SoundSynthesizer")

# Cross-platform winsound import for Windows
_HAS_WINSOUND = False
try:
    if sys.platform == "win32":
        import winsound
        _HAS_WINSOUND = True
except Exception:
    _HAS_WINSOUND = False


class SoundSynthesizer:
    SAMPLE_RATE = 44100

    def __init__(self):
        self._cache_dir = os.path.join(tempfile.gettempdir(), "vitre_sounds")
        os.makedirs(self._cache_dir, exist_ok=True)
        self._cached_files: Dict[str, str] = {}
        self._cached_wav_bytes: Dict[str, bytes] = {}
        self._qt_effects: Dict[str, Any] = {}
        self._sound_configs = self._init_sound_definitions()
        # Pre-synthesize default sounds in the background or lazily
        self._pre_render_sounds()

    def _init_sound_definitions(self) -> Dict[str, Dict[str, Any]]:
        """
        Defines the mathematical oscillator parameters exactly as in app.js playSound(type).
        """
        return {
            "test": {
                "duration": 0.65,
                "voices": [
                    {"start": idx * 0.08, "freq": freq, "wave": "sine", "gain": 0.20, "attack": 0.02, "decay": 0.45, "dur": 0.50}
                    for idx, freq in enumerate([523.25, 659.25, 783.99])
                ]
            },
            "chime": {
                "duration": 0.65,
                "voices": [
                    {"start": idx * 0.08, "freq": freq, "wave": "sine", "gain": 0.20, "attack": 0.02, "decay": 0.45, "dur": 0.50}
                    for idx, freq in enumerate([523.25, 659.25, 783.99])
                ]
            },
            "startup": {
                "duration": 1.05,
                "voices": [
                    {"start": idx * 0.09, "freq": freq, "wave": "triangle", "gain": 0.18, "attack": 0.03, "decay": 0.60, "dur": 0.65}
                    for idx, freq in enumerate([329.63, 440.00, 554.37, 659.25, 880.00])
                ]
            },
            "notification": {
                "duration": 0.50,
                "voices": [
                    {"start": idx * 0.07, "freq": freq, "wave": "sine", "gain": 0.22, "attack": 0.02, "decay": 0.35, "dur": 0.40}
                    for idx, freq in enumerate([587.33, 880.00])
                ]
            },
            "click": {
                "duration": 0.05,
                "voices": [
                    {
                        "start": 0.0,
                        "freq": 1200.0,
                        "freq_end": 600.0,
                        "freq_ramp": "exp",
                        "ramp_dur": 0.04,
                        "wave": "sine",
                        "gain": 0.12,
                        "attack": 0.0,
                        "decay": 0.04,
                        "dur": 0.045
                    }
                ]
            },
            "alert": {
                "duration": 0.38,
                "voices": [
                    {"start": idx * 0.12, "freq": freq, "wave": "sawtooth", "gain": 0.15, "attack": 0.0, "decay": 0.20, "dur": 0.22}
                    for idx, freq in enumerate([440.00, 370.00])
                ]
            },
            "trash": {
                "duration": 0.25,
                "voices": [
                    {
                        "start": 0.0,
                        "freq": 220.0,
                        "freq_end": 80.0,
                        "freq_ramp": "exp",
                        "ramp_dur": 0.20,
                        "wave": "triangle",
                        "gain": 0.18,
                        "attack": 0.0,
                        "decay": 0.20,
                        "dur": 0.22
                    }
                ]
            },
            "device": {
                "duration": 0.35,
                "voices": [
                    {"start": idx * 0.06, "freq": freq, "wave": "sine", "gain": 0.18, "attack": 0.0, "decay": 0.18, "dur": 0.20}
                    for idx, freq in enumerate([440.00, 554.37, 659.25])
                ]
            },
            "app": {
                "duration": 0.40,
                "voices": [
                    {
                        "start": 0.0,
                        "freq": 587.33,
                        "freq_end": 880.0,
                        "freq_ramp": "linear",
                        "ramp_dur": 0.15,
                        "wave": "sine",
                        "gain": 0.20,
                        "attack": 0.0,
                        "decay": 0.35,
                        "dur": 0.36
                    }
                ]
            }
        }

    def _sample_waveform(self, wave_type: str, phi: float) -> float:
        """Evaluates waveform value for instantaneous phase phi in radians."""
        p = (phi / (2.0 * math.pi)) % 1.0
        if wave_type == "sine":
            return math.sin(phi)
        elif wave_type == "triangle":
            if p < 0.25:
                return 4.0 * p
            elif p < 0.75:
                return 2.0 - 4.0 * p
            else:
                return 4.0 * p - 4.0
        elif wave_type == "sawtooth":
            return 2.0 * p - 1.0
        return 0.0

    def synthesize(self, sound_type: str) -> bytes:
        """
        Synthesizes the sound into a 16-bit mono PCM WAV byte array.
        """
        cfg = self._sound_configs.get(sound_type)
        if not cfg:
            if sound_type.startswith("app-"):
                cfg = self._sound_configs["app"]
            else:
                cfg = self._sound_configs["test"]

        total_dur = cfg["duration"]
        voices = cfg["voices"]
        sample_rate = self.SAMPLE_RATE
        n_total = int(total_dur * sample_rate) + 64
        samples = [0.0] * n_total
        dt = 1.0 / sample_rate

        for v in voices:
            t_start = v.get("start", 0.0)
            dur = v.get("dur", 0.5)
            wave_type = v.get("wave", "sine")
            f_start = v.get("freq", 440.0)
            f_end = v.get("freq_end", f_start)
            freq_ramp = v.get("freq_ramp", "none")
            ramp_dur = v.get("ramp_dur", dur)

            gain_peak = v.get("gain", 0.2)
            attack = v.get("attack", 0.0)
            decay_dur = v.get("decay", dur - attack)

            start_idx = int(t_start * sample_rate)
            n_voice = int(dur * sample_rate)

            phi = 0.0
            for i in range(n_voice):
                curr_idx = start_idx + i
                if curr_idx >= n_total:
                    break
                t_rel = i * dt

                # Frequency interpolation
                if freq_ramp == "exp":
                    fraction = min(1.0, t_rel / ramp_dur) if ramp_dur > 0 else 1.0
                    curr_f = f_start * ((f_end / f_start) ** fraction)
                elif freq_ramp == "linear":
                    fraction = min(1.0, t_rel / ramp_dur) if ramp_dur > 0 else 1.0
                    curr_f = f_start + (f_end - f_start) * fraction
                else:
                    curr_f = f_start

                phi += 2.0 * math.pi * curr_f * dt

                # Gain envelope
                if attack > 0 and t_rel <= attack:
                    g = (t_rel / attack) * gain_peak
                else:
                    d_rel = (t_rel - attack) / max(0.0001, decay_dur)
                    d_rel = min(1.0, max(0.0, d_rel))
                    g = gain_peak * ((0.001 / gain_peak) ** d_rel)

                samples[curr_idx] += self._sample_waveform(wave_type, phi) * g

        # Convert to 16-bit PCM WAV
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            raw = bytearray()
            for s in samples:
                clamped = max(-1.0, min(1.0, s))
                val = int(clamped * 32767)
                raw.extend(struct.pack("<h", val))
            wf.writeframes(raw)

        return buf.getvalue()

    def get_wav_path(self, sound_type: str) -> str:
        """
        Returns cached local .wav filepath for the requested sound type,
        synthesizing and caching to disk if not already done.
        """
        normalized = sound_type.lower().strip()
        if normalized.startswith("app-"):
            normalized = "app"

        if normalized in self._cached_files and os.path.exists(self._cached_files[normalized]):
            return self._cached_files[normalized]

        wav_bytes = self.synthesize(normalized)
        filepath = os.path.join(self._cache_dir, f"{normalized}.wav")
        try:
            with open(filepath, "wb") as f:
                f.write(wav_bytes)
            self._cached_files[normalized] = filepath
            self._cached_wav_bytes[normalized] = wav_bytes
        except Exception as e:
            logger.warning(f"Failed to write sound cache file: {e}")

        return filepath

    def _pre_render_sounds(self):
        """Pre-renders all built-in sound types to the cache."""
        for sound_name in self._sound_configs.keys():
            try:
                self.get_wav_path(sound_name)
            except Exception as e:
                logger.debug(f"Pre-rendering {sound_name} failed: {e}")

    def play(self, sound_type: str, master_volume: float = 1.0) -> bool:
        """
        Plays the requested synthesized sound type asynchronously.
        master_volume is a float from 0.0 to 1.0 (or >1.0 with overdrive).
        """
        if master_volume <= 0.0:
            return False

        wav_path = self.get_wav_path(sound_type)
        if not os.path.exists(wav_path):
            return False

        # 1. On Windows, use winsound for zero-latency, non-blocking playback
        if _HAS_WINSOUND and sys.platform == "win32":
            try:
                winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                return True
            except Exception as e:
                logger.debug(f"winsound playback error: {e}")

        # 2. On Linux / WSL:
        # Determine candidate players in prioritized order based on active sound server
        candidates = []

        is_pulse_active = bool(os.environ.get("PULSE_SERVER"))
        if not is_pulse_active and shutil.which("pactl"):
            try:
                r = subprocess.run(["pactl", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=0.2)
                is_pulse_active = (r.returncode == 0)
            except Exception:
                pass

        is_pipewire_active = False
        if shutil.which("pw-cli"):
            try:
                r = subprocess.run(["pw-cli", "info", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=0.2)
                is_pipewire_active = (r.returncode == 0)
            except Exception:
                pass

        # Prioritize according to active daemon
        if is_pulse_active and shutil.which("paplay"):
            candidates.append("paplay")
        if is_pipewire_active and shutil.which("pw-play"):
            candidates.append("pw-play")

        # Fallbacks if server detection was inconclusive
        for p in ("paplay", "pw-play", "aplay"):
            if p not in candidates and shutil.which(p):
                candidates.append(p)

        import time
        for player in candidates:
            try:
                if player == "paplay":
                    vol_65536 = int(max(0.0, min(1.5, master_volume)) * 65536)
                    proc = subprocess.Popen(
                        ["paplay", f"--volume={vol_65536}", wav_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                elif player == "pw-play":
                    proc = subprocess.Popen(
                        ["pw-play", "--volume", f"{master_volume:.2f}", wav_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                elif player == "aplay":
                    proc = subprocess.Popen(
                        ["aplay", "-q", wav_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                else:
                    continue

                # Quick check: did process crash immediately (e.g. Host is down)?
                time.sleep(0.015)
                if proc.poll() is not None and proc.returncode != 0:
                    continue
                return True
            except Exception as e:
                logger.debug(f"Player {player} error: {e}")
                continue

        # 3. Qt Multimedia QSoundEffect fallback
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect

            if sound_type not in self._qt_effects:
                fx = QSoundEffect()
                fx.setSource(QUrl.fromLocalFile(wav_path))
                self._qt_effects[sound_type] = fx

            effect = self._qt_effects[sound_type]
            effect.setVolume(min(1.0, max(0.0, master_volume)))
            effect.play()
            return True
        except Exception as e:
            logger.debug(f"Qt sound effect playback failed: {e}")

        return False



# Global singleton instance
sound_synthesizer = SoundSynthesizer()
