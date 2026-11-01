# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Fixed Top-Center Horizontal Floating Panel
Native Artan OS application powered by Vitre UI.
"""

from src.vitre_screcorder.core.constants import (
    APP_ID,
    APP_TITLE,
    APP_VERSION,
    MODE_SCREENSHOT,
    MODE_RECORD,
    get_screenshot_dir,
    get_video_records_dir,
    generate_screenshot_path,
    generate_video_path,
)
from src.vitre_screcorder.core.capturer import (
    ScreenshotEngine,
    screenshot_engine,
)
from src.vitre_screcorder.core.recorder import (
    ScreenRecordingEngine,
    recording_engine,
)
from src.vitre_screcorder.views.overlay_view import (
    VitreAreaOverlay,
)
from src.vitre_screcorder.views.bar_view import (
    VitreRecorderBar,
    VitreRecorderSettingsPopover,
)
from src.vitre_screcorder.app import VitreScrecorderApp

__version__ = APP_VERSION
__app_name__ = APP_TITLE
__app_id__ = APP_ID

__all__ = [
    "VitreScrecorderApp",
    "VitreRecorderBar",
    "VitreRecorderSettingsPopover",
    "VitreAreaOverlay",
    "ScreenshotEngine",
    "screenshot_engine",
    "ScreenRecordingEngine",
    "recording_engine",
    "APP_ID",
    "APP_TITLE",
    "APP_VERSION",
    "MODE_SCREENSHOT",
    "MODE_RECORD",
    "get_screenshot_dir",
    "get_video_records_dir",
    "generate_screenshot_path",
    "generate_video_path",
]
