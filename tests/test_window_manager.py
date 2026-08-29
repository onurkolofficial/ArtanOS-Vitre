"""
Unit Tests for LinOS Shell Window Manager
Tests LinOSWindowContainer, LinOSTitleBar, LinOSWindowManager,
window creation, focus switching, maximize/restore/minimize, and safe work area snapping.
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import QSize, QRect, QPoint, Qt

# Ensure application is available for Qt GUI components
app = QApplication.instance()
if not app:
    app = QApplication(sys.argv)

from src.linos_shell.window_manager.container import LinOSWindowContainer, LinOSTitleBar, WindowState
from src.linos_shell.window_manager.manager import LinOSWindowManager


class TestLinOSWindowManager(unittest.TestCase):
    def setUp(self):
        self.mock_desktop = QWidget()
        self.mock_desktop.resize(1920, 1080)
        self.mock_desktop.top_panel_height = 36
        self.mock_desktop.bottom_inset = 68
        self.mock_desktop.show()
        self.wm = LinOSWindowManager(self.mock_desktop)

    def tearDown(self):
        for app_id in list(self.wm.windows.keys()):
            self.wm.close_app(app_id)
        self.mock_desktop.deleteLater()

    def test_open_embedded_window(self):
        """Tests opening an embedded application container."""
        def make_content():
            lbl = QLabel("Test App Content")
            return lbl

        container = self.wm.open_app(
            app_id="test-app",
            title="Test App",
            content_factory=make_content,
            icon_name="settings",
            initial_size=QSize(800, 500)
        )

        self.assertIsNotNone(container)
        self.assertEqual(container.app_id, "test-app")
        self.assertEqual(container.title, "Test App")
        self.assertTrue(self.wm.is_app_open("test-app"))
        self.assertEqual(self.wm.active_window, container)
        self.assertEqual(container.window_state, WindowState.NORMAL)

    def test_maximize_and_restore_window(self):
        """Tests window maximizing to safe work area with top panel gap and restoring."""
        container = self.wm.open_app(
            app_id="test-max",
            title="Maximize Test",
            content_factory=lambda: QLabel("Content"),
            initial_size=QSize(600, 400)
        )

        # Maximize in dual mode (with top panel and 6px gap)
        container.maximize()
        self.assertEqual(container.window_state, WindowState.MAXIMIZED)
        expected_y = 36 + 6  # 36px top panel + 6px comfortable gap
        self.assertEqual(container.y(), expected_y)
        self.assertEqual(container.width(), self.mock_desktop.width())

        # Restore
        container.restore()
        self.assertEqual(container.window_state, WindowState.NORMAL)
        self.assertEqual(container.width(), 600)
        self.assertEqual(container.height(), 400)

    def test_maximize_single_bottom_panel_mode(self):
        """Tests window maximizing to the very top edge (y=0) in single bottom panel mode."""
        self.mock_desktop.top_panel = None
        self.mock_desktop.top_panel_height = 0

        container = self.wm.open_app(
            app_id="test-single-panel",
            title="Single Panel Test",
            content_factory=lambda: QLabel("Content"),
        )

        container.maximize()
        self.assertEqual(container.window_state, WindowState.MAXIMIZED)
        self.assertEqual(container.y(), 0)  # Top edge flush!

    def test_minimize_and_restore_via_manager(self):
        """Tests minimizing and restoring embedded window."""
        container = self.wm.open_app(
            app_id="test-min",
            title="Minimize Test",
            content_factory=lambda: QLabel("Content"),
        )

        self.wm.minimize_app("test-min")
        self.assertEqual(container.window_state, WindowState.MINIMIZED)
        self.assertFalse(container.isVisible())

        # Toggle or activate restores it
        self.wm.activate_window(container)
        self.assertEqual(container.window_state, WindowState.NORMAL)
        self.assertTrue(container.isVisible())

    def test_focus_switching_between_windows(self):
        """Tests Z-order and active focus management across multiple windows."""
        win1 = self.wm.open_app("app1", "App 1", lambda: QLabel("1"))
        win2 = self.wm.open_app("app2", "App 2", lambda: QLabel("2"))

        self.assertEqual(self.wm.active_window, win2)
        self.assertTrue(win2._is_active)
        self.assertFalse(win1._is_active)

        # Switch focus back to win1
        self.wm.activate_window(win1)
        self.assertEqual(self.wm.active_window, win1)
        self.assertTrue(win1._is_active)
        self.assertFalse(win2._is_active)

        # Clear focus (e.g. desktop click)
        self.wm.clear_active_focus()
        self.assertIsNone(self.wm.active_window)
        self.assertFalse(win1._is_active)
        self.assertFalse(win2._is_active)

    def test_toggle_app(self):
        """Tests dock toggle behavior (clicking active window minimizes, clicking minimized/other restores)."""
        win = self.wm.open_app("app-toggle", "Toggle App", lambda: QLabel("T"))
        self.assertEqual(self.wm.active_window, win)

        # First toggle when active: minimizes
        self.wm.toggle_app("app-toggle", "Toggle App", lambda: QLabel("T"))
        self.assertEqual(win.window_state, WindowState.MINIMIZED)

        # Second toggle: restores
        self.wm.toggle_app("app-toggle", "Toggle App", lambda: QLabel("T"))
        self.assertEqual(win.window_state, WindowState.NORMAL)
        self.assertEqual(self.wm.active_window, win)

    def test_light_and_dark_theme_adaptability(self):
        """Tests live light/dark theme propagation and color tokens."""
        class MockTheme:
            def __init__(self, mode="dark"):
                self.mode = mode
                self.accent = "#3b82f6"

        win = self.wm.open_app("theme-test", "Theme Test", lambda: QLabel("Theme"))
        
        # Test dark theme
        dark_theme = MockTheme("dark")
        self.wm.update_theme(dark_theme)
        self.assertEqual(win.theme.mode, "dark")
        self.assertEqual(win.titlebar.theme.mode, "dark")

        # Test light theme
        light_theme = MockTheme("light")
        self.wm.update_theme(light_theme)
        self.assertEqual(win.theme.mode, "light")
        self.assertEqual(win.titlebar.theme.mode, "light")

    def test_open_settings_and_terminal_embedded(self):
        """Tests opening real LinOS Settings, Terminal, and Files widgets in the embedded window host."""
        from src.linos_settings.window import create_settings_widget
        from src.linos_terminal.window import create_terminal_widget
        from src.linos_files.window import create_files_widget

        # Open Settings
        settings_win = self.wm.open_app(
            app_id="linos-settings",
            title="LinOS Settings",
            content_factory=lambda: create_settings_widget(start_tab="home"),
            icon_name="settings"
        )
        self.assertIsNotNone(settings_win)
        self.assertTrue(self.wm.is_app_open("linos-settings"))

        # Open Terminal
        terminal_win = self.wm.open_app(
            app_id="linos-terminal",
            title="Terminal",
            content_factory=lambda: create_terminal_widget(),
            icon_name="terminal"
        )
        self.assertIsNotNone(terminal_win)
        self.assertTrue(self.wm.is_app_open("linos-terminal"))

        # Open Files
        files_win = self.wm.open_app(
            app_id="linos-files",
            title="Files",
            content_factory=lambda: create_files_widget(),
            icon_name="folder"
        )
        self.assertIsNotNone(files_win)
        self.assertTrue(self.wm.is_app_open("linos-files"))

        # Open Store
        from src.linos_store.window import create_store_widget
        store_win = self.wm.open_app(
            app_id="linos-store",
            title="LinOS Store",
            content_factory=lambda: create_store_widget(),
            icon_name="store"
        )
        self.assertIsNotNone(store_win)
        self.assertTrue(self.wm.is_app_open("linos-store"))


if __name__ == "__main__":
    unittest.main()
