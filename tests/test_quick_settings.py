"""
Unit tests for Quick Settings Flyout redesign, column modes, fullscreen behavior,
sliders capsule, and Panels & Notifications settings page integration.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QFrame, QSizePolicy
from PySide6.QtCore import Qt, QPoint

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.widgets import QuickTile, QuickSettingsFlyout
from src.vitre_settings.views.panels_view import PanelsView


class TestQuickSettings(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.bridge = ServiceBridge()
        self.parent = QWidget()
        self.parent.resize(1280, 800)

    def tearDown(self):
        self.parent.deleteLater()

    def test_quick_tile_column_modes(self):
        """Test QuickTile behavior across 1, 2, and 3 column modes."""
        tile = QuickTile("wifi", "Wi-Fi", "Connected", True, self.theme, self.parent)

        # Mode 1: List mode
        tile.set_columns(1)
        self.assertEqual(tile.cols, 1)
        self.assertEqual(tile.height(), 44)
        self.assertEqual(tile.sizePolicy().horizontalPolicy(), QSizePolicy.Expanding)
        self.assertFalse(tile.title_lbl.isHidden())
        self.assertFalse(tile.sub_lbl.isHidden())
        self.assertFalse(tile.icon_lbl.isHidden())

        # Mode 2: Rectangular grid (2 columns)
        tile.set_columns(2)
        self.assertEqual(tile.cols, 2)
        self.assertEqual(tile.width(), 170)
        self.assertEqual(tile.height(), 50)
        self.assertEqual(tile.sizePolicy().horizontalPolicy(), QSizePolicy.Fixed)

        # Mode 3: Square grid (3 columns)
        tile.set_columns(3)
        self.assertEqual(tile.cols, 3)
        self.assertEqual(tile.width(), 112)
        self.assertEqual(tile.height(), 84)
        self.assertEqual(tile.sizePolicy().horizontalPolicy(), QSizePolicy.Fixed)

        # Transition back to 1 column without losing child widgets or crashing
        tile.set_columns(1)
        self.assertEqual(tile.cols, 1)
        self.assertEqual(tile.height(), 44)

    def test_quick_settings_flyout_structure(self):
        """Test QuickSettingsFlyout components: scroll area, sliders capsule, and column layouts."""
        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)

        # Verify sliders capsule
        self.assertTrue(hasattr(flyout, "sliders_capsule"))
        self.assertEqual(flyout.sliders_capsule.objectName(), "slidersCapsule")
        capsule_layout = flyout.sliders_capsule.layout()
        self.assertEqual(capsule_layout.spacing(), 4)
        self.assertTrue(hasattr(flyout, "vol_slider"))
        self.assertTrue(hasattr(flyout, "bright_slider"))

        # Verify tiles in scroll area
        self.assertTrue(hasattr(flyout, "scroll"))
        self.assertTrue(hasattr(flyout, "tiles"))
        self.assertEqual(len(flyout.tiles), 10)

        # Test set_columns on flyout
        flyout.set_columns(1)
        self.assertEqual(flyout.current_cols, 1)
        self.assertEqual(flyout.grid.rowCount(), 10)
        self.assertEqual(flyout.grid.columnCount(), 1)

        flyout.set_columns(2)
        self.assertEqual(flyout.current_cols, 2)
        self.assertEqual(flyout.grid.rowCount(), 5)
        self.assertEqual(flyout.grid.columnCount(), 2)

        flyout.set_columns(3)
        self.assertEqual(flyout.current_cols, 3)
        self.assertEqual(flyout.grid.rowCount(), 4)
        self.assertEqual(flyout.grid.columnCount(), 3)

        # Test height calculations
        h1 = flyout.calculate_height(1000)
        flyout.set_columns(2)
        h2 = flyout.calculate_height(1000)
        flyout.set_columns(3)
        h3 = flyout.calculate_height(1000)

        self.assertGreater(h1, 0)
        self.assertGreater(h2, 0)
        self.assertGreater(h3, 0)
        # 1-column list height is larger than 2-column rectangular height
        self.assertGreater(h1, h2)
        # Cap at max_height
        self.assertEqual(flyout.calculate_height(300), 300)

        # Test bottom-anchored alignment in fullscreen
        self.theme.apply(QApplication.instance())
        flyout.setFixedSize(380, 800)
        self.parent.show()
        flyout.show()
        QApplication.instance().processEvents()
        self.assertTrue(hasattr(flyout, "grid_widget"))
        self.assertGreater(flyout.grid_widget.pos().y(), 100)

        # Test active blue card highlight
        flyout.tile_wifi.set_active(True)
        self.assertEqual(flyout.tile_wifi.objectName(), "quickTileActive")
        pix = flyout.tile_wifi.grab()
        c = pix.toImage().pixelColor(10, 10)
        self.assertGreater(c.blue(), c.red())

    def test_panels_view_settings_integration(self):
        """Test Ayarlar -> Hızlı Ayarlar ve Bildirimler view switches and events."""
        config.set("quickSettings.fullscreen", False)
        view = PanelsView(theme=self.theme, parent=self.parent)

        # Check UI widgets
        self.assertTrue(hasattr(view, "sw_qs_full"))
        self.assertTrue(hasattr(view, "btn_cols"))

        # Test fullscreen toggle
        emitted_full = []
        bus.on("quick_settings_fullscreen_changed", lambda v: emitted_full.append(v))
        view.sw_qs_full.setChecked(True)
        self.assertTrue(config.get("quickSettings.fullscreen"))
        self.assertIn(True, emitted_full)

        view.sw_qs_full.setChecked(False)
        self.assertFalse(config.get("quickSettings.fullscreen"))
        self.assertIn(False, emitted_full)

        # Test columns segmented button
        emitted_cols = []
        bus.on("quick_settings_columns_changed", lambda v: emitted_cols.append(v))
        view._on_cols_changed("1")
        self.assertEqual(config.get("quickSettings.columns"), 1)
        self.assertIn(1, emitted_cols)

        view._on_cols_changed("3")
        self.assertEqual(config.get("quickSettings.columns"), 3)
        self.assertIn(3, emitted_cols)

        view._on_cols_changed("2")
        self.assertEqual(config.get("quickSettings.columns"), 2)
        self.assertIn(2, emitted_cols)

    def test_shell_geometry_calculation(self):
        """Test quick settings flyout geometry calculation in single and dual panel modes."""
        from src.vitre_shell.main import Desktop
        from PySide6.QtCore import QRect

        class DummyStatusPill(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.resize(80, 32)

        class DummyPanel(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.status_pill = DummyStatusPill(self)

        # Mock window environment
        mock_win = QWidget()
        mock_win.resize(1920, 1080)

        # Attach necessary attributes to test _calculate_quick_settings_geometry
        mock_win.quick_settings = QuickSettingsFlyout(self.bridge, self.theme, mock_win)
        mock_win.quick_settings.setFixedSize(380, 460)

        # 1. Single bottom panel mode
        mock_win.top_panel = None
        mock_win.bottom_panel = DummyPanel(mock_win)
        mock_win.bottom_panel.setGeometry(QRect(0, 1032, 1920, 48))
        mock_win.bottom_panel.status_pill.setGeometry(QRect(1000, 8, 80, 32))
        mock_win._get_flyout_vertical_bounds = Desktop._get_flyout_vertical_bounds.__get__(mock_win)
        mock_win._calculate_quick_settings_geometry = Desktop._calculate_quick_settings_geometry.__get__(mock_win)

        # Test compact mode (fullscreen=False)
        config.set("quickSettings.fullscreen", False)
        config.set("quickSettings.columns", 2)
        x, y, w, h = mock_win._calculate_quick_settings_geometry()
        self.assertEqual(w, 380)
        self.assertLess(h, 1024)
        self.assertEqual(y, 1024 - h)  # anchored above bottom panel
        # Centering over status_pill: pill center is 1000 + 40 = 1040. x + 190 = 1040 => x = 850
        self.assertEqual(x, 1000 + (80 - 380) // 2)

        # Clamping test at right screen edge
        mock_win.bottom_panel.status_pill.setGeometry(QRect(1700, 8, 80, 32))
        x_c, _, _, _ = mock_win._calculate_quick_settings_geometry()
        self.assertEqual(x_c, 1920 - 380 - 8)  # clamped to screen right margin

        # Test fullscreen mode (fullscreen=True)
        config.set("quickSettings.fullscreen", True)
        x_f, y_f, w_f, h_f = mock_win._calculate_quick_settings_geometry()
        self.assertEqual(w_f, 380)
        self.assertEqual(h_f, 1024 - 8)  # max_h = bottom_limit(1024) - top_limit(8) = 1016
        self.assertEqual(y_f, 8)  # Spans from top screen edge (8) down to bottom panel!

        # 2. Dual panel mode (Top panel active)
        mock_win.top_panel = DummyPanel(mock_win)
        mock_win.top_panel.setGeometry(QRect(0, 0, 1920, 40))
        mock_win.top_panel.status_pill.setGeometry(QRect(1200, 4, 80, 32))
        mock_win.bottom_panel = None
        mock_win.dock = None

        config.set("quickSettings.fullscreen", False)
        x_d, y_d, w_d, h_d = mock_win._calculate_quick_settings_geometry()
        expected_top = mock_win.top_panel.geometry().bottom() + 8
        self.assertEqual(y_d, expected_top)
        self.assertEqual(x_d, 1200 + (80 - 380) // 2)

        config.set("quickSettings.fullscreen", True)
        x_df, y_df, w_df, h_df = mock_win._calculate_quick_settings_geometry()
        self.assertEqual(y_df, expected_top)
        self.assertEqual(h_df, (1080 - 8) - expected_top)  # spans from top bar down to bottom edge

        # Clean up
        mock_win.deleteLater()

    def test_column_change_keeps_bottom_anchored(self):
        """Verify that changing column settings live keeps tiles bottom-anchored above sliders capsule."""
        self.parent.show()
        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)
        flyout.setFixedSize(380, 800)
        flyout.show()
        app.processEvents()

        # In 800px flyout, viewport height is around 694
        vp_h = flyout.scroll.viewport().height()
        self.assertGreater(vp_h, 500)

        # Mode 2: Rectangular grid (2 columns)
        flyout.set_columns(2)
        app.processEvents()
        gw_bottom = flyout.grid_widget.y() + flyout.grid_widget.height()
        self.assertEqual(gw_bottom, vp_h)

        # Mode 1: List mode (1 column)
        flyout.set_columns(1)
        app.processEvents()
        gw_bottom = flyout.grid_widget.y() + flyout.grid_widget.height()
        self.assertEqual(gw_bottom, vp_h)

        # Mode 3: Square grid (3 columns)
        flyout.set_columns(3)
        app.processEvents()
        gw_bottom = flyout.grid_widget.y() + flyout.grid_widget.height()
        self.assertEqual(gw_bottom, vp_h)

        # Simulate hide, column change, and reopen
        flyout.hide()
        flyout.set_columns(2)
        flyout.show()
        app.processEvents()
        gw_bottom = flyout.grid_widget.y() + flyout.grid_widget.height()
        self.assertEqual(gw_bottom, vp_h)

        flyout.deleteLater()


if __name__ == "__main__":
    unittest.main()

