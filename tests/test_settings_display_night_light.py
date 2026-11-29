# -*- coding: utf-8 -*-
"""Regression tests for the Night Light controls in Vitre Settings > Display."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.vitre_settings.views import display_view
from src.vitre_settings.views.display_view import DisplayView
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.services import brightness, theme_sync


class TestDisplayNightLight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.view = DisplayView()
        self.view.resize(900, 1200)
        self.view.show()
        self.app.processEvents()

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()
        self.app.processEvents()

    def _emit(self, enabled: bool, temperature: int):
        bus.emit(
            "night_light_changed",
            {"enabled": enabled, "temperature": temperature},
        )
        self.app.processEvents()

    def test_toggle_off_hides_temperature_row_and_collapses_card(self):
        """Turning Night Light off must hide the color temperature row."""
        self._emit(True, 5000)
        height_on = self.view.card_color.height()
        self.assertTrue(self.view.row_temp.isVisible())

        self._emit(False, 5000)
        self.assertFalse(self.view.sw_night.isChecked())
        self.assertFalse(self.view.row_temp.isVisible())
        self.assertLess(self.view.card_color.height(), height_on)

    def test_local_switch_toggle_updates_row_visibility(self):
        """The switch itself must show/hide the temperature row immediately."""
        with patch.object(display_view.brightness_service, "set_night_light"):
            self.view.sw_night.setChecked(True)
            self.app.processEvents()
            self.assertTrue(self.view.row_temp.isVisible())

            self.view.sw_night.setChecked(False)
            self.app.processEvents()
            self.assertFalse(self.view.row_temp.isVisible())

    def test_external_event_syncs_switch_temperature_and_row(self):
        """Quick Settings changes must be reflected while Display settings is open."""
        self._emit(True, 5000)
        self.assertTrue(self.view.sw_night.isChecked())
        self.assertTrue(self.view.row_temp.isVisible())
        self.assertEqual(self.view.temp_badge.text(), "5000K")
        self.assertEqual(self.view.night_light_temp, 50)

        self._emit(False, 5000)
        self.assertFalse(self.view.sw_night.isChecked())
        self.assertFalse(self.view.row_temp.isVisible())

    def test_switch_sends_immediate_ipc_to_shell(self):
        """Turning the switch off must not wait for the shell's config poll."""
        expected_temp = self.view.night_light_temp * 50 + 2500
        with patch.object(display_view.brightness_service, "set_night_light"), \
                patch("src.vitre_shell.services.theme_sync.request_shell_night_light") as request:
            self.view.sw_night.setChecked(True)
            self.app.processEvents()
            request.assert_called_with(True, expected_temp)

            request.reset_mock()
            self.view.sw_night.setChecked(False)
            self.app.processEvents()
            request.assert_called_with(False, expected_temp)


class TestNightLightService(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def _service(self):
        with patch.object(brightness.config, "subscribe"):
            return brightness.BrightnessService()

    def test_persist_false_does_not_write_config(self):
        """The shell IPC path must not rewrite config written by Settings."""
        svc = self._service()
        with patch.object(brightness.config, "set") as config_set, \
                patch.object(brightness.bus, "emit") as emit, \
                patch.object(svc, "_sync_night_light_process") as sync:
            svc.apply_night_light(False, 4000, persist=False)

        config_set.assert_not_called()
        sync.assert_called_once()
        emit.assert_called_once()
        self.assertFalse(svc.night_light_enabled)

    def test_external_disable_stops_gamma_helper(self):
        """A config change from another process must stop the gamma helper."""
        svc = self._service()
        svc._night_light_enabled = True
        with patch.object(brightness.bus, "emit"), \
                patch.object(svc, "_sync_night_light_process") as sync:
            svc._on_config_changed("display.nightLight", False)

        self.assertFalse(svc.night_light_enabled)
        sync.assert_called_once()

    def test_shell_ipc_command_format(self):
        with patch.object(theme_sync, "_send_shell_ipc", return_value=True) as send:
            self.assertTrue(theme_sync.request_shell_night_light(False, 4200))
        send.assert_called_once_with("NIGHTLIGHT:0:4200")


if __name__ == "__main__":
    unittest.main()
