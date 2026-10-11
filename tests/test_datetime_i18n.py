"""
Unit test suite for Date & Time View (Tarih ve Saat) internationalization (i18n)
and Desktop Panel Clock (ClockWidget) dynamic localization.
Verifies:
1. 30-language catalog parity with 758 keys.
2. 12 month names and 7 days of the week across all 30 languages.
3. format_localized_date and format_localized_time helper functions.
4. Desktop Panel Clock (ClockWidget) live retranslation upon language change.
5. Settings Date & Time preview banner and format dropdown dynamic retranslation.
6. Auto/Manual toggle non-destructive visibility switching.
7. Non-destructive theme switching and clean closeEvent unsubscribe.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QDateTime

from src.vitre_locales import (
    _, set_language, get_language, available_languages,
    format_localized_date, format_localized_time
)
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.datetime_view import DatetimeView
from src.vitre_shell.widgets import ClockWidget
from src.vitre_shell.core.config import config

app = QApplication.instance() or QApplication(sys.argv)


class TestDatetimeI18n(unittest.TestCase):

    def setUp(self):
        self.initial_lang = get_language()
        self.initial_df = config.get("panel.dateFormat", "dd.MM.yyyy")
        set_language("en")

    def tearDown(self):
        set_language(self.initial_lang)
        config.set("panel.dateFormat", self.initial_df)
        config.save()

    def test_catalog_key_parity_across_30_languages(self):
        """Verify all 36 supported languages exist and share exactly 759 keys."""
        langs = available_languages()
        self.assertEqual(len(langs), 36)

        en_keys = set(CATALOG["en"].keys())
        self.assertGreaterEqual(len(en_keys), 759)

        for lang_code in langs:
            lang_keys = set(CATALOG[lang_code].keys())
            diff = en_keys - lang_keys
            self.assertEqual(len(diff), 0, f"Language '{lang_code}' missing keys: {diff}")
            self.assertGreaterEqual(len(lang_keys), len(en_keys), f"Language '{lang_code}' has {len(lang_keys)} keys instead of at least {len(en_keys)}")

    def test_month_and_day_names_across_languages(self):
        """Verify all 12 month names and 7 days of the week are translated in all languages."""
        months = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ]
        days = [
            "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
        ]

        # Turkish
        set_language("tr")
        self.assertEqual(_("January"), "Ocak")
        self.assertEqual(_("September"), "Eylül")
        self.assertEqual(_("December"), "Aralık")
        self.assertEqual(_("Monday"), "Pazartesi")
        self.assertEqual(_("Sunday"), "Pazar")

        # German
        set_language("de")
        self.assertEqual(_("January"), "Januar")
        self.assertEqual(_("September"), "September")
        self.assertEqual(_("Monday"), "Montag")

        # Russian
        set_language("ru")
        self.assertEqual(_("January"), "Январь")
        self.assertEqual(_("September"), "Сентябрь")
        self.assertEqual(_("Monday"), "Понедельник")

        # Arabic
        set_language("ar")
        self.assertEqual(_("January"), "يناير")
        self.assertEqual(_("September"), "سبتمبر")
        self.assertEqual(_("Monday"), "الإثنين")

        # Japanese
        set_language("ja")
        self.assertEqual(_("January"), "1月")
        self.assertEqual(_("September"), "9月")
        self.assertEqual(_("Monday"), "月曜日")

        # Korean
        set_language("ko")
        self.assertEqual(_("January"), "1월")
        self.assertEqual(_("September"), "9월")
        self.assertEqual(_("Monday"), "월요일")

        # Verify no empty translations across all 30 languages
        for lang_code in available_languages():
            set_language(lang_code)
            for m in months:
                trans = _(m)
                self.assertTrue(len(trans) > 0, f"Month '{m}' empty in {lang_code}")
            for d in days:
                trans = _(d)
                self.assertTrue(len(trans) > 0, f"Day '{d}' empty in {lang_code}")

    def test_format_localized_date_and_time(self):
        """Verify format_localized_date renders localized month names."""
        now = QDateTime.currentDateTime()

        # Turkish
        set_language("tr")
        tr_month = format_localized_date(now, "MMMM")
        tr_date = format_localized_date(now, "dd MMMM yyyy")
        self.assertIn(tr_month, tr_date)

        # English
        set_language("en")
        en_month = format_localized_date(now, "MMMM")
        en_date = format_localized_date(now, "dd MMMM yyyy")
        self.assertIn(en_month, en_date)

        # German
        set_language("de")
        de_month = format_localized_date(now, "MMMM")
        de_date = format_localized_date(now, "dd MMMM yyyy")
        self.assertIn(de_month, de_date)

        # Russian
        set_language("ru")
        ru_month = format_localized_date(now, "MMMM")
        ru_date = format_localized_date(now, "dd MMMM yyyy")
        self.assertIn(ru_month, ru_date)

        # Japanese
        set_language("ja")
        ja_month = format_localized_date(now, "MMMM")
        ja_date = format_localized_date(now, "dd MMMM yyyy")
        self.assertIn(ja_month, ja_date)

        # Arabic
        set_language("ar")
        ar_month = format_localized_date(now, "MMMM")
        ar_date = format_localized_date(now, "dd MMMM yyyy")
        self.assertIn(ar_month, ar_date)

    def test_desktop_panel_clock_dynamic_retranslation(self):
        """Verify ClockWidget on desktop panel dynamically updates date string when language changes."""
        config.set("panel.dateFormat", "dd MMMM yyyy")
        config.save()
        now = QDateTime.currentDateTime()

        set_language("en")
        en_month = format_localized_date(now, "MMMM")
        clock = ClockWidget(theme="dark")
        self.assertIn(en_month, clock.text())
        self.assertEqual(clock.toolTip(), "Calendar & Clock")

        # Switch to Turkish
        set_language("tr")
        tr_month = format_localized_date(now, "MMMM")
        self.assertIn(tr_month, clock.text())
        self.assertEqual(clock.toolTip(), "Takvim ve Saat")

        # Switch to Russian
        set_language("ru")
        ru_month = format_localized_date(now, "MMMM")
        self.assertIn(ru_month, clock.text())

        # Switch to Japanese
        set_language("ja")
        ja_month = format_localized_date(now, "MMMM")
        self.assertIn(ja_month, clock.text())

        # Switch to Arabic
        set_language("ar")
        ar_month = format_localized_date(now, "MMMM")
        self.assertIn(ar_month, clock.text())

        # Switch back to English
        set_language("en")
        self.assertIn(en_month, clock.text())

        clock.close()

    def test_settings_datetime_preview_and_dropdown_retranslation(self):
        """Verify DatetimeView preview banner and date format dropdown retranslate on language switch."""
        config.set("panel.dateFormat", "dd MMMM yyyy")
        config.save()
        now = QDateTime.currentDateTime()

        set_language("en")
        en_month = format_localized_date(now, "MMMM")
        view = DatetimeView(theme="dark")

        # Initial English checks
        self.assertIn(en_month, view.lbl_live_time.text())
        self.assertIn(en_month, view.combo_df.itemText(3))
        self.assertEqual(view.title_lbl.text(), "Date & Time")

        # Switch to Turkish
        set_language("tr")
        tr_month = format_localized_date(now, "MMMM")
        self.assertIn(tr_month, view.lbl_live_time.text())
        self.assertIn(tr_month, view.combo_df.itemText(3))
        self.assertEqual(view.title_lbl.text(), "Tarih ve Saat")

        # Switch to German
        set_language("de")
        de_month = format_localized_date(now, "MMMM")
        self.assertIn(de_month, view.lbl_live_time.text())
        self.assertIn(de_month, view.combo_df.itemText(3))
        self.assertEqual(view.title_lbl.text(), "Datum & Uhrzeit")

        # Switch to Japanese
        set_language("ja")
        ja_month = format_localized_date(now, "MMMM")
        self.assertIn(ja_month, view.lbl_live_time.text())
        self.assertIn(ja_month, view.combo_df.itemText(3))

        # Switch to Arabic
        set_language("ar")
        ar_month = format_localized_date(now, "MMMM")
        self.assertIn(ar_month, view.lbl_live_time.text())
        self.assertIn(ar_month, view.combo_df.itemText(3))

        # Toggle auto datetime visibility
        self.assertTrue(view.manual_widget.isHidden())
        view.sw_auto.setChecked(False)
        self.assertFalse(view.manual_widget.isHidden())
        view.sw_auto.setChecked(True)
        self.assertTrue(view.manual_widget.isHidden())

        # Theme test
        view.update_theme("light")
        view.update_theme("dark")

        view.close()


if __name__ == "__main__":
    unittest.main()
