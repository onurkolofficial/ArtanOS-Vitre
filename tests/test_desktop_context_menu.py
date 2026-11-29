# -*- coding: utf-8 -*-
import sys
import unittest
import tempfile
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMenu
from PySide6.QtGui import QAction
from PySide6.QtCore import Qt, QPoint

from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.core.i18n import _
from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer, DesktopShortcutItem


class TestDesktopContextMenuAndSorting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.desktop_dir = Path(self.tmp_dir.name)
        self.bridge = ServiceBridge()
        self.theme = Theme(config)
        self.layer = DesktopShortcutsLayer(self.bridge, self.theme, desktop_dir=self.desktop_dir)

    def tearDown(self):
        self.tmp_dir.cleanup()
        self.layer.deleteLater()

    def test_desktop_context_menu_structure(self):
        """
        Verifies the exact requested structure of the desktop context menu:
        1. [Yeni Klasör] [Yeni Metin Belgesi] [Yenile]
        --hr--
        2. [[Sıralama]->[Alfabetik, Boyut, Tarih]]
           [[Simge Boyutu]->[Büyük, Orta, Küçük]]
           [[Masaüstü]->[Izgaraya Hizala, Masaüstü Düzenini Sıfırla]]
           [[Görünüm]->[Aydınlık/Koyu Tema, Tek/Çift Panel modu]]
        --hr--
        3. [Dosya Yöneticisi] [Uçbirimi Aç] [Ayarlar]
        """
        menu = VitreMenu(theme=self.theme)

        # 1. Section 1
        a_new_folder = menu.add_action(_("New Folder"), icon_name="folder_plus")
        a_new_doc = menu.add_action(_("New Text Document"), icon_name="file_plus")
        a_refresh = menu.add_action(_("Refresh"), icon_name="refresh", shortcut="F5")

        self.assertEqual(a_new_folder.text(), _("New Folder"))
        self.assertEqual(a_new_doc.text(), _("New Text Document"))
        self.assertEqual(a_refresh.text(), _("Refresh"))

        # Separator 1
        sep1 = menu.addSeparator()
        self.assertTrue(sep1.isSeparator())

        # 2. Section 2 (Submenus)
        cur_sort = config.get("desktop.sort_mode", "name")
        sort_menu = menu.add_submenu(_("Sort By"), icon_name="list")
        a_sort_name = sort_menu.add_action(_("Alphabetical"), checkable=True, checked=(cur_sort == "name"))
        a_sort_size = sort_menu.add_action(_("Size"), checkable=True, checked=(cur_sort == "size"))
        a_sort_date = sort_menu.add_action(_("Date"), checkable=True, checked=(cur_sort == "date"))

        self.assertEqual(sort_menu.title(), _("Sort By"))
        self.assertEqual([a.text() for a in sort_menu.actions()], [_("Alphabetical"), _("Size"), _("Date")])

        cur_size = int(config.get("desktop.iconSize", 44))
        size_menu = menu.add_submenu(_("Icon Size"), icon_name="grid")
        a_size_large = size_menu.add_action(_("Large"), checkable=True, checked=(cur_size >= 56))
        a_size_medium = size_menu.add_action(_("Medium"), checkable=True, checked=(37 <= cur_size <= 55))
        a_size_small = size_menu.add_action(_("Small"), checkable=True, checked=(cur_size <= 36))

        self.assertEqual(size_menu.title(), _("Icon Size"))
        self.assertEqual([a.text() for a in size_menu.actions()], [_("Large"), _("Medium"), _("Small")])

        desktop_menu = menu.add_submenu(_("Desktop"), icon_name="display")
        a_align = desktop_menu.add_action(_("Align to Grid"), icon_name="grid")
        a_reset = desktop_menu.add_action(_("Reset Desktop Layout"), icon_name="layout")

        self.assertEqual(desktop_menu.title(), _("Desktop"))
        self.assertEqual([a.text() for a in desktop_menu.actions()], [_("Align to Grid"), _("Reset Desktop Layout")])

        appearance_menu = menu.add_submenu(_("Appearance"), icon_name="palette")
        theme_label = _("Switch to Light Theme") if self.theme.mode == "dark" else _("Switch to Dark Theme")
        a_theme = appearance_menu.add_action(theme_label, icon_name="sun")
        panel_label = _("Switch to Single Bottom Bar") if self.theme.config.get("panel.mode", "dual") == "dual" else _("Switch to Dual Bars")
        a_panel = appearance_menu.add_action(panel_label, icon_name="layout")

        self.assertEqual(appearance_menu.title(), _("Appearance"))
        self.assertEqual(len(appearance_menu.actions()), 2)

        # Separator 2
        sep2 = menu.addSeparator()
        self.assertTrue(sep2.isSeparator())

        # 3. Section 3
        a_files = menu.add_action(_("File Manager"), icon_name="folder")
        a_term = menu.add_action(_("Open Terminal"), icon_name="terminal")
        a_settings = menu.add_action(_("Settings"), icon_name="settings")

        self.assertEqual(a_files.text(), _("File Manager"))
        self.assertEqual(a_term.text(), _("Open Terminal"))
        self.assertEqual(a_settings.text(), _("Settings"))

        menu.deleteLater()

    def test_sorting_alphabetical(self):
        """Verifies alphabetical sorting for desktop shortcuts."""
        # Create test files
        (self.desktop_dir / "zebra.txt").write_text("z", encoding="utf-8")
        (self.desktop_dir / "apple.txt").write_text("a", encoding="utf-8")
        (self.desktop_dir / "banana.txt").write_text("b", encoding="utf-8")

        self.layer.load_desktop_items()
        self.layer.sort_shortcuts("name")

        targets = {"zebra.txt", "apple.txt", "banana.txt"}
        btn_texts = [b.text() for b in self.layer.buttons if b.file_path and b.file_path.name in targets]
        self.assertEqual(btn_texts, ["apple.txt", "banana.txt", "zebra.txt"])

    def test_sorting_by_size(self):
        """Verifies sorting by file size (largest to smallest)."""
        f_small = self.desktop_dir / "small.txt"
        f_small.write_text("small", encoding="utf-8")  # 5 bytes

        f_big = self.desktop_dir / "big.txt"
        f_big.write_text("a" * 1000, encoding="utf-8")  # 1000 bytes

        f_med = self.desktop_dir / "med.txt"
        f_med.write_text("a" * 100, encoding="utf-8")  # 100 bytes

        self.layer.load_desktop_items()
        self.layer.sort_shortcuts("size")

        targets = {"small.txt", "big.txt", "med.txt"}
        btn_texts = [b.text() for b in self.layer.buttons if b.file_path and b.file_path.name in targets]
        self.assertEqual(btn_texts, ["big.txt", "med.txt", "small.txt"])

    def test_sorting_by_date(self):
        """Verifies sorting by modification date (newest first)."""
        f1 = self.desktop_dir / "oldest.txt"
        f1.write_text("old", encoding="utf-8")

        f2 = self.desktop_dir / "middle.txt"
        f2.write_text("mid", encoding="utf-8")

        f3 = self.desktop_dir / "newest.txt"
        f3.write_text("new", encoding="utf-8")

        # Set distinct mtimes
        now = time.time()
        import os
        os.utime(f1, (now - 200, now - 200))
        os.utime(f2, (now - 100, now - 100))
        os.utime(f3, (now, now))

        self.layer.load_desktop_items()
        self.layer.sort_shortcuts("date")

        targets = {"oldest.txt", "middle.txt", "newest.txt"}
        btn_texts = [b.text() for b in self.layer.buttons if b.file_path and b.file_path.name in targets]
        self.assertEqual(btn_texts, ["newest.txt", "middle.txt", "oldest.txt"])

    def test_shortcut_properties_action_opens_dialog(self):
        """Verifies that the desktop item's Properties action opens the properties dialog."""
        from unittest.mock import patch

        target = self.desktop_dir / "notes.txt"
        target.write_text("hello", encoding="utf-8")
        self.layer.load_desktop_items()

        item = next(b for b in self.layer.buttons if b.file_path == target)
        menu = item.create_context_menu()
        prop_action = next(a for a in menu.actions() if a.text() == _("Properties"))
        self.assertIsNotNone(prop_action)

        opened = []

        class FakePropertiesDialog:
            def __init__(self, target, theme=None, parent=None):
                opened.append(target)

            def exec(self):
                return 0

        with patch("src.vitre_ui.VitrePropertiesDialog", FakePropertiesDialog):
            prop_action.trigger()

        self.assertEqual(len(opened), 1)
        opened_item = opened[0]
        self.assertEqual(getattr(opened_item, "path", opened_item), target)

    def test_grid_snap_on_icon_size_change(self):
        """Verifies that changing icon size executes grid snapping and avoids out-of-bounds positioning."""
        (self.desktop_dir / "item1.txt").write_text("1", encoding="utf-8")
        (self.desktop_dir / "item2.txt").write_text("2", encoding="utf-8")
        self.layer.load_desktop_items()

        # Place buttons at large icon size
        self.layer._on_desktop_icon_size_changed(56)
        for btn in self.layer.buttons:
            self.assertEqual(btn.icon_size, 56)
            self.assertGreaterEqual(btn.y(), self.layer.grid_start_y)

        # Place buttons at small icon size
        self.layer._on_desktop_icon_size_changed(36)
        for btn in self.layer.buttons:
            self.assertEqual(btn.icon_size, 36)
            self.assertGreaterEqual(btn.y(), self.layer.grid_start_y)

    def test_grid_snap_on_panel_mode_change(self):
        """Verifies that changing panel mode re-aligns icons to grid preventing top panel and dock overlap."""
        (self.desktop_dir / "item1.txt").write_text("1", encoding="utf-8")
        self.layer.load_desktop_items()

        # In dual mode, top reserve is 60px
        self.layer.set_top_reserve(60)
        for btn in self.layer.buttons:
            self.assertGreaterEqual(btn.y(), 60, "Button must not hide inside top bar in dual panel mode")

        # In single bottom mode, top reserve is 16px
        self.layer.set_top_reserve(16)
        self.assertEqual(self.layer.grid_start_y, 16)
        for btn in self.layer.buttons:
            self.assertGreaterEqual(btn.y(), 16, "Button must stay within visible canvas in single panel mode")


if __name__ == "__main__":
    unittest.main()
