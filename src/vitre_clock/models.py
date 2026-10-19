# -*- coding: utf-8 -*-
"""
Vitre Clock - Data Models and Persistence Layer
Manages Alarms, World Cities, and Settings persistence.
"""

import json
import time
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

from src.vitre_shell.core.i18n import _


class AlarmItem:
    """Represents a scheduled alarm."""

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
        self.repeat_days = repeat_days if repeat_days is not None else []  # 0=Mon..6=Sun, empty=Once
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
        """Returns a user-friendly repeat string (e.g. 'Every Day', 'Weekdays', 'Mon, Wed')."""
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
        """Checks if the alarm should trigger at the given datetime."""
        if not self.enabled:
            return False

        # If snoozed, check snooze expiry
        cur_ts = now.timestamp()
        if self.snooze_until > 0:
            if cur_ts >= self.snooze_until:
                return True
            return False

        # Regular trigger check
        if now.hour == self.hour and now.minute == self.minute:
            today_str = now.strftime("%Y-%m-%d")
            if self.last_fired_date == today_str:
                return False

            weekday = now.weekday()  # 0=Mon, 6=Sun
            if not self.repeat_days or weekday in self.repeat_days:
                return True

        return False

    def mark_fired(self, now: datetime):
        """Marks the alarm as fired for today."""
        self.last_fired_date = now.strftime("%Y-%m-%d")
        self.snooze_until = 0.0
        # If it was a one-time alarm, disable it automatically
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


class WorldCity:
    """Represents a city in the World Clock view."""

    def __init__(self, city_id: str, name: str, country: str, offset_hours: float, icon: str = "🏙️"):
        self.id = city_id
        self.name = name
        self.country = country
        self.offset_hours = offset_hours
        self.icon = icon

    def get_time(self) -> datetime:
        """Returns current datetime for this city."""
        utc_now = datetime.now(timezone.utc)
        return utc_now + timedelta(hours=self.offset_hours)

    def get_diff_str(self) -> str:
        """Returns relative time diff from local time, e.g. '+3 hours', 'Same time'."""
        local_utc_offset = (datetime.now().astimezone().utcoffset() or timedelta(0)).total_seconds() / 3600.0
        diff = round(self.offset_hours - local_utc_offset)
        if diff == 0:
            return _("Same time")
        elif diff > 0:
            return f"+{diff} " + _("hours")
        else:
            return f"{diff} " + _("hours")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "country": self.country,
            "offset_hours": self.offset_hours,
            "icon": self.icon,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "WorldCity":
        return cls(
            city_id=d.get("id", "utc"),
            name=d.get("name", "UTC"),
            country=d.get("country", ""),
            offset_hours=float(d.get("offset_hours", 0.0)),
            icon=d.get("icon", "🏙️"),
        )


# Curated catalog of global world cities for easy selection
POPULAR_CITIES: List[WorldCity] = [
    WorldCity("istanbul", "İstanbul", "Türkiye", 3.0, "🕌"),
    WorldCity("london", "London", "United Kingdom", 0.0, "🇬🇧"),
    WorldCity("new_york", "New York", "United States", -5.0, "🗽"),
    WorldCity("tokyo", "Tokyo", "Japan", 9.0, "🗼"),
    WorldCity("paris", "Paris", "France", 1.0, "🥖"),
    WorldCity("berlin", "Berlin", "Germany", 1.0, "🇩🇪"),
    WorldCity("dubai", "Dubai", "UAE", 4.0, "🇦🇪"),
    WorldCity("sydney", "Sydney", "Australia", 11.0, "🦘"),
    WorldCity("singapore", "Singapore", "Singapore", 8.0, "🦁"),
    WorldCity("los_angeles", "Los Angeles", "United States", -8.0, "🌴"),
    WorldCity("baku", "Bakı", "Azərbaycan", 4.0, "🇦🇿"),
    WorldCity("moscow", "Москва", "Россия", 3.0, "🇷🇺"),
    WorldCity("beijing", "Beijing", "China", 8.0, "🏮"),
    WorldCity("seoul", "Seoul", "South Korea", 9.0, "🇰🇷"),
    WorldCity("rome", "Roma", "Italia", 1.0, "🇮🇹"),
]


class LapRecord:
    """Represents a lap time entry in the stopwatch."""

    def __init__(self, lap_num: int, lap_ms: int, total_ms: int):
        self.lap_num = lap_num
        self.lap_ms = lap_ms
        self.total_ms = total_ms

    @staticmethod
    def format_ms(ms: int) -> str:
        """Formats milliseconds into mm:ss.cc or hh:mm:ss.cc."""
        total_seconds = ms // 1000
        centiseconds = (ms % 1000) // 10
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"
        return f"{minutes:02d}:{seconds:02d}.{centiseconds:02d}"


class ClockStorage:
    """Persistent storage for clock alarms and world cities."""

    CONFIG_FILE = Path.home() / ".config" / "vitre" / "clock_data.json"

    @classmethod
    def load(cls) -> Dict[str, Any]:
        """Loads clock data from disk or returns default configuration."""
        try:
            if cls.CONFIG_FILE.exists():
                with open(cls.CONFIG_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass

        # Defaults
        return {
            "alarms": [
                {
                    "id": "alarm_default_1",
                    "time_str": "07:30",
                    "label": "Sabah Uyanış",
                    "enabled": True,
                    "repeat_days": [0, 1, 2, 3, 4],  # Weekdays
                    "sound": True,
                    "last_fired_date": "",
                    "snooze_until": 0.0,
                },
                {
                    "id": "alarm_default_2",
                    "time_str": "09:00",
                    "label": "İş / Toplantı",
                    "enabled": False,
                    "repeat_days": [0, 1, 2, 3, 4],
                    "sound": True,
                    "last_fired_date": "",
                    "snooze_until": 0.0,
                },
            ],
            "world_cities": ["istanbul", "london", "new_york", "tokyo"],
            "clock_display_mode": "both",  # "analog", "digital", "both"
            "last_timer_seconds": 300,  # 5 min
        }

    @classmethod
    def save(cls, data: Dict[str, Any]) -> bool:
        """Saves clock data safely to disk."""
        try:
            cls.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(cls.CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False
