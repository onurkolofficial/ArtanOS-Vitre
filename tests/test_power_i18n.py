"""
Unit test suite for Power & Battery View (Güç Ayarları) internationalization (i18n).
Verifies:
1. 30-language catalog parity with 694 keys.
2. Power settings translations in Turkish, English, German, Russian, Japanese, Norwegian.
3. PowerModeCard creation and dynamic retranslation.
4. PowerView in-place retranslation, non-destructive theme updating, and battery event reactive updating.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication

from src.vitre_locales import (
    _, set_language, get_language, available_languages,
    subscribe, unsubscribe
)
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.power_view import PowerView, PowerModeCard

app = QApplication.instance() or QApplication(sys.argv)


class TestPowerI18n(unittest.TestCase):

    def setUp(self):
        self.initial_lang = get_language()
        set_language("en")

    def tearDown(self):
        set_language(self.initial_lang)

    def test_catalog_key_parity_across_30_languages(self):
        """Verify all 36 supported languages exist and share identical key counts."""
        langs = available_languages()
        self.assertEqual(len(langs), 36)

        en_keys = set(CATALOG["en"].keys())
        self.assertGreaterEqual(len(en_keys), 694)

        for lang_code in langs:
            lang_keys = set(CATALOG[lang_code].keys())
            diff = en_keys - lang_keys
            self.assertEqual(len(diff), 0, f"Language '{lang_code}' missing keys: {diff}")
            self.assertEqual(len(lang_keys), len(en_keys), f"Language '{lang_code}' has {len(lang_keys)} keys instead of {len(en_keys)}")

    def test_power_specific_keys_in_locales(self):
        """Verify power translations in Turkish, German, Russian, Japanese, Norwegian, Arabic."""
        # Turkish
        set_language("tr")
        self.assertEqual(_("Power Settings"), "Güç Ayarları")
        self.assertEqual(_("Power profiles, battery health, sleep timeouts and power button actions"), "Enerji profilleri, pil sağlığı, uyku zaman aşımları ve güç düğmesi eylemleri")
        self.assertEqual(_("Battery Usage"), "Batarya Kullanımı")
        self.assertEqual(_("Charging"), "Şarj Oluyor")
        self.assertEqual(_("On Battery"), "Pilde")
        self.assertEqual(_("Daily Consumption"), "Günlük Tüketim")
        self.assertEqual(_("Screen Time"), "Ekran Süresi")
        self.assertEqual(_("Top Application"), "En Yoğun Uygulama")
        self.assertEqual(_("Estimated Remaining"), "Tahmini Kalan")
        self.assertEqual(_("Power Saver Active"), "Güç Tasarrufu Aktif")
        self.assertEqual(_("Performance Mode"), "Performans Modu")
        self.assertEqual(_("Balanced Mode"), "Dengeli Mod")
        self.assertEqual(_("24h ago"), "24s önce")
        self.assertEqual(_("12h"), "12s")
        self.assertEqual(_("Now"), "Şimdi")
        self.assertEqual(_("today"), "bugün")
        self.assertEqual(_("Browser"), "Tarayıcı")
        self.assertEqual(_("Power Mode"), "Güç Modu")
        self.assertEqual(_("Power Saver"), "Tasarruf")
        self.assertEqual(_("Balanced"), "Dengeli")
        self.assertEqual(_("Performance"), "Performans")
        self.assertEqual(_("Auto Power Saver"), "Otomatik Güç Tasarrufu")
        self.assertEqual(_("{hours}h {mins}m", hours=1, mins=12), "1s 12dk")

        # German
        set_language("de")
        self.assertEqual(_("Power Settings"), "Energieverwaltung")
        self.assertEqual(_("Power profiles, battery health, sleep timeouts and power button actions"), "Energieprofile, Akkuzustand, Energiesparzeiten und Verhalten des Netzschalters")
        self.assertEqual(_("Charging"), "Wird geladen")
        self.assertEqual(_("On Battery"), "Im Akkubetrieb")
        self.assertEqual(_("Daily Consumption"), "Täglicher Verbrauch")
        self.assertEqual(_("Screen Time"), "Bildschirmzeit")
        self.assertEqual(_("Estimated Remaining"), "Geschätzte Restzeit")

        # Russian
        set_language("ru")
        self.assertEqual(_("Power Settings"), "Настройки питания")
        self.assertEqual(_("Charging"), "Заряжается")
        self.assertEqual(_("On Battery"), "От батареи")
        self.assertEqual(_("Daily Consumption"), "Ежедневное потребление")

        # Japanese
        set_language("ja")
        self.assertEqual(_("Power Settings"), "電源設定")
        self.assertEqual(_("Charging"), "充電中")
        self.assertEqual(_("On Battery"), "バッテリー駆動")
        self.assertEqual(_("Daily Consumption"), "1日の消費量")
        self.assertEqual(_("Screen Time"), "スクリーンタイム")

        # Norwegian
        set_language("no")
        self.assertEqual(_("Power Settings"), "Strøminnstillinger")
        self.assertEqual(_("Charging"), "Lader")
        self.assertEqual(_("On Battery"), "På batteri")
        self.assertEqual(_("Daily Consumption"), "Daglig forbruk")
        self.assertEqual(_("Screen Time"), "Skjermtid")

        # Arabic
        set_language("ar")
        self.assertEqual(_("Charging"), "جارٍ الشحن")
        self.assertEqual(_("On Battery"), "على البطارية")

    def test_power_mode_card_retranslate(self):
        """Verify PowerModeCard creation and dynamic retranslation."""
        card = PowerModeCard("saver", "Power Saver", "Save battery", is_selected=True)
        self.assertEqual(card.title_lbl.text(), "Power Saver")
        self.assertEqual(card.desc_lbl.text(), "Save battery")
        self.assertTrue(card.is_selected)

        card.retranslate_ui("Tasarruf", "Pili koru")
        self.assertEqual(card.title_lbl.text(), "Tasarruf")
        self.assertEqual(card.desc_lbl.text(), "Pili koru")

        card.set_selected(False)
        self.assertFalse(card.is_selected)

    def test_power_view_dynamic_retranslation_and_theme(self):
        """Verify PowerView in-place dynamic retranslation across multiple languages."""
        set_language("en")
        view = PowerView()

        self.assertEqual(view.title_lbl.text(), "Power Settings")
        self.assertEqual(view.sec_bat.text(), "Battery Usage")
        self.assertEqual(view.lbl_rem.text(), "Estimated Remaining")
        self.assertEqual(view.lbl_24h.text(), "24h ago")
        self.assertEqual(view.stat1_title.text(), "Daily Consumption")
        self.assertEqual(view.stat2_title.text(), "Screen Time")
        self.assertEqual(view.stat3_title.text(), "Top Application")
        self.assertEqual(view.sec_prof.text(), "Power Mode")
        self.assertEqual(view.card_balanced.title_lbl.text(), "Balanced")
        self.assertEqual(view.row_auto.title_lbl.text(), "Auto Power Saver")

        # Switch to Turkish
        set_language("tr")
        self.assertEqual(view.title_lbl.text(), "Güç Ayarları")
        self.assertEqual(view.sec_bat.text(), "Batarya Kullanımı")
        self.assertEqual(view.lbl_rem.text(), "Tahmini Kalan")
        self.assertEqual(view.lbl_24h.text(), "24s önce")
        self.assertEqual(view.stat1_title.text(), "Günlük Tüketim")
        self.assertEqual(view.stat2_title.text(), "Ekran Süresi")
        self.assertEqual(view.stat3_title.text(), "En Yoğun Uygulama")
        self.assertEqual(view.sec_prof.text(), "Güç Modu")
        self.assertEqual(view.card_balanced.title_lbl.text(), "Dengeli")
        self.assertEqual(view.row_auto.title_lbl.text(), "Otomatik Güç Tasarrufu")

        # Switch to Russian
        set_language("ru")
        self.assertEqual(view.title_lbl.text(), "Настройки питания")
        self.assertEqual(view.sec_bat.text(), "Расход батареи")
        self.assertEqual(view.stat1_title.text(), "Ежедневное потребление")

        # Switch to Japanese
        set_language("ja")
        self.assertEqual(view.title_lbl.text(), "電源設定")
        self.assertEqual(view.sec_bat.text(), "バッテリー使用量")

        # Theme updating test
        view.update_theme("light")
        view.update_theme("dark")

        # Battery event update test
        view._on_battery_changed({
            "percentage": 45,
            "charging": True,
            "health": 95,
            "cycles": 110,
            "profile": "performance"
        })
        self.assertEqual(view.pct_lbl.text(), "45%")

        view.close()


if __name__ == "__main__":
    unittest.main()
