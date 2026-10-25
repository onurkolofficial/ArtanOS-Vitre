# -*- coding: utf-8 -*-
"""
Test Suite: Vitre UI Window Switcher (Alt+Tab) Architecture & Integration Verification.
Verifies that:
- Standard Vitre UI components (VitreWindowSwitcher, VitreAltTabCard, VitreAltTabEmptyState) exist and are exported from src.vitre_ui
- Backward-compatible aliases (AltTabSwitcherOverlay, AltTabCardWidget, AltTabEmptyStateWidget) remain functional
- VitreWindowSwitcher inherits from VitreBackdropOverlay and standardizes background blur / highlight scrims
- Navigation (cycle_next, cycle_prev, commit_selection, cancel) functions as expected
- Empty state properly initializes when 0 windows exist
- Preview switcher script runs cleanly with modern imports
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QSize

app = QApplication.instance() or QApplication(sys.argv)

import src.vitre_ui as vitre_ui
from src.vitre_ui import (
    VitreWindowSwitcher,
    VitreAltTabSwitcher,
    VitreAltTabCard,
    VitreAltTabEmptyState,
    AltTabSwitcherOverlay,
    AltTabCardWidget,
    AltTabEmptyStateWidget,
    VitreBackdropOverlay,
    VitreBackdrop,
)
from src.vitre_ui.core.theme import VitreTheme, ThemeMode
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_shell.window_manager.container import VitreWindowContainer


class MockWindowContainer:
    """Mock container representing an in-process or external window for test isolation."""
    def __init__(self, win_id: str, title: str, app_id: str = "app", workspace: int = 0):
        self.win_id = win_id
        self.title = title
        self.app_id = app_id
        self.workspace = workspace
        self.icon_name = "app"
        self._activated = False
        self._closed = False

    def windowTitle(self) -> str:
        return self.title

    def activate(self):
        self._activated = True

    def close(self):
        self._closed = True


class TestVitreWindowSwitcherArchitecture(unittest.TestCase):
    """Verifies that the window switcher is properly integrated into Vitre UI."""

    def test_window_switcher_exported_from_vitre_ui(self):
        """Standard window switcher elements must be exported from src.vitre_ui."""
        expected = [
            "VitreWindowSwitcher",
            "VitreAltTabSwitcher",
            "VitreAltTabCard",
            "VitreAltTabEmptyState",
            "AltTabSwitcherOverlay",
            "AltTabCardWidget",
            "AltTabEmptyStateWidget",
        ]
        for name in expected:
            self.assertTrue(hasattr(vitre_ui, name), f"Component '{name}' missing from src.vitre_ui")
            self.assertIn(name, vitre_ui.__all__, f"Component '{name}' missing from src.vitre_ui.__all__")

    def test_inherits_vitre_backdrop_overlay(self):
        """VitreWindowSwitcher must inherit from VitreBackdropOverlay for standardized blur & highlight."""
        self.assertTrue(issubclass(VitreWindowSwitcher, VitreBackdropOverlay))
        self.assertTrue(issubclass(VitreAltTabSwitcher, VitreBackdropOverlay))

    def test_reexports_in_shell_views(self):
        """src.vitre_shell.views.window_switcher must cleanly re-export the standard components."""
        import src.vitre_shell.views.window_switcher as shell_ws
        self.assertIs(shell_ws.VitreWindowSwitcher, VitreWindowSwitcher)
        self.assertIs(shell_ws.AltTabSwitcherOverlay, VitreWindowSwitcher)
        self.assertIs(shell_ws.VitreAltTabCard, VitreAltTabCard)
        self.assertIs(shell_ws.VitreAltTabEmptyState, VitreAltTabEmptyState)


class TestVitreWindowSwitcherLifecycle(unittest.TestCase):
    """Verifies runtime behavior, MRU navigation, and empty-state handling."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme(config)
        cls.dummy_desktop = QWidget()
        cls.dummy_desktop.resize(1280, 800)
        cls.wm = VitreWindowManager(cls.dummy_desktop)

    @classmethod
    def tearDownClass(cls):
        cls.dummy_desktop.deleteLater()

    def test_empty_state_when_no_windows(self):
        """When 0 windows are open, switcher displays VitreAltTabEmptyState."""
        switcher = VitreWindowSwitcher(self.theme, self.wm, self.dummy_desktop)
        switcher.resize(1280, 800)
        # Ensure window manager has no windows
        self.wm.containers.clear()

        switcher.show_switcher()
        self.assertEqual(switcher._selected_index, -1)
        self.assertEqual(len(switcher._cards), 0)
        self.assertEqual(switcher.header_title.text(), "Aktif bir işlem yok")
        self.assertFalse(switcher.shortcut_hint.isVisible())
        self.assertFalse(switcher.footer_lbl.isVisible())

        # An empty state widget should be in the layout
        items = [switcher.cards_layout.itemAt(i).widget() for i in range(switcher.cards_layout.count())]
        empty_cards = [w for w in items if isinstance(w, VitreAltTabEmptyState)]
        self.assertEqual(len(empty_cards), 1)

        switcher.cancel()
        switcher.deleteLater()

    def test_mru_population_and_navigation(self):
        """With windows open, cards are populated and MRU navigation shifts to 2nd window by default."""
        switcher = VitreWindowSwitcher(self.theme, self.wm, self.dummy_desktop)
        switcher.resize(1280, 800)

        # Inject sample windows into switcher
        win1 = MockWindowContainer("w1", "Terminal", "terminal")
        win2 = MockWindowContainer("w2", "Files", "files")
        win3 = MockWindowContainer("w3", "Settings", "settings")

        # Mock WM get_mru_windows
        self.wm.get_mru_windows = lambda: [win1, win2, win3]

        switcher.show_switcher(reverse=False)

        # Standard OS behavior: focus shifts to 2nd MRU window (index 1)
        self.assertEqual(len(switcher._windows), 3)
        self.assertEqual(len(switcher._cards), 3)
        self.assertEqual(switcher._selected_index, 1)
        self.assertEqual(switcher._windows[1], win2)

        # cycle_next shifts to index 2
        switcher.cycle_next()
        self.assertEqual(switcher._selected_index, 2)

        # cycle_next wraps to index 0
        switcher.cycle_next()
        self.assertEqual(switcher._selected_index, 0)

        # cycle_prev wraps back to index 2
        switcher.cycle_prev()
        self.assertEqual(switcher._selected_index, 2)

        # Commit selection emits window_activated and activates target
        activated = []
        switcher.window_activated.connect(lambda target: activated.append(target))
        switcher.commit_selection()

        self.assertEqual(len(activated), 1)
        self.assertEqual(activated[0], win3)
        self.assertTrue(win3._activated)

        switcher.deleteLater()

    def test_reverse_alt_tab_selection(self):
        """Alt+Shift+Tab (reverse=True) selects the last MRU window."""
        switcher = VitreWindowSwitcher(self.theme, self.wm, self.dummy_desktop)
        switcher.resize(1280, 800)

        win1 = MockWindowContainer("w1", "Terminal", "terminal")
        win2 = MockWindowContainer("w2", "Files", "files")
        self.wm.get_mru_windows = lambda: [win1, win2]

        switcher.show_switcher(reverse=True)
        # 2 windows, reverse=True -> index 1 (last window)
        self.assertEqual(switcher._selected_index, 1)

        switcher.cancel()
        switcher.deleteLater()

    def test_backdrop_highlight_scrim_level(self):
        """Backdrop highlight level defaults to subtle and responds to level configuration."""
        switcher = VitreWindowSwitcher(self.theme, self.wm, self.dummy_desktop)
        self.assertEqual(switcher.level, VitreBackdrop.LEVEL_SUBTLE)

        switcher.level = VitreBackdrop.LEVEL_PROMINENT
        self.assertEqual(switcher.level, VitreBackdrop.LEVEL_PROMINENT)

        switcher.level = VitreBackdrop.LEVEL_NONE
        self.assertEqual(switcher.level, VitreBackdrop.LEVEL_NONE)

        switcher.deleteLater()

    def test_theme_transition_updates_styles(self):
        """Theme transition between dark and light modes dynamically updates container and child stylesheets."""
        switcher = VitreWindowSwitcher(self.theme, self.wm, self.dummy_desktop)
        switcher.resize(1280, 800)
        self.wm.containers.clear()

        # 1. Start in Dark Mode
        VitreTheme.set_mode(ThemeMode.DARK)
        switcher.show_switcher()
        self.assertIn("background: rgba(15, 23, 42", switcher._container.styleSheet())

        # 2. Transition to Light Mode
        VitreTheme.set_mode(ThemeMode.LIGHT)
        self.assertIn("background: rgba(255, 255, 255", switcher._container.styleSheet())
        self.assertNotIn("background: rgba(15, 23, 42", switcher._container.styleSheet())

        # 3. Transition back to Dark Mode
        VitreTheme.set_mode(ThemeMode.DARK)
        self.assertIn("background: rgba(15, 23, 42", switcher._container.styleSheet())
        self.assertNotIn("background: rgba(255, 255, 255", switcher._container.styleSheet())

        switcher.cancel()
        switcher.deleteLater()


class TestPreviewSwitcherScript(unittest.TestCase):
    """Verifies that the standalone preview runner scripts/preview_switcher.py executes cleanly."""

    def test_preview_switcher_imports(self):
        """scripts.preview_switcher must import without error."""
        import scripts.preview_switcher as preview
        self.assertTrue(hasattr(preview, "SwitcherPreviewHost"))
        self.assertTrue(hasattr(preview, "main"))


if __name__ == "__main__":
    unittest.main()
