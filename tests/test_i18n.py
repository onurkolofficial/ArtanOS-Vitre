"""Tests for the native shell internationalization (i18n) layer."""
import unittest

from src.linos_shell.i18n import _, set_language, available_languages, is_rtl


class TestI18n(unittest.TestCase):
    def test_english_is_source(self):
        set_language("en")
        self.assertEqual(_("Lock"), "Lock")
        self.assertEqual(_("Shut Down"), "Shut Down")

    def test_turkish_translation(self):
        set_language("tr")
        self.assertEqual(_("Lock"), "Kilit Ekranı")
        self.assertEqual(_("Shut Down"), "Kapat")

    def test_german_format_substitution(self):
        set_language("de")
        self.assertEqual(_("Wi-Fi: {ssid}", ssid="ev"), "WLAN: ev")
        self.assertEqual(_("Notifications ({n})", n=3), "Benachrichtigungen (3)")
        self.assertEqual(_("Brightness: {v}", v=50), "Helligkeit: 50")

    def test_missing_key_falls_back_to_english(self):
        set_language("de")
        self.assertEqual(_("Some untranslated key"), "Some untranslated key")

    def test_rtl_detection(self):
        set_language("ar")
        self.assertTrue(is_rtl())
        set_language("de")
        self.assertFalse(is_rtl())

    def test_all_languages_resolve(self):
        for lang in available_languages():
            set_language(lang)
            # Every language must at least resolve the core power menu strings
            # without raising; missing entries fall back to English.
            self.assertTrue(_("Lock"))
            self.assertTrue(_("Shut Down"))


if __name__ == "__main__":
    unittest.main()
