# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Core Package
"""

from src.vitre_screcorder.core.constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    MODE_SCREENSHOT,
    MODE_RECORD,
    BAR_HEIGHT,
    BAR_RADIUS,
    BAR_TOP_MARGIN,
    DELAY_OPTIONS,
    get_pictures_dir,
    get_videos_dir,
    get_screenshot_dir,
    get_video_records_dir,
    generate_screenshot_path,
    generate_video_path,
    list_recent_screenshots,
    list_recent_videos,
)
from src.vitre_screcorder.core.capturer import (
    ScreenshotEngine,
    screenshot_engine,
)
from src.vitre_screcorder.core.recorder import (
    ScreenRecordingEngine,
    recording_engine,
)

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
    "ScreenshotEngine",
    "screenshot_engine",
    "ScreenRecordingEngine",
    "recording_engine",
]

