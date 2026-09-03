"""
Unit tests for QVitreSlider (jump-to-click, thick-line capsule handle, and theme adaptability).
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QMouseEvent

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.qvitre.slider import QVitreSlider, VitreSlider
from src.vitre_shell.qvitre import QVitreSlider as QVitreSliderPackage
from src.vitre_settings.widgets import QVitreSlider as QVitreSliderSettings


class TestQVitreSlider(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.desktop = QWidget()
        self.desktop.resize(800, 600)

    def tearDown(self):
        self.desktop.deleteLater()

    def test_imports_across_modules(self):
        """Verify QVitreSlider is importable from expected modules and aliases."""
        self.assertIs(QVitreSlider, VitreSlider)
        self.assertIs(QVitreSlider, QVitreSliderPackage)
        self.assertIs(QVitreSlider, QVitreSliderSettings)

    def test_slider_creation_and_defaults(self):
        """Verify range, initial value, orientation, and fixed height."""
        slider = QVitreSlider(Qt.Horizontal, theme=self.theme, parent=self.desktop)
        slider.setRange(0, 100)
        slider.setValue(25)

        self.assertEqual(slider.minimum(), 0)
        self.assertEqual(slider.maximum(), 100)
        self.assertEqual(slider.value(), 25)
        self.assertEqual(slider.orientation(), Qt.Horizontal)
        self.assertEqual(slider.height(), 24)

        slider.deleteLater()

    def test_jump_to_click_on_mouse_press(self):
        """Verify clicking anywhere along the track immediately jumps to that level."""
        slider = QVitreSlider(Qt.Horizontal, theme=self.theme, parent=self.desktop)
        slider.setRange(0, 100)
        slider.setValue(0)
        slider.resize(200, 24)
        slider.show()

        moved_values = []
        slider.sliderMoved.connect(lambda v: moved_values.append(v))

        # Click near middle (x=100 in 200px width, handle_margin is 8 -> range is 8 to 192, 100 is (100-8)/(184) = 50%)
        press_mid = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(100, 12), QPointF(100, 12), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mousePressEvent(press_mid)

        self.assertAlmostEqual(slider.value(), 50, delta=2)
        self.assertTrue(len(moved_values) > 0)

        # Click near left edge (x=8 -> 0%)
        press_start = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(8, 12), QPointF(8, 12), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mousePressEvent(press_start)
        self.assertEqual(slider.value(), 0)

        # Click near right edge (x=192 -> 100%)
        press_end = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(192, 12), QPointF(192, 12), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mousePressEvent(press_end)
        self.assertEqual(slider.value(), 100)

        slider.deleteLater()

    def test_smooth_dragging_and_release(self):
        """Verify mouse dragging updates values continuously and release emits signal."""
        slider = QVitreSlider(Qt.Horizontal, theme=self.theme, parent=self.desktop)
        slider.setRange(0, 100)
        slider.resize(200, 24)
        slider.show()

        released = []
        slider.sliderReleased.connect(lambda: released.append(True))

        # Mouse press at 0
        press = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(8, 12), QPointF(8, 12), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mousePressEvent(press)
        self.assertEqual(slider.value(), 0)

        # Drag to 75%
        # track length = 184, 8 + 0.75 * 184 = 146
        move = QMouseEvent(QMouseEvent.MouseMove, QPointF(146, 12), QPointF(146, 12), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mouseMoveEvent(move)
        self.assertAlmostEqual(slider.value(), 75, delta=2)

        # Mouse release
        release = QMouseEvent(QMouseEvent.MouseButtonRelease, QPointF(146, 12), QPointF(146, 12), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        slider.mouseReleaseEvent(release)
        self.assertTrue(len(released) > 0)
        self.assertFalse(slider._dragging)

        slider.deleteLater()

    def test_vertical_slider_jump_to_click(self):
        """Verify vertical slider orientation jump-to-click."""
        slider = QVitreSlider(Qt.Vertical, theme=self.theme, parent=self.desktop)
        slider.setRange(0, 100)
        slider.resize(24, 200)
        slider.show()

        # In vertical slider, bottom is 0, top is 100
        # Click at top (y=8) -> 100%
        press_top = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(12, 8), QPointF(12, 8), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mousePressEvent(press_top)
        self.assertEqual(slider.value(), 100)

        # Click at bottom (y=192) -> 0%
        press_bottom = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(12, 192), QPointF(12, 192), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mousePressEvent(press_bottom)
        self.assertEqual(slider.value(), 0)

        slider.deleteLater()

    def test_theme_adaptability(self):
        """Verify theme update changes."""
        slider = QVitreSlider(Qt.Horizontal, theme=self.theme, parent=self.desktop)
        slider.update_theme("light")
        self.assertEqual(slider.theme, "light")

        slider.update_theme("dark")
        self.assertEqual(slider.theme, "dark")

        slider.deleteLater()

    def test_drag_from_handle_and_vertical_drift(self):
        """Verify pressing directly on handle and dragging (with vertical cursor drift) updates smoothly."""
        slider = QVitreSlider(Qt.Horizontal, theme=self.theme, parent=self.desktop)
        slider.setRange(0, 100)
        slider.setValue(50)
        slider.resize(200, 24)
        slider.show()

        # Handle at 50% is centered at x=100 (handle_margin=8, track_w=184 -> 8 + 0.5*184 = 100)
        press_handle = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(100, 12), QPointF(100, 12), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mousePressEvent(press_handle)
        self.assertEqual(slider.value(), 50)
        self.assertTrue(slider.isSliderDown())

        # Drag with vertical drift (y=-40, x=140)
        drag_drift = QMouseEvent(QMouseEvent.MouseMove, QPointF(140, -40), QPointF(140, -40), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        slider.mouseMoveEvent(drag_drift)
        # Expected ratio: (140-8)/184 = 132/184 = ~71.7 -> 72
        self.assertAlmostEqual(slider.value(), 72, delta=2)

        # Release
        release = QMouseEvent(QMouseEvent.MouseButtonRelease, QPointF(140, -40), QPointF(140, -40), Qt.LeftButton, Qt.NoButton, Qt.NoModifier)
        slider.mouseReleaseEvent(release)
        self.assertFalse(slider.isSliderDown())

        slider.deleteLater()

    def test_quick_settings_and_views_use_qvitreslider(self):
        """Verify QuickSettingsFlyout and SoundView use QVitreSlider."""
        from src.vitre_shell.widgets import QuickSettingsFlyout
        from src.vitre_shell.bridge import ServiceBridge
        from src.vitre_settings.views.sound_view import SoundView

        bridge = ServiceBridge()
        flyout = QuickSettingsFlyout(bridge, self.theme, self.desktop)
        self.assertIsInstance(flyout.vol_slider, QVitreSlider)
        self.assertIsInstance(flyout.bright_slider, QVitreSlider)
        flyout.deleteLater()

        sound_view = SoundView(theme=self.theme)
        self.assertIsInstance(sound_view.slider_master, QVitreSlider)
        self.assertIsInstance(sound_view.slider_in, QVitreSlider)
        sound_view.deleteLater()


if __name__ == "__main__":
    unittest.main()
