#!/usr/bin/env python3
"""
Unit tests for Home View subtexts and Appearance & Theme View (AppearanceView) i18n.
Verifies all 30 language catalogs, dynamic language switching, and UI integrity.
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_shell.i18n import _, set_language, get_current_language
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.home_view import HomeView
from src.vitre_settings.views.appearance_view import AppearanceView
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.services.battery import battery_service


class TestAppearanceAndHomeSubtextsI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def tearDown(self):
        # Always restore to Turkish after each test
        set_language("tr")

    def test_all_keys_present_in_all_30_languages(self):
        """Verify that all 30 languages have translations for home subtexts and appearance keys."""
        required_home_subtexts = [
            "Wi-Fi, Ethernet, VPN, Hotspot",
            "BlueZ, Devices, Audio",
            "Dark/Light, Wallpaper, Glass, Blur",
            "Vitre Modern, Neon, Pastel icon themes",
            "Single/Dual panel, Dock sizing",
            "Fullscreen, Columns",
            "Monitors, Resolution, Hz, Scale, Night Light",
            "Mouse sensitivity, Touchpad, USB pointers",
            "Keyboard shortcuts & hotkeys",
            "Battery, Power Saver, Balanced, Performance",
            "Output, Microphone, VU-Meter, PipeWire",
            "Language, Keyboard layouts, Locale",
            "NTP, Timezone, 24-Hour",
            "Users, Password change, Permissions",
            "Kernel, Hardware, Developer",
        ]

        required_appearance_keys = [
            "Appearance & Theme",
            "Dark/light theme, window shadows, blur effects and desktop wallpapers",
            "Theme Mode",
            "Dark Mode",
            "Dark color theme and high-contrast interface",
            "Visual Effects",
            "Transparency and shadow effects are disabled in Power Saver mode for battery life.",
            "Transparency & Blur Effects",
            "Real-time background frosted glass blur across windows and panels",
            "Blur Intensity",
            "Light",
            "Strong",
            "Ultra",
            "Window Shadows",
            "Depth shadows for windows, notifications and pop-up menus",
            "Desktop Wallpaper",
            "Choose Custom Image…",
            "Select Wallpaper",
            "Image Files",
        ]

        for lang in CATALOG.keys():
            set_language(lang)
            for key in required_home_subtexts:
                self.assertIn(
                    key,
                    CATALOG[lang],
                    f"Language '{lang}' missing translation for Home subtext '{key}'",
                )
                trans = _(key)
                self.assertTrue(
                    bool(trans),
                    f"Translation for '{key}' in '{lang}' returned empty string",
                )

            for key in required_appearance_keys:
                self.assertIn(
                    key,
                    CATALOG[lang],
                    f"Language '{lang}' missing translation for Appearance key '{key}'",
                )
                trans = _(key)
                self.assertTrue(
                    bool(trans),
                    f"Translation for '{key}' in '{lang}' returned empty string",
                )

    def test_home_view_subtexts_retranslate(self):
        """Test that HomeView card descriptions dynamically update upon language switch."""
        view = HomeView(theme=self.theme)

        # 1. Turkish (tr)
        set_language("tr")
        view.retranslate_ui()
        card_subtexts_tr = {card.title_lbl.text(): card.desc_lbl.text() for card in view._cards}
        self.assertEqual(card_subtexts_tr["Bluetooth"], "BlueZ, Cihazlar, Ses")
        self.assertEqual(card_subtexts_tr["Görünüm ve Tema"], "Açık/Koyu, Duvar Kağıdı, Cam, Bulanıklık")
        self.assertEqual(card_subtexts_tr["Simgeler"], "Vitre Modern, Neon, Pastel simge temaları")
        self.assertEqual(card_subtexts_tr["Masaüstü ve Panel"], "Tekli/Çift panel, Dock boyutlandırma")
        self.assertEqual(card_subtexts_tr["Kısayollar"], "Klavye kısayolları ve tuş kombinasyonları")
        self.assertEqual(card_subtexts_tr["Güç Ayarları"], "Pil, Güç Tasarrufu, Dengeli, Performans")
        self.assertEqual(card_subtexts_tr["Tarih ve Saat"], "NTP, Saat dilimi, 24 Saat")
        self.assertEqual(card_subtexts_tr["Artan Linux Hakkında"], "Çekirdek, Donanım, Geliştirici")

        # 2. English (en)
        set_language("en")
        view.retranslate_ui()
        card_subtexts_en = {card.title_lbl.text(): card.desc_lbl.text() for card in view._cards}
        self.assertEqual(card_subtexts_en["Bluetooth"], "BlueZ, Devices, Audio")
        self.assertEqual(card_subtexts_en["Appearance & Theme"], "Dark/Light, Wallpaper, Glass, Blur")
        self.assertEqual(card_subtexts_en["Icons"], "Vitre Modern, Neon, Pastel icon themes")
        self.assertEqual(card_subtexts_en["Desktop & Panel"], "Single/Dual panel, Dock sizing")
        self.assertEqual(card_subtexts_en["Shortcuts"], "Keyboard shortcuts & hotkeys")
        self.assertEqual(card_subtexts_en["Power Settings"], "Battery, Power Saver, Balanced, Performance")
        self.assertEqual(card_subtexts_en["Date & Time"], "NTP, Timezone, 24-Hour")
        self.assertEqual(card_subtexts_en["About Artan Linux"], "Kernel, Hardware, Developer")

        # 3. German (de)
        set_language("de")
        view.retranslate_ui()
        card_subtexts_de = {card.title_lbl.text(): card.desc_lbl.text() for card in view._cards}
        self.assertEqual(card_subtexts_de["Bluetooth"], "BlueZ, Geräte, Audio")
        self.assertEqual(card_subtexts_de["Erscheinungsbild & Theme"], "Dunkel/Hell, Hintergrundbild, Glas, Weichzeichnen")
        self.assertEqual(card_subtexts_de["Energieverwaltung"], "Akku, Energiesparen, Ausbalanciert, Leistung")

        # 4. French (fr)
        set_language("fr")
        view.retranslate_ui()
        card_subtexts_fr = {card.title_lbl.text(): card.desc_lbl.text() for card in view._cards}
        self.assertEqual(card_subtexts_fr["Bluetooth"], "BlueZ, Appareils, Audio")
        self.assertEqual(card_subtexts_fr["Apparence & Thème"], "Sombre/Clair, Fond d'écran, Verre, Flou")

    def test_appearance_view_retranslate(self):
        """Test that AppearanceView labels, combo items, and sections update dynamically."""
        view = AppearanceView(theme=self.theme)

        # 1. Turkish (tr)
        set_language("tr")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Görünüm ve Tema")
        self.assertEqual(
            view.sub_lbl.text(),
            "Açık/koyu tema, pencere gölgeleri, bulanıklık efektleri ve masaüstü duvar kağıtları",
        )
        self.assertEqual(view.sec_theme.text(), "Tema Modu")
        self.assertEqual(view.sec_fx.text(), "Görsel Efektler")
        self.assertEqual(view.sec_wp.text(), "Masaüstü Duvar Kağıdı")
        combo_items_tr = [view.combo_blur_intensity.itemText(i) for i in range(view.combo_blur_intensity.count())]
        self.assertEqual(combo_items_tr, ["Hafif", "Güçlü", "Ultra"])

        # 2. English (en)
        set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Appearance & Theme")
        self.assertEqual(
            view.sub_lbl.text(),
            "Dark/light theme, window shadows, blur effects and desktop wallpapers",
        )
        self.assertEqual(view.sec_theme.text(), "Theme Mode")
        self.assertEqual(view.sec_fx.text(), "Visual Effects")
        self.assertEqual(view.sec_wp.text(), "Desktop Wallpaper")
        combo_items_en = [view.combo_blur_intensity.itemText(i) for i in range(view.combo_blur_intensity.count())]
        self.assertEqual(combo_items_en, ["Light", "Strong", "Ultra"])

        # 3. German (de)
        set_language("de")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Erscheinungsbild & Theme")
        self.assertEqual(
            view.sub_lbl.text(),
            "Dunkles/Helles Design, Fensterschatten, Weichzeichnungseffekte und Desktophintergründe",
        )
        self.assertEqual(view.sec_theme.text(), "Design-Modus")
        self.assertEqual(view.sec_fx.text(), "Visuelle Effekte")
        self.assertEqual(view.sec_wp.text(), "Desktophintergrund")
        combo_items_de = [view.combo_blur_intensity.itemText(i) for i in range(view.combo_blur_intensity.count())]
        self.assertEqual(combo_items_de, ["Leicht", "Stark", "Ultra"])

        # 4. Spanish (es)
        set_language("es")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Apariencia y Tema")
        self.assertEqual(view.sec_theme.text(), "Modo de tema")
        self.assertEqual(view.sec_fx.text(), "Efectos visuales")
        self.assertEqual(view.sec_wp.text(), "Fondo de escritorio")
        combo_items_es = [view.combo_blur_intensity.itemText(i) for i in range(view.combo_blur_intensity.count())]
        self.assertEqual(combo_items_es, ["Ligero", "Fuerte", "Ultra"])

        # 5. Russian (ru)
        set_language("ru")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Внешний вид и темы")
        self.assertEqual(view.sec_theme.text(), "Режим темы")
        self.assertEqual(view.sec_fx.text(), "Визуальные эффекты")
        self.assertEqual(view.sec_wp.text(), "Обои рабочего стола")
        combo_items_ru = [view.combo_blur_intensity.itemText(i) for i in range(view.combo_blur_intensity.count())]
        self.assertEqual(combo_items_ru, ["Слабая", "Сильная", "Ультра"])

    def test_appearance_view_power_saver_warning_i18n(self):
        """Test that power saver warning message is properly localized when power-saver profile is active."""
        old_profile = battery_service._power_profile
        try:
            battery_service._power_profile = "power-saver"
            view = AppearanceView(theme=self.theme)

            # Turkish
            set_language("tr")
            view.retranslate_ui()
            warn_labels_tr = [
                lbl.text()
                for lbl in view.findChildren(type(view.sec_theme))
                if "pil ömrü" in lbl.text().lower() or "güç tasarrufu" in lbl.text().lower()
            ]
            self.assertTrue(len(warn_labels_tr) > 0)
            self.assertIn(
                "Güç Tasarrufu modunda şeffaflık ve gölge efektleri pil ömrü için kapalıdır.",
                warn_labels_tr[0],
            )

            # English
            set_language("en")
            view.retranslate_ui()
            warn_labels_en = [
                lbl.text()
                for lbl in view.findChildren(type(view.sec_theme))
                if "battery life" in lbl.text().lower() or "power saver" in lbl.text().lower()
            ]
            self.assertTrue(len(warn_labels_en) > 0)
            self.assertIn(
                "Transparency and shadow effects are disabled in Power Saver mode for battery life.",
                warn_labels_en[0],
            )
        finally:
            battery_service._power_profile = old_profile

    def test_browse_wallpaper_dialog_call(self):
        """Ensure _on_browse_wallpaper executes without UnboundLocalError and uses localized strings."""
        from unittest.mock import patch
        from src.vitre_shell.qvitre.dialog import QVitreFileDialog

        view = AppearanceView(theme=self.theme)
        set_language("tr")

        with patch.object(QVitreFileDialog, "getOpenFileName", return_value=("/tmp/custom_wall.png", "Images")) as mock_dialog:
            with patch("src.vitre_shell.services.wallpaper_service.wallpaper_service.set_wallpaper") as mock_set:
                with patch("src.vitre_shell.services.wallpaper_service.wallpaper_service.rescan"):
                    # This must not raise UnboundLocalError
                    view._on_browse_wallpaper()
                    mock_dialog.assert_called_once()
                    args = mock_dialog.call_args[0]
                    # args: (self, title, directory, filter_str)
                    self.assertEqual(args[1], "Duvar Kağıdı Seç")
                    self.assertIn("Resim Dosyaları", args[3])
                    mock_set.assert_called_once_with("/tmp/custom_wall.png")


if __name__ == "__main__":
    unittest.main()

