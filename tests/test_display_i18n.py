"""
Unit tests for Display and Notifications View localization (i18n).
Verifies:
1. 30-language catalog key parity (all 574 keys identical across languages).
2. Bugfix verification for Quick Settings / Notifications in Norwegian and Turkish:
   - "Fullscreen Panel" -> "Fullskjermpanel" (NO) / "Tam Ekran Panel" (TR)
   - "Enable all event notifications" -> "Aktiver alle hendelsesvarsler" (NO)
   - "Shows notifications on desktop..." -> translated natively without Turkish placeholders.
3. Display & Resolution translations:
   - "Multi-Monitor Arrangement", "Display Management Mode", "Selected Display Settings", "PRIMARY", etc.
4. DisplayView live retranslation and non-destructive theme updating.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication

from src.vitre_locales import _, set_language, get_language
from src.vitre_locales.catalogs import CATALOG

# Ensure QApplication exists for widget testing
_app = QApplication.instance()
if _app is None:
    _app = QApplication(sys.argv)


class TestDisplayAndNotificationsI18n(unittest.TestCase):
    def setUp(self):
        self.initial_lang = get_language()

    def tearDown(self):
        set_language(self.initial_lang)

    def test_catalog_key_parity_across_all_languages(self):
        """All 30 languages must contain identical key sets (623 keys)."""
        en_keys = set(CATALOG["en"].keys())
        self.assertGreaterEqual(len(en_keys), 623, f"Expected at least 623 keys in 'en', got {len(en_keys)}")

        for lang_code, catalog in CATALOG.items():
            diff = en_keys.symmetric_difference(set(catalog.keys()))
            self.assertEqual(
                diff,
                set(),
                f"Catalog key discrepancy for language '{lang_code}': {diff}"
            )

    def test_quick_settings_and_notification_fixes(self):
        """Ensure 'Fullscreen Panel' and 'Enable all event notifications' have proper native translations."""
        # Norwegian checks
        set_language("no")
        self.assertEqual(_("Fullscreen Panel"), "Fullskjermpanel")
        self.assertEqual(_("Enable all event notifications"), "Aktiver alle hendelsesvarsler")
        self.assertTrue(
            _("Shows notifications on desktop, file operations, theme, panel, wallpaper, network and system setting changes").startswith("Viser varsler")
        )

        # Turkish checks
        set_language("tr")
        self.assertEqual(_("Fullscreen Panel"), "Tam Ekran Panel")
        self.assertEqual(_("Enable all event notifications"), "Bütün olay bildirimlerini etkinleştir")
        self.assertTrue(
            _("Shows notifications on desktop, file operations, theme, panel, wallpaper, network and system setting changes").startswith("Masaüstü")
        )

        # English checks
        set_language("en")
        self.assertEqual(_("Fullscreen Panel"), "Fullscreen Panel")
        self.assertEqual(_("Enable all event notifications"), "Enable all event notifications")

    def test_display_translations_in_multiple_languages(self):
        """Verify display-specific terms in Turkish, English, and Norwegian."""
        # Turkish
        set_language("tr")
        self.assertEqual(_("Display & Resolution"), "Ekran ve Çözünürlük")
        self.assertEqual(_("Display resolution, refresh rate, scaling and multi-monitor layout"), "Ekran çözünürlüğü, yenileme hızı, ölçekleme ve çoklu monitör yerleşimi")
        self.assertEqual(_("Detect"), "Algıla")
        self.assertEqual(_("Multi-Monitor Arrangement"), "Monitör Düzeni ve Yerleşimi")
        self.assertEqual(_("Multi-Display Mode"), "Çoklu Ekran Modu")
        self.assertEqual(_("Display Management Mode"), "Ekranları Yönetme Biçimi")
        self.assertEqual(_("Selected Display Settings"), "Seçili Monitör Ayarları")
        self.assertEqual(_("PRIMARY"), "ANA EKRAN")
        self.assertEqual(_("Brightness & Color Settings"), "Parlaklık ve Renk Ayarları")
        self.assertEqual(_("Monitor Brightness"), "Monitör Parlaklığı")
        self.assertEqual(_("Night Light (Blue Light Filter)"), "Gece Işığı (Mavi Işık Filtresi)")
        self.assertEqual(_("Color Temperature"), "Renk Sıcaklığı")
        self.assertEqual(_("HDR"), "HDR (Yüksek Dinamik Aralık)")
        self.assertEqual(_("Hardware Information & Wayland Arvit"), "Donanım Bilgileri ve Wayland Arvit")
        self.assertEqual(_("Supported (Active)"), "Destekleniyor (Aktif)")

        # Norwegian
        set_language("no")
        self.assertEqual(_("Display & Resolution"), "Skjerm og oppløsning")
        self.assertEqual(_("Display resolution, refresh rate, scaling and multi-monitor layout"), "Skjermoppløsning, oppdateringsfrekvens, skalering og oppsett for flere skjermer")
        self.assertEqual(_("Detect"), "Oppdag")
        self.assertEqual(_("Multi-Monitor Arrangement"), "Fler-skjermoppsett")
        self.assertEqual(_("Multi-Display Mode"), "Fler-skjermmodus")
        self.assertEqual(_("Display Management Mode"), "Skjermbehandlingsmodus")
        self.assertEqual(_("Selected Display Settings"), "Innstillinger for valgt skjerm")
        self.assertEqual(_("PRIMARY"), "HOVEDSKJERM")
        self.assertEqual(_("Brightness & Color Settings"), "Lysstyrke- og fargeinnstillinger")
        self.assertEqual(_("Monitor Brightness"), "Skjermlysstyrke")
        self.assertEqual(_("Night Light (Blue Light Filter)"), "Nattlys (Blålysfilter)")
        self.assertEqual(_("Hardware Information & Wayland Arvit"), "Maskinvareinformasjon og Wayland Arvit")
        self.assertEqual(_("Supported (Active)"), "Støttes (Aktiv)")

        # English
        set_language("en")
        self.assertEqual(_("Display & Resolution"), "Display & Resolution")
        self.assertEqual(_("Detect"), "Detect")
        self.assertEqual(_("PRIMARY"), "PRIMARY")
        self.assertEqual(_("Monitor Brightness"), "Monitor Brightness")

    def test_display_view_retranslation_and_theme(self):
        """Verify DisplayView widget dynamically retranslates and updates theme."""
        from src.vitre_settings.views.display_view import DisplayView

        set_language("tr")
        view = DisplayView()

        # Check Turkish initial texts
        self.assertEqual(view.title_lbl.text(), "Ekran ve Çözünürlük")
        self.assertEqual(view.sub_lbl.text(), "Ekran çözünürlüğü, yenileme hızı, ölçekleme ve çoklu monitör yerleşimi")
        self.assertIn("Algıla", view.btn_detect.text())
        self.assertEqual(view.sec_canvas.text(), "Monitör Düzeni ve Yerleşimi")
        self.assertEqual(view.sec_mode.text(), "Çoklu Ekran Modu")
        self.assertTrue(view.sec_selected.text().startswith("Seçili Monitör Ayarları"))
        self.assertEqual(view.row_bright.title_lbl.text(), "Monitör Parlaklığı")
        self.assertEqual(view.row_night.title_lbl.text(), "Gece Işığı (Mavi Işık Filtresi)")
        self.assertEqual(view.sec_hw.text(), "Donanım Bilgileri ve Wayland Arvit")

        # Switch to Norwegian
        set_language("no")
        view.retranslate_ui("no")

        self.assertEqual(view.title_lbl.text(), "Skjerm og oppløsning")
        self.assertEqual(view.sub_lbl.text(), "Skjermoppløsning, oppdateringsfrekvens, skalering og oppsett for flere skjermer")
        self.assertIn("Oppdag", view.btn_detect.text())
        self.assertEqual(view.sec_canvas.text(), "Fler-skjermoppsett")
        self.assertEqual(view.sec_mode.text(), "Fler-skjermmodus")
        self.assertTrue(view.sec_selected.text().startswith("Innstillinger for valgt skjerm"))
        self.assertEqual(view.row_bright.title_lbl.text(), "Skjermlysstyrke")
        self.assertEqual(view.row_night.title_lbl.text(), "Nattlys (Blålysfilter)")
        self.assertEqual(view.sec_hw.text(), "Maskinvareinformasjon og Wayland Arvit")

        # Switch to English
        set_language("en")
        view.retranslate_ui("en")

        self.assertEqual(view.title_lbl.text(), "Display & Resolution")
        self.assertIn("Detect", view.btn_detect.text())
        self.assertEqual(view.sec_canvas.text(), "Multi-Monitor Arrangement")
        self.assertEqual(view.sec_mode.text(), "Multi-Display Mode")
        self.assertTrue(view.sec_selected.text().startswith("Selected Display Settings"))
        self.assertEqual(view.row_bright.title_lbl.text(), "Monitor Brightness")

        # Test live theme updates
        view.update_theme("light")
        view.update_theme("dark")

        # Clean up
        view.close()


if __name__ == "__main__":
    unittest.main()
