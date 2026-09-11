#!/usr/bin/env python3
"""
Unit tests for Vitre Files i18n, standard folder dynamic localization,
tooltips, and live language switching across Vitre Files components.
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.i18n import set_language, _
from src.vitre_files.file_model import (
    FileInfo, get_standard_folder_display_name
)
from src.vitre_files.toolbar import FilesToolbar
from src.vitre_files.sidebar import PlacesSidebar
from src.vitre_files.breadcrumb import BreadcrumbBar
from src.vitre_files.tab_bar import FilesTabBar
from src.vitre_files.views import FilesGridView, FilesListView, FileGridCard
from src.vitre_files.window import FilesContentWidget, VitreFilesWindow


class TestFilesI18n(unittest.TestCase):
    def setUp(self):
        set_language("tr")

    def tearDown(self):
        set_language("tr")

    def test_standard_folder_display_name_tr(self):
        set_language("tr")
        home = Path.home()
        self.assertEqual(get_standard_folder_display_name(home), "Ev Dizini")
        self.assertEqual(get_standard_folder_display_name(home / "Desktop"), "Masaüstü")
        self.assertEqual(get_standard_folder_display_name(home / "Masaüstü"), "Masaüstü")
        self.assertEqual(get_standard_folder_display_name(home / "Documents"), "Belgeler")
        self.assertEqual(get_standard_folder_display_name(home / "Belgeler"), "Belgeler")
        self.assertEqual(get_standard_folder_display_name(home / "Downloads"), "İndirilenler")
        self.assertEqual(get_standard_folder_display_name(home / "İndirilenler"), "İndirilenler")
        self.assertEqual(get_standard_folder_display_name(home / "Music"), "Müzik")
        self.assertEqual(get_standard_folder_display_name(home / "Müzik"), "Müzik")
        self.assertEqual(get_standard_folder_display_name(home / "Pictures"), "Resimler")
        self.assertEqual(get_standard_folder_display_name(home / "Resimler"), "Resimler")
        self.assertEqual(get_standard_folder_display_name(home / "Videos"), "Videolar")
        self.assertEqual(get_standard_folder_display_name(home / "Videolar"), "Videolar")
        self.assertEqual(get_standard_folder_display_name(home / "Templates"), "Şablonlar")
        self.assertEqual(get_standard_folder_display_name(home / "Şablonlar"), "Şablonlar")
        self.assertEqual(get_standard_folder_display_name(home / "Public"), "Genel")
        self.assertEqual(get_standard_folder_display_name(home / "Genel"), "Genel")
        # Non-standard folder retains original name
        self.assertEqual(get_standard_folder_display_name(home / "MyCustomCode"), "MyCustomCode")

    def test_standard_folder_display_name_en(self):
        set_language("en")
        home = Path.home()
        self.assertEqual(get_standard_folder_display_name(home), "Home")
        self.assertEqual(get_standard_folder_display_name(home / "Desktop"), "Desktop")
        self.assertEqual(get_standard_folder_display_name(home / "Masaüstü"), "Desktop")
        self.assertEqual(get_standard_folder_display_name(home / "Documents"), "Documents")
        self.assertEqual(get_standard_folder_display_name(home / "Belgeler"), "Documents")
        self.assertEqual(get_standard_folder_display_name(home / "Downloads"), "Downloads")
        self.assertEqual(get_standard_folder_display_name(home / "İndirilenler"), "Downloads")
        self.assertEqual(get_standard_folder_display_name(home / "Music"), "Music")
        self.assertEqual(get_standard_folder_display_name(home / "Pictures"), "Pictures")
        self.assertEqual(get_standard_folder_display_name(home / "Videos"), "Videos")
        self.assertEqual(get_standard_folder_display_name(home / "Templates"), "Templates")
        self.assertEqual(get_standard_folder_display_name(home / "Public"), "Public")

    def test_file_info_tooltip_text(self):
        set_language("tr")
        fi = FileInfo(Path.home())
        tip = fi.get_tooltip_text()
        self.assertIn("Tür:", tip)
        self.assertIn("Boyut:", tip)
        self.assertIn("Değiştirilme Tarihi:", tip)

        set_language("en")
        fi_en = FileInfo(Path.home())
        tip_en = fi_en.get_tooltip_text()
        self.assertIn("Type:", tip_en)
        self.assertIn("Size:", tip_en)
        self.assertIn("Modified Date:", tip_en)

    def test_toolbar_tooltips_and_placeholder(self):
        set_language("tr")
        tb = FilesToolbar()
        try:
            self.assertEqual(tb.btn_back.toolTip(), "Geri (Alt+Sol)")
            self.assertEqual(tb.btn_forward.toolTip(), "İleri (Alt+Sağ)")
            self.assertEqual(tb.btn_up.toolTip(), "Yukarı (Alt+Yukarı)")
            self.assertEqual(tb.btn_refresh.toolTip(), "Yenile (F5)")
            self.assertEqual(tb.search_input.placeholderText(), "Dosyaları ara... (Ctrl+F)")

            # Switch language to English and call retranslate_ui
            set_language("en")
            tb.retranslate_ui()
            self.assertEqual(tb.btn_back.toolTip(), "Back (Alt+Left)")
            self.assertEqual(tb.btn_forward.toolTip(), "Forward (Alt+Right)")
            self.assertEqual(tb.btn_up.toolTip(), "Up (Alt+Up)")
            self.assertEqual(tb.btn_refresh.toolTip(), "Refresh (F5)")
            self.assertEqual(tb.search_input.placeholderText(), "Search files... (Ctrl+F)")
        finally:
            tb.deleteLater()

    def test_sidebar_places_and_drives(self):
        set_language("tr")
        sb = PlacesSidebar()
        try:
            self.assertIn("KONUMLAR", sb._section_headers["places"].text())
            self.assertIn("SÜRÜCÜLER", sb._section_headers["drives"].text())
            self.assertIn("Ev Dizini", sb._nav_buttons["home"].text())
            self.assertIn("Masaüstü", sb._nav_buttons["desktop"].text())
            self.assertIn("Belgeler", sb._nav_buttons["documents"].text())
            self.assertIn("İndirilenler", sb._nav_buttons["downloads"].text())
            self.assertIn("Müzik", sb._nav_buttons["music"].text())
            self.assertIn("Resimler", sb._nav_buttons["pictures"].text())
            self.assertIn("Videolar", sb._nav_buttons["videos"].text())
            self.assertIn("Çöp Kutusu", sb._nav_buttons["trash"].text())

            # Switch language to English
            set_language("en")
            sb.retranslate_ui()
            self.assertIn("PLACES", sb._section_headers["places"].text())
            self.assertIn("DRIVES", sb._section_headers["drives"].text())
            self.assertIn("Home", sb._nav_buttons["home"].text())
            self.assertIn("Desktop", sb._nav_buttons["desktop"].text())
            self.assertIn("Documents", sb._nav_buttons["documents"].text())
            self.assertIn("Downloads", sb._nav_buttons["downloads"].text())
            self.assertIn("Music", sb._nav_buttons["music"].text())
            self.assertIn("Pictures", sb._nav_buttons["pictures"].text())
            self.assertIn("Videos", sb._nav_buttons["videos"].text())
            self.assertIn("Trash", sb._nav_buttons["trash"].text())
        finally:
            sb.deleteLater()

    def test_breadcrumb_bar_localization(self):
        set_language("tr")
        bc = BreadcrumbBar()
        try:
            home = Path.home()
            bc.set_path(home / "Desktop")
            pills = [bc.pills_layout.itemAt(i).widget().text().strip()
                     for i in range(bc.pills_layout.count())
                     if bc.pills_layout.itemAt(i).widget() and hasattr(bc.pills_layout.itemAt(i).widget(), "text")]
            self.assertIn("Ev Dizini", pills)
            self.assertIn("Masaüstü", pills)

            set_language("en")
            bc.retranslate_ui()
            pills_en = [bc.pills_layout.itemAt(i).widget().text().strip()
                        for i in range(bc.pills_layout.count())
                        if bc.pills_layout.itemAt(i).widget() and hasattr(bc.pills_layout.itemAt(i).widget(), "text")]
            self.assertIn("Home", pills_en)
            self.assertIn("Desktop", pills_en)
        finally:
            bc.deleteLater()

    def test_tab_bar_localization(self):
        set_language("tr")
        tab_bar = FilesTabBar()
        try:
            home = Path.home()
            item = tab_bar.add_tab("tab_1", "Desktop", home / "Desktop")
            self.assertEqual(item._title, "Masaüstü")
            self.assertEqual(tab_bar.btn_new_tab.toolTip(), "Yeni Sekme (Ctrl+T)")

            set_language("en")
            tab_bar.retranslate_ui()
            self.assertEqual(item._title, "Desktop")
            self.assertEqual(tab_bar.btn_new_tab.toolTip(), "New Tab (Ctrl+T)")
        finally:
            tab_bar.deleteLater()

    def test_files_list_view_headers(self):
        set_language("tr")
        lv = FilesListView()
        try:
            headers_tr = [lv.horizontalHeaderItem(i).text() for i in range(4)]
            self.assertEqual(headers_tr, ["İsim", "Tür", "Değiştirilme Tarihi", "Boyut"])

            set_language("en")
            lv.retranslate_ui()
            headers_en = [lv.horizontalHeaderItem(i).text() for i in range(4)]
            self.assertEqual(headers_en, ["Name", "Type", "Modified Date", "Size"])
        finally:
            lv.deleteLater()

    def test_files_content_widget_live_retranslation(self):
        set_language("tr")
        widget = FilesContentWidget(initial_path=Path.home())
        try:
            self.assertIn("Ev Dizini", widget.sidebar._nav_buttons["home"].text())
            self.assertEqual(widget.toolbar.btn_refresh.toolTip(), "Yenile (F5)")
            self.assertEqual(widget.toolbar.search_input.placeholderText(), "Dosyaları ara... (Ctrl+F)")

            # Change language to English via set_language
            set_language("en")
            self.assertIn("Home", widget.sidebar._nav_buttons["home"].text())
            self.assertEqual(widget.toolbar.btn_refresh.toolTip(), "Refresh (F5)")
            self.assertEqual(widget.toolbar.search_input.placeholderText(), "Search files... (Ctrl+F)")
        finally:
            widget.deleteLater()


if __name__ == "__main__":
    unittest.main()
