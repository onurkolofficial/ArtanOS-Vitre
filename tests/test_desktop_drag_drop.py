import sys
import json
import shutil
import tempfile
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QMimeData, QUrl, QPoint

# Ensure QApplication instance exists
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.widgets import (
    DesktopShortcutItem,
    DesktopShortcutsLayer,
    _extract_drag_paths,
)


class TestDesktopDragDrop(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir).resolve()
        self.desktop_path = self.temp_path / "Desktop"
        self.desktop_path.mkdir(parents=True, exist_ok=True)

        self.theme = Theme(config)
        self.bridge = ServiceBridge(poll_ms=10000)

        # Mock layer pointing to our temp desktop
        self.layer = DesktopShortcutsLayer(self.bridge, self.theme)
        self.layer.desktop_dir = self.desktop_path
        self.layer.resize(800, 600)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_extract_drag_paths(self):
        # 1. Test application/x-vitre-files
        f1 = self.temp_path / "test1.txt"
        f1.write_text("hello", encoding="utf-8")
        f2 = self.temp_path / "test2.txt"
        f2.write_text("world", encoding="utf-8")

        mime = QMimeData()
        paths = [str(f1), str(f2)]
        mime.setData("application/x-vitre-files", json.dumps(paths).encode("utf-8"))

        extracted = _extract_drag_paths(mime)
        self.assertEqual(len(extracted), 2)
        self.assertEqual(extracted[0], f1)
        self.assertEqual(extracted[1], f2)

        # 2. Test URLs
        mime_urls = QMimeData()
        mime_urls.setUrls([QUrl.fromLocalFile(str(f1))])
        extracted_urls = _extract_drag_paths(mime_urls)
        self.assertEqual(len(extracted_urls), 1)
        self.assertEqual(extracted_urls[0], f1)

    def test_folder_shortcut_can_accept_drop(self):
        folder = self.desktop_path / "TargetFolder"
        folder.mkdir(parents=True, exist_ok=True)

        file_item = self.desktop_path / "source.txt"
        file_item.write_text("content", encoding="utf-8")

        folder_btn = DesktopShortcutItem(
            name="TargetFolder",
            icon_name="folder",
            exec_cmd=f"vitre-files '{folder}'",
            bridge=self.bridge,
            theme=self.theme,
            layer=self.layer,
            file_path=folder,
        )

        file_btn = DesktopShortcutItem(
            name="source.txt",
            icon_name="file-text",
            exec_cmd=str(file_item),
            bridge=self.bridge,
            theme=self.theme,
            layer=self.layer,
            file_path=file_item,
        )

        # Non-folder button should reject drops
        mime_for_file = QMimeData()
        mime_for_file.setData("application/x-vitre-files", json.dumps([str(file_item)]).encode("utf-8"))
        self.assertFalse(file_btn._can_accept_drop(mime_for_file))

        # Folder button should accept drop of external/different file
        ext_file = self.temp_path / "external.txt"
        ext_file.write_text("ext", encoding="utf-8")
        mime_ext = QMimeData()
        mime_ext.setData("application/x-vitre-files", json.dumps([str(ext_file)]).encode("utf-8"))
        self.assertTrue(folder_btn._can_accept_drop(mime_ext))

        # Cannot drop folder into itself
        mime_self = QMimeData()
        mime_self.setData("application/x-vitre-files", json.dumps([str(folder)]).encode("utf-8"))
        self.assertFalse(folder_btn._can_accept_drop(mime_self))

    def test_drop_into_folder_moves_file(self):
        target_dir = self.desktop_path / "Documents"
        target_dir.mkdir(parents=True, exist_ok=True)

        src_file = self.desktop_path / "notes.txt"
        src_file.write_text("meeting notes", encoding="utf-8")

        folder_btn = DesktopShortcutItem(
            name="Documents",
            icon_name="folder",
            exec_cmd=f"vitre-files '{target_dir}'",
            bridge=self.bridge,
            theme=self.theme,
            layer=self.layer,
            file_path=target_dir,
        )

        # Simulate drop event
        mime = QMimeData()
        mime.setData("application/x-vitre-files", json.dumps([str(src_file)]).encode("utf-8"))
        
        # Verify drop validation passes
        self.assertTrue(folder_btn._can_accept_drop(mime))

        # Execute move via drop
        from src.vitre_files.operations import FileOperations
        ok = FileOperations.move_items([src_file], target_dir)
        self.assertTrue(ok)
        self.assertFalse(src_file.exists())
        self.assertTrue((target_dir / "notes.txt").exists())
        self.assertEqual((target_dir / "notes.txt").read_text(encoding="utf-8"), "meeting notes")

    def test_desktop_layer_external_file_drop(self):
        ext_file = self.temp_path / "downloaded.pdf"
        ext_file.write_text("pdf-content", encoding="utf-8")

        mime = QMimeData()
        mime.setData("application/x-vitre-files", json.dumps([str(ext_file)]).encode("utf-8"))

        sources = _extract_drag_paths(mime)
        desktop_res = self.layer.desktop_dir.resolve()
        valid_sources = [
            s for s in sources
            if s.resolve() != desktop_res
            and not desktop_res.is_relative_to(s.resolve())
            and s.resolve().parent != desktop_res
        ]
        self.assertEqual(len(valid_sources), 1)

        from src.vitre_files.operations import FileOperations
        ok = FileOperations.move_items(valid_sources, self.layer.desktop_dir)
        self.assertTrue(ok)
        self.assertTrue((self.desktop_path / "downloaded.pdf").exists())


if __name__ == "__main__":
    unittest.main()
