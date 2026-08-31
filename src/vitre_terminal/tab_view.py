"""
Vitre Terminal - Tab View Manager & Split Pane Controller
Manages multiple terminal tabs, split panes (horizontal/vertical), and keyboard navigation.
"""

import uuid
from typing import Dict, Optional, List
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QStackedWidget, QSplitter, QMessageBox, QApplication
)
from PySide6.QtCore import Qt, Signal

from src.vitre_terminal.config import terminal_config
from src.vitre_terminal.tab_bar import VitreTabBar
from src.vitre_terminal.terminal_widget import TerminalWidget


class TerminalPaneContainer(QWidget):
    """
    Container for a single tab's workspace.
    Supports single TerminalWidget or nested QSplitter panes.
    """
    title_updated = Signal(str)
    all_panes_exited = Signal()
    request_settings = Signal()

    def __init__(self, tab_id: str, command: str = "", working_dir: str = "", parent=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self.working_dir = working_dir
        self.active_terminal: Optional[TerminalWidget] = None
        self.terminals: List[TerminalWidget] = []
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)

        # Initial Terminal
        self.splitter: Optional[QSplitter] = None
        self._add_initial_terminal(command, working_dir)

    def _add_initial_terminal(self, command: str, working_dir: str):
        term = TerminalWidget(command=command, working_dir=working_dir, parent=self)
        term.title_changed.connect(self._on_term_title_changed)
        term.process_exited.connect(lambda code: self._on_term_exited(term, code))
        term.request_settings.connect(self.request_settings.emit)
        
        self.terminals.append(term)
        self.active_terminal = term
        self.layout.addWidget(term)

    def _on_term_title_changed(self, title: str):
        self.title_updated.emit(title)

    def _on_term_exited(self, term: TerminalWidget, code: int):
        if term in self.terminals:
            self.terminals.remove(term)
            term.deleteLater()

        if not self.terminals:
            self.all_panes_exited.emit()
        else:
            self.active_terminal = self.terminals[0]
            self.active_terminal.setFocus()

    def split(self, orientation: Qt.Orientation = Qt.Orientation.Horizontal):
        """Splits active terminal pane horizontally or vertically."""
        if not self.active_terminal:
            return

        # Create new terminal pane with same working directory
        new_term = TerminalWidget(
            command="",
            working_dir=self.working_dir,
            parent=self
        )
        new_term.title_changed.connect(self._on_term_title_changed)
        new_term.process_exited.connect(lambda code: self._on_term_exited(new_term, code))
        new_term.request_settings.connect(self.request_settings.emit)
        self.terminals.append(new_term)

        # Setup or update splitter
        if self.splitter is None:
            # First split: remove initial terminal from main layout and wrap in splitter
            self.layout.removeWidget(self.active_terminal)
            
            self.splitter = QSplitter(orientation, self)
            self.splitter.setStyleSheet("""
                QSplitter::handle {
                    background: rgba(56, 189, 248, 0.3);
                }
                QSplitter::handle:hover {
                    background: #38bdf8;
                }
            """)
            self.splitter.addWidget(self.active_terminal)
            self.splitter.addWidget(new_term)
            self.layout.addWidget(self.splitter)
        else:
            self.splitter.setOrientation(orientation)
            self.splitter.addWidget(new_term)

        new_term.setFocus()
        self.active_terminal = new_term


