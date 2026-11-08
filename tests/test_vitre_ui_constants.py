# -*- coding: utf-8 -*-
"""
Tests for Vitre UI Centralized Constants (src/vitre_ui/constants).
Verifies:
- All constants submodules (colors, typography, animations, theme) import cleanly.
- Colors engine and VitrePalette synchronize with constants.
- theme_helper.py properly leverages centralized default tokens.
- Typography scale and weight dictionaries match design specifications.
- Animation and metric tokens are consistent and accessible.
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_ui import constants
from src.vitre_ui.constants import (
    colors,
    typography,
    animations,
    theme,
    COLOR_VITRE_CYAN,
    COLOR_SLATE_900,
    COLOR_WHITE,
    COLOR_BLACK,
    TYPOGRAPHY_SIZES,
    FONT_WEIGHT_NUMBERS,
    FONT_FAMILY_DEFAULT,
    DURATION_FAST,
    DURATION_NORMAL,
    RADIUS_SM,
    RADIUS_MD,
    RADIUS_LG,
    LIGHT_THEME_DEFAULTS,
    DARK_THEME_DEFAULTS,
)
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_settings.core.theme_helper import get_theme_tokens, get_theme_mode


class TestVitreUIConstants(unittest.TestCase):
    """Tests the centralized constants subsystem."""

    def test_colors_constants(self):
        """Verifies color tokens and their alignment with Colors engine."""
        self.assertEqual(COLOR_VITRE_CYAN, "#38bdf8")
        self.assertEqual(Colors.VITRE_CYAN, COLOR_VITRE_CYAN)
        self.assertEqual(Colors.SLATE_900, COLOR_SLATE_900)
        self.assertEqual(Colors.WHITE, COLOR_WHITE)
        self.assertEqual(Colors.BLACK, COLOR_BLACK)

        # Check raw hex values exist
        self.assertTrue(colors.COLOR_DANGER.startswith("#"))
        self.assertTrue(colors.COLOR_SUCCESS.startswith("#"))
        self.assertTrue(colors.COLOR_WARNING.startswith("#"))

    def test_typography_constants(self):
        """Verifies typography scales, font weights, and semantic maps."""
        self.assertEqual(FONT_FAMILY_DEFAULT, "Inter")
        self.assertEqual(TYPOGRAPHY_SIZES["display"], 28)
        self.assertEqual(TYPOGRAPHY_SIZES["title"], 20)
        self.assertEqual(TYPOGRAPHY_SIZES["subtitle"], 15)
        self.assertEqual(TYPOGRAPHY_SIZES["body"], 13)
        self.assertEqual(TYPOGRAPHY_SIZES["code"], 12)
        self.assertEqual(TYPOGRAPHY_SIZES["caption"], 11)
        self.assertEqual(TYPOGRAPHY_SIZES["small"], 10)

        self.assertEqual(FONT_WEIGHT_NUMBERS["normal"], 400)
        self.assertEqual(FONT_WEIGHT_NUMBERS["medium"], 500)
        self.assertEqual(FONT_WEIGHT_NUMBERS["semibold"], 600)
        self.assertEqual(FONT_WEIGHT_NUMBERS["bold"], 700)

    def test_animations_constants(self):
        """Verifies animation timing and duration tokens."""
        self.assertEqual(DURATION_FAST, 100)
        self.assertEqual(DURATION_NORMAL, 130)
        self.assertEqual(animations.DURATION_SLOW, 300)
        self.assertEqual(animations.DURATION_CROSSFADE, 250)
        self.assertEqual(animations.DELAY_TOOLTIP_SHOW, 400)
        self.assertEqual(animations.DELAY_DOCK_PREVIEW, 180)

    def test_theme_metrics_and_defaults(self):
        """Verifies corner radii, layout metrics, and theme defaults."""
        self.assertEqual(RADIUS_SM, 6)
        self.assertEqual(RADIUS_MD, 10)
        self.assertEqual(RADIUS_LG, 16)
        self.assertEqual(theme.DOCK_BUTTON_SIZE, 42)
        self.assertEqual(theme.DOCK_ICON_SIZE, 28)

        # LIGHT_THEME_DEFAULTS check
        self.assertIn("text_primary", LIGHT_THEME_DEFAULTS)
        self.assertIn("bg_card", LIGHT_THEME_DEFAULTS)
        self.assertIn("border", LIGHT_THEME_DEFAULTS)
        self.assertIn("accent", LIGHT_THEME_DEFAULTS)
        self.assertEqual(LIGHT_THEME_DEFAULTS["text_primary"], "#0f172a")

        # DARK_THEME_DEFAULTS check
        self.assertIn("text_primary", DARK_THEME_DEFAULTS)
        self.assertIn("bg_card", DARK_THEME_DEFAULTS)
        self.assertIn("border", DARK_THEME_DEFAULTS)
        self.assertIn("accent", DARK_THEME_DEFAULTS)
        self.assertEqual(DARK_THEME_DEFAULTS["text_primary"], "#ffffff")

    def test_theme_helper_integration(self):
        """Verifies theme_helper.get_theme_tokens resolves using centralized constants."""
        VitreTheme.set_mode("dark")
        tokens_dark = get_theme_tokens("dark")
        self.assertEqual(tokens_dark["mode"], "dark")
        self.assertFalse(tokens_dark["is_light"])
        self.assertEqual(tokens_dark["card_bg"], VitreTheme.current().bg_card)
        self.assertEqual(tokens_dark["text_bright"], DARK_THEME_DEFAULTS["text_bright"])

        VitreTheme.set_mode("light")
        tokens_light = get_theme_tokens("light")
        self.assertEqual(tokens_light["mode"], "light")
        self.assertTrue(tokens_light["is_light"])
        self.assertEqual(tokens_light["text_bright"], LIGHT_THEME_DEFAULTS["text_bright"])
        self.assertEqual(tokens_light["sidebar_btn_active_border"], LIGHT_THEME_DEFAULTS["sidebar_btn_active_border"])

        # Reset back to dark
        VitreTheme.set_mode("dark")

    def test_settings_redesigned_icons(self):
        """Verifies redesigned Vitre UI SVG icons for home, time, and storage."""
        from PySide6.QtWidgets import QApplication
        from src.vitre_ui.core.svgicons import SvgIconHelper
        from src.vitre_settings.core.constants import NAV_STRUCTURE, TAB_HOME, TAB_DATETIME, TAB_STORAGE
        import sys

        _app = QApplication.instance() or QApplication(sys.argv)

        for icon_name in ("home", "time", "storage", "clock", "harddrive"):
            pix = SvgIconHelper.pixmap(icon_name, "#38bdf8", 24)
            self.assertFalse(pix.isNull(), f"Icon '{icon_name}' returned null pixmap")
            self.assertEqual(pix.width(), 24)
            self.assertEqual(pix.height(), 24)

            ic = SvgIconHelper.icon(icon_name, "#38bdf8")
            self.assertFalse(ic.isNull(), f"Icon '{icon_name}' returned null QIcon")

        # Verify navigation structure mappings
        nav_map = {item[1]: item[2] for item in NAV_STRUCTURE if item[0] == "item"}
        self.assertEqual(nav_map.get(TAB_HOME), "home")
        self.assertEqual(nav_map.get(TAB_DATETIME), "time")
        self.assertEqual(nav_map.get(TAB_STORAGE), "storage")


if __name__ == "__main__":
    unittest.main()
