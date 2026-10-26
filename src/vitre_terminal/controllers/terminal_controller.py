# -*- coding: utf-8 -*-
"""
Vitre Terminal - Controller Subsystem (TerminalController)
Orchestrates tab management, PTY sessions, quick commands, and workspace state synchronization.
"""

import os
from typing import Optional, Dict, List, Any
from PySide6.QtCore import QObject, Signal

from src.vitre_terminal.data.models.tab_model import TerminalTabModel
from src.vitre_terminal.data.models.command_model import QuickCommandItem
from src.vitre_terminal.data.storage.terminal_storage import TerminalStorage, terminal_storage
from src.vitre_terminal.core.constants import DEFAULT_QUICK_COMMANDS


class TerminalController(QObject):
    """
    Central controller orchestrating terminal tabs, lifecycle events, and settings.
    """
    tab_created = Signal(object)          # (TerminalTabModel)
    tab_closed = Signal(str)             # (tab_id)
    tab_switched = Signal(str)           # (tab_id)
    title_changed = Signal(str, str)     # (tab_id, new_title)
    tab_count_changed = Signal(int)      # (count)
    all_tabs_closed = Signal()
    command_executed = Signal(str, str)  # (tab_id, command)
    request_settings = Signal()

    def __init__(self, storage: Optional[TerminalStorage] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.storage = storage or terminal_storage
        self._tabs: Dict[str, TerminalTabModel] = {}
        self._active_tab_id: Optional[str] = None

    @property
    def active_tab_id(self) -> Optional[str]:
        return self._active_tab_id

    @property
    def tabs(self) -> List[TerminalTabModel]:
        return list(self._tabs.values())

    def tab_count(self) -> int:
        return len(self._tabs)

    def get_tab(self, tab_id: str) -> Optional[TerminalTabModel]:
        return self._tabs.get(tab_id)

    def get_active_tab(self) -> Optional[TerminalTabModel]:
        if self._active_tab_id:
            return self._tabs.get(self._active_tab_id)
        return None

    def create_tab(self, command: str = "", working_dir: str = "", title: str = "Terminal") -> TerminalTabModel:
        """Creates and registers a new terminal tab."""
        # Resolve initial working directory based on config if not specified
        if not working_dir:
            mode = self.storage.working_dir_mode
            if mode == "custom" and self.storage.custom_working_dir:
                working_dir = self.storage.custom_working_dir
            elif mode == "last" and self.get_active_tab() and self.get_active_tab().working_dir:
                working_dir = self.get_active_tab().working_dir
            else:
                working_dir = os.path.expanduser("~")

        model = TerminalTabModel(
            title=title,
            working_dir=working_dir,
            command=command,
            is_active=True
        )
        # Deactivate current active tab
        if self._active_tab_id and self._active_tab_id in self._tabs:
            self._tabs[self._active_tab_id].is_active = False

        self._tabs[model.tab_id] = model
        self._active_tab_id = model.tab_id

        self.tab_created.emit(model)
        self.tab_switched.emit(model.tab_id)
        self.tab_count_changed.emit(len(self._tabs))
        return model

    def close_tab(self, tab_id: str) -> bool:
        """Closes the specified tab and activates an adjacent tab if available."""
        if tab_id not in self._tabs:
            return False

        tab_ids = list(self._tabs.keys())
        idx = tab_ids.index(tab_id)

        del self._tabs[tab_id]
        self.tab_closed.emit(tab_id)
        self.tab_count_changed.emit(len(self._tabs))

        if not self._tabs:
            self._active_tab_id = None
            self.all_tabs_closed.emit()
            return True

        if self._active_tab_id == tab_id:
            # Switch to adjacent tab
            remaining_ids = list(self._tabs.keys())
            next_idx = min(idx, len(remaining_ids) - 1)
            new_active_id = remaining_ids[next_idx]
            self.switch_tab(new_active_id)

        return True

    def switch_tab(self, tab_id: str) -> bool:
        """Activates a specific tab."""
        if tab_id not in self._tabs:
            return False

        for tid, tab in self._tabs.items():
            tab.is_active = (tid == tab_id)

        self._active_tab_id = tab_id
        self.tab_switched.emit(tab_id)
        return True

    def switch_next(self) -> Optional[str]:
        """Switches to next tab in sequence."""
        if len(self._tabs) <= 1 or not self._active_tab_id:
            return None
        tab_ids = list(self._tabs.keys())
        curr_idx = tab_ids.index(self._active_tab_id)
        next_id = tab_ids[(curr_idx + 1) % len(tab_ids)]
        self.switch_tab(next_id)
        return next_id

    def switch_prev(self) -> Optional[str]:
        """Switches to previous tab in sequence."""
        if len(self._tabs) <= 1 or not self._active_tab_id:
            return None
        tab_ids = list(self._tabs.keys())
        curr_idx = tab_ids.index(self._active_tab_id)
        prev_id = tab_ids[(curr_idx - 1) % len(tab_ids)]
        self.switch_tab(prev_id)
        return prev_id

    def duplicate_tab(self, tab_id: str) -> Optional[TerminalTabModel]:
        """Duplicates an existing tab with its working directory and title."""
        target = self.get_tab(tab_id)
        if not target:
            return None
        return self.create_tab(
            command=target.command,
            working_dir=target.working_dir,
            title=f"{target.title} (2)"
        )

    def set_tab_title(self, tab_id: str, new_title: str) -> None:
        """Updates the title of a specific tab."""
        tab = self.get_tab(tab_id)
        if tab and tab.title != new_title:
            tab.title = new_title
            self.title_changed.emit(tab_id, new_title)

    def close_other_tabs(self, keep_tab_id: str) -> None:
        """Closes all tabs except the specified one."""
        to_close = [tid for tid in self._tabs if tid != keep_tab_id]
        for tid in to_close:
            self.close_tab(tid)

    def close_right_tabs(self, from_tab_id: str) -> None:
        """Closes all tabs positioned to the right of the specified tab."""
        tab_ids = list(self._tabs.keys())
        if from_tab_id not in tab_ids:
            return
        idx = tab_ids.index(from_tab_id)
        to_close = tab_ids[idx + 1:]
        for tid in to_close:
            self.close_tab(tid)

    def get_quick_commands(self) -> List[QuickCommandItem]:
        """Returns platform-tailored quick commands."""
        is_win = (os.name == "nt")
        items: List[QuickCommandItem] = []
        for q in DEFAULT_QUICK_COMMANDS:
            cmd = q["command_win"] if is_win else q["command_linux"]
            items.append(QuickCommandItem(
                id=q["id"],
                title=q["title"],
                command=cmd,
                icon_name=q["icon"]
            ))
        return items

    def save_session_state(self) -> Dict[str, Any]:
        """Serializes current tabs and active tab state."""
        return {
            "tabs": [t.to_dict() for t in self._tabs.values()],
            "active_tab_id": self._active_tab_id
        }

    def restore_session_state(self, state: Dict[str, Any]) -> None:
        """Restores previously open tabs from session state."""
        saved_tabs = state.get("tabs", [])
        if not saved_tabs:
            return
        # Clear existing tabs
        self._tabs.clear()
        for t_data in saved_tabs:
            model = TerminalTabModel.from_dict(t_data)
            self._tabs[model.tab_id] = model
            self.tab_created.emit(model)

        active_id = state.get("active_tab_id")
        if active_id and active_id in self._tabs:
            self.switch_tab(active_id)
        elif self._tabs:
            self.switch_tab(list(self._tabs.keys())[0])

        self.tab_count_changed.emit(len(self._tabs))
