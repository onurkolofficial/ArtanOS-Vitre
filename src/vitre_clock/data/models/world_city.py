# -*- coding: utf-8 -*-
"""
Vitre Clock - WorldCity Data Model & Catalog
Represents a global world clock city, offset, and curated city list.
"""

from datetime import datetime
from typing import Dict, Any, List

from src.vitre_clock.core.time_utils import get_city_time, get_relative_time_diff


class WorldCity:
    """Represents a city in the World Clock view."""

    def __init__(self, city_id: str, name: str, country: str, offset_hours: float, icon: str = "🏙️"):
        self.id = city_id
        self.name = name
        self.country = country
        self.offset_hours = float(offset_hours)
        self.icon = icon

    def get_time(self) -> datetime:
        """Returns current datetime for this city."""
        return get_city_time(self.offset_hours)

    def get_diff_str(self) -> str:
        """Returns relative time diff from local time, e.g. '+3 hours', 'Same time'."""
        return get_relative_time_diff(self.offset_hours)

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


# Curated catalog of global world cities for selection
POPULAR_CITIES: List[WorldCity] = [
    WorldCity("istanbul", "İstanbul", "Türkiye", 3.0, "globe"),
    WorldCity("london", "London", "United Kingdom", 0.0, "globe"),
    WorldCity("new_york", "New York", "United States", -5.0, "globe"),
    WorldCity("tokyo", "Tokyo", "Japan", 9.0, "globe"),
    WorldCity("paris", "Paris", "France", 1.0, "globe"),
    WorldCity("berlin", "Berlin", "Germany", 1.0, "globe"),
    WorldCity("dubai", "Dubai", "UAE", 4.0, "globe"),
    WorldCity("sydney", "Sydney", "Australia", 11.0, "globe"),
    WorldCity("singapore", "Singapore", "Singapore", 8.0, "globe"),
    WorldCity("los_angeles", "Los Angeles", "United States", -8.0, "globe"),
    WorldCity("baku", "Bakı", "Azərbaycan", 4.0, "globe"),
    WorldCity("moscow", "Москва", "Россия", 3.0, "globe"),
    WorldCity("beijing", "Beijing", "China", 8.0, "globe"),
    WorldCity("seoul", "Seoul", "South Korea", 9.0, "globe"),
    WorldCity("rome", "Roma", "Italia", 1.0, "globe"),
]
