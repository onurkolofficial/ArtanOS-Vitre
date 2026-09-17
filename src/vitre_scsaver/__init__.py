"""
Vitre Screen Recorder & Saver (vitre-scsaver)
Screen video recording and screenshot capture suite for Artan Linux Vitre Desktop.
"""

from src.vitre_scsaver.capturer import (
    ScreenshotEngine, screenshot_engine, get_screenshot_dir, list_recent_screenshots
)
from src.vitre_scsaver.recorder import (
    ScreenRecordingEngine, recording_engine, get_video_records_dir, list_recent_videos
)
from src.vitre_scsaver.overlay import (
    DimmingScrimOverlay, AreaSelectionOverlay
)
from src.vitre_scsaver.hud_bar import (
    ScsaverHudBar
)
from src.vitre_scsaver.window import (
    ScsaverMainWindow, ScsaverContentWidget, create_scsaver_widget
)

__all__ = [
    "ScreenshotEngine",
    "screenshot_engine",
    "get_screenshot_dir",
    "list_recent_screenshots",
    "ScreenRecordingEngine",
    "recording_engine",
    "get_video_records_dir",
    "list_recent_videos",
    "DimmingScrimOverlay",
    "AreaSelectionOverlay",
    "ScsaverHudBar",
    "ScsaverMainWindow",
    "ScsaverContentWidget",
    "create_scsaver_widget",
]
