# -*- coding: utf-8 -*-
"""Tests for audio mute toggle behaviour at the service level."""

import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.vitre_shell.services.audio import audio_service


class TestAudioToggleMute(unittest.TestCase):
    def setUp(self):
        self._patches = [
            mock.patch("src.vitre_shell.services.audio.config.set"),
            mock.patch("src.vitre_shell.services.audio.bus.emit"),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in reversed(self._patches):
            p.stop()

    def test_toggle_flips_state_only_when_command_succeeds(self):
        audio_service._wpctl_active = True
        try:
            with mock.patch.object(audio_service, "_apply_command", return_value=True):
                audio_service._muted = False
                audio_service.toggle_mute(show_osd=False)
                self.assertTrue(audio_service.is_muted, "Muted should flip to True on success")

                audio_service.toggle_mute(show_osd=False)
                self.assertFalse(audio_service.is_muted, "Muted should flip back to False on success")
        finally:
            audio_service._wpctl_active = False

    def test_toggle_does_not_flip_state_when_command_fails(self):
        audio_service._wpctl_active = True
        try:
            with mock.patch.object(audio_service, "_apply_command", return_value=False):
                audio_service._muted = False
                audio_service.toggle_mute(show_osd=False)
                self.assertFalse(audio_service.is_muted, "Muted must stay False when command fails")

                audio_service._muted = True
                audio_service.toggle_mute(show_osd=False)
                self.assertTrue(audio_service.is_muted, "Muted must stay True when command fails")
        finally:
            audio_service._wpctl_active = False


if __name__ == "__main__":
    unittest.main()
