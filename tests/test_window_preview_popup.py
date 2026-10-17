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

    def test_preview_card_hover_peek_and_commit(self):
        """Verify that hovering a preview card triggers peek, leaving triggers revert, and clicking commits."""
        from src.vitre_shell.window_manager.manager import VitreWindowManager
        from src.vitre_shell.window_manager.container import WindowState

        wm = VitreWindowManager(self.desktop)
        self.desktop.window_manager = wm

        w1 = VitreWindowContainer("vitre-terminal", "Terminal 1", parent=self.desktop, theme=self.theme)
        w1.set_content_widget(QLabel("T1"))
        w1.show()
        wm.containers.append(w1)
        wm.activate_window(w1)

        w2 = VitreWindowContainer("vitre-terminal", "Terminal 2", parent=self.desktop, theme=self.theme)
        w2.set_content_widget(QLabel("T2"))
        w2.show()
        wm.containers.append(w2)
        # Minimize w2 to test peek unminimizing then reverting
        w2.minimize(animate=False)

        btn = DockAppButton({"id": "vitre-terminal", "name": "Terminal"}, self.theme, self.desktop)
        btn.setGeometry(800, 1025, 42, 42)
        btn.show()

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([w1, w2], btn)

        card1 = popup._cards[0]
        card2 = popup._cards[1]

        # 1. Hover card2 (which is minimized) -> must stay minimized and hidden during hover peek!
        popup.start_peek(card2.container)
        self.assertIsNone(popup._peek_target)
        self.assertEqual(w2.window_state, WindowState.MINIMIZED)
        self.assertTrue(w2.isHidden())

        # 2. Hover card1 (which is normal/background) -> peeks and raises w1
        popup.start_peek(card1.container)
        self.assertEqual(popup._peek_target, w1)
        popup.end_peek(card1.container)
        popup._revert_peek()
        self.assertIsNone(popup._peek_target)

        # 3. Click card2 -> commit_peek, hide, window_clicked emitted, and window restored to normal
        clicked_containers = []
        popup.window_clicked.connect(lambda c: clicked_containers.append(c))
        card2._on_close_clicked = lambda: None
        card2.clicked.emit(card2.container)
        popup._on_card_clicked(card2.container)

        self.assertTrue(popup._peek_committed)
        self.assertFalse(popup.isVisible())
        # Process deferred activation timer
        QApplication.processEvents()
        self.assertEqual(w2.window_state, WindowState.NORMAL)
        self.assertTrue(w2.isVisible())
        self.assertIn(w2, clicked_containers)

        popup.deleteLater()
        w1.deleteLater()
        w2.deleteLater()
        btn.deleteLater()

    def test_toggle_app_single_window_windows_style(self):
        """Single window: 1st click brings to front, 2nd click minimizes, 3rd restores, 4th minimizes."""
        from src.vitre_shell.window_manager.manager import VitreWindowManager
        from src.vitre_shell.window_manager.container import WindowState

        wm = VitreWindowManager(self.desktop)
        self.desktop.window_manager = wm

        # 1. No window exists -> opens new window (becomes active)
        wm.toggle_app("test-single", "Single Win", lambda: QLabel("Content"))
        windows = wm.get_windows_for_app("test-single")
        self.assertEqual(len(windows), 1)
        win = windows[0]
        self.assertEqual(wm.active_window, win)
        self.assertNotEqual(win.window_state, WindowState.MINIMIZED)

        # 2. 2nd click: active -> minimize
        wm.toggle_app("test-single", "Single Win", lambda: QLabel("Content"))
        self.assertEqual(win.window_state, WindowState.MINIMIZED)

        # 3. 3rd click: minimized -> restore and activate
        wm.toggle_app("test-single", "Single Win", lambda: QLabel("Content"))
        self.assertEqual(win.window_state, WindowState.NORMAL)
        self.assertEqual(wm.active_window, win)

        # 4. 4th click: active -> minimize again
        wm.toggle_app("test-single", "Single Win", lambda: QLabel("Content"))
        self.assertEqual(win.window_state, WindowState.MINIMIZED)

        win.deleteLater()

    def test_toggle_app_multi_window_cycling(self):
        """Multiple windows: clicking cycles through windows bringing each one to foreground in turn."""
        from src.vitre_shell.window_manager.manager import VitreWindowManager

        wm = VitreWindowManager(self.desktop)
        self.desktop.window_manager = wm

        # Open 2 instances of the same app
        w1 = wm.open_app("test-multi", "Multi 1", lambda: QLabel("1"))
        w2 = wm.open_app("test-multi", "Multi 2", lambda: QLabel("2"))

        windows = wm.get_windows_for_app("test-multi")
        self.assertEqual(len(windows), 2)
        self.assertEqual(wm.active_window, w2)

        # 1st toggle: w2 was active -> activates w1
        wm.toggle_app("test-multi", "Multi", lambda: QLabel("3"))
        self.assertEqual(wm.active_window, w1)

        # 2nd toggle: w1 was active -> activates w2
        wm.toggle_app("test-multi", "Multi", lambda: QLabel("3"))
        self.assertEqual(wm.active_window, w2)

        # 3rd toggle: w2 was active -> activates w1 again
        wm.toggle_app("test-multi", "Multi", lambda: QLabel("3"))
        self.assertEqual(wm.active_window, w1)

        w1.deleteLater()
        w2.deleteLater()

    def test_hover_and_schedule_hide_preserves_preview_on_hover(self):
        """Preview popup remains open while hovered or anchor button hovered, hides when neither is hovered."""
        btn = DockAppButton({"id": "vitre-files", "name": "Files"}, self.theme, self.desktop)
        btn.setGeometry(800, 1025, 42, 42)
        btn.show()

        w1 = VitreWindowContainer("vitre-files", "Files 1", parent=self.desktop, theme=self.theme)
        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([w1], btn)

        self.assertTrue(popup.isVisible())

        # While popup is hovered, _check_hide should not hide
        popup._hovered = True
        popup._check_hide()
        self.assertTrue(popup.isVisible())

        # When popup hovered is False but button is hovered, should not hide
        popup._hovered = False
        btn._hovered = True
        popup._check_hide()
        self.assertTrue(popup.isVisible())

        # When neither is hovered, _check_hide hides
        btn._hovered = False
        popup._check_hide()
        self.assertFalse(popup.isVisible())

        popup.deleteLater()
        w1.deleteLater()
        btn.deleteLater()

    def test_popup_window_flags_and_is_window(self):
        """WindowPreviewPopup must be a ToolTip to map into layer_top above applications on Wayland."""
        popup = WindowPreviewPopup(self.theme, self.desktop)
        self.assertEqual(popup.windowType(), Qt.WindowType.ToolTip)
        self.assertEqual(popup.objectName(), "dock-preview")
        self.assertTrue(bool(popup.windowFlags() & Qt.WindowType.FramelessWindowHint))
        self.assertTrue(bool(popup.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
        popup.deleteLater()

    def test_toggle_app_with_was_active_param(self):
        """toggle_app honors was_active when click shifted focus away from active_window."""
        from src.vitre_shell.window_manager.manager import VitreWindowManager
        from src.vitre_shell.window_manager.container import WindowState

        wm = VitreWindowManager(self.desktop)
        self.desktop.window_manager = wm

        win = wm.open_app("test-was-active", "Active Win", lambda: QLabel("Content"))
        self.assertEqual(wm.active_window, win)

        # Simulate click on dock: focus was cleared
        wm.clear_active_focus()
        self.assertIsNone(wm.active_window)

        # But was_active was True at press time -> should minimize!
        wm.toggle_app("test-was-active", "Active Win", lambda: QLabel("Content"), was_active=True)
        self.assertEqual(win.window_state, WindowState.MINIMIZED)

        # Next click: was_active False, window minimized -> should restore and activate!
        wm.toggle_app("test-was-active", "Active Win", lambda: QLabel("Content"), was_active=False)
        self.assertEqual(win.window_state, WindowState.NORMAL)
        self.assertEqual(wm.active_window, win)

        win.deleteLater()

    def test_window_preview_popup_stable_order(self):
        """Preview popup cards must maintain stable birth order regardless of input order."""
        class MockWin:
            def __init__(self, title, order_id, win_id):
                self.title = title
                self.order_id = order_id
                self.win_id = win_id
                self.windowTitle = lambda: title

        w1 = MockWin("First Opened Window", 1, "win-1")
        w2 = MockWin("Second Opened Window", 2, "win-2")

        popup = WindowPreviewPopup(self.theme, self.desktop)

        # Pass in reverse order (e.g. after focus swapped)
        popup.show_previews([w2, w1], anchor=QPoint(500, 700))
        self.assertEqual(len(popup._cards), 2)
        self.assertEqual(popup._cards[0].container, w1)
        self.assertEqual(popup._cards[1].container, w2)

        # Pass in forward order
        popup.show_previews([w1, w2], anchor=QPoint(500, 700))
        self.assertEqual(len(popup._cards), 2)
        self.assertEqual(popup._cards[0].container, w1)
        self.assertEqual(popup._cards[1].container, w2)

        popup.deleteLater()

    def test_card_close_removes_single_card_and_calls_close_window(self):
        """Closing a preview card must invoke container.close_window() and remove only that card."""
        class MockWin:
            def __init__(self, title, win_id):
                self.title = title
                self.win_id = win_id
                self.order_id = 1
                self.closed_count = 0
                self.windowTitle = lambda: title

            def close_window(self):
                self.closed_count += 1

        w1 = MockWin("Window 1", "win-1")
        w2 = MockWin("Window 2", "win-2")

        popup = WindowPreviewPopup(self.theme, self.desktop)
        popup.show_previews([w1, w2], anchor=QPoint(500, 700))
        self.assertEqual(len(popup._cards), 2)

        card1 = popup._cards[0]
        # Simulate click on close_btn
        card1._on_close_clicked()

        # w1 must have had close_window() called once
        self.assertEqual(w1.closed_count, 1)
        # popup must now have only 1 card (w2)
        self.assertEqual(len(popup._cards), 1)
        self.assertEqual(popup._cards[0].container, w2)

        # Close the remaining card
        card2 = popup._cards[0]
        card2._on_close_clicked()
        self.assertEqual(w2.closed_count, 1)
        self.assertEqual(len(popup._cards), 0)
        self.assertFalse(popup.isVisible())

        popup.deleteLater()

    def test_dock_button_mouse_release_emits_clicked(self):
        """DockAppButton must emit clicked signal upon normal mouse release."""
        app_dict = {"id": "test-app", "name": "Test App", "exec": "test-bin"}
        btn = DockAppButton(app_dict, theme=self.theme, parent=self.desktop)
        btn.resize(42, 42)
        btn.show()

        clicked_events = []
        btn.clicked.connect(lambda: clicked_events.append(1))

        # Simulate left button press then release
        from PySide6.QtGui import QMouseEvent
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(20, 20), QPoint(20, 20), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn.mousePressEvent(press_ev)

        release_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPoint(20, 20), QPoint(20, 20), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn.mouseReleaseEvent(release_ev)

        self.assertEqual(len(clicked_events), 1)
        btn.deleteLater()

    def test_dock_button_mouse_release_suppressed_after_drag(self):
        """DockAppButton must NOT emit clicked signal when dragging has occurred."""
        app_dict = {"id": "test-app", "name": "Test App", "exec": "test-bin"}
        btn = DockAppButton(app_dict, theme=self.theme, parent=self.desktop)
        btn.resize(42, 42)
        btn.show()

        clicked_events = []
        btn.clicked.connect(lambda: clicked_events.append(1))

        # Simulate a completed drag session
        btn._is_dragging = True

        from PySide6.QtGui import QMouseEvent
        release_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, QPoint(20, 20), QPoint(20, 20), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        btn.mouseReleaseEvent(release_ev)

        self.assertEqual(len(clicked_events), 0)
        self.assertFalse(btn._is_dragging)
        btn.deleteLater()

    def test_dock_reorder_app_button_left_and_right(self):
        """Dock.reorder_app_button must deterministically reorder buttons in dock_layout."""
        from src.vitre_shell.components.dock import Dock
        dock = Dock(self.bridge, self.theme, parent=self.desktop)
        dock.show()

        # Clear existing buttons and add 3 test buttons
        while dock.dock_layout.count() > 0:
            item = dock.dock_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        dock.app_buttons.clear()

        btn1 = DockAppButton({"id": "app1", "name": "App 1", "exec": "app1"}, theme=self.theme, parent=dock)
        btn2 = DockAppButton({"id": "app2", "name": "App 2", "exec": "app2"}, theme=self.theme, parent=dock)
        btn3 = DockAppButton({"id": "app3", "name": "App 3", "exec": "app3"}, theme=self.theme, parent=dock)

        for b in (btn1, btn2, btn3):
            b.resize(42, 42)
            dock.dock_layout.addWidget(b)
            dock.app_buttons[b.app["id"]] = b

        self.assertEqual(dock.dock_layout.indexOf(btn1), 0)
        self.assertEqual(dock.dock_layout.indexOf(btn2), 1)
        self.assertEqual(dock.dock_layout.indexOf(btn3), 2)

        # Move app1 to slot 2 (x coordinate past slot 1 center)
        # slot_w is 48 (42 + 6 spacing). Slot 2 is at ~96px.
        dock.reorder_app_button("app1", 110)
        self.assertEqual(dock.dock_layout.indexOf(btn2), 0)
        self.assertEqual(dock.dock_layout.indexOf(btn3), 1)
        self.assertEqual(dock.dock_layout.indexOf(btn1), 2)

        # Move app1 back to slot 0
        dock.reorder_app_button("app1", 10)
        self.assertEqual(dock.dock_layout.indexOf(btn1), 0)
        self.assertEqual(dock.dock_layout.indexOf(btn2), 1)
        self.assertEqual(dock.dock_layout.indexOf(btn3), 2)

        # Move app2 to slot 0
        dock.reorder_app_button("app2", 5)
        self.assertEqual(dock.dock_layout.indexOf(btn2), 0)
        self.assertEqual(dock.dock_layout.indexOf(btn1), 1)
        self.assertEqual(dock.dock_layout.indexOf(btn3), 2)

        # Save dock order
        dock._save_dock_order()
        pinned = dock.theme.config.get("dock.pinnedApps", [])
        self.assertEqual(pinned[:3], ["app2", "app1", "app3"])

        dock.deleteLater()

    def test_dock_button_direct_mouse_drag_reordering(self):
        """Simulating mouse press + drag + release on DockAppButton must reorder and save."""
        from src.vitre_shell.components.dock import Dock
        from PySide6.QtGui import QMouseEvent

        dock = Dock(self.bridge, self.theme, parent=self.desktop)
        dock.resize(1000, 52)
        dock.show()

        while dock.dock_layout.count() > 0:
            item = dock.dock_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        dock.app_buttons.clear()

        btn1 = DockAppButton({"id": "app1", "name": "App 1", "exec": "app1"}, theme=self.theme, parent=dock)
        btn2 = DockAppButton({"id": "app2", "name": "App 2", "exec": "app2"}, theme=self.theme, parent=dock)
        btn3 = DockAppButton({"id": "app3", "name": "App 3", "exec": "app3"}, theme=self.theme, parent=dock)

        for b in (btn1, btn2, btn3):
            b.resize(42, 42)
            dock.dock_layout.addWidget(b)
            dock.app_buttons[b.app["id"]] = b

        QApplication.processEvents()

        clicked_count = [0]
        btn1.clicked.connect(lambda: clicked_count.__setitem__(0, clicked_count[0] + 1))

        # 1. Mouse press on btn1
        press_ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPoint(20, 20), btn1.mapToGlobal(QPoint(20, 20)), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        btn1.mousePressEvent(press_ev)

        # 2. Mouse move over btn3's position
        gpos_b3 = btn3.mapToGlobal(QPoint(20, 20))
        move_ev = QMouseEvent(QMouseEvent.Type.MouseMove, btn1.mapFromGlobal(gpos_b3), gpos_b3, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        btn1.mouseMoveEvent(move_ev)

        self.assertTrue(btn1._is_sliding)
        # Layout should now have btn1 at index 2 (after btn2 and btn3)
        self.assertEqual(dock.dock_layout.indexOf(btn1), 2)
        self.assertEqual(dock.dock_layout.indexOf(btn2), 0)
        self.assertEqual(dock.dock_layout.indexOf(btn3), 1)

        # 3. Mouse release
        rel_ev = QMouseEvent(QMouseEvent.Type.MouseButtonRelease, btn1.mapFromGlobal(gpos_b3), gpos_b3, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        btn1.mouseReleaseEvent(rel_ev)

        self.assertFalse(btn1._is_sliding)
        self.assertEqual(clicked_count[0], 0, "Button click must be suppressed after drag reorder")

        # Config should be saved with new order
        pinned = dock.theme.config.get("dock.pinnedApps", [])
        self.assertEqual(pinned[:3], ["app2", "app3", "app1"])

        dock.deleteLater()


if __name__ == "__main__":
    unittest.main()




