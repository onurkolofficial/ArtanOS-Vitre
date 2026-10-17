"""
Unit tests for Bottom Panel DockBar behavior with unpinned running applications.
Verifies:
- QVitrePanel / VitrePanel supports transient running app buttons in single_bottom mode.
- ensure_running_button creates and registers button with transient flag.
- Calling ensure_running_button on already existing app returns existing button without duplicates.
- prune_idle_transient_buttons prunes unpinned apps when window count reaches 0, but retains pinned apps.
- _owning_dock properly identifies QVitrePanel / VitrePanel for context menu operations.
- Pinning / unpinning dynamically updates transient state and persistent configuration.
- update_active_app properly updates active state across dock buttons.
"""

import sys
import os
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint, QPointF

from src.vitre_ui import QVitrePanel, VitrePanel
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.widgets import DockAppButton

# Ensure single shared QApplication
app = QApplication.instance()
if app is None:
    app = QApplication(sys.argv)


class TestBottomPanelDock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = Theme(config)
        cls.bridge = ServiceBridge()

    def setUp(self):
        # Configure test pinned apps
        config.set("dock.pinnedApps", ["terminal", "files", "settings"])
        self.panel = VitrePanel(self.bridge, self.theme, variant="single_bottom")

    def tearDown(self):
        if self.panel:
            self.panel.deleteLater()
            self.panel = None

    def test_alias_equivalence(self):
        """VitrePanel is an alias for QVitrePanel."""
        self.assertIs(VitrePanel, QVitrePanel)
        self.assertIsInstance(self.panel, QVitrePanel)

    def test_pinned_apps_initialized(self):
        """Pinned apps are initially loaded into app_buttons without transient flag."""
        self.assertTrue(len(self.panel.app_buttons) >= 3)
        for aid in ["terminal", "files", "settings"]:
            btn = self.panel._find_button(aid)
            self.assertIsNotNone(btn, f"Pinned app {aid} should have button")
            self.assertFalse(getattr(btn, "_transient", False), f"{aid} is pinned and should not be transient")

    def test_ensure_running_button_for_unpinned_app(self):
        """Unpinned running apps (e.g., calculator) dynamically get a transient button."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        # Before: Calculator not present
        self.assertIsNone(self.panel._find_button("vitre-calculator"))

        # Add running button
        btn = self.panel.ensure_running_button(calc_app)
        self.assertIsNotNone(btn)
        self.assertIsInstance(btn, DockAppButton)
        self.assertTrue(getattr(btn, "_transient", False), "Dynamically added running app must be marked transient")
        self.assertIn("vitre-calculator", self.panel.app_buttons)

        # Idempotence: calling again returns the same button
        btn2 = self.panel.ensure_running_button(calc_app)
        self.assertIs(btn, btn2)

    def test_prune_idle_transient_buttons(self):
        """Transient buttons are pruned when idle (instance_count == 0), pinned buttons are kept."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        btn.set_running(1)

        # While running, pruning must NOT remove it
        self.panel.prune_idle_transient_buttons()
        self.assertIsNotNone(self.panel._find_button("vitre-calculator"))

        # When closed (instance_count = 0), pruning must remove it
        btn.set_running(0)
        self.panel.prune_idle_transient_buttons()
        self.assertIsNone(self.panel._find_button("vitre-calculator"))
        self.assertNotIn("vitre-calculator", self.panel.app_buttons)

        # Pinned buttons are not pruned even when instance_count == 0
        term_btn = self.panel._find_button("terminal")
        self.assertIsNotNone(term_btn)
        term_btn.set_running(0)
        self.panel.prune_idle_transient_buttons()
        self.assertIsNotNone(self.panel._find_button("terminal"))

    def test_owning_dock_recognition(self):
        """DockAppButton correctly resolves QVitrePanel / VitrePanel as its owning dock."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        owner = btn._owning_dock()
        self.assertIsNotNone(owner)
        self.assertIs(owner, self.panel)

    def test_pin_and_unpin_transient_app(self):
        """Pinning a transient app clears its transient state and persists it in pinnedApps."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        self.assertTrue(btn._transient)
        self.assertFalse(self.panel.is_pinned("vitre-calculator"))

        # Pin it
        self.panel.set_pinned("vitre-calculator", True)
        self.assertTrue(self.panel.is_pinned("vitre-calculator"))
        self.assertFalse(btn._transient)

        # It should survive pruning when instance_count is 0
        btn.set_running(0)
        self.panel.prune_idle_transient_buttons()
        self.assertIsNotNone(self.panel._find_button("vitre-calculator"))

        # Unpin it while not running -> should be removed
        self.panel.set_pinned("vitre-calculator", False)
        self.assertFalse(self.panel.is_pinned("vitre-calculator"))
        self.assertIsNone(self.panel._find_button("vitre-calculator"))

    def test_update_active_app(self):
        """Active window state properly activates the corresponding button in the panel."""
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        btn = self.panel.ensure_running_button(calc_app)
        self.panel.update_active_app("vitre-calculator")
        self.assertTrue(getattr(btn, "_is_active", False))

        # Clear active app
        self.panel.update_active_app(None)
        self.assertFalse(getattr(btn, "_is_active", False))

    def test_dock_scroll_area_and_dynamic_expansion(self):
        """Panel has DockScrollArea and preferred_fit_width expands when apps are added."""
        self.assertTrue(hasattr(self.panel, "dock_scroll"))
        from src.vitre_ui.panel import DockScrollArea
        self.assertIsInstance(self.panel.dock_scroll, DockScrollArea)

        w_initial = self.panel.preferred_fit_width()
        self.assertGreater(w_initial, 500)
        self.assertEqual(self.panel.sizeHint().width(), w_initial)

        # Add an app
        calc_app = {
            "id": "vitre-calculator",
            "name": "Calculator",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        self.panel.ensure_running_button(calc_app)
        w_expanded = self.panel.preferred_fit_width()
        self.assertGreater(w_expanded, w_initial)

        # Add another app
        note_app = {
            "id": "vitre-notepad",
            "name": "Notepad",
            "exec": "vitre-notepad",
            "icon": "notepad",
        }
        self.panel.ensure_running_button(note_app)
        w_expanded2 = self.panel.preferred_fit_width()
        self.assertGreater(w_expanded2, w_expanded)

        # Remove an app
        self.panel._remove_button("vitre-notepad")
        w_after_remove = self.panel.preferred_fit_width()
        self.assertLess(w_after_remove, w_expanded2)
        self.assertEqual(w_after_remove, w_expanded)

    def test_dock_scroll_wheel_event(self):
        """Mouse wheel over DockScrollArea moves horizontal scrollbar when scrollable."""
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtCore import QPointF
        scroll = self.panel.dock_scroll
        h_bar = scroll.horizontalScrollBar()

        # Simulate range where scrolling is enabled
        h_bar.setRange(0, 200)
        h_bar.setValue(100)

        # Wheel down / forward delta
        we = QWheelEvent(
            QPointF(10, 10), QPointF(10, 10), QPoint(0, 0),
            QPoint(0, -120), Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False
        )
        scroll.wheelEvent(we)
        self.assertGreater(h_bar.value(), 100)

        # Wheel up / backward delta
        we_up = QWheelEvent(
            QPointF(10, 10), QPointF(10, 10), QPoint(0, 0),
            QPoint(0, 120), Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False
        )
        scroll.wheelEvent(we_up)
        self.assertEqual(h_bar.value(), 100)


if __name__ == "__main__":
    unittest.main()

