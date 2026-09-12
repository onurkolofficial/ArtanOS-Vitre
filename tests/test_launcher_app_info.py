"""
Unit test suite for Launcher App Info context menu and Settings Disable button hiding.
"""

import os
import sys
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import QPoint
import src.vitre_locales as vl
from src.vitre_locales import _
from src.vitre_settings.window import SettingsContentWidget, create_settings_widget
from src.vitre_settings.views.apps_view import AppsView
from src.vitre_shell.widgets import _show_app_launcher_menu
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.theme import Theme


class TestLauncherAppInfo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        vl.set_language("tr")

    def test_translations(self):
        vl.set_language("tr")
        self.assertEqual(_("App Info"), "Uygulama Bilgisi")
        vl.set_language("en")
        self.assertEqual(_("App Info"), "App Info")
        vl.set_language("tr")

    def test_launcher_menu_has_app_info(self):
        vl.set_language("tr")
        sample_app = {
            "id": "vitre-terminal.desktop",
            "name": "Vitre Terminal",
            "exec": "vitre-terminal",
            "icon": "terminal",
            "category_key": "System",
            "is_system": False
        }
        dummy_parent = QWidget()
        dummy_parent.show()

        # Capture the menu created in _show_app_launcher_menu
        # We monkeypatch QVitreMenu.exec to inspect its actions without blocking
        from src.vitre_shell.qvitre import QVitreMenu
        created_menu = None
        orig_exec = QVitreMenu.exec

        def mock_exec(menu_self, *args, **kwargs):
            nonlocal created_menu
            created_menu = menu_self
            return None

        QVitreMenu.exec = mock_exec
        try:
            _show_app_launcher_menu(dummy_parent, sample_app, None, QPoint(100, 100))
        finally:
            QVitreMenu.exec = orig_exec

        self.assertIsNotNone(created_menu)
        action_texts = [act.text().strip() for act in created_menu.actions() if act.text()]
        self.assertIn("Uygulama Bilgisi", action_texts)
        self.assertNotIn("Özellikler", action_texts)
        self.assertNotIn("Properties", action_texts)

    def test_settings_app_detail_disable_button_hidden_for_settings_and_files(self):
        vl.set_language("tr")
        # 1. Open Settings with app_id="vitre-settings"
        widget = SettingsContentWidget(start_tab="home", app_id="vitre-settings")
        widget.resize(1000, 700)
        widget.show()

        self.assertEqual(widget.current_tab, "apps")
        apps_view = widget._get_or_create_view("apps")
        self.assertIsInstance(apps_view, AppsView)
        # Verify detail page is active
        self.assertEqual(apps_view.stack.currentIndex(), 1)
        self.assertIsNotNone(apps_view.current_app)
        clean_id = (apps_view.current_app.get("id") or "").replace(".desktop", "").strip().lower()
        self.assertEqual(clean_id, "vitre-settings")

        # REQUIREMENT 2: Disable button MUST be hidden for Settings
        self.assertFalse(apps_view.btn_toggle_disabled.isVisible(), "Disable button must be hidden for vitre-settings")

        # 2. Switch to vitre-files
        found = apps_view.open_app_by_id("vitre-files")
        self.assertTrue(found)
        self.assertEqual(apps_view.stack.currentIndex(), 1)
        clean_files_id = (apps_view.current_app.get("id") or "").replace(".desktop", "").strip().lower()
        self.assertEqual(clean_files_id, "vitre-files")

        # REQUIREMENT 2: Disable button MUST be hidden for Files
        self.assertFalse(apps_view.btn_toggle_disabled.isVisible(), "Disable button must be hidden for vitre-files")

        # 3. Switch to vitre-terminal (disablable app)
        found_terminal = apps_view.open_app_by_id("vitre-terminal")
        self.assertTrue(found_terminal)
        self.assertEqual(apps_view.stack.currentIndex(), 1)

        # Disable button MUST be visible for non-core apps like terminal
        self.assertTrue(apps_view.btn_toggle_disabled.isVisible(), "Disable button must be visible for vitre-terminal")

        widget.close()
        widget.deleteLater()

    def test_open_settings_app_info_when_already_open(self):
        vl.set_language("tr")
        desktop = QWidget()
        from src.vitre_shell.window_manager.manager import VitreWindowManager
        wm = VitreWindowManager(desktop)
        desktop.window_manager = wm

        from src.vitre_shell.main import Desktop
        desktop.open_settings_app_info = Desktop.open_settings_app_info.__get__(desktop, Desktop)

        # 1. First open Settings on "home" tab
        container = wm.open_app(
            app_id="vitre-settings",
            title="Settings",
            content_factory=lambda: create_settings_widget(start_tab="home")
        )
        content = container.content_widget
        self.assertIsNotNone(content)
        self.assertEqual(content.current_tab, "home")

        # 2. When Settings is ALREADY open, navigate to vitre-terminal
        res_container = desktop.open_settings_app_info("vitre-terminal")
        self.assertEqual(res_container, container)
        self.assertEqual(content.current_tab, "apps")

        apps_view = content._get_or_create_view("apps")
        self.assertEqual(apps_view.stack.currentIndex(), 1)
        self.assertEqual(apps_view.current_app.get("id"), "vitre-terminal")

        # 3. Navigate to vitre-files while still open
        desktop.open_settings_app_info("vitre-files")
        self.assertEqual(apps_view.stack.currentIndex(), 1)
        self.assertEqual(apps_view.current_app.get("id"), "vitre-files")

        desktop.close()
        desktop.deleteLater()


if __name__ == "__main__":
    unittest.main()
