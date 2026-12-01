# -*- coding: utf-8 -*-
"""
Vitre Clock - Countdown Timer Controller (TimerController)
Manages timer duration, 1-second interval countdown, persistence, and expiration alerts.
"""

from typing import Optional

from PySide6.QtCore import QObject, QTimer, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_clock.data.storage.clock_storage import ClockStorage

try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None

try:
    from src.vitre_shell.services.audio import audio_service
except Exception:
    audio_service = None


class TimerController(QObject):
    """
    Manages countdown timer state, second ticking, and finish alert signals.
    """

    tick = Signal(int, int, bool, bool)  # (remaining_sec, total_sec, is_running, is_finished)
    finished = Signal()
    state_changed = Signal(bool)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        data = ClockStorage.load()
        self.total_seconds: int = data.get("last_timer_seconds", 300)
        self.remaining_seconds: int = self.total_seconds
        self.is_running: bool = False
        self.is_finished: bool = False

        self._second_timer = QTimer(self)
        self._second_timer.setInterval(1000)
        self._second_timer.timeout.connect(self._on_second_tick)

    def set_duration(self, seconds: int):
        """Sets countdown duration and resets current remaining time."""
        self.total_seconds = max(1, int(seconds))
        self.remaining_seconds = self.total_seconds
        self.is_running = False
        self.is_finished = False
        self._second_timer.stop()

        # Save to storage
        data = ClockStorage.load()
        data["last_timer_seconds"] = self.total_seconds
        ClockStorage.save(data)

        self.state_changed.emit(False)
        self._emit_tick()

    def start(self):
        """Starts or resumes the countdown."""
        if self.is_finished:
            self.reset()

        if self.remaining_seconds <= 0:
            self.remaining_seconds = self.total_seconds

        self.is_running = True
        self.is_finished = False
        self._second_timer.start()
        self.state_changed.emit(True)
        self._emit_tick()

    def pause(self):
        """Pauses the countdown."""
        if self.is_running:
            self.is_running = False
            self._second_timer.stop()
            self.state_changed.emit(False)
            self._emit_tick()

    def toggle(self):
        """Toggles between start and pause."""
        if self.is_running:
            self.pause()
        else:
            self.start()

    def reset(self):
        """Resets the timer back to its initial configured duration."""
        self.is_running = False
        self.is_finished = False
        self._second_timer.stop()
        self.remaining_seconds = self.total_seconds
        self.state_changed.emit(False)
        self._emit_tick()

    def dismiss_finished(self):
        """Dismisses the finished alert state and resets the timer."""
        self.reset()

    def _on_second_tick(self):
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
            self._emit_tick()

            if self.remaining_seconds <= 0:
                self._on_finished()

    def _on_finished(self):
        self.is_running = False
        self.is_finished = True
        self._second_timer.stop()
        self.state_changed.emit(False)
        self._emit_tick()
        self.finished.emit()

        # Play audio alert
        if audio_service:
            try:
                audio_service.play_sound("alert")
            except Exception:
                pass

        # Send notification through the shell IPC socket (toplevel process).
        try:
            from src.vitre_shell.services.notifications import send_ipc_notification
            send_ipc_notification(
                app_name=_("Clock"),
                summary=_("Timer Finished"),
                body=_("Your timer has expired!"),
                icon="timer",
                timeout_ms=10000,
                urgency=2,
                app_id="vitre-clock",
                desktop_entry="vitre-clock",
                sound=False,
            )
        except Exception:
            pass

    def _emit_tick(self):
        self.tick.emit(self.remaining_seconds, self.total_seconds, self.is_running, self.is_finished)


__all__ = ["TimerController"]
