# -*- coding: utf-8 -*-
"""
Vitre Clock - LapRecord Data Model
Represents a recorded stopwatch lap time and split measurement.
"""

from src.vitre_clock.core.time_utils import format_ms


class LapRecord:
    """Represents a lap time entry in the stopwatch."""

    def __init__(self, lap_num: int, lap_ms: int, total_ms: int):
        self.lap_num = int(lap_num)
        self.lap_ms = int(lap_ms)
        self.total_ms = int(total_ms)

    @staticmethod
    def format_ms(ms: int) -> str:
        """Formats milliseconds into mm:ss.cc or hh:mm:ss.cc."""
        return format_ms(ms)

    def to_dict(self):
        return {
            "lap_num": self.lap_num,
            "lap_ms": self.lap_ms,
            "total_ms": self.total_ms,
        }
