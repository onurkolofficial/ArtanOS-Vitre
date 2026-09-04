"""
Unit tests for QVitreSelectBox component and AppearanceView 3-tier blur intensity settings.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Ensure QApplication
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.qvitre.selectbox import QVitreSelectBox, QVitreComboDelegate, QVitreDropDownView
from src.vitre_shell.qvitre import QVitreSelectBox as QVitreSelectBoxPackage
from src.vitre_settings.widgets import QVitreSelectBox as QVitreSelectBoxSettings
from src.vitre_settings.views.appearance_view import AppearanceView


class TestQVitreSelectBox(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.parent_widget = QWidget()
        self.parent_widget.resize(800, 600)

    def tearDown(self):
        self.parent_widget.deleteLater()

    def test_imports_across_modules(self):
        """Verify QVitreSelectBox is importable from expected modules."""
        self.assertIs(QVitreSelectBox, QVitreSelectBoxPackage)
        self.assertIs(QVitreSelectBox, QVitreSelectBoxSettings)

    def test_selectbox_creation_and_items(self):
        """Verify item addition, current index, and current text."""
        combo = QVitreSelectBox(theme=self.theme, parent=self.parent_widget)
        combo.addItems(["Seçenek 1", "Seçenek 2", "Seçenek 3"])

        self.assertEqual(combo.count(), 3)
        self.assertEqual(combo.currentText(), "Seçenek 1")
        self.assertEqual(combo.currentIndex(), 0)

        combo.setCurrentIndex(2)
        self.assertEqual(combo.currentIndex(), 2)
        self.assertEqual(combo.currentText(), "Seçenek 3")

        combo.deleteLater()

    def test_selectbox_theme_updates(self):
        """Verify theme updating for light and dark modes."""
        combo = QVitreSelectBox(theme=self.theme, parent=self.parent_widget)
        combo.addItems(["A", "B"])

        # Update to light theme
        combo.update_theme("light")
        self.assertEqual(combo.theme, "light")

        # Update to dark theme
        combo.update_theme("dark")
        self.assertEqual(combo.theme, "dark")

        combo.deleteLater()

    def test_optimal_popup_width_calculation(self):
        """Verify optimal popup width accounts for long texts without clipping."""
        combo = QVitreSelectBox(theme=self.theme, parent=self.parent_widget)
        combo.setFixedWidth(150)
        combo.addItem("Kısa")
        # Optimal width should be at least 260
        self.assertGreaterEqual(combo.get_optimal_popup_width(), 260)

        # Add a very long option
        very_long = "Bu çok uzun bir seçenek metnidir ve açılır kutunun genişliğini artırmalıdır."
        combo.addItem(very_long)
        self.assertGreater(combo.get_optimal_popup_width(), 300)

        combo.deleteLater()

    def test_emoji_sanitization_and_auto_icon(self):
        """Verify emojis are stripped from itemText and automatically converted to SVG QIcons."""
        combo = QVitreSelectBox(theme=self.theme, parent=self.parent_widget)
        combo.addItem("🎤 Dahili Mikrofon Dizisi (Realtek Audio)", "mic-1")
        combo.addItem("🔊 Hoparlör", "spk-1")
        combo.addItem("🎧 Kulaklık", "hp-1")

        self.assertEqual(combo.count(), 3)
        self.assertEqual(combo.itemText(0), "Dahili Mikrofon Dizisi (Realtek Audio)")
        self.assertFalse(combo.itemIcon(0).isNull())
        self.assertEqual(combo.itemText(1), "Hoparlör")
        self.assertFalse(combo.itemIcon(1).isNull())
        self.assertEqual(combo.itemText(2), "Kulaklık")
        self.assertFalse(combo.itemIcon(2).isNull())
        combo.deleteLater()

    def test_explicit_icon_support(self):
        """Verify explicitly provided QIcons are preserved and leading emojis stripped."""
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper
        combo = QVitreSelectBox(theme=self.theme, parent=self.parent_widget)
        ic = SvgIconHelper.icon("display", "#38bdf8", 16)
        combo.addItem(ic, "🖥️ HDMI Audio", "hdmi-1")

        self.assertEqual(combo.count(), 1)
        self.assertEqual(combo.itemText(0), "HDMI Audio")
        self.assertFalse(combo.itemIcon(0).isNull())
        combo.deleteLater()


class TestAppearanceBlurIntensity(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.view = AppearanceView(theme=self.theme)

    def tearDown(self):
        self.view.deleteLater()

    def test_blur_intensity_uses_qvitre_selectbox(self):
        """Verify combo_blur_intensity is an instance of QVitreSelectBox."""
        self.assertIsInstance(self.view.combo_blur_intensity, QVitreSelectBox)

    def test_blur_intensity_has_three_options(self):
        """Verify exactly 3 options: Hafif, Güçlü, Ultra."""
        combo = self.view.combo_blur_intensity
        self.assertEqual(combo.count(), 3)
        items = [combo.itemText(i) for i in range(combo.count())]
        self.assertEqual(items, ["Hafif", "Güçlü", "Ultra"])

    def test_blur_intensity_selection_updates_config(self):
        """Verify selecting items maps to 'low', 'high', 'ultra' in config."""
        combo = self.view.combo_blur_intensity

        # Select 'Hafif' -> 'low'
        combo.setCurrentIndex(0)
        self.assertEqual(config.get("wallpaper.blurIntensity"), "low")

        # Select 'Güçlü' -> 'high'
        combo.setCurrentIndex(1)
        self.assertEqual(config.get("wallpaper.blurIntensity"), "high")

        # Select 'Ultra' -> 'ultra'
        combo.setCurrentIndex(2)
        self.assertEqual(config.get("wallpaper.blurIntensity"), "ultra")


if __name__ == "__main__":
    unittest.main()
