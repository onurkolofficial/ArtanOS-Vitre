#!/usr/bin/env python3
"""
Unit tests for OpenWithDialog and FileOperations Open-With functionality.
Verifies frosted-glass lightbox overlay, app filtering, custom command resolution,
file association persistence, and Turkish/English localization.
"""

import sys
import unittest
import tempfile
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)

from PySide6.QtCore import Qt
from src.vitre_files.dialogs import OpenWithDialog
from src.vitre_files.operations import FileOperations
from src.vitre_shell.qvitre.confirm_auth import OpenWithDialog as ExportedOpenWithDialog
from src.vitre_shell.i18n import set_language, _
from src.vitre_shell.core.config import config


class TestOpenWithDialog(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_file = Path(self.temp_dir.name) / "document.unknownext"
        self.test_file.write_text("Test content", encoding="utf-8")

    def tearDown(self):
        set_language("tr")
        try:
            self.temp_dir.cleanup()
        except Exception:
            pass

    def test_exported_in_confirm_auth(self):
        """Ensure OpenWithDialog is properly exported in qvitre.confirm_auth."""
        self.assertIs(OpenWithDialog, ExportedOpenWithDialog)

    def test_dialog_initialization_and_ui(self):
        """Check dialog creation, geometry attributes, and UI component initialization."""
        set_language("tr")
        dlg = OpenWithDialog(self.test_file)
        try:
            # Check frameless & translucent flags
            self.assertTrue(bool(dlg.windowFlags() & Qt.WindowType.FramelessWindowHint))
            self.assertTrue(dlg.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))

            # Header info
            self.assertTrue("Şu Uygulama ile Aç" in dlg.lbl_title.text() or "Farklı Aç" in dlg.lbl_title.text())
            self.assertIn("document.unknownext", dlg.lbl_desc.text())

            # Elements existence
            self.assertIsNotNone(dlg.search_input)
            self.assertIsNotNone(dlg.cmd_input)
            self.assertIsNotNone(dlg.chk_always)
            self.assertIsNotNone(dlg.btn_cancel)
            self.assertIsNotNone(dlg.btn_open)

            # Initially, open button is disabled until an app is selected or command entered
            self.assertFalse(dlg.btn_open.isEnabled())

            # Apps loaded
            self.assertGreater(len(dlg._all_apps), 0)
            self.assertEqual(len(dlg._app_items), len(dlg._all_apps))
        finally:
            dlg.close()

    def test_search_filtering(self):
        """Test search filter reduces and restores visible application items."""
        dlg = OpenWithDialog(self.test_file)
        try:
            total_apps = len(dlg._app_items)
            self.assertGreater(total_apps, 0)

            # Search for the first app's name prefix
            first_name = dlg._all_apps[0].get("name", "")
            self.assertTrue(bool(first_name))
            search_term = first_name[:min(4, len(first_name))]

            dlg.search_input.setText(search_term)
            visible_filtered = [w for w in dlg._app_items if not w.isHidden()]
            self.assertGreater(len(visible_filtered), 0)
            self.assertLessEqual(len(visible_filtered), total_apps)

            # Search for something completely non-existent
            dlg.search_input.setText("xyzNonExistentApp99999")
            visible_none = [w for w in dlg._app_items if not w.isHidden()]
            self.assertEqual(len(visible_none), 0)

            # Clear search
            dlg.search_input.setText("")
            visible_all = [w for w in dlg._app_items if not w.isHidden()]
            self.assertEqual(len(visible_all), total_apps)
        finally:
            dlg.close()

    def test_select_app_and_command_generation(self):
        """Test selecting an installed app and formatting command."""
        dlg = OpenWithDialog(self.test_file)
        try:
            first_item = dlg._app_items[0]
            first_app = first_item.property("app_data")
            self.assertIsNotNone(first_app)

            dlg._select_app(first_app, first_item)
            self.assertTrue(dlg.btn_open.isEnabled())
            self.assertEqual(dlg._selected_app, first_app)

            # Command contains file path
            cmd = dlg.get_command()
            self.assertIn(str(self.test_file), cmd)
        finally:
            dlg.close()

    def test_custom_command_input(self):
        """Test typing a custom command with and without %f placeholder."""
        dlg = OpenWithDialog(self.test_file)
        try:
            # Command with %f placeholder
            dlg.cmd_input.setText("nano %f")
            self.assertTrue(dlg.btn_open.isEnabled())
            cmd = dlg.get_command()
            self.assertTrue(cmd.startswith("nano "))
            self.assertIn(str(self.test_file), cmd)

            # Command without placeholder should append quoted file path
            dlg.cmd_input.setText("python3")
            cmd = dlg.get_command()
            self.assertTrue(cmd.startswith("python3 "))
            self.assertIn(str(self.test_file), cmd)

            # Clearing command should disable open if no app selected
            dlg.cmd_input.setText("")
            self.assertFalse(dlg.btn_open.isEnabled())
        finally:
            dlg.close()

    def test_always_use_checkbox_and_associations(self):
        """Test setting file association when always checkbox is checked."""
        ext = f"testext_{uuid.uuid4().hex[:8]}"
        test_custom_file = Path(self.temp_dir.name) / f"sample.{ext}"
        test_custom_file.write_text("sample data", encoding="utf-8")

        dlg = OpenWithDialog(test_custom_file)
        try:
            dlg.cmd_input.setText("myeditor %f")
            dlg.chk_always.setChecked(True)

            # Target association identifier
            assoc_target = dlg.get_association_target()
            self.assertEqual(assoc_target, "myeditor %f")

            # Call accept logic
            dlg._on_accept()

            # Verify persisted in config & FileOperations
            stored = FileOperations.get_file_association(ext)
            self.assertEqual(stored, "myeditor %f")
            self.assertTrue(FileOperations.has_associated_app(test_custom_file))
        finally:
            dlg.close()
            try:
                if f"file_associations.{ext}" in config._data:
                    del config._data[f"file_associations.{ext}"]
            except Exception:
                pass

    def test_turkish_localization(self):
        """Test Turkish translation strings inside OpenWithDialog."""
        set_language("tr")
        dlg = OpenWithDialog(self.test_file)
        try:
            self.assertTrue("Şu Uygulama ile Aç" in dlg.lbl_title.text() or "Farklı Aç" in dlg.lbl_title.text())
            self.assertEqual(dlg.search_input.placeholderText(), "Uygulamalarda ara...")
            self.assertEqual(dlg.lbl_apps_header.text(), "Yüklü Uygulamalar")
            self.assertEqual(dlg.lbl_cmd_header.text(), "Veya özel komut girin:")
            self.assertIn("her zaman bu uygulamayı kullan", dlg.chk_always.text())
            self.assertEqual(dlg.btn_cancel.text(), "Vazgeç")
            self.assertEqual(dlg.btn_open.text(), "Aç")
        finally:
            dlg.close()

        # Test generic fallback string when file has no extension
        no_ext_file = Path(self.temp_dir.name) / "no_ext_file"
        no_ext_file.write_text("test", encoding="utf-8")
        dlg_no_ext = OpenWithDialog(no_ext_file)
        try:
            self.assertEqual(dlg_no_ext.chk_always.text(), "Bu dosya türü için her zaman bu uygulamayı kullan")
        finally:
            dlg_no_ext.close()

    def test_english_localization(self):
        """Test English translation strings inside OpenWithDialog."""
        set_language("en")
        dlg = OpenWithDialog(self.test_file)
        try:
            self.assertIn("Open With", dlg.lbl_title.text())
            self.assertEqual(dlg.search_input.placeholderText(), "Search applications...")
            self.assertEqual(dlg.lbl_apps_header.text(), "Installed Applications")
            self.assertEqual(dlg.lbl_cmd_header.text(), "Or enter a custom command:")
            self.assertIn("Always use this application for", dlg.chk_always.text())
            self.assertEqual(dlg.btn_cancel.text(), "Cancel")
            self.assertEqual(dlg.btn_open.text(), "Open")
        finally:
            dlg.close()

    def test_multilingual_translations(self):
        """Test native Open With translations across multiple world languages."""
        from src.vitre_locales import _

        checks = {
            "de": ("Öffnen mit", "Wählen Sie eine Anwendung zum Öffnen von '{name}'"),
            "fr": ("Ouvrir avec", "Choisissez une application pour ouvrir '{name}'"),
            "es": ("Abrir con", "Elija una aplicación para abrir '{name}'"),
            "ru": ("Открыть с помощью", "Выберите приложение для открытия '{name}'"),
            "az": ("Bununla Aç", "'{name}' faylını açmaq üçün bir tətbiq seçin"),
            "no": ("Åpne med", "Velg et program for å åpne '{name}'"),
            "ar": ("فتح باستخدام", "اختر تطبيقاً لفتح '{name}'"),
            "zh": ("打开方式", "选择打开 “{name}” 的应用程序"),
            "ja": ("別のプログラムで開く", "「{name}」を開くアプリケーションを選択"),
            "ko": ("연결 프로그램", "'{name}'을(를) 열 응용 프로그램을 선택하십시오"),
        }

        for lang, (expected_open_with, expected_choose) in checks.items():
            set_language(lang)
            self.assertEqual(_("Open With"), expected_open_with, f"Open With translation mismatch for {lang}")
            self.assertEqual(
                _("Choose an application to open '{name}'"),
                expected_choose,
                f"Choose application translation mismatch for {lang}"
            )
            # Test in dialog as well
            dlg = OpenWithDialog(self.test_file)
            try:
                self.assertEqual(dlg.lbl_title.text(), expected_open_with)
            finally:
                dlg.close()

        # Reset back to tr
        set_language("tr")



