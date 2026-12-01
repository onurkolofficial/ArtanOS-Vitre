# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Constants & Path Configuration
Provides application identity, modes, default dimensions, and directory resolvers.
"""

from pathlib import Path
from typing import List
from datetime import datetime

from src.vitre_shell.core.i18n import _

APP_ID = "vitre-screcorder"
APP_TITLE = _("Screen Recorder")
APP_VERSION = "1.0.0.202612"

MODE_SCREENSHOT = "screenshot"
MODE_RECORD = "record"

BAR_HEIGHT = 48
BAR_RADIUS = 20
BAR_TOP_MARGIN = 14

DELAY_OPTIONS = [0, 3, 5]


def get_pictures_dir() -> Path:
    """Returns the user Pictures directory, defaulting to ~/Pictures."""
    return Path.home() / "Pictures"


def get_videos_dir() -> Path:
    """Returns the user Videos directory, defaulting to ~/Videos."""
    return Path.home() / "Videos"


def get_screenshot_dir() -> Path:
    """Returns the screenshots directory (~/Pictures/Screenshots), creating it if needed."""
    s_dir = get_pictures_dir() / "Screenshots"
    try:
        s_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        fallback = Path.home() / "Pictures" / "Screenshots"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback
    return s_dir


def get_video_records_dir() -> Path:
    """Returns the screen recordings directory (~/Videos/Screen Records), creating it if needed."""
    v_dir = get_videos_dir() / "Screen Records"
    try:
        v_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        fallback = Path.home() / "Videos" / "Screen Records"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback
    return v_dir


def generate_screenshot_path() -> Path:
    """Generates a timestamped screenshot file path: Screen_YYYY-MM-DD_HH-mm-ss.png."""
    date_str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return get_screenshot_dir() / f"Screen_{date_str}.png"


def generate_video_path() -> Path:
    """Generates a timestamped video file path: Screen_YYYY-MM-DD_HH-mm-ss.mp4."""
    date_str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return get_video_records_dir() / f"Screen_{date_str}.mp4"


def list_recent_screenshots(limit: int = 12) -> List[Path]:
    """Returns recent screenshots sorted by modification time (newest first)."""
    s_dir = get_screenshot_dir()
    if not s_dir.exists():
        return []
    files = [f for f in s_dir.iterdir() if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg")]
    files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return files[:limit]


def list_recent_videos(limit: int = 12) -> List[Path]:
    """Returns recent screen recordings sorted by modification time (newest first)."""
    v_dir = get_video_records_dir()
    if not v_dir.exists():
        return []
    files = [f for f in v_dir.iterdir() if f.is_file() and f.suffix.lower() in (".mp4", ".mkv", ".webm")]
    files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return files[:limit]


__all__ = [
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "MODE_SCREENSHOT",
    "MODE_RECORD",
    "BAR_HEIGHT",
    "BAR_RADIUS",
    "BAR_TOP_MARGIN",
    "DELAY_OPTIONS",
    "get_pictures_dir",
    "get_videos_dir",
    "get_screenshot_dir",
    "get_video_records_dir",
    "generate_screenshot_path",
    "generate_video_path",
    "list_recent_screenshots",
    "list_recent_videos",
]

