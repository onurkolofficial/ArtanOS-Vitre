"""
Unit tests for PanelsView (Hızlı Ayarlar & Bildirimler) and QuickSettingsFlyout i18n and reactivity.
"""

import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

# Ensure QApplication instance exists
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.i18n import set_language, get_language, _
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.panels_view import PanelsView
from src.vitre_shell.widgets import QuickSettingsFlyout
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus


class DummyBridge:
    def toggle_wifi(self): pass
    def toggle_bluetooth(self): pass
    def toggle_mute(self, show_osd=False): pass
    def set_volume(self, val): pass
    def set_brightness(self, val): pass
    def set_battery_profile(self, p): pass
    def launch_app(self, app): pass
    def toggle_airplane_mode(self, enabled=None): pass


class DummyTheme:
    mode = "dark"
    text = "#ffffff"
    text_secondary = "#94a3b8"
    text_muted = "#64748b"
    accent = "#38bdf8"
    accent_light = "#7dd3fc"
    radius_lg = 12


class TestPanelsAndQuickSettingsI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orig_lang = get_language()

    @classmethod
    def tearDownClass(cls):
        set_language(cls.orig_lang)

    def setUp(self):
        self.orig_notif_full = config.get("notifications.fullscreen", False)
        self.orig_all_events = config.get("notifications.allEvents", False)
        self.orig_qs_full = config.get("quickSettings.fullscreen", False)
        self.orig_cols = config.get("quickSettings.columns", 2)

    def tearDown(self):
        config.set("notifications.fullscreen", self.orig_notif_full)
        config.set("notifications.allEvents", self.orig_all_events)
        config.set("quickSettings.fullscreen", self.orig_qs_full)
        config.set("quickSettings.columns", self.orig_cols)
        set_language(self.orig_lang)
        app.processEvents()

    def test_parity_of_all_panel_keys_across_all_30_languages(self):
        """Verify that all PanelsView & QuickSettingsFlyout keys exist and are non-empty in all 30 languages."""
        required_keys = [
            "Quick Settings & Notifications",
            "Quick access toggles, control center layout and notification panel settings",
            "Notification Center",
            "Fullscreen Panel",
            "Enable all event notifications",
            "Shows notifications on desktop, file operations, theme, panel, wallpaper, network and system setting changes",
            "Quick Settings Panel",
            "Makes notification center height fullscreen, fits content when off",
            "Makes quick settings panel height fullscreen, fits content when off",
            "Button Column Count",
            "Number of buttons displayed per row in quick settings grid",
            "On",
            "Dark",
            "Mute",
            "Unmute",
            "On (2 Devices)",
        ]

        for lang in sorted(CATALOG.keys()):
            self.assertIn(lang, CATALOG, f"Language {lang} missing from CATALOG")
            cat = CATALOG[lang]
            for key in required_keys:
                self.assertIn(key, cat, f"Key '{key}' missing from {lang} catalog")
                val = cat[key]
                self.assertTrue(val and len(val.strip()) > 0, f"Empty translation for '{key}' in {lang}")

    def test_panels_view_ui_creation_and_retranslation(self):
        """Test PanelsView widget initialization and in-place retranslation in TR, EN, and NO."""
        view = PanelsView()
        self.assertIsNotNone(view)

        # 1. Turkish
        set_language("tr")
        view.retranslate_ui()

        self.assertEqual(view.title_lbl.text(), "Hızlı Ayarlar ve Bildirimler")
        self.assertEqual(view.sub_lbl.text(), "Hızlı erişim anahtarları, denetim merkezi düzeni ve bildirim paneli ayarları")
        self.assertEqual(view.sec_notif.text(), "Bildirim Merkezi")
        self.assertEqual(view.row_nf.title_lbl.text(), "Tam Ekran Panel")
        self.assertEqual(view.row_nf.desc_lbl.text(), "Bildirim merkezi yüksekliğini tam ekran yapar, kapalıyken içerik kadar olur")
        self.assertEqual(view.row_ae.title_lbl.text(), "Bütün olay bildirimlerini etkinleştir")
        self.assertEqual(view.sec_qs.text(), "Hızlı Ayarlar Paneli")
        self.assertEqual(view.row_qf.title_lbl.text(), "Tam Ekran Panel")
        self.assertEqual(view.row_qf.desc_lbl.text(), "Hızlı ayarlar panel yüksekliğini tam ekran yapar, kapalıyken içerik kadar olur")
        self.assertEqual(view.row_cols.title_lbl.text(), "Buton Sütun Sayısı")
        self.assertEqual(view.row_cols.desc_lbl.text(), "Hızlı ayarlar ızgarasında bir satırda kaç buton gösterileceği")

        # 2. English
        set_language("en")
        view.retranslate_ui()

        self.assertEqual(view.title_lbl.text(), "Quick Settings & Notifications")
        self.assertEqual(view.sub_lbl.text(), "Quick access toggles, control center layout and notification panel settings")
        self.assertEqual(view.sec_notif.text(), "Notification Center")
        self.assertEqual(view.row_nf.title_lbl.text(), "Fullscreen Panel")
        self.assertEqual(view.row_nf.desc_lbl.text(), "Makes notification center height fullscreen, fits content when off")
        self.assertEqual(view.row_ae.title_lbl.text(), "Enable all event notifications")
        self.assertEqual(view.sec_qs.text(), "Quick Settings Panel")
        self.assertEqual(view.row_qf.title_lbl.text(), "Fullscreen Panel")
        self.assertEqual(view.row_qf.desc_lbl.text(), "Makes quick settings panel height fullscreen, fits content when off")
        self.assertEqual(view.row_cols.title_lbl.text(), "Button Column Count")
        self.assertEqual(view.row_cols.desc_lbl.text(), "Number of buttons displayed per row in quick settings grid")

        # 3. Norwegian
        set_language("no")
        view.retranslate_ui()

        self.assertEqual(view.title_lbl.text(), "Hurtiginnstillinger og varsler")
        self.assertEqual(view.sub_lbl.text(), "Hurtigtaster, kontrollsenteroppsett og varselpanelinnstillinger")
        self.assertEqual(view.sec_notif.text(), "Varslingssenter")
        self.assertEqual(view.sec_qs.text(), "Hurtiginnstillingspanel")
        self.assertEqual(view.row_cols.title_lbl.text(), "Antall knappekolonner")

    def test_panels_view_actions_and_config(self):
        """Test that user toggles and column choices in PanelsView correctly update config."""
        view = PanelsView()

        # Toggle notification fullscreen
        view.sw_notif_full.setChecked(True)
        self.assertTrue(config.get("notifications.fullscreen"))
        view.sw_notif_full.setChecked(False)
        self.assertFalse(config.get("notifications.fullscreen"))

        # Toggle all events
        view.sw_all_events.setChecked(True)
        self.assertTrue(config.get("notifications.allEvents"))
        view.sw_all_events.setChecked(False)
        self.assertFalse(config.get("notifications.allEvents"))

        # Toggle quick settings fullscreen
        view.sw_qs_full.setChecked(True)
        self.assertTrue(config.get("quickSettings.fullscreen"))
        view.sw_qs_full.setChecked(False)
        self.assertFalse(config.get("quickSettings.fullscreen"))

        # Columns
        view.btn_cols.set_selected("3")
        self.assertEqual(config.get("quickSettings.columns"), 3)
        view.btn_cols.set_selected("1")
        self.assertEqual(config.get("quickSettings.columns"), 1)

    def test_quick_settings_flyout_retranslate(self):
        """Test QuickSettingsFlyout live retranslation of tile titles and statuses."""
        flyout = QuickSettingsFlyout(DummyBridge(), DummyTheme())
        self.assertIsNotNone(flyout)

        # Turkish
        set_language("tr")
        flyout.retranslate_ui()
        self.assertEqual(flyout.tile_wifi.title_lbl.text(), "Wi-Fi")
        self.assertEqual(flyout.tile_bt.title_lbl.text(), "Bluetooth")
        self.assertEqual(flyout.tile_airplane.title_lbl.text(), "Uçak Modu")
        self.assertEqual(flyout.tile_night.title_lbl.text(), "Gece Işığı")
        self.assertEqual(flyout.tile_power.title_lbl.text(), "Tasarruf")
        self.assertEqual(flyout.tile_dark.title_lbl.text(), "Karanlık Mod")
        self.assertEqual(flyout.tile_hotspot.title_lbl.text(), "Erişim Noktası")
        self.assertEqual(flyout.tile_mirror.title_lbl.text(), "Ekran Yansıtma")
        self.assertEqual(flyout.tile_rec.title_lbl.text(), "Ekran Kaydı")
        self.assertEqual(flyout.tile_shot.title_lbl.text(), "Ekran Alıntısı")
        self.assertEqual(flyout.tile_shot.sub_lbl.text(), "Yakalama")

        # English
        set_language("en")
        flyout.retranslate_ui()
        self.assertEqual(flyout.tile_wifi.title_lbl.text(), "Wi-Fi")
        self.assertEqual(flyout.tile_bt.title_lbl.text(), "Bluetooth")
        self.assertEqual(flyout.tile_airplane.title_lbl.text(), "Airplane Mode")
        self.assertEqual(flyout.tile_night.title_lbl.text(), "Night Light")
        self.assertEqual(flyout.tile_power.title_lbl.text(), "Power Saver")
        self.assertEqual(flyout.tile_dark.title_lbl.text(), "Dark Mode")
        self.assertEqual(flyout.tile_hotspot.title_lbl.text(), "Hotspot")
        self.assertEqual(flyout.tile_mirror.title_lbl.text(), "Screen Mirroring")
        self.assertEqual(flyout.tile_rec.title_lbl.text(), "Screen Recording")
        self.assertEqual(flyout.tile_shot.title_lbl.text(), "Screenshot")
        self.assertEqual(flyout.tile_shot.sub_lbl.text(), "Capture")

        # Norwegian
        set_language("no")
        flyout.retranslate_ui()
        self.assertEqual(flyout.tile_wifi.title_lbl.text(), "Wi-Fi")
        self.assertEqual(flyout.tile_bt.title_lbl.text(), "Bluetooth")
        self.assertEqual(flyout.tile_airplane.title_lbl.text(), "Flymodus")
        self.assertEqual(flyout.tile_night.title_lbl.text(), "Nattlys")
        self.assertEqual(flyout.tile_power.title_lbl.text(), "Strømsparing")
        self.assertEqual(flyout.tile_dark.title_lbl.text(), "Mørk modus")
        self.assertEqual(flyout.tile_hotspot.title_lbl.text(), "Hotspot")
        self.assertEqual(flyout.tile_mirror.title_lbl.text(), "Skjermspeiling")
        self.assertEqual(flyout.tile_rec.title_lbl.text(), "Skjermopptak")
        self.assertEqual(flyout.tile_shot.title_lbl.text(), "Skjermbilde")


if __name__ == "__main__":
    unittest.main()
