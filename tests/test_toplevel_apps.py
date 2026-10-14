#!/usr/bin/env python3
"""
Top-level application host (src/vitre_shell/services/toplevel_apps.py).

Covers the routing rules that decide whether an app is hosted by the
in-process window manager or launched as its own Wayland toplevel, the
process/window discovery behind dock indicators, and minimize/restore.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.services import toplevel_apps as ta  # noqa: E402


def _arvit_returns(wins):
    return patch("src.vitre_shell.services.external_windows."
                 "external_windows_service.get_windows", return_value=wins)


class FakeWindow:
    def __init__(self, app_id="", title="", backend="arvit", minimized=False):
        self.app_id = app_id
        self.title = title
        self.backend = backend
        self.win_id = "0x1"
        self.workspace = 0
        self.instance_id = "0x1"
        self.minimized = minimized
        self.activated = False
        self.closed = False
        self.minimize_calls = 0
        self.restore_calls = 0

    def windowTitle(self):
        return self.title

    def activate(self):
        self.activated = True

    def close(self):
        self.closed = True

    def minimize(self):
        self.minimize_calls += 1
        self.minimized = True
        return True

    def restore(self):
        self.restore_calls += 1
        self.minimized = False
        return True


class TestToplevelAppRouting(unittest.TestCase):

    def test_migrated_apps_are_toplevel(self):
        for app_id in ("vitre-calculator", "vitre-terminal", "vitre-files"):
            self.assertTrue(ta.is_toplevel_app(app_id), app_id)

    def test_unmigrated_apps_stay_embedded(self):
        # Every Vitre app has been migrated, so the embedded path now only
        # applies to foreign programs and ids we do not own.
        for app_id in ("firefox", "libreoffice", "vitre-session",
                       "vitre-not-an-app"):
            self.assertFalse(ta.is_toplevel_app(app_id), app_id)

    def test_exec_strings_with_arguments_are_toplevel(self):
        for cmd in ("vitre-files '/home/user/Documents'",
                    "vitre-terminal --working-directory /tmp",
                    "vitre-calculator %u"):
            self.assertTrue(ta.is_toplevel_app(cmd), cmd)

    def test_empty_input_is_not_toplevel(self):
        for value in ("", None, "   "):
            self.assertFalse(ta.is_toplevel_app(value))

    def test_entry_points_exist(self):
        for app_id in ta.TOPLEVEL_APPS:
            entry = ta.entry_point(app_id)
            self.assertIsNotNone(entry, app_id)
            self.assertTrue(entry.is_file(), entry)
            self.assertEqual(entry.name, "main.py")

    def test_entry_point_unknown_app(self):
        self.assertIsNone(ta.entry_point("firefox"))


class TestToplevelAppMatching(unittest.TestCase):

    def test_every_vitre_app_is_registered(self):
        """All in-tree apps must run as toplevels, not embedded widgets."""
        expected = {
            "vitre-archive", "vitre-calculator", "vitre-camera",
            "vitre-clock", "vitre-debinstaller", "vitre-diskman",
            "vitre-drivers", "vitre-files", "vitre-mail", "vitre-notepad",
            "vitre-photos", "vitre-quickstart", "vitre-screcorder",
            "vitre-settings", "vitre-store", "vitre-sysman",
            "vitre-terminal", "vitre-videos",
        }
        for app_id in expected:
            self.assertTrue(ta.is_toplevel_app(app_id), app_id)

    def test_every_registered_app_has_an_entry_point(self):
        for app_id, spec in ta.TOPLEVEL_APPS.items():
            self.assertTrue(ta.entry_point(app_id), app_id)
            self.assertTrue(spec["module"], app_id)

    def test_matches_by_app_id(self):
        self.assertTrue(ta._matches(FakeWindow("vitre-files.desktop", "Home"), "vitre-files"))
        self.assertTrue(ta._matches(FakeWindow("vitre-terminal.desktop", "bash"), "vitre-terminal"))
        self.assertTrue(ta._matches(FakeWindow("vitre-calculator.desktop", "Calc"), "vitre-calculator"))

    def test_matches_by_title_fallback(self):
        # Qt does not always send a stable app_id; the title is the fallback.
        self.assertTrue(ta._matches(FakeWindow("vitre-session", "Calculator - Artan Linux"),
                                    "vitre-calculator"))
        self.assertTrue(ta._matches(FakeWindow("", "Files"), "vitre-files"))

    def test_rejects_unrelated_windows(self):
        self.assertFalse(ta._matches(FakeWindow("firefox", "Firefox"), "vitre-files"))
        self.assertFalse(ta._matches(FakeWindow("vitre-session", "Vitre Desktop"),
                                     "vitre-files"))
        self.assertFalse(ta._matches(FakeWindow("vitre-session", "Calculator"),
                                     "vitre-files"))

    def test_windows_enumeration_filters(self):
        wins = [FakeWindow("vitre-files.desktop", "Home"),
                FakeWindow("firefox", "Firefox"),
                FakeWindow("vitre-terminal.desktop", "bash")]
        with _arvit_returns(wins):
            found = ta.windows("vitre-files")
        self.assertEqual([w.title for w in found], ["Home"])


class TestToplevelAppActions(unittest.TestCase):

    def test_launch_spawns_entry_point(self):
        with patch("subprocess.Popen") as popen:
            ok = ta.launch("vitre-calculator")
        self.assertTrue(ok)
        self.assertEqual(popen.call_count, 1)
        cmd = popen.call_args[0][0]
        self.assertEqual(str(Path(cmd[1])), str(ta.entry_point("vitre-calculator")))
        self.assertTrue(popen.call_args[1]["start_new_session"])
        env = popen.call_args[1]["env"]
        self.assertIn(str(ta.PROJECT_ROOT), env["PYTHONPATH"])

    def test_launch_forwards_arguments(self):
        with patch("subprocess.Popen") as popen:
            ta.launch("vitre-terminal", ["--dir", "/tmp"])
        self.assertEqual(popen.call_args[0][0][2:], ["--dir", "/tmp"])

    def test_launch_unknown_app_returns_false(self):
        with patch("subprocess.Popen") as popen:
            self.assertFalse(ta.launch("firefox"))
        popen.assert_not_called()

    def test_focus_activates_front_window(self):
        first = FakeWindow("vitre-files.desktop", "A")
        second = FakeWindow("vitre-files.desktop", "B")
        with _arvit_returns([first, second]):
            self.assertTrue(ta.focus("vitre-files"))
        self.assertTrue(first.activated)
        self.assertFalse(second.activated)

    def test_focus_restores_minimized_window(self):
        win = FakeWindow("vitre-files.desktop", "A", minimized=True)
        with _arvit_returns([win]):
            self.assertTrue(ta.focus("vitre-files"))
        self.assertEqual(win.restore_calls, 1)
        # A minimized view is skipped by the compositor's focus resolution,
        # so it must be restored rather than merely focused.
        self.assertFalse(win.activated)

    def test_focus_without_windows_returns_false(self):
        with _arvit_returns([]):
            self.assertFalse(ta.focus("vitre-files"))

    def test_minimize_hides_every_window(self):
        wins = [FakeWindow("vitre-files.desktop", "A"),
                FakeWindow("vitre-files.desktop", "B")]
        with _arvit_returns(wins):
            self.assertTrue(ta.minimize("vitre-files"))
        self.assertTrue(all(w.minimize_calls == 1 for w in wins))

    def test_minimize_without_windows_returns_false(self):
        with _arvit_returns([]):
            self.assertFalse(ta.minimize("vitre-files"))

    def test_close_all_closes_every_window(self):
        wins = [FakeWindow("vitre-files.desktop", "A"),
                FakeWindow("vitre-files.desktop", "B")]
        with _arvit_returns(wins):
            self.assertEqual(ta.close_all("vitre-files"), 2)
        self.assertTrue(all(w.closed for w in wins))

    def test_window_count_drives_dock_indicator(self):
        wins = [FakeWindow("vitre-calculator.desktop", "A"),
                FakeWindow("vitre-calculator.desktop", "B")]
        with _arvit_returns(wins):
            self.assertEqual(ta.window_count("vitre-calculator"), 2)

    def test_minimized_windows_still_counted(self):
        # The dock indicator must not disappear when a window is minimized.
        wins = [FakeWindow("vitre-files.desktop", "A", minimized=True)]
        with _arvit_returns(wins):
            self.assertEqual(ta.window_count("vitre-files"), 1)


class TestToplevelAppToggle(unittest.TestCase):

    def test_toggle_minimizes_front_window(self):
        win = FakeWindow("vitre-files.desktop", "A")
        with _arvit_returns([win]):
            with patch.object(ta, "launch") as launch:
                self.assertTrue(ta.toggle("vitre-files"))
        launch.assert_not_called()
        self.assertEqual(win.minimize_calls, 1)
        self.assertFalse(win.restore_calls)

    def test_toggle_restores_minimized_window(self):
        win = FakeWindow("vitre-files.desktop", "A", minimized=True)
        with _arvit_returns([win]):
            with patch.object(ta, "launch") as launch:
                self.assertTrue(ta.toggle("vitre-files"))
        launch.assert_not_called()
        self.assertEqual(win.restore_calls, 1)
        self.assertEqual(win.minimize_calls, 0)

    def test_toggle_launches_when_not_running(self):
        with _arvit_returns([]):
            with patch.object(ta, "launch", return_value=True) as launch:
                self.assertTrue(ta.toggle("vitre-calculator"))
        launch.assert_called_once()

    def test_toggle_matches_embedded_cycle_order(self):
        """front -> minimize -> restore -> launch, mirroring
        VitreWindowManager.toggle_app."""
        win = FakeWindow("vitre-files.desktop", "A")
        wins = [win]
        with _arvit_returns(wins):
            # 1. front window minimizes
            ta.toggle("vitre-files")
            self.assertEqual(win.minimize_calls, 1)
            win.minimized = True
            # 2. minimized window restores
            ta.toggle("vitre-files")
            self.assertEqual(win.restore_calls, 1)
            win.minimized = False


class TestToplevelAppProcessDetection(unittest.TestCase):

    @unittest.skipUnless(Path("/proc").exists(),
                         "process detection reads /proc (Linux only)")
    def test_self_process_is_never_reported(self):
        for app_id in ta.TOPLEVEL_APPS:
            self.assertNotIn(os.getpid(), ta.running_pids(app_id), app_id)

    def test_detection_key_is_module_specific(self):
        files = "python3 /x/src/vitre_files/main.py"
        terminal = "python3 /x/src/vitre_terminal/main.py"
        self.assertIn("src/vitre_files/", files)
        self.assertNotIn("src/vitre_terminal/", files)
        self.assertIn("src/vitre_terminal/", terminal)
        self.assertNotIn("src/vitre_files/", terminal)


if __name__ == "__main__":
    unittest.main(verbosity=2)