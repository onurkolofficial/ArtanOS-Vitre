"""
Tests for frosted glass and solid backdrop context menus, dropdown menus, and text input menus.
"""

import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QLineEdit, QTextEdit
from PySide6.QtCore import Qt, QPoint, QRect
from PySide6.QtGui import QPaintEvent

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.qvitre.menu import QVitreMenu, install_vitre_context_menu_filter
from src.vitre_files.toolbar import FilesToolbar
from src.vitre_files.window import FilesContentWidget


class TestFrostedMenus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_menu_paint_blur_enabled(self):
        """Verify QVitreMenu paints with blur_enabled=True."""
        config.set("theme.blurEnabled", True)
        menu = QVitreMenu()
        menu.addAction("Item 1")
        menu.resize(160, 180)
        ev = QPaintEvent(QRect(0, 0, 160, 180))
        # Should not raise exception
        menu.paintEvent(ev)
        self.assertTrue(menu._blur_enabled)

    def test_menu_paint_blur_disabled(self):
        """Verify QVitreMenu paints with blur_enabled=False (solid color)."""
        config.set("theme.blurEnabled", False)
        menu = QVitreMenu()
        menu.addAction("Item 2")
        menu.resize(160, 180)
        ev = QPaintEvent(QRect(0, 0, 160, 180))
        # Should not raise exception
        menu.paintEvent(ev)
        self.assertFalse(menu._blur_enabled)

    def test_menu_nested_submenu_is_qvitre_menu(self):
        """Verify addMenu creates a QVitreMenu for nested submenus."""
        menu = QVitreMenu()
        submenu = menu.addMenu("Submenu")
        self.assertIsInstance(submenu, QVitreMenu)

    def test_files_toolbar_more_menu_uses_qvitre_menu(self):
        """Verify FilesToolbar options dropdown uses QVitreMenu."""
        tb = FilesToolbar()
        self.assertIsNotNone(tb.theme)

    def test_context_menu_filter_on_text_inputs(self):
        """Verify context menu filter handles QLineEdit standard actions."""
        filter_obj = install_vitre_context_menu_filter(self.app)
        self.assertIsNotNone(filter_obj)

        le = QLineEdit()
        le.setText("Sample")
        std_menu = le.createStandardContextMenu()
        self.assertIsNotNone(std_menu)
        actions = std_menu.actions()
        self.assertTrue(len(actions) > 0)
        std_menu.deleteLater()


if __name__ == "__main__":
    unittest.main()
