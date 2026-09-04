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
        test_icons = ["folder", "file_text", "file_image", "file_video", "terminal", "file_code"]
        for theme_id in ["vitre-default", "vitre-neon", "vitre-pastel"]:
            SvgIconHelper.set_theme(theme_id)
            for icon_name in test_icons:
                pm = SvgIconHelper.pixmap(icon_name, size=32)
                self.assertFalse(pm.isNull(), f"Failed rendering {icon_name} in {theme_id}")
                self.assertEqual(pm.width(), 32)
                self.assertEqual(pm.height(), 32)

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


if __name__ == "__main__":
    unittest.main()
