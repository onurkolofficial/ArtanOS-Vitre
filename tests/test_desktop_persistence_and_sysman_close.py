# -*- coding: utf-8 -*-
"""
Tests for:
1. Desktop shortcut grid persistence across desktop restarts (no reset to 0,0).
2. Clean closure of System Manager (SysmanContentWidget) inside VitreWindowContainer
   without crashing the Qt event loop or destroying running threads.
"""

import os
import sys
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSize, QPoint, QCoreApplication

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.widgets import DesktopShortcutsLayer, DesktopShortcutItem
from src.vitre_shell.window_manager.container import VitreWindowContainer
from src.vitre_sysman.window import SysmanContentWidget, create_sysman_widget
from src.vitre_shell.main import Desktop
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_shell.services.wallpaper_service import wallpaper_service


class TestDesktopPersistenceAndSysmanClose(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.temp_path = Path(self.temp_dir).resolve()
        self.desktop_path = self.temp_path / "Desktop"
        self.desktop_path.mkdir(parents=True, exist_ok=True)

        config.set("theme.blurEnabled", True)
        self.theme = Theme(config)
        self.bridge = ServiceBridge(poll_ms=10000)

        # Ensure isolated config for shortcut positions
        config.set("desktop.shortcut_positions", {})
        config.set("desktop.initialized_defaults", True)
        config.save()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_sysman_close_lifecycle(self):
        """Verify closing a window containing SysmanContentWidget stops the collector without error."""
        content = SysmanContentWidget(theme=self.theme)
        self.assertIsNotNone(content.collector)
        self.assertTrue(content.collector.isRunning())

        container = VitreWindowContainer(
            app_id="vitre-sysman",
            title="System Manager",
            icon_name="cpu",
            initial_size=QSize(900, 600),
            theme=self.theme
        )
        container.set_content_widget(content)
        container.show()
        QCoreApplication.processEvents()

        # Close the window container
        container.close_window()
        QCoreApplication.processEvents()

        # Collector must have stopped cleanly
        self.assertIsNone(content.collector)
        self.assertIsNotNone(QApplication.instance())

    def test_desktop_close_lifecycle(self):
        """Verify closing the Desktop window stops bridge and triggers clean exit without hanging."""
        desktop = Desktop(self.bridge, self.theme)
        desktop.show()
        QCoreApplication.processEvents()

        self.assertTrue(self.bridge._timer.isActive())

        # Close desktop
        desktop.close()
        QCoreApplication.processEvents()

        # Bridge timer must be stopped
        self.assertFalse(self.bridge._timer.isActive())

    def test_desktop_icon_persistence_across_sessions(self):
        """Verify desktop icons retain their custom grid positions across desktop restarts."""
        # Create test items in isolated desktop folder
        item1 = self.desktop_path / "app_alpha.desktop"
        item1.write_text("[Desktop Entry]\nName=Alpha\nExec=alpha\n", encoding="utf-8")
        item2 = self.desktop_path / "app_beta.desktop"
        item2.write_text("[Desktop Entry]\nName=Beta\nExec=beta\n", encoding="utf-8")
        item3 = self.desktop_path / "documents_folder"
        item3.mkdir()

        # Session 1: Desktop starts up with isolated desktop_dir
        layer1 = DesktopShortcutsLayer(self.bridge, self.theme, desktop_dir=self.desktop_path)
        layer1.resize(1280, 800)
        QCoreApplication.processEvents()

        # Find buttons
        btn_alpha = next(b for b in layer1.buttons if b.file_path and b.file_path.name == "app_alpha.desktop")
        btn_beta = next(b for b in layer1.buttons if b.file_path and b.file_path.name == "app_beta.desktop")
        btn_docs = next(b for b in layer1.buttons if b.file_path and b.file_path.name == "documents_folder")

        # Move to custom non-zero coordinates
        cw = layer1.cell_width
        ch = layer1.cell_height
        btn_alpha.move(layer1.GRID_START_X + 2 * cw, layer1.GRID_START_Y + 1 * ch)
        btn_beta.move(layer1.GRID_START_X + 4 * cw, layer1.GRID_START_Y + 3 * ch)
        btn_docs.move(layer1.GRID_START_X + 1 * cw, layer1.GRID_START_Y + 5 * ch)

        layer1.save_shortcut_positions()

        # Verify config stored the exact coordinates
        saved = config.get("desktop.shortcut_positions", {})
        self.assertEqual(saved.get("app_alpha.desktop"), {"col": 2, "row": 1})
        self.assertEqual(saved.get("app_beta.desktop"), {"col": 4, "row": 3})
        self.assertEqual(saved.get("documents_folder"), {"col": 1, "row": 5})

        # Session 1 closes
        layer1.deleteLater()
        QCoreApplication.processEvents()

        # Session 2: Desktop starts up again (simulates restart/reopen)
        layer2 = DesktopShortcutsLayer(self.bridge, self.theme, desktop_dir=self.desktop_path)

        # Simulate intermediate window resizing during window display
        layer2.resize(640, 480)
        QCoreApplication.processEvents()

        # Full screen resize
        layer2.resize(1280, 800)
        QCoreApplication.processEvents()

        # Verify buttons in Session 2 retained the saved coordinates!
        btn_alpha2 = next(b for b in layer2.buttons if b.file_path and b.file_path.name == "app_alpha.desktop")
        btn_beta2 = next(b for b in layer2.buttons if b.file_path and b.file_path.name == "app_beta.desktop")
        btn_docs2 = next(b for b in layer2.buttons if b.file_path and b.file_path.name == "documents_folder")

        col_alpha = round((btn_alpha2.x() - layer2.GRID_START_X) / cw)
        row_alpha = round((btn_alpha2.y() - layer2.GRID_START_Y) / ch)
        self.assertEqual((col_alpha, row_alpha), (2, 1), "Alpha shortcut lost its column/row position!")

        col_beta = round((btn_beta2.x() - layer2.GRID_START_X) / cw)
        row_beta = round((btn_beta2.y() - layer2.GRID_START_Y) / ch)
        self.assertEqual((col_beta, row_beta), (4, 3), "Beta shortcut lost its column/row position!")

        col_docs = round((btn_docs2.x() - layer2.GRID_START_X) / cw)
        row_docs = round((btn_docs2.y() - layer2.GRID_START_Y) / ch)
        self.assertEqual((col_docs, row_docs), (1, 5), "Docs folder lost its column/row position!")

        # Verify config was not overwritten with (0, 0)
        saved2 = config.get("desktop.shortcut_positions", {})
        self.assertEqual(saved2.get("app_alpha.desktop"), {"col": 2, "row": 1})
        self.assertEqual(saved2.get("app_beta.desktop"), {"col": 4, "row": 3})
        self.assertEqual(saved2.get("documents_folder"), {"col": 1, "row": 5})

        layer2.deleteLater()
        QCoreApplication.processEvents()

    def test_desktop_blur_backdrop_sync_with_current_wallpaper(self):
        """Verify Desktop startup immediately synchronizes SharedBlurProvider with active wallpaper."""
        wallpaper_service.set_wallpaper("wallpaper_3.jpg")
        desktop = Desktop(self.bridge, self.theme)
        desktop.resize(1280, 800)
        desktop._update_blurred_backdrop()
        QCoreApplication.processEvents()

        active_path = str(Path(wallpaper_service.current_wallpaper).resolve())
        self.assertEqual(SharedBlurProvider._cached_wallpaper_path, active_path)

        meta_file = SharedBlurProvider.get_meta_file()
        self.assertTrue(meta_file.exists())
        self.assertIn(active_path, meta_file.read_text(encoding="utf-8"))

        pm = SharedBlurProvider.get_blurred_pixmap()
        self.assertIsNotNone(pm)
        self.assertFalse(pm.isNull())

        # Test dynamic switch
        wallpaper_service.set_wallpaper("wallpaper_2.jpg")
        QCoreApplication.processEvents()

        active_path_2 = str(Path(wallpaper_service.current_wallpaper).resolve())
        self.assertEqual(SharedBlurProvider._cached_wallpaper_path, active_path_2)

        # Restore
        wallpaper_service.set_wallpaper("wallpaper_3.jpg")
        desktop.close()
        QCoreApplication.processEvents()


if __name__ == "__main__":
    unittest.main()
