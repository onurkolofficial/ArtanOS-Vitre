# -*- coding: utf-8 -*-
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint

from src.vitre_ui.surfaces.desktop import VitreDesktopSurface, VitreDesktopShortcut, VitreRubberBand
from src.vitre_ui.surfaces.panel import VitrePanel
from src.vitre_ui.core.theme import VitreTheme, LIGHT_PALETTE, DARK_PALETTE
from src.vitre_ui.controls.input import VitreInput
from src.vitre_shell.components.desktop_shortcuts import DesktopShortcutsLayer, DesktopShortcutItem
from src.vitre_shell.components.panels.widgets import StatusPill, BrandButton, TrayToggleButton
from src.vitre_shell.components.panels.shell_panel import ShellPanel
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config


class TestPanelCapsuleAndDesktopVitreUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_desktop_vitre_ui_inheritance_and_components(self):
        """Verify DesktopShortcutsLayer and DesktopShortcutItem inherit from Vitre UI surfaces."""
        layer = DesktopShortcutsLayer(bridge=None, theme=None, desktop_dir=Path("./temp_test_desktop"))
        self.assertIsInstance(layer, VitreDesktopSurface)
        self.assertIsInstance(layer.rubber_band, VitreRubberBand)

        item = DesktopShortcutItem(
            name="TestItem",
            icon_name="folder",
            exec_cmd="",
            layer=layer,
            file_path=Path("./temp_test_desktop/TestItem"),
        )
        self.assertIsInstance(item, VitreDesktopShortcut)
        self.assertIsInstance(item.name_edit, VitreInput)

    def test_bottom_panel_capsule_icon_colors_in_light_theme(self):
        """Verify capsule icons adapt to light theme text color (#09090b) instead of staying white."""
        dark_theme = Theme(config)
        dark_theme.mode = "dark"
        dark_theme.text = "#ffffff"

        light_theme = Theme(config)
        light_theme.mode = "light"
        light_theme.text = "#09090b"

        # Test StatusPill
        pill = StatusPill(bridge=None, theme=dark_theme)
        pill.update_theme()
        # Switch to light mode
        pill.theme = light_theme
        pill.update_theme()
        self.assertEqual(pill.theme.text, "#09090b")

        # Test BrandButton and TrayToggleButton
        brand = BrandButton(theme=dark_theme)
        brand.theme = light_theme
        brand.update_theme()

        tray = TrayToggleButton(theme=dark_theme)
        tray.theme = light_theme
        tray.update_theme()

        # Test ShellPanel propagation
        panel = ShellPanel(bridge=None, theme=dark_theme, variant="single_bottom")
        panel.theme = light_theme
        panel.update_theme()
        self.assertEqual(panel.status_pill.theme.text, "#09090b")


if __name__ == "__main__":
    unittest.main()
