import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QAbstractItemView
from PySide6.QtCore import Qt, QPoint, QEvent
from PySide6.QtGui import QMouseEvent, QIcon
from PySide6.QtTest import QTest

from src.vitre_files.views import FilesListView
from src.vitre_files.file_model import FileInfo
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_screcorder.window import ScsaverMainWindow
from src.vitre_shell.services.apps_manager import apps_manager

class TestListModeDoubleClickAndScsaverIcon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_list_view_double_click_folder_navigation(self):
        """Verify that double clicking any column of a folder in list mode opens it."""
        lv = FilesListView()
        lv.resize(800, 600)
        lv.show()

        test_dir = Path(".").resolve()
        fi_dir = FileInfo(test_dir)
        fi_file = FileInfo(Path("README.md").resolve() if Path("README.md").exists() else test_dir / "test.txt")
        lv.set_files([fi_dir, fi_file])

        opened_items = []
        lv.item_opened.connect(lambda fi: opened_items.append(fi))

        # 1. Double click on column 0 (Name)
        item_col0 = lv.item(0, 0)
        pos0 = lv.visualItemRect(item_col0).center()
        QTest.mouseClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos0)
        QTest.mouseDClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos0)

        self.assertEqual(len(opened_items), 1)
        self.assertTrue(opened_items[-1].is_dir)
        self.assertEqual(opened_items[-1].path.resolve(), test_dir.resolve())

        # 2. Double click on column 1 (Type)
        item_col1 = lv.item(0, 1)
        pos1 = lv.visualItemRect(item_col1).center()
        QTest.mouseClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos1)
        QTest.mouseDClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos1)

        self.assertEqual(len(opened_items), 2)
        self.assertTrue(opened_items[-1].is_dir)

        # 3. Double click on column 2 (Date)
        item_col2 = lv.item(0, 2)
        pos2 = lv.visualItemRect(item_col2).center()
        QTest.mouseClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos2)
        QTest.mouseDClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos2)

        self.assertEqual(len(opened_items), 3)

        # 4. Double click on column 3 (Size)
        item_col3 = lv.item(0, 3)
        pos3 = lv.visualItemRect(item_col3).center()
        QTest.mouseClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos3)
        QTest.mouseDClick(lv.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos3)

        self.assertEqual(len(opened_items), 4)

        # 5. Verify inline editing was NOT initiated
        self.assertFalse(getattr(lv, "_is_editing", False))
        self.assertEqual(lv.editTriggers(), QAbstractItemView.NoEditTriggers)

        # 6. Verify start_rename_selected still works programmaticly
        lv.selectRow(0)
        lv.start_rename_selected()
        self.assertTrue(getattr(lv, "_is_editing", False))

    def test_scsaver_icon_theme_compatibility(self):
        """Verify that screen recorder icons are registered, theme-compatible and not letter fallbacks."""
        # Check ALIASES
        self.assertEqual(SvgIconHelper.ALIASES.get("vitre-screcorder"), "camera-video")
        self.assertEqual(SvgIconHelper.ALIASES.get("vitre-scsaver"), "camera-video")
        self.assertEqual(SvgIconHelper.ALIASES.get("scsaver"), "camera-video")
        self.assertEqual(SvgIconHelper.ALIASES.get("camera-video"), "camera-video")
        self.assertEqual(SvgIconHelper.ALIASES.get("screencast"), "camera-video")
        self.assertEqual(SvgIconHelper.ALIASES.get("screen-recorder"), "camera-video")

        # Check SVGS
        self.assertIn("camera-video", SvgIconHelper.SVGS)
        self.assertIn("camera", SvgIconHelper.SVGS)
        self.assertIn("screencast", SvgIconHelper.SVGS)

        # Check SYSTEM_ICON_CANDIDATES
        self.assertIn("camera-video", SvgIconHelper.SYSTEM_ICON_CANDIDATES)

        # Check theme colors
        for theme_id in ("vitre-default", "vitre-neon", "vitre-pastel"):
            SvgIconHelper.set_theme(theme_id)
            for name in ("camera-video", "vitre-screcorder", "vitre-scsaver", "camera", "screencast"):
                pm = SvgIconHelper.pixmap(name, "#38bdf8", 48)
                self.assertFalse(pm.isNull(), f"Pixmap for {name} in {theme_id} must not be null")
                self.assertGreaterEqual(pm.width(), 48)

        # Check pure vector fallback (even without SVG)
        pm_fallback = SvgIconHelper._draw_vector_fallback("camera-video", 48, "#38bdf8")
        self.assertFalse(pm_fallback.isNull())
        self.assertEqual(pm_fallback.width(), 48)

        # Reset theme
        SvgIconHelper.set_theme("vitre-default")

    def test_scsaver_window_icon_and_app_manager(self):
        """Verify ScsaverMainWindow uses camera-video icon and apps_manager identifies it."""
        win = ScsaverMainWindow()
        icon = win.windowIcon()
        self.assertFalse(icon.isNull(), "ScsaverMainWindow must have a valid window icon")

        # Verify apps_manager identifies vitre-screcorder
        apps_manager.rescan()
        scsaver_app = next((a for a in apps_manager.apps if a.get("id") in ("vitre-screcorder", "vitre-scsaver")), None)
        if scsaver_app:
            self.assertEqual(scsaver_app.get("icon"), "camera-video")
            self.assertTrue("Ekran Kaydedici" in scsaver_app.get("name") or "Screen Recorder" in scsaver_app.get("name"))

if __name__ == "__main__":
    unittest.main()
