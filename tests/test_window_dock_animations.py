"""
Unit tests for Window Preview Popup and Window Maximize/Restore/Minimize Animations.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import Qt, QPoint, QSize, QRect

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.widgets import WindowPreviewPopup, DockAppButton, Dock
from src.vitre_shell.window_manager.container import VitreWindowContainer, WindowState, WindowAnimationOverlay
from src.vitre_shell.window_manager.manager import VitreWindowManager


class TestWindowDockAnimations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.theme = Theme(config)
        self.desktop = QWidget()
        self.desktop.resize(1920, 1080)
        self.desktop.show()

        self.wm = VitreWindowManager(self.desktop)
        self.desktop.window_manager = self.wm

    def tearDown(self):
        if hasattr(self.desktop, "_dock_preview_popup") and self.desktop._dock_preview_popup:
            self.desktop._dock_preview_popup.deleteLater()
        self.desktop.deleteLater()

    def test_preview_popup_animations_methods(self):
        """Verify animation helper methods on WindowPreviewPopup."""
        popup = WindowPreviewPopup(self.theme, self.desktop)
        self.assertFalse(popup.isVisible())
        self.assertFalse(popup._is_closing)
        self.assertIsNone(popup._anim_group)

        # In non-running event loop thread, _should_animate returns False safely
        self.assertFalse(popup._should_animate())

        # Test hide_immediate
        popup.setWindowOpacity(0.5)
        popup.hide_immediate()
        self.assertFalse(popup.isVisible())
        self.assertEqual(popup.windowOpacity(), 1.0)
        popup.deleteLater()

    def test_window_animation_overlay_fallback(self):
        """Verify WindowAnimationOverlay paints even without a captured pixmap."""
        overlay = WindowAnimationOverlay(
            pixmap=None,
            parent=self.desktop,
            title="Test App",
            icon_name="terminal"
        )
        overlay.resize(400, 300)
        overlay.set_opacity(0.8)
        self.assertEqual(overlay.get_opacity(), 0.8)

        # Triggers paintEvent with None pixmap, ensuring no exceptions
        overlay.show()
        overlay.repaint()
        self.assertTrue(overlay.isVisible())
        overlay.deleteLater()

    def test_get_dock_target_rect_exact_button_mapping(self):
        """Verify that VitreWindowContainer finds the exact dock button geometry."""
        # Create a mock dock on desktop
        dock = QWidget(self.desktop)
        dock.setObjectName("mockDock")
        dock.setGeometry(800, 1030, 320, 48)
        dock.app_buttons = {}

        btn = DockAppButton(
            app={"id": "vitre-calculator", "name": "Calculator", "exec": "vitre-calculator", "icon": "calculator"},
            theme=self.theme,
            parent=dock
        )
        btn.setGeometry(40, 4, 40, 40)
        btn.show()
        dock.app_buttons["vitre-calculator"] = btn
        dock.show()

        self.desktop.dock = dock

        win = VitreWindowContainer(
            app_id="vitre-calculator",
            title="Calculator",
            icon_name="calculator",
            parent=self.desktop,
            initial_size=QSize(400, 500),
            theme=self.theme
        )
        win.show()

        target_rect = win.get_dock_target_rect()
        btn_desktop_pos = btn.mapTo(self.desktop, QPoint(0, 0))

        # Must map to the exact button coordinates
        self.assertEqual(target_rect.x(), btn_desktop_pos.x())
        self.assertEqual(target_rect.y(), btn_desktop_pos.y())
        self.assertEqual(target_rect.width(), btn.width())
        self.assertEqual(target_rect.height(), btn.height())

        win.deleteLater()
        btn.deleteLater()
        dock.deleteLater()

    def test_maximize_and_restore_state_transitions(self):
        """Verify maximize and restore geometry transitions and state."""
        win = VitreWindowContainer(
            app_id="vitre-notes",
            title="Notes",
            icon_name="notes",
            parent=self.desktop,
            initial_size=QSize(600, 400),
            theme=self.theme
        )
        win.setGeometry(100, 100, 600, 400)
        win.show()

        # Non-animated test execution (loopLevel == 0)
        win.maximize(animate=False)
        self.assertEqual(win.window_state, WindowState.MAXIMIZED)
        self.assertFalse(win.shadow.isEnabled())

        win.restore(animate=False)
        self.assertEqual(win.window_state, WindowState.NORMAL)
        self.assertEqual(win.geometry(), QRect(100, 100, 600, 400))
        self.assertTrue(win.shadow.isEnabled())

        win.deleteLater()

    def test_minimize_and_restore_from_minimized(self):
        """Verify minimize renders preview and restores cleanly."""
        win = VitreWindowContainer(
            app_id="vitre-terminal",
            title="Terminal",
            icon_name="terminal",
            parent=self.desktop,
            initial_size=QSize(600, 400),
            theme=self.theme
        )
        win.setGeometry(150, 150, 600, 400)
        win.show()

        win.minimize(animate=False)
        self.assertEqual(win.window_state, WindowState.MINIMIZED)
        self.assertTrue(win.isHidden())
        self.assertIsNotNone(win._cached_preview_pixmap)

        win.restore_from_minimized(animate=False)
        self.assertEqual(win.window_state, WindowState.NORMAL)
        self.assertFalse(win.isHidden())
        self.assertEqual(win.geometry(), QRect(150, 150, 600, 400))

        win.deleteLater()


if __name__ == "__main__":
    unittest.main()
