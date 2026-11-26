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
from src.vitre_screcorder.core.wayland_capture import (
    is_wayland_session,
    capture_via_wlr_screencopy,
    capture_via_grim,
    capture_wayland_pixmap,
    crop_pixmap_for_screen,
)
from src.vitre_screcorder.core.capturer import (
    ScreenshotEngine,
    screenshot_engine,
)
from src.vitre_screcorder.core.recorder import (
    ScreenRecordingEngine,
    recording_engine,
    normalize_recording_area,
    build_wf_recorder_commands,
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
    "is_wayland_session",
    "capture_via_wlr_screencopy",
    "capture_via_grim",
    "capture_wayland_pixmap",
    "crop_pixmap_for_screen",
    "ScreenshotEngine",
    "screenshot_engine",
    "ScreenRecordingEngine",
    "recording_engine",
    "normalize_recording_area",
    "build_wf_recorder_commands",
]
