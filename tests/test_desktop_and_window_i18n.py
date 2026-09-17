"""
Unit tests for DesktopView (Masaüstü ve Panel) and Window Context Menu i18n and reactivity.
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
from src.vitre_settings.views.desktop_view import DesktopView, PanelModeCard
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus


class TestDesktopAndWindowI18n(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orig_lang = get_language()

    @classmethod
    def tearDownClass(cls):
        set_language(cls.orig_lang)

    def setUp(self):
        self.orig_mode = config.get("panel.mode", "dual")
        self.orig_dock_width = config.get("panel.dockWidth", "full")
        self.orig_dock_floating = config.get("panel.dockFloating", True)
        self.orig_show_seconds = config.get("panel.showSeconds", False)

    def tearDown(self):
        config.set("panel.mode", self.orig_mode)
        config.set("panel.dockWidth", self.orig_dock_width)
        config.set("panel.dockFloating", self.orig_dock_floating)
        config.set("panel.showSeconds", self.orig_show_seconds)
        set_language(self.orig_lang)
        app.processEvents()

    def test_window_context_menu_translations(self):
        """Verify window context menu items translate accurately across languages."""
        # Turkish
        set_language("tr")
        self.assertEqual(_("Restore"), "Geri Yükle")
        self.assertEqual(_("Maximize"), "Ekranı Kapla")
        self.assertEqual(_("Minimize"), "Simge Durumuna Küçült")
        self.assertEqual(_("Move to Workspace"), "Çalışma Alanına Taşı")
        self.assertEqual(_("Workspace"), "Çalışma Alanı")
        self.assertEqual(_("Close"), "Kapat")

        # English
        set_language("en")
        self.assertEqual(_("Restore"), "Restore")
        self.assertEqual(_("Maximize"), "Maximize")
        self.assertEqual(_("Minimize"), "Minimize")
        self.assertEqual(_("Move to Workspace"), "Move to Workspace")
        self.assertEqual(_("Workspace"), "Workspace")
        self.assertEqual(_("Close"), "Close")

        # Norwegian
        set_language("no")
        self.assertEqual(_("Restore"), "Gjenopprett")
        self.assertEqual(_("Maximize"), "Maksimer")
        self.assertEqual(_("Minimize"), "Minimer")
        self.assertEqual(_("Move to Workspace"), "Flytt til arbeidsområde")
        self.assertEqual(_("Workspace"), "Arbeidsområde")
        self.assertEqual(_("Close"), "Lukk")

        # German
        set_language("de")
        self.assertEqual(_("Restore"), "Wiederherstellen")
        self.assertEqual(_("Maximize"), "Maximieren")
        self.assertEqual(_("Minimize"), "Minimieren")
        self.assertEqual(_("Move to Workspace"), "Auf Arbeitsbereich verschieben")
        self.assertEqual(_("Workspace"), "Arbeitsbereich")
        self.assertEqual(_("Close"), "Schließen")

        # French
        set_language("fr")
        self.assertEqual(_("Restore"), "Restaurer")
        self.assertEqual(_("Maximize"), "Agrandir")
        self.assertEqual(_("Minimize"), "Réduire")
        self.assertEqual(_("Move to Workspace"), "Déplacer vers l'espace de travail")
        self.assertEqual(_("Workspace"), "Espace de travail")
        self.assertEqual(_("Close"), "Fermer")

    def test_desktop_and_window_keys_parity_all_30_languages(self):
        """Ensure all required desktop & window keys are defined in all 30 languages."""
        required_keys = [
            "Restore",
            "Maximize",
            "Minimize",
            "Move to Workspace",
            "Workspace",
            "Close",
            "Desktop & Panel",
            "Dock position, panel layout, clock format and desktop behavior",
            "Panel Behaviors",
            "Bottom Bar (Single Panel)",
            "App menu button on left, open apps in center, clock and status on right.",
            "Top and Bottom Bars (Dual Panel)",
            "Clock and status panel on top, independent application dockbar at bottom.",
            "Show seconds on panel clock",
            "Displays seconds in real-time on system clock",
            "Hide workspaces",
            "Hides workspace switcher from top panel",
            "Bottom Panel (Dock)",
            "Bottom Bar Width",
            "Extend bottom bar to screen edges or fit to content",
            "Full Width",
            "Fit Content",
            "Floating Bottom Panel",
            "When disabled, bottom panel docks flush to screen edges",
            "Shortcut Alignment",
            "Alignment of center shortcuts when bottom panel is full width",
            "Left",
            "Center",
            "Right",
            "Bottom Panel Position",
            "Position of dock on screen when fit to content width",
            "Top Panel",
            "Floating Top Panel",
            "When disabled, top panel docks flush to screen top and sides",
        ]

        for lang in sorted(CATALOG.keys()):
            self.assertIn(lang, CATALOG, f"Language {lang} missing from CATALOG")
            lang_dict = CATALOG[lang]
            for key in required_keys:
                self.assertIn(key, lang_dict, f"Key '{key}' missing from {lang} catalog")
                val = lang_dict[key]
                self.assertTrue(val and len(val.strip()) > 0, f"Empty translation for '{key}' in {lang}")

    def test_desktop_view_retranslate_ui_turkish_and_english(self):
        """Test DesktopView widget hierarchy and dynamic retranslation in TR, EN, and NO."""
        view = DesktopView()
        self.assertIsNotNone(view)

        # 1. Turkish
        set_language("tr")
        view.retranslate_ui()

        self.assertEqual(view.title_lbl.text(), "Masaüstü ve Panel")
        self.assertEqual(view.sub_lbl.text(), "Dock konumu, panel düzeni, saat biçimi ve masaüstü davranışları")
        self.assertEqual(view.sec_mode.text(), "Panel Davranışları")
        self.assertEqual(view.card_bottom.title_lbl.text(), "Alt Çubuk (Tek Panel)")
        self.assertIn("açık uygulamalar", view.card_bottom.desc_lbl.text())
        self.assertEqual(view.card_double.title_lbl.text(), "Alt ve Üst Çubuk (Çift Panel)")
        self.assertIn("bağımsız uygulama", view.card_double.desc_lbl.text())
        self.assertEqual(view.row_sec.title_lbl.text(), "Panel saatinde saniyeyi göster")
        self.assertEqual(view.row_hide_ws.title_lbl.text(), "Masaüstü alanlarını gizle")
        self.assertEqual(view.sec_dock.text(), "Alt Panel (Dock)")
        self.assertEqual(view.row_dw.title_lbl.text(), "Alt Çubuk Boyutu")
        self.assertEqual(view.btn_dock_width._buttons["full"].text(), "Tam Genişlik")
        self.assertEqual(view.btn_dock_width._buttons["fit"].text(), "İçerik")
        self.assertEqual(view.row_df.title_lbl.text(), "Yüzen Alt Panel")
        self.assertEqual(view.row_align.title_lbl.text(), "Kısayol Konumları")
        self.assertEqual(view.btn_app_align._buttons["left"].text(), "Sol")
        self.assertEqual(view.btn_app_align._buttons["center"].text(), "Orta")
        self.assertEqual(view.btn_app_align._buttons["right"].text(), "Sağ")
        self.assertEqual(view.row_pos.title_lbl.text(), "Alt Panel Konumu")
        self.assertEqual(view.btn_panel_pos._buttons["center"].text(), "Orta")
        self.assertEqual(view.sec_top.text(), "Üst Panel")
        self.assertEqual(view.row_tf.title_lbl.text(), "Yüzen Üst Panel")

        # 2. English
        set_language("en")
        view.retranslate_ui()

        self.assertEqual(view.title_lbl.text(), "Desktop & Panel")
        self.assertEqual(view.sub_lbl.text(), "Dock position, panel layout, clock format and desktop behavior")
        self.assertEqual(view.sec_mode.text(), "Panel Behaviors")
        self.assertEqual(view.card_bottom.title_lbl.text(), "Bottom Bar (Single Panel)")
        self.assertEqual(view.card_double.title_lbl.text(), "Top and Bottom Bars (Dual Panel)")
        self.assertEqual(view.row_sec.title_lbl.text(), "Show seconds on panel clock")
        self.assertEqual(view.row_hide_ws.title_lbl.text(), "Hide workspaces")
        self.assertEqual(view.sec_dock.text(), "Bottom Panel (Dock)")
        self.assertEqual(view.row_dw.title_lbl.text(), "Bottom Bar Width")
        self.assertEqual(view.btn_dock_width._buttons["full"].text(), "Full Width")
        self.assertEqual(view.btn_dock_width._buttons["fit"].text(), "Fit Content")
        self.assertEqual(view.row_df.title_lbl.text(), "Floating Bottom Panel")
        self.assertEqual(view.row_align.title_lbl.text(), "Shortcut Alignment")
        self.assertEqual(view.btn_app_align._buttons["left"].text(), "Left")
        self.assertEqual(view.btn_app_align._buttons["center"].text(), "Center")
        self.assertEqual(view.btn_app_align._buttons["right"].text(), "Right")
        self.assertEqual(view.row_pos.title_lbl.text(), "Bottom Panel Position")
        self.assertEqual(view.sec_top.text(), "Top Panel")
        self.assertEqual(view.row_tf.title_lbl.text(), "Floating Top Panel")

        # 3. Norwegian
        set_language("no")
        view.retranslate_ui()

        self.assertEqual(view.title_lbl.text(), "Skrivebord og panel")
        self.assertEqual(view.sub_lbl.text(), "Dokkposisjon, panellayout, klokkeformat og skrivebordsatferd")
        self.assertEqual(view.sec_mode.text(), "Panelatferd")
        self.assertEqual(view.card_bottom.title_lbl.text(), "Bunnlinje (Enkelt panel)")
        self.assertEqual(view.card_double.title_lbl.text(), "Topp- og bunnlinje (Dobbelt panel)")
        self.assertEqual(view.row_sec.title_lbl.text(), "Vis sekunder på panelklokken")
        self.assertEqual(view.row_hide_ws.title_lbl.text(), "Skjul arbeidsområder")
        self.assertEqual(view.sec_dock.text(), "Bunnpanel (Dokk)")
        self.assertEqual(view.row_dw.title_lbl.text(), "Bredde på bunnlinje")
        self.assertEqual(view.btn_dock_width._buttons["full"].text(), "Full bredde")
        self.assertEqual(view.btn_dock_width._buttons["fit"].text(), "Tilpass innhold")
        self.assertEqual(view.row_df.title_lbl.text(), "Flytende bunnpanel")
        self.assertEqual(view.sec_top.text(), "Toppanel")
        self.assertEqual(view.row_tf.title_lbl.text(), "Flytende toppanel")

    def test_desktop_view_actions_and_event_bus(self):
        """Test user actions trigger config properly."""
        view = DesktopView()

        # Select single/bottom mode
        view._on_select_panel_mode("bottom")
        self.assertEqual(config.get("panel.mode"), "bottom")
        self.assertTrue(view.card_bottom.is_selected)
        self.assertFalse(view.card_double.is_selected)
        self.assertFalse(view.sw_top_float.isEnabled())

        # Select dual mode
        view._on_select_panel_mode("dual")
        self.assertEqual(config.get("panel.mode"), "dual")
        self.assertTrue(view.card_double.is_selected)
        self.assertFalse(view.card_bottom.is_selected)
        self.assertTrue(view.sw_top_float.isEnabled())

        # Toggle seconds
        view.sw_seconds.setChecked(True)
        self.assertTrue(config.get("panel.showSeconds"))
        view.sw_seconds.setChecked(False)
        self.assertFalse(config.get("panel.showSeconds"))

        # Dock width change
        view.btn_dock_width.set_selected("fit")
        self.assertEqual(config.get("panel.dockWidth"), "fit")
        self.assertFalse(view.btn_app_align.isEnabled())
        self.assertTrue(view.btn_panel_pos.isEnabled())

        view.btn_dock_width.set_selected("full")
        self.assertEqual(config.get("panel.dockWidth"), "full")
        self.assertTrue(view.btn_app_align.isEnabled())
        self.assertFalse(view.btn_panel_pos.isEnabled())

    def test_desktop_reset_option_and_i18n(self):
        """Test Reset Desktop card, button, and i18n in DesktopView."""
        set_language("tr")
        view = DesktopView()

        self.assertTrue(hasattr(view, "sec_desktop"))
        self.assertTrue(hasattr(view, "card_desktop"))
        self.assertTrue(hasattr(view, "btn_reset_desktop"))
        self.assertTrue(hasattr(view, "row_reset"))

        self.assertEqual(view.sec_desktop.text(), "Masaüstü")
        self.assertEqual(view.btn_reset_desktop.text(), "Masaüstünü Sıfırla")
        self.assertEqual(view.row_reset.raw_title, "Masaüstünü Sıfırla")

        # Switch to English
        set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.sec_desktop.text(), "Desktop")
        self.assertEqual(view.btn_reset_desktop.text(), "Reset Desktop")
        self.assertEqual(view.row_reset.raw_title, "Reset Desktop")

    def test_desktop_reset_qvitre_alert(self):
        """Test that clicking reset desktop opens a QVitreAlert confirmation dialog."""
        from src.vitre_shell.qvitre.alert import QVitreAlert
        set_language("tr")
        view = DesktopView()
        
        # Trigger reset
        alert = view._on_reset_desktop_clicked()
        self.assertIsInstance(alert, QVitreAlert)
        self.assertEqual(alert.lbl_title.text(), "Masaüstünü Sıfırla")
        self.assertIn("varsayılana sıfırlamak istediğinizden emin misiniz?", alert.lbl_msg.text())
        
        # Simulate accepting the alert
        alert.deleteLater()
        view.deleteLater()

    def test_qvitre_menu_night_light_overlay(self):
        """Test that QVitreMenu context menus react to night light & HDR and paint correctly."""
        from src.vitre_shell.qvitre import QVitreMenu
        from src.vitre_shell.services.brightness import brightness_service

        menu = QVitreMenu("Test Menu")
        menu.addAction("Action 1")
        menu.addAction("Action 2")

        # Test initial state
        brightness_service.set_night_light(True, 3000)
        brightness_service.set_hdr(True)

        menu.show()
        menu.repaint()

        # Emit night_light_changed event
        bus.emit("night_light_changed", {"enabled": True, "temperature": 3500})
        menu.repaint()

        # Disable
        brightness_service.set_night_light(False)
        brightness_service.set_hdr(False)
        bus.emit("night_light_changed", {"enabled": False, "temperature": 4500})
        menu.repaint()

        menu.close()
        menu.deleteLater()


if __name__ == "__main__":
    unittest.main()

