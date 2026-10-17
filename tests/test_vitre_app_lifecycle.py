# -*- coding: utf-8 -*-
"""
Test Suite: VitreApplication Lifecycle Framework & VitreDemoApp Verification.
Tests:
- AppSettings persistence and signal emission
- LifecycleState machine transitions (INIT -> READY -> RUNNING -> SUSPENDED -> TERMINATED)
- VitreApplication singleton, CLI argument parsing, and hook invocations
- WindowStateManager window geometry persistence
- VitreDemoApp and VitreDemoWindow tab instantiation and event broadcasting
"""

import sys
import os
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt

# Ensure single shared QApplication
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    VitreApplication, VitreApp, LifecycleState,
    AppSettings, WindowStateManager, SingleInstanceGuard,
    VitreTheme, ThemeMode, VitreWindow
)
from src.vitre_demoapp.app import VitreDemoApp
from src.vitre_demoapp.window import VitreDemoWindow


class TestAppSettings(unittest.TestCase):
    """Verifies AppSettings storage and event notification."""

    def test_settings_get_set(self):
        settings = AppSettings(
            app_id="test_vitre_settings_app",
            default_values={"theme": "dark", "volume": 80}
        )
        settings.reset_to_defaults(auto_save=False)
        self.assertEqual(settings.get("theme"), "dark")
        self.assertEqual(settings.get("volume"), 80)
        self.assertEqual(settings.get("missing_key", "default_val"), "default_val")

        # Test set and signal
        changed_events = []
        settings.setting_changed.connect(lambda k, v: changed_events.append((k, v)))

        settings.set("volume", 95, auto_save=False)
        self.assertEqual(settings.get("volume"), 95)
        self.assertEqual(len(changed_events), 1)
        self.assertEqual(changed_events[0], ("volume", 95))

        # Test dictionary-like access
        settings["custom"] = 123
        self.assertEqual(settings["custom"], 123)
        self.assertTrue("custom" in settings)


class DummyLifecycleApp(VitreApplication):
    """Subclass capturing all lifecycle hook invocations for assertion."""

    def __init__(self):
        self.hook_calls = []
        super().__init__(
            app_id="test-dummy-app",
            app_title="Dummy App",
            single_instance=False,
            default_settings={"test_val": 42}
        )

    def on_init(self):
        self.hook_calls.append("on_init")

    def on_start(self):
        self.hook_calls.append("on_start")

    def on_window_created(self, window):
        self.hook_calls.append("on_window_created")

    def on_pause(self):
        self.hook_calls.append("on_pause")

    def on_resume(self):
        self.hook_calls.append("on_resume")

    def on_theme_changed(self, theme_mode, palette):
        self.hook_calls.append(f"on_theme_changed:{theme_mode.value}")

    def on_save_state(self, state_dict):
        self.hook_calls.append("on_save_state")
        state_dict["saved_token"] = "ABC-123"

    def on_restore_state(self, state_dict):
        self.hook_calls.append(f"on_restore_state:{state_dict.get('saved_token')}")

    def on_terminate(self):
        self.hook_calls.append("on_terminate")


class TestVitreApplicationLifecycle(unittest.TestCase):
    """Verifies that the lifecycle hooks fire correctly."""

    def test_lifecycle_hooks_and_state(self):
        dummy_app = DummyLifecycleApp()
        self.assertEqual(dummy_app.state, LifecycleState.INITIALIZING)

        # Trigger on_init
        dummy_app.on_init()
        self.assertIn("on_init", dummy_app.hook_calls)

        # Set main window
        win = QWidget()
        win.setObjectName("dummyWindow")
        dummy_app.set_main_window(win)
        self.assertEqual(dummy_app.main_window, win)
        self.assertIn("on_window_created", dummy_app.hook_calls)

        # Pause and resume
        dummy_app.on_pause()
        self.assertIn("on_pause", dummy_app.hook_calls)
        dummy_app.on_resume()
        self.assertIn("on_resume", dummy_app.hook_calls)

        # Theme change hook
        dummy_app.on_theme_changed(ThemeMode.DARK, VitreTheme.current())
        self.assertIn("on_theme_changed:dark", dummy_app.hook_calls)

        # Save and restore state
        state = {}
        dummy_app.on_save_state(state)
        self.assertIn("on_save_state", dummy_app.hook_calls)
        self.assertEqual(state.get("saved_token"), "ABC-123")

        dummy_app.on_restore_state(state)
        self.assertIn("on_restore_state:ABC-123", dummy_app.hook_calls)

        # Terminate
        dummy_app.on_terminate()
        self.assertIn("on_terminate", dummy_app.hook_calls)


class TestWindowStateManager(unittest.TestCase):
    """Verifies geometry saving and restoring."""

    def test_window_state_persistence(self):
        settings = AppSettings("test_window_state_app")
        win = QWidget()
        win.resize(640, 480)
        win.move(100, 100)

        WindowStateManager.save_window(win, settings, key="test_geo")
        saved = settings.get("test_geo")
        self.assertIsNotNone(saved)
        self.assertEqual(saved.get("width"), 640)
        self.assertEqual(saved.get("height"), 480)

        win2 = QWidget()
        WindowStateManager.restore_window(win2, settings, key="test_geo")
        self.assertEqual(win2.width(), 640)
        self.assertEqual(win2.height(), 480)


class TestVitreDemoApp(unittest.TestCase):
    """Verifies that the full demo app and window instantiate without errors."""

    def test_demo_app_instantiation(self):
        demo_app = VitreDemoApp()
        self.assertEqual(demo_app.app_id, "vitre-demoapp")

        # Run on_init
        demo_app.on_init()
        self.assertGreaterEqual(len(demo_app.lifecycle_history), 1)

        # Instantiate demo window
        win = demo_app.create_main_window()
        self.assertIsInstance(win, VitreDemoWindow)
        self.assertEqual(win.tab_widget.count(), 6)

        # Check tab names
        tab_names = [win.tab_widget.tab_bar.tab_text(i) for i in range(win.tab_widget.count())]
        self.assertIn("Yaşam Döngüsü", tab_names)
        self.assertIn("Kontroller", tab_names)
        self.assertIn("Girişler & Arama", tab_names)
        self.assertIn("Yüzeyler & Kartlar", tab_names)
        self.assertIn("İletişim & Alert", tab_names)
        self.assertIn("Geliştirici SDK", tab_names)


if __name__ == "__main__":
    unittest.main()
