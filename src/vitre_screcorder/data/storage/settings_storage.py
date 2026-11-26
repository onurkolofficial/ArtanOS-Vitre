# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Settings Storage
Persists recorder preferences using Vitre UI AppSettings (~/.config/artan/apps/vitre-screcorder/settings.json).
"""

from __future__ import annotations

from typing import Optional

from src.vitre_ui.core.app_settings import AppSettings
from src.vitre_screcorder.core.constants import APP_ID, MODE_SCREENSHOT
from src.vitre_screcorder.data.models.recorder_config import RecorderConfig


class RecorderSettingsStorage:
    """Repository managing persistent RecorderConfig via AppSettings."""

    def __init__(self, app_settings: Optional[AppSettings] = None):
        self._settings = app_settings or AppSettings(
            APP_ID,
            default_values={
                "recorder": RecorderConfig().to_dict(),
            },
        )

    def load(self) -> RecorderConfig:
        raw = self._settings.get("recorder", None)
        if isinstance(raw, dict):
            return RecorderConfig.from_dict(raw)
        return RecorderConfig(
            mode=str(self._settings.get("mode", MODE_SCREENSHOT)),
            delay_seconds=int(self._settings.get("delay_seconds", 0)),
            include_audio=bool(self._settings.get("include_audio", False)),
            include_cursor=bool(self._settings.get("include_cursor", True)),
            fps=int(self._settings.get("fps", 30)),
        )

    def save(self, config: RecorderConfig) -> None:
        self._settings.set("recorder", config.to_dict(), auto_save=True)


__all__ = ["RecorderSettingsStorage"]
