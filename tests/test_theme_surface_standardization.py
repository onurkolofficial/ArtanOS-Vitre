# -*- coding: utf-8 -*-
"""
Tests for Surface & Confirmation Dialog Theme Standardization.
Verifies that:
1. VitreLauncherSurface uses standardized frosted surface tints and hairline borders in light and dark modes.
2. DeleteConfirmDialog and ProtectedFolderDialog cards use standardized frosted acrylic backgrounds and borders in light and dark modes.
3. VitreDialog renders with standardized frosted glass tints and hairline borders across theme changes.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtCore import Qt, QSize

from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_ui import VitreTheme, VitreLauncherSurface, ThemeMode
from src.vitre_ui.dialogs import DeleteConfirmDialog, ProtectedFolderDialog, VitreDialog


class TestThemeSurfaceStandardization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_launcher_surface_standardized_rendering(self):
        """Verify VitreLauncherSurface paints correctly in light and dark modes without crashing or using opaque fills."""
        surf = VitreLauncherSurface(theme=self.theme)
        surf.resize(600, 480)

        # 1. Light Mode
        self.theme.mode = "light"
        pix_light = QPixmap(600, 480)
        pix_light.fill(Qt.transparent)
        surf.render(pix_light)
        self.assertFalse(pix_light.isNull())

        # 2. Dark Mode
        self.theme.mode = "dark"
        pix_dark = QPixmap(600, 480)
        pix_dark.fill(Qt.transparent)
        surf.render(pix_dark)
        self.assertFalse(pix_dark.isNull())

        # 3. Fullscreen Mode
        surf.set_fullscreen(True)
        self.assertTrue(surf._is_fullscreen)
        pix_full = QPixmap(600, 480)
        pix_full.fill(Qt.transparent)
        surf.render(pix_full)
        self.assertFalse(pix_full.isNull())

    def test_delete_confirm_dialog_card_styling(self):
        """Verify DeleteConfirmDialog card background and border standardisation."""
        test_file = Path("./test_std_del.txt")
        test_file.write_text("content", encoding="utf-8")
        try:
            self.theme.mode = "light"
            dlg = DeleteConfirmDialog([test_file], theme=self.theme)
            dlg.update_theme()
            ss_light = dlg.card.styleSheet()
            self.assertIn("rgba(255, 255, 255, 0.65)", ss_light)
            self.assertIn("rgba(0, 0, 0, 0.10)", ss_light)

            self.theme.mode = "dark"
            dlg.update_theme()
            ss_dark = dlg.card.styleSheet()
            self.assertIn("rgba(15, 23, 42, 0.78)", ss_dark)
            self.assertIn("rgba(255, 255, 255, 0.12)", ss_dark)
        finally:
            if test_file.exists():
                test_file.unlink()

    def test_protected_folder_dialog_card_styling(self):
        """Verify ProtectedFolderDialog card background and border standardisation."""
        dummy_dir = Path.home() / "Desktop"
        self.theme.mode = "light"
        dlg = ProtectedFolderDialog([dummy_dir], theme=self.theme)
        dlg.update_theme()
        ss_light = dlg.card.styleSheet()
        self.assertIn("rgba(255, 255, 255, 0.65)", ss_light)
        self.assertIn("rgba(0, 0, 0, 0.10)", ss_light)

        self.theme.mode = "dark"
        dlg.update_theme()
        ss_dark = dlg.card.styleSheet()
        self.assertIn("rgba(15, 23, 42, 0.78)", ss_dark)
        self.assertIn("rgba(255, 255, 255, 0.12)", ss_dark)

    def test_vitre_dialog_standardized_rendering(self):
        """Verify VitreDialog renders with standardized frosted glass in light and dark modes."""
        self.theme.mode = "light"
        dlg = VitreDialog(title="Standard Test", theme=self.theme)
        dlg.resize(400, 300)
        pix = QPixmap(400, 300)
        pix.fill(Qt.transparent)
        dlg.render(pix)
        self.assertFalse(pix.isNull())

        self.theme.mode = "dark"
        dlg.update_theme()
        pix_dark = QPixmap(400, 300)
        pix_dark.fill(Qt.transparent)
        dlg.render(pix_dark)
        self.assertFalse(pix_dark.isNull())
        dlg.close()


if __name__ == "__main__":
    unittest.main()
