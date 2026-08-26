import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

# Ensure QApplication instance exists for GUI tests
app = QApplication.instance() or QApplication(sys.argv)

from src.linos_shell.core.config import config
from src.linos_shell.theme import Theme
from src.linos_shell.bridge import ServiceBridge
from src.linos_shell.widgets import (
    SvgIconHelper,
    BrandButton,
    WorkspaceBar,
    ClockWidget,
    StatusPill,
    TrayToggleButton,
    NotifBadgeButton,
    DockAppButton,
    QuickTile,
    Panel,
    Dock,
)
from src.linos_shell.qlinos import QLinOSPanel
from PySide6.QtCore import Qt


class TestNativeWidgets(unittest.TestCase):
    def setUp(self):
        self.theme = Theme(config)
        self.bridge = ServiceBridge(poll_ms=10000)

    def test_svg_icon_helper(self):
        pix = SvgIconHelper.pixmap("linos", "#ffffff", 16)
        self.assertFalse(pix.isNull())
        self.assertEqual(pix.width(), 16)
        self.assertEqual(pix.height(), 16)

        icon = SvgIconHelper.icon("wifi", "#3b82f6", 14)
        self.assertFalse(icon.isNull())

    def test_brand_button(self):
        btn = BrandButton(self.theme)
        self.assertEqual(btn.text(), "LinOS")

    def test_workspace_bar(self):
        ws = WorkspaceBar(self.theme)
        self.assertEqual(len(ws.buttons), 4)
        ws.set_workspace(2)
        self.assertEqual(ws._active_ws, 2)

    def test_clock_widget(self):
        clock = ClockWidget(self.theme)
        self.assertIn("|", clock.text())

    def test_status_pill(self):
        pill = StatusPill(self.theme, self.bridge)
        pill.update_state({
            "network": {"wifi_enabled": True, "ssid": "LinOS-Net"},
            "bluetooth": {"enabled": True},
            "audio": {"volume": 75, "muted": False},
            "battery": {"percentage": 88, "charging": True, "present": True},
        })
        self.assertIn("88", pill.bat_label.text())
        self.assertTrue(pill.wifi_icon.testAttribute(Qt.WA_TransparentForMouseEvents))
        self.assertTrue(pill.bat_label.testAttribute(Qt.WA_TransparentForMouseEvents))

        clicked = []
        pill.clicked.connect(lambda: clicked.append(True))
        pill.click()
        self.assertEqual(len(clicked), 1)

    def test_quick_tile(self):
        tile = QuickTile("wifi", "Wi-Fi", "Connected", True, self.theme)
        self.assertTrue(tile.active)
        self.assertEqual(tile.objectName(), "quickTileActive")
        self.assertFalse(tile.icon_lbl.pixmap().isNull())
        self.assertTrue(tile.icon_lbl.testAttribute(Qt.WA_TransparentForMouseEvents))
        self.assertTrue(tile.title_lbl.testAttribute(Qt.WA_TransparentForMouseEvents))

        tile.set_active(False, "Off")
        self.assertFalse(tile.active)
        self.assertEqual(tile.objectName(), "quickTile")

        clicked = []
        tile.clicked.connect(lambda: clicked.append(True))
        tile.click()
        self.assertEqual(len(clicked), 1)

    def test_theme_modes(self):
        config.set("theme.mode", "light")
        light_theme = Theme(config)
        self.assertEqual(light_theme.text, "#09090b")
        self.assertEqual(light_theme.bg, "#f4f4f5")
        self.assertIn("#09090b", light_theme.stylesheet())

        config.set("theme.mode", "dark")
        dark_theme = Theme(config)
        self.assertEqual(dark_theme.text, "#ffffff")
        self.assertEqual(dark_theme.bg, "#000000")
        self.assertIn("#ffffff", dark_theme.stylesheet())

    def test_panel_and_status_pill_update_theme(self):
        pill = StatusPill(self.theme, self.bridge)
        pill.update_theme()
        self.assertFalse(pill.wifi_icon.pixmap().isNull())

        top_panel = Panel(self.bridge, self.theme, variant="top")
        top_panel.update_theme()

        qlinos_top = QLinOSPanel(self.bridge, self.theme, variant="top")
        qlinos_top.update_theme()

    def test_notif_badge_button(self):
        notif = NotifBadgeButton(self.theme)
        notif.set_unread(3)
        self.assertEqual(notif._unread_count, 3)

    def test_dock_app_button(self):
        app_data = {"id": "terminal", "name": "Terminal", "icon": "utilities-terminal", "exec": "linos-terminal"}
        btn = DockAppButton(app_data, self.theme)
        self.assertEqual(btn.toolTip(), "Terminal")
        btn.set_running(True)
        self.assertTrue(btn.running)

    def test_panels(self):
        top_panel = Panel(self.bridge, self.theme, variant="top")
        self.assertEqual(top_panel.height_hint, self.theme.panel_height)
        self.assertEqual(top_panel.brand_btn.height(), max(26, self.theme.panel_height - 20))

        qlinos_top = QLinOSPanel(self.bridge, self.theme, variant="top")
        self.assertEqual(qlinos_top.height_hint, self.theme.panel_height)
        self.assertEqual(qlinos_top.brand_btn.height(), max(26, self.theme.panel_height - 20))

        single_bottom = Panel(self.bridge, self.theme, variant="single_bottom")
        self.assertEqual(single_bottom.height_hint, self.theme.dock_height)

        dock = Dock(self.bridge, self.theme)
        self.assertEqual(dock.size_hint, self.theme.dock_height)
        self.assertGreater(dock.sizeHint().width(), 50)


if __name__ == "__main__":
    unittest.main()
