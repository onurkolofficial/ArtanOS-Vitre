# -*- coding: utf-8 -*-
import os
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QDialog
from PySide6.QtCore import Qt

from src.vitre_ui.dialogs import VitrePropertiesDialog, FilePropertiesDialog, FolderSizeWorker, format_file_size
from src.vitre_ui.dialogs.properties import parse_desktop_file_metadata
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.controls.segmented import VitreSegmentedControl
from src.vitre_ui.controls.badge import VitreBadge
from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_files.dialogs import FilePropertiesDialog as VitreFilesAliasPropertiesDialog


class TestVitrePropertiesDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.test_dir = Path("./test_prop_tmp")
        cls.test_dir.mkdir(exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        import shutil
        if cls.test_dir.exists():
            shutil.rmtree(cls.test_dir, ignore_errors=True)

    def test_format_file_size(self):
        """Verify format_file_size handles various scales accurately."""
        self.assertEqual(format_file_size(0), "0 B")
        self.assertEqual(format_file_size(500), "500 B")
        self.assertEqual(format_file_size(1024), "1.0 KB")
        self.assertEqual(format_file_size(1024 * 1024), "1.0 MB")
        self.assertEqual(format_file_size(1024 * 1024 * 1024), "1.00 GB")
        self.assertEqual(format_file_size(1024 * 1024 * 1024 * 1024), "1.00 TB")

    def test_parse_desktop_file_metadata(self):
        """Verify parse_desktop_file_metadata extracts entry values correctly."""
        desktop_file = self.test_dir / "sample_app.desktop"
        content = """[Desktop Entry]
Version=1.0
Type=Application
Name=Sample Editor
Name[tr]=Örnek Düzenleyici
Comment=A sample code and text editor
Exec=sample-editor %U
Icon=accessories-text-editor
Terminal=false
Categories=Utility;TextEditor;
"""
        desktop_file.write_text(content, encoding="utf-8")

        meta = parse_desktop_file_metadata(desktop_file)
        self.assertEqual(meta["exec"], "sample-editor %U")
        self.assertEqual(meta["icon"], "accessories-text-editor")
        self.assertEqual(meta["terminal"], False)
        self.assertTrue(meta["name"] in ("Sample Editor", "Örnek Düzenleyici"))
        self.assertEqual(meta["comment"], "A sample code and text editor")

    def test_single_file_properties_dialog(self):
        """Verify dialog for single file contains title, badge, general and permission tabs."""
        dummy_file = self.test_dir / "sample_note.txt"
        dummy_file.write_text("Hello Vitre UI Properties Dialog!", encoding="utf-8")

        dlg = VitrePropertiesDialog(dummy_file)
        self.assertIsInstance(dlg, VitreDialog)
        self.assertFalse(dlg.is_multi)
        self.assertFalse(dlg.is_dir)
        self.assertFalse(dlg.is_desktop_file)

        # UI elements
        self.assertIsInstance(dlg.type_badge, VitreBadge)
        self.assertIsInstance(dlg.nav_segments, VitreSegmentedControl)
        self.assertIsInstance(dlg.btn_close, VitreButton)
        self.assertEqual(len(dlg.nav_segments._keys), 2)  # General, Permissions
        self.assertEqual(dlg.nav_segments._keys, ["general", "permissions"])

        # Check title and path
        self.assertIn("sample_note.txt", dlg.lbl_title.text())
        self.assertTrue(dlg.lbl_path.text())

        # Show and close
        dlg.show()
        self.app.processEvents()
        dlg.btn_close.click()
        self.assertEqual(dlg.result(), QDialog.Accepted)

    def test_desktop_file_properties_dialog(self):
        """Verify dialog for .desktop application shortcut includes Shortcut tab and parsed metadata."""
        app_file = self.test_dir / "terminal.desktop"
        content = """[Desktop Entry]
Name=Vitre Terminal
Exec=vitre-terminal
Icon=utilities-terminal
Comment=Fast hardware-accelerated terminal
Terminal=true
"""
        app_file.write_text(content, encoding="utf-8")

        dlg = VitrePropertiesDialog(app_file)
        self.assertTrue(dlg.is_desktop_file)
        self.assertEqual(len(dlg.nav_segments._keys), 3)  # General, Shortcut, Permissions
        self.assertListEqual(dlg.nav_segments._keys, ["general", "shortcut", "permissions"])

        # Switch to shortcut page
        dlg.nav_segments.set_current("shortcut")
        self.app.processEvents()
        self.assertEqual(dlg.stack.currentWidget(), dlg.page_shortcut)

        # Switch to permissions page
        dlg.nav_segments.set_current("permissions")
        self.app.processEvents()
        self.assertEqual(dlg.stack.currentWidget(), dlg.page_permissions)

        # Close
        dlg.btn_close.click()
        self.assertEqual(dlg.result(), QDialog.Accepted)

    def test_directory_properties_dialog_and_size_worker(self):
        """Verify dialog for a folder triggers asynchronous FolderSizeWorker and updates size/count."""
        sub_dir = self.test_dir / "sub_folder"
        sub_dir.mkdir(exist_ok=True)
        (sub_dir / "f1.bin").write_bytes(b"A" * 1024)
        (sub_dir / "f2.bin").write_bytes(b"B" * 2048)
        nested = sub_dir / "nested"
        nested.mkdir(exist_ok=True)
        (nested / "f3.bin").write_bytes(b"C" * 512)

        dlg = VitrePropertiesDialog(sub_dir)
        self.assertTrue(dlg.is_dir)
        self.assertTrue(dlg._calc_needed)

        # Start size worker synchronously for testing
        worker = FolderSizeWorker([sub_dir])
        results = []
        worker.finished_calc.connect(lambda b, f, d: results.append((b, f, d)))
        worker.run()

        self.assertEqual(len(results), 1)
        total_bytes, files_count, dirs_count = results[0]
        self.assertEqual(total_bytes, 1024 + 2048 + 512)
        self.assertEqual(files_count, 3)
        self.assertEqual(dirs_count, 1)

        # Connect directly to dialog finish handler
        dlg._on_calc_finished(total_bytes, files_count, dirs_count)
        self.assertIn("3.5 KB", dlg.lbl_val_size.text())
        self.assertIn("3", dlg.lbl_val_contents.text())

        # Test worker abort
        worker.abort()
        self.assertTrue(worker._is_aborted)
        dlg.close()

    def test_multi_selection_properties_dialog(self):
        """Verify multi-selection properties dialog calculates counts and handles multiple items."""
        f1 = self.test_dir / "item1.txt"
        f2 = self.test_dir / "item2.txt"
        d1 = self.test_dir / "folder1"
        f1.write_text("1", encoding="utf-8")
        f2.write_text("2", encoding="utf-8")
        d1.mkdir(exist_ok=True)

        dlg = VitrePropertiesDialog([f1, f2, d1])
        self.assertTrue(dlg.is_multi)
        self.assertEqual(len(dlg.items), 3)
        self.assertEqual(dlg.file_count, 2)
        self.assertEqual(dlg.folder_count, 1)
        self.assertIn("3", dlg.lbl_title.text())
        self.assertTrue(dlg._calc_needed)

        dlg.close()

    def test_vitre_files_alias_compatibility(self):
        """Ensure FilePropertiesDialog alias matches VitrePropertiesDialog."""
        self.assertIs(FilePropertiesDialog, VitrePropertiesDialog)
        self.assertIs(VitreFilesAliasPropertiesDialog, VitrePropertiesDialog)


if __name__ == "__main__":
    unittest.main()
