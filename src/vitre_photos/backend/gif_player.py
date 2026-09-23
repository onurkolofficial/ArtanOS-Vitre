# -*- coding: utf-8 -*-
"""
Vitre Photos - Animated GIF Playback Controller
Wraps PySide6 QMovie to provide frame-stepping, playback speed scaling,
scrubbing timeline, and frame-change signals.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QMovie, QPixmap


class GifPlayer(QObject):
    frame_ready = Signal(QPixmap)                 # Current frame pixmap
    frame_index_changed = Signal(int, int)        # current_frame, total_frames
    playback_state_changed = Signal(bool)         # is_playing
    speed_changed = Signal(float)                 # current_speed_multiplier

    SPEED_PRESETS = [0.25, 0.5, 1.0, 1.5, 2.0, 3.0]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._movie: Optional[QMovie] = None
        self._filepath: Optional[Path] = None
        self._speed: float = 1.0
        self._is_animated: bool = False

    @property
    def is_animated(self) -> bool:
        return self._is_animated

    @property
    def is_playing(self) -> bool:
        if self._movie:
            return self._movie.state() == QMovie.MovieState.Running
        return False

    @property
    def current_frame(self) -> int:
        if self._movie:
            return max(0, self._movie.currentFrameNumber())
        return 0

    @property
    def total_frames(self) -> int:
        if self._movie:
            return max(1, self._movie.frameCount())
        return 1

    @property
    def speed(self) -> float:
        return self._speed

    def load(self, filepath: Path) -> bool:
        """Loads an image and checks if it is an animated GIF."""
        self.stop()
        p = Path(filepath).resolve()
        if not p.exists() or p.suffix.lower() != ".gif":
            self._is_animated = False
            return False

        movie = QMovie(str(p))
        if not movie.isValid():
            self._is_animated = False
            return False

        # Read total frames
        total = movie.frameCount()
        # Some animated GIFs report 0 or -1 until started or stepped; check if it has multiple frames
        if total <= 1 and not movie.jumpToNextFrame():
            self._is_animated = False
            return False

        self._movie = movie
        self._filepath = p
        self._is_animated = True

        # Connect frame changed signal
        self._movie.frameChanged.connect(self._on_frame_changed)
        self.set_speed(self._speed)

        # Jump to frame 0 and start playing
        self._movie.jumpToFrame(0)
        self._movie.start()
        self.playback_state_changed.emit(True)
        return True

    def _on_frame_changed(self, frame_num: int):
        if not self._movie:
            return
        pm = self._movie.currentPixmap()
        if not pm.isNull():
            self.frame_ready.emit(pm)
        total = max(1, self._movie.frameCount())
        self.frame_index_changed.emit(frame_num, total)

    def play(self):
        if self._movie and self._is_animated:
            if self._movie.state() != QMovie.MovieState.Running:
                self._movie.setPaused(False)
                if self._movie.state() != QMovie.MovieState.Running:
                    self._movie.start()
                self.playback_state_changed.emit(True)

    def pause(self):
        if self._movie and self._is_animated:
            self._movie.setPaused(True)
            self.playback_state_changed.emit(False)

    def toggle(self):
        if self.is_playing:
            self.pause()
        else:
            self.play()

    def set_speed(self, speed_mult: float):
        """Sets playback speed multiplier (e.g. 0.5, 1.0, 2.0)."""
        self._speed = max(0.1, min(5.0, speed_mult))
        if self._movie:
            self._movie.setSpeed(int(self._speed * 100))
        self.speed_changed.emit(self._speed)

    def step_forward(self):
        """Pauses and advances one frame forward."""
        if not self._movie or not self._is_animated:
            return
        self.pause()
        curr = self.current_frame
        total = self.total_frames
        next_frame = (curr + 1) % total
        self.jump_to_frame(next_frame)

    def step_backward(self):
        """Pauses and steps one frame backward."""
        if not self._movie or not self._is_animated:
            return
        self.pause()
        curr = self.current_frame
        total = self.total_frames
        prev_frame = (curr - 1) % total
        self.jump_to_frame(prev_frame)

    def jump_to_frame(self, frame_num: int):
        """Jumps directly to specified frame number."""
        if not self._movie or not self._is_animated:
            return
        total = self.total_frames
        target = max(0, min(total - 1, frame_num))
        self._movie.jumpToFrame(target)
        pm = self._movie.currentPixmap()
        if not pm.isNull():
            self.frame_ready.emit(pm)
        self.frame_index_changed.emit(target, total)

    def stop(self):
        """Stops animation and cleans up."""
        if self._movie:
            try:
                self._movie.stop()
                self._movie.frameChanged.disconnect(self._on_frame_changed)
            except Exception:
                pass
            self._movie = None
        self._filepath = None
        self._is_animated = False
        self.playback_state_changed.emit(False)
