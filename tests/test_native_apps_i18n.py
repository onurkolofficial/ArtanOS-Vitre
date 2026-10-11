#!/usr/bin/env python3
"""
Unit tests for localization and live language switching across:
- Launcher (AppsManager) names and comments/descriptions
- Desktop shortcuts (DesktopShortcutsLayer / DesktopShortcutItem)

Verifies all 9 target native apps:
1. Videolar (vitre-videos)
2. Fotoğraflar (vitre-photos)
3. Sürücü Yöneticisi (vitre-drivers)
4. Mail (vitre-mail)
5. Ekran Kaydedici (vitre-screcorder / vitre-scsaver)
6. Not Defteri (vitre-notepad)
7. Hesap Makinesi (vitre-calculator)
8. Saat (vitre-clock)
9. Kamera (vitre-camera)
plus Disk Yöneticisi (vitre-diskman).
"""

import sys
import shutil
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_shell.i18n import _, set_language, get_current_language
from src.vitre_shell.services.apps_manager import AppsManager
from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer, DesktopShortcutItem
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus


class TestNativeAppsI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="vitre_i18n_test_"))
        set_language("tr")

    def tearDown(self):
        set_language("tr")
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_apps_manager_launcher_translations_tr_and_en(self):
        """Verifies that all 9 native applications have valid localized names and comments in AppsManager."""
        # Test in Turkish
        set_language("tr")
        mgr = AppsManager()
        all_apps = {a["id"]: a for a in mgr.apps}

        target_ids = [
            "vitre-videos",
            "vitre-photos",
            "vitre-drivers",
            "vitre-mail",
            "vitre-screcorder",
            "vitre-notepad",
            "vitre-calculator",
            "vitre-clock",
            "vitre-camera",
            "vitre-diskman",
            "vitre-debinstaller",
            "vitre-quickstart",
        ]

        expected_tr_names = {
            "vitre-videos": "Videolar",
            "vitre-photos": "Fotoğraflar",
            "vitre-drivers": "Sürücü Yöneticisi",
            "vitre-mail": "E-posta",
            "vitre-screcorder": "Ekran Kaydedici",
            "vitre-notepad": "Not Defteri",
            "vitre-calculator": "Hesap Makinesi",
            "vitre-clock": "Saat",
            "vitre-camera": "Kamera",
            "vitre-diskman": "Disk Yöneticisi",
            "vitre-debinstaller": "Paket Yükleyici",
            "vitre-quickstart": "Hızlı Başlangıç",
        }

        for app_id in target_ids:
            self.assertIn(app_id, all_apps, f"App {app_id} missing from AppsManager in TR")
            app = all_apps[app_id]
            self.assertEqual(
                app["name"],
                expected_tr_names[app_id],
                f"App {app_id} name mismatch in TR: got '{app['name']}', expected '{expected_tr_names[app_id]}'",
            )
            comment = app.get("comment", "")
            self.assertTrue(bool(comment), f"App {app_id} has empty comment in TR")
            # Ensure comments are in Turkish (not raw English defaults)
            if app_id == "vitre-videos":
                self.assertIn("izleyin", comment)
            elif app_id == "vitre-photos":
                self.assertIn("görüntüleyin", comment)
            elif app_id == "vitre-mail":
                self.assertIn("E-postaları", comment)
            elif app_id == "vitre-notepad":
                self.assertIn("metin", comment)
            elif app_id == "vitre-clock":
                self.assertIn("saati", comment)
            elif app_id == "vitre-calculator":
                self.assertIn("hesaplamalar", comment)
            elif app_id == "vitre-debinstaller":
                self.assertIn("paket", comment.lower())

        # Test dynamic switch to English
        set_language("en")
        mgr.rescan()
        all_apps_en = {a["id"]: a for a in mgr.apps}

        expected_en_names = {
            "vitre-videos": "Videos",
            "vitre-photos": "Photos",
            "vitre-drivers": "Driver Manager",
            "vitre-mail": "Mail",
            "vitre-screcorder": "Screen Recorder",
            "vitre-notepad": "Notepad",
            "vitre-calculator": "Calculator",
            "vitre-clock": "Clock",
            "vitre-camera": "Camera",
            "vitre-diskman": "Disk Manager",
            "vitre-debinstaller": "Package Installer",
            "vitre-quickstart": "Quickstart",
        }

        for app_id in target_ids:
            self.assertIn(app_id, all_apps_en, f"App {app_id} missing from AppsManager in EN")
            app = all_apps_en[app_id]
            self.assertEqual(
                app["name"],
                expected_en_names[app_id],
                f"App {app_id} name mismatch in EN: got '{app['name']}', expected '{expected_en_names[app_id]}'",
            )
            comment = app.get("comment", "")
            self.assertTrue(bool(comment), f"App {app_id} has empty comment in EN")
            if app_id == "vitre-videos":
                self.assertIn("Watch", comment)
            elif app_id == "vitre-photos":
                self.assertIn("View", comment)
            elif app_id == "vitre-mail":
                self.assertIn("emails", comment)
            elif app_id == "vitre-clock":
                self.assertIn("clock", comment.lower())
            elif app_id == "vitre-calculator":
                self.assertIn("calculations", comment)
            elif app_id == "vitre-debinstaller":
                self.assertIn("package", comment.lower())

    def test_desktop_shortcuts_live_language_switching(self):
        """Verifies that desktop shortcuts for all 9 native applications update their names dynamically on language change."""
        layer = DesktopShortcutsLayer(bridge=None, theme=self.theme, desktop_dir=self.temp_dir)

        # Create .desktop files on Desktop for all native applications
        target_apps = [
            ("vitre-videos.desktop", "vitre-videos", "Videos"),
            ("vitre-photos.desktop", "vitre-photos", "Photos"),
            ("vitre-drivers.desktop", "vitre-drivers", "Driver Manager"),
            ("vitre-mail.desktop", "vitre-mail", "Mail"),
            ("vitre-screcorder.desktop", "vitre-screcorder", "Screen Recorder"),
            ("vitre-notepad.desktop", "vitre-notepad", "Notepad"),
            ("vitre-calculator.desktop", "vitre-calculator", "Calculator"),
            ("vitre-clock.desktop", "vitre-clock", "Clock"),
            ("vitre-camera.desktop", "vitre-camera", "Camera"),
            ("vitre-diskman.desktop", "vitre-diskman", "Disk Manager"),
            ("vitre-debinstaller.desktop", "vitre-debinstaller", "Package Installer"),
            ("vitre-quickstart.desktop", "vitre-quickstart", "Quickstart"),
        ]

        # Initially set system language to Turkish
        set_language("tr")

        # Copy from config/xdg or write standard entries
        for fname, app_id, en_name in target_apps:
            fpath = self.temp_dir / fname
            src_xdg = PROJECT_ROOT / "config" / "xdg" / fname
            if src_xdg.is_file():
                shutil.copy(src_xdg, fpath)
            else:
                fpath.write_text(
                    f"[Desktop Entry]\nType=Application\nName={en_name}\nExec={app_id}\nIcon={app_id}\n",
                    encoding="utf-8"
                )

        layer.load_desktop_items()

        # Check button names in Turkish
        btn_map = {b.file_path.name: b for b in layer.buttons if b.file_path}
        self.assertEqual(btn_map["vitre-videos.desktop"].text(), "Videolar")
        self.assertEqual(btn_map["vitre-photos.desktop"].text(), "Fotoğraflar")
        self.assertEqual(btn_map["vitre-drivers.desktop"].text(), "Sürücü Yöneticisi")
        self.assertEqual(btn_map["vitre-mail.desktop"].text(), "E-posta")
        self.assertEqual(btn_map["vitre-screcorder.desktop"].text(), "Ekran Kaydedici")
        self.assertEqual(btn_map["vitre-notepad.desktop"].text(), "Not Defteri")
        self.assertEqual(btn_map["vitre-calculator.desktop"].text(), "Hesap Makinesi")
        self.assertEqual(btn_map["vitre-clock.desktop"].text(), "Saat")
        self.assertEqual(btn_map["vitre-camera.desktop"].text(), "Kamera")
        self.assertEqual(btn_map["vitre-diskman.desktop"].text(), "Disk Yöneticisi")
        self.assertEqual(btn_map["vitre-debinstaller.desktop"].text(), "Paket Yükleyici")
        self.assertEqual(btn_map["vitre-quickstart.desktop"].text(), "Hızlı Başlangıç")

        # Switch language to English live via set_language / bus
        set_language("en")

        self.assertEqual(btn_map["vitre-videos.desktop"].text(), "Videos")
        self.assertEqual(btn_map["vitre-photos.desktop"].text(), "Photos")
        self.assertEqual(btn_map["vitre-drivers.desktop"].text(), "Driver Manager")
        self.assertEqual(btn_map["vitre-mail.desktop"].text(), "Mail")
        self.assertEqual(btn_map["vitre-screcorder.desktop"].text(), "Screen Recorder")
        self.assertEqual(btn_map["vitre-notepad.desktop"].text(), "Notepad")
        self.assertEqual(btn_map["vitre-calculator.desktop"].text(), "Calculator")
        self.assertEqual(btn_map["vitre-clock.desktop"].text(), "Clock")
        self.assertEqual(btn_map["vitre-camera.desktop"].text(), "Camera")
        self.assertEqual(btn_map["vitre-diskman.desktop"].text(), "Disk Manager")
        self.assertEqual(btn_map["vitre-debinstaller.desktop"].text(), "Package Installer")
        self.assertEqual(btn_map["vitre-quickstart.desktop"].text(), "Quickstart")

        # Switch back to Turkish live
        set_language("tr")

        self.assertEqual(btn_map["vitre-videos.desktop"].text(), "Videolar")
        self.assertEqual(btn_map["vitre-photos.desktop"].text(), "Fotoğraflar")
        self.assertEqual(btn_map["vitre-drivers.desktop"].text(), "Sürücü Yöneticisi")
        self.assertEqual(btn_map["vitre-mail.desktop"].text(), "E-posta")
        self.assertEqual(btn_map["vitre-screcorder.desktop"].text(), "Ekran Kaydedici")
        self.assertEqual(btn_map["vitre-notepad.desktop"].text(), "Not Defteri")
        self.assertEqual(btn_map["vitre-calculator.desktop"].text(), "Hesap Makinesi")
        self.assertEqual(btn_map["vitre-clock.desktop"].text(), "Saat")
        self.assertEqual(btn_map["vitre-camera.desktop"].text(), "Kamera")
        self.assertEqual(btn_map["vitre-diskman.desktop"].text(), "Disk Yöneticisi")
        self.assertEqual(btn_map["vitre-debinstaller.desktop"].text(), "Paket Yükleyici")
        self.assertEqual(btn_map["vitre-quickstart.desktop"].text(), "Hızlı Başlangıç")

    def test_dragged_shortcuts_dynamic_language_switching(self):
        """Verifies that shortcuts added via add_shortcut_at (drag-and-drop) also update dynamically on language change."""
        layer = DesktopShortcutsLayer(bridge=None, theme=self.theme, desktop_dir=self.temp_dir)

        # Drag Calculator when system is in Turkish
        set_language("tr")
        app_info = {
            "id": "vitre-calculator",
            "name": "Hesap Makinesi",
            "exec": "vitre-calculator",
            "icon": "calculator",
        }
        from PySide6.QtCore import QPoint
        layer.add_shortcut_at(app_info, QPoint(100, 100))

        # Check button was created with Turkish name
        calc_btn = next((b for b in layer.buttons if b.file_path and "calculator" in b.file_path.name), None)
        self.assertIsNotNone(calc_btn, "Calculator button not created")
        self.assertEqual(calc_btn.text(), "Hesap Makinesi")

        # Change language to English
        set_language("en")
        self.assertEqual(calc_btn.text(), "Calculator")

        # Change language to German
        set_language("de")
        self.assertEqual(calc_btn.text(), "Rechner")

        # Change back to Turkish
        set_language("tr")
        self.assertEqual(calc_btn.text(), "Hesap Makinesi")


if __name__ == "__main__":
    unittest.main()
