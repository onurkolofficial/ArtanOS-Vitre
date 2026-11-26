# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Fixed Top-Center Horizontal Floating Panel
Native ArtanOS application powered by Vitre UI.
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
from src.vitre_screcorder.data import (
    RecorderConfig,
    CaptureResult,
    RecorderSettingsStorage,
)
from src.vitre_screcorder.controllers import RecorderController
from src.vitre_screcorder.widgets import (
    HudDivider,
    ScreenshotActionPanel,
    RecordIdlePanel,
    RecordActivePanel,
)
from src.vitre_screcorder.dialogs import VitreRecorderSettingsDialog
from src.vitre_screcorder.views import VitreRecorderBar, VitreAreaOverlay
from src.vitre_screcorder.window import VitreRecorderWindow
from src.vitre_screcorder.app import VitreScrecorderApp

__version__ = APP_VERSION
__app_name__ = APP_TITLE
__app_id__ = APP_ID

__all__ = [
    "VitreScrecorderApp",
    "VitreRecorderBar",
    "VitreRecorderWindow",
    "VitreRecorderSettingsDialog",
    "VitreAreaOverlay",
    "RecorderController",
    "RecorderConfig",
    "CaptureResult",
    "RecorderSettingsStorage",
    "HudDivider",
    "ScreenshotActionPanel",
    "RecordIdlePanel",
    "RecordActivePanel",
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
