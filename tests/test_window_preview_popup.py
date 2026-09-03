"""
Test WindowPreviewPopup positioning directly above the dockbar and aligned with app icon.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QLabel
from PySide6.QtCore import Qt, QPoint, QSize

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.widgets import WindowPreviewPopup, _PreviewCard, DockAppButton
from src.vitre_shell.window_manager.container import VitreWindowContainer


class TestWindowPreviewPopup(unittest.TestCase):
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

    def tearDown(self):
        if hasattr(self.desktop, "_dock_preview_popup") and self.desktop._dock_preview_popup:
            self.desktop._dock_preview_popup.deleteLater()
        self.desktop.deleteLater()

    def test_popup_positioning_directly_above_dock_icon(self):
        """Verify that WindowPreviewPopup is positioned above the dockbar and centered over the app icon."""
        # Create a mock dock button at bottom-center of the desktop
        # e.g., desktop 1920x1080, button at x=939, y=1025, size=42x42
        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=self.theme,
            parent=self.desktop
        )
        btn.setGeometry(939, 1025, 42, 42)
        btn.show()

        # Create 1 mock window container
        win1 = VitreWindowContainer(
            app_id="vitre-terminal",
            title="Terminal 1",
            icon_name="terminal",
            parent=self.desktop,
            initial_size=QSize(600, 400),
            theme=self.theme
        )
        win1.set_content_widget(QLabel("Term Content"))
        win1.show()

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([win1], btn)

        self.assertTrue(popup.isVisible())
        self.assertEqual(len(popup._cards), 1)

        # Button horizontal center in desktop coordinates = 939 + 21 = 960
        btn_center_x = btn.x() + btn.width() // 2
        popup_center_x = popup.x() + popup.width() // 2

        # Verify horizontally centered on the app icon (within 1px due to integer division)
        self.assertAlmostEqual(popup_center_x, btn_center_x, delta=2)

        # Verify vertically placed directly above the button/dockbar
        # Popup bottom should be <= button top
        self.assertLessEqual(popup.y() + popup.height(), btn.y())
        # Popup should not be off-screen
        self.assertGreater(popup.y(), 0)

        # Clean up
        popup.deleteLater()
        win1.deleteLater()
        btn.deleteLater()

    def test_popup_positioning_near_left_edge_clamping(self):
        """Verify horizontal clamping when dock icon is near the left edge of the desktop."""
        btn = DockAppButton(
            app={"id": "vitre-files", "name": "Files", "exec": "vitre-files", "icon": "folder"},
            theme=self.theme,
            parent=self.desktop
        )
        btn.setGeometry(4, 1025, 42, 42)
        btn.show()

        win1 = VitreWindowContainer(
            app_id="vitre-files",
            title="Files",
            icon_name="folder",
            parent=self.desktop,
            initial_size=QSize(600, 400),
            theme=self.theme
        )
        win1.set_content_widget(QLabel("Files Content"))
        win1.show()

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([win1], btn)

        # Left edge should be clamped at margin >= 8
        self.assertGreaterEqual(popup.x(), 8)
        self.assertLessEqual(popup.y() + popup.height(), btn.y())

        popup.deleteLater()
        win1.deleteLater()
        btn.deleteLater()

    def test_popup_positioning_near_right_edge_clamping(self):
        """Verify horizontal clamping when dock icon is near the right edge of the desktop."""
        btn = DockAppButton(
            app={"id": "vitre-settings", "name": "Settings", "exec": "vitre-settings", "icon": "settings"},
            theme=self.theme,
            parent=self.desktop
        )
        btn.setGeometry(1900, 1025, 42, 42)
        btn.show()

        win1 = VitreWindowContainer(
            app_id="vitre-settings",
            title="Settings",
            icon_name="settings",
            parent=self.desktop,
            initial_size=QSize(600, 400),
            theme=self.theme
        )
        win1.set_content_widget(QLabel("Settings Content"))
        win1.show()

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([win1], btn)

        # Right edge of popup should not exceed desktop width - margin
        self.assertLessEqual(popup.x() + popup.width(), self.desktop.width() - 8)
        self.assertLessEqual(popup.y() + popup.height(), btn.y())

        popup.deleteLater()
        win1.deleteLater()
        btn.deleteLater()

    def test_multi_window_preview_cards(self):
        """Verify multi-window previews display multiple cards horizontally centered."""
        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=self.theme,
            parent=self.desktop
        )
        btn.setGeometry(900, 1025, 42, 42)
        btn.show()

        win1 = VitreWindowContainer(
            app_id="vitre-terminal",
            title="Terminal 1",
            parent=self.desktop,
            theme=self.theme
        )
        win1.set_content_widget(QLabel("T1"))
        win2 = VitreWindowContainer(
            app_id="vitre-terminal",
            title="Terminal 2",
            parent=self.desktop,
            theme=self.theme
        )
        win2.set_content_widget(QLabel("T2"))

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([win1, win2], btn)

        self.assertEqual(len(popup._cards), 2)
        # Verify both cards are visible inside the popup layout
        self.assertTrue(popup._cards[0].isVisible())
        self.assertTrue(popup._cards[1].isVisible())

        # Center of popup is still centered over the button
        btn_center_x = btn.x() + btn.width() // 2
        popup_center_x = popup.x() + popup.width() // 2
        self.assertAlmostEqual(popup_center_x, btn_center_x, delta=2)

        popup.deleteLater()
        win1.deleteLater()
        win2.deleteLater()
        btn.deleteLater()

    def test_preview_card_close_button(self):
        """Verify that clicking the close button on a preview card closes the target window."""
        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=self.theme,
            parent=self.desktop
        )
        btn.setGeometry(900, 1025, 42, 42)

        win1 = VitreWindowContainer(
            app_id="vitre-terminal",
            title="Terminal 1",
            parent=self.desktop,
            theme=self.theme
        )
        win1.set_content_widget(QLabel("T1"))

        closed_called = []
        win1.closed.connect(lambda: closed_called.append(True))

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([win1], btn)

        card = popup._cards[0]
        self.assertIsNotNone(card.close_btn)
        card.close_btn.click()

        self.assertTrue(len(closed_called) > 0)

        popup.deleteLater()
        btn.deleteLater()

    def test_preview_card_click_restores_minimized_window(self):
        """Verify that clicking a preview card restores a minimized window to normal state and visibility."""
        from src.vitre_shell.window_manager.container import WindowState
        from src.vitre_shell.window_manager import VitreWindowManager

        self.desktop.window_manager = VitreWindowManager(self.desktop)

        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=self.theme,
            parent=self.desktop
        )
        btn.setGeometry(900, 1025, 42, 42)

        win1 = VitreWindowContainer(
            app_id="vitre-terminal",
            title="Terminal 1",
            parent=self.desktop,
            theme=self.theme
        )
        win1.set_content_widget(QLabel("T1"))
        self.desktop.window_manager.containers.append(win1)

        # Minimize the window
        win1.minimize()
        self.assertEqual(win1.window_state, WindowState.MINIMIZED)
        self.assertFalse(win1.isVisible())

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([win1], btn)

        card = popup._cards[0]
        # Simulate click on the preview card
        btn._preview_popup = popup
        btn._on_preview_clicked(card.container)

        # Verify window is restored and visible
        self.assertEqual(win1.window_state, WindowState.NORMAL)
        self.assertTrue(win1.isVisible())

        popup.deleteLater()
        win1.deleteLater()
        btn.deleteLater()

    def test_dock_app_button_tooltip_suppression(self):
        """Verify that QEvent.ToolTip is suppressed when app has running windows or preview is visible."""
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent

        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=self.theme,
            parent=self.desktop
        )
        # Not running (instance_count == 0): ToolTip event is allowed
        btn.set_running(0)
        tt_event = QHelpEvent(QEvent.ToolTip, QPoint(10, 10), QPoint(10, 10))
        res_not_running = btn.event(tt_event)
        # When not running, it delegates to default handling

        # Running (instance_count == 1): ToolTip event is consumed / suppressed
        btn.set_running(1)
        tt_event_running = QHelpEvent(QEvent.ToolTip, QPoint(10, 10), QPoint(10, 10))
        res_running = btn.event(tt_event_running)
        self.assertTrue(res_running)
        self.assertTrue(tt_event_running.isAccepted())

        btn.deleteLater()

    def test_dock_app_button_pressed_feedback_state(self):
        """Verify that left mouse press triggers down state and repaint for scale-down effect."""
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QPointF, QEvent

        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=self.theme,
            parent=self.desktop
        )
        btn.show()

        # Initial state
        self.assertFalse(btn.isDown())

        # Press down
        press_event = QMouseEvent(QEvent.MouseButtonPress, QPointF(20, 20), QPointF(20, 20), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        btn.mousePressEvent(press_event)
        self.assertTrue(btn.isDown())

        # Release
        release_event = QMouseEvent(QEvent.MouseButtonRelease, QPointF(20, 20), QPointF(20, 20), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        btn.mouseReleaseEvent(release_event)
        self.assertFalse(btn.isDown())

        btn.deleteLater()

    def test_switching_between_previews_does_not_collapse_size(self):
        """Verify that rapidly switching between different app previews never collapses to 20x20."""
        btn_files = DockAppButton({"id": "vitre-files", "name": "Files"}, self.theme, self.desktop)
        btn_files.setGeometry(800, 1025, 42, 42)
        btn_files.show()

        btn_term = DockAppButton({"id": "vitre-terminal", "name": "Terminal"}, self.theme, self.desktop)
        btn_term.setGeometry(850, 1025, 42, 42)
        btn_term.show()

        w1 = VitreWindowContainer("vitre-files", "Files 1", parent=self.desktop, theme=self.theme)
        w2 = VitreWindowContainer("vitre-files", "Files 2", parent=self.desktop, theme=self.theme)
        wt = VitreWindowContainer("vitre-terminal", "Terminal", parent=self.desktop, theme=self.theme)

        popup = WindowPreviewPopup(self.theme, self.desktop)

        # 1. Show Files (2 windows) -> 396x162
        popup.show_previews([w1, w2], btn_files)
        self.assertEqual(popup.width(), 396)
        self.assertEqual(popup.height(), 162)

        # 2. Switch to Terminal (1 window) -> 204x162 (MUST NOT be 20x20)
        popup.show_previews([wt], btn_term)
        self.assertEqual(popup.width(), 204)
        self.assertEqual(popup.height(), 162)

        # 3. Switch back to Files (2 windows) -> 396x162
        popup.show_previews([w1, w2], btn_files)
        self.assertEqual(popup.width(), 396)
        self.assertEqual(popup.height(), 162)

        popup.deleteLater()
        w1.deleteLater()
        w2.deleteLater()
        wt.deleteLater()
        btn_files.deleteLater()
        btn_term.deleteLater()


if __name__ == "__main__":
    unittest.main()

