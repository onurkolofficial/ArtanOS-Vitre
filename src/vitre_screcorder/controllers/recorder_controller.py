# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Recorder Controller
Orchestrates interactions between the floating HUD bar, area selection overlay,
settings storage, screenshot/recording engines, and Arvit Wayland compositor.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QPoint, QRect, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QWidget

from src.vitre_screcorder.core.capturer import ScreenshotEngine, screenshot_engine
from src.vitre_screcorder.core.constants import APP_ID
from src.vitre_screcorder.core.recorder import ScreenRecordingEngine, recording_engine
from src.vitre_screcorder.data.models import RecorderConfig
from src.vitre_screcorder.data.storage import RecorderSettingsStorage


class RecorderController(QObject):
    """
    Application-level controller bridging VitreRecorderBar / VitreAreaOverlay
    with ScreenshotEngine, ScreenRecordingEngine, and persistent RecorderConfig.
    """

    screenshot_saved = Signal(str)
    screenshot_failed = Signal(str)
    recording_started = Signal(str)
    recording_paused = Signal(bool)
    recording_stopped = Signal(str)
    recording_failed = Signal(str)
    recording_tick = Signal(int)

    def __init__(
        self,
        config: Optional[RecorderConfig] = None,
        storage: Optional[RecorderSettingsStorage] = None,
        capturer: Optional[ScreenshotEngine] = None,
        recorder: Optional[ScreenRecordingEngine] = None,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.storage = storage or RecorderSettingsStorage()
        self.config = config or self.storage.load()
        self.capturer = capturer or screenshot_engine
        self.recorder = recorder or recording_engine

        self.capturer.screenshot_captured.connect(self.screenshot_saved.emit)
        self.capturer.capture_failed.connect(self.screenshot_failed.emit)
        self.recorder.recording_started.connect(self.recording_started.emit)
        self.recorder.recording_paused.connect(self.recording_paused.emit)
        self.recorder.recording_stopped.connect(self.recording_stopped.emit)
        self.recorder.recording_failed.connect(self.recording_failed.emit)
        self.recorder.tick.connect(self.recording_tick.emit)

    def save_config(self) -> None:
        try:
            self.storage.save(self.config)
        except Exception:
            pass

    def capture_freeze_frame(self, screen_index: int = 0) -> QPixmap:
        return self.capturer.capture_freeze_frame(
            screen_index=screen_index,
            overlay_cursor=self.config.include_cursor,
        )

    def capture_full_screen(
        self,
        screen_index: int = 0,
        source_pixmap: Optional[QPixmap] = None,
    ) -> Optional[Path]:
        return self.capturer.capture_full_screen(
            screen_index=screen_index,
            source_pixmap=source_pixmap,
            overlay_cursor=self.config.include_cursor,
        )

    def capture_area(
        self,
        rect: QRect,
        source_pixmap: Optional[QPixmap] = None,
        screen_index: int = 0,
    ) -> Optional[Path]:
        return self.capturer.capture_area(
            rect=rect,
            source_pixmap=source_pixmap,
            screen_index=screen_index,
            overlay_cursor=self.config.include_cursor,
        )

    def start_recording(self, area: Optional[QRect] = None) -> Optional[Path]:
        path = self.recorder.start_recording(
            area=area,
            include_audio=self.config.include_audio,
            include_cursor=self.config.include_cursor,
            fps=self.config.fps,
        )
        return path if self.recorder.is_recording else None

    def toggle_pause(self) -> bool:
        if not self.recorder.is_recording:
            return False
        if self.recorder.is_paused:
            self.recorder.resume_recording()
        else:
            self.recorder.pause_recording()
        return self.recorder.is_paused

    def stop_recording(self) -> Optional[Path]:
        return self.recorder.stop_recording()

    @staticmethod
    def sync_compositor_window(
        widget: QWidget,
        x: int,
        y: int,
        token_attr: str = "_arvit_token",
        match_hints: tuple[str, ...] = ("recorder", "screen"),
        enable_blur: bool = True,
        focus: bool = True,
        use_process_token: bool = True,
    ) -> Optional[str]:
        """Positions and binds a frameless window on the Arvit Wayland compositor.

        ``use_process_token`` must be False for secondary windows (dialogs,
        overlays): ``VITRE_WINDOW_TOKEN`` belongs to the process' main window,
        so reusing it would move the main HUD bar instead of the dialog.
        """
        tok = getattr(widget, token_attr, None)
        if not tok and use_process_token:
            tok = os.environ.get("VITRE_WINDOW_TOKEN")
        try:
            from src.vitre_shell.core.window_move import _send
        except Exception:
            return tok

        if tok:
            res = _send(f"SETPOS:{tok}:{x}:{y}\n", timeout=0.08)
            if res == "OK":
                setattr(widget, token_attr, tok)
                return tok

        try:
            raw = _send("WINDOWS\n", timeout=0.15)
            if not raw or not raw.startswith("["):
                return None
            import json
            import uuid

            items = json.loads(raw)
            if not items:
                return None

            w = widget.width()
            h = widget.height()
            title = (widget.windowTitle() or "").strip()

            best_item = None
            best_score = -1
            for it in items:
                it_w = int(it.get("width", 0))
                it_h = int(it.get("height", 0))
                it_title = (it.get("title") or "").strip()
                it_app = (it.get("app_id") or "").lower()

                score = 0
                if any(hint in it_app for hint in match_hints):
                    score += 50
                if title and (it_title == title or title in it_title):
                    score += 45
                if abs(it_w - w) <= 28 and abs(it_h - h) <= 24:
                    score += 30
                elif abs(it_h - h) <= 16:
                    score += 15

                if score > best_score:
                    best_score = score
                    best_item = it

            if best_item and best_score >= 35:
                win_id = best_item.get("id")
                if win_id:
                    if not tok:
                        tok = f"rec_{uuid.uuid4().hex[:10]}"
                    _send(f"BIND:{tok}:{win_id}\n", timeout=0.08)
                    _send(f"SETPOS:{tok}:{x}:{y}\n", timeout=0.08)
                    if enable_blur:
                        _send(f"BLUR:{tok}:1\n", timeout=0.08)
                    if focus:
                        _send(f"FOCUS:{tok}\n", timeout=0.08)
                    setattr(widget, token_attr, tok)
                    return tok
        except Exception:
            pass
        return None

    @staticmethod
    def focus_compositor_token(token: Optional[str]) -> None:
        if not token:
            return
        try:
            from src.vitre_shell.core.window_move import _send
            _send(f"FOCUS:{token}\n", timeout=0.08)
        except Exception:
            pass

    @staticmethod
    def enable_blur(widget: QWidget) -> None:
        try:
            from src.vitre_shell.core.blur import enable_window_blur
            enable_window_blur(widget, APP_ID)
        except Exception:
            pass

    @staticmethod
    def schedule_delayed(delay_ms: int, callback) -> None:
        QTimer.singleShot(max(0, int(delay_ms)), callback)


__all__ = ["RecorderController"]
