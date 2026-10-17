#!/usr/bin/env python3
"""
Shell state for applications that run as their own top-level window.

Since apps moved out of the in-process window manager, three things the dock
and the Alt+Tab switcher show are owned by the compositor instead: which
windows exist, which one has focus, and what each of them looks like. These
tests pin the shell side of that translation.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402
from src.vitre_shell.services.external_windows import (  # noqa: E402
    OVERLAY_OFF,
    OVERLAY_MENU,
    OVERLAY_PEEK,
    ExternalWindowItem,
    ExternalWindowsService,
    is_shell_window,
)
from src.vitre_shell.services import toplevel_apps as ta  # noqa: E402

_app = QApplication.instance() or QApplication([])


def _window(app_id="vitre-calculator.desktop", title="Calculator", **kw):
    return ExternalWindowItem(win_id="0x1", title=title, app_id=app_id, **kw)


class TestExternalWindowItem(unittest.TestCase):

    def test_compositor_facts_are_carried(self):
        w = _window(focused=True, maximized=True, x=120, y=40, width=800, height=600)
        self.assertTrue(w.focused)
        self.assertTrue(w.isFocused())
        self.assertTrue(w.maximized)
        self.assertEqual((w.x, w.y, w.width, w.height), (120, 40, 800, 600))

    def test_minimized_window_is_not_visible(self):
        self.assertFalse(_window(minimized=True).isVisible())
        self.assertTrue(_window(minimized=False).isVisible())


class TestWindowSnapshot(unittest.TestCase):

    def setUp(self):
        self.svc = ExternalWindowsService()

    def test_snapshot_is_shared_within_a_tick(self):
        wins = [_window()]
        with patch.object(ExternalWindowsService, "get_windows",
                          return_value=wins) as getter:
            first = self.svc.snapshot()
            second = self.svc.snapshot()
            self.assertIs(first, second)
            self.assertEqual(getter.call_count, 1)

    def test_fresh_snapshot_requeries(self):
        with patch.object(ExternalWindowsService, "get_windows",
                          return_value=[_window(focused=True)]):
            self.assertEqual(len(self.svc.snapshot(max_age=0.0)), 1)
            self.assertEqual(len(self.svc.snapshot(max_age=0.0)), 1)

    def test_mutation_invalidates_the_snapshot(self):
        with patch.object(ExternalWindowsService, "get_windows",
                          return_value=[_window()]):
            self.svc.snapshot()
            self.assertIsNotNone(self.svc._snapshot)
            with patch.object(ExternalWindowsService, "_send_arvit",
                              return_value="OK"):
                self.svc.minimize_window("0x1")
            self.assertIsNone(self.svc._snapshot)

    def test_focused_window_lookup(self):
        wins = [_window(), _window(app_id="vitre-files.desktop", focused=True)]
        with patch.object(ExternalWindowsService, "get_windows", return_value=wins):
            found = self.svc.focused_window(max_age=0.0)
        self.assertIsNotNone(found)
        self.assertEqual(found.app_id, "vitre-files.desktop")

    def test_overlay_state_round_trips(self):
        with patch.object(ExternalWindowsService, "_send_arvit",
                          return_value="OK") as send:
            self.assertTrue(self.svc.set_shell_overlay(OVERLAY_MENU))
            self.assertEqual(self.svc.shell_overlay_mode(), OVERLAY_MENU)
            self.assertTrue(self.svc.set_shell_overlay(OVERLAY_PEEK))
            self.assertEqual(self.svc.shell_overlay_mode(), OVERLAY_PEEK)
            self.assertTrue(self.svc.set_shell_overlay(OVERLAY_OFF))
        self.assertEqual([c.args[0] for c in send.call_args_list],
                         ["OVERLAY:1\n", "OVERLAY:2\n", "OVERLAY:0\n"])

    def test_unknown_mode_is_clamped(self):
        with patch.object(ExternalWindowsService, "_send_arvit",
                          return_value="OK") as send:
            self.svc.set_shell_overlay(9)
        self.assertEqual(send.call_args[0][0], "OVERLAY:2\n")


class TestShellWindowFilter(unittest.TestCase):

    def test_shell_surfaces_are_not_apps(self):
        """Menus, dialogs and the dock preview are separate Wayland surfaces
        of the shell's own process; without a filter each open menu would get
        a dock entry."""
        for app_id in ("vitre-session", "vitre-shell", "vitre-desktop"):
            self.assertTrue(is_shell_window(
                ExternalWindowItem(win_id="0x1", title="Preferences",
                                   app_id=app_id)), app_id)

    def test_application_windows_survive_the_filter(self):
        for app_id in ("vitre-calculator", "nm-connection-editor", "firefox"):
            self.assertFalse(is_shell_window(
                ExternalWindowItem(win_id="0x1", title="Window",
                                   app_id=app_id)), app_id)


class TestToplevelAggregation(unittest.TestCase):

    def test_window_counts_covers_every_registered_app(self):
        wins = [
            _window(app_id="vitre-calculator.desktop"),
            _window(app_id="vitre-calculator.desktop"),
            _window(app_id="vitre-files.desktop", title="Home"),
        ]
        counts = ta.window_counts(wins)
        self.assertEqual(counts.get("vitre-calculator"), 2)
        self.assertEqual(counts.get("vitre-files"), 1)

    def test_minimized_top_level_window_keeps_its_dot(self):
        wins = [_window(minimized=True)]
        self.assertEqual(ta.window_counts(wins).get("vitre-calculator"), 1)

    def test_active_app_id_follows_compositor_focus(self):
        wins = [_window(app_id="vitre-files.desktop", focused=True)]
        self.assertEqual(ta.active_app_id(wins), "vitre-files")

    def test_no_focused_window_means_no_active_app(self):
        self.assertEqual(ta.active_app_id([_window()]), "")
        self.assertEqual(ta.active_app_id([]), "")

    def test_unrelated_window_is_ignored(self):
        wins = [_window(app_id="firefox", title="Firefox", focused=True)]
        self.assertEqual(ta.active_app_id(wins), "")


class TestShellOverlayMode(unittest.TestCase):

    def _desktop(self):
        from src.vitre_shell.main import Desktop
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        bridge = ServiceBridge()
        return Desktop(bridge, Theme(config))

    def test_push_and_release_are_counted(self):
        desktop = self._desktop()
        calls = []
        with patch.object(ExternalWindowsService, "set_shell_overlay",
                          side_effect=lambda mode: calls.append(mode) or True):
            desktop.push_shell_overlay("alt-tab", OVERLAY_MENU)
            desktop.push_shell_overlay("dock-preview", OVERLAY_PEEK)
            desktop.release_shell_overlay("alt-tab")
            # A peek is still requested by the dock preview, so the mode
            # changes from "hide the apps" to "keep them".
            self.assertEqual(calls, [OVERLAY_MENU, OVERLAY_PEEK])
            desktop.release_shell_overlay("dock-preview")
            self.assertEqual(calls, [OVERLAY_MENU, OVERLAY_PEEK, OVERLAY_OFF])
        desktop.close()

    def test_menu_mode_wins_over_a_peek(self):
        """A flyout opening over a dock preview is modal: the applications
        have to go away even though the preview is still up."""
        desktop = self._desktop()
        calls = []
        with patch.object(ExternalWindowsService, "set_shell_overlay",
                          side_effect=lambda mode: calls.append(mode) or True):
            desktop.push_shell_overlay("dock-preview", OVERLAY_PEEK)
            desktop.push_shell_overlay("alt-tab", OVERLAY_MENU)
            self.assertEqual(calls, [OVERLAY_PEEK, OVERLAY_MENU])
        desktop.close()

    def test_release_of_an_unknown_owner_is_a_noop(self):
        desktop = self._desktop()
        calls = []
        with patch.object(ExternalWindowsService, "set_shell_overlay",
                          side_effect=lambda mode: calls.append(mode) or True):
            desktop.release_shell_overlay("never-pushed")
            self.assertEqual(calls, [])
        desktop.close()

    def test_peek_clears_the_backdrop_but_keeps_the_panels(self):
        """The desktop surface is raised for a peek; wallpaper stays visible so the background never turns black."""
        desktop = self._desktop()
        desktop.resize(1024, 768)
        desktop.show()
        with patch.object(ExternalWindowsService, "set_shell_overlay",
                          return_value=True):
            desktop.push_shell_overlay("dock-preview", OVERLAY_PEEK)
            self.assertTrue(desktop.wallpaper.isVisible())
            self.assertTrue(desktop.shortcuts.isVisible())
            self.assertTrue(desktop.top_panel.isVisible())
            desktop.release_shell_overlay("dock-preview")
            self.assertTrue(desktop.wallpaper.isVisible())
            self.assertTrue(desktop.shortcuts.isVisible())
        desktop.close()

    def test_reconcile_follows_visible_flyouts(self):
        desktop = self._desktop()
        calls = []
        desktop.resize(1024, 768)
        desktop.show()
        with patch.object(ExternalWindowsService, "set_shell_overlay",
                          side_effect=lambda mode: calls.append(mode) or True):
            desktop._reconcile_shell_overlay()
            self.assertEqual(calls, [])
            desktop.quick_settings.show()
            desktop._reconcile_shell_overlay()
            self.assertEqual(calls, [OVERLAY_MENU])
            desktop.quick_settings.hide()
            desktop._reconcile_shell_overlay()
            self.assertEqual(calls, [OVERLAY_MENU, OVERLAY_OFF])
        desktop.close()


class TestDockFollowsTopLevelWindows(unittest.TestCase):

    def _desktop(self):
        from src.vitre_shell.main import Desktop
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        bridge = ServiceBridge()
        return Desktop(bridge, Theme(config))

    def test_running_button_created_for_unpinned_app(self):
        from src.vitre_shell.components.dock import Dock
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config

        theme = Theme(config)
        dock = Dock(ServiceBridge(), theme)
        win = _window(app_id="vitre-calculator.desktop")

        class FakeWindowManager:
            containers = []
            active_workspace = 0

        class FakeDesktop:
            window_manager = FakeWindowManager()

        desktop = FakeDesktop()
        dock.setParent(None)
        # _show_window_preview resolves the Desktop through .window(); emulate
        # that by parenting the dock to a real widget that exposes the manager.
        from PySide6.QtWidgets import QWidget
        host = QWidget()
        host.window_manager = FakeWindowManager()
        host.resize(1024, 768)
        dock.setParent(host)
        host.show()

        btn = None
        for candidate in dock.findChildren(type(dock.app_buttons[next(iter(dock.app_buttons))])):
            if candidate.app.get("id") == "vitre-calculator":
                btn = candidate
                break
        if btn is None:
            btn = dock.ensure_running_button({
                "id": "vitre-calculator",
                "name": "Calculator",
                "icon": "calculator",
                "exec": "vitre-calculator",
            })
        btn.set_running(1)

        with patch.object(ExternalWindowsService, "snapshot", return_value=[win]):
            btn.instance_count = 1
            btn._show_window_preview()

        popup = getattr(host, "_dock_preview_popup", None)
        self.assertIsNotNone(popup, "preview popup was never shown")
        self.assertTrue(popup.isVisible())
        self.assertEqual(len(popup._cards), 1)
        host.close()
        dock.deleteLater()

    def test_external_window_toggle_windows_style(self):
        """Single external window toggles between minimize and activate like Windows taskbar."""
        desktop = self._desktop()
        win = _window(app_id="vitre-notepad.desktop", title="Notepad - Artan Linux")
        min_calls = []
        act_calls = []
        res_calls = []
        win.minimize = lambda: min_calls.append(1) or True
        win.activate = lambda: act_calls.append(1) or True
        win.restore = lambda: res_calls.append(1) or True

        with patch.object(desktop, "_external_windows", return_value=[win]):
            # 1. First click: not active -> activates
            desktop._toggle_external_window("vitre-notepad", was_active=False)
            self.assertEqual(len(act_calls), 1)
            self.assertEqual(len(min_calls), 0)

            # 2. Second click: active -> minimizes
            desktop._toggle_external_window("vitre-notepad", was_active=True)
            self.assertEqual(len(min_calls), 1)

            # 3. Third click: minimized -> restores and activates
            win.minimized = True
            desktop._toggle_external_window("vitre-notepad", was_active=False)
            self.assertEqual(len(res_calls), 1)
            self.assertEqual(len(act_calls), 2)

        desktop.close()

    def test_external_window_toggle_multi_window_cycling(self):
        """Multiple external windows cycle in order on consecutive clicks when active."""
        desktop = self._desktop()
        win1 = ExternalWindowItem("0x1", "Doc 1", app_id="vitre-notepad.desktop")
        win2 = ExternalWindowItem("0x2", "Doc 2", app_id="vitre-notepad.desktop")
        act1, act2 = [], []
        win1.activate = lambda: act1.append(1) or True
        win2.activate = lambda: act2.append(1) or True

        with patch.object(desktop, "_external_windows", return_value=[win1, win2]):
            # 1st click (not active) -> activates first window (win1)
            desktop._toggle_external_window("vitre-notepad", was_active=False)
            self.assertEqual(len(act1), 1)
            self.assertEqual(len(act2), 0)

            # 2nd click (active) -> cycles to next window (win2)
            desktop._toggle_external_window("vitre-notepad", was_active=True)
            self.assertEqual(len(act1), 1)
            self.assertEqual(len(act2), 1)

            # 3rd click (active) -> cycles back to first window (win1)
            desktop._toggle_external_window("vitre-notepad", was_active=True)
            self.assertEqual(len(act1), 2)
            self.assertEqual(len(act2), 1)

        desktop.close()


if __name__ == "__main__":
    unittest.main()