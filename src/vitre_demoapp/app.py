# -*- coding: utf-8 -*-
"""
Vitre Demo App - Application Lifecycle Implementation (VitreDemoApp)
Demonstrates the full life-cycle integration, reactive signals, and state persistence.
"""

import sys
import os
import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import Signal, QObject, QTimer
from PySide6.QtWidgets import QWidget

from src.vitre_ui import VitreApplication, VitrePalette, ThemeMode
from src.vitre_demoapp.window import VitreDemoWindow


class VitreDemoApp(VitreApplication):
    """
    Showcase application demonstrating the Vitre Desktop application lifecycle.
    Logs each lifecycle transition to an event bus so the UI can visualize it in real-time.
    """
    # UI event bus for lifecycle inspection: (timestamp, event_name, details, status_level)
    lifecycle_event_emitted = Signal(str, str, str, str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id="vitre-demoapp",
            app_title="Vitre Demo & SDK Showcase",
            icon="app",
            version="1.0.0.202612",
            single_instance=False,
            default_settings={
                "demo_counter": 0,
                "last_active_tab": 0,
                "diagnostic_verbose": True,
                "accent_color": "#0ea5e9"
            },
            parent=parent
        )
        self.lifecycle_history: List[Dict[str, str]] = []

    def log_lifecycle_event(self, event_name: str, details: str = "", level: str = "info") -> None:
        """Records and broadcasts a lifecycle event."""
        now_str = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        record = {
            "time": now_str,
            "event": event_name,
            "details": details,
            "level": level
        }
        self.lifecycle_history.append(record)
        self.lifecycle_event_emitted.emit(now_str, event_name, details, level)
        if self.settings.get("diagnostic_verbose", True):
            print(f"[VitreDemoApp - Lifecycle] [{now_str}] {event_name}: {details}")

    # =========================================================================
    # Lifecycle Hooks
    # =========================================================================
    def on_init(self) -> None:
        """Invoked when application initializes settings and basic scaffolding."""
        counter = self.settings.get("demo_counter", 0) + 1
        self.settings.set("demo_counter", counter)
        self.log_lifecycle_event(
            "on_init()",
            f"Initialized with AppSettings (~/.config/artan/apps/vitre-demoapp). Launch count: {counter}",
            "success"
        )

    def create_main_window(self) -> QWidget:
        """Instantiates the primary VitreDemoWindow."""
        self.log_lifecycle_event("create_main_window()", "Creating VitreDemoWindow scaffold with acrylic backdrop.", "info")
        return VitreDemoWindow(app=self)

    def on_window_created(self, window: QWidget) -> None:
        """Invoked immediately after the main window is created."""
        self.log_lifecycle_event("on_window_created()", f"Window object initialized: {window.objectName() or window.__class__.__name__}", "info")

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores previous session state."""
        saved_tab = state_dict.get("active_tab", 0)
        self.log_lifecycle_event(
            "on_restore_state()",
            f"Restoring saved session state: active_tab={saved_tab}",
            "info"
        )
        if isinstance(self.main_window, VitreDemoWindow):
            self.main_window.restore_session_tab(saved_tab)

    def on_start(self) -> None:
        """Invoked after the window is shown and the application is active in the event loop."""
        self.log_lifecycle_event(
            "on_start()",
            "Application entered RUNNING state. Event loop is live and receiving compositor events.",
            "success"
        )

    def on_pause(self) -> None:
        """Invoked when window or system is minimized/suspended."""
        self.log_lifecycle_event("on_pause()", "Application suspended or window minimized. Background animations throttled.", "warning")

    def on_resume(self) -> None:
        """Invoked when window or system returns to active foreground."""
        self.log_lifecycle_event("on_resume()", "Application resumed. Restoring normal refresh rate.", "success")

    def on_theme_changed(self, theme_mode: ThemeMode, palette: VitrePalette) -> None:
        """Invoked when dark/light theme or accent palette changes."""
        self.log_lifecycle_event(
            "on_theme_changed()",
            f"System theme changed to mode='{theme_mode.value}', accent='{palette.accent}'",
            "info"
        )

    def on_locale_changed(self, locale_code: str) -> None:
        """Invoked when language switches."""
        self.log_lifecycle_event("on_locale_changed()", f"System language changed to '{locale_code}'", "info")

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Invoked when a secondary instance triggers single-instance IPC."""
        self.log_lifecycle_event(
            "on_new_instance()",
            f"Secondary instance intercepted! Forwarded args: {args}, cwd: {cwd}",
            "warning"
        )
        super().on_new_instance(args, cwd)

    def on_open_file(self, file_path: str) -> None:
        """Invoked when a file is passed to open."""
        self.log_lifecycle_event("on_open_file()", f"Open file requested for path: {file_path}", "info")
        if isinstance(self.main_window, VitreDemoWindow):
            self.main_window.notify_file_opened(file_path)

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Invoked prior to shutdown to persist session data."""
        if isinstance(self.main_window, VitreDemoWindow):
            state_dict["active_tab"] = self.main_window.get_current_tab_index()
        self.log_lifecycle_event(
            "on_save_state()",
            f"Persisting session state before quitting: {state_dict}",
            "info"
        )

    def on_terminate(self) -> None:
        """Invoked at termination shutdown."""
        self.log_lifecycle_event(
            "on_terminate()",
            "Application terminating. Releasing IPC sockets, flushing settings to disk.",
            "error"
        )
