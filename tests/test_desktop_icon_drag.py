# -*- coding: utf-8 -*-
"""
Test Suite: Desktop Shortcut Multi-Selection Drag & Grid Snapping
Validates that dragging single or multiple desktop shortcut icons updates their positions
to new grid cells and persists them correctly without reverting to previous positions.
"""

import sys
import unittest
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QMouseEvent

from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer, DesktopShortcutItem


class TestDesktopIconDrag(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.desktop_dir = Path(self.tmp_dir.name)
        self.bridge = ServiceBridge()
        self.theme = Theme(config)
        self.layer = DesktopShortcutsLayer(self.bridge, self.theme, desktop_dir=self.desktop_dir)
        self.layer.resize(1024, 768)

    def tearDown(self):
        self.tmp_dir.cleanup()
        self.layer.deleteLater()

    def test_single_icon_drag_and_snap(self):
        """Moving a single icon updates its position to the nearest grid cell."""
        p1 = self.desktop_dir / "file1.txt"
        p1.write_text("1")
        b1 = DesktopShortcutItem("File 1", "file", "echo 1", self.bridge, self.theme, self.layer, file_path=p1, parent=self.layer)
        self.layer.buttons = [b1]
        self.layer.arrange_default_grid()

        orig_pos = b1.pos()
        cw = self.layer.cell_width
        # Move b1 by 2 columns
        b1.move(orig_pos.x() + cw * 2, orig_pos.y())
        self.layer.snap_buttons_to_grid([b1])

        self.assertNotEqual(b1.pos(), orig_pos)
        self.assertEqual(b1.x(), orig_pos.x() + cw * 2)
        self.assertEqual(b1.y(), orig_pos.y())

    def test_multi_icon_drag_and_snap(self):
        """Moving multiple selected icons updates all their positions without reverting to old positions."""
        p1 = self.desktop_dir / "file1.txt"
        p2 = self.desktop_dir / "file2.txt"
        p3 = self.desktop_dir / "file3.txt"
        p1.write_text("1")
        p2.write_text("2")
        p3.write_text("3")

        b1 = DesktopShortcutItem("File 1", "file", "echo 1", self.bridge, self.theme, self.layer, file_path=p1, parent=self.layer)
        b2 = DesktopShortcutItem("File 2", "file", "echo 2", self.bridge, self.theme, self.layer, file_path=p2, parent=self.layer)
        b3 = DesktopShortcutItem("File 3", "file", "echo 3", self.bridge, self.theme, self.layer, file_path=p3, parent=self.layer)
        self.layer.buttons = [b1, b2, b3]
        self.layer.arrange_default_grid()

        pos1_orig = b1.pos()
        pos2_orig = b2.pos()
        pos3_orig = b3.pos()

        # Select b1 and b2
        self.layer.select_button(b1)
        self.layer.select_button(b2)
        self.assertEqual(len(self.layer.selected_buttons()), 2)

        cw = self.layer.cell_width
        ch = self.layer.cell_height

        # Move b1 and b2 to the right by 2 columns
        b1.move(pos1_orig.x() + cw * 2, pos1_orig.y())
        b2.move(pos2_orig.x() + cw * 2, pos2_orig.y())

        # Snap moved buttons
        self.layer.snap_buttons_to_grid([b1, b2])

        # Verify b1 and b2 did NOT revert to their old positions
        self.assertNotEqual(b1.pos(), pos1_orig)
        self.assertNotEqual(b2.pos(), pos2_orig)
        self.assertEqual(b1.x(), pos1_orig.x() + cw * 2)
        self.assertEqual(b2.x(), pos2_orig.x() + cw * 2)

        # Verify b3 (unmoved) remained in place
        self.assertEqual(b3.pos(), pos3_orig)

    def test_mouse_events_multi_drag(self):
        """Full simulation of mouse press, drag move and release on a multi-selection."""
        p1 = self.desktop_dir / "doc_a.txt"
        p2 = self.desktop_dir / "doc_b.txt"
        p1.write_text("a")
        p2.write_text("b")

        b1 = DesktopShortcutItem("Doc A", "file", "echo a", self.bridge, self.theme, self.layer, file_path=p1, parent=self.layer)
        b2 = DesktopShortcutItem("Doc B", "file", "echo b", self.bridge, self.theme, self.layer, file_path=p2, parent=self.layer)
        self.layer.buttons = [b1, b2]
        self.layer.arrange_default_grid()

        pos1_orig = b1.pos()
        pos2_orig = b2.pos()

        # Both selected
        self.layer.select_button(b1)
        self.layer.select_button(b2)

        # Mouse press on b1
        press_global = b1.mapToGlobal(QPoint(10, 10))
        press_ev = QMouseEvent(
            QMouseEvent.Type.MouseButtonPress,
            QPoint(10, 10),
            press_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        b1.mousePressEvent(press_ev)

        # Mouse drag move by 200px right, 50px down
        move_global = press_global + QPoint(200, 50)
        move_ev = QMouseEvent(
            QMouseEvent.Type.MouseMove,
            QPoint(210, 60),
            move_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        b1.mouseMoveEvent(move_ev)
        self.assertTrue(getattr(b1, "_is_dragging_item", False))

        # Mouse release
        release_ev = QMouseEvent(
            QMouseEvent.Type.MouseButtonRelease,
            QPoint(210, 60),
            move_global,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        b1.mouseReleaseEvent(release_ev)

        # Assert neither button reverted back to origin
        self.assertNotEqual(b1.pos(), pos1_orig)
        self.assertNotEqual(b2.pos(), pos2_orig)


if __name__ == "__main__":
    unittest.main()

