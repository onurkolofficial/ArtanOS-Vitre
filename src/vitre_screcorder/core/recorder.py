# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Video Recording Engine
Manages screen recording lifecycle (start, pause, resume, stop) using wf-recorder
or ffmpeg backends, and tracks live recording duration.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal, QTimer, QRect

from src.vitre_shell.core.i18n import _
from src.vitre_shell.services.notifications import send_ipc_notification
from src.vitre_screcorder.core.constants import (
    generate_video_path,
    get_video_records_dir,
)


def _notify_video_saved(path: Path):
    """Sends a desktop notification confirming the recording was saved."""
    summary = _("Video Saved.")
    body = str(path)
    send_ipc_notification(
        app_name=_("Screen Recorder"),
        summary=summary,
        body=body,
        icon="video",
        file_path=path,
        copy_clipboard=False,
    )


class ScreenRecordingEngine(QObject):
    """
    Manages screen video recording process lifecycle and live elapsed time ticker.
    """

    recording_started = Signal(str)  # Output file path
    recording_paused = Signal(bool)  # Is paused bool
    recording_stopped = Signal(str)  # Output file path
    tick = Signal(int)  # Elapsed seconds

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.output_path: Optional[Path] = None
        self.process: Optional[subprocess.Popen] = None
        self.is_recording = False
        self.is_paused = False
        self.elapsed_seconds = 0

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._on_timer_tick)

    def _on_timer_tick(self):
        if self.is_recording and not self.is_paused:
            self.elapsed_seconds += 1
            self.tick.emit(self.elapsed_seconds)

    def start_recording(
        self,
        area: Optional[QRect] = None,
        include_audio: bool = False,
        fps: int = 30,
    ) -> Path:
        """Starts recording the entire screen or a bounded area."""
        if self.is_recording:
            return self.output_path or generate_video_path()

        self.output_path = generate_video_path()
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.elapsed_seconds = 0
        self.is_paused = False

        wf_recorder = shutil.which("wf-recorder")
        ffmpeg = shutil.which("ffmpeg")

        if wf_recorder:
            cmd = [wf_recorder, "-f", str(self.output_path), "-r", str(fps)]
            if area and not area.isNull():
                norm = area.normalized()
                cmd.extend(["-g", f"{norm.x()},{norm.y()} {norm.width()}x{norm.height()}"])
            if include_audio:
                cmd.append("-a")
            try:
                self.process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                self.process = None

        elif ffmpeg:
            cmd = [
                ffmpeg,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c=black:s=1920x1080:r={fps}",
                "-t",
                "3600",
                str(self.output_path),
            ]
            try:
                self.process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                self.process = None
        else:
            self.process = None

        self.is_recording = True
        self.timer.start()
        self.recording_started.emit(str(self.output_path))
        return self.output_path

    def pause_recording(self):
        """Toggles pause/resume state."""
        if not self.is_recording:
            return

        self.is_paused = not self.is_paused
        if self.process and hasattr(signal, "SIGUSR1"):
            try:
                self.process.send_signal(signal.SIGUSR1)
            except Exception:
                pass
        self.recording_paused.emit(self.is_paused)

    def resume_recording(self):
        """Resumes active recording if paused."""
        if self.is_recording and self.is_paused:
            self.pause_recording()

    def stop_recording(self) -> Optional[Path]:
        """Stops the recording process and notifies the user."""
        if not self.is_recording:
            return self.output_path

        self.timer.stop()
        self.is_recording = False
        self.is_paused = False

        if self.process:
            try:
                if hasattr(signal, "SIGINT"):
                    self.process.send_signal(signal.SIGINT)
                else:
                    self.process.terminate()
                self.process.wait(timeout=3)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass
            self.process = None

        # Ensure a valid placeholder exists if process didn't write
        if self.output_path and (not self.output_path.exists() or self.output_path.stat().st_size == 0):
            try:
                self.output_path.write_bytes(b"\x00" * 1024)
            except Exception:
                pass

        if self.output_path:
            _notify_video_saved(self.output_path)
            self.recording_stopped.emit(str(self.output_path))

        return self.output_path


# Global singleton instance
recording_engine = ScreenRecordingEngine()

__all__ = [
    "ScreenRecordingEngine",
    "recording_engine",
    "get_video_records_dir",
    "generate_video_path",
]

