# -*- coding: utf-8 -*-
"""Regression tests for removed demo data and responsive Settings layouts."""

import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from src.vitre_settings import SettingsWindow, TAB_STORAGE
from src.vitre_settings.views.storage_view import StorageView, get_available_drives
from src.vitre_settings.views.display_view import DisplayView


class TestSettingsNoDemoData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_storage_view_fits_narrow_window_without_horizontal_scroll(self):
        window = SettingsWindow(start_tab=TAB_STORAGE)
        window.resize(880, 560)
        window.show()
        self.app.processEvents()

        storage = window.findChild(StorageView)
        self.assertIsNotNone(storage)
        scroll = window.content_widget._scroll_containers["storage"]
        self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)

        window.close()
        window.deleteLater()
        self.app.processEvents()

    def test_storage_does_not_invent_fake_drive_on_failure(self):
        from src.vitre_settings.views import storage_view

        with patch.object(storage_view.shutil, "disk_usage", side_effect=OSError("unavailable")):
            drives = get_available_drives()

        self.assertEqual(drives, [])

    def test_display_refresh_rates_are_not_hardcoded(self):
        screen = QGuiApplication.primaryScreen()
        with patch(
            "src.vitre_settings.views.display_view._query_wlr_output_state",
            return_value={},
        ):
            view = DisplayView()

        display = view.displays[0]
        current = round(screen.refreshRate(), 2) if screen else 0
        expected = [f"{current:g} Hz"] if current > 0 else []
        self.assertEqual(display["availableRefreshRates"], expected)
        self.assertNotIn("165 Hz", display["availableRefreshRates"])
        self.assertEqual(display["availableResolutions"][0], f"{display['resolution']} (Current)")

    def test_display_header_has_no_bracket_prefix(self):
        with patch(
            "src.vitre_settings.views.display_view._query_wlr_output_state",
            return_value={},
        ):
            view = DisplayView()
        self.assertNotIn("[", view.sec_selected.text())
        self.assertNotIn("]", view.sec_selected.text())


class TestSystemInfoNoDemoFallbacks(unittest.TestCase):
    def test_missing_hardware_data_is_unknown_not_fake(self):
        from src.vitre_shell.services import system_info

        with patch.object(system_info.os.path, "exists", return_value=False), \
                patch.object(system_info.shutil, "which", return_value=None), \
                patch.object(system_info.platform, "processor", return_value=""), \
                patch.object(system_info.platform, "machine", return_value=""), \
                patch.object(system_info.platform, "system", return_value=""), \
                patch.object(system_info.platform, "release", return_value=""), \
                patch.object(system_info.platform, "node", return_value=""), \
                patch.object(system_info.shutil, "disk_usage", side_effect=OSError):
            service = system_info.SystemInfoService()
            stats = service.get_stats()

        self.assertEqual(stats["cpu_model"], "Unknown")
        self.assertEqual(stats["gpu_name"], "Unknown")
        self.assertEqual(stats["packages"], "Unknown")
        self.assertEqual(stats["hostname"], "Unknown")
        self.assertEqual(stats["kernel"], "Unknown")


if __name__ == "__main__":
    unittest.main()
