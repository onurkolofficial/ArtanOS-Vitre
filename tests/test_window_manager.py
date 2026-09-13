"""
Unit Tests for Vitre Shell Window Manager
Tests VitreWindowContainer, VitreTitleBar, VitreWindowManager,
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

from src.vitre_shell.window_manager.container import (
    VitreWindowContainer, VitreTitleBar, WindowState, WindowAnimationOverlay
)
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_shell.i18n import _


class TestVitreWindowManager(unittest.TestCase):
    def setUp(self):
        self.mock_desktop = QWidget()
        self.mock_desktop.resize(1920, 1080)
        self.mock_desktop.top_panel_height = 36
        self.mock_desktop.bottom_inset = 68
        self.mock_desktop.show()
        self.wm = VitreWindowManager(self.mock_desktop)
        self.mock_desktop.window_manager = self.wm
        self.wm.active_workspace = 0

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
        """Tests opening real Vitre Settings, Terminal, and Files widgets in the embedded window host."""
        from src.vitre_settings.window import create_settings_widget
        from src.vitre_terminal.window import create_terminal_widget
        from src.vitre_files.window import create_files_widget

        # Open Settings
        settings_win = self.wm.open_app(
            app_id="vitre-settings",
            title="Vitre Settings",
            content_factory=lambda: create_settings_widget(start_tab="home"),
            icon_name="settings"
        )
        self.assertIsNotNone(settings_win)
        self.assertTrue(self.wm.is_app_open("vitre-settings"))

        # Open Terminal
        terminal_win = self.wm.open_app(
            app_id="vitre-terminal",
            title="Terminal",
            content_factory=lambda: create_terminal_widget(),
            icon_name="terminal"
        )
        self.assertIsNotNone(terminal_win)
        self.assertTrue(self.wm.is_app_open("vitre-terminal"))

        # Open Files
        files_win = self.wm.open_app(
            app_id="vitre-files",
            title="Files",
            content_factory=lambda: create_files_widget(),
            icon_name="folder"
        )
        self.assertIsNotNone(files_win)
        self.assertTrue(self.wm.is_app_open("vitre-files"))

        # Open Store
        from src.vitre_store.window import create_store_widget
        store_win = self.wm.open_app(
            app_id="vitre-store",
            title="Vitre Store",
            content_factory=lambda: create_store_widget(),
            icon_name="store"
        )
        self.assertIsNotNone(store_win)
        self.assertTrue(self.wm.is_app_open("vitre-store"))

    def test_window_scrollbars_and_drag_scroll(self):
        """Tests that VitreWindowContainer provides vertical and horizontal scrollbars and 2D drag-scroll."""
        from PySide6.QtWidgets import QPushButton, QScrollArea
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QEvent, QPointF

        def make_large_content():
            w = QWidget()
            w.setFixedSize(1400, 1000)
            btn = QPushButton("Click Me", w)
            btn.setGeometry(50, 50, 120, 40)
            return w

        container = self.wm.open_app(
            app_id="test-scroll",
            title="Scroll & Drag Test",
            content_factory=make_large_content,
            initial_size=QSize(600, 400)
        )

        self.assertIsNotNone(container.scroll_area)
        self.assertTrue(container.scroll_area.widgetResizable())
        self.assertEqual(container.scroll_area.horizontalScrollBarPolicy(), Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.assertEqual(container.scroll_area.verticalScrollBarPolicy(), Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        # Verify DragScrollFilter is installed
        flt = getattr(container.scroll_area, "_drag_filter", None)
        self.assertIsNotNone(flt)

        vp = container.scroll_area.viewport()

        # Simulate left-button press on empty space
        press_ev = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(200, 200),
            QPointF(200, 200),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        flt.eventFilter(vp, press_ev)
        self.assertTrue(flt._pressed)

        # Simulate mouse drag: 40px horizontal, 50px vertical
        move_ev = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(160, 150),
            QPointF(160, 150),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        handled = flt.eventFilter(vp, move_ev)
        self.assertTrue(handled)
        self.assertTrue(flt._dragging)
        self.assertEqual(container.scroll_area.verticalScrollBar().value(), 50)
        self.assertEqual(container.scroll_area.horizontalScrollBar().value(), 40)

        # Simulate mouse release
        rel_ev = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            QPointF(160, 150),
            QPointF(160, 150),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier
        )
        handled_rel = flt.eventFilter(vp, rel_ev)
        self.assertTrue(handled_rel)
        self.assertFalse(flt._pressed)
        self.assertFalse(flt._dragging)

    def test_window_edge_resizing_with_drag_scroll(self):
        """Tests that edge resizing works seamlessly without conflict from drag-scroll."""
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QEvent, QPointF

        container = self.wm.open_app(
            app_id="test-edge-resize",
            title="Edge Resize Test",
            content_factory=lambda: QWidget(),
            initial_size=QSize(600, 400)
        )
        container.move(100, 100)

        # Right edge position: 2px inside right edge (598, 200) in local coords
        right_edge_local = QPoint(598, 200)
        right_edge_global = QPointF(container.mapToGlobal(right_edge_local))

        # 1. Hover near right edge: should update cursor to SizeHorCursor
        hover_ev = QMouseEvent(
            QEvent.Type.MouseMove,
            right_edge_global,
            right_edge_global,
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier
        )
        container.eventFilter(container.scroll_area.viewport(), hover_ev)
        self.assertIn(container.cursor().shape(), (Qt.CursorShape.SizeHorCursor, Qt.CursorShape.BitmapCursor))
        self.assertFalse(container.cursor().pixmap().isNull())

        # 2. Press left click on the edge: should initiate resizing (edge 2 = Right)
        press_ev = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            right_edge_global,
            right_edge_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        handled = container.eventFilter(container.scroll_area.viewport(), press_ev)
        self.assertTrue(handled)
        self.assertTrue(container._resizing)
        self.assertEqual(container._resize_edge, 2)  # Right edge

        # Drag 50px to the right
        drag_pos_global = QPointF(container.mapToGlobal(QPoint(648, 200)))
        drag_ev = QMouseEvent(
            QEvent.Type.MouseMove,
            drag_pos_global,
            drag_pos_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        handled_drag = container.eventFilter(container.scroll_area.viewport(), drag_ev)
        self.assertTrue(handled_drag)
        self.assertEqual(container.width(), 650)

        # Release mouse
        release_ev = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            drag_pos_global,
            drag_pos_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier
        )
        handled_rel = container.eventFilter(container.scroll_area.viewport(), release_ev)
        self.assertTrue(handled_rel)
        self.assertFalse(container._resizing)

    def test_multi_instance_window_opening(self):
        """Tests opening 3 separate windows for multi-instance apps (e.g. vitre-terminal)."""
        c1 = self.wm.open_app(
            app_id="vitre-terminal",
            title="Terminal 1",
            content_factory=lambda: QLabel("Term 1")
        )
        c2 = self.wm.open_app(
            app_id="vitre-terminal",
            title="Terminal 2",
            content_factory=lambda: QLabel("Term 2")
        )
        c3 = self.wm.open_app(
            app_id="vitre-terminal",
            title="Terminal 3",
            content_factory=lambda: QLabel("Term 3")
        )

        self.assertNotEqual(c1, c2)
        self.assertNotEqual(c2, c3)
        self.assertEqual(self.wm.get_window_count_for_app("vitre-terminal"), 3)
        self.assertEqual(self.wm.get_app_window_counts()["vitre-terminal"], 3)
        self.assertEqual(len(self.wm.get_windows_for_app("vitre-terminal")), 3)
        self.assertEqual(self.wm.active_window, c3)

        # Closing one window should reduce count to 2
        c2.close_window()
        self.assertEqual(self.wm.get_window_count_for_app("vitre-terminal"), 2)

    def test_single_instance_restriction_settings_and_store(self):
        """Tests that Settings and Store are restricted to 1 instance and focus existing on reopen."""
        s1 = self.wm.open_app(
            app_id="vitre-settings",
            title="Ayarlar",
            content_factory=lambda: QLabel("Settings")
        )
        s2 = self.wm.open_app(
            app_id="vitre-settings",
            title="Ayarlar Reopen",
            content_factory=lambda: QLabel("Settings 2")
        )

        self.assertEqual(s1, s2)
        self.assertEqual(self.wm.get_window_count_for_app("vitre-settings"), 1)

        st1 = self.wm.open_app(
            app_id="vitre-store",
            title="Mağaza",
            content_factory=lambda: QLabel("Store")
        )
        st2 = self.wm.open_app(
            app_id="vitre-store",
            title="Mağaza Reopen",
            content_factory=lambda: QLabel("Store 2")
        )

        self.assertEqual(st1, st2)
        self.assertEqual(self.wm.get_window_count_for_app("vitre-store"), 1)

    def test_single_instance_ignores_force_new(self):
        """Tests that force_new never creates a second window for single-instance apps."""
        s1 = self.wm.open_app(
            app_id="vitre-settings",
            title="Ayarlar",
            content_factory=lambda: QLabel("Settings")
        )
        s2 = self.wm.open_app(
            app_id="vitre-settings",
            title="Ayarlar Yeni",
            content_factory=lambda: QLabel("Settings 2"),
            force_new=True
        )

        self.assertEqual(s1, s2)
        self.assertEqual(self.wm.get_window_count_for_app("vitre-settings"), 1)

    def test_dock_app_button_multi_instance_indicators(self):
        """Tests DockAppButton multi-dot indicator rendering."""
        from src.vitre_shell.widgets import DockAppButton
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config

        theme = Theme(config)
        btn = DockAppButton(
            app={"id": "vitre-terminal", "name": "Terminal", "exec": "vitre-terminal", "icon": "terminal"},
            theme=theme
        )

        # 0 instances: not running
        btn.set_running(0)
        self.assertFalse(btn.running)
        self.assertEqual(btn.instance_count, 0)

        # 1 instance: 1 dot
        btn.set_running(1)
        self.assertTrue(btn.running)
        self.assertEqual(btn.instance_count, 1)

        # 2 instances: 2 dots
        btn.set_running(2)
        self.assertTrue(btn.running)
        self.assertEqual(btn.instance_count, 2)

        # 3 instances: 3 dots
        btn.set_running(3)
        self.assertTrue(btn.running)
        self.assertEqual(btn.instance_count, 3)

        btn.deleteLater()

    def test_maximize_and_restore_animation(self):
        """Tests explicit maximize and restore animation initiation and completion."""
        container = self.wm.open_app(
            app_id="test-anim-max",
            title="Anim Max Test",
            content_factory=lambda: QLabel("Content"),
            initial_size=QSize(700, 450)
        )

        # Trigger animated maximize
        container.maximize(animate=True)
        self.assertEqual(container.window_state, WindowState.MAXIMIZED)
        self.assertIsNotNone(container._geom_anim)
        self.assertEqual(container._geom_anim.duration(), container._anim_duration_ms)
        self.assertTrue(container._is_animating_geometry)

        # Fast forward animation to finish
        container._geom_anim.setCurrentTime(container._anim_duration_ms)
        expected_y = 36 + 6
        self.assertEqual(container.y(), expected_y)
        self.assertEqual(container.width(), self.mock_desktop.width())
        self.assertEqual(container.titlebar.btn_max.toolTip(), _("Restore"))

        # Trigger animated restore
        container.restore(animate=True)
        self.assertIsNotNone(container._geom_anim)
        container._geom_anim.setCurrentTime(container._anim_duration_ms)
        self.assertEqual(container.window_state, WindowState.NORMAL)
        self.assertEqual(container.width(), 700)
        self.assertEqual(container.height(), 450)
        self.assertEqual(container.titlebar.btn_max.toolTip(), _("Maximize"))

    def test_minimize_and_restore_overlay_animation(self):
        """Tests snapshot overlay creation and animation during minimize and un-minimize."""
        from PySide6.QtGui import QPixmap
        container = self.wm.open_app(
            app_id="test-anim-min",
            title="Anim Min Test",
            content_factory=lambda: QLabel("Content"),
            initial_size=QSize(600, 400)
        )

        dummy_pix = QPixmap(600, 400)
        dummy_pix.fill(Qt.blue)
        container._cached_preview_pixmap = dummy_pix

        # Minimize with animation
        container.minimize(animate=True)
        self.assertEqual(container.window_state, WindowState.MINIMIZED)
        self.assertTrue(container.isHidden())
        self.assertIsNotNone(container._current_overlay)
        self.assertIsInstance(container._current_overlay, WindowAnimationOverlay)

        # Restore from minimized with animation
        container.restore_from_minimized(animate=True)
        self.assertIsNotNone(container._current_overlay)

        # Stop animation and clean up
        container._stop_animations()

    def test_window_animation_overlay_properties(self):
        """Tests WindowAnimationOverlay opacity properties and stop functionality."""
        from PySide6.QtGui import QPixmap
        pix = QPixmap(200, 150)
        pix.fill(Qt.red)
        overlay = WindowAnimationOverlay(pix, parent=self.mock_desktop)
        self.assertEqual(overlay.get_opacity(), 1.0)

        overlay.set_opacity(0.4)
        self.assertAlmostEqual(overlay.get_opacity(), 0.4, places=2)

        overlay.stop()
        self.assertIsNone(overlay._anim_group)
        overlay.deleteLater()

    def test_get_dock_target_rect_fallback(self):
        """Tests fallback dock rectangle calculation in container and window manager."""
        rect = self.wm.get_dock_app_rect("unknown-app")
        self.assertTrue(rect.isValid())
        self.assertGreater(rect.y(), 0)

    def test_titlebar_buttons_animation_trigger(self):
        """Tests that clicking titlebar buttons btn_max and btn_min properly triggers animations without being overridden by Qt signal boolean."""
        from PySide6.QtGui import QPixmap
        container = self.wm.open_app(
            app_id="test-btn-trigger",
            title="Btn Trigger Test",
            content_factory=lambda: QLabel("Content"),
            initial_size=QSize(640, 420)
        )

        dummy_pix = QPixmap(640, 420)
        dummy_pix.fill(Qt.green)
        container._cached_preview_pixmap = dummy_pix

        # Enable animations explicitly for this test
        container.animations_enabled = True

        # Ensure _should_animate returns True
        orig_should = container._should_animate
        container._should_animate = lambda anim=None: True

        # Click maximize button
        container.titlebar.btn_max.click()
        self.assertEqual(container.window_state, WindowState.MAXIMIZED)
        self.assertIsNotNone(container._geom_anim)
        self.assertTrue(container._is_animating_geometry)
        container._geom_anim.setCurrentTime(container._anim_duration_ms)

        # Click minimize button
        container.titlebar.btn_min.click()
        self.assertEqual(container.window_state, WindowState.MINIMIZED)
        self.assertTrue(container.isHidden())
        self.assertIsNotNone(container._current_overlay)

        container._stop_animations()
        container._should_animate = orig_should

    def test_workspace_switching(self):
        """Tests multi-workspace switching and window visibility isolation."""
        container_a = self.wm.open_app(
            app_id="ws-app-a",
            title="App A",
            content_factory=lambda: QLabel("A"),
            initial_size=QSize(600, 400)
        )
        self.assertEqual(container_a.workspace, 0)
        self.assertTrue(container_a.isVisible())

        # Switch to workspace 1
        ws_signal_received = []
        self.wm.workspace_changed.connect(lambda idx: ws_signal_received.append(idx))
        self.wm.set_workspace(1)

        self.assertEqual(self.wm.active_workspace, 1)
        self.assertEqual(ws_signal_received, [1])
        self.assertFalse(container_a.isVisible())

        # Open App B on workspace 1
        container_b = self.wm.open_app(
            app_id="ws-app-b",
            title="App B",
            content_factory=lambda: QLabel("B"),
            initial_size=QSize(600, 400)
        )
        self.assertEqual(container_b.workspace, 1)
        self.assertTrue(container_b.isVisible())

        # Switch back to workspace 0
        self.wm.set_workspace(0)
        self.assertEqual(self.wm.active_workspace, 0)
        self.assertTrue(container_a.isVisible())
        self.assertFalse(container_b.isVisible())

    def test_move_window_to_workspace(self):
        """Tests moving a window container to another workspace."""
        self.wm.set_workspace(0)
        container = self.wm.open_app(
            app_id="ws-move-app",
            title="Move App",
            content_factory=lambda: QLabel("Content"),
            initial_size=QSize(500, 350)
        )
        self.assertEqual(container.workspace, 0)
        self.assertTrue(container.isVisible())

        # Move to workspace 2
        container.set_workspace(2)
        self.assertEqual(container.workspace, 2)
        # Should be hidden on workspace 0
        self.assertFalse(container.isVisible())

        # Switch to workspace 2 -> should be visible
        self.wm.set_workspace(2)
        self.assertTrue(container.isVisible())

    def test_workspace_persistence(self):
        """Tests saving and loading workspaces state."""
        self.wm.set_workspace(2)
        container = self.wm.open_app(
            app_id="persist-app",
            title="Persist App",
            content_factory=lambda: QLabel("Content"),
            initial_size=QSize(550, 380)
        )

        self.wm.save_workspaces_state()
        state = self.wm.load_workspaces_state()
        self.assertIn("workspaces", state)
        self.assertEqual(state.get("active_workspace"), 2)

        ws2_wins = state["workspaces"].get("2", {}).get("windows", [])
        self.assertTrue(any(w.get("app_id") == "persist-app" for w in ws2_wins))

    def test_workspace_filtering(self):
        """Tests get_windows_for_app and get_app_window_counts with workspace filters."""
        self.wm.set_workspace(0)
        self.wm.open_app("shared-app", "Shared 1", lambda: QLabel("1"), force_new=True)

        self.wm.set_workspace(1)
        self.wm.open_app("shared-app", "Shared 2", lambda: QLabel("2"), force_new=True)

        # All windows
        all_wins = self.wm.get_windows_for_app("shared-app")
        self.assertEqual(len(all_wins), 2)

        # Filter by workspace
        ws0_wins = self.wm.get_windows_for_app("shared-app", workspace=0)
        self.assertEqual(len(ws0_wins), 1)
        ws1_wins = self.wm.get_windows_for_app("shared-app", workspace=1)
        self.assertEqual(len(ws1_wins), 1)
        ws2_wins = self.wm.get_windows_for_app("shared-app", workspace=2)
        self.assertEqual(len(ws2_wins), 0)

        # Current workspace window counts
        current_counts = self.wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(current_counts.get("shared-app"), 1)

    def test_activation_transfers_keyboard_focus(self):
        """Tests that activating a window (Alt+Tab path) moves keyboard focus inside it."""
        from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

        def make_content(name):
            w = QWidget()
            lay = QVBoxLayout(w)
            edit = QLineEdit(w)
            edit.setObjectName(name)
            lay.addWidget(edit)
            return w

        a = self.wm.open_app("focus-a", "A", lambda: make_content("editA"), initial_size=QSize(600, 400))
        b = self.wm.open_app("focus-b", "B", lambda: make_content("editB"), initial_size=QSize(600, 400))

        self.mock_desktop.activateWindow()
        QApplication.processEvents()
        b.content_widget.findChild(QLineEdit).setFocus()
        QApplication.processEvents()
        self.assertEqual(QApplication.focusWidget().objectName(), "editB")

        self.wm.activate_window(a)

        fw = QApplication.focusWidget()
        self.assertIsNotNone(fw)
        p = fw
        inside_a = False
        while p is not None:
            if p is a:
                inside_a = True
                break
            p = p.parentWidget()
        self.assertTrue(inside_a, f"Focus stayed outside activated window: {fw.objectName() if fw else None}")

    def test_single_instance_app_workspace_switch(self):
        """Tests that opening a single-instance app on another workspace automatically switches to its workspace."""
        self.wm.set_workspace(0)
        settings_win = self.wm.open_app("vitre-settings", "Settings", lambda: QLabel("Settings"))
        self.assertEqual(self.wm.active_workspace, 0)
        self.assertEqual(settings_win.workspace, 0)

        # Switch to workspace 3
        self.wm.set_workspace(3)
        self.assertEqual(self.wm.active_workspace, 3)

        # Toggle or open Settings from workspace 3 -> should switch to workspace 0!
        self.wm.toggle_app("vitre-settings", "Settings", lambda: QLabel("Settings"))
        self.assertEqual(self.wm.active_workspace, 0)
        self.assertEqual(self.wm.active_window, settings_win)

    def test_workspace_dock_indicators_isolation(self):
        """Tests that dock indicator counts only show windows belonging to the active workspace."""
        self.wm.set_workspace(0)
        win0 = self.wm.open_app("terminal-app", "Terminal", lambda: QLabel("T0"), force_new=True)

        # On workspace 0: terminal-app count is 1
        counts_ws0 = self.wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(counts_ws0.get("terminal-app"), 1)

        # Switch to workspace 1
        self.wm.set_workspace(1)
        # On workspace 1: terminal-app should have 0 windows
        counts_ws1 = self.wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(counts_ws1.get("terminal-app", 0), 0)

        # Open files-app on workspace 1
        win1 = self.wm.open_app("files-app", "Files", lambda: QLabel("F1"), force_new=True)
        counts_ws1_after = self.wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(counts_ws1_after.get("terminal-app", 0), 0)
        self.assertEqual(counts_ws1_after.get("files-app"), 1)

        # Switch back to workspace 0
        self.wm.set_workspace(0)
        counts_ws0_again = self.wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(counts_ws0_again.get("terminal-app"), 1)
        self.assertEqual(counts_ws0_again.get("files-app", 0), 0)

    def test_container_move_updates_dock(self):
        """Tests that moving a container across workspaces triggers dock indicator updates."""
        self.wm.set_workspace(0)
        win = self.wm.open_app("move-app", "Move", lambda: QLabel("M"), force_new=True)
        self.assertEqual(self.wm.get_app_window_counts(current_workspace_only=True).get("move-app"), 1)

        # Move to workspace 2 while active workspace is 0
        win.set_workspace(2)
        self.assertEqual(self.wm.get_app_window_counts(current_workspace_only=True).get("move-app", 0), 0)

        # Switch to workspace 2
        self.wm.set_workspace(2)
        self.assertEqual(self.wm.get_app_window_counts(current_workspace_only=True).get("move-app"), 1)

    def test_close_app_with_workspace_filter(self):
        """Tests that close_app with workspace parameter only closes windows on that workspace."""
        self.wm.set_workspace(0)
        win0 = self.wm.open_app("close-test", "Close 0", lambda: QLabel("0"), force_new=True)

        self.wm.set_workspace(1)
        win1 = self.wm.open_app("close-test", "Close 1", lambda: QLabel("1"), force_new=True)

        self.assertEqual(len(self.wm.get_windows_for_app("close-test")), 2)

        # Close on workspace 0 only
        self.wm.close_app("close-test", workspace=0)
        remaining = self.wm.get_windows_for_app("close-test")
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0].workspace, 1)

    def test_desktop_shortcuts_close_and_show_desktop(self):
        """Tests Alt+F4 active window close and Meta+D show desktop logic."""
        from src.vitre_shell.window_manager.container import WindowState
        from src.vitre_shell.main import Desktop
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.core.config import config

        bridge = ServiceBridge(poll_ms=10000)
        theme = Theme(config)
        real_desktop = Desktop(bridge, theme)
        real_desktop.show()

        try:
            real_desktop.set_workspace(0)
            win = real_desktop.window_manager.open_app("shortcut-win", "Shortcut Win", lambda: QLabel("Content"), force_new=True)
            self.assertEqual(real_desktop.window_manager.active_window, win)

            # Test toggle show desktop (minimize all)
            real_desktop._toggle_show_desktop()
            self.assertEqual(win.window_state, WindowState.MINIMIZED)

            # Toggle again to restore
            real_desktop._toggle_show_desktop()
            self.assertNotEqual(win.window_state, WindowState.MINIMIZED)

            # Test close active window (Alt+F4)
            real_desktop.window_manager.activate_window(win)
            real_desktop._close_active_window()
            self.assertNotIn(win, real_desktop.window_manager.containers)
        finally:
            real_desktop.deleteLater()


if __name__ == "__main__":
    unittest.main()