class TestFileOperationsAssociations(unittest.TestCase):
    def test_has_associated_app_for_directories_and_executables(self):
        """Directories and known executables should always report associated app."""
        self.assertTrue(FileOperations.has_associated_app(Path.home()))
        self.assertTrue(FileOperations.has_associated_app(Path("/tmp/test.desktop")))
        self.assertTrue(FileOperations.has_associated_app(Path("script.sh")))
        self.assertTrue(FileOperations.has_associated_app(Path("app.exe")))

    def test_unassociated_unknown_file(self):
        """Unknown arbitrary extension without association should return False."""
        fake_path = Path("/tmp/unreal_file_987654321.superunknownextension123")
        self.assertFalse(FileOperations.has_associated_app(fake_path))

    def test_set_and_get_association(self):
        """Setting association persists and makes has_associated_app True."""
        ext = f"xyzformat_{uuid.uuid4().hex[:8]}"
        path = Path(f"/some/dir/file.{ext}")
        self.assertIsNone(FileOperations.get_file_association(ext))
        self.assertFalse(FileOperations.has_associated_app(path))

        FileOperations.set_file_association(ext, "special-tool %f")
        self.assertEqual(FileOperations.get_file_association(ext), "special-tool %f")
        self.assertTrue(FileOperations.has_associated_app(path))

        # Cleanup
        try:
            if f"file_associations.{ext}" in config._data:
                del config._data[f"file_associations.{ext}"]
        except Exception:
            pass


if __name__ == "__main__":
    unittest.main()
