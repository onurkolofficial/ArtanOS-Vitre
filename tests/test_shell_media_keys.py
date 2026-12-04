# -*- coding: utf-8 -*-
"""Global media-key dispatch tests (arvit -> vitre-shell.sock).

arvit consumes the XF86 volume/mute/brightness keys before they reach the
focused client and forwards a ``MEDIA:<action>`` line over the shell socket.
These tests pin the shell side mapping onto the existing OSD handlers.
"""

import unittest
from unittest import mock

from src.vitre_shell.main import Desktop
from src.vitre_shell.services.audio import audio_service


class _FakeDesktop:
    """Minimal stand-in exposing only the handlers the dispatcher calls."""

    def __init__(self):
        self.calls = []

    def _on_volumeup(self):
        self.calls.append("volume_up")

    def _on_volumedown(self):
        self.calls.append("volume_down")

    def _on_volumemute(self):
        self.calls.append("volume_mute")

    def _on_monbrightnessup(self):
        self.calls.append("brightness_up")

    def _on_monbrightnessdown(self):
        self.calls.append("brightness_down")


class TestShellMediaKeyIPC(unittest.TestCase):
    def test_compositor_actions_map_to_osd_handlers(self):
        desktop = _FakeDesktop()
        actions = (
            "volume_up",
            "volume_down",
            "volume_mute",
            "brightness_up",
            "brightness_down",
        )

        for action in actions:
            Desktop._handle_media_ipc(desktop, action)

        self.assertEqual(desktop.calls, list(actions))

    def test_mic_mute_toggles_capture_mute(self):
        desktop = _FakeDesktop()

        with mock.patch.object(audio_service, "toggle_input_mute") as toggle:
            Desktop._handle_media_ipc(desktop, "mic_mute")

        toggle.assert_called_once_with()
        self.assertEqual(desktop.calls, [])

    def test_playback_keys_are_not_captured_by_the_shell(self):
        """Play/pause/next/prev stay with the focused media app."""
        desktop = _FakeDesktop()

        for action in ("play_pause", "next_track", "previous_track", "unknown"):
            Desktop._handle_media_ipc(desktop, action)

        self.assertEqual(desktop.calls, [])


if __name__ == "__main__":
    unittest.main()
