# -*- coding: utf-8 -*-
"""
Vitre Settings - Settings Controller (SettingsController)
Orchestrates application navigation, history tracking, search queries,
deep linking, and persistence bridging between UI and settings state.
"""

from typing import Optional, List, Dict, Any
from PySide6.QtCore import QObject, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_settings.core.constants import (
    TAB_INDEX_MAP, TAB_HOME, TAB_APPS, TAB_APP_NOTIFICATIONS, TAB_APP_PERMISSIONS, NAV_STRUCTURE
)


class SettingsController(QObject):
    """
    Central Controller for Vitre Settings.
    Decouples UI Presentation from navigation logic, search indexing,
    deep-linking, and session persistence.
    """

    tab_changed = Signal(str, str)            # (tab_id, title)
    history_changed = Signal(bool, bool)      # (can_go_back, can_go_forward)
    search_query_changed = Signal(str)        # (query)
    app_detail_requested = Signal(str)        # (app_id)
    app_permissions_requested = Signal(str)   # (app_id)
    app_notifications_requested = Signal(str) # (app_id)

    def __init__(self, start_tab: str = TAB_HOME, parent: Optional[QObject] = None):
        super().__init__(parent)
        initial_tab = start_tab if start_tab in TAB_INDEX_MAP else TAB_HOME
        self._current_tab: str = initial_tab
        self._history: List[str] = [initial_tab]
        self._history_idx: int = 0
        self._search_query: str = ""

    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    @property
    def current_tab(self) -> str:
        """Returns the active tab identifier."""
        return self._current_tab

    @property
    def history(self) -> List[str]:
        """Returns the current navigation history stack."""
        return list(self._history)

    @property
    def history_index(self) -> int:
        """Returns the current position in the navigation history stack."""
        return self._history_idx

    @property
    def can_go_back(self) -> bool:
        """Returns True if backward navigation in history is possible."""
        return self._history_idx > 0

    @property
    def can_go_forward(self) -> bool:
        """Returns True if forward navigation in history is possible."""
        return self._history_idx < len(self._history) - 1

    @property
    def search_query(self) -> str:
        """Returns active search filter query."""
        return self._search_query

    # -------------------------------------------------------------------------
    # Navigation & History Methods
    # -------------------------------------------------------------------------
    def navigate_to(self, tab_id: str, record_history: bool = True) -> bool:
        """
        Navigates to the given tab identifier.
        Updates history stack and emits tab_changed and history_changed signals.
        """
        if tab_id not in TAB_INDEX_MAP:
            return False

        self._current_tab = tab_id

        if record_history:
            if not self._history or self._history[self._history_idx] != tab_id:
                self._history = self._history[:self._history_idx + 1]
                self._history.append(tab_id)
                self._history_idx = len(self._history) - 1

        title = self.get_tab_title(tab_id)
        self.tab_changed.emit(tab_id, title)
        self.history_changed.emit(self.can_go_back, self.can_go_forward)
        return True

    def go_back(self) -> Optional[str]:
        """Navigates to previous tab in history if available."""
        if self.can_go_back:
            self._history_idx -= 1
            prev_tab = self._history[self._history_idx]
            self._current_tab = prev_tab
            title = self.get_tab_title(prev_tab)
            self.tab_changed.emit(prev_tab, title)
            self.history_changed.emit(self.can_go_back, self.can_go_forward)
            return prev_tab
        return None

    def go_forward(self) -> Optional[str]:
        """Navigates to next tab in history if available."""
        if self.can_go_forward:
            self._history_idx += 1
            next_tab = self._history[self._history_idx]
            self._current_tab = next_tab
            title = self.get_tab_title(next_tab)
            self.tab_changed.emit(next_tab, title)
            self.history_changed.emit(self.can_go_back, self.can_go_forward)
            return next_tab
        return None

    def get_tab_title(self, tab_id: str) -> str:
        """Returns the translated title for the specified tab identifier."""
        for item_type, key, icon, title in NAV_STRUCTURE:
            if item_type == "item" and key == tab_id:
                return _(title)
        return _("Settings")

    # -------------------------------------------------------------------------
    # Search Query
    # -------------------------------------------------------------------------
    def set_search_query(self, query: str):
        """Sets and broadcasts active search filter query."""
        self._search_query = query
        self.search_query_changed.emit(query)

    # -------------------------------------------------------------------------
    # Deep-Linking & IPC Actions
    # -------------------------------------------------------------------------
    def open_app_detail(self, app_id: str) -> bool:
        """Deep-links to application detail view under Apps tab."""
        self.navigate_to(TAB_APPS)
        self.app_detail_requested.emit(app_id)
        return True

    def open_app_permissions(self, app_id: str = "") -> bool:
        """Deep-links to application permissions view."""
        self.navigate_to(TAB_APP_PERMISSIONS)
        self.app_permissions_requested.emit(app_id)
        return True

    def open_app_notifications(self, app_id: str = "") -> bool:
        """Deep-links to application notifications view."""
        self.navigate_to(TAB_APP_NOTIFICATIONS)
        self.app_notifications_requested.emit(app_id)
        return True

    # -------------------------------------------------------------------------
    # State Persistence
    # -------------------------------------------------------------------------
    def save_state(self, state_dict: Dict[str, Any]) -> None:
        """Populates session state dictionary with navigation state."""
        state_dict["active_tab"] = self._current_tab
        state_dict["history"] = list(self._history)
        state_dict["history_idx"] = self._history_idx

    def restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores navigation state from saved session dictionary."""
        saved_tab = state_dict.get("active_tab")
        if saved_tab and saved_tab in TAB_INDEX_MAP:
            self.navigate_to(saved_tab, record_history=False)
        saved_hist = state_dict.get("history")
        if isinstance(saved_hist, list) and saved_hist:
            self._history = [t for t in saved_hist if t in TAB_INDEX_MAP] or [self._current_tab]
            self._history_idx = min(state_dict.get("history_idx", len(self._history) - 1), len(self._history) - 1)
            self.history_changed.emit(self.can_go_back, self.can_go_forward)


__all__ = ["SettingsController"]

