# -*- coding: utf-8 -*-
"""
Vitre Clock - AlarmItem Data Model
Encapsulates alarm schedule, status, repeat recurrence, and firing state.
"""

import time
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

from src.vitre_shell.core.i18n import _


class AlarmItem:
    """Represents a scheduled alarm item with state serialization."""

    def __init__(
        self,
        time_str: str = "07:00",
        label: str = "",
        enabled: bool = True,
        repeat_days: Optional[List[int]] = None,
        sound: bool = True,
        alarm_id: Optional[str] = None,
        last_fired_date: str = "",
        snooze_until: float = 0.0,
    ):
        self.id = alarm_id or str(uuid.uuid4())[:8]
        self.time_str = time_str  # "HH:MM" 24h
        self.label = label or _("Alarm")
        self.enabled = enabled
        self.repeat_days = list(repeat_days) if repeat_days is not None else []  # 0=Mon..6=Sun
        self.sound = sound
        self.last_fired_date = last_fired_date
        self.snooze_until = snooze_until

    @property
    def hour(self) -> int:
        try:
            return int(self.time_str.split(":")[0])
        except Exception:
            return 7

    @property
    def minute(self) -> int:
        try:
            return int(self.time_str.split(":")[1])
        except Exception:
            return 0

    def repeat_summary(self) -> str:
        """Returns localized summary of repeat schedule."""
        if not self.repeat_days:
            return _("Once")
        s = sorted(self.repeat_days)
        if s == [0, 1, 2, 3, 4, 5, 6]:
            return _("Every Day")
        if s == [0, 1, 2, 3, 4]:
            return _("Weekdays")
        if s == [5, 6]:
            return _("Weekends")

        day_names = [_("Mon"), _("Tue"), _("Wed"), _("Thu"), _("Fri"), _("Sat"), _("Sun")]
        return ", ".join(day_names[d] for d in s if 0 <= d < 7)

    def should_fire(self, now: datetime) -> bool:
        """Determines if the alarm should trigger at the given time."""
        if not self.enabled:
            return False

        # If snoozed, check snooze expiry
        cur_ts = now.timestamp()
        if self.snooze_until > 0:
            return cur_ts >= self.snooze_until

        # Regular trigger check
        if now.hour == self.hour and now.minute == self.minute:
            today_str = now.strftime("%Y-%m-%d")
            if self.last_fired_date == today_str:
                return False

            weekday = now.weekday()  # 0=Mon..6=Sun
            if not self.repeat_days or weekday in self.repeat_days:
                return True

        return False

    def mark_fired(self, now: datetime):
        """Marks the alarm as fired for today and resets snooze."""
        self.last_fired_date = now.strftime("%Y-%m-%d")
        self.snooze_until = 0.0
        if not self.repeat_days:
            self.enabled = False

    def snooze(self, minutes: int = 10):
        """Snoozes the alarm for the specified number of minutes."""
        self.snooze_until = time.time() + (minutes * 60)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "time_str": self.time_str,
            "label": self.label,
            "enabled": self.enabled,
            "repeat_days": self.repeat_days,
            "sound": self.sound,
            "last_fired_date": self.last_fired_date,
            "snooze_until": self.snooze_until,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AlarmItem":
        return cls(
            alarm_id=data.get("id"),
            time_str=data.get("time_str", "07:00"),
            label=data.get("label", ""),
            enabled=data.get("enabled", True),
            repeat_days=data.get("repeat_days", []),
            sound=data.get("sound", True),
            last_fired_date=data.get("last_fired_date", ""),
            snooze_until=data.get("snooze_until", 0.0),
        )
