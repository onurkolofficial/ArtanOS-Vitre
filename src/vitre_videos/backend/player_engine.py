# -*- coding: utf-8 -*-
"""
Vitre Videos - Player Engine
Hardware-accelerated media player engine wrapping QMediaPlayer & QAudioOutput.
"""

import sys
import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal, QUrl, Qt
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

logger = logging.getLogger("VitreVideos.PlayerEngine")


class PlayerEngine(QObject):
    """Core audio/video playback engine."""

    # Loop Modes
    LOOP_OFF = 0
    LOOP_ONE = 1
    LOOP_ALL = 2

    # Signals
    state_changed = Signal(QMediaPlayer.PlaybackState)
    position_changed = Signal(int)     # Current position in milliseconds
    duration_changed = Signal(int)     # Total duration in milliseconds
    volume_changed = Signal(int)       # Volume percent 0 - 100
    muted_changed = Signal(bool)       # True if muted
    speed_changed = Signal(float)      # Speed factor e.g. 1.0, 1.5
    media_loaded = Signal(Path)        # Emitted when new file is loaded
    media_status_changed = Signal(QMediaPlayer.MediaStatus)
    end_of_media_reached = Signal()    # Reached end of current video
    error_occurred = Signal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)

        self._current_path: Optional[Path] = None
        self._loop_mode: int = self.LOOP_OFF
        self._last_unmuted_volume: int = 80
        self._current_speed: float = 1.0

        # Initialize audio volume
        self.set_volume(80)

        # Wire internal signals
        self.player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.mediaStatusChanged.connect(self._on_media_status_changed)
        self.player.errorOccurred.connect(self._on_error_occurred)

    # ----------------------------------------------------------------------
    # Video Output Binding
    # ----------------------------------------------------------------------

    def set_video_output(self, video_widget):
        """Binds a QVideoWidget or video sink to the player."""
        if video_widget is not None:
            self.player.setVideoOutput(video_widget)

    # ----------------------------------------------------------------------
    # Media Loading
    # ----------------------------------------------------------------------

    def load_file(self, filepath: Path, auto_play: bool = True) -> bool:
        """Loads a media file from path and optionally starts playback immediately."""
        p = Path(filepath).resolve()
        if not p.exists() or not p.is_file():
            self.error_occurred.emit(f"File not found: {filepath}")
            return False

        self._current_path = p
        url = QUrl.fromLocalFile(str(p))
        self.player.setSource(url)
        self.media_loaded.emit(p)

        if auto_play:
            self.play()
        return True

    # ----------------------------------------------------------------------
    # Playback Controls
    # ----------------------------------------------------------------------

    def play(self):
        """Starts or resumes playback."""
        self.player.play()

    def pause(self):
        """Pauses playback."""
        self.player.pause()

    def toggle(self):
        """Toggles between play and pause."""
        if self.is_playing:
            self.pause()
        else:
            self.play()

    def stop(self):
        """Stops playback and resets to beginning."""
        self.player.stop()

    def seek(self, pos_ms: int):
        """Seeks to position in milliseconds."""
        pos = max(0, min(pos_ms, self.duration))
        self.player.setPosition(pos)

    def step(self, offset_ms: int):
        """Relative seek forward or backward by offset_ms."""
        target = self.position + offset_ms
        self.seek(target)

    # ----------------------------------------------------------------------
    # Volume & Mute Controls
    # ----------------------------------------------------------------------

    def set_volume(self, val: int):
        """Sets volume percent (0 - 100)."""
        clamped = max(0, min(100, int(val)))
        # QAudioOutput volume is 0.0 to 1.0 (linear scale)
        linear = clamped / 100.0
        self.audio_output.setVolume(linear)
        if clamped > 0:
            self._last_unmuted_volume = clamped
            if self.is_muted:
                self.audio_output.setMuted(False)
                self.muted_changed.emit(False)
        self.volume_changed.emit(clamped)

    def toggle_mute(self):
        """Toggles audio mute."""
        now_muted = not self.is_muted
        self.audio_output.setMuted(now_muted)
        self.muted_changed.emit(now_muted)
        if not now_muted and self.volume == 0:
            self.set_volume(self._last_unmuted_volume)

    # ----------------------------------------------------------------------
    # Speed & Loop
    # ----------------------------------------------------------------------

    def set_speed(self, speed: float):
        """Sets playback speed multiplier (e.g. 0.5, 1.0, 1.25, 1.5, 2.0)."""
        speed = max(0.1, min(4.0, float(speed)))
        self._current_speed = speed
        self.player.setPlaybackRate(speed)
        self.speed_changed.emit(speed)

    @property
    def loop_mode(self) -> int:
        return self._loop_mode

    @loop_mode.setter
    def loop_mode(self, mode: int):
        self._loop_mode = mode

    # ----------------------------------------------------------------------
    # Properties
    # ----------------------------------------------------------------------

    @property
    def current_path(self) -> Optional[Path]:
        return self._current_path

    @property
    def is_playing(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    @property
    def is_paused(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.PausedState

    @property
    def is_stopped(self) -> bool:
        return self.player.playbackState() == QMediaPlayer.PlaybackState.StoppedState

    @property
    def position(self) -> int:
        return self.player.position()

    @property
    def duration(self) -> int:
        return self.player.duration()

    @property
    def volume(self) -> int:
        return int(round(self.audio_output.volume() * 100))

    @property
    def is_muted(self) -> bool:
        return self.audio_output.isMuted()

    @property
    def speed(self) -> float:
        return self._current_speed

    # ----------------------------------------------------------------------
    # Internal Handlers
    # ----------------------------------------------------------------------

    def _on_playback_state_changed(self, state: QMediaPlayer.PlaybackState):
        self.state_changed.emit(state)

    def _on_position_changed(self, pos: int):
        self.position_changed.emit(pos)

    def _on_duration_changed(self, dur: int):
        self.duration_changed.emit(dur)

    def _on_media_status_changed(self, status: QMediaPlayer.MediaStatus):
        self.media_status_changed.emit(status)
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            if self._loop_mode == self.LOOP_ONE:
                self.seek(0)
                self.play()
            else:
                self.end_of_media_reached.emit()

    def _on_error_occurred(self, error: QMediaPlayer.Error, error_string: str):
        logger.warning(f"Player error [{error}]: {error_string}")
        self.error_occurred.emit(error_string)
