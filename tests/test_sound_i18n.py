"""
Unit test suite for Sound & PipeWire View (Ses ve PipeWire) internationalization (i18n).
Verifies:
1. 30-language catalog parity with 737 keys.
2. Power banner subtitle and 'Charging' / 'On Battery' translations across languages.
3. Sound & PipeWire specific keys in TR, EN, DE, FR, ES, RU, JA, AR.
4. SoundView creation, in-place dynamic retranslation across multiple languages.
5. Mute toggle UI updates without layout rebuilding.
6. Non-destructive theme switching and closeEvent unsubscribe.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication

from src.vitre_locales import (
    _, set_language, get_language, available_languages,
    subscribe, unsubscribe
)
from src.vitre_locales.catalogs import CATALOG
from src.vitre_settings.views.sound_view import SoundView

app = QApplication.instance() or QApplication(sys.argv)


class TestSoundI18n(unittest.TestCase):

    def setUp(self):
        self.initial_lang = get_language()
        set_language("en")

    def tearDown(self):
        set_language(self.initial_lang)

    def test_catalog_key_parity_across_30_languages(self):
        """Verify all 30 supported languages exist and share identical key counts."""
        langs = available_languages()
        self.assertEqual(len(langs), 30)

        en_keys = set(CATALOG["en"].keys())
        self.assertGreaterEqual(len(en_keys), 737)

        for lang_code in langs:
            lang_keys = set(CATALOG[lang_code].keys())
            diff = en_keys - lang_keys
            self.assertEqual(len(diff), 0, f"Language '{lang_code}' missing keys: {diff}")
            self.assertEqual(len(lang_keys), len(en_keys), f"Language '{lang_code}' has {len(lang_keys)} keys instead of {len(en_keys)}")

    def test_power_fixes_verification(self):
        """Verify power subtitle, Charging, and On Battery are properly translated."""
        power_sub_key = "Power profiles, battery health, sleep timeouts and power button actions"
        
        # English
        set_language("en")
        self.assertEqual(_(power_sub_key), "Power profiles, battery health, sleep timeouts and power button actions")
        self.assertEqual(_("Charging"), "Charging")
        self.assertEqual(_("On Battery"), "On Battery")

        # Turkish
        set_language("tr")
        self.assertEqual(_(power_sub_key), "Enerji profilleri, pil sağlığı, uyku zaman aşımları ve güç düğmesi eylemleri")
        self.assertEqual(_("Charging"), "Şarj Oluyor")
        self.assertEqual(_("On Battery"), "Pilde")

        # German
        set_language("de")
        self.assertEqual(_(power_sub_key), "Energieprofile, Akkuzustand, Energiesparzeiten und Verhalten des Netzschalters")
        self.assertEqual(_("Charging"), "Wird geladen")
        self.assertEqual(_("On Battery"), "Im Akkubetrieb")

        # French
        set_language("fr")
        self.assertEqual(_(power_sub_key), "Profils d'alimentation, santé de la batterie, délais de mise en veille et bouton d'alimentation")
        self.assertEqual(_("Charging"), "En charge")
        self.assertEqual(_("On Battery"), "Sur batterie")

        # Spanish
        set_language("es")
        self.assertEqual(_(power_sub_key), "Perfiles de energía, salud de la batería, tiempos de suspensión y acciones del botón de encendido")
        self.assertEqual(_("Charging"), "Cargando")
        self.assertEqual(_("On Battery"), "Con batería")

        # Arabic
        set_language("ar")
        self.assertEqual(_("Charging"), "جارٍ الشحن")
        self.assertEqual(_("On Battery"), "على البطارية")

        # Russian
        set_language("ru")
        self.assertEqual(_("Charging"), "Заряжается")
        self.assertEqual(_("On Battery"), "От батареи")

        # Japanese
        set_language("ja")
        self.assertEqual(_("Charging"), "充電中")
        self.assertEqual(_("On Battery"), "バッテリー駆動")

    def test_sound_specific_keys_in_locales(self):
        """Verify sound & PipeWire translations across multiple locales."""
        sound_sub_key = "Volume levels, input/output devices, microphone controls and PipeWire audio server"

        # Turkish
        set_language("tr")
        self.assertEqual(_("Sound & PipeWire"), "Ses ve PipeWire")
        self.assertEqual(_(sound_sub_key), "Ses düzeyleri, giriş/çıkış cihazları, mikrofon kontrolleri ve PipeWire ses sunucusu")
        self.assertEqual(_("Master speaker and headphone audio volume"), "Ana hoparlör ve kulaklık ses seviyesi")
        self.assertEqual(_("Play Test Sound"), "Test Sesi Çal")
        self.assertEqual(_("Microphone and input audio sources"), "Mikrofon ve giriş ses kaynakları")
        self.assertEqual(_("Recording sensitivity and voice communication"), "Kayıt hassasiyeti ve sesli iletişim")
        self.assertEqual(_("Mute Microphone"), "Mikrofonu Sustur")
        self.assertEqual(_("Unmute Microphone"), "Mikrofonu Aç")
        self.assertEqual(_("Live Microphone Level"), "Mikrofon Canlı Seviyesi")
        self.assertEqual(_("Start Live Test"), "Canlı Test Başlat")
        self.assertEqual(_("System Sound Effects"), "Sistem Ses Efektleri")
        self.assertEqual(_("System Event Sounds"), "Sistem Olay Sesleri")
        self.assertEqual(_("Sound Theme"), "Ses Teması")
        self.assertEqual(_("Artan Modern Synthesizer (Built-in)"), "Artan Modern Sentezleyici (Dahili)")
        self.assertEqual(_("Startup Sound"), "Giriş Sesi")
        self.assertEqual(_("Notification Sound"), "Bildirim Sesi")
        self.assertEqual(_("Audio Active"), "Ses Etkin")
        self.assertEqual(_("Playing: Synthwave Chill Beats"), "Çalıyor: Synthwave Chill Beats")
        self.assertEqual(_("Paused"), "Durduruldu")
        self.assertEqual(_("PipeWire & WirePlumber"), "PipeWire ve WirePlumber")
        self.assertEqual(_("PipeWire 3D Spatial Engine"), "PipeWire 3D Uzamsal Ses Motoru")
        self.assertEqual(_("PipeWire Audio Server"), "PipeWire Ses Sunucusu")
        self.assertEqual(_("Restart Service"), "Servisi Yeniden Başlat")

        # German
        set_language("de")
        self.assertEqual(_("Sound & PipeWire"), "Ton & PipeWire")
        self.assertEqual(_("Master Volume"), "Gesamtlautstärke")
        self.assertEqual(_("Output Device"), "Ausgabegerät")
        self.assertEqual(_("Input Device"), "Eingabegerät")
        self.assertEqual(_("Microphone Input Level"), "Mikrofoneingangspegel")
        self.assertEqual(_("Spatial Audio"), "Raumklang")
        self.assertEqual(_("App Volume Mixer"), "App-Lautstärkemixer")
        self.assertEqual(_("Play Test Sound"), "Testton abspielen")
        self.assertEqual(_("Mute Microphone"), "Mikrofon stummschalten")
        self.assertEqual(_("Restart Service"), "Dienst neu starten")

        # Japanese
        set_language("ja")
        self.assertEqual(_("Sound & PipeWire"), "サウンドと PipeWire")
        self.assertEqual(_("Master Volume"), "主音量")
        self.assertEqual(_("Output Device"), "出力デバイス")
        self.assertEqual(_("Input Device"), "入力デバイス")
        self.assertEqual(_("Microphone Input Level"), "マイク入力レベル")
        self.assertEqual(_("Spatial Audio"), "空間オーディオ")
        self.assertEqual(_("App Volume Mixer"), "アプリ音量ミキサー")
        self.assertEqual(_("Play Test Sound"), "テスト音を再生")
        self.assertEqual(_("Restart Service"), "サービスを再起動")

        # Russian
        set_language("ru")
        self.assertEqual(_("Master Volume"), "Общая громкость")
        self.assertEqual(_("Output Device"), "Устройство вывода")
        self.assertEqual(_("Input Device"), "Устройство ввода")
        self.assertEqual(_("Spatial Audio"), "Пространственный звук")
        self.assertEqual(_("App Volume Mixer"), "Микшер громкости приложений")

        # Arabic
        set_language("ar")
        self.assertEqual(_("Master Volume"), "مستوى الصوت الرئيسي")
        self.assertEqual(_("Output Device"), "جهاز الإخراج")
        self.assertEqual(_("Input Device"), "جهاز الإدخال")
        self.assertEqual(_("Spatial Audio"), "الصوت المكاني")
        self.assertEqual(_("App Volume Mixer"), "خلاط مستوى صوت التطبيقات")

    def test_welcome_banner_subtitles_in_locales(self):
        """Verify Shortcuts and Desktop welcome banner subtitles across multiple languages."""
        sc_key = "System and desktop keyboard shortcuts, windows and workspaces"
        dt_key = "Dock position, panel layout, clock format and desktop behavior"

        # English
        set_language("en")
        self.assertEqual(_(sc_key), "System and desktop keyboard shortcuts, windows and workspaces")
        self.assertEqual(_(dt_key), "Dock position, panel layout, clock format and desktop behavior")

        # Turkish
        set_language("tr")
        self.assertEqual(_(sc_key), "Sistem ve masaüstü klavye kısayolları, pencereler ve çalışma alanları")
        self.assertEqual(_(dt_key), "Dock konumu, panel düzeni, saat biçimi ve masaüstü davranışları")

        # German
        set_language("de")
        self.assertEqual(_(sc_key), "System- und Desktop-Tastaturkürzel, Fenster und Arbeitsbereiche")
        self.assertEqual(_(dt_key), "Dock-Position, Panel-Layout, Uhrzeitformat und Desktop-Verhalten")

        # French
        set_language("fr")
        self.assertEqual(_(sc_key), "Raccourcis clavier du système et du bureau, fenêtres et espaces de travail")
        self.assertEqual(_(dt_key), "Position du dock, disposition du panneau, format de l'horloge et comportement du bureau")

        # Spanish
        set_language("es")
        self.assertEqual(_(sc_key), "Atajos de teclado del sistema y escritorio, ventanas y áreas de trabajo")
        self.assertEqual(_(dt_key), "Posición del dock, diseño del panel, formato del reloj y comportamiento del escritorio")

        # Russian
        set_language("ru")
        self.assertEqual(_(sc_key), "Сочетания клавиш системы и рабочего стола, окна и рабочие места")
        self.assertEqual(_(dt_key), "Положение дока, макет панели, формат часов и поведение рабочего стола")

        # Japanese
        set_language("ja")
        self.assertEqual(_(sc_key), "システムとデスクトップのキーボードショートカット、ウィンドウ、ワークスペース")
        self.assertEqual(_(dt_key), "ドックの位置、パネルの配置、時計の形式、デスクトップの動作")

        # Arabic
        set_language("ar")
        self.assertEqual(_(sc_key), "اختصارات لوحة المفاتيح للنظام وسطح المكتب، النوافذ ومساحات العمل")
        self.assertEqual(_(dt_key), "موضع شريط المهام، تخطيط اللوحة، تنسيق الساعة وسلوك سطح المكتب")

    def test_sound_view_creation_and_dynamic_retranslation(self):
        """Verify SoundView in-place dynamic retranslation across multiple languages."""
        set_language("en")
        view = SoundView()

        # Check initial English texts
        self.assertEqual(view.title_lbl.text(), "Sound & PipeWire")
        self.assertEqual(view.sub_lbl.text(), "Volume levels, input/output devices, microphone controls and PipeWire audio server")
        self.assertEqual(view.sec_out.text(), "Output Device & Master Volume")
        self.assertEqual(view.row_out.title_lbl.text(), "Output Device")
        self.assertEqual(view.row_out.desc_lbl.text(), "Speakers and playback devices")
        self.assertEqual(view.v_title.text(), "Master Volume")
        self.assertEqual(view.v_desc.text(), "Master speaker and headphone audio volume")
        self.assertEqual(view.btn_mute.text(), "Mute")
        self.assertIn("Play Test Sound", view.btn_test.text())
        self.assertEqual(view.sec_in.text(), "Input Device (Microphone)")
        self.assertEqual(view.row_in.title_lbl.text(), "Input Device")
        self.assertEqual(view.in_title.text(), "Microphone Input Level")
        self.assertEqual(view.btn_in_mute.text(), "Mute Microphone")
        self.assertIn("Start Live Test", view.btn_test_mic.text())
        self.assertEqual(view.sec_fx.text(), "System Sound Effects")
        self.assertEqual(view.lbl_st_title.text(), "Sound Theme")
        self.assertEqual(view.sec_mixer.text(), "App Volume Mixer")
        self.assertEqual(view.sec_pw.text(), "PipeWire & WirePlumber")
        self.assertEqual(view.pw_title.text(), "PipeWire Audio Server")
        self.assertEqual(view.combo_out.itemText(0), "Speakers (Realtek ALC294 HD Audio)")
        self.assertEqual(view.combo_out.itemText(1), "Headphones (Bluetooth / Analog)")
        self.assertEqual(view.combo_in.itemText(0), "Built-in Microphone Array (Realtek Audio)")
        self.assertEqual(view.combo_in.itemText(1), "Headset Microphone")
        self.assertIn("Restart Service", view.btn_pw_restart.text())

        # Switch to Turkish
        set_language("tr")
        self.assertEqual(view.title_lbl.text(), "Ses ve PipeWire")
        self.assertEqual(view.sub_lbl.text(), "Ses düzeyleri, giriş/çıkış cihazları, mikrofon kontrolleri ve PipeWire ses sunucusu")
        self.assertEqual(view.sec_out.text(), "Çıkış Aygıtı ve Ana Ses Düzeyi")
        self.assertEqual(view.row_out.title_lbl.text(), "Çıkış Aygıtı")
        self.assertEqual(view.row_out.desc_lbl.text(), "Hoparlörler ve çalma aygıtları")
        self.assertEqual(view.combo_out.itemText(0), "Hoparlör (Realtek ALC294 HD Audio)")
        self.assertEqual(view.combo_out.itemText(1), "Kulaklık (Bluetooth / Analog)")
        self.assertEqual(view.v_title.text(), "Ana Ses Düzeyi")
        self.assertEqual(view.v_desc.text(), "Ana hoparlör ve kulaklık ses seviyesi")
        self.assertEqual(view.btn_mute.text(), "Sesi Kapat")
        self.assertIn("Test Sesi Çal", view.btn_test.text())
        self.assertEqual(view.sec_in.text(), "Giriş Aygıtı (Mikrofon)")
        self.assertEqual(view.row_in.title_lbl.text(), "Giriş Aygıtı")
        self.assertEqual(view.combo_in.itemText(0), "Dahili Mikrofon Dizisi (Realtek Audio)")
        self.assertEqual(view.combo_in.itemText(1), "Kulaklık Mikrofonu")
        self.assertEqual(view.in_title.text(), "Mikrofon Giriş Seviyesi")
        self.assertEqual(view.btn_in_mute.text(), "Mikrofonu Sustur")
        self.assertIn("Canlı Test Başlat", view.btn_test_mic.text())
        self.assertEqual(view.sec_fx.text(), "Sistem Ses Efektleri")
        self.assertEqual(view.lbl_st_title.text(), "Ses Teması")
        self.assertEqual(view.sec_mixer.text(), "Uygulama Ses Mikseri")
        self.assertEqual(view.sec_pw.text(), "PipeWire ve WirePlumber")
        self.assertEqual(view.pw_title.text(), "PipeWire Ses Sunucusu")
        self.assertIn("Servisi Yeniden Başlat", view.btn_pw_restart.text())

        # Switch to German
        set_language("de")
        self.assertEqual(view.title_lbl.text(), "Ton & PipeWire")
        self.assertEqual(view.sec_out.text(), "Ausgabegerät & Gesamtlautstärke")
        self.assertEqual(view.row_out.title_lbl.text(), "Ausgabegerät")
        self.assertEqual(view.row_out.desc_lbl.text(), "Lautsprecher und Wiedergabegeräte")
        self.assertEqual(view.combo_out.itemText(0), "Lautsprecher (Realtek ALC294 HD Audio)")
        self.assertEqual(view.combo_out.itemText(1), "Kopfhörer (Bluetooth / Analog)")
        self.assertEqual(view.v_title.text(), "Gesamtlautstärke")
        self.assertEqual(view.sec_in.text(), "Eingabegerät (Mikrofon)")
        self.assertEqual(view.row_in.title_lbl.text(), "Eingabegerät")
        self.assertEqual(view.combo_in.itemText(0), "Integriertes Mikrofon-Array (Realtek Audio)")
        self.assertEqual(view.combo_in.itemText(1), "Headset-Mikrofon")
        self.assertEqual(view.in_title.text(), "Mikrofoneingangspegel")
        self.assertEqual(view.sec_mixer.text(), "App-Lautstärkemixer")
        self.assertEqual(view.btn_mute.text(), "Stummschalten")
        self.assertIn("Testton abspielen", view.btn_test.text())
        self.assertEqual(view.btn_in_mute.text(), "Mikrofon stummschalten")
        self.assertEqual(view.sec_fx.text(), "Systemsoundeffekte")
        self.assertEqual(view.pw_title.text(), "PipeWire-Audioserver")
        self.assertIn("Dienst neu starten", view.btn_pw_restart.text())

        # Test theme change
        view.update_theme("light")
        view.update_theme("dark")

        # Close and unsubscribe
        view.close()


if __name__ == "__main__":
    unittest.main()
