# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Data Models
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from src.vitre_screcorder.core.constants import MODE_SCREENSHOT


@dataclass
class RecorderConfig:
    """Persistent user configuration for Vitre Screen Recorder."""

    mode: str = MODE_SCREENSHOT
    delay_seconds: int = 0
    include_audio: bool = False
    include_cursor: bool = True
    fps: int = 30

    def to_dict(self) -> dict:
        return {
            "mode": self.mode,
            "delay_seconds": int(self.delay_seconds),
            "include_audio": bool(self.include_audio),
            "include_cursor": bool(self.include_cursor),
            "fps": int(self.fps),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RecorderConfig":
        if not isinstance(data, dict):
            return cls()
        delay = int(data.get("delay_seconds", 0))
        if delay not in (0, 3, 5):
            delay = 0
        fps = max(15, min(120, int(data.get("fps", 30))))
        return cls(
            mode=str(data.get("mode", MODE_SCREENSHOT)),
            delay_seconds=delay,
            include_audio=bool(data.get("include_audio", False)),
            include_cursor=bool(data.get("include_cursor", True)),
            fps=fps,
        )


@dataclass
class CaptureResult:
    """Represents a completed screenshot or recording output."""

    kind: str  # "screenshot" or "video"
    path: Optional[Path] = None
    success: bool = False
    error: str = ""


__all__ = [
    "RecorderConfig",
    "CaptureResult",
]
