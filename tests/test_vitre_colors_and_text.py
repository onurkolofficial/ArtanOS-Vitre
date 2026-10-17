# -*- coding: utf-8 -*-
"""
Vitre UI - Colors, Theme Proxy, and VitreText Unit Tests.
Verifies:
- Colors processing engine (rgba, hex, conversions, lighten/darken, blend)
- Dynamic theme.<NAME> proxy access for palette tokens, state queries, and utility methods
- VitreText / QVitreText typography presets, variants, weights, and live theme updates
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QFont
from PySide6.QtCore import Qt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_ui import (
    Colors,
    theme,
    VitreTheme,
    VitrePalette,
    ThemeMode,
    QVitreText,
    VitreText,
)


class TestVitreColorsEngine(unittest.TestCase):
    """Verifies color processing and conversion helpers in Colors."""

    def test_colors_tokens_exist(self):
        self.assertEqual(Colors.VITRE_CYAN, "#38bdf8")
        self.assertEqual(Colors.SUCCESS, "#10b981")
        self.assertEqual(Colors.DANGER, "#ef4444")
        self.assertEqual(Colors.SLATE_900, "#0f172a")

    def test_to_qcolor_parsing(self):
        # Hex
        c1 = Colors.to_qcolor("#38bdf8")
        self.assertTrue(c1.isValid())
        self.assertEqual(c1.red(), 56)
        self.assertEqual(c1.green(), 189)
        self.assertEqual(c1.blue(), 248)

        # Alpha override
        c2 = Colors.to_qcolor("#38bdf8", alpha=0.5)
        self.assertEqual(c2.alpha(), 127)

        # rgba string
        c3 = Colors.to_qcolor("rgba(15, 23, 42, 0.65)")
        self.assertEqual(c3.red(), 15)
        self.assertEqual(c3.green(), 23)
        self.assertEqual(c3.blue(), 42)
        self.assertEqual(c3.alpha(), int(0.65 * 255))

        # Invalid fallback
        c4 = Colors.to_qcolor("invalid-color-value")
        self.assertTrue(c4.isValid())
        self.assertEqual(c4.name(), "#ffffff")

    def test_rgba_formatting(self):
        # From hex
        res1 = Colors.rgba("#38bdf8", 0.5)
        self.assertEqual(res1, "rgba(56, 189, 248, 0.50)")

        # From components
        res2 = Colors.rgba(15, 23, 42, a=0.75)
        self.assertEqual(res2, "rgba(15, 23, 42, 0.75)")

        # with_alpha alias
        res3 = Colors.with_alpha("#ffffff", 0.2)
        self.assertEqual(res3, "rgba(255, 255, 255, 0.20)")

    def test_to_hex(self):
        hex_val = Colors.to_hex("rgba(56, 189, 248, 1.0)")
        self.assertEqual(hex_val.lower(), "#38bdf8")

    def test_lighten_and_darken(self):
        lightened = Colors.lighten("#000000", factor=0.5)
        c_l = Colors.to_qcolor(lightened)
        self.assertTrue(c_l.red() > 100)

        darkened = Colors.darken("#ffffff", factor=0.5)
        c_d = Colors.to_qcolor(darkened)
        self.assertTrue(c_d.red() < 200)

    def test_blend(self):
        blended = Colors.blend("#000000", "#ffffff", ratio=0.5)
        c_b = Colors.to_qcolor(blended)
        self.assertAlmostEqual(c_b.red(), 127, delta=2)

    def test_is_dark(self):
        self.assertTrue(Colors.is_dark("#020617"))
        self.assertFalse(Colors.is_dark("#f8fafc"))


class TestVitreThemeProxy(unittest.TestCase):
    """Verifies direct 'theme.<NAME>' access and coordination."""

    def setUp(self):
        theme.set_mode(ThemeMode.DARK)

    def tearDown(self):
        theme.set_mode(ThemeMode.DARK)

    def test_semantic_token_access(self):
        # Tokens from active palette
        self.assertEqual(theme.text_primary, "#f8fafc")
        self.assertEqual(theme.accent, "#38bdf8")
        self.assertTrue(theme.bg_card.startswith("rgba"))
        self.assertTrue(theme.scrollbar_thumb.startswith("rgba"))

    def test_state_queries_as_boolean_and_callable(self):
        # As boolean expression
        self.assertTrue(bool(theme.is_dark))
        self.assertFalse(bool(theme.is_light))

        # As callable
        self.assertTrue(theme.is_dark())
        self.assertFalse(theme.is_light())

        # Equality
        self.assertEqual(theme.is_dark, True)
        self.assertEqual(theme.is_light, False)

        # Mode
        self.assertEqual(theme.mode, ThemeMode.DARK)

    def test_mode_switching_updates_tokens(self):
        theme.set_mode("light")
        self.assertEqual(theme.mode, ThemeMode.LIGHT)
        self.assertTrue(theme.is_light)
        self.assertEqual(theme.text_primary, "#0f172a")

        theme.toggle_mode()
        self.assertEqual(theme.mode, ThemeMode.DARK)
        self.assertTrue(theme.is_dark)
        self.assertEqual(theme.text_primary, "#f8fafc")

    def test_colors_methods_via_theme(self):
        rgba_val = theme.rgba("#38bdf8", 0.4)
        self.assertEqual(rgba_val, "rgba(56, 189, 248, 0.40)")

        qc = theme.to_qcolor(theme.accent)
        self.assertIsInstance(qc, QColor)
        self.assertEqual(qc.name(), "#38bdf8")


class TestVitreTextComponent(unittest.TestCase):
    """Verifies the VitreText / QVitreText typography component."""

    def setUp(self):
        theme.set_mode(ThemeMode.DARK)

    def tearDown(self):
        theme.set_mode(ThemeMode.DARK)

    def test_default_instantiation(self):
        txt = VitreText("Hello Vitre")
        self.assertEqual(txt.text(), "Hello Vitre")
        self.assertEqual(txt.variant, "primary")
        self.assertEqual(txt.size_prop, "body")
        self.assertEqual(txt.font().pixelSize(), 13)
        self.assertIn(theme.text_primary, txt.styleSheet())
        txt.deleteLater()

    def test_typography_presets(self):
        title = VitreText("Window Title", size="title", weight="bold")
        self.assertEqual(title.font().pixelSize(), 20)
        self.assertEqual(title.font().weight(), QFont.Weight.Bold)

        display = VitreText("Hero Metric", size="display")
        self.assertEqual(display.font().pixelSize(), 28)

        caption = VitreText("Footer Note", size="caption")
        self.assertEqual(caption.font().pixelSize(), 11)

        custom_sz = VitreText("Custom", size=18)
        self.assertEqual(custom_sz.font().pixelSize(), 18)

        title.deleteLater()
        display.deleteLater()
        caption.deleteLater()
        custom_sz.deleteLater()

    def test_semantic_variants(self):
        muted = VitreText("Muted info", variant="muted")
        self.assertIn(theme.text_muted, muted.styleSheet())

        accent = VitreText("Highlighted", variant="accent")
        self.assertIn(theme.text_accent, accent.styleSheet())

        danger = VitreText("Error occurred", variant="danger")
        self.assertIn(theme.text_danger, danger.styleSheet())

        muted.deleteLater()
        accent.deleteLater()
        danger.deleteLater()

    def test_theme_change_live_update(self):
        txt = VitreText("Dynamic Text", variant="primary")
        self.assertIn("#f8fafc", txt.styleSheet())

        theme.set_mode("light")
        self.assertIn("#0f172a", txt.styleSheet())

        theme.set_mode("dark")
        self.assertIn("#f8fafc", txt.styleSheet())

        txt.deleteLater()

    def test_custom_color_override(self):
        txt = VitreText("Custom Colored", color="#10b981")
        self.assertIn("rgba(16, 185, 129", txt.styleSheet())
        txt.deleteLater()

    def test_word_wrap_and_alignment(self):
        txt = VitreText("Centered text", align="center", wrap=True)
        self.assertTrue(txt.wordWrap())
        self.assertEqual(txt.alignment(), Qt.AlignCenter)
        txt.deleteLater()


if __name__ == "__main__":
    unittest.main()
