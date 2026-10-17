#!/usr/bin/env python3
"""
Unit tests for animated launch spinner integration on top-level and system app launches.
"""

import os
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
_app = QApplication.instance() or QApplication([])

from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_shell.services import toplevel_apps as ta
from src.vitre_shell.core.event_bus import bus


class FakeWindow:
    def __init__(self, win_id="0x100", app_id="vitre-calculator", title="Calculator"):
        self.win_id = win_id
        self.app_id = app_id
        self.title = title
        self.minimized = False

    def windowTitle(self):
        return self.title


class TestToplevelLaunchSpinner(unittest.TestCase):

    def setUp(self):
        cursor_service.stop_app_launch_animation()

    def tearDown(self):
        cursor_service.stop_app_launch_animation()

    def test_cursor_service_animation_lifecycle(self):
        """Verify starting and stopping cursor launch animation sets override cursor."""
        self.assertFalse(cursor_service.is_animating)
        cursor_service.start_app_launch_animation(duration_ms=4000, app_name="vitre-calculator")
        self.assertTrue(cursor_service.is_animating)
        self.assertEqual(cursor_service._app_name, "vitre-calculator")
        self.assertIsNotNone(QApplication.overrideCursor())

        cursor_service.stop_app_launch_animation()
        self.assertFalse(cursor_service.is_animating)
        self.assertIsNone(QApplication.overrideCursor())

    def test_cursor_service_thread_safe_start_stop(self):
        """Calling stop_app_launch_animation from worker thread cleanly updates state."""
        import threading
        cursor_service.start_app_launch_animation(duration_ms=4000, app_name="test-worker")
        self.assertTrue(cursor_service.is_animating)

        def worker():
            cursor_service.stop_app_launch_animation()

        t = threading.Thread(target=worker)
        t.start()
        t.join(timeout=2.0)

        # Allow Qt event loop to dispatch queued signal
        QApplication.processEvents()
        self.assertFalse(cursor_service.is_animating)

    def test_toplevel_launch_triggers_spinner(self):
        """ta.launch must initiate cursor launch animation with app_id."""
        with patch.object(cursor_service, "start_app_launch_animation") as mock_start:
            with patch("subprocess.Popen") as popen:
                ok = ta.launch("vitre-terminal")
                self.assertTrue(ok)
                mock_start.assert_called_once()
                args, kwargs = mock_start.call_args
                self.assertEqual(kwargs.get("app_name") or args[1] if len(args) > 1 else kwargs.get("app_name"), "vitre-terminal")

    def test_bind_when_mapped_stops_animation_on_window(self):
        """When the window appears, _bind_when_mapped emits events and stops animation."""
        cursor_service.start_app_launch_animation(duration_ms=5000, app_name="vitre-files")
        self.assertTrue(cursor_service.is_animating)

        proc = MagicMock()
        proc.poll.return_value = None

        new_win = FakeWindow("0x200", "vitre-files", "Files")
        events_received = []

        def on_window_opened(data):
            events_received.append(("window_opened", data))

        def on_mapped(data):
            events_received.append(("toplevel_window_mapped", data))

        bus.subscribe("window_opened", on_window_opened)
        bus.subscribe("toplevel_window_mapped", on_mapped)

        try:
            with patch.object(ta, "_safe_windows", side_effect=[[], [new_win]]):
                with patch.object(ta, "_bind_token", return_value=True):
                    ta._bind_when_mapped("token-xyz", "vitre-files", proc, timeout=2.0)
                    # Wait for daemon thread to detect window
                    time.sleep(0.4)
                    QApplication.processEvents()

            self.assertFalse(cursor_service.is_animating)
            self.assertTrue(any(ev[0] == "toplevel_window_mapped" for ev in events_received))
        finally:
            bus.unsubscribe("window_opened", on_window_opened)
            bus.unsubscribe("toplevel_window_mapped", on_mapped)

    def test_bind_when_mapped_stops_animation_on_process_crash(self):
        """If process terminates prematurely, animation must stop immediately."""
        cursor_service.start_app_launch_animation(duration_ms=5000, app_name="vitre-files")
        self.assertTrue(cursor_service.is_animating)

        proc = MagicMock()
        proc.poll.return_value = 1  # Exited with error

        with patch.object(ta, "_safe_windows", return_value=[]):
            ta._bind_when_mapped("token-xyz", "vitre-files", proc, timeout=2.0)
            time.sleep(0.3)
            QApplication.processEvents()

        self.assertFalse(cursor_service.is_animating)


if __name__ == "__main__":
    unittest.main(verbosity=2)
