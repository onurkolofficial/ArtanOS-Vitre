# -*- coding: utf-8 -*-
"""
Unit tests for Vitre UI Dialog Architecture:
1. Frosted glass acrylic rendering with increased inner window emphasis (Dark & Light themes)
2. Active vs Inactive border focus synchronization (blue/accent on focus, normal border on unfocus)
3. Modal lock guard: parent window interaction blocked while dialog is open
4. Attention effect ('renk titremesi'): neon flash pulse and micro-shake on parent click
5. Multi-app window switching: window and dialog brought forward together with dialog in front
6. VitrePromptDialog / VitreInputDialog drop-in APIs
7. VitreAlert focus, modal guard, and attention effect
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication, QWidget, QMainWindow, QPushButton, QLineEdit
from PySide6.QtCore import Qt, QPoint, QEvent, QTimer
from PySide6.QtGui import QMouseEvent, QColor

from src.vitre_ui.dialogs.dialog import VitreDialog, VitreFileDialog, _VitreModalGuardFilter
from src.vitre_ui.dialogs.message_box import VitreMessageBox
from src.vitre_ui.dialogs.prompt import VitrePromptDialog, VitreInputDialog
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_ui.surfaces.window import VitreWindow
from src.vitre_shell.window_manager.container import VitreWindowContainer
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_ui.core.theme import VitreTheme


class TestVitreDialogArchitecture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        VitreTheme.set_mode("dark")
        self.theme = VitreTheme.current()

    def test_dialog_focus_border_synchronization(self):
        """Verifies active vs inactive border focus synchronization and width."""
        dlg = VitreDialog(title="Test Focus Dialog", theme=self.theme)
        dlg.resize(400, 250)

        # Default state should be active (accent/blue border, 2.0px)
        self.assertTrue(dlg.is_active)

        # Test setting inactive (normal border, 1.0px)
        dlg.set_active(False)
        self.assertFalse(dlg.is_active)

        # Test setting active (accent border, 2.0px)
        dlg.set_active(True)
        self.assertTrue(dlg.is_active)

        dlg.close()
        dlg.deleteLater()

    def test_attention_effect_renk_titremesi(self):
        """Verifies trigger_attention_effect animates flash intensity and micro-shake."""
        dlg = VitreDialog(title="Attention Test", theme=self.theme)
        dlg.resize(400, 250)
        dlg.show()

        orig_pos = dlg.pos()
        self.assertEqual(dlg._flash_intensity, 0.0)

        # Trigger attention effect
        dlg.trigger_attention_effect()

        self.assertTrue(dlg._flash_animating)
        self.assertGreater(dlg._flash_intensity, 0.0)
        self.assertIsNotNone(dlg._flash_anim_timer)
        self.assertTrue(dlg._flash_anim_timer.isActive())

        # Step animation manually to test smooth decay and finish
        for _ in range(25):
            dlg._step_attention_animation()

        # Should finish cleanly, reset intensity, and restore original position
        self.assertFalse(dlg._flash_animating)
        self.assertEqual(dlg._flash_intensity, 0.0)
        self.assertEqual(dlg.pos(), orig_pos)

        dlg.close()
        dlg.deleteLater()

    def test_modal_guard_blocks_parent_clicks_and_triggers_flash(self):
        """Verifies clicking on parent window is blocked and triggers attention effect on dialog."""
        parent_win = QWidget()
        parent_win.resize(600, 400)
        btn = QPushButton("Click Me", parent_win)
        btn.setGeometry(50, 50, 100, 30)
        parent_win.show()

        dlg = VitreDialog(parent=parent_win, title="Modal Dialog", modal=True, theme=self.theme)
        dlg.show()

        # Modal guard should be installed on parent_win
        self.assertIsNotNone(dlg._modal_guard)
        self.assertIn(parent_win, dlg._modal_guard._installed_widgets)
        self.assertIn(btn, dlg._modal_guard._installed_widgets)

        # Simulate click on parent window
        click_event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPoint(20, 20),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        handled = dlg._modal_guard.eventFilter(parent_win, click_event)

        # Guard must block the click (returns True) and trigger attention flash
        self.assertTrue(handled)
        self.assertTrue(dlg._flash_animating)
        self.assertGreater(dlg._flash_intensity, 0.0)

        dlg.close()
        dlg.deleteLater()
        parent_win.close()
        parent_win.deleteLater()

    def test_container_child_dialog_registration_and_focus(self):
        """Verifies VitreWindowContainer propagates active/inactive state to child dialogs."""
        desktop = QWidget()
        container = VitreWindowContainer("test-app", "Test App", parent=desktop)
        container.resize(600, 400)

        dlg = VitreDialog(parent=container, title="Container Dialog", modal=True, theme=self.theme)
        dlg.show()

        # Child dialog must be registered in container
        self.assertIn(dlg, container.child_dialogs)
        self.assertIn(dlg, container.get_modal_dialogs())

        # When container becomes active, dialog should be active
        container.set_active(True)
        self.assertTrue(dlg.is_active)

        # When container becomes inactive, dialog should become inactive (normal border)
        container.set_active(False)
        self.assertFalse(dlg.is_active)

        # When container becomes active again, dialog should regain active border
        container.set_active(True)
        self.assertTrue(dlg.is_active)

        dlg.close()
        dlg.deleteLater()
        container.deleteLater()
        desktop.deleteLater()

    def test_vitre_window_child_dialog_registration_and_focus(self):
        """Verifies standalone VitreWindow registers child dialogs and synchronizes focus."""
        win = VitreWindow(title="Main App Window", width=800, height=600)
        win.show()

        dlg = VitreDialog(parent=win, title="Window Dialog", modal=True, theme=self.theme)
        dlg.show()

        self.assertIn(dlg, win.get_modal_dialogs())

        # Frosted active toggle propagates to dialog
        win.set_frosted_active(True)
        self.assertTrue(dlg.is_active)

        win.set_frosted_active(False)
        self.assertFalse(dlg.is_active)

        win.set_frosted_active(True)
        self.assertTrue(dlg.is_active)

        dlg.close()
        dlg.deleteLater()
        win.close()
        win.deleteLater()

    def test_window_manager_activate_brings_dialog_in_front(self):
        """Verifies switching to an app via window manager raises both window and dialog with dialog on top."""
        desktop = QWidget()
        desktop.resize(1024, 768)
        wm = VitreWindowManager(desktop)

        # Container 1 (with open dialog)
        c1 = VitreWindowContainer("app-1", "App 1", parent=desktop)
        wm.add_container(c1)
        dlg = VitreDialog(parent=c1, title="App 1 Modal", modal=True, theme=self.theme)
        dlg.show()

        # Container 2 (other app)
        c2 = VitreWindowContainer("app-2", "App 2", parent=desktop)
        wm.add_container(c2)

        # Switch to App 2
        wm.activate_window(c2)
        self.assertEqual(wm.active_window, c2)
        self.assertFalse(c1.is_active)
        self.assertFalse(dlg.is_active)  # Dialog loses active border when App 2 is focused

        # Switch back to App 1
        wm.activate_window(c1)
        self.assertEqual(wm.active_window, c1)
        self.assertTrue(c1.is_active)
        self.assertTrue(dlg.is_active)   # Dialog regains active accent border

        dlg.close()
        dlg.deleteLater()
        c1.deleteLater()
        c2.deleteLater()
        desktop.deleteLater()

    def test_vitre_prompt_dialog_apis(self):
        """Verifies VitrePromptDialog and VitreInputDialog drop-in capabilities."""
        # Alias test
        self.assertIs(VitrePromptDialog, VitreInputDialog)

        # Text prompt
        prompt_dlg = VitrePromptDialog(
            title="Rename Tab",
            label="Enter new tab title:",
            default_value="Terminal 1",
            theme=self.theme
        )
        self.assertEqual(prompt_dlg.windowTitle(), "Rename Tab")
        self.assertEqual(prompt_dlg.input_widget.text(), "Terminal 1")

        # Simulate confirm
        prompt_dlg.input_widget.setText("New Tab Title")
        prompt_dlg._on_accept()

        self.assertTrue(prompt_dlg.is_accepted())
        self.assertEqual(prompt_dlg.value(), "New Tab Title")
        prompt_dlg.deleteLater()

        # Integer prompt
        int_dlg = VitrePromptDialog(
            title="Set Port",
            label="Port number:",
            input_mode="int",
            default_value=8080,
            min_value=1,
            max_value=65535,
            theme=self.theme
        )
        self.assertEqual(int_dlg.input_widget.value(), 8080)
        int_dlg.deleteLater()

    def test_vitre_alert_focus_and_attention(self):
        """Verifies VitreAlert focus synchronization, attention effect, and modal guard."""
        parent_win = QWidget()
        parent_win.resize(600, 400)
        parent_win.show()

        alert = VitreAlert(parent=parent_win, title="Disk Alert", message="Disk space low", theme=self.theme)
        alert.show_centered(animated=False)

        # Active state check
        self.assertTrue(alert.is_active)
        alert.set_active(False)
        self.assertFalse(alert.is_active)
        alert.set_active(True)
        self.assertTrue(alert.is_active)

        # Attention effect check
        alert.trigger_attention_effect()
        self.assertTrue(alert._flash_animating)
        self.assertGreater(alert._flash_intensity, 0.0)

        # Modal guard blocks click on parent window
        click_event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPoint(10, 10),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        handled = alert._modal_guard.eventFilter(parent_win, click_event)
        self.assertTrue(handled)

        alert.close()
        alert.deleteLater()
        parent_win.close()
        parent_win.deleteLater()

    def test_vitre_file_dialog_focus_and_modal_inheritance(self):
        """Verifies VitreFileDialog inherits VitreDialog architecture."""
        parent_win = QWidget()
        dlg = VitreFileDialog(parent=parent_win, title="Open Document", theme=self.theme)
        self.assertTrue(isinstance(dlg, VitreDialog))
        self.assertTrue(dlg.is_active)

        dlg.set_active(False)
        self.assertFalse(dlg.is_active)
        dlg.set_active(True)
        self.assertTrue(dlg.is_active)

        dlg.close()
        dlg.deleteLater()
        parent_win.deleteLater()

    def test_frosted_acrylic_rendering_dark_and_light(self):
        """Verifies VitreDialog paintEvent executes cleanly in dark and light themes without error or seams."""
        # 1. Dark theme paint execution
        VitreTheme.set_mode("dark")
        dark_dlg = VitreDialog(title="Dark Frosted Dialog", theme=VitreTheme.current())
        dark_dlg.resize(450, 300)
        dark_dlg.show()
        # Trigger paintEvent via render / repaint
        pm_dark = dark_dlg.grab()
        self.assertFalse(pm_dark.isNull())
        self.assertGreater(pm_dark.width(), 0)
        self.assertGreater(pm_dark.height(), 0)
        dark_dlg.close()
        dark_dlg.deleteLater()

        # 2. Light theme paint execution
        VitreTheme.set_mode("light")
        light_dlg = VitreDialog(title="Light Frosted Dialog", theme=VitreTheme.current())
        light_dlg.resize(450, 300)
        light_dlg.show()
        pm_light = light_dlg.grab()
        self.assertFalse(pm_light.isNull())
        self.assertGreater(pm_light.width(), 0)
        self.assertGreater(pm_light.height(), 0)
        light_dlg.close()
        light_dlg.deleteLater()

        # Restore dark
        VitreTheme.set_mode("dark")

    def test_file_dialog_card_styling(self):
        """Verifies VitreFileDialog applies clean recessed card styling to places and file lists."""
        dlg = VitreFileDialog(title="Select Package", theme=self.theme)
        dlg.resize(600, 420)
        dlg.show()

        ss = dlg.styleSheet()
        self.assertIn("QListWidget#filePlacesList", ss)
        self.assertIn("QListWidget#fileItemsList", ss)
        self.assertIn("rgba(10, 16, 28,", ss)

        # Grab pixmap to verify flawless paint execution
        pm = dlg.grab()
        self.assertFalse(pm.isNull())

        dlg.close()
        dlg.deleteLater()

    def test_shared_blur_provider_frosted_call(self):
        """Verifies VitreDialog delegates to SharedBlurProvider.paint_frosted_glass for true blurred glass."""
        from unittest.mock import patch
        from src.vitre_shell.core.blur import SharedBlurProvider

        dlg = VitreDialog(title="Blur Delegation Test", theme=self.theme)
        dlg.resize(400, 300)
        dlg.show()

        called_params = []
        orig_paint = SharedBlurProvider.paint_frosted_glass

        def mock_paint(*args, **kwargs):
            called_params.append(kwargs)
            return orig_paint(*args, **kwargs)

        with patch("src.vitre_ui.dialogs.dialog.SharedBlurProvider.paint_frosted_glass", side_effect=mock_paint):
            dlg.grab()

        self.assertGreaterEqual(len(called_params), 1)
        params = called_params[0]
        # Verify blur is enabled and tint has elevated emphasis
        self.assertTrue(params.get("blur_enabled"))
        self.assertEqual(params.get("corner_radius"), 14)
        tint = params.get("tint_color")
        self.assertIsNotNone(tint)
        self.assertEqual(tint.alpha(), 185)  # Dark mode elevated tint

        dlg.close()
        dlg.deleteLater()

    def test_dialog_uses_own_backdrop_position_not_parent_app(self):
        """Verifies dialog samples wallpaper from its own position, not the parent app's position."""
        from unittest.mock import patch

        parent_win = QWidget()
        parent_win.setGeometry(100, 100, 800, 600)
        parent_win.show()

        dlg = VitreDialog(parent=parent_win, title="Coordinate Test", theme=self.theme)
        dlg.resize(400, 200)
        dlg.show()

        # The dialog's backdrop position should be at its own coordinates (e.g. centered around 300, 300),
        # NEVER at the parent app's top-left (100, 100).
        backdrop_pos = dlg._get_global_pos()
        self.assertIsNotNone(backdrop_pos)
        self.assertNotEqual(backdrop_pos, QPoint(100, 100))
        self.assertEqual(backdrop_pos, dlg.pos())

        dlg.close()
        dlg.deleteLater()
        parent_win.close()
        parent_win.deleteLater()

    def test_dialog_titlebar_drag_updates_backdrop_position_dynamically(self):
        """Verifies dragging the title bar updates the dialog position and backdrop sampling in real time."""
        from PySide6.QtGui import QMouseEvent, QPointingDevice
        from PySide6.QtCore import QPointF

        dlg = VitreDialog(title="Drag Backdrop Test", theme=self.theme)
        dlg.resize(400, 250)
        dlg.show()

        start_pos = dlg.pos()
        initial_backdrop = dlg._get_global_pos()
        self.assertEqual(initial_backdrop, start_pos)

        # 1. Simulate mouse press on titlebar at local (50, 15) with manual dragging fallback
        from unittest.mock import patch
        with patch.object(dlg, "windowHandle", return_value=None):
            press_local = QPointF(50, 15)
            press_global = QPointF(start_pos.x() + 50, start_pos.y() + 15)
            press_ev = QMouseEvent(
                QEvent.Type.MouseButtonPress,
                press_local,
                press_global,
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            dlg.titlebar.mousePressEvent(press_ev)
            self.assertTrue(dlg.titlebar._is_dragging)

        # 2. Simulate dragging by (+80, +50)
        move_local = QPointF(130, 65)
        move_global = QPointF(start_pos.x() + 130, start_pos.y() + 65)
        move_ev = QMouseEvent(
            QEvent.Type.MouseMove,
            move_local,
            move_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        dlg.titlebar.mouseMoveEvent(move_ev)

        # Dialog should have moved by (+80, +50) and _backdrop_pos should be updated dynamically!
        expected_pos = start_pos + QPoint(80, 50)
        self.assertEqual(dlg.pos(), expected_pos)
        self.assertEqual(dlg._backdrop_pos, expected_pos)
        self.assertEqual(dlg._get_global_pos(), expected_pos)

        # 3. Release mouse
        release_ev = QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            move_local,
            move_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        dlg.titlebar.mouseReleaseEvent(release_ev)
        self.assertFalse(dlg.titlebar._is_dragging)
        self.assertEqual(dlg._backdrop_pos, expected_pos)

        dlg.close()
        dlg.deleteLater()

    def test_dialog_start_system_move_and_compositor_sync(self):
        """Verifies startSystemMove is used for native top-level window moves and compositor pos is polled."""
        from unittest.mock import MagicMock, patch
        from PySide6.QtCore import QPointF

        dlg = VitreDialog(title="System Move Test", theme=self.theme)
        dlg.resize(400, 250)
        dlg.show()

        mock_window_handle = MagicMock()
        mock_window_handle.startSystemMove.return_value = True

        with patch.object(dlg, "windowHandle", return_value=mock_window_handle):
            press_ev = QMouseEvent(
                QEvent.Type.MouseButtonPress,
                QPointF(50, 15),
                QPointF(100, 100),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            dlg.titlebar.mousePressEvent(press_ev)

            # startSystemMove must have been called to initiate native Wayland movement
            mock_window_handle.startSystemMove.assert_called_once()
            self.assertTrue(press_ev.isAccepted())
            self.assertIsNotNone(dlg.titlebar._sys_move_timer)
            self.assertTrue(dlg.titlebar._sys_move_timer.isActive())

            # Test compositor pos sync update
            with patch("src.vitre_shell.core.window_move._send", return_value="450,320\n"):
                dlg._arvit_token = "dlg_test_token"
                pos = dlg.titlebar._sync_compositor_pos()
                self.assertEqual(pos, QPoint(450, 320))
                self.assertEqual(dlg._backdrop_pos, QPoint(450, 320))

            # Simulate release to stop timer
            release_ev = QMouseEvent(
                QEvent.Type.MouseButtonRelease,
                QPointF(50, 15),
                QPointF(100, 100),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
            dlg.titlebar.mouseReleaseEvent(release_ev)
            self.assertFalse(dlg.titlebar._sys_move_timer.isActive())

        dlg.close()
        dlg.deleteLater()

    def test_dialog_drag_poll_keeps_alive_during_pause_and_updates_backdrop_in_real_time(self):
        """Verifies polling timer stays active continuously during drag hesitations and updates backdrop real-time."""
        from unittest.mock import MagicMock, patch

        dlg = VitreDialog(title="Continuous Drag Test", theme=self.theme)
        dlg.resize(400, 250)
        dlg.show()

        tb = dlg.titlebar
        tb._start_sys_move_poll()
        self.assertTrue(tb._sys_move_active)
        self.assertTrue(tb._sys_move_timer.isActive())

        # Simulate 25 poll ticks where position hasn't moved yet (mouse pause)
        with patch.object(QApplication, "mouseButtons", return_value=Qt.MouseButton.LeftButton), \
             patch.object(tb, "_sync_compositor_pos", return_value=QPoint(200, 150)):
            for _ in range(25):
                tb._on_sys_move_poll()

            # Timer MUST STILL BE ACTIVE! (Old bug killed it at tick 15)
            self.assertTrue(tb._sys_move_timer.isActive())
            self.assertEqual(dlg._backdrop_pos, QPoint(200, 150))

            # Now simulate moving the window to (260, 190)
            with patch.object(tb, "_sync_compositor_pos", return_value=QPoint(260, 190)):
                tb._on_sys_move_poll()
                self.assertEqual(dlg._backdrop_pos, QPoint(260, 190))
                self.assertEqual(tb._idle_poll_count, 0)
                self.assertTrue(tb._sys_move_timer.isActive())

        # When mouse is released and position settles, timer stops cleanly
        with patch.object(QApplication, "mouseButtons", return_value=Qt.MouseButton.NoButton), \
             patch.object(tb, "_sync_compositor_pos", return_value=QPoint(260, 190)):
            for _ in range(16):
                tb._on_sys_move_poll()
            self.assertFalse(tb._sys_move_timer.isActive())

        dlg.close()
        dlg.deleteLater()

    def test_ensure_compositor_binding_proactively_binds_token(self):
        """Verifies _ensure_compositor_binding queries WINDOWS and binds token to arvit view."""
        from unittest.mock import patch
        import json

        dlg = VitreDialog(title="Token Binding Test", theme=self.theme)
        dlg.resize(420, 260)

        fake_windows_json = json.dumps([
            {"id": "0x55aa1234", "title": "Token Binding Test", "focused": True, "x": 300, "y": 200, "width": 420, "height": 260}
        ])

        sent_commands = []
        def fake_send(cmd, timeout=0.1):
            sent_commands.append(cmd)
            if cmd == "WINDOWS\n":
                return fake_windows_json
            if cmd.startswith("BIND:"):
                return "OK"
            return None

        with patch("src.vitre_shell.core.window_move._send", side_effect=fake_send):
            token = dlg._ensure_compositor_binding()
            self.assertIsNotNone(token)
            self.assertTrue(token.startswith("dlg_"))
            self.assertEqual(dlg._arvit_token, token)
            self.assertEqual(dlg._backdrop_pos, QPoint(300, 200))
            self.assertTrue(any(c.startswith(f"BIND:{token}:0x55aa1234") for c in sent_commands))

        dlg.close()
        dlg.deleteLater()

    def test_first_drag_binds_dialog_when_parent_has_focus(self):
        """Verifies on the very first drag, the dialog binds its own view even when parent has compositor focus."""
        from unittest.mock import patch
        import json

        parent_win = QWidget()
        parent_win.resize(900, 600)
        parent_win.setWindowTitle("Vitre Notepad")

        dlg = VitreDialog(parent=parent_win, title="Open Document", theme=self.theme)
        dlg.resize(500, 300)

        # Arvit WINDOWS returns parent app as currently focused, and dialog as unfocused
        fake_windows_json = json.dumps([
            {"id": "0xparent_123", "title": "Vitre Notepad", "focused": True, "x": 100, "y": 80, "width": 900, "height": 600},
            {"id": "0xdialog_456", "title": "Open Document", "focused": False, "x": 300, "y": 230, "width": 500, "height": 300}
        ])

        sent_commands = []
        def fake_send(cmd, timeout=0.1):
            sent_commands.append(cmd)
            if cmd == "WINDOWS\n":
                return fake_windows_json
            if cmd.startswith("BIND:"):
                return "OK"
            if cmd.startswith("BEGINMOVE:"):
                return "OK"
            if cmd.startswith("POS:"):
                return "320,245\n"
            return None

        with patch("src.vitre_shell.core.window_move._send", side_effect=fake_send):
            # Simulate mousePressEvent on dialog titlebar on first drag
            press_ev = QMouseEvent(
                QEvent.Type.MouseButtonPress,
                QPoint(50, 15),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            dlg.titlebar.mousePressEvent(press_ev)

            # Must have bound 0xdialog_456, NOT 0xparent_123!
            token = dlg._arvit_token
            self.assertIsNotNone(token)
            self.assertTrue(any(c.startswith(f"BIND:{token}:0xdialog_456") for c in sent_commands))
            self.assertFalse(any("0xparent_123" in c for c in sent_commands))

            # Must have sent BEGINMOVE with dialog token
            self.assertIn(f"BEGINMOVE:{token}\n", sent_commands)

            # Must be actively polling
            self.assertTrue(dlg.titlebar._sys_move_timer.isActive())

            # First poll update immediately samples from dialog's move position
            dlg.titlebar._on_sys_move_poll()
            self.assertEqual(dlg._backdrop_pos, QPoint(320, 245))

            # Stop drag
            dlg.titlebar._stop_sys_move_poll()
            self.assertFalse(dlg.titlebar._sys_move_timer.isActive())

        dlg.close()
        dlg.deleteLater()
        parent_win.close()
        parent_win.deleteLater()

    def test_dialog_screen_center_positioning_and_compositor_setpos(self):
        """Verifies dialogs opening at (0, 0) are positioned in the screen center via SETPOS."""
        from unittest.mock import patch
        from PySide6.QtCore import QRect
        import json

        dlg = VitreDialog(title="Center Test Dialog", theme=self.theme)
        dlg.resize(400, 240)

        fake_windows_json = json.dumps([
            {"id": "0xcenter_123", "title": "Center Test Dialog", "focused": True, "x": 0, "y": 0, "width": 400, "height": 240}
        ])

        sent_commands = []
        def fake_send(cmd, timeout=0.1):
            sent_commands.append(cmd)
            if cmd == "WINDOWS\n":
                return fake_windows_json
            if cmd.startswith("BIND:") or cmd.startswith("SETPOS:") or cmd.startswith("FOCUS:"):
                return "OK"
            return None

        screen = dlg.screen() or QApplication.primaryScreen()
        sg = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)
        expected_cx = max(sg.left() + 10, min(sg.x() + (sg.width() - dlg.width()) // 2, sg.right() - dlg.width() - 10))
        expected_cy = max(sg.top() + 30, min(sg.y() + (sg.height() - dlg.height()) // 2, sg.bottom() - dlg.height() - 10))

        with patch("src.vitre_shell.core.window_move._send", side_effect=fake_send):
            token = dlg._ensure_compositor_binding()
            self.assertIsNotNone(token)
            self.assertTrue(dlg._compositor_centered)
            # SETPOS command must have been sent with screen center coordinates
            self.assertIn(f"SETPOS:{token}:{expected_cx}:{expected_cy}\n", sent_commands)
            self.assertIn(f"FOCUS:{token}\n", sent_commands)
            self.assertEqual(dlg._backdrop_pos, QPoint(expected_cx, expected_cy))

            # Calling center_on_screen manually re-centers and updates compositor
            dlg.center_on_screen()
            self.assertEqual(dlg._backdrop_pos, QPoint(expected_cx, expected_cy))

        dlg.close()
        dlg.deleteLater()

    def test_parent_click_raises_dialog_on_compositor(self):
        """Verifies clicking on the parent window sends FOCUS/RAISE to compositor to keep dialog in front."""
        from unittest.mock import patch
        from PySide6.QtCore import QPointF

        parent_win = QWidget()
        parent_win.resize(800, 500)
        parent_win.show()

        dlg = VitreDialog(parent=parent_win, title="Modal Front Test", modal=True, theme=self.theme)
        dlg.show()
        dlg._arvit_token = "dlg_front_test"

        sent_commands = []
        def fake_send(cmd, timeout=0.1):
            sent_commands.append(cmd)
            return "OK"

        with patch("src.vitre_shell.core.window_move._send", side_effect=fake_send):
            # Simulate clicking on the parent window
            click_event = QMouseEvent(
                QEvent.Type.MouseButtonPress,
                QPointF(100, 100),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            handled = dlg._modal_guard.eventFilter(parent_win, click_event)
            self.assertTrue(handled)
            # Must send FOCUS command to arvit to keep dialog in front
            self.assertIn("FOCUS:dlg_front_test\n", sent_commands)
            # Must activate attention flash
            self.assertTrue(dlg._flash_animating)

            # Simulate activation sync
            sent_commands.clear()
            dlg._modal_guard._sync_on_activate()
            self.assertIn("FOCUS:dlg_front_test\n", sent_commands)

        dlg.close()
        dlg.deleteLater()
        parent_win.close()
        parent_win.deleteLater()


if __name__ == "__main__":
    unittest.main()



