# -*- coding: utf-8 -*-
"""
Vitre Camera - Configuration and Data Models
Persistent storage for camera preferences, device choices, resolutions, and output paths.
"""

import os
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


def get_default_photo_dir() -> Path:
    """Returns the default directory for saving camera photos."""
    home = Path.home()
    # Check Turkish or English standard XDG directories
    for cand in [home / "Pictures" / "Camera", home / "Resimler" / "Kamera", home / "Pictures", home / "Resimler"]:
        if cand.exists():
            target = cand if cand.name == "Camera" or cand.name == "Kamera" else cand / "Camera"
            target.mkdir(parents=True, exist_ok=True)
            return target
    target = home / "Pictures" / "Camera"
    target.mkdir(parents=True, exist_ok=True)
    return target


def get_default_video_dir() -> Path:
    """Returns the default directory for saving camera videos."""
    home = Path.home()
    for cand in [home / "Videos" / "Camera", home / "Videolar" / "Kamera", home / "Videos", home / "Videolar"]:
        if cand.exists():
            target = cand if cand.name == "Camera" or cand.name == "Kamera" else cand / "Camera"
            target.mkdir(parents=True, exist_ok=True)
            return target
    target = home / "Videos" / "Camera"
    target.mkdir(parents=True, exist_ok=True)
    return target


@dataclass
class CameraDeviceItem:
    """Represents a discovered camera hardware input."""
    device_id: str
    description: str
    is_default: bool = False
    is_usb: bool = False
    is_wireless: bool = False
    position: str = "unspecified"  # "front", "back", "unspecified"
    formats: List[str] = field(default_factory=list)

    @classmethod
    def from_qt_device(cls, dev) -> "CameraDeviceItem":
        dev_id = dev.id().data().decode("utf-8", errors="ignore") if hasattr(dev.id(), "data") else str(dev.id())
        desc = dev.description()
        is_default = bool(dev.isDefault())
        desc_lower = desc.lower()
        dev_id_lower = dev_id.lower()

        is_usb = "usb" in dev_id_lower or "usb" in desc_lower
        is_wireless = any(w in desc_lower or w in dev_id_lower for w in ("wireless", "wifi", "droidcam", "ip camera", "network"))

        pos_str = "unspecified"
        try:
            from PySide6.QtMultimedia import QCameraDevice
            pos = dev.position()
            if pos == QCameraDevice.Position.FrontFace:
                pos_str = "front"
            elif pos == QCameraDevice.Position.BackFace:
                pos_str = "back"
        except Exception:
            if "front" in desc_lower or "facing" in desc_lower:
                pos_str = "front"
            elif "back" in desc_lower or "rear" in desc_lower:
                pos_str = "back"

        formats_list = []
        try:
            for f in dev.videoFormats():
                res = f.resolution()
                w, h = res.width(), res.height()
                fps = int(f.maxFrameRate())
                f_str = f"{w}x{h} @ {fps}fps" if fps > 0 else f"{w}x{h}"
                if f_str not in formats_list:
                    formats_list.append(f_str)
        except Exception:
            pass

        return cls(
            device_id=dev_id,
            description=desc,
            is_default=is_default,
            is_usb=is_usb,
            is_wireless=is_wireless,
            position=pos_str,
            formats=formats_list,
        )


class CameraConfig:
    """Manages persistent camera settings stored in JSON."""
    CONFIG_FILE = Path.home() / ".config" / "vitre" / "camera_config.json"

    def __init__(self):
        self.device_id: str = ""
        self.mode: str = "photo"  # "photo" or "video"
        self.timer_seconds: int = 0  # 0, 3, 5, 10
        self.grid_enabled: bool = False
        self.mirror_enabled: bool = False
        self.sound_enabled: bool = True
        self.aspect_ratio: str = "16:9"  # "16:9", "4:3", "full"
        self.resolution: str = "auto"
        self.audio_device_id: str = ""
        self.audio_enabled: bool = True
        self.photo_dir: str = str(get_default_photo_dir())
        self.video_dir: str = str(get_default_video_dir())
        self.load()

    def load(self):
        try:
            if self.CONFIG_FILE.exists():
                with open(self.CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.device_id = data.get("device_id", self.device_id)
                    self.mode = data.get("mode", self.mode)
                    self.timer_seconds = int(data.get("timer_seconds", self.timer_seconds))
                    self.grid_enabled = bool(data.get("grid_enabled", self.grid_enabled))
                    self.mirror_enabled = bool(data.get("mirror_enabled", self.mirror_enabled))
                    self.sound_enabled = bool(data.get("sound_enabled", self.sound_enabled))
                    self.aspect_ratio = data.get("aspect_ratio", self.aspect_ratio)
                    self.resolution = data.get("resolution", self.resolution)
                    self.audio_device_id = data.get("audio_device_id", self.audio_device_id)
                    self.audio_enabled = bool(data.get("audio_enabled", self.audio_enabled))
                    self.photo_dir = data.get("photo_dir", self.photo_dir)
                    self.video_dir = data.get("video_dir", self.video_dir)
        except Exception:
            pass

    def save(self) -> bool:
        try:
            self.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "device_id": self.device_id,
                "mode": self.mode,
                "timer_seconds": self.timer_seconds,
                "grid_enabled": self.grid_enabled,
                "mirror_enabled": self.mirror_enabled,
                "sound_enabled": self.sound_enabled,
                "aspect_ratio": self.aspect_ratio,
                "resolution": self.resolution,
                "audio_device_id": self.audio_device_id,
                "audio_enabled": self.audio_enabled,
                "photo_dir": self.photo_dir,
                "video_dir": self.video_dir,
            }
            with open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False


__all__ = [
    "get_default_photo_dir",
    "get_default_video_dir",
    "CameraDeviceItem",
    "CameraConfig",
]

