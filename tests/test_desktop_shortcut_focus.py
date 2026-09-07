import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter, QImage
from PySide6.QtCore import Qt, QPoint
from src.vitre_shell.widgets import DesktopShortcutItem, DesktopShortcutsLayer
from src.vitre_shell.theme import Theme
from src.vitre_shell.core.config import config

app = QApplication.instance() or QApplication([])


class TestDesktopShortcutFocus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.theme = Theme(config)
        cls.layer = DesktopShortcutsLayer(None, cls.theme)

    def test_unfocused_vs_focused_expansion(self):
        """Tests that shortcut name is shortened when unfocused and full when focused."""
        long_name = "LinOS_Sistem_Raporu_1787932112.txt"
        item = DesktopShortcutItem(long_name, "file-text", "", theme=self.theme, layer=self.layer)
        self.layer.buttons.append(item)

        # Initial state: unfocused
        item.set_selected(False)
        self.assertEqual(item.height(), item.base_h)
        self.assertEqual(item.text(), long_name)

        # Focus / select: height should expand to show full name
        self.layer.select_button(item)
        self.assertTrue(item.property("selected"))
        self.assertGreater(item.height(), item.base_h)

        # Clear selection: height collapses back to base_h
        self.layer.clear_selection()
        self.assertFalse(item.property("selected"))
        self.assertEqual(item.height(), item.base_h)

    def test_paint_event_rendering(self):
        """Verifies paintEvent renders without errors with text shadow/outline."""
        item = DesktopShortcutItem("Yeni Klasör 3", "folder", "", theme=self.theme, layer=self.layer)
        img = QImage(120, 120, QImage.Format_ARGB32)
        p = QPainter(img)
        item.render(p, QPoint(0, 0))
        p.end()
        self.assertFalse(img.isNull())


if __name__ == "__main__":
    unittest.main()
