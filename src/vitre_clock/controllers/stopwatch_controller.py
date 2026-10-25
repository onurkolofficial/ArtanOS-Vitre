# -*- coding: utf-8 -*-
"""
Vitre Clock - Precision Stopwatch Controller (StopwatchController)
High-resolution performance counter, lap recordings, and timer tick distribution.
"""

import time
from typing import List, Optional

from PySide6.QtCore import QObject, QTimer, Signal

from src.vitre_clock.data.models.lap_record import LapRecord


class StopwatchController(QObject):
    """
    Manages stopwatch state machine, performance timing, and lap splits.
    """

    tick = Signal(int, bool)             # (elapsed_ms: int, is_running: bool)
    laps_changed = Signal(list)          # (laps: List[LapRecord])
    state_changed = Signal(bool)         # (is_running: bool)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.is_running: bool = False
        self.start_time: float = 0.0
        self.accumulated_ms: int = 0
        self.last_lap_total_ms: int = 0
        self.laps: List[LapRecord] = []

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(20)  # 50 FPS
        self._tick_timer.timeout.connect(self._on_tick)

    def get_current_ms(self) -> int:
        """Returns elapsed time in milliseconds."""
        if self.is_running:
            diff = int((time.perf_counter() - self.start_time) * 1000)
            return self.accumulated_ms + diff
        return self.accumulated_ms

    def start(self):
        """Starts or resumes the stopwatch."""
        if not self.is_running:
            self.start_time = time.perf_counter()
            self.is_running = True
            self._tick_timer.start()
            self.state_changed.emit(True)
            self._on_tick()

    def pause(self):
        """Pauses stopwatch."""
        if self.is_running:
            self.accumulated_ms = self.get_current_ms()
            self.is_running = False
            self._tick_timer.stop()
            self.state_changed.emit(False)
            self._on_tick()

    def toggle(self):
        """Toggles between start and pause."""
        if self.is_running:
            self.pause()
        else:
            self.start()

    def reset(self):
        """Stops and clears stopwatch time."""
        self.is_running = False
        self._tick_timer.stop()
        self.accumulated_ms = 0
        self.last_lap_total_ms = 0
        self.state_changed.emit(False)
        self.tick.emit(0, False)

    def record_lap(self) -> Optional[LapRecord]:
        """Records a new lap split entry."""
        if not self.is_running and self.accumulated_ms == 0:
            return None

        cur_ms = self.get_current_ms()
        lap_ms = cur_ms - self.last_lap_total_ms
        self.last_lap_total_ms = cur_ms

        lap_rec = LapRecord(
            lap_num=len(self.laps) + 1,
            lap_ms=lap_ms,
            total_ms=cur_ms
        )
        self.laps.insert(0, lap_rec)
        self.laps_changed.emit(self.laps)
        return lap_rec

    def clear_laps(self):
        """Clears all recorded laps."""
        self.laps.clear()
        self.laps_changed.emit(self.laps)

    def _on_tick(self):
        cur_ms = self.get_current_ms()
        self.tick.emit(cur_ms, self.is_running)


__all__ = ["StopwatchController"]
