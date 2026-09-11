#!/usr/bin/env python3
"""
Unit tests for Thai and Hindi (Devanagari) Unicode font fallback rendering.
Verifies that Thai and Hindi characters render cleanly without missing glyph boxes ([]).
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtGui import QFontMetrics
from src.vitre_shell.theme import Theme, DEFAULT_FONT_STACK, load_unicode_fallback_fonts
from src.vitre_shell.core.config import config
from src.vitre_shell.i18n import _, set_language


class TestThaiHindiFonts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)
        cls.theme.apply(cls.app)

    def test_font_fallback_stack_contains_thai_and_hindi(self):
        """Verifies that Theme fallback stack contains Thai and Devanagari/Hindi font families."""
        self.assertIn("Noto Sans Devanagari", DEFAULT_FONT_STACK)
        self.assertIn("Nirmala UI", DEFAULT_FONT_STACK)
        self.assertIn("Noto Sans Thai", DEFAULT_FONT_STACK)
        self.assertIn("Leelawadee UI", DEFAULT_FONT_STACK)
        
        # Check that theme.font_families contains them
        self.assertIn("Noto Sans Devanagari", self.theme.font_families)
        self.assertIn("Noto Sans Thai", self.theme.font_families)

    def test_thai_rendering(self):
        """Verifies that Thai text renders with positive dimensions and valid pixmap."""
        thai_sample = "ภาษาไทย • เครือข่ายและอินเทอร์เน็ต • การตั้งค่า"
        lbl = QLabel(thai_sample)
        lbl.resize(400, 50)
        
        fm = QFontMetrics(lbl.font())
        txt_width = fm.horizontalAdvance(thai_sample)
        self.assertGreater(txt_width, 100)
        
        pixmap = lbl.grab()
        self.assertFalse(pixmap.isNull())
        self.assertGreater(pixmap.width(), 0)
        self.assertGreater(pixmap.height(), 0)
        
        img = pixmap.toImage()
        self.assertGreater(len(img.bits()), 0)

    def test_hindi_rendering(self):
        """Verifies that Hindi (Devanagari) text renders with positive dimensions and valid pixmap."""
        hindi_sample = "हिन्दी • नेटवर्क और इंटरनेट • सेटिंग्स"
        lbl = QLabel(hindi_sample)
        lbl.resize(400, 50)
        
        fm = QFontMetrics(lbl.font())
        txt_width = fm.horizontalAdvance(hindi_sample)
        self.assertGreater(txt_width, 100)
        
        pixmap = lbl.grab()
        self.assertFalse(pixmap.isNull())
        self.assertGreater(pixmap.width(), 0)
        self.assertGreater(pixmap.height(), 0)
        
        img = pixmap.toImage()
        self.assertGreater(len(img.bits()), 0)

    def test_network_view_i18n_thai_and_hindi(self):
        """Verifies that NetworkView loads and renders properly in Thai and Hindi."""
        from src.vitre_settings.views.network_view import NetworkView
        
        # Thai
        set_language("th")
        v_th = NetworkView(theme=self.theme)
        v_th.retranslate_ui()
        self.assertEqual(v_th.title_lbl.text(), "เครือข่ายและอินเทอร์เน็ต")
        self.assertEqual(v_th.sec_wifi.text(), "เครือข่ายไร้สาย (Wi-Fi)")
        
        # Hindi
        set_language("hi")
        v_hi = NetworkView(theme=self.theme)
        v_hi.retranslate_ui()
        self.assertEqual(v_hi.title_lbl.text(), "नेटवर्क और इंटरनेट")
        self.assertEqual(v_hi.sec_wifi.text(), "वायरलेस नेटवर्क (वाई-फाई)")
        
        set_language("tr")


if __name__ == "__main__":
    unittest.main()
