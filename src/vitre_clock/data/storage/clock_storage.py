# -*- coding: utf-8 -*-
"""
Vitre Clock - Persistent Storage Layer (ClockStorage)
Safe atomic disk serialization for Alarms, World Cities, and Clock configuration.
"""

import json
from pathlib import Path
from typing import Dict, Any


class ClockStorage:
    """Persistent storage for clock alarms and world cities."""

    CONFIG_FILE = Path.home() / ".config" / "vitre" / "clock_data.json"

    @classmethod
    def get_default_data(cls) -> Dict[str, Any]:
        """Returns the default initial clock dataset."""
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
            "last_timer_seconds": 300,      # 5 min
            "active_tab": "clock",
        }

    @classmethod
    def load(cls) -> Dict[str, Any]:
        """Loads clock data from disk or returns default configuration."""
        try:
            if cls.CONFIG_FILE.exists():
                with open(cls.CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
        except Exception:
            pass

        return cls.get_default_data()

    @classmethod
    def save(cls, data: Dict[str, Any]) -> bool:
        """Saves clock data safely and atomically to disk."""
        try:
            cls.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = cls.CONFIG_FILE.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            tmp_path.replace(cls.CONFIG_FILE)
            return True
        except Exception:
            try:
                # Direct fallback write
                with open(cls.CONFIG_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                return True
            except Exception:
                return False


__all__ = ["ClockStorage"]
