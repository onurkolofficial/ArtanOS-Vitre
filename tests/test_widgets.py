import sys
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication

# Ensure QApplication instance exists for GUI tests
app = QApplication.instance() or QApplication(sys.argv)

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.widgets import (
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
from src.vitre_shell.qvitre import QVitrePanel
from PySide6.QtCore import Qt, QMimeData
import json


class TestNativeWidgets(unittest.TestCase):
    def setUp(self):
        config.set("panel.mode", "dual")
        self.theme = Theme(config)
        self.bridge = ServiceBridge(poll_ms=10000)

    def test_svg_icon_helper(self):
        pix = SvgIconHelper.pixmap("artan", "#ffffff", 16)
        self.assertFalse(pix.isNull())
        self.assertEqual(pix.width(), 16)
        self.assertEqual(pix.height(), 16)

        pix_vitre = SvgIconHelper.pixmap("vitre", "#ffffff", 16)
        self.assertFalse(pix_vitre.isNull())

        icon = SvgIconHelper.icon("wifi", "#3b82f6", 14)
        self.assertFalse(icon.isNull())

    def test_brand_button(self):
        btn = BrandButton(self.theme)
        self.assertEqual(btn.text(), "Artan")

    def test_workspace_bar(self):
        ws = WorkspaceBar(self.theme)
        ws._active_ws = 0
        self.assertEqual(len(ws.buttons), 4)
        received = []
        ws.workspace_changed.connect(lambda idx: received.append(idx))
        ws.set_workspace(2)
        self.assertEqual(ws._active_ws, 2)
        self.assertEqual(received, [2])

        # Test set_active_index (does not emit signal, updates index)
        ws.set_active_index(3)
        self.assertEqual(ws._active_ws, 3)
        self.assertEqual(received, [2])  # no new emission

    def test_workspace_hide_toggle_config(self):
        from src.vitre_shell.core.config import config
        from src.vitre_shell.qvitre.panel import QVitrePanel
        config.set("panel.hideWorkspaces", True)
        config.set("panel.showWorkspaces", False)
        panel = QVitrePanel(self.bridge, self.theme, variant="top")
        self.assertTrue(hasattr(panel, "workspaces"))
        self.assertTrue(panel.workspaces.isHidden())

        config.set("panel.hideWorkspaces", False)
        config.set("panel.showWorkspaces", True)
        panel2 = QVitrePanel(self.bridge, self.theme, variant="top")
        self.assertFalse(panel2.workspaces.isHidden())
        panel.deleteLater()
        panel2.deleteLater()

    def test_clock_widget(self):
        clock = ClockWidget(self.theme)
        self.assertIn("|", clock.text())

    def test_status_pill(self):
        pill = StatusPill(self.theme, self.bridge)
        pill.update_state({
            "network": {"wifi_enabled": True, "ssid": "Artan Linux-Net"},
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

        qlinos_top = QVitrePanel(self.bridge, self.theme, variant="top")
        qlinos_top.update_theme()

    def test_notif_badge_button(self):
        notif = NotifBadgeButton(self.theme)
        notif.set_unread(3)
        self.assertEqual(notif._unread_count, 3)

    def test_dock_app_button(self):
        app_data = {"id": "terminal", "name": "Terminal", "icon": "utilities-terminal", "exec": "vitre-terminal"}
        btn = DockAppButton(app_data, self.theme)
        self.assertEqual(btn.toolTip(), "Terminal")
        btn.set_running(True)
        self.assertTrue(btn.running)

    def test_panels(self):
        top_panel = Panel(self.bridge, self.theme, variant="top")
        self.assertEqual(top_panel.height_hint, self.theme.panel_height)
        self.assertEqual(top_panel.brand_btn.height(), max(26, self.theme.panel_height - 20))

        qlinos_top = QVitrePanel(self.bridge, self.theme, variant="top")
        self.assertEqual(qlinos_top.height_hint, self.theme.panel_height)
        self.assertEqual(qlinos_top.brand_btn.height(), max(26, self.theme.panel_height - 20))

        single_bottom = Panel(self.bridge, self.theme, variant="single_bottom")
        self.assertEqual(single_bottom.height_hint, self.theme.dock_height)

        dock = Dock(self.bridge, self.theme)
        self.assertEqual(dock.size_hint, self.theme.dock_height)
        self.assertGreater(dock.sizeHint().width(), 50)

    def test_desktop_toggle_panel_mode(self):
        from src.vitre_shell.main import Desktop
        desktop = Desktop(self.bridge, self.theme)
        desktop.resize(1024, 768)
        desktop.show()

        # Initial mode is dual
        self.assertIsNotNone(desktop.top_panel)
        self.assertTrue(desktop.top_panel.isVisible())
        self.assertIsNotNone(desktop.dock)
        self.assertTrue(desktop.dock.isVisible())
        self.assertIsNone(desktop.bottom_panel)

        # Switch to single bottom bar
        desktop.toggle_panel_mode()
        self.assertIsNone(desktop.top_panel)
        self.assertIsNone(desktop.dock)
        self.assertIsNotNone(desktop.bottom_panel)
        self.assertTrue(desktop.bottom_panel.isVisible())

        # Switch back to dual
        desktop.toggle_panel_mode()
        self.assertIsNotNone(desktop.top_panel)
        self.assertTrue(desktop.top_panel.isVisible())
        self.assertIsNotNone(desktop.dock)
        self.assertTrue(desktop.dock.isVisible())
        self.assertIsNone(desktop.bottom_panel)

        desktop.close()

    def test_widget_animator(self):
        from PySide6.QtWidgets import QWidget
        from src.vitre_shell.qvitre import WidgetAnimator
        from PySide6.QtCore import QPoint

        w = QWidget()
        w.resize(100, 100)
        animator = WidgetAnimator(w)
        self.assertIsNotNone(animator.opacity_effect)

        animator.animate_show(QPoint(10, 0), QPoint(10, 20), duration=20)
        self.assertTrue(animator.is_opening)
        self.assertTrue(w.isVisible())
        animator.stop()
        self.assertFalse(animator.is_animating)

        animator.animate_hide(end_pos=QPoint(10, 0), duration=20)
        self.assertTrue(animator.is_closing)
        animator.stop()

    def test_fullscreen_blur_overlay_animations(self):
        from src.vitre_shell.widgets import FullscreenBlurOverlay
        overlay = FullscreenBlurOverlay(self.theme)
        self.assertEqual(overlay.blur_opacity, 0.0)

        overlay.set_blur_opacity(0.75)
        self.assertAlmostEqual(overlay.blur_opacity, 0.75, places=2)

        overlay.fade_in(duration=20)
        self.assertTrue(overlay.isVisible())

        overlay.fade_out(duration=20)

    def test_flyout_animations(self):
        from src.vitre_shell.widgets import (
            SystemTrayFlyout, QuickSettingsFlyout, CalendarFlyout, NotificationCenterFlyout,
        )
        from PySide6.QtCore import QPoint

        tray = SystemTrayFlyout(self.bridge, self.theme)
        self.assertIsNotNone(tray.animator)
        tray.animate_show(QPoint(50, 40), QPoint(50, 60), duration=20)
        self.assertTrue(tray.isVisible())
        tray.animate_hide(end_pos=QPoint(50, 40), duration=20)

        qs = QuickSettingsFlyout(self.bridge, self.theme)
        self.assertIsNotNone(qs.animator)
        qs.animate_show(QPoint(100, 40), QPoint(100, 60), duration=20)
        self.assertTrue(qs.isVisible())
        qs.animate_hide(end_pos=QPoint(100, 40), duration=20)

        cal = CalendarFlyout(self.theme)
        self.assertIsNotNone(cal.animator)
        cal.animate_show(QPoint(200, 40), QPoint(200, 60), duration=20)
        self.assertTrue(cal.isVisible())
        cal.animate_hide(end_pos=QPoint(200, 40), duration=20)

        notif = NotificationCenterFlyout(self.bridge, self.theme)
        self.assertIsNotNone(notif.animator)
        notif.animate_show(QPoint(300, 40), QPoint(300, 60), duration=20)
        self.assertTrue(notif.isVisible())
        notif.animate_hide(end_pos=QPoint(300, 40), duration=20)

    def test_desktop_shortcut_color(self):
        from src.vitre_shell.widgets import DesktopShortcutItem, DesktopShortcutsLayer
        layer = DesktopShortcutsLayer(self.bridge, self.theme)
        item = DesktopShortcutItem("Terminal", "utilities-terminal", "vitre-terminal", self.bridge, self.theme, layer)
        self.assertIn("color: #ffffff", item.styleSheet())

        # Switch to light theme
        config.set("theme.mode", "light")
        light_theme = Theme(config)
        item.theme = light_theme
        item.update_theme()
        self.assertIn("color: #ffffff", item.styleSheet())

        # Restore dark theme
        config.set("theme.mode", "dark")

    def test_launcher_animations(self):
        from src.vitre_shell.widgets import Launcher
        from src.vitre_shell.main import Desktop
        from PySide6.QtCore import QPoint
        desktop = Desktop(self.bridge, self.theme)
        desktop.resize(1024, 768)
        desktop.show()

        launcher = desktop.launcher
        self.assertEqual(launcher.blur_opacity, 0.0)

        # Empty click vs button click test in fullscreen
        launcher._fullscreen = True
        self.assertTrue(launcher._is_empty_space_click(QPoint(400, 300)))
        self.assertFalse(launcher._is_empty_space_click(QPoint(10, 10)))

        # Panel mode (Dual): should be anchored to top
        launcher._fullscreen = False
        launcher._update_container_geometry()
        self.assertTrue(launcher._anchored_top)

        # Switch to Single Bottom Mode: should be anchored to bottom
        desktop.toggle_panel_mode()
        launcher._update_container_geometry()
        self.assertFalse(launcher._anchored_top)

        # Switch back to Dual Mode: should be anchored to top
        desktop.toggle_panel_mode()
        launcher._update_container_geometry()
        self.assertTrue(launcher._anchored_top)

        launcher.animate_open()
        self.assertTrue(launcher.isVisible())

        launcher.animate_close()
        desktop.close()

    def test_osd_animations(self):
        from src.vitre_shell.widgets import OSD
        osd = OSD(self.theme)
        self.assertIsNotNone(osd.animator)
        osd.show_osd({"type": "volume", "value": 70, "muted": False})
        self.assertTrue(osd.isVisible())

    def test_qlinos_alert_and_popup_animations(self):
        from src.vitre_shell.qvitre import QVitreAlert, QVitrePopup, QVitreMenu
        popup = QVitrePopup(self.theme, 200, 200)
        self.assertIsNotNone(popup.animator)
        popup.animate_show_at(20, 20, duration=20)
        self.assertTrue(popup.isVisible())
        popup.animate_hide_at(duration=20)

        alert = QVitreAlert(self.theme, title="Test", message="Mesaj")
        self.assertIsNotNone(alert.animator)
        alert.show_centered(animated=True)
        self.assertTrue(alert.isVisible())
        alert._on_accept()

        menu = QVitreMenu(self.theme)
        menu.add_action("Test")
        self.assertIsNotNone(menu._opacity_effect)
        submenu = menu.addMenu("Alt Menü")
        self.assertIsInstance(submenu, QVitreMenu)

    def test_desktop_shortcut_inline_rename(self):
        import tempfile
        from src.vitre_shell.widgets import DesktopShortcutsLayer, DesktopShortcutItem

        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            doc_file = tmppath / "Belge.txt"
            doc_file.write_text("test", encoding="utf-8")

            layer = DesktopShortcutsLayer(self.bridge, self.theme)
            layer.desktop_dir = tmppath
            layer.load_desktop_items()

            item = next((b for b in layer.buttons if b.file_path and b.file_path.name == "Belge.txt"), None)
            self.assertIsNotNone(item)
            item.show()

            # Trigger inline rename
            item.start_rename()
            self.assertFalse(item.name_edit.isHidden())
            self.assertEqual(item.name_edit.text(), "Belge.txt")

            # Commit rename
            item.name_edit.setText("YeniBelge.txt")
            item._commit_rename()

            self.assertTrue((tmppath / "YeniBelge.txt").exists())
            self.assertFalse(doc_file.exists())

            # Verify layer refreshed with new item
            renamed_item = next((b for b in layer.buttons if b.file_path and b.file_path.name == "YeniBelge.txt"), None)
            self.assertIsNotNone(renamed_item)
            self.assertEqual(renamed_item.text(), "YeniBelge.txt")

            layer.deleteLater()

    def test_desktop_shortcut_icon_size_change(self):
        from src.vitre_shell.widgets import DesktopShortcutItem, DesktopShortcutsLayer
        layer = DesktopShortcutsLayer(self.bridge, self.theme)
        item = DesktopShortcutItem("Terminal", "terminal", "vitre-terminal", self.bridge, self.theme, layer)

        # Test small size (36)
        item.set_icon_size(36)
        self.assertEqual(item.icon_size, 36)
        self.assertEqual(item.iconSize().width(), 36)
        self.assertEqual(item.width(), 76)
        self.assertEqual(item.height(), 72)

        # Test standard size (44)
        item.set_icon_size(44)
        self.assertEqual(item.icon_size, 44)
        self.assertEqual(item.iconSize().width(), 44)
        self.assertEqual(item.width(), 88)
        self.assertEqual(item.height(), 82)

        # Test large size (56)
        item.set_icon_size(56)
        self.assertEqual(item.icon_size, 56)
        self.assertEqual(item.iconSize().width(), 56)
        self.assertEqual(item.width(), 104)
        self.assertEqual(item.height(), 96)

        # Test layer cell size reactivity
        config.set("desktop.iconSize", 36)
        self.assertEqual(layer.cell_width, 84)
        self.assertEqual(layer.cell_height, 80)

        config.set("desktop.iconSize", 56)
        self.assertEqual(layer.cell_width, 114)
        self.assertEqual(layer.cell_height, 106)

        config.set("desktop.iconSize", 44)
        self.assertEqual(layer.cell_width, 96)
        self.assertEqual(layer.cell_height, 92)

        layer.deleteLater()

    def test_desktop_shortcuts_layer_home_and_trash_toggle(self):
        from src.vitre_shell.widgets import DesktopShortcutsLayer
        from src.vitre_shell.core.event_bus import bus
        layer = DesktopShortcutsLayer(self.bridge, self.theme)

        # Both enabled by default
        config.set("desktop.showHome", True)
        config.set("desktop.showTrash", True)
        layer.sync_special_shortcuts()

        home_btn = next((b for b in layer.buttons if getattr(b, "special_id", None) == "home"), None)
        trash_btn = next((b for b in layer.buttons if getattr(b, "special_id", None) == "trash"), None)
        self.assertIsNotNone(home_btn)
        self.assertIsNotNone(trash_btn)
        self.assertTrue(home_btn.is_special)
        self.assertTrue(trash_btn.is_special)

        # Special buttons should not allow inline rename
        home_btn.start_rename()
        self.assertTrue(home_btn.name_edit.isHidden())

        # Test toggling home off via event
        config.set("desktop.showHome", False)
        bus.emit("desktop_show_home_changed", False)
        home_btn_after = next((b for b in layer.buttons if getattr(b, "special_id", None) == "home"), None)
        self.assertIsNone(home_btn_after)

        # Test toggling trash off via event
        config.set("desktop.showTrash", False)
        bus.emit("desktop_show_trash_changed", False)
        trash_btn_after = next((b for b in layer.buttons if getattr(b, "special_id", None) == "trash"), None)
        self.assertIsNone(trash_btn_after)

        # Test removing via remove_shortcut toggles config safely without deleting user folder
        config.set("desktop.showHome", True)
        layer.sync_special_shortcuts()
        new_home = next((b for b in layer.buttons if getattr(b, "special_id", None) == "home"), None)
        self.assertIsNotNone(new_home)
        layer.remove_shortcut(new_home)
        self.assertFalse(config.get("desktop.showHome"))

        # Restore defaults
        config.set("desktop.showHome", True)
        config.set("desktop.showTrash", True)
        layer.deleteLater()

    def test_desktop_trash_can_drop_and_empty(self):
        import tempfile
        from src.vitre_shell.widgets import DesktopShortcutsLayer, DesktopShortcutItem
        layer = DesktopShortcutsLayer(self.bridge, self.theme)

        with tempfile.TemporaryDirectory() as tmp_trash:
            trash_path = Path(tmp_trash)
            trash_btn = DesktopShortcutItem(
                name="Çöp Kutusu",
                icon_name="trash",
                exec_cmd="vitre-files",
                bridge=self.bridge,
                theme=self.theme,
                layer=layer,
                file_path=trash_path,
                is_special=True,
                special_id="trash",
            )

            # Test can accept drop for trash
            mime = QMimeData()
            test_file = trash_path / "dummy_outside.txt"
            test_file.write_text("trash me", encoding="utf-8")
            mime.setData("application/x-vitre-files", json.dumps([str(test_file)]).encode("utf-8"))
            self.assertTrue(trash_btn._can_accept_drop(mime))

            # Test emptying trash
            trash_file = trash_path / "trashed_file.txt"
            trash_file.write_text("in trash", encoding="utf-8")
            self.assertTrue(trash_file.exists())
            trash_btn._empty_trash()
            self.assertFalse(trash_file.exists())

            trash_btn.deleteLater()
        layer.deleteLater()

    def test_calendar_view_switching_and_gap(self):
        from src.vitre_shell.widgets import (
            CalendarFlyout, VIEW_DAYS, VIEW_MONTHS, VIEW_YEARS
        )
        from PySide6.QtCore import QDate
        cal = CalendarFlyout(self.theme)
        cal.current_date = QDate(2026, 9, 7)
        cal.selected_date = QDate(2026, 9, 7)
        cal.view_date = QDate(2026, 9, 1)
        cal._update_view()

        # 1. Spacing check: compact 2px gap between weekdays and date grid
        self.assertEqual(cal.page_days.layout().spacing(), 2)

        # 2. Initial state: Days view
        self.assertEqual(cal.view_mode, VIEW_DAYS)
        self.assertIn("2026", cal.btn_header.text())

        # 3. Header clicked -> Months view
        cal.btn_header.click()
        self.assertEqual(cal.view_mode, VIEW_MONTHS)
        self.assertEqual(cal.btn_header.text(), "2026")

        # 4. Header clicked again -> Years view (12-year range: 2016 - 2027)
        cal.btn_header.click()
        self.assertEqual(cal.view_mode, VIEW_YEARS)
        self.assertEqual(cal.btn_header.text(), "2016 - 2027")

        # 5. Nav buttons in Years view step by 12
        cal.btn_next.click()
        self.assertEqual(cal.btn_header.text(), "2028 - 2039")
        cal.btn_prev.click()
        self.assertEqual(cal.btn_header.text(), "2016 - 2027")

        # 6. Select year 2025 -> switches to Months view
        cal._select_year(2025)
        self.assertEqual(cal.view_mode, VIEW_MONTHS)
        self.assertEqual(cal.view_date.year(), 2025)

        # 7. Select month 10 (October) -> switches to Days view
        cal._select_month(10)
        self.assertEqual(cal.view_mode, VIEW_DAYS)
        self.assertEqual(cal.view_date.month(), 10)
        self.assertEqual(cal.view_date.year(), 2025)

        # 8. Today button resets to today and Days view
        cal.btn_today.click()
        self.assertEqual(cal.view_mode, VIEW_DAYS)
        self.assertEqual(cal.view_date.year(), QDate.currentDate().year())
        self.assertEqual(cal.view_date.month(), QDate.currentDate().month())
        cal.deleteLater()



if __name__ == "__main__":
    unittest.main()
