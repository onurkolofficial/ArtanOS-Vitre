# -*- coding: utf-8 -*-
"""
Tests for System Tray and Launcher Power Button Vitre UI Migration.
Verifies that:
1. Launcher Power button uses VitreButton with variant='danger' and danger palette colors.
2. Panel TrayToggleButton uses VitreButton, handles checked open/close states, and updates chevron.
3. SystemTrayFlyout inherits from VitreSurface with frosted glass acrylic styling.
4. SystemTrayFlyout uses VitreTrayTile (VitreButton) for GPU and Mail tiles with notification badge support.
5. Theme changes cleanly propagate across panel tray button and flyout tiles.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QSize, QPoint

from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_ui import (
    VitreTheme,
    VitreSurface,
    VitreButton,
    VitreBadge,
    ThemeMode,
)
from src.vitre_shell.components.launcher import Launcher
from src.vitre_shell.components.panels.widgets import TrayToggleButton, GpuPill, MailPill
from src.vitre_shell.components.quick_settings import SystemTrayFlyout, VitreTrayTile


class DummyBridge:
    def __init__(self):
        self.launched = []

    def launch_app(self, cmd):
        self.launched.append(cmd)


class TestSystemTrayVitreUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_launcher_power_button_danger_variant(self):
        """Verify Launcher footer power button uses VitreButton with danger variant and red styling."""
        launcher = Launcher(DummyBridge(), self.theme)
        self.assertIsInstance(launcher.power_btn, VitreButton)
        self.assertIn(launcher.power_btn.variant, ("danger", "danger_solid"))
        self.assertEqual(launcher.power_btn.size_variant, "icon")
        self.assertEqual(launcher.power_btn.objectName(), "launcherPowerBtn")
        self.assertFalse(launcher.power_btn.icon().isNull())

        # Test update_theme keeps danger color
        self.theme.mode = "light"
        launcher.update_theme(self.theme)
        self.assertFalse(launcher.power_btn.icon().isNull())

        self.theme.mode = "dark"
        launcher.update_theme(self.theme)
        self.assertFalse(launcher.power_btn.icon().isNull())

    def test_tray_toggle_button_vitre_ui(self):
        """Verify TrayToggleButton inherits from VitreButton and toggles checked state and chevrons."""
        tray_btn = TrayToggleButton(self.theme)
        self.assertIsInstance(tray_btn, VitreButton)
        self.assertEqual(tray_btn.variant, "ghost")
        self.assertEqual(tray_btn.size_variant, "icon")
        self.assertEqual(tray_btn.objectName(), "trayBtn")
        self.assertTrue(tray_btn.isCheckable())
        self.assertFalse(tray_btn.isChecked())

        # Toggle open
        tray_btn.set_open(True)
        self.assertTrue(tray_btn.is_open)
        self.assertTrue(tray_btn.isChecked())

        # Toggle close
        tray_btn.set_open(False)
        self.assertFalse(tray_btn.is_open)
        self.assertFalse(tray_btn.isChecked())

        # Palette update
        pal = VitreTheme.current()
        tray_btn.apply_palette(pal)
        self.assertFalse(tray_btn.icon().isNull())

    def test_system_tray_flyout_vitre_surface(self):
        """Verify SystemTrayFlyout inherits from VitreSurface with frosted acrylic base."""
        bridge = DummyBridge()
        flyout = SystemTrayFlyout(bridge, self.theme)
        flyout.show()
        self.assertIsInstance(flyout, VitreSurface)
        self.assertEqual(flyout.objectName(), "trayPanel")
        self.assertIsNotNone(flyout.animator)

        # When no tiles are registered, empty state is displayed
        flyout._gpu_tile = None
        flyout._mail_tile = None
        flyout._reposition_tray_tiles()
        self.assertFalse(flyout.empty_container.isHidden())
        self.assertTrue(flyout.grid_container.isHidden())
        from src.vitre_shell.core.i18n import _
        self.assertEqual(flyout.empty_lbl.text(), _("No running applications"))

    def test_system_tray_flyout_gpu_and_mail_tiles(self):
        """Verify SystemTrayFlyout generates VitreTrayTile instances with notification badge."""
        bridge = DummyBridge()
        flyout = SystemTrayFlyout(bridge, self.theme)
        flyout.show()

        # 1. Update GPU
        class DummyGpuInfo:
            vendor = "nvidia"
            name = "NVIDIA GeForce RTX 4090"
            utilization = 45.0
            temperature = 58.0
            vram_used_mb = 4096
            vram_total_mb = 24576

        flyout._on_gpu_updated(DummyGpuInfo())

        self.assertIsNotNone(flyout._gpu_tile)
        self.assertIsInstance(flyout._gpu_tile, VitreTrayTile)
        self.assertIsInstance(flyout._gpu_tile, VitreButton)
        self.assertEqual(flyout._gpu_tile.variant, "secondary")
        self.assertEqual(flyout._gpu_tile.objectName(), "trayGridTile")
        self.assertIn("NVIDIA", flyout._gpu_tile.toolTip())
        self.assertTrue(flyout.empty_container.isHidden())
        self.assertFalse(flyout.grid_container.isHidden())

        # 2. Update Mail with unread count
        flyout._on_mail_tray_updated({"unread": 3, "tooltip": "Vitre Mail (3 unread)"})

        self.assertIsNotNone(flyout._mail_tile)
        self.assertIsInstance(flyout._mail_tile, VitreTrayTile)
        self.assertIsInstance(flyout._mail_tile, VitreButton)
        self.assertEqual(flyout._mail_tile._badge, "3")
        self.assertEqual(flyout._mail_tile.toolTip(), "Vitre Mail (3 unread)")

        # 3. Test repositioning
        flyout._reposition_tray_tiles()
        self.assertEqual(flyout.grid.count(), 2)

        # 4. Retranslate UI
        flyout.retranslate_ui()
        self.assertIn("NVIDIA", flyout._gpu_tile.toolTip())

        # 5. Palette update
        pal = VitreTheme.current()
        flyout.apply_palette(pal)
        self.assertEqual(flyout._gpu_tile.variant, "secondary")


if __name__ == "__main__":
    unittest.main()