class VitreTabView(QWidget):
    """
    Complete Tab View Widget containing the Tab Bar and Stacked Terminal Containers.
    """
    tab_count_changed = Signal(int)
    all_tabs_closed = Signal()
    active_title_changed = Signal(str)
    request_settings = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = terminal_config
        self.tab_containers: Dict[str, TerminalPaneContainer] = {}
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")

        self._init_ui()

    def _init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # 1. Custom Artan Linux Tab Bar
        self.tab_bar = VitreTabBar(self)
        self.tab_bar.new_tab_requested.connect(self.create_tab)
        self.tab_bar.tab_selected.connect(self.switch_to_tab)
        self.tab_bar.close_tab_requested.connect(self.close_tab)
        self.tab_bar.duplicate_tab_requested.connect(self.duplicate_tab)
        self.tab_bar.close_other_tabs_requested.connect(self.close_other_tabs)
        self.tab_bar.close_right_tabs_requested.connect(self.close_right_tabs)
        self.main_layout.addWidget(self.tab_bar)

        # 2. Stacked Terminal Pages
        self.stack = QStackedWidget(self)
        self.stack.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("background: transparent;")
        self.main_layout.addWidget(self.stack, 1)

    def create_tab(self, command: str = "", working_dir: str = "", title: str = "Terminal") -> str:
        """Creates and focuses a new terminal tab."""
        tab_id = f"tab_{uuid.uuid4().hex[:8]}"

        # Resolve initial working dir
        resolved_dir = working_dir or self.config.get_resolved_working_dir()

        container = TerminalPaneContainer(
            tab_id=tab_id,
            command=command,
            working_dir=resolved_dir,
            parent=self.stack
        )
        container.title_updated.connect(lambda t: self._on_container_title(tab_id, t))
        container.all_panes_exited.connect(lambda: self._on_panes_exited(tab_id))
        container.request_settings.connect(self.request_settings.emit)

        self.tab_containers[tab_id] = container
        self.stack.addWidget(container)

        self.tab_bar.add_tab(tab_id=tab_id, title=title)
        self.switch_to_tab(tab_id)

        self.tab_count_changed.emit(len(self.tab_containers))
        return tab_id

    def close_tab(self, tab_id: str):
        """Closes a specific tab."""
        if tab_id not in self.tab_containers:
            return

        container = self.tab_containers.pop(tab_id)
        self.stack.removeWidget(container)
        self.tab_bar.remove_tab(tab_id)
        container.deleteLater()

        count = len(self.tab_containers)
        self.tab_count_changed.emit(count)

        if count > 0:
            # Switch to first remaining tab
            next_tab_id = list(self.tab_containers.keys())[-1]
            self.switch_to_tab(next_tab_id)
        else:
            self.all_tabs_closed.emit()

    def duplicate_tab(self, tab_id: str):
        """Duplicates tab with the same working directory."""
        if tab_id in self.tab_containers:
            orig = self.tab_containers[tab_id]
            self.create_tab(working_dir=orig.working_dir, title="Terminal (Kopya)")

    def close_other_tabs(self, keep_tab_id: str):
        """Closes all tabs except the specified one."""
        for tid in list(self.tab_containers.keys()):
            if tid != keep_tab_id:
                self.close_tab(tid)

    def close_right_tabs(self, current_tab_id: str):
        """Closes all tabs to the right of current tab."""
        all_ids = [t.tab_id for t in self.tab_bar.tabs]
        if current_tab_id in all_ids:
            curr_idx = all_ids.index(current_tab_id)
            for tid in all_ids[curr_idx + 1:]:
                self.close_tab(tid)

    def switch_to_tab(self, tab_id: str):
        """Switches display to specified tab."""
        if tab_id in self.tab_containers:
            container = self.tab_containers[tab_id]
            self.stack.setCurrentWidget(container)
            if self.tab_bar.active_tab_id != tab_id:
                self.tab_bar.select_tab(tab_id, emit_signal=False)
            if container.active_terminal:
                container.active_terminal.setFocus()

    def switch_next_tab(self):
        """Ctrl+Tab navigation."""
        all_ids = list(self.tab_containers.keys())
        if len(all_ids) > 1 and self.tab_bar.active_tab_id:
            curr_idx = all_ids.index(self.tab_bar.active_tab_id)
            next_id = all_ids[(curr_idx + 1) % len(all_ids)]
            self.switch_to_tab(next_id)

    def switch_prev_tab(self):
        """Ctrl+Shift+Tab navigation."""
        all_ids = list(self.tab_containers.keys())
        if len(all_ids) > 1 and self.tab_bar.active_tab_id:
            curr_idx = all_ids.index(self.tab_bar.active_tab_id)
            prev_id = all_ids[(curr_idx - 1 + len(all_ids)) % len(all_ids)]
            self.switch_to_tab(prev_id)

    def switch_to_tab_index(self, index: int):
        """Alt+1..9 navigation."""
        all_ids = list(self.tab_containers.keys())
        if 0 <= index < len(all_ids):
            self.switch_to_tab(all_ids[index])

    def split_active(self, orientation: Qt.Orientation):
        """Splits active tab horizontally or vertically."""
        active_id = self.tab_bar.active_tab_id
        if active_id and active_id in self.tab_containers:
            self.tab_containers[active_id].split(orientation)

    def get_active_terminal(self) -> Optional[TerminalWidget]:
        """Returns the currently focused TerminalWidget."""
        active_id = self.tab_bar.active_tab_id
        if active_id and active_id in self.tab_containers:
            return self.tab_containers[active_id].active_terminal
        return None

    def _on_container_title(self, tab_id: str, title: str):
        self.tab_bar.update_tab_title(tab_id, title)
        if tab_id == self.tab_bar.active_tab_id:
            self.active_title_changed.emit(title)

    def _on_panes_exited(self, tab_id: str):
        if self.config.close_tab_on_exit:
            self.close_tab(tab_id)
