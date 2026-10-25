# -*- coding: utf-8 -*-
"""
Vitre Clock - Master Clock Controller (ClockController)
Orchestrates application navigation, World Clock city selections, display modes,
and acts as root coordinator for Alarm, Stopwatch, and Timer controllers.
"""

from typing import List, Optional

from PySide6.QtCore import QObject, Signal

from src.vitre_clock.core.constants import (
    TAB_CLOCK, ALL_TABS, MODE_BOTH, ALL_CLOCK_MODES
)
from src.vitre_clock.data.models.world_city import WorldCity, POPULAR_CITIES
from src.vitre_clock.data.storage.clock_storage import ClockStorage
from .alarm_controller import AlarmController
from .stopwatch_controller import StopwatchController
from .timer_controller import TimerController


class ClockController(QObject):
    """
    Root Controller for Vitre Clock. Coordinates state across sub-controllers and views.
    """

    tab_changed = Signal(str)                  # (tab_key: str)
    display_mode_changed = Signal(str)         # (mode: "both" | "analog" | "digital")
    world_cities_changed = Signal(list)        # (cities: List[WorldCity])

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.alarm_controller = AlarmController(parent=self)
        self.stopwatch_controller = StopwatchController(parent=self)
        self.timer_controller = TimerController(parent=self)

        self._active_tab: str = TAB_CLOCK
        self._display_mode: str = MODE_BOTH
        self.world_cities: List[WorldCity] = []

        self.load_from_storage()

    def load_from_storage(self):
        """Loads clock preferences and world cities."""
        data = ClockStorage.load()
        self._active_tab = data.get("active_tab", TAB_CLOCK)
        self._display_mode = data.get("clock_display_mode", MODE_BOTH)

        city_ids = data.get("world_cities", ["istanbul", "london", "new_york", "tokyo"])
        catalog = {c.id: c for c in POPULAR_CITIES}
        self.world_cities = [catalog[cid] for cid in city_ids if cid in catalog]

    def save_to_storage(self):
        """Persists current navigation and world city preferences."""
        data = ClockStorage.load()
        data["active_tab"] = self._active_tab
        data["clock_display_mode"] = self._display_mode
        data["world_cities"] = [c.id for c in self.world_cities]
        ClockStorage.save(data)

    # --- Navigation Tabs ---

    @property
    def current_tab(self) -> str:
        return self._active_tab

    def set_tab(self, tab_key: str):
        """Switches active navigation tab."""
        if tab_key in ALL_TABS:
            changed = (tab_key != self._active_tab)
            self._active_tab = tab_key
            if changed:
                self.save_to_storage()
            self.tab_changed.emit(self._active_tab)

    # --- Clock Display Mode ---

    @property
    def display_mode(self) -> str:
        return self._display_mode

    def set_display_mode(self, mode: str):
        """Sets clock view display mode ('both', 'analog', 'digital')."""
        if mode in ALL_CLOCK_MODES:
            changed = (mode != self._display_mode)
            self._display_mode = mode
            if changed:
                self.save_to_storage()
            self.display_mode_changed.emit(self._display_mode)

    # --- World Cities Management ---

    def add_city(self, city: WorldCity):
        """Adds a world city to the watch list."""
        if not any(c.id == city.id for c in self.world_cities):
            self.world_cities.append(city)
            self.save_to_storage()
            self.world_cities_changed.emit(self.world_cities)

    def remove_city(self, city_id: str):
        """Removes a city by ID from the watch list."""
        self.world_cities = [c for c in self.world_cities if c.id != city_id]
        self.save_to_storage()
        self.world_cities_changed.emit(self.world_cities)


__all__ = ["ClockController"]
