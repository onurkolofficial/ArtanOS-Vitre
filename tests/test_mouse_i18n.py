"""
Unit tests for Mouse & Touchpad (Fare ve Dokunmatik Alan) view localization (i18n).
Verifies:
1. 30-language catalog key parity (all 623 keys).
2. Mouse & Touchpad translations in Turkish, English, and Norwegian.
3. MouseView UI instantiation, live in-place retranslation, and non-destructive theme updating.
4. InteractiveMouseTestWidget translation texts.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication

from src.vitre_locales import _, set_language, get_language
from src.vitre_locales.catalogs import CATALOG

_app = QApplication.instance()
if _app is None:
    _app = QApplication(sys.argv)


class TestMouseAndTouchpadI18n(unittest.TestCase):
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

    def test_mouse_translations_in_multiple_languages(self):
        """Verify mouse & touchpad terms in Turkish, English, and Norwegian."""
        # Turkish
        set_language("tr")
        self.assertEqual(_("Mouse & Touchpad"), "Fare ve Dokunmatik Alan")
        self.assertEqual(_("Mouse sensitivity, touchpad control and connected pointing devices"), "Fare hassasiyeti, dokunmatik alan kontrolü ve bağlı işaretçi aygıtları")
        self.assertEqual(_("Connected Pointing Devices"), "Bağlı Fare ve İşaretçi Aygıtları")
        self.assertEqual(_("Mouse Sensitivity & Settings"), "Fare Ayarları ve Hassasiyeti")
        self.assertEqual(_("Pointer Speed & Mouse Sensitivity"), "İmleç Hızı ve Fare Hassasiyeti")
        self.assertEqual(_("Primary Button"), "Birincil Düğme")
        self.assertEqual(_("Left (Right-handed)"), "Sol (Sağlak)")
        self.assertEqual(_("Right (Left-handed)"), "Sağ (Solak)")
        self.assertEqual(_("Natural Scrolling"), "Doğal Kaydırma")
        self.assertEqual(_("Pointer Acceleration"), "İmleç İvmelenmesi")
        self.assertEqual(_("Double-Click Speed"), "Çift Tıklama Hızı")
        self.assertEqual(_("Touchpad"), "Dokunmatik Alan")
        self.assertEqual(_("Enable Touchpad"), "Dokunmatik Alanı Etkinleştir")
        self.assertEqual(_("Touchpad Sensitivity"), "Dokunmatik Alan Hassasiyeti")
        self.assertEqual(_("Tap to Click"), "Dokunarak Tıklama")
        self.assertEqual(_("Disable Touchpad While Typing"), "Yazarken Dokunmatik Alanı Kapat")
        self.assertEqual(_("Scrolling Method"), "Kaydırma Yöntemi")
        self.assertEqual(_("Two Fingers"), "İki Parmakla")
        self.assertEqual(_("Edge Scrolling"), "Kenardan Kaydırma")
        self.assertEqual(_("System Cursor & App Launch Animation"), "Sistem Fare İşaretçisi ve Açılış Animasyonu")
        self.assertEqual(_("Cursor Theme"), "İşaretçi Teması")
        self.assertEqual(_("Cursor Size"), "İşaretçi Boyutu")
        self.assertEqual(_("App Launch Spinning Cursor"), "Uygulama Açılışında Dönen İşaretçi")
        self.assertEqual(_("Interactive Test Area"), "Sınama ve Test Alanı")
        self.assertEqual(_("No Click"), "Tıklama Yok")
        self.assertEqual(_("Double-Click!"), "Çift Tıklama!")

        # Norwegian
        set_language("no")
        self.assertEqual(_("Mouse & Touchpad"), "Mus og styrepute")
        self.assertEqual(_("Mouse sensitivity, touchpad control and connected pointing devices"), "Musfølsomhet, pekeplatekontroll og tilkoblede pekeenheter")
        self.assertEqual(_("Connected Pointing Devices"), "Tilkoblede pekeenheter")
        self.assertEqual(_("Mouse Sensitivity & Settings"), "Musfølsomhet og innstillinger")
        self.assertEqual(_("Pointer Speed & Mouse Sensitivity"), "Pekerhastighet og musfølsomhet")
        self.assertEqual(_("Primary Button"), "Primærknapp")
        self.assertEqual(_("Left (Right-handed)"), "Venstre (Høyrehendt)")
        self.assertEqual(_("Right (Left-handed)"), "Høyre (Venstrehendt)")
        self.assertEqual(_("Natural Scrolling"), "Naturlig rulling")
        self.assertEqual(_("Pointer Acceleration"), "Pekerakselerasjon")
        self.assertEqual(_("Double-Click Speed"), "Dobbeltklikkhastighet")
        self.assertEqual(_("Touchpad"), "Styrepute")
        self.assertEqual(_("Enable Touchpad"), "Aktiver styrepute")
        self.assertEqual(_("Touchpad Sensitivity"), "Følsomhet for pekeplate")
        self.assertEqual(_("Tap to Click"), "Trykk for å klikke")
        self.assertEqual(_("Scrolling Method"), "Rullemetode")
        self.assertEqual(_("Two Fingers"), "To fingre")
        self.assertEqual(_("Edge Scrolling"), "Kant-rulling")
        self.assertEqual(_("System Cursor & App Launch Animation"), "Systempeker og oppstartsanimasjon")
        self.assertEqual(_("Cursor Theme"), "Pekertema")
        self.assertEqual(_("Cursor Size"), "Pekerstørrelse")
        self.assertEqual(_("Interactive Test Area"), "Interaktivt testområde")
        self.assertEqual(_("No Click"), "Ingen klikk")
        self.assertEqual(_("Double-Click!"), "Dobbeltklikk!")

        # English
        set_language("en")
        self.assertEqual(_("Mouse & Touchpad"), "Mouse & Touchpad")
        self.assertEqual(_("Primary Button"), "Primary Button")
        self.assertEqual(_("Interactive Test Area"), "Interactive Test Area")

    def test_mouse_view_ui_retranslation_and_theme(self):
        """Verify MouseView widget dynamic in-place retranslation and theme switching."""
        from src.vitre_settings.views.mouse_view import MouseView

        set_language("tr")
        view = MouseView()

        # Check Turkish initial texts
        self.assertEqual(view.title_lbl.text(), "Fare ve Dokunmatik Alan")
        self.assertEqual(view.sub_lbl.text(), "Fare hassasiyeti, dokunmatik alan kontrolü ve bağlı işaretçi aygıtları")
        self.assertEqual(view.sec_devices.text(), "Bağlı Fare ve İşaretçi Aygıtları")
        self.assertIn("Algıla", view.btn_refresh.text())
        self.assertEqual(view.sec_mouse.text(), "Fare Ayarları ve Hassasiyeti")
        self.assertEqual(view.s_title.text(), "İmleç Hızı ve Fare Hassasiyeti")
        self.assertEqual(view.row_primary.title_lbl.text(), "Birincil Düğme")
        self.assertEqual(view.row_mouse_nat.title_lbl.text(), "Doğal Kaydırma")
        self.assertEqual(view.sec_touchpad.text(), "Dokunmatik Alan")
        self.assertEqual(view.row_tp_master.title_lbl.text(), "Dokunmatik Alanı Etkinleştir")
        self.assertEqual(view.tps_title.text(), "Dokunmatik Alan Hassasiyeti")
        self.assertEqual(view.row_tap.title_lbl.text(), "Dokunarak Tıklama")
        self.assertEqual(view.sec_cursor.text(), "Sistem Fare İşaretçisi ve Açılış Animasyonu")
        self.assertEqual(view.row_cur_theme.title_lbl.text(), "İşaretçi Teması")
        self.assertEqual(view.cur_size_title.text(), "İşaretçi Boyutu")
        self.assertEqual(view.row_launch.title_lbl.text(), "Uygulama Açılışında Dönen İşaretçi")
        self.assertEqual(view.sec_test.text(), "Sınama ve Test Alanı")

        # Switch to Norwegian
        set_language("no")
        view.retranslate_ui("no")

        self.assertEqual(view.title_lbl.text(), "Mus og styrepute")
        self.assertEqual(view.sub_lbl.text(), "Musfølsomhet, pekeplatekontroll og tilkoblede pekeenheter")
        self.assertEqual(view.sec_devices.text(), "Tilkoblede pekeenheter")
        self.assertIn("Oppdag", view.btn_refresh.text())
        self.assertEqual(view.sec_mouse.text(), "Musfølsomhet og innstillinger")
        self.assertEqual(view.s_title.text(), "Pekerhastighet og musfølsomhet")
        self.assertEqual(view.row_primary.title_lbl.text(), "Primærknapp")
        self.assertEqual(view.row_mouse_nat.title_lbl.text(), "Naturlig rulling")
        self.assertEqual(view.sec_touchpad.text(), "Styrepute")
        self.assertEqual(view.row_tp_master.title_lbl.text(), "Aktiver styrepute")
        self.assertEqual(view.tps_title.text(), "Følsomhet for pekeplate")
        self.assertEqual(view.row_tap.title_lbl.text(), "Trykk for å klikke")
        self.assertEqual(view.sec_cursor.text(), "Systempeker og oppstartsanimasjon")
        self.assertEqual(view.row_cur_theme.title_lbl.text(), "Pekertema")
        self.assertEqual(view.cur_size_title.text(), "Pekerstørrelse")
        self.assertEqual(view.sec_test.text(), "Interaktivt testområde")

        # Switch to English
        set_language("en")
        view.retranslate_ui("en")

        self.assertEqual(view.title_lbl.text(), "Mouse & Touchpad")
        self.assertEqual(view.sec_devices.text(), "Connected Pointing Devices")
        self.assertIn("Detect", view.btn_refresh.text())
        self.assertEqual(view.sec_mouse.text(), "Mouse Sensitivity & Settings")
        self.assertEqual(view.sec_touchpad.text(), "Touchpad")
        self.assertEqual(view.sec_test.text(), "Interactive Test Area")

        # Test live theme updates
        view.update_theme("light")
        view.update_theme("dark")

    def test_bluetooth_non_latin_translations(self):
        """Verify Bluetooth translates to native alphabets in ja, ru, sr, and ky."""
        set_language("ja")
        self.assertEqual(_("Bluetooth"), "ブルートゥース")

        set_language("ru")
        self.assertEqual(_("Bluetooth"), "Блютуз")

        set_language("sr")
        self.assertEqual(_("Bluetooth"), "Блутут")

        set_language("ky")
        self.assertEqual(_("Bluetooth"), "Блютуз")

    def test_mouse_translations_in_japanese_serbian_kyrgyz(self):
        """Verify mouse & pointer translations in ja, sr, ky, ru."""
        # Japanese (ja)
        set_language("ja")
        self.assertEqual(_("Mouse & Touchpad"), "マウスとタッチパッド")
        self.assertEqual(_("Pointer Speed & Mouse Sensitivity"), "ポインターの速度とマウスの感度")
        self.assertEqual(_("Adaptive (Recommended)"), "アダプティブ（推奨）")
        self.assertEqual(_("Enable Touchpad"), "タッチパッドを有効にする")
        self.assertEqual(_("Interactive Test Area"), "インタラクティブテストエリア")
        self.assertEqual(_("App Launch Spinning Cursor"), "アプリ起動スピニングカーソル")

        # Serbian Cyrillic (sr)
        set_language("sr")
        self.assertEqual(_("Mouse & Touchpad"), "Миш и тачпед")
        self.assertEqual(_("Pointer Speed & Mouse Sensitivity"), "Брзина показивача и осетљивост миша")
        self.assertEqual(_("Adaptive (Recommended)"), "Прилагодљиво (препоручено)")
        self.assertEqual(_("Enable Touchpad"), "Омогући тачпед")
        self.assertEqual(_("Interactive Test Area"), "Интерактивна област за тестирање")
        self.assertEqual(_("App Launch Spinning Cursor"), "Ротирајући курсор при покретању апликације")

        # Kyrgyz Cyrillic (ky)
        set_language("ky")
        self.assertEqual(_("Mouse & Touchpad"), "Чычкан жана тачпад")
        self.assertEqual(_("Pointer Speed & Mouse Sensitivity"), "Көрсөткүч ылдамдыгы жана чычкандын сезгичтиги")
        self.assertEqual(_("Adaptive (Recommended)"), "Ыңгайлашма (сунушталат)")
        self.assertEqual(_("Enable Touchpad"), "Тачпадды күйгүзүү")
        self.assertEqual(_("Interactive Test Area"), "Интерактивдүү текшерүү аймагы")
        self.assertEqual(_("App Launch Spinning Cursor"), "Колдонмо иштетүүдө айлануучу курсор")

        # Russian (ru)
        set_language("ru")
        self.assertEqual(_("Vitre Light Aero"), "Vitre Light Aero (светлый)")

    def test_all_languages_mouse_coverage(self):
        """Verify that all 68 mouse/touchpad/cursor keys are properly translated across all 30 languages."""
        keys = [
            'Detect', 'Display resolution, refresh rate, scaling and multi-monitor layout',
            'Mouse sensitivity, touchpad control and connected pointing devices',
            'No connected mouse or touchpad devices found.', 'Unknown Device', 'Interface: {bus}',
            'Mouse Sensitivity & Settings', 'Pointer Speed & Mouse Sensitivity',
            'Movement speed and responsiveness of the mouse cursor on screen',
            'Main button used for primary click and selection', 'Left (Right-handed)', 'Right (Left-handed)',
            'Scroll page content in the natural direction when moving the mouse wheel',
            'Dynamically increases cursor travel distance during fast hand movements',
            'Adaptive (Recommended)', 'Flat (Linear)',
            'Maximum delay allowed between two clicks to register as a double-click',
            'Turn built-in touchpad and multi-finger gestures on or off', 'Touchpad Sensitivity',
            'Sensitivity of finger glide tracking on touchpad surface',
            'Tap surface with single finger to click instead of physical press',
            'Content follows finger motion direction during two-finger scrolling',
            'Prevent unintentional palm touches from moving the cursor while typing',
            'Automatically turn off touchpad when USB or Bluetooth mouse is connected',
            'Scrolling Method', 'Gesture used to scroll pages and windows', 'Two Fingers',
            'Edge Scrolling', 'System Cursor & App Launch Animation', 'Cursor Theme',
            'Vector pointer style for desktop and application windows', 'Vitre Dark Aero (Default)',
            'Vitre Light Aero', 'Vitre White Glass', 'Vitre Black Glass', 'Cursor Size',
            'Pixel size of mouse cursor displayed on screen (20px - 48px)',
            'App Launch Spinning Cursor',
            'Display elegant 60 FPS spinning cursor ring while launching apps',
            'Test Launch Animation (2.8s)', 'App Launch Test',
            'Test the live spinning animation beside the mouse cursor',
            'Click, double-click mouse buttons or scroll the wheel to test.', 'No Click',
            'Left Click', 'Right Click', 'Middle Click', 'Waiting for Double-Click',
            'Double-Click!', 'Scroll Up', 'Scroll Down', 'Double-Click Speed', 'Pointer Acceleration',
            'Enable Touchpad', 'Tap to Click', 'Natural Scrolling', 'Touchpad', 'Primary Button',
            'Connected Pointing Devices', 'Interactive Test Area', 'Disable Touchpad While Typing',
            'Disable Touchpad when External Mouse is Connected', 'Disabled', 'Active', 'Connected',
            'Battery: {pct}%', 'Mouse & Touchpad', 'Mouse sensitivity, Touchpad, USB pointers'
        ]
        for lang in CATALOG.keys():
            if lang == "en":
                continue
            for k in keys:
                self.assertIn(k, CATALOG[lang], f"Key {k} missing in {lang}")
                self.assertNotEqual(
                    CATALOG[lang][k],
                    CATALOG["en"][k],
                    f"Key '{k}' is untranslated in language '{lang}' (value: '{CATALOG[lang][k]}')"
                )


if __name__ == "__main__":
    unittest.main()
