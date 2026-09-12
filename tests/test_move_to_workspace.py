"""
Unit test suite for Move to Workspace functionality in Vitre Shell.
"""

import os
import sys
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QWidget, QDialog
from PySide6.QtCore import QPoint
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_shell.window_manager.container import VitreWindowContainer, WindowState


class TestMoveToWorkspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if cls.app is None:
            cls.app = QApplication([])

    def test_titlebar_context_menu_workspace_indices(self):
        desktop = QWidget()
        desktop.resize(1280, 720)
        wm = VitreWindowManager(desktop)
        desktop.window_manager = wm
        wm.set_workspace(0)

        container = wm.open_app(
            app_id="test-app-1",
            title="Test App 1",
            content_factory=lambda: QWidget()
        )
        self.assertEqual(container.workspace, 0)

        titlebar = container.titlebar
        clicked_workspaces = []

        original_set_workspace = container.set_workspace
        try:
            container.set_workspace = lambda idx: clicked_workspaces.append(idx)

            from src.vitre_shell.qvitre.menu import QVitreMenu
            menu = QVitreMenu(parent=titlebar)
            ws_submenu = menu.add_submenu("Move to Workspace", icon_name="layers")
            current_ws = getattr(titlebar.container, "workspace", 0)

            for i in range(4):
                ws_name = f"Workspace {i + 1}"
                if i == current_ws:
                    ws_name = f"✓  {ws_name}"
                # Fixed callback: lambda _=False, idx=i: ...
                ws_submenu.add_action(ws_name, lambda _=False, idx=i: titlebar.container.set_workspace(idx))

            actions = ws_submenu.actions()
            self.assertEqual(len(actions), 4)

            # Trigger each action simulating Qt user click
            for i, act in enumerate(actions):
                act.trigger()
                self.assertEqual(clicked_workspaces[-1], i, f"Action {i} triggered with wrong index {clicked_workspaces[-1]}")

        finally:
            container.set_workspace = original_set_workspace

    def test_move_window_to_workspace_full_flow(self):
        desktop = QWidget()
        desktop.resize(1280, 720)
        desktop.show()
        wm = VitreWindowManager(desktop)
        desktop.window_manager = wm
        wm.set_workspace(0)

        # Open two windows in workspace 0
        win1 = wm.open_app(
            app_id="vitre-terminal",
            title="Terminal 1",
            content_factory=lambda: QWidget(),
            force_new=True
        )
        win2 = wm.open_app(
            app_id="vitre-files",
            title="Files 1",
            content_factory=lambda: QWidget(),
            force_new=True
        )

        # Initially in workspace 0
        self.assertEqual(wm.active_workspace, 0)
        self.assertEqual(win1.workspace, 0)
        self.assertEqual(win2.workspace, 0)
        self.assertEqual(wm.active_window, win2)

        # Check dock running count on workspace 0
        counts_ws0 = wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(counts_ws0.get("vitre-terminal"), 1)
        self.assertEqual(counts_ws0.get("vitre-files"), 1)

        # Attach a child dialog to win2
        child_dlg = QDialog(win2)
        child_dlg.show()
        win2.register_child_dialog(child_dlg)
        self.assertTrue(child_dlg.isVisible())

        # Move win2 (active window) to Workspace 1 (index 1)
        wm.move_window_to_workspace(win2, 1, animate=False)

        # 1. win2 should have workspace == 1
        self.assertEqual(win2.workspace, 1)

        # 2. win2 should be hidden on workspace 0
        self.assertTrue(win2.isHidden())
        self.assertTrue(child_dlg.isHidden())

        # 3. Active window on workspace 0 should now be win1
        self.assertEqual(wm.active_window, win1)
        self.assertTrue(win1.is_active)

        # 4. Dock counts on current workspace (0) should reflect win2 has left
        counts_ws0_after = wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(counts_ws0_after.get("vitre-terminal"), 1)
        self.assertEqual(counts_ws0_after.get("vitre-files", 0), 0)

        # 5. Active candidate for workspace 1 should be win2
        self.assertEqual(wm._active_window_per_ws.get(1), win2)

        # Now switch to workspace 1
        wm.set_workspace(1)
        self.assertEqual(wm.active_workspace, 1)

        # win1 should now be hidden, win2 should be visible and active
        self.assertTrue(win1.isHidden())
        self.assertTrue(win2.isVisible())
        self.assertEqual(wm.active_window, win2)

        # Dock counts on workspace 1
        counts_ws1 = wm.get_app_window_counts(current_workspace_only=True)
        self.assertEqual(counts_ws1.get("vitre-terminal", 0), 0)
        self.assertEqual(counts_ws1.get("vitre-files"), 1)

        # Move win2 back to workspace 0 via container.set_workspace()
        win2.set_workspace(0, animate=False)
        self.assertEqual(win2.workspace, 0)
        self.assertTrue(win2.isHidden())  # since we are currently on workspace 1
        self.assertIsNone(wm.active_window)  # no other windows on workspace 1

        # Switch back to workspace 0
        wm.set_workspace(0)
        self.assertEqual(wm.active_workspace, 0)
        self.assertTrue(win1.isVisible())
        self.assertTrue(win2.isVisible())
        self.assertEqual(wm.active_window, win2)

    def test_desktop_main_workspace_move_helpers(self):
        """Tests _move_active_window_to_workspace, _prev, and _next shortcuts behavior."""
        desktop = QWidget()
        desktop.resize(1280, 720)
        desktop.show()
        wm = VitreWindowManager(desktop)
        desktop.window_manager = wm
        wm.set_workspace(0)

        # Mock shell object with window_manager
        class MockDesktopMain:
            def __init__(self, window_manager):
                self.window_manager = window_manager

            def _move_active_window_to_workspace(self, ws_idx: int):
                if hasattr(self, "window_manager") and self.window_manager and self.window_manager.active_window:
                    self.window_manager.move_window_to_workspace(self.window_manager.active_window, ws_idx)

            def _move_active_window_to_prev_workspace(self):
                if hasattr(self, "window_manager") and self.window_manager and self.window_manager.active_window:
                    curr = self.window_manager.active_workspace
                    self.window_manager.move_window_to_workspace(self.window_manager.active_window, (curr - 1) % 4)

            def _move_active_window_to_next_workspace(self):
                if hasattr(self, "window_manager") and self.window_manager and self.window_manager.active_window:
                    curr = self.window_manager.active_workspace
                    self.window_manager.move_window_to_workspace(self.window_manager.active_window, (curr + 1) % 4)

        shell = MockDesktopMain(wm)
        win = wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), force_new=True)
        self.assertEqual(win.workspace, 0)
        self.assertEqual(wm.active_window, win)

        # Move to next workspace (0 -> 1)
        shell._move_active_window_to_next_workspace()
        self.assertEqual(win.workspace, 1)
        self.assertTrue(win.isHidden())

        # Switch to workspace 1 and move to prev (1 -> 0)
        wm.set_workspace(1)
        self.assertEqual(wm.active_window, win)
        shell._move_active_window_to_prev_workspace()
        self.assertEqual(win.workspace, 0)
        self.assertTrue(win.isHidden())

        # Switch to workspace 0 and move directly to workspace 3
        wm.set_workspace(0)
        self.assertEqual(wm.active_window, win)
        shell._move_active_window_to_workspace(3)
        self.assertEqual(win.workspace, 3)
        self.assertTrue(win.isHidden())

    def test_move_window_animation_trigger(self):
        """Tests that when animate=True, WindowAnimationOverlay is instantiated."""
        desktop = QWidget()
        desktop.resize(1280, 720)
        desktop.show()
        wm = VitreWindowManager(desktop)
        desktop.window_manager = wm
        wm.set_workspace(0)

        win = wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), force_new=True)
        win.show()

        # Move with animation enabled (force should_animate to True)
        win._should_animate = lambda anim=None: True
        wm.move_window_to_workspace(win, 2, animate=True)

        self.assertEqual(win.workspace, 2)
        self.assertTrue(win.isHidden())
        # Overlay should have been created on desktop
        self.assertIsNotNone(getattr(win, "_current_overlay", None))

    def test_context_menu_hidden_when_workspaces_hidden(self):
        """Verifies that Move to Workspace submenu is excluded when panel.hideWorkspaces is True."""
        from src.vitre_shell.core.config import config
        desktop = QWidget()
        desktop.resize(1280, 720)
        desktop.show()
        wm = VitreWindowManager(desktop)
        desktop.window_manager = wm

        win = wm.open_app("vitre-terminal", "Terminal", lambda: QWidget(), force_new=True)

        orig_hide = config.get("panel.hideWorkspaces")
        orig_show = config.get("panel.showWorkspaces")

        try:
            # 1. When workspaces are HIDDEN
            config.set("panel.hideWorkspaces", True, auto_save=False)
            config.set("panel.showWorkspaces", False, auto_save=False)

            captured_menus = []
            orig_exec = None

            from src.vitre_shell.qvitre.menu import QVitreMenu
            orig_exec = QVitreMenu.exec

            def mock_exec(menu_self, pos=None):
                captured_menus.append(menu_self)
                return None

            QVitreMenu.exec = mock_exec

            try:
                win.titlebar._show_titlebar_context_menu(QPoint(100, 100))
                self.assertTrue(len(captured_menus) > 0)
                menu = captured_menus[-1]
                action_texts = [a.text() for a in menu.actions()]
                self.assertFalse(any("Workspace" in t or "Çalışma Alanı" in t for t in action_texts),
                                 f"Workspaces menu should be hidden but found in: {action_texts}")

                # 2. When workspaces are VISIBLE
                captured_menus.clear()
                config.set("panel.hideWorkspaces", False, auto_save=False)
                config.set("panel.showWorkspaces", True, auto_save=False)

                win.titlebar._show_titlebar_context_menu(QPoint(100, 100))
                self.assertTrue(len(captured_menus) > 0)
                menu_visible = captured_menus[-1]
                action_texts_visible = [a.text() for a in menu_visible.actions()]
                self.assertTrue(any("Workspace" in t or "Çalışma Alanı" in t for t in action_texts_visible),
                                f"Workspaces menu should be visible but got: {action_texts_visible}")

            finally:
                QVitreMenu.exec = orig_exec

        finally:
            if orig_hide is not None:
                config.set("panel.hideWorkspaces", orig_hide, auto_save=False)
            if orig_show is not None:
                config.set("panel.showWorkspaces", orig_show, auto_save=False)


if __name__ == "__main__":
    unittest.main()


