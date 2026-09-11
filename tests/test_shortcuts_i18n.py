"""
Test suite for ShortcutsView (Kısayollar) internationalization and dynamic retranslation.
Verifies 30-language catalog parity, widget in-place retranslation, search filtering,
category pills, and key combos.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication

from src.vitre_locales import (
    _, set_language, get_language, available_languages,
    subscribe, unsubscribe
)
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.shortcuts_view import ShortcutsView, KeyBadge, KeyComboWidget
from src.vitre_settings.widgets.cards import SettingRow

app = QApplication.instance() or QApplication(sys.argv)


class TestShortcutsI18n(unittest.TestCase):

    def setUp(self):
        self.initial_lang = get_language()
        set_language("en")

    def tearDown(self):
        set_language(self.initial_lang)

    def test_catalog_key_parity_across_30_languages(self):
        """Verify all 30 supported languages exist and share exactly 674 keys."""
        langs = available_languages()
        self.assertEqual(len(langs), 30)

        en_keys = set(CATALOG["en"].keys())
        self.assertGreaterEqual(len(en_keys), 674)

        for lang_code in langs:
            lang_keys = set(CATALOG[lang_code].keys())
            diff = en_keys - lang_keys
            self.assertEqual(len(diff), 0, f"Language '{lang_code}' missing keys: {diff}")
            self.assertGreaterEqual(len(lang_keys), 674, f"Language '{lang_code}' has {len(lang_keys)} keys")

    def test_shortcuts_specific_keys_in_locales(self):
        """Verify shortcuts translations in Turkish, Russian, Japanese, Norwegian, German."""
        set_language("tr")
        self.assertEqual(_("Shortcuts"), "Kısayollar")
        self.assertEqual(_("System & Desktop"), "Sistem ve Masaüstü")
        self.assertEqual(_("App Launcher / Start Menu"), "Uygulama Başlatıcı / Başlat Menüsü")
        self.assertEqual(_("Lock Screen"), "Ekranı Kilitle")
        self.assertEqual(_("Open Settings"), "Ayarları Aç")
        self.assertEqual(_("Terminal"), "Terminal")
        self.assertEqual(_("Show Desktop"), "Masaüstünü Göster")
        self.assertEqual(_("Take Screenshot"), "Ekran Görüntüsü Al")
        self.assertEqual(_("Delete Desktop Item"), "Masaüstü Ögesini Sil")
        self.assertEqual(_("Windows & Navigation"), "Pencereler ve Gezinme")
        self.assertEqual(_("Close Window"), "Pencereyi Kapat")
        self.assertEqual(_("Cycle Open Windows"), "Açık Pencereler Arasında Geçiş Yap")
        self.assertEqual(_("Workspaces & Desktops"), "Çalışma Alanları")
        self.assertEqual(_("Sound & Media"), "Ses ve Medya")
        self.assertEqual(_("Volume Up"), "Sesi Yükselt")
        self.assertEqual(_("Volume Down"), "Sesi Alçalt")
        self.assertEqual(_("Mute Audio"), "Sesi Kapat")
        self.assertEqual(_("Display & Brightness"), "Ekran ve Parlaklık")
        self.assertEqual(_("Brightness Up"), "Parlaklığı Artır")
        self.assertEqual(_("Brightness Down"), "Parlaklığı Azalt")
        self.assertEqual(_("Double Click (Titlebar)"), "Çift Tıklama (Başlık Çubuğu)")
        self.assertEqual(_("Right Click (Titlebar)"), "Sağ Tıklama (Başlık Çubuğu)")
        self.assertEqual(_("or"), "veya")

        set_language("ru")
        self.assertEqual(_("Shortcuts"), "Сочетания клавиш")
        self.assertEqual(_("System & Desktop"), "Система и рабочий стол")
        self.assertEqual(_("Volume Up"), "Увеличить громкость")
        self.assertEqual(_("or"), "или")

        set_language("ja")
        self.assertEqual(_("Shortcuts"), "ショートカット")
        self.assertEqual(_("Sound & Media"), "サウンドとメディア")
        self.assertEqual(_("Double Click (Titlebar)"), "ダブルクリック（タイトルバー）")

        set_language("no")
        self.assertEqual(_("Shortcuts"), "Snarveier")
        self.assertEqual(_("System & Desktop"), "System og skrivebord")

        set_language("de")
        self.assertEqual(_("Shortcuts"), "Tastenkombinationen")
        self.assertEqual(_("Close Window"), "Fenster schließen")

    def test_key_badge_widget(self):
        """Test KeyBadge creation and set_key_text."""
        badge = KeyBadge("Super")
        self.assertEqual(badge.lbl.text(), "Super")
        badge.set_key_text("Alt")
        self.assertEqual(badge.lbl.text(), "Alt")
        badge.update_theme(None)

    def test_key_combo_widget(self):
        """Test KeyComboWidget with multiple combos and localized separators."""
        set_language("en")
        combos = [["Super"], ["Super", "Space"]]
        combo_widget = KeyComboWidget(combos)
        self.assertEqual(len(combo_widget._badge_items), 3)
        self.assertEqual(len(combo_widget._or_labels), 1)
        self.assertEqual(combo_widget._or_labels[0].text(), "or")

        # Retranslate to Turkish
        set_language("tr")
        combo_widget.retranslate_ui()
        self.assertEqual(combo_widget._or_labels[0].text(), "veya")

    def test_shortcuts_view_in_place_retranslation(self):
        """Verify ShortcutsView header, search, category pills, cards, rows and badges retranslate in-place."""
        set_language("en")
        view = ShortcutsView()

        self.assertEqual(view.title_lbl.text(), "Shortcuts")
        self.assertEqual(view.search_input.placeholderText(), "Search shortcuts (e.g. Super, Terminal, Workspace)…")
        self.assertEqual(view._category_buttons["all"].text(), "All")
        self.assertEqual(view._category_buttons["system"].text(), "System && Desktop")
        self.assertEqual(view._section_title_labels["system"].text(), "System & Desktop")
        self.assertEqual(view._section_title_labels["sound"].text(), "Sound & Media")

        # Check first item row
        first_item = view._shortcut_items[0]
        self.assertEqual(first_item["row"].title_lbl.text(), "App Launcher / Start Menu")

        # Retranslate to Turkish dynamically
        set_language("tr")
        self.assertEqual(view.title_lbl.text(), "Kısayollar")
        self.assertEqual(view.desc_lbl.text(), "Sistem ve masaüstü klavye kısayolları, pencereler ve çalışma alanları")
        self.assertEqual(view._category_buttons["all"].text(), "Tümü")
        self.assertEqual(view._category_buttons["system"].text(), "Sistem ve Masaüstü")
        self.assertEqual(view._section_title_labels["system"].text(), "Sistem ve Masaüstü")
        self.assertEqual(view._section_title_labels["sound"].text(), "Ses ve Medya")
        self.assertEqual(first_item["row"].title_lbl.text(), "Uygulama Başlatıcı / Başlat Menüsü")
        self.assertEqual(view.no_results_lbl.text(), "Eşleşen kısayol bulunamadı.")

        # Retranslate to Russian
        set_language("ru")
        self.assertEqual(view.title_lbl.text(), "Сочетания клавиш")
        self.assertEqual(view.desc_lbl.text(), "Сочетания клавиш системы и рабочего стола, окна и рабочие места")
        self.assertEqual(view._category_buttons["all"].text(), "Все")
        self.assertEqual(view._category_buttons["system"].text(), "Система и рабочий стол")
        self.assertEqual(view._section_title_labels["system"].text(), "Система и рабочий стол")

        # Retranslate to Japanese
        set_language("ja")
        self.assertEqual(view.title_lbl.text(), "ショートカット")
        self.assertEqual(view.desc_lbl.text(), "システムとデスクトップのキーボードショートカット、ウィンドウ、ワークスペース")
        self.assertEqual(view._category_buttons["all"].text(), "すべて")

        view.close()

    def test_shortcuts_filtering_and_search(self):
        """Test category pills filtering and live text search across languages."""
        set_language("en")
        view = ShortcutsView()

        # Filter by category "sound"
        view._set_category_filter("sound")
        self.assertEqual(view._active_category, "sound")
        self.assertFalse(view._section_cards["sound"].isHidden())
        self.assertTrue(view._section_cards["system"].isHidden())

        # Reset category to "all"
        view._set_category_filter("all")
        self.assertFalse(view._section_cards["sound"].isHidden())
        self.assertFalse(view._section_cards["system"].isHidden())

        # Search query
        view.search_input.setText("terminal")
        self.assertFalse(view._section_cards["system"].isHidden())
        self.assertTrue(view._section_cards["sound"].isHidden())

        # Non-matching search query
        view.search_input.setText("nonexistentqueryxyz123")
        self.assertTrue(view._section_cards["system"].isHidden())
        self.assertFalse(view.no_results_lbl.isHidden())

        # Clear search query
        view.search_input.setText("")
        self.assertTrue(view.no_results_lbl.isHidden())

        view.close()


if __name__ == "__main__":
    unittest.main()
