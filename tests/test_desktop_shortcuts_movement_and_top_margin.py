# -*- coding: utf-8 -*-
"""
Unit tests for Desktop Shortcuts Layer:
- Adaptive top spacing for single panel (bottom) mode vs dual panel mode
- Direct interactive dragging of shortcuts (apps, files, folders)
- Permanent position saving to config and reload persistence across restarts
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QMouseEvent

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer, DesktopShortcutItem


class TestDesktopShortcutsAdaptiveAndMoving(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.bridge = ServiceBridge()
        self.temp_desktop = PROJECT_ROOT / "tests" / "temp_desktop_test"
        self.temp_desktop.mkdir(parents=True, exist_ok=True)
        config.set("desktop.shortcut_positions", {})
        self.layer = DesktopShortcutsLayer(self.bridge, self.theme, desktop_dir=self.temp_desktop)
        self.layer.resize(1280, 800)
        self.layer.show()

    def tearDown(self):
        self.layer.cleanup()
        self.layer.deleteLater()
        import shutil
        if self.temp_desktop.exists():
            shutil.rmtree(self.temp_desktop, ignore_errors=True)
        config.set("desktop.shortcut_positions", {})

    def test_adaptive_top_margin_single_vs_dual(self):
        """Top margin must adapt to 16px in single panel mode and 60px in dual panel mode."""
        # 1. Single panel mode (bottom only)
        config.set("panel.mode", "bottom", auto_save=False)
        self.layer._top_reserve = None
        self.assertEqual(self.layer.grid_start_y, 16)

        # 2. Dual panel mode
        config.set("panel.mode", "dual", auto_save=False)
        self.layer._top_reserve = None
        self.assertEqual(self.layer.grid_start_y, 60)

        # 3. Explicit set_top_reserve (from main.py when top panel height + margins is known)
        self.layer.set_top_reserve(52)
        self.assertEqual(self.layer.grid_start_y, 52)

    def test_single_panel_icons_position_at_16px(self):
        """In single panel mode, the first row of icons must start at y=16 (no 60px void)."""
        config.set("panel.mode", "bottom", auto_save=False)
        self.layer.set_top_reserve(16)
        self.layer.arrange_default_grid(reset_to_default=True)

        self.assertTrue(len(self.layer.buttons) > 0)
        first_btn = self.layer.buttons[0]
        self.assertEqual(first_btn.y(), 16)
        self.assertEqual(first_btn.x(), self.layer.GRID_START_X)

    def test_interactive_drag_moves_and_persists_position(self):
        """Dragging an icon directly moves it, snaps to grid cell, and saves permanently."""
        config.set("panel.mode", "bottom", auto_save=False)
        self.layer.set_top_reserve(16)
        self.layer.arrange_default_grid(reset_to_default=True)

        btn = self.layer.buttons[0]
        initial_x = btn.x()
        initial_y = btn.y()
        self.assertEqual(initial_x, 16)
        self.assertEqual(initial_y, 16)

        # 1. Simulate mouse press on button
        local_center = QPoint(btn.width() // 2, btn.height() // 2)
        center_global = btn.mapToGlobal(local_center)
        press_ev = QMouseEvent(
            QMouseEvent.Type.MouseButtonPress,
            local_center,
            center_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        btn.mousePressEvent(press_ev)

        # 2. Simulate mouse move to Column 3, Row 2 (delta ~ 288px right, 184px down)
        cw = self.layer.cell_width
        ch = self.layer.cell_height
        target_col = 3
        target_row = 2
        desired_x = self.layer.GRID_START_X + target_col * cw + btn.width() // 2
        desired_y = self.layer.grid_start_y + target_row * ch + btn.height() // 2
        desired_global = self.layer.mapToGlobal(QPoint(desired_x, desired_y))

        move_ev = QMouseEvent(
            QMouseEvent.Type.MouseMove,
            local_center,
            desired_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier
        )
        btn.mouseMoveEvent(move_ev)

        # Verify button moved interactively and property was set
        self.assertTrue(btn.property("dragging"))

        # 3. Simulate mouse release
        release_ev = QMouseEvent(
            QMouseEvent.Type.MouseButtonRelease,
            local_center,
            desired_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier
        )
        btn.mouseReleaseEvent(release_ev)

        # Verify dragging stopped and snapped to grid
        self.assertFalse(btn.property("dragging"))
        expected_x = self.layer.GRID_START_X + target_col * cw
        expected_y = self.layer.grid_start_y + target_row * ch
        self.assertEqual(btn.x(), expected_x)
        self.assertEqual(btn.y(), expected_y)

        # 4. Verify saved to config permanently
        saved_positions = config.get("desktop.shortcut_positions", {})
        sid = self.layer._get_shortcut_id(btn)
        self.assertIn(sid, saved_positions)
        self.assertEqual(saved_positions[sid]["col"], target_col)
        self.assertEqual(saved_positions[sid]["row"], target_row)

        # 5. Verify reloading (arrange_default_grid) keeps the shortcut at the exact saved position!
        btn.move(0, 0)
        self.layer.arrange_default_grid(reset_to_default=False)
        self.assertEqual(btn.x(), expected_x)
        self.assertEqual(btn.y(), expected_y)

    def test_create_folder_at_mouse_grid_cell(self):
        """Creating a new folder at mouse coordinates must snap to the exact grid cell and persist."""
        config.set("panel.mode", "bottom", auto_save=False)
        self.layer.set_top_reserve(16)
        self.layer.arrange_default_grid(reset_to_default=True)

        # Mouse click at x=320, y=210
        click_pos = QPoint(320, 210)
        col, row = self.layer.get_grid_cell_for_point(click_pos)

        # Create folder on disk
        folder_path = self.temp_desktop / "Yeni Klasör Test"
        folder_path.mkdir(parents=True, exist_ok=True)

        # Set pending position and reload
        self.layer.set_pending_position(folder_path, click_pos)
        self.layer.load_desktop_items()

        # Find button
        btn = next((b for b in self.layer.buttons if b.file_path and b.file_path.name == "Yeni Klasör Test"), None)
        self.assertIsNotNone(btn)

        expected_x = self.layer.GRID_START_X + col * self.layer.cell_width
        expected_y = self.layer.grid_start_y + row * self.layer.cell_height
        self.assertEqual(btn.x(), expected_x)
        self.assertEqual(btn.y(), expected_y)

        # Verify saved in config
        saved = config.get("desktop.shortcut_positions", {})
        self.assertIn("Yeni Klasör Test", saved)
        self.assertEqual(saved["Yeni Klasör Test"]["col"], col)
        self.assertEqual(saved["Yeni Klasör Test"]["row"], row)

    def test_rename_preserves_grid_position(self):
        """Renaming a desktop shortcut preserves its saved grid position in config."""
        config.set("panel.mode", "bottom", auto_save=False)
        self.layer.set_top_reserve(16)

        folder_path = self.temp_desktop / "Eski Ad"
        folder_path.mkdir(parents=True, exist_ok=True)
        self.layer.set_pending_position(folder_path, QPoint(400, 300))
        self.layer.load_desktop_items()

        btn = next((b for b in self.layer.buttons if b.file_path and b.file_path.name == "Eski Ad"), None)
        self.assertIsNotNone(btn)
        saved_before = config.get("desktop.shortcut_positions", {}).get("Eski Ad")
        self.assertIsNotNone(saved_before)

        # Simulate inline rename
        btn._is_renaming = True
        btn.name_edit.setText("Yeni Ad")
        btn._commit_rename()

        saved_after = config.get("desktop.shortcut_positions", {})
        self.assertIn("Yeni Ad", saved_after)
        self.assertEqual(saved_after["Yeni Ad"]["col"], saved_before["col"])
        self.assertEqual(saved_after["Yeni Ad"]["row"], saved_before["row"])


if __name__ == "__main__":
    unittest.main()

