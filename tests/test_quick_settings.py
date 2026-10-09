"""
Unit tests for Quick Settings Flyout redesign, column modes, fullscreen behavior,
sliders capsule, and Panels & Notifications settings page integration.
"""

import sys
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget, QFrame, QSizePolicy, QLabel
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
        self.assertEqual(tile.height(), 88)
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


    def test_quick_tile_wifi_text_visibility_in_3_col(self):
        """In 3-column mode, Wi-Fi title must have dedicated height and long subtitle must be elided cleanly."""
        tile = QuickTile("wifi", "Wi-Fi", "Artan Linux-Secure-5G", True, self.theme, self.parent)
        tile.set_columns(3)

        # Title label must have explicit height and no word wrap so it is never squashed
        self.assertEqual(tile.title_lbl.height(), 18)
        self.assertFalse(tile.title_lbl.wordWrap())
        self.assertEqual(tile.title_lbl.text(), "Wi-Fi")

        # Subtitle label must be elided and not word wrap into multiple lines
        self.assertEqual(tile.sub_lbl.height(), 15)
        self.assertFalse(tile.sub_lbl.wordWrap())
        self.assertTrue(tile.sub_lbl.text().endswith("…") or tile.sub_lbl.text().endswith("..."))

    def test_quick_settings_screenshot_and_rec_clears_blur(self):
        """Screenshot and screen record triggers must clear background blur overlay."""
        class MockDesktop(QWidget):
            def __init__(self):
                super().__init__()
                self.bridge = None
                self.hide_flyouts_called = False
                self.update_blur_called = False
                self.blur_overlay = QWidget()
                self.blur_overlay.show()
            def _hide_flyouts(self, animated=False):
                self.hide_flyouts_called = True
                self.blur_overlay.hide()
            def _update_background_blur(self):
                self.update_blur_called = True

        mock_desk = MockDesktop()
        mock_desk.bridge = self.bridge
        flyout = QuickSettingsFlyout(self.bridge, self.theme, mock_desk)

        # 1. Test real _find_desktop() resolution via parent hierarchy
        found = flyout._find_desktop()
        self.assertEqual(found, mock_desk)

        # 2. Test _close_and_clear_blur clears blur and hides flyout
        flyout.show()
        flyout._close_and_clear_blur()
        self.assertTrue(flyout.isHidden())
        self.assertTrue(mock_desk.hide_flyouts_called)
        self.assertTrue(mock_desk.blur_overlay.isHidden())

        # 3. Test _take_screenshot and _toggle_rec execute cleanly without AttributeError
        flyout.show()
        mock_desk.blur_overlay.show()
        flyout._take_screenshot()
        self.assertTrue(flyout.isHidden())
        self.assertTrue(mock_desk.blur_overlay.isHidden())

        flyout.show()
        mock_desk.blur_overlay.show()
        flyout._toggle_rec()
        self.assertTrue(flyout.isHidden())
        self.assertTrue(mock_desk.blur_overlay.isHidden())

        mock_desk.deleteLater()

    def test_night_light_overlay_independent_of_hdr(self):
        """Night light overlay must only paint warm tint when night light is enabled, not when only HDR is on."""
        from src.vitre_shell.components.night_light import NightLightOverlay
        from PySide6.QtGui import QPaintEvent, QPixmap, QColor
        from PySide6.QtCore import QRect

        nl = NightLightOverlay(self.parent)
        nl.resize(200, 200)

        # 1. Neither active: overlay is hidden
        nl.set_night_light(False)
        nl.set_hdr_mode(False)
        self.assertFalse(nl.enabled)

        # 2. Only HDR active: must NOT paint amber night light tint
        nl.set_hdr_mode(True)
        self.assertTrue(nl.enabled)
        pix = QPixmap(200, 200)
        pix.fill(QColor(0, 0, 0, 0))
        nl.render(pix)
        img = pix.toImage()
        c = img.pixelColor(100, 100)
        # Amber night light has high red and low blue (r=255, b ~ 15-70).
        # HDR boost is a subtle cool sky tint (r=14, g=165, b=233).
        self.assertNotEqual(c.red(), 255)
        self.assertGreater(c.blue(), c.red())

        # 3. Night Light active (with HDR off): paints pure warm amber tint
        nl.set_hdr_mode(False)
        nl.set_night_light(True, 3000)
        pix2 = QPixmap(200, 200)
        pix2.fill(QColor(0, 0, 0, 0))
        nl.render(pix2)
        c2 = pix2.toImage().pixelColor(100, 100)
        self.assertEqual(c2.red(), 255)
        self.assertGreater(c2.red(), c2.blue())

    def test_airplane_mode_disables_wifi_and_bluetooth(self):
        """Airplane mode must disable both Wi-Fi and Bluetooth, and update Quick Settings tiles and StatusPill."""
        from src.vitre_shell.services.network import network_service
        from src.vitre_shell.services.bluetooth import bluetooth_service
        from src.vitre_shell.components.panel import StatusPill

        # Ensure initial state: Wi-Fi on, Bluetooth on, Airplane off
        network_service.toggle_airplane_mode(False)
        bluetooth_service.set_enabled(True)
        network_service._wifi_enabled = True

        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)
        status_pill = StatusPill(self.theme, self.bridge, self.parent)

        # 1. Turn Airplane Mode ON via network_service
        network_service.toggle_airplane_mode(True)
        self.assertTrue(network_service.airplane_mode)
        self.assertFalse(network_service.wifi_enabled)
        self.assertFalse(bluetooth_service.is_enabled)

        # Snapshot sync to flyout and status_pill
        snap = self.bridge.snapshot()
        self.assertTrue(snap["network"]["airplane_mode"])
        self.assertFalse(snap["network"]["wifi_enabled"])
        self.assertFalse(snap["bluetooth"]["enabled"])

        flyout.update_state(snap)
        self.assertTrue(flyout.tile_airplane.active)
        self.assertFalse(flyout.tile_wifi.active)
        self.assertFalse(flyout.tile_bt.active)

        status_pill.update_state(snap)
        self.assertTrue(status_pill._airplane_mode)
        self.assertFalse(status_pill._wifi_on)
        self.assertFalse(status_pill._bt_on)

        # 2. Turn Airplane Mode OFF via flyout tile click
        flyout.tile_airplane.click()
        self.assertFalse(network_service.airplane_mode)
        self.assertTrue(network_service.wifi_enabled)
        self.assertTrue(bluetooth_service.is_enabled)

        snap2 = self.bridge.snapshot()
        self.assertFalse(snap2["network"]["airplane_mode"])
        self.assertTrue(snap2["network"]["wifi_enabled"])
        self.assertTrue(snap2["bluetooth"]["enabled"])

        flyout.update_state(snap2)
        self.assertFalse(flyout.tile_airplane.active)
        self.assertTrue(flyout.tile_wifi.active)
        self.assertTrue(flyout.tile_bt.active)

        status_pill.update_state(snap2)
        self.assertFalse(status_pill._airplane_mode)
        self.assertTrue(status_pill._wifi_on)
        self.assertTrue(status_pill._bt_on)

        # Clean up
        network_service.toggle_airplane_mode(False)
        flyout.deleteLater()
        status_pill.deleteLater()

    def test_bluetooth_off_icon_on_status_pill(self):
        """StatusPill must render bluetooth_off (slashed) icon when Bluetooth is turned off."""
        from src.vitre_shell.components.panel import StatusPill
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper

        pill = StatusPill(self.theme, self.bridge, self.parent)

        # 1. Bluetooth ON
        pill.update_state({"bluetooth": {"enabled": True}, "network": {"wifi_enabled": True}})
        self.assertTrue(pill._bt_on)

        # 2. Bluetooth OFF -> must switch to bluetooth_off
        pill.update_state({"bluetooth": {"enabled": False}, "network": {"wifi_enabled": True}})
        self.assertFalse(pill._bt_on)

        # Verify bluetooth_off SVG renders cleanly
        pm = SvgIconHelper.pixmap("bluetooth_off", self.theme.text_secondary, 14, fixed=True)
        self.assertFalse(pm.isNull())
        self.assertEqual(pm.width(), 14)
        self.assertEqual(pm.height(), 14)

        pill.deleteLater()

    def test_hotspot_icon_on_status_pill(self):
        """StatusPill must show hotspot icon when Hotspot is ON, and hide it when Hotspot is OFF."""
        from src.vitre_shell.components.panel import StatusPill
        from src.vitre_shell.qvitre.svgicons import SvgIconHelper

        pill = StatusPill(self.theme, self.bridge, self.parent)
        self.assertTrue(hasattr(pill, "hotspot_icon"))
        self.assertTrue(pill.hotspot_icon.isHidden())

        # 1. Hotspot ON -> icon becomes visible
        pill.update_state({"network": {"wifi_enabled": True, "hotspot_enabled": True}})
        self.assertTrue(pill._hotspot_on)
        self.assertFalse(pill.hotspot_icon.isHidden())

        # Verify hotspot pixmap is set
        pm = SvgIconHelper.pixmap("hotspot", self.theme.text, 14, fixed=True)
        self.assertFalse(pm.isNull())
        self.assertEqual(pm.width(), 14)
        self.assertEqual(pm.height(), 14)

        # 2. Hotspot OFF -> icon hides
        pill.update_state({"network": {"wifi_enabled": True, "hotspot_enabled": False}})
        self.assertFalse(pill._hotspot_on)
        self.assertTrue(pill.hotspot_icon.isHidden())

        pill.deleteLater()

    def test_hotspot_toggle_and_configuration(self):
        """Hotspot tile enters drill-down subpage, toggle switches hotspot, and its SSID/password is configurable."""
        from src.vitre_shell.services.network import network_service

        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)

        # 1. Configure Hotspot SSID and password
        ok_invalid = network_service.set_hotspot_config("MyHotspot", "short")
        self.assertFalse(ok_invalid)  # Password must be at least 8 characters

        ok_valid = network_service.set_hotspot_config("MyTestHotspot", "SecurePass123")
        self.assertTrue(ok_valid)
        self.assertEqual(network_service.hotspot_ssid, "MyTestHotspot")
        self.assertEqual(network_service.hotspot_password, "SecurePass123")

        # 2. Clicking Hotspot tile transitions to the dedicated subpage
        network_service.toggle_hotspot(False)
        self.assertFalse(network_service.hotspot_enabled)

        flyout.tile_hotspot.click()
        self.assertEqual(flyout.current_subpage, "hotspot")
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_hotspot)

        # 3. Toggle Hotspot ON via subpage toggle switch
        flyout.subpage_hotspot.toggle.setChecked(True)
        self.assertTrue(network_service.hotspot_enabled)

        # Bridge snapshot verification
        snap = self.bridge.snapshot()
        self.assertTrue(snap["network"]["hotspot_enabled"])
        self.assertEqual(snap["network"]["hotspot_ssid"], "MyTestHotspot")

        flyout.update_state(snap)
        self.assertTrue(flyout.tile_hotspot.active)
        self.assertIn("MyTestHotspot", flyout.tile_hotspot.toolTip())

        # 4. Toggle Hotspot OFF via subpage toggle switch
        flyout.subpage_hotspot.toggle.setChecked(False)
        self.assertFalse(network_service.hotspot_enabled)

        snap2 = self.bridge.snapshot()
        self.assertFalse(snap2["network"]["hotspot_enabled"])

        flyout.update_state(snap2)
        self.assertFalse(flyout.tile_hotspot.active)

        # 5. Clicking back button returns to the main tile grid
        flyout.subpage_hotspot.btn_back.click()
        self.assertEqual(flyout.current_subpage, "main")
        self.assertEqual(flyout.stack.currentIndex(), 0)

        # Clean up
        network_service.toggle_hotspot(False)
        network_service.set_hotspot_config("Artan Linux-Hotspot", "12345678")
        flyout.deleteLater()

    def test_quick_settings_subpages_navigation(self):
        """Wi-Fi, Bluetooth, and Screen Mirroring tiles transition to dedicated subpages with back button returning to main."""
        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)

        # 1. Wi-Fi subpage
        flyout.tile_wifi.click()
        self.assertEqual(flyout.current_subpage, "wifi")
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_wifi)
        self.assertIsNotNone(flyout.subpage_wifi.btn_refresh)
        self.assertIsNotNone(flyout.subpage_wifi.toggle)
        # Back to main
        flyout.subpage_wifi.btn_back.click()
        self.assertEqual(flyout.current_subpage, "main")
        self.assertEqual(flyout.stack.currentIndex(), 0)

        # 2. Bluetooth subpage
        flyout.tile_bt.click()
        self.assertEqual(flyout.current_subpage, "bt")
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_bt)
        self.assertIsNotNone(flyout.subpage_bt.btn_refresh)
        self.assertIsNotNone(flyout.subpage_bt.toggle)
        # Back to main
        flyout.subpage_bt.btn_back.click()
        self.assertEqual(flyout.current_subpage, "main")
        self.assertEqual(flyout.stack.currentIndex(), 0)

        # 3. Screen Mirroring subpage
        flyout.tile_mirror.click()
        self.assertEqual(flyout.current_subpage, "mirror")
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_mirror)
        self.assertIsNotNone(flyout.subpage_mirror.toggle)
        self.assertTrue(hasattr(flyout.subpage_mirror, "txt_url"))
        # Back to main
        flyout.subpage_mirror.btn_back.click()
        self.assertEqual(flyout.current_subpage, "main")
        self.assertEqual(flyout.stack.currentIndex(), 0)

        flyout.deleteLater()

    def test_subpage_list_items_have_no_borders_on_labels(self):
        """Verify that items in Wi-Fi, Bluetooth, Hotspot and Mirror lists do not assign borders to QLabels."""
        from src.vitre_shell.services.network import network_service
        if not network_service.wifi_enabled:
            network_service.toggle_wifi(True)
        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)

        # Wi-Fi subpage
        flyout.show_subpage("wifi")
        wifi_page = flyout.subpage_wifi
        self.assertIn("border: none", wifi_page.styleSheet())
        self.assertIn("border: none", wifi_page.content_widget.styleSheet())
        self.assertIn("border: none", wifi_page.connected_card.styleSheet())

        # Check nets_list_layout cards
        self.assertGreater(wifi_page.nets_list_layout.count(), 0)
        first_row = wifi_page.nets_list_layout.itemAt(0).widget()
        self.assertIsNotNone(first_row)
        self.assertEqual(first_row.objectName(), "wifiRowCard")
        self.assertIn("border: none", first_row.styleSheet())
        # Check label children inside row card
        for child in first_row.findChildren(QLabel):
            self.assertIn("border: none", child.styleSheet())

        # Bluetooth subpage
        flyout.show_subpage("bt")
        bt_page = flyout.subpage_bt
        if bt_page.paired_layout.count() > 0:
            first_bt = bt_page.paired_layout.itemAt(0).widget()
            if first_bt:
                self.assertIn("border: none", first_bt.styleSheet())

        # Hotspot subpage
        flyout.show_subpage("hotspot")
        self.assertIn("border: none", flyout.subpage_hotspot.status_card.styleSheet())
        self.assertIn("border: none", flyout.subpage_hotspot.config_card.styleSheet())

        # Mirror subpage
        flyout.show_subpage("mirror")
        self.assertIn("border: none", flyout.subpage_mirror.status_card.styleSheet())
        self.assertIn("border: none", flyout.subpage_mirror.stream_card.styleSheet())
        self.assertIn("border: none", flyout.subpage_mirror.receivers_card.styleSheet())

        flyout.deleteLater()

    def test_notification_suppression_and_stacking_when_quick_settings_open(self):
        """Verify that setting change notifications are suppressed while quick settings is open, and regular notifications stack under."""
        from src.vitre_shell.components.notifications import NotificationStack
        desktop = QWidget()
        desktop.resize(1280, 800)
        flyout = QuickSettingsFlyout(self.bridge, self.theme, desktop)
        desktop.quick_settings = flyout
        notif_stack = NotificationStack(self.bridge, self.theme, desktop)
        desktop.notif_stack = notif_stack

        desktop.show()
        flyout.show()
        QApplication.instance().processEvents()

        self.assertTrue(flyout.isVisible())

        # 1. Setting change notification arrives while flyout is visible -> suppressed from toast stack
        setting_notif = {
            "id": 101,
            "app_name": "Artan Linux",
            "summary": "Wi-Fi Kapatıldı",
            "body": "Kablosuz bağlantı kesildi",
            "icon": "wifi_off",
            "is_setting_change": True,
        }
        notif_stack.add(setting_notif)
        self.assertNotIn(101, notif_stack.cards)

        # 2. General app notification arrives while flyout is visible -> displayed but stacked under flyout
        app_notif = {
            "id": 202,
            "app_name": "Terminal",
            "summary": "Build Finished",
            "body": "Compilation completed successfully",
            "icon": "terminal",
        }
        notif_stack.add(app_notif)
        self.assertIn(202, notif_stack.cards)
        self.assertTrue(notif_stack.isVisible())

    def test_quick_tile_long_press_and_short_click(self):
        """Verify QuickTile short-click vs long-press detection behavior."""
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtCore import QEvent, QPointF

        tile = QuickTile("wifi", "Wi-Fi", "Connected", True, self.theme, self.parent)
        tile.resize(170, 50)

        short_clicked = []
        long_pressed = []

        tile.clicked.connect(lambda: short_clicked.append(True))
        tile.long_pressed.connect(lambda: long_pressed.append(True))

        self.assertTrue(tile._has_long_press_listener())

        # 1. Short click: press and release immediately (< 450ms)
        press_ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(20, 20), QPointF(20, 20), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        tile.mousePressEvent(press_ev)
        self.assertTrue(tile._long_press_timer.isActive())
        self.assertFalse(tile._long_press_triggered)

        # Release before timer expires
        rel_ev = QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(20, 20), QPointF(20, 20), Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        tile.mouseReleaseEvent(rel_ev)
        self.assertFalse(tile._long_press_timer.isActive())
        self.assertEqual(len(long_pressed), 0)
        self.assertEqual(len(short_clicked), 1)

        # 2. Long press: press, timer timeout fires, release afterwards
        short_clicked.clear()
        long_pressed.clear()

        tile.mousePressEvent(press_ev)
        self.assertTrue(tile._long_press_timer.isActive())

        # Simulate timer expiry
        tile._on_long_press_timeout()
        self.assertTrue(tile._long_press_triggered)
        self.assertEqual(len(long_pressed), 1)

        # Release should be consumed and NOT fire clicked
        tile.mouseReleaseEvent(rel_ev)
        self.assertEqual(len(short_clicked), 0)
        self.assertEqual(len(long_pressed), 1)

        tile.deleteLater()

    def test_quick_settings_long_press_toggles_and_subpages(self):
        """Verify Quick Settings Wi-Fi, Bluetooth, Hotspot, and Mirror long press toggles and short clicks."""
        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)

        # Check all 4 tiles have long_press listeners connected
        self.assertTrue(flyout.tile_wifi._has_long_press_listener())
        self.assertTrue(flyout.tile_bt._has_long_press_listener())
        self.assertTrue(flyout.tile_hotspot._has_long_press_listener())
        self.assertTrue(flyout.tile_mirror._has_long_press_listener())

        # 1. Test Wi-Fi long press toggle
        initial_wifi = flyout.tile_wifi.active
        flyout.tile_wifi._on_long_press_timeout()
        self.assertNotEqual(flyout.tile_wifi.active, initial_wifi)

        # 2. Test Bluetooth long press toggle
        initial_bt = flyout.tile_bt.active
        flyout.tile_bt._on_long_press_timeout()
        self.assertNotEqual(flyout.tile_bt.active, initial_bt)

        # 3. Test Hotspot long press toggle
        initial_hotspot = flyout.tile_hotspot.active
        flyout.tile_hotspot._on_long_press_timeout()
        self.assertNotEqual(flyout.tile_hotspot.active, initial_hotspot)

        # 4. Test Mirror long press toggle
        initial_mirror = flyout.tile_mirror.active
        flyout.tile_mirror._on_long_press_timeout()
        self.assertNotEqual(flyout.tile_mirror.active, initial_mirror)
        # Toggle mirror back
        flyout.tile_mirror._on_long_press_timeout()

        # 5. Test short clicks still open details subpages
        flyout.tile_wifi.click()
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_wifi)

        flyout.tile_bt.click()
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_bt)

        flyout.tile_hotspot.click()
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_hotspot)

        flyout.tile_mirror.click()
        self.assertEqual(flyout.stack.currentWidget(), flyout.subpage_mirror)

        flyout.deleteLater()

    def test_screen_mirror_service_and_subpage(self):
        """Verify Screen Mirroring service lifecycle, stream URLs, and subpage UI integration."""
        from src.vitre_shell.services.mirror_service import mirror_service
        from src.vitre_shell.i18n import _

        # Test service lifecycle
        self.assertFalse(mirror_service.is_active)
        ok = mirror_service.start(8095)
        self.assertTrue(ok)
        self.assertTrue(mirror_service.is_active)
        self.assertIn(":8095", mirror_service.stream_url)

        # Test frame capture and fallback
        frame = mirror_service.get_latest_frame()
        self.assertIsNotNone(frame)
        self.assertTrue(len(frame) > 50)

        # Test flyout & subpage reflects active mirror state
        flyout = QuickSettingsFlyout(self.bridge, self.theme, self.parent)
        self.assertTrue(flyout.tile_mirror.active)
        self.assertEqual(flyout.tile_mirror.subtitle, _("On"))

        flyout.show_subpage("mirror")
        self.assertTrue(hasattr(flyout.subpage_mirror, "btn_open"))
        self.assertTrue(hasattr(flyout.subpage_mirror, "btn_copy"))
        self.assertEqual(flyout.subpage_mirror.txt_url.text(), mirror_service.stream_url)

        # Stop service
        mirror_service.stop()
        self.assertFalse(mirror_service.is_active)
        self.assertEqual(mirror_service.stream_url, "")

        flyout.deleteLater()


if __name__ == "__main__":
    unittest.main()


