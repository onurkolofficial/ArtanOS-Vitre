#!/usr/bin/env python3
"""
Unit tests for QVitreFileDialog i18n, places localization, and multi-language support.
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.qvitre.dialog import QVitreFileDialog
from src.vitre_shell.i18n import set_language, _
from src.vitre_locales.catalogs import CATALOG


class TestFileDialogI18n(unittest.TestCase):
    def tearDown(self):
        set_language("tr")

    def test_file_dialog_turkish_strings(self):
        set_language("tr")
        dlg = QVitreFileDialog()
        try:
            self.assertEqual(dlg.windowTitle(), "Dosya Seç")
            self.assertEqual(dlg.btn_cancel.text(), "Vazgeç")
            self.assertEqual(dlg.btn_ok.text(), "Aç")
            self.assertEqual(dlg.btn_up.toolTip(), "Bir Düzey Yukarı")
            self.assertEqual(dlg.path_edit.placeholderText(), "Ara veya yol girin...")
            self.assertEqual(dlg.fn_edit.placeholderText(), "Dosya adı...")

            # Places items
            places_texts = [dlg.places_list.item(i).text() for i in range(dlg.places_list.count())]
            self.assertTrue(any(h in places_texts for h in ["Ev", "Giriş", "Ev Klasörü", "Ev Dizini"]))
            if "Masaüstü" in places_texts or "Desktop" in places_texts:
                self.assertTrue("Masaüstü" in places_texts)
        finally:
            dlg.close()

        # Avatar selection title test in Turkish
        dlg_avatar = QVitreFileDialog(title="Select Avatar Image")
        try:
            self.assertEqual(dlg_avatar.windowTitle(), "Avatar Görseli Seç")
            self.assertEqual(dlg_avatar.btn_cancel.text(), "Vazgeç")
        finally:
            dlg_avatar.close()

    def test_file_dialog_english_strings(self):
        set_language("en")
        dlg = QVitreFileDialog()
        try:
            self.assertEqual(dlg.windowTitle(), "Select File")
            self.assertEqual(dlg.btn_cancel.text(), "Cancel")
            self.assertEqual(dlg.btn_ok.text(), "Open")
            self.assertEqual(dlg.btn_up.toolTip(), "Up One Level")
            self.assertEqual(dlg.path_edit.placeholderText(), "Search or enter path...")
            self.assertEqual(dlg.fn_edit.placeholderText(), "File name...")

            # Places items
            places_texts = [dlg.places_list.item(i).text() for i in range(dlg.places_list.count())]
            self.assertIn("Home", places_texts)
        finally:
            dlg.close()

    def test_save_and_select_folder_modes(self):
        set_language("tr")
        dlg_save = QVitreFileDialog(save_mode=True)
        try:
            self.assertEqual(dlg_save.windowTitle(), "Dosyayı Kaydet")
            self.assertEqual(dlg_save.btn_ok.text(), "Kaydet")
        finally:
            dlg_save.close()

        dlg_dir = QVitreFileDialog(select_folder=True)
        try:
            self.assertEqual(dlg_dir.windowTitle(), "Klasör Seç")
            self.assertEqual(dlg_dir.btn_ok.text(), "Seç")
        finally:
            dlg_dir.close()

    def test_all_file_dialog_keys_in_all_30_languages(self):
        required_keys = [
            "Select File",
            "Save File",
            "Select Folder",
            "Up One Level",
            "File Name:",
            "File name...",
            "Search or enter path...",
            "Places",
            "Desktop",
            "Downloads",
            "Documents",
            "Pictures",
            "Music",
            "Videos",
            "All Files",
            "Select Avatar Image",
            "Close",
            "Select",
            "This folder is empty",
        ]
        for lang, cat in CATALOG.items():
            for key in required_keys:
                self.assertIn(key, cat, f"Language '{lang}' missing key '{key}'")
                self.assertTrue(bool(cat[key]), f"Language '{lang}' has empty value for key '{key}'")


if __name__ == "__main__":
    unittest.main()
