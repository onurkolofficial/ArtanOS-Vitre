"""
Unit tests for IconsView, SvgIconHelper theme switching, and live icon reactivity.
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

from src.vitre_settings.views.icons_view import IconsView, IconPackCard
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.widgets import DesktopShortcutItem, DockAppButton


class TestIconsViewAndThemes(unittest.TestCase):
    def setUp(self):
        # Save original config theme
        self.orig_theme = config.get("theme.iconTheme", "vitre-default")
        self.orig_size = config.get("desktop.iconSize", 44)
        self.orig_home = config.get("desktop.showHome", True)
        self.orig_trash = config.get("desktop.showTrash", True)
        SvgIconHelper._current_theme = "vitre-default"

    def tearDown(self):
        # Restore original settings
        SvgIconHelper.set_theme(self.orig_theme)
        config.set("theme.iconTheme", self.orig_theme)
        config.set("desktop.iconSize", self.orig_size)
        config.set("desktop.showHome", self.orig_home)
        config.set("desktop.showTrash", self.orig_trash)
        app.processEvents()

    def test_available_themes(self):
        themes = SvgIconHelper.get_available_themes()
        theme_ids = [t["id"] for t in themes]
        self.assertIn("vitre-default", theme_ids)
        self.assertIn("vitre-neon", theme_ids)
        self.assertIn("vitre-pastel", theme_ids)

        data = SvgIconHelper.get_theme_data("vitre-neon")
        self.assertEqual(data["name"], "Vitre Neon")
        self.assertIn("colors", data)

    def test_system_icon_themes_scan(self):
        sys_themes = SvgIconHelper.get_installed_system_icon_themes()
        self.assertIsInstance(sys_themes, list)
        self.assertGreater(len(sys_themes), 0)
        sys_ids = [st["id"] for st in sys_themes]
        self.assertTrue(any(sid in sys_ids for sid in ["system:hicolor", "system:Adwaita", "system:Breeze", "system:Papirus", "system:Yaru"]))

    def test_icons_view_creation_and_layout(self):
        view = IconsView()
        self.assertIsNotNone(view)
        self.assertEqual(len(view.pack_cards), 3)
        self.assertIn("vitre-default", view.pack_cards)
        self.assertIn("vitre-neon", view.pack_cards)
        self.assertIn("vitre-pastel", view.pack_cards)
        self.assertIsNotNone(view.combo_sys)
        self.assertIsNotNone(view.combo_size)
        self.assertIsNotNone(view.switch_home)
        self.assertIsNotNone(view.switch_trash)

    def test_theme_selection_via_card(self):
        view = IconsView()
        event_received = []

        def on_theme_change(new_theme):
            event_received.append(new_theme)

        bus.subscribe("icon_theme_changed", on_theme_change)

        # Select Neon
        view._select_icon_theme("vitre-neon")
        self.assertEqual(SvgIconHelper.get_theme(), "vitre-neon")
        self.assertEqual(config.get("theme.iconTheme"), "vitre-neon")
        self.assertTrue(view.pack_cards["vitre-neon"].is_active)
        self.assertFalse(view.pack_cards["vitre-default"].is_active)
        self.assertIn("vitre-neon", event_received)

        # Select Pastel
        view._select_icon_theme("vitre-pastel")
        self.assertEqual(SvgIconHelper.get_theme(), "vitre-pastel")
        self.assertEqual(config.get("theme.iconTheme"), "vitre-pastel")
        self.assertTrue(view.pack_cards["vitre-pastel"].is_active)
        self.assertFalse(view.pack_cards["vitre-neon"].is_active)
        self.assertIn("vitre-pastel", event_received)

        bus.unsubscribe("icon_theme_changed", on_theme_change)

    def test_icon_pixmap_generation_all_themes(self):
        test_icons = [
            "folder", "file_text", "file_image", "file_video", "terminal", "file_code",
            "notepad", "calculator", "mail", "harddrive", "clock", "camera"
        ]
        for theme_id in ["vitre-default", "vitre-neon", "vitre-pastel"]:
            SvgIconHelper.set_theme(theme_id)
            for icon_name in test_icons:
                pm = SvgIconHelper.pixmap(icon_name, size=32)
                self.assertFalse(pm.isNull(), f"Failed rendering {icon_name} in {theme_id}")
                self.assertEqual(pm.width(), 32)
                self.assertEqual(pm.height(), 32)

    def test_new_apps_and_camera_all_themes(self):
        """Verifies specific themes have custom SVGs for the 5 new apps and camera."""
        new_apps = ["notepad", "calculator", "mail", "harddrive", "clock", "camera"]
        for theme_id in ["vitre-default", "vitre-neon", "vitre-pastel"]:
            theme_svgs = SvgIconHelper.THEME_SVGS.get(theme_id, {})
            theme_colors = SvgIconHelper.VITRE_THEMES[theme_id]["colors"]
            for app_key in new_apps:
                self.assertIn(app_key, theme_svgs, f"Missing custom theme SVG for {app_key} in {theme_id}")
                self.assertIn(app_key, theme_colors, f"Missing theme color for {app_key} in {theme_id}")
                pm = SvgIconHelper.pixmap(app_key, size=48)
                self.assertFalse(pm.isNull(), f"Failed pixmap for {app_key} in {theme_id}")

    def test_desktop_shortcut_reactive_icon_update(self):
        shortcut = DesktopShortcutItem("Terminal", "terminal", "/usr/bin/xterm")
        orig_icon = shortcut.icon()
        self.assertFalse(orig_icon.isNull())

        # Switch to Neon
        SvgIconHelper.set_theme("vitre-neon")
        shortcut.update_icon()
        self.assertFalse(shortcut.icon().isNull())

        # Switch to Pastel
        SvgIconHelper.set_theme("vitre-pastel")
        shortcut.update_icon()
        self.assertFalse(shortcut.icon().isNull())

    def test_dock_app_button_reactive_icon_update(self):
        app_data = {"name": "Files", "exec": "vitre-files", "icon": "folder"}
        btn = DockAppButton(app_data, icon_size=38)
        self.assertFalse(btn.icon().isNull())

        # Switch to Neon and verify update_icon works without error
        SvgIconHelper.set_theme("vitre-neon")
        btn.update_icon(38)
        self.assertFalse(btn.icon().isNull())

    def test_desktop_icon_size_combo(self):
        view = IconsView()
        size_events = []
        bus.subscribe("desktop_icon_size_changed", lambda s: size_events.append(s))

        view.combo_size.setCurrentIndex(2)  # 56px
        self.assertEqual(config.get("desktop.iconSize"), 56)
        self.assertIn(56, size_events)

        view.combo_size.setCurrentIndex(0)  # 36px
        self.assertEqual(config.get("desktop.iconSize"), 36)
        self.assertIn(36, size_events)

    def test_desktop_show_home_and_trash_switches(self):
        view = IconsView()
        home_events = []
        trash_events = []
        bus.subscribe("desktop_show_home_changed", lambda v: home_events.append(v))
        bus.subscribe("desktop_show_trash_changed", lambda v: trash_events.append(v))

        # Toggle Home
        view.switch_home.setChecked(False)
        self.assertFalse(config.get("desktop.showHome"))
        self.assertIn(False, home_events)

        view.switch_home.setChecked(True)
        self.assertTrue(config.get("desktop.showHome"))
        self.assertIn(True, home_events)

        # Toggle Trash
        view.switch_trash.setChecked(False)
        self.assertFalse(config.get("desktop.showTrash"))
        self.assertIn(False, trash_events)

        view.switch_trash.setChecked(True)
        self.assertTrue(config.get("desktop.showTrash"))
        self.assertIn(True, trash_events)

    def test_icons_view_i18n_retranslate(self):
        from src.vitre_shell.i18n import set_language, _
        view = IconsView()

        # Turkish verification
        set_language("tr")
        view.retranslate_ui()
        self.assertIn(view.title_lbl.text(), ["Simgeler ve Simge Paketleri", "Simgeler & Simge Paketleri"])
        self.assertIn("Aktif", view.lbl_active_pill.text())
        self.assertEqual(view.sec_vitre.text(), "Vitre Simge Paketleri")
        self.assertEqual(view.sec_sys.text(), "Sistem Simge Paketleri")
        self.assertEqual(view.combo_sys.itemText(0), "Varsayılan Vitre Temaları Kullanılsın")
        if view.combo_sys.count() > 1:
            self.assertIn("(Sistem)", view.combo_sys.itemText(1))
        self.assertEqual(view.sec_dt.text(), "Masaüstü ve Görünüm Tercihleri")
        self.assertEqual(view.combo_size.itemText(0), "Küçük (36px)")
        self.assertEqual(view.combo_size.itemText(1), "Standart (44px)")
        self.assertEqual(view.combo_size.itemText(2), "Büyük (56px)")

        card_def = view.pack_cards.get("vitre-default")
        self.assertIsNotNone(card_def)
        self.assertEqual(card_def.title_lbl.text(), "Vitre Modern")
        self.assertIn("Varsayılan", card_def.badge_lbl.text())
        self.assertIn("dolu modern yüzeyler", card_def.desc_lbl.text())

        # Test system theme selection pill in Turkish
        view._update_selection_indicators("system:Adwaita")
        self.assertIn("Aktif", view.lbl_active_pill.text())
        self.assertIn("(Sistem)", view.lbl_active_pill.text())

        # English verification
        set_language("en")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Icons & Icon Themes")
        self.assertIn("Active", view.lbl_active_pill.text())
        self.assertEqual(view.sec_vitre.text(), "Vitre Icon Themes")
        self.assertEqual(view.sec_sys.text(), "System Icon Themes")
        self.assertEqual(view.combo_sys.itemText(0), "Use Default Vitre Themes")
        if view.combo_sys.count() > 1:
            self.assertIn("(System)", view.combo_sys.itemText(1))
        self.assertEqual(view.sec_dt.text(), "Desktop & View Preferences")
        self.assertEqual(view.combo_size.itemText(0), "Small (36px)")
        self.assertEqual(view.combo_size.itemText(1), "Standard (44px)")
        self.assertEqual(view.combo_size.itemText(2), "Large (56px)")

        card_def = view.pack_cards.get("vitre-default")
        self.assertIsNotNone(card_def)
        self.assertEqual(card_def.title_lbl.text(), "Vitre Modern")
        self.assertIn("Default", card_def.badge_lbl.text())
        self.assertIn("Solid filled interiors", card_def.desc_lbl.text())

        # Test system theme selection pill in English
        view._update_selection_indicators("system:Adwaita")
        self.assertIn("Active", view.lbl_active_pill.text())
        # Norwegian verification
        set_language("no")
        view.retranslate_ui()
        self.assertEqual(view.title_lbl.text(), "Ikoner og ikontemaer")
        self.assertIn("Aktiv", view.lbl_active_pill.text())
        self.assertEqual(view.sec_vitre.text(), "Vitre-ikontemaer")
        self.assertEqual(view.sec_sys.text(), "System-ikontemaer")
        self.assertEqual(view.combo_sys.itemText(0), "Bruk standard Vitre-temaer")
        self.assertEqual(view.sec_dt.text(), "Skrivebords- og visningsinnstillinger")
        self.assertEqual(view.combo_size.itemText(0), "Liten (36px)")
        self.assertEqual(view.combo_size.itemText(2), "Stor (56px)")
        self.assertEqual(view.row_home.title_lbl.text(), "Hjemmemappeikon")
        self.assertEqual(view.row_trash.title_lbl.text(), "Papirkurvikon")

        card_def = view.pack_cards.get("vitre-default")
        self.assertEqual(card_def._showcase_items[0][2].text(), "Mappe")
        self.assertEqual(card_def._showcase_items[1][2].text(), "Bilde")

        # Restore Turkish
        set_language("tr")

    def test_all_icon_keys_in_all_30_languages(self):
        from src.vitre_locales.catalogs import CATALOG
        required_icon_keys = [
            "Icons & Icon Themes",
            "Customize theme preferences for desktop, file manager and dock.",
            "Active",
            "Vitre Icon Themes",
            "System Icon Themes",
            "Use Default Vitre Themes",
            "Installed System Themes",
            "System icon packages under /usr/share/icons",
            "Desktop & View Preferences",
            "Desktop Icon Size",
            "Pixel size of desktop icons",
            "Small",
            "Standard",
            "Large",
            "Home Folder Icon",
            "Show Home folder shortcut on desktop",
            "Trash Icon",
            "Show Trash shortcut on desktop",
            "Vitre Modern",
            "Vitre Neon",
            "Vitre Pastel",
            "Vitre glass aesthetics, refined cyan and balanced vector lines",
            "Futuristic cyber colors, electric glow and high-contrast neon tones",
            "Warm honey yellow folders, mint and peach accents, matte minimalist design",
            "Cyber / Neon",
            "Pastel / Minimal",
            "System",
            "System Tools",
            "System icon theme",
        ]
        for lang, cat in CATALOG.items():
            for key in required_icon_keys:
                self.assertIn(key, cat, f"Language '{lang}' is missing key '{key}'")
                self.assertTrue(bool(cat[key]), f"Language '{lang}' has empty value for key '{key}'")


if __name__ == "__main__":
    unittest.main()

