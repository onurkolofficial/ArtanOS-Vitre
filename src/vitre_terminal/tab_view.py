import os
import uuid
from typing import Dict, Optional, List
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QStackedWidget, QMessageBox, QApplication, QMenu
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor

from src.vitre_terminal.config import terminal_config
from src.vitre_terminal.tab_bar import VitreTabBar
from src.vitre_terminal.terminal_widget import TerminalWidget
from src.vitre_terminal.icon_helper import IconHelper
from src.vitre_shell.qvitre.menu import QVitreMenu
from src.vitre_locales import _


class TerminalPaneContainer(QWidget):
    """
    Container for a single tab's workspace.
    Single TerminalWidget per tab (split panes removed).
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
        self.tab_bar.search_requested.connect(self._trigger_search)
        self.tab_bar.quick_commands_requested.connect(self._show_quick_commands_menu)
        self.tab_bar.settings_requested.connect(self.open_settings)
        self.main_layout.addWidget(self.tab_bar)

        # 2. Stacked Terminal Pages
        self.stack = QStackedWidget(self)
        self.stack.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("background: transparent;")
        self.main_layout.addWidget(self.stack, 1)

    def attach_to_titlebar(self, titlebar):
        """Attaches this tab view's tab bar to the host window container's titlebar."""
        if hasattr(self, "tab_bar") and self.tab_bar:
            self.main_layout.removeWidget(self.tab_bar)
            if hasattr(titlebar, "setup_tabbed_header"):
                titlebar.setup_tabbed_header(self.tab_bar)
            elif hasattr(titlebar, "header_actions_layout"):
                titlebar.header_actions_layout.addWidget(self.tab_bar, 1)
            if hasattr(titlebar, "container") and hasattr(titlebar.container, "close_window"):
                try:
                    self.all_tabs_closed.connect(titlebar.container.close_window)
                except Exception:
                    pass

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
            self.create_tab(working_dir=orig.working_dir, title=_("Terminal (Copy)"))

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

    def open_settings(self):
        """Displays non-modal terminal settings window."""
        from src.vitre_terminal.settings_dialog import TerminalSettingsDialog
        # Find host container or window
        container = None
        curr = self
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    container = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        target_host = container or self.parentWidget() or self
        # Reuse window's dialog if already open
        try:
            if hasattr(target_host, '_settings_dlg') and target_host._settings_dlg is not None:
                try:
                    if target_host._settings_dlg.isVisible():
                        target_host._settings_dlg.show()
                        target_host._settings_dlg.raise_()
                        target_host._settings_dlg.activateWindow()
                        return
                except RuntimeError:
                    pass
        except Exception:
            pass

        dlg = TerminalSettingsDialog(container or self)
        try:
            target_host._settings_dlg = dlg
        except Exception:
            pass
        if container and hasattr(container, "register_child_dialog"):
            container.register_child_dialog(dlg, is_modal=False)
        dlg.show()
        try:
            dlg.raise_()
            dlg.activateWindow()
        except Exception:
            pass

    def retranslate_ui(self):
        """Propagates language changes to tab bar and active terminal pages."""
        if hasattr(self, "tab_bar") and self.tab_bar:
            self.tab_bar.retranslate_ui()
        for container in self.tab_containers.values():
            for term in container.terminals:
                if hasattr(term, "retranslate_ui"):
                    term.retranslate_ui()

    def _trigger_search(self):
        term = self.get_active_terminal()
        if term:
            term.open_search()

    def _show_quick_commands_menu(self):
        """Displays quick execution commands popup."""
        menu = QVitreMenu(parent=self)

        commands = [
            (_("System Resources (top / htop)"), "htop\n" if os.name != "nt" else "Get-Process\n", "sliders"),
            (_("Disk Usage (df -h)"), "df -h\n" if os.name != "nt" else "Get-PSDrive\n", "folder"),
            (_("Memory Status (free -m)"), "free -m\n" if os.name != "nt" else "Get-CimInstance Win32_OperatingSystem\n", "battery"),
            (_("Network Info (ip addr)"), "ip addr\n" if os.name != "nt" else "ipconfig\n", "network"),
            (_("System Information (uname -a / neofetch)"), "uname -a\n" if os.name != "nt" else "systeminfo\n", "info"),
            (_("Clear Screen (clear)"), "clear\n" if os.name != "nt" else "cls\n", "refresh"),
        ]

        for title, cmd, icon_name in commands:
            act = menu.addAction(title, lambda c=cmd: self._send_quick_cmd(c))
            act.setIcon(IconHelper.icon(icon_name, "#38bdf8", 14))

        menu.exec(QCursor.pos())

    def _send_quick_cmd(self, cmd_str: str):
        term = self.get_active_terminal()
        if term:
            term.pty.write(cmd_str.encode("utf-8"))
