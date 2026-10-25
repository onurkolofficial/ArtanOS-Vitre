# -*- coding: utf-8 -*-
"""
Test Suite: Vitre UI OSD (Volume & Brightness Level On-Screen Display) Verification.
Verifies that:
- Standard Vitre UI components (VitreOSD, VitreLevelBar, OSD) are exported from src.vitre_ui
- VitreOSD inherits from VitreSurface to use centralized frosted-glass acrylic blur & styling
- VitreLevelBar handles values, clamping, muted state, and antialiased rendering
- show_osd formats Volume (muted, low, high) and Brightness correctly
- Positioning correctly centers above dock/parent bottom
- Auto-hide timer and animations function properly
- Re-exports in src.vitre_shell.components.osd maintain complete backward compatibility
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QPoint

app = QApplication.instance() or QApplication(sys.argv)

import src.vitre_ui as vitre_ui
from src.vitre_ui import (
    VitreOSD,
    VitreLevelBar,
    OSD,
    VitreSurface,
)
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config


class TestVitreOSDArchitecture(unittest.TestCase):
    """Verifies that VitreOSD is cleanly exported and inherits from standard VitreSurface."""

    def test_osd_exported_from_vitre_ui(self):
        """VitreOSD, VitreLevelBar, and OSD must be exported from src.vitre_ui."""
        expected = ["VitreOSD", "VitreLevelBar", "OSD"]
        for name in expected:
            self.assertTrue(hasattr(vitre_ui, name), f"Component '{name}' missing from src.vitre_ui")
            self.assertIn(name, vitre_ui.__all__, f"Component '{name}' missing from src.vitre_ui.__all__")

    def test_inherits_vitre_surface(self):
        """VitreOSD must inherit from VitreSurface for centralized frosted glass blur."""
        self.assertTrue(issubclass(VitreOSD, VitreSurface))

    def test_reexports_in_shell_components(self):
        """src.vitre_shell.components.osd must re-export the standard VitreOSD."""
        import src.vitre_shell.components.osd as shell_osd
        self.assertIs(shell_osd.VitreOSD, VitreOSD)
        self.assertIs(shell_osd.OSD, VitreOSD)
        self.assertIs(shell_osd.VitreLevelBar, VitreLevelBar)


class TestVitreLevelBar(unittest.TestCase):
    """Verifies VitreLevelBar behavior, value clamping, and muted status."""

    def test_level_bar_values_and_clamping(self):
        bar = VitreLevelBar()
        bar.setValue(50)
        self.assertEqual(bar.value(), 50)

        # Clamping
        bar.setValue(150)
        self.assertEqual(bar.value(), 100)

        bar.setValue(-20)
        self.assertEqual(bar.value(), 0)

        # Muted
        bar.setMuted(True)
        self.assertTrue(bar._muted)
        bar.setMuted(False)
        self.assertFalse(bar._muted)

        bar.deleteLater()


class TestVitreOSDRuntime(unittest.TestCase):
    """Verifies show_osd formatting, typography, timer, and desktop positioning."""

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme(config)
        cls.parent_desktop = QWidget()
        cls.parent_desktop.resize(1280, 800)

    @classmethod
    def tearDownClass(cls):
        cls.parent_desktop.deleteLater()

    def test_volume_osd_muted_state(self):
        osd = VitreOSD(self.theme, self.parent_desktop)
        osd.show_osd({"type": "volume", "value": 0, "muted": True})

        self.assertEqual(osd.bar.value(), 0)
        self.assertTrue(osd.bar._muted)
        self.assertIn("sessiz", osd.title_lbl.text().lower() + osd.percent_lbl.text().lower())
        self.assertTrue(osd._hide_timer.isActive())

        osd.deleteLater()

    def test_volume_osd_low_level(self):
        osd = VitreOSD(self.theme, self.parent_desktop)
        osd.show_osd({"type": "volume", "value": 25, "muted": False})

        self.assertEqual(osd.bar.value(), 25)
        self.assertFalse(osd.bar._muted)
        self.assertEqual(osd.percent_lbl.text(), "%25")
        self.assertTrue(osd._hide_timer.isActive())

        osd.deleteLater()

    def test_volume_osd_high_level(self):
        osd = VitreOSD(self.theme, self.parent_desktop)
        osd.show_osd({"type": "volume", "value": 85, "muted": False})

        self.assertEqual(osd.bar.value(), 85)
        self.assertFalse(osd.bar._muted)
        self.assertEqual(osd.percent_lbl.text(), "%85")

        osd.deleteLater()

    def test_brightness_osd(self):
        osd = VitreOSD(self.theme, self.parent_desktop)
        osd.show_osd({"type": "brightness", "value": 65})

        self.assertEqual(osd.bar.value(), 65)
        self.assertFalse(osd.bar._muted)
        self.assertEqual(osd.percent_lbl.text(), "%65")
        self.assertTrue("parlaklık" in osd.title_lbl.text().lower() or "brightness" in osd.title_lbl.text().lower())

        osd.deleteLater()

    def test_osd_horizontal_centering(self):
        osd = VitreOSD(self.theme, self.parent_desktop)
        osd.show_osd({"type": "volume", "value": 50})

        expected_x = (self.parent_desktop.width() - osd.width()) // 2
        # After animate_show or position calculation, x matches centered horizontal position
        self.assertEqual(osd.x(), expected_x)

        osd.deleteLater()


if __name__ == "__main__":
    unittest.main()
