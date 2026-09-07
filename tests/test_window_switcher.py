"""
Unit tests for Alt+Tab Window Switcher (Pencere Değiştirici).
Tests full-screen blur overlay, MRU window previews, empty state ("Aktif bir işlem yok"),
keyboard cycling, Alt-release commitment, and cross-workspace switching.
"""

import sys
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import Qt, QSize, QPoint, QEvent
from PySide6.QtGui import QKeyEvent

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_shell.window_manager.container import VitreWindowContainer, WindowState
from src.vitre_shell.window_switcher import (
    AltTabSwitcherOverlay, AltTabCardWidget, AltTabEmptyStateWidget
)
from src.vitre_shell.main import AltTabEventFilter
from src.vitre_shell.i18n import _


class TestWindowSwitcher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.theme = Theme(config)
        self.bridge = ServiceBridge()

        # Mock Desktop parent widget
        self.desktop = QWidget()
        self.desktop.resize(1920, 1080)
        self.desktop.show()

        self.wm = VitreWindowManager(self.desktop)
        self.switcher = AltTabSwitcherOverlay(self.theme, self.wm, self.desktop)

    def tearDown(self):
        self.switcher.deleteLater()
        for w in list(self.wm.containers):
            w.deleteLater()
        self.wm.deleteLater()
        self.desktop.deleteLater()

    def _create_mock_window(self, app_id: str, title: str, workspace: int = 0) -> VitreWindowContainer:
        win = VitreWindowContainer(
            app_id=app_id,
            title=title,
            icon_name=app_id,
            parent=self.desktop,
            initial_size=QSize(600, 400),
            theme=self.theme
        )
        win.set_content_widget(QLabel(f"Content for {title}"))
        win.workspace = workspace
        win._window_manager = self.wm
        self.wm.containers.append(win)
        self.wm.windows[app_id] = win
        win.show()
        self.wm.activate_window(win)
        return win

    def test_empty_state_when_no_windows(self):
        """When 0 windows are open, switcher shows 'Aktif bir işlem yok' empty state."""
        self.assertEqual(len(self.wm.containers), 0)
        self.switcher.show_switcher()

        self.assertTrue(self.switcher.isVisible())
        self.assertEqual(self.switcher._selected_index, -1)
        self.assertEqual(len(self.switcher._cards), 0)

        # Verify header title is "Aktif bir işlem yok"
        self.assertEqual(self.switcher.header_title.text(), _("Aktif bir işlem yok"))

        # Verify empty state widget is present in cards layout
        empty_found = False
        for i in range(self.switcher.cards_layout.count()):
            w = self.switcher.cards_layout.itemAt(i).widget()
            if isinstance(w, AltTabEmptyStateWidget):
                empty_found = True
                break
        self.assertTrue(empty_found)

    def test_alt_tab_mru_order_and_initial_selection(self):
        """Open windows are listed in MRU order, and pressing Alt+Tab selects the 2nd MRU window."""
        win1 = self._create_mock_window("term", "Terminal")
        win2 = self._create_mock_window("files", "Dosyalar")
        win3 = self._create_mock_window("settings", "Ayarlar")

        # win3 was activated last, so MRU is: [win3, win2, win1]
        mru = self.wm.get_mru_windows()
        self.assertEqual(mru[0], win3)
        self.assertEqual(mru[1], win2)
        self.assertEqual(mru[2], win1)

        self.switcher.show_switcher(reverse=False)

        self.assertTrue(self.switcher.isVisible())
        self.assertEqual(len(self.switcher._cards), 3)

        # Standard Alt+Tab initial selection is index 1 (the window right before the current one)
        self.assertEqual(self.switcher._selected_index, 1)
        self.assertEqual(self.switcher._windows[1], win2)
        self.assertTrue(self.switcher._cards[1]._is_selected)
        self.assertFalse(self.switcher._cards[0]._is_selected)

    def test_alt_tab_reverse_open(self):
        """Opening with reverse=True (Alt+Shift+Tab) selects the last MRU window."""
        win1 = self._create_mock_window("term", "Terminal")
        win2 = self._create_mock_window("files", "Dosyalar")
        win3 = self._create_mock_window("settings", "Ayarlar")

        self.switcher.show_switcher(reverse=True)
        # 3 windows -> index 2 is selected
        self.assertEqual(self.switcher._selected_index, 2)
        self.assertEqual(self.switcher._windows[2], win1)
        self.assertTrue(self.switcher._cards[2]._is_selected)

    def test_cycle_next_and_prev(self):
        """Cycling next and previous wraps cleanly around the window list."""
        self._create_mock_window("term", "Terminal")
        self._create_mock_window("files", "Dosyalar")
        self._create_mock_window("settings", "Ayarlar")

        self.switcher.show_switcher(reverse=False)
        self.assertEqual(self.switcher._selected_index, 1)

        # Next -> 2
        self.switcher.cycle_next()
        self.assertEqual(self.switcher._selected_index, 2)

        # Next wraps -> 0
        self.switcher.cycle_next()
        self.assertEqual(self.switcher._selected_index, 0)

        # Prev wraps back -> 2
        self.switcher.cycle_prev()
        self.assertEqual(self.switcher._selected_index, 2)

        # Prev -> 1
        self.switcher.cycle_prev()
        self.assertEqual(self.switcher._selected_index, 1)

    def test_commit_selection_activates_window(self):
        """Committing selection restores and activates the selected window."""
        win1 = self._create_mock_window("term", "Terminal")
        win2 = self._create_mock_window("files", "Dosyalar")

        # Currently win2 is active
        self.assertEqual(self.wm.active_window, win2)

        # Minimize win1 to test restoration
        win1.minimize()
        self.assertEqual(win1.window_state, WindowState.MINIMIZED)

        self.switcher.show_switcher(reverse=False)
        # index 1 is win1
        self.assertEqual(self.switcher._selected_index, 1)
        self.assertEqual(self.switcher._windows[1], win1)

        self.switcher.commit_selection()

        # win1 should now be restored and active
        self.assertEqual(self.wm.active_window, win1)
        self.assertNotEqual(win1.window_state, WindowState.MINIMIZED)

    def test_commit_selection_with_cross_workspace(self):
        """Selecting a window on another workspace switches workspace and activates it."""
        win1 = self._create_mock_window("term", "Terminal", workspace=0)
        win2 = self._create_mock_window("files", "Dosyalar", workspace=2)

        self.wm.active_workspace = 0
        self.wm.active_window = win1

        self.switcher.show_switcher(reverse=False)
        self.switcher._selected_index = self.switcher._windows.index(win2)

        self.switcher.commit_selection()

        # Workspace should switch to 2 and win2 should be active
        self.assertEqual(self.wm.active_workspace, 2)
        self.assertEqual(self.wm.active_window, win2)

    def test_card_close_button(self):
        """Closing a card closes the window and updates the switcher list."""
        win1 = self._create_mock_window("term", "Terminal")
        win2 = self._create_mock_window("files", "Dosyalar")

        self.switcher.show_switcher()
        self.assertEqual(len(self.switcher._cards), 2)

        # Close win1
        self.switcher._on_card_close_requested(win1)
        self.assertEqual(len(self.switcher._cards), 1)
        self.assertNotIn(win1, self.wm.containers)

        # Close remaining win2 -> should transition to empty state
        self.switcher._on_card_close_requested(win2)
        self.assertEqual(len(self.switcher._cards), 0)
        self.assertEqual(self.switcher.header_title.text(), _("Aktif bir işlem yok"))

    def test_cancel_dismisses_without_changing_focus(self):
        """Canceling dismisses the switcher and keeps current active window."""
        win1 = self._create_mock_window("term", "Terminal")
        win2 = self._create_mock_window("files", "Dosyalar")

        self.assertEqual(self.wm.active_window, win2)
        self.switcher.show_switcher()
        self.switcher.cycle_next()  # cycle to win1

        self.switcher.cancel()
        # Active window remains win2
        self.assertEqual(self.wm.active_window, win2)

    def test_alt_tab_event_filter_flow(self):
        """AltTabEventFilter opens on Alt+Tab and commits when Alt key is released."""
        win1 = self._create_mock_window("term", "Terminal")
        win2 = self._create_mock_window("files", "Dosyalar")

        self.desktop.window_switcher = self.switcher
        event_filter = AltTabEventFilter(self.desktop)

        # 1. Press Alt+Tab
        press_event = QKeyEvent(
            QEvent.Type.KeyPress,
            Qt.Key.Key_Tab,
            Qt.KeyboardModifier.AltModifier
        )
        handled = event_filter.eventFilter(self.desktop, press_event)
        self.assertTrue(handled)
        self.assertTrue(self.switcher.isVisible())
        self.assertEqual(self.switcher._selected_index, 1)

        # 2. Press Alt+Tab again while open -> cycles to index 0
        handled = event_filter.eventFilter(self.desktop, press_event)
        self.assertTrue(handled)
        self.assertEqual(self.switcher._selected_index, 0)

        # 3. Release Alt key -> commits selection
        release_event = QKeyEvent(
            QEvent.Type.KeyRelease,
            Qt.Key.Key_Alt,
            Qt.KeyboardModifier.NoModifier
        )
        handled = event_filter.eventFilter(self.desktop, release_event)
        self.assertTrue(handled)
        self.assertEqual(self.wm.active_window, win2)

    def test_shortcut_override_and_ctrl_tab_flow(self):
        """ShortcutOverride preempts child shortcuts and allows Ctrl+Tab to trigger switcher."""
        win1 = self._create_mock_window("term", "Terminal")
        win2 = self._create_mock_window("files", "Dosyalar")

        self.desktop.window_switcher = self.switcher
        event_filter = AltTabEventFilter(self.desktop)

        # 1. ShortcutOverride for Ctrl+Tab
        so_ev = QKeyEvent(
            QEvent.Type.ShortcutOverride,
            Qt.Key.Key_Tab,
            Qt.KeyboardModifier.ControlModifier
        )
        handled = event_filter.eventFilter(win2, so_ev)
        self.assertTrue(handled)
        self.assertTrue(so_ev.isAccepted())

        # 2. KeyPress for Ctrl+Tab
        kp_ev = QKeyEvent(
            QEvent.Type.KeyPress,
            Qt.Key.Key_Tab,
            Qt.KeyboardModifier.ControlModifier
        )
        handled = event_filter.eventFilter(win2, kp_ev)
        self.assertTrue(handled)
        self.assertTrue(self.switcher.isVisible())
        self.assertEqual(self.switcher._selected_index, 1)

        # 3. Release Tab key (not modifier!) -> switcher MUST remain visible
        rel_tab = QKeyEvent(
            QEvent.Type.KeyRelease,
            Qt.Key.Key_Tab,
            Qt.KeyboardModifier.ControlModifier
        )
        handled = event_filter.eventFilter(win2, rel_tab)
        self.assertFalse(handled)
        self.assertTrue(self.switcher.isVisible())

        # 4. Release Control key -> commits and dismisses
        rel_ctrl = QKeyEvent(
            QEvent.Type.KeyRelease,
            Qt.Key.Key_Control,
            Qt.KeyboardModifier.NoModifier
        )
        handled = event_filter.eventFilter(win2, rel_ctrl)
        self.assertTrue(handled)
        self.assertEqual(self.wm.active_window, win1)

    def test_f6_toggle_and_key_release_safety(self):
        """Pressing and releasing F6 toggles switcher without instant dismissal."""
        self._create_mock_window("term", "Terminal")
        self.desktop.window_switcher = self.switcher
        event_filter = AltTabEventFilter(self.desktop)

        # Press F6
        press_f6 = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F6, Qt.KeyboardModifier.NoModifier)
        handled = event_filter.eventFilter(self.desktop, press_f6)
        self.assertTrue(handled)
        self.assertTrue(self.switcher.isVisible())

        # Release F6 -> switcher must STAY open for user interaction
        rel_f6 = QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_F6, Qt.KeyboardModifier.NoModifier)
        handled = event_filter.eventFilter(self.desktop, rel_f6)
        self.assertFalse(handled)
        self.assertTrue(self.switcher.isVisible())


if __name__ == "__main__":
    unittest.main()

