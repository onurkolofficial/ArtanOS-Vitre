# -*- coding: utf-8 -*-
"""
Unit tests for vitre-quickstart: Artan System Guide, Interactive Tour & Help Application.
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from src.vitre_shell.i18n import _, set_language, get_current_language
from src.vitre_quickstart.window import VitreQuickstartWindow
from src.vitre_quickstart.data import (
    get_nav_categories, get_native_apps, get_keyboard_shortcuts,
    get_desktop_tour_topics, get_faqs, get_diagnostic_commands
)


class TestVitreQuickstart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        set_language("tr")

    def tearDown(self):
        set_language("tr")

    def test_data_integrity(self):
        """Verifies that help data contains expected categories, apps, and shortcuts."""
        cats = get_nav_categories()
        self.assertGreaterEqual(len(cats), 6)
        cat_ids = [c["id"] for c in cats]
        self.assertIn("welcome", cat_ids)
        self.assertIn("tour", cat_ids)
        self.assertIn("apps", cat_ids)
        self.assertIn("shortcuts", cat_ids)
        self.assertIn("customization", cat_ids)
        self.assertIn("faq", cat_ids)

        apps = get_native_apps()
        self.assertGreaterEqual(len(apps), 16)
        app_ids = [a["id"] for a in apps]
        self.assertIn("vitre-settings", app_ids)
        self.assertIn("vitre-files", app_ids)
        self.assertIn("vitre-terminal", app_ids)
        self.assertIn("vitre-mail", app_ids)

        shortcuts = get_keyboard_shortcuts()
        self.assertGreaterEqual(len(shortcuts), 12)

        faqs = get_faqs()
        self.assertGreaterEqual(len(faqs), 5)

        diag_cmds = get_diagnostic_commands()
        self.assertGreaterEqual(len(diag_cmds), 5)

    def test_window_initialization(self):
        """Verifies window initialization, title, and initial page index."""
        win = VitreQuickstartWindow()
        self.assertIsNotNone(win)
        self.assertIn("Vitre Quickstart", win.windowTitle())
        self.assertEqual(win.active_category_id, "welcome")
        self.assertEqual(win.stack.currentIndex(), 0)

    def test_category_switching(self):
        """Verifies navigation category switching across all 6 pages."""
        win = VitreQuickstartWindow()

        win._select_category("tour")
        self.assertEqual(win.active_category_id, "tour")
        self.assertEqual(win.stack.currentIndex(), 1)

        win._select_category("apps")
        self.assertEqual(win.active_category_id, "apps")
        self.assertEqual(win.stack.currentIndex(), 2)

        win._select_category("shortcuts")
        self.assertEqual(win.active_category_id, "shortcuts")
        self.assertEqual(win.stack.currentIndex(), 3)

        win._select_category("customization")
        self.assertEqual(win.active_category_id, "customization")
        self.assertEqual(win.stack.currentIndex(), 4)

        win._select_category("faq")
        self.assertEqual(win.active_category_id, "faq")
        self.assertEqual(win.stack.currentIndex(), 5)

    def test_search_filtering(self):
        """Verifies instant search filters apps and shortcuts correctly."""
        win = VitreQuickstartWindow()

        # Search for 'terminal'
        win.search_input.setText("terminal")
        self.assertEqual(win.active_category_id, "apps")

        visible_cards = [c for c in win.app_cards if not c.isHidden()]
        self.assertGreaterEqual(len(visible_cards), 1)

        # Clear search
        win._clear_search()
        self.assertEqual(win.search_input.text(), "")
        all_visible = [c for c in win.app_cards if not c.isHidden()]
        self.assertEqual(len(all_visible), len(win.app_cards))

    def test_checklist_toggle(self):
        """Verifies that toggling checklist items updates progress value."""
        win = VitreQuickstartWindow()
        initial_val = win.chk_bar.value()

        # Toggle appearance
        win._toggle_checklist("appearance")
        new_val = win.chk_bar.value()
        self.assertEqual(new_val, initial_val + 1)

        # Toggle back
        win._toggle_checklist("appearance")
        self.assertEqual(win.chk_bar.value(), initial_val)

    def test_live_diagnostics_execution(self):
        """Verifies live diagnostics runs and creates metrics."""
        win = VitreQuickstartWindow()
        win._run_diagnostics()
        self.assertGreater(win.diag_grid.count(), 0)

    def test_desktop_file_and_bin_launcher(self):
        """Verifies that config/xdg/vitre-quickstart.desktop and bin launcher exist and are valid."""
        desktop_file = PROJECT_ROOT / "config" / "xdg" / "vitre-quickstart.desktop"
        self.assertTrue(desktop_file.is_file())
        content = desktop_file.read_text(encoding="utf-8")
        self.assertIn("Name=Quickstart", content)
        self.assertIn("Name[tr]=Hızlı Başlangıç", content)
        self.assertIn("Exec=vitre-quickstart", content)
        self.assertIn("Categories=", content)

        bin_file = PROJECT_ROOT / "config" / "bin" / "vitre-quickstart"
        self.assertTrue(bin_file.is_file())
        self.assertGreater(bin_file.stat().st_size, 0)

    def test_content_widget_factory(self):
        """Verifies create_quickstart_widget factory and QuickstartContentWidget properties."""
        from src.vitre_quickstart.window import create_quickstart_widget, QuickstartContentWidget

        widget = create_quickstart_widget(start_topic="shortcuts")
        self.assertIsInstance(widget, QuickstartContentWidget)
        self.assertTrue(getattr(widget, "has_internal_scroll", False))
        self.assertTrue(widget.property("has_internal_scroll"))
        self.assertTrue(widget.property("no_drag_scroll"))
        self.assertEqual(widget.active_category_id, "shortcuts")
        self.assertEqual(widget.stack.currentIndex(), 3)

        widget.open_topic("faq")
        self.assertEqual(widget.active_category_id, "faq")
        self.assertEqual(widget.stack.currentIndex(), 5)

    def test_window_manager_single_instance(self):
        """Verifies vitre-quickstart is registered in SINGLE_INSTANCE_APPS."""
        from src.vitre_shell.window_manager.manager import SINGLE_INSTANCE_APPS
        self.assertIn("vitre-quickstart", SINGLE_INSTANCE_APPS)

    def test_svg_icon_alias_mapping(self):
        """Verifies SvgIconHelper resolves vitre-quickstart to quickstart icon."""
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
        self.assertEqual(SvgIconHelper.ALIASES.get("vitre-quickstart"), "quickstart")
        self.assertIn("quickstart", SvgIconHelper.SVGS)
        self.assertFalse(SvgIconHelper.pixmap("quickstart").isNull())

    def test_apps_manager_registration(self):
        """Verifies apps_manager contains vitre-quickstart with localized name."""
        from src.vitre_shell.services.apps_manager import apps_manager
        all_apps = apps_manager.get_all_apps()
        app_entry = next((a for a in all_apps if a.get("id") == "vitre-quickstart"), None)
        self.assertIsNotNone(app_entry)
        self.assertEqual(app_entry.get("exec"), "vitre-quickstart")
        self.assertEqual(app_entry.get("icon"), "quickstart")

    def test_linos_settings_eliminated_and_purged(self):
        """Verifies that LinOS Settings is completely eliminated from apps_manager and non-existent binaries are rejected."""
        import tempfile
        from src.vitre_shell.services.apps_manager import apps_manager, AppsManager

        # 1. apps_manager must never contain any app with 'linos' in id, name, or exec
        all_apps = apps_manager.get_all_apps()
        for a in all_apps:
            self.assertNotIn("linos", a.get("id", "").lower())
            self.assertNotIn("linos", a.get("name", "").lower())
            self.assertNotIn("linos", a.get("exec", "").lower())

        # 2. _parse_desktop_file naturally rejects non-existent application binaries
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir) / "nonexistent-app.desktop"
            tmp_path.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Ghost App\n"
                "Exec=nonexistent-app-binary-xyz\n"
                "Categories=Settings;\n",
                encoding="utf-8"
            )
            manager = AppsManager()
            result = manager._parse_desktop_file(tmp_path, lang="en")
            self.assertIsNone(result)

    def test_deb_package_linos_purging_and_conflicts(self):
        """Verifies that Debian build configuration declares conflicts/replaces and postinst cleanup for linos."""
        from scripts.build_deb import PACKAGES
        desktop_pkg = next((p for p in PACKAGES if p["name"] == "vitre-desktop"), None)
        settings_pkg = next((p for p in PACKAGES if p["name"] == "vitre-settings"), None)
        self.assertIsNotNone(desktop_pkg)
        self.assertIsNotNone(settings_pkg)
        self.assertIn("linos-settings", desktop_pkg.get("replaces", ""))
        self.assertIn("linos-settings", desktop_pkg.get("conflicts", ""))
        self.assertIn("linos-settings", settings_pkg.get("replaces", ""))
        self.assertIn("linos-settings", settings_pkg.get("conflicts", ""))


if __name__ == "__main__":
    unittest.main()

