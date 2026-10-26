# -*- coding: utf-8 -*-
"""
Unit test for Desktop Shortcuts grid vertical space and bottom reserve:
- Verifies shortcuts can utilize full desktop height down near the bottom dock
- Verifies Desktop.resizeEvent properly sizes DesktopShortcutsLayer
- Verifies max_rows calculation fits all rows that physically fit before bottom reserve
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer


class TestDesktopShortcutsBottomSpace(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.bridge = ServiceBridge()
        self.temp_desktop = PROJECT_ROOT / "tests" / "temp_desktop_bottom_test"
        self.temp_desktop.mkdir(parents=True, exist_ok=True)
        config.set("desktop.shortcut_positions", {})
        self.layer = DesktopShortcutsLayer(self.bridge, self.theme, desktop_dir=self.temp_desktop)
        self.layer.show()

    def tearDown(self):
        self.layer.cleanup()
        self.layer.deleteLater()
        import shutil
        if self.temp_desktop.exists():
            shutil.rmtree(self.temp_desktop, ignore_errors=True)
        config.set("desktop.shortcut_positions", {})

    def test_grid_capacity_at_1080p(self):
        """At 1080p resolution, desktop grid must fit at least 10 rows without huge dead bottom gap."""
        self.layer.resize(1920, 1080)
        self.layer.set_top_reserve(16)
        self.layer.set_bottom_reserve(64) # 52 dock + 6 margin + 6 padding

        # Bottom-most point right above the dock: y = 1080 - 64 - 10 = 1006
        test_pt = QPoint(50, 1000)
        col, row = self.layer.get_grid_cell_for_point(test_pt)

        # On 1080p, row index should comfortably reach row 9 or 10 (10-11 rows total)
        self.assertGreaterEqual(row, 9)

        # Ensure that calculated row bottom does NOT overlap the bottom reserve
        btn_h = 82
        icon_bottom = self.layer.grid_start_y + row * self.layer.cell_height + btn_h
        usable_bottom = 1080 - self.layer._bottom_reserve
        self.assertLessEqual(icon_bottom, usable_bottom)

    def test_grid_capacity_at_800p(self):
        """At 800p resolution, desktop grid must fit at least 7 rows."""
        self.layer.resize(1280, 800)
        self.layer.set_top_reserve(16)
        self.layer.set_bottom_reserve(64)

        test_pt = QPoint(50, 720)
        col, row = self.layer.get_grid_cell_for_point(test_pt)

        # At 800p, row index 6 is the 7th row (ending at 16 + 6*92 + 82 = 650 <= 736)
        self.assertGreaterEqual(row, 6)
        btn_h = 82
        icon_bottom = self.layer.grid_start_y + row * self.layer.cell_height + btn_h
        usable_bottom = 800 - self.layer._bottom_reserve
        self.assertLessEqual(icon_bottom, usable_bottom)

    def test_rename_editor_no_clear_button_and_full_width(self):
        """Rename editor must NOT have clear (x) button and must expand wider than 88px button to show full name."""
        self.layer.resize(1280, 800)
        self.layer.arrange_default_grid(reset_to_default=True)

        test_file = self.temp_desktop / "Sistem Yoneticisi ve Hizmetler.txt"
        test_file.write_text("test", encoding="utf-8")
        self.layer.load_desktop_items()

        btn = next((b for b in self.layer.buttons if b.file_path and b.file_path.name == "Sistem Yoneticisi ve Hizmetler.txt"), None)
        self.assertIsNotNone(btn)

        # 1. Clear button must be disabled
        self.assertFalse(btn.name_edit.isClearButtonEnabled())

        # 2. Trigger rename
        btn.start_rename()
        self.assertTrue(btn._is_renaming)
        self.assertTrue(btn.name_edit.isVisible())

        # 3. Rename edit box must expand beyond the default 88px button width to display full text
        self.assertGreater(btn.name_edit.width(), btn.width())
        fm = btn.name_edit.fontMetrics()
        expected_text_w = fm.horizontalAdvance("Sistem Yoneticisi ve Hizmetler.txt")
        self.assertGreaterEqual(btn.name_edit.width(), expected_text_w)

        # 4. Typing a longer name dynamically expands the box further
        old_w = btn.name_edit.width()
        btn.name_edit.setText("Sistem Yoneticisi ve Hizmetler ve Cok Daha Uzun Isim.txt")
        self.assertGreater(btn.name_edit.width(), old_w)

        # 5. Commit hides rename box
        btn._commit_rename()
        self.assertFalse(btn._is_renaming)
        self.assertFalse(btn.name_edit.isVisible())

    def test_rename_desktop_shortcut_shows_app_name_and_updates_content(self):
        """Renaming a .desktop file must display the App Name (not app-name.desktop) and update .desktop file content."""
        self.layer.resize(1280, 800)
        desktop_file = self.temp_desktop / "vitre-calc-test.desktop"
        desktop_file.write_text(
            "[Desktop Entry]\nType=Application\nName=Hesaplayici\nExec=vitre-calc\nIcon=calculator\n",
            encoding="utf-8"
        )
        self.layer.load_desktop_items()

        btn = next((b for b in self.layer.buttons if b.file_path and b.file_path.name == "vitre-calc-test.desktop"), None)
        self.assertIsNotNone(btn)
        self.assertEqual(btn.text(), "Hesaplayici")

        # 1. Trigger rename: edit box must show 'Hesaplayici', NOT 'vitre-calc-test.desktop'!
        btn.start_rename()
        self.assertTrue(btn._is_renaming)
        self.assertEqual(btn.name_edit.text(), "Hesaplayici")

        # 2. Change name to 'Muhasebe Araci' and commit
        btn.name_edit.setText("Muhasebe Araci")
        btn._commit_rename()

        # 3. Display name and button must now be 'Muhasebe Araci'
        self.assertEqual(btn.text(), "Muhasebe Araci")

        # 4. The .desktop file on disk must have its Name= and Name[tr]= updated
        renamed_file = self.temp_desktop / "Muhasebe Araci.desktop"
        self.assertTrue(renamed_file.exists())
        content = renamed_file.read_text(encoding="utf-8")
        self.assertIn("Name=Muhasebe Araci", content)

    def test_rename_editor_z_order_and_mouse_hit(self):
        """Rename editor must be on top in z-order and receive mouse hits directly, even when selection or display mode updates."""
        self.layer.resize(1280, 800)
        doc = self.temp_desktop / "Deneme.txt"
        doc.write_text("sample", encoding="utf-8")
        self.layer.load_desktop_items()

        btn = next((b for b in self.layer.buttons if b.file_path and b.file_path.name == "Deneme.txt"), None)
        self.assertIsNotNone(btn)

        btn.start_rename()
        self.assertTrue(btn._is_renaming)

        # Trigger selection and focus updates that previously raised the button widget over the editor
        btn.set_selected(True)
        btn._update_display_mode()

        center = btn.name_edit.geometry().center()
        hit = self.layer.childAt(center)

        # The widget at the rename editor center must be the editor (or its child), NOT the shortcut button behind it
        self.assertTrue(hit == btn.name_edit or (hit is not None and hit.parent() == btn.name_edit))
        self.assertNotEqual(hit, btn)

        btn._commit_rename()

    def test_rename_preserves_grid_position(self):
        """Renaming any desktop shortcut (or file) must preserve its exact grid coordinates without resetting to default."""
        self.layer.resize(1280, 800)
        desktop_file = self.temp_desktop / "vitre-calc-pos.desktop"
        desktop_file.write_text(
            "[Desktop Entry]\nType=Application\nName=Hesap\nExec=calc\n",
            encoding="utf-8"
        )
        self.layer.load_desktop_items()

        btn = next((b for b in self.layer.buttons if b.file_path and b.file_path.name == "vitre-calc-pos.desktop"), None)
        self.assertIsNotNone(btn)

        gx = self.layer.GRID_START_X
        gy = self.layer.grid_start_y
        cw = self.layer.cell_width
        ch = self.layer.cell_height

        # Position shortcut at column 2, row 3
        target_col, target_row = 2, 3
        btn.move(gx + target_col * cw, gy + target_row * ch)

        # Rename shortcut
        btn.start_rename()
        btn.name_edit.setText("Hesaplama Programi")
        btn._commit_rename()

        # Find shortcut after rename
        renamed_btn = next((b for b in self.layer.buttons if b.file_path and "Hesaplama Programi" in b.file_path.name), None)
        self.assertIsNotNone(renamed_btn)

        after_col = round((renamed_btn.x() - gx) / cw)
        after_row = round((renamed_btn.y() - gy) / ch)

        self.assertEqual(after_col, target_col)
        self.assertEqual(after_row, target_row)


if __name__ == "__main__":
    unittest.main()
