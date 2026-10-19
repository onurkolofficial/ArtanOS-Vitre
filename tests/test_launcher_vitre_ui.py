# -*- coding: utf-8 -*-
"""
Tests for Vitre UI Launcher Migration and Panel Size Stability.
Verifies that:
1. VitreLauncherSurface properly handles acrylic glass styling, corner radius, and fullscreen mode.
2. VitreAppGridCard and VitreAppListRow integrate with Vitre UI tokens, SvgIconHelper, and VitreBadge.
3. VitreSearchInput is integrated in the Launcher for search and clear actions.
4. AppPropertiesDialog uses VitreDialog, VitreBadge, and VitreButton.
5. BrandButton maintains a stable fixed width and does not cause unwanted panel expansions on click.
"""

import sys
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QSize, QPoint

from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.config import config
from src.vitre_ui import (
    VitreTheme,
    VitreLauncherSurface,
    VitreAppGridCard,
    VitreAppListRow,
    VitreLetterHeader,
    VitreSearchInput,
    VitreButton,
    VitreBadge,
)
from src.vitre_ui.surfaces.panel import VitrePanel
from src.vitre_shell.components.launcher import Launcher, AppPropertiesDialog


class TestLauncherVitreUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.theme = Theme(config)

    def test_vitre_launcher_surface(self):
        surf = VitreLauncherSurface(theme=self.theme)
        self.assertEqual(surf.objectName(), "launcherContainer")
        self.assertAlmostEqual(surf._radius, 14.0)

        # Fullscreen toggling sets radius to 0
        surf.set_fullscreen(True)
        self.assertTrue(surf._is_fullscreen)
        self.assertAlmostEqual(surf._radius, 0.0)

        surf.set_fullscreen(False)
        self.assertFalse(surf._is_fullscreen)
        self.assertAlmostEqual(surf._radius, 14.0)
        self.assertIsNotNone(surf.animator)

    def test_vitre_app_grid_card(self):
        sample_app = {
            "id": "vitre-files",
            "name": "Files",
            "exec": "vitre-files",
            "icon": "folder",
            "comment": "File Manager",
            "category_display": "Utilities"
        }
        card = VitreAppGridCard(sample_app, icon_size=48, theme=self.theme)
        self.assertEqual(card.text(), "Files")
        self.assertEqual(card.toolTip(), "File Manager")
        self.assertEqual(card._icon_sz, 48)

        card.set_icon_size(32)
        self.assertEqual(card._icon_sz, 32)
        self.assertEqual(card.iconSize(), QSize(32, 32))

    def test_vitre_app_list_row(self):
        sample_app = {
            "id": "vitre-terminal",
            "name": "Terminal",
            "exec": "vitre-terminal",
            "icon": "terminal",
            "comment": "System Shell",
            "category_display": "System"
        }
        row = VitreAppListRow(sample_app, theme=self.theme, icon_size=32)
        self.assertEqual(row.lbl_name.text(), "Terminal")
        self.assertEqual(row.lbl_comm.text(), "System Shell")
        self.assertIsNotNone(row.badge)
        self.assertIsInstance(row.badge, VitreBadge)
        self.assertEqual(row.badge.text(), "System")

    def test_vitre_letter_header(self):
        hdr = VitreLetterHeader("A", theme=self.theme)
        self.assertEqual(hdr.lbl.text(), "A")

    def test_app_properties_dialog(self):
        sample_app = {
            "id": "vitre-terminal",
            "name": "Terminal",
            "exec": "vitre-terminal",
            "icon": "terminal",
            "comment": "System Shell",
            "category_display": "System",
            "path": "/usr/share/applications/vitre-terminal.desktop"
        }
        dlg = AppPropertiesDialog(sample_app, theme=self.theme)
        self.assertIsNotNone(dlg)
        from src.vitre_shell.core.i18n import _
        self.assertEqual(dlg.windowTitle(), _("Application Properties"))
        dlg.close()

    def test_launcher_instantiation(self):
        class DummyBridge:
            def launch_app(self, cmd):
                pass
        bridge = DummyBridge()
        launcher = Launcher(bridge, self.theme)
        self.assertIsInstance(launcher.container, VitreLauncherSurface)
        self.assertIsInstance(launcher.search, VitreSearchInput)
        self.assertIsInstance(launcher.btn_fullscreen, VitreButton)
        self.assertIsInstance(launcher.btn_sort, VitreButton)
        self.assertIsInstance(launcher.btn_size, VitreButton)
        self.assertIsInstance(launcher.btn_view, VitreButton)
        self.assertIsInstance(launcher.power_btn, VitreButton)

        # Rebuild grid and list
        launcher._view = "grid"
        launcher._rebuild()
        self.assertIsNotNone(launcher._grid_layout)

        launcher._view = "list"
        launcher._rebuild()
        self.assertIsNotNone(launcher._list_layout)

    def test_panel_brand_button_width_stability(self):
        """Verify that clicking the BrandButton does not cause panel expansion."""
        class DummyBridge:
            pass
        panel = VitrePanel(DummyBridge(), self.theme, variant="single_bottom")
        panel.resize(1000, 52)
        panel.show()
        self.app.processEvents()

        # Initial brand_btn width should be fixed to 78px
        initial_brand_w = panel.brand_btn.width()
        self.assertEqual(initial_brand_w, 78)

        initial_pref_w = panel.preferred_fit_width()

        # Simulate clicking the brand button multiple times
        panel.brand_btn.click()
        self.app.processEvents()

        after_click_brand_w = panel.brand_btn.width()
        self.assertEqual(after_click_brand_w, 78)

        after_click_pref_w = panel.preferred_fit_width()
        self.assertEqual(after_click_pref_w, initial_pref_w)

    def test_launcher_panel_alignment(self):
        """Verify that launcher aligns with panel left edge rather than BrandButton inset."""
        from PySide6.QtWidgets import QWidget
        from PySide6.QtCore import QRect

        class DummyBridge:
            def launch_app(self, cmd):
                pass

        desk = QWidget()
        desk.resize(1920, 1080)

        # Single bottom panel placed at x=100
        bp = QWidget(desk)
        bp.setGeometry(QRect(100, 1022, 800, 52))
        desk.bottom_panel = bp

        launcher = Launcher(DummyBridge(), self.theme, parent=desk)
        launcher.resize(1920, 1080)
        self.theme.config.set("panel.mode", "single")
        launcher._fullscreen = False
        launcher._update_container_geometry()

        # Launcher target X must match bottom_panel.geometry().left() (100)
        self.assertEqual(launcher._target_container_pos.x(), 100)

        # Launcher target Y must be above bottom_panel.geometry().top() (1022 - dlg_h - 8)
        expected_y = 1022 - launcher.container.height() - 8
        self.assertEqual(launcher._target_container_pos.y(), expected_y)

        # Dual mode placed at x=16
        tp = QWidget(desk)
        tp.setGeometry(QRect(16, 6, 1888, 44))
        desk.top_panel = tp
        self.theme.config.set("panel.mode", "dual")
        launcher._update_container_geometry()

        self.assertEqual(launcher._target_container_pos.x(), 16)
        self.assertEqual(launcher._target_container_pos.y(), tp.geometry().bottom() + 8)

    def test_launcher_theme_switching(self):
        """Verify launcher adapts colors and icons dynamically when switching themes."""
        class DummyBridge:
            def launch_app(self, cmd):
                pass

        launcher = Launcher(DummyBridge(), self.theme)

        # 1. Switch to Light Mode
        self.theme.mode = "light"
        self.theme.text = "#0f172a"
        self.theme.text_secondary = "#475569"
        launcher.update_theme(self.theme)

        # In light mode:
        # lbl_user must use theme.text
        self.assertIn(self.theme.text, launcher.lbl_user.styleSheet())
        # lbl_role must use secondary text
        self.assertIn(self.theme.text_secondary, launcher.lbl_role.styleSheet())
        # search input must use light translucent background
        self.assertIn("rgba(255, 255, 255, 0.45)", launcher.search.styleSheet())

        # 2. Switch back to Dark Mode
        self.theme.mode = "dark"
        self.theme.text = "#ffffff"
        self.theme.text_secondary = "#94a3b8"
        launcher.update_theme(self.theme)

        # In dark mode:
        self.assertIn(self.theme.text, launcher.lbl_user.styleSheet())
        self.assertIn(self.theme.text_secondary, launcher.lbl_role.styleSheet())
        self.assertIn("rgba(255, 255, 255, 0.08)", launcher.search.styleSheet())

    def test_launcher_surface_panel_mode_light_whiter_tint(self):
        """Verify VitreLauncherSurface utilizes elevated whiter tint in light theme panel mode."""
        from src.vitre_ui.surfaces.launcher import VitreLauncherSurface
        from PySide6.QtGui import QImage

        self.theme.mode = "light"
        surf = VitreLauncherSurface(theme=self.theme)
        surf.resize(400, 300)
        surf.set_fullscreen(False)

        img = QImage(400, 300, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        surf.render(img)

        # Center pixel must be luminous frosted white matching standardized surface (R > 200, G > 200, B > 200, Alpha between 120 and 200)
        center_color = img.pixelColor(200, 150)
        self.assertGreater(center_color.red(), 200)
        self.assertGreater(center_color.green(), 200)
        self.assertGreater(center_color.blue(), 200)
        self.assertGreater(center_color.alpha(), 120)
        self.assertLess(center_color.alpha(), 200)

    def test_app_drag_shortcut_creation(self):
        """Verify that VitreAppListRow transparently handles mouse events and Desktop adds shortcuts."""
        import json
        from PySide6.QtGui import QDropEvent
        from PySide6.QtCore import QMimeData
        from pathlib import Path

        sample_app = {
            "id": "vitre-calc-test",
            "name": "Calc Test",
            "exec": "vitre-calculator",
            "icon": "calculator",
            "comment": "Calculator Test",
            "category_display": "Utilities",
            "path": ""
        }
        row = VitreAppListRow(sample_app, theme=self.theme, icon_size=32)
        row.resize(300, 56)
        row.show()

        # Child elements must be transparent to mouse events to allow drag & drop anywhere
        self.assertTrue(row.icon_lbl.testAttribute(Qt.WA_TransparentForMouseEvents))
        self.assertTrue(row.lbl_name.testAttribute(Qt.WA_TransparentForMouseEvents))
        self.assertTrue(row.lbl_comm.testAttribute(Qt.WA_TransparentForMouseEvents))
        if row.badge:
            self.assertTrue(row.badge.testAttribute(Qt.WA_TransparentForMouseEvents))

        # Test adding shortcut on DesktopShortcutsLayer with app info
        from src.vitre_shell.main import Desktop
        desk = Desktop(None, self.theme)
        init_count = len(desk.shortcuts.buttons)

        mime = QMimeData()
        payload = {
            "id": "vitre-test-shortcut",
            "name": "Test Shortcut",
            "exec": "vitre-files",
            "icon": "folder",
            "path": ""
        }
        mime.setData("application/x-vitre-shortcut", json.dumps(payload).encode("utf-8"))

        drop_ev = QDropEvent(QPoint(350, 250), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
        desk.shortcuts.dropEvent(drop_ev)

        self.assertEqual(len(desk.shortcuts.buttons), init_count + 1)
        created_btn = desk.shortcuts.buttons[-1]
        self.assertEqual(created_btn.text(), "Test Shortcut")

        # Cleanup created shortcut file from Desktop
        if created_btn.file_path and created_btn.file_path.exists():
            try:
                created_btn.file_path.unlink()
            except Exception:
                pass

    def test_launcher_accepts_drops_and_drag_mode(self):
        """Verify Launcher and internal containers accept drops, and drag mode adjusts opacity."""
        import json
        from PySide6.QtGui import QDropEvent
        from PySide6.QtCore import QMimeData
        from src.vitre_shell.main import Desktop

        desk = Desktop(None, self.theme)
        launcher = desk.launcher
        self.assertTrue(launcher.acceptDrops())
        self.assertTrue(launcher._center_wrap.acceptDrops())
        self.assertTrue(launcher.container.acceptDrops())
        self.assertTrue(launcher.scroll.acceptDrops())

        # Test drag mode opacity adjustments
        launcher.set_drag_mode(True)
        effect = launcher.container.graphicsEffect()
        self.assertIsNotNone(effect)
        self.assertAlmostEqual(effect.opacity(), 0.0, places=2)
        self.assertAlmostEqual(launcher._blur_opacity, 0.0, places=2)

        launcher.set_drag_mode(False)
        self.assertIsNotNone(launcher.container.graphicsEffect())
        self.assertAlmostEqual(launcher.container.graphicsEffect().opacity(), 1.0, places=2)

        # Test dropping directly on Launcher forwards to desktop.shortcuts
        count_before = len(desk.shortcuts.buttons)
        payload = {
            "id": "vitre-launcher-drop-test",
            "name": "Drop Test App",
            "exec": "vitre-calc",
            "icon": "calculator",
            "path": ""
        }
        mime = QMimeData()
        mime.setData("application/x-vitre-shortcut", json.dumps(payload).encode("utf-8"))
        drop_launcher_ev = QDropEvent(QPoint(400, 300), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier)
        launcher.dropEvent(drop_launcher_ev)

        self.assertEqual(len(desk.shortcuts.buttons), count_before + 1)
        created_btn = desk.shortcuts.buttons[-1]
        self.assertEqual(created_btn.text(), "Drop Test App")

        # Cleanup
        if created_btn.file_path and created_btn.file_path.exists():
            try:
                created_btn.file_path.unlink()
            except Exception:
                pass

    def test_desktop_start_app_drag_lifecycle(self):
        """Verify seamless desktop app drag: launcher closes, preview floats, drops to shortcut."""
        from src.vitre_shell.main import Desktop
        from PySide6.QtGui import QMouseEvent, QKeyEvent

        desk = Desktop(None, self.theme)
        desk.resize(1920, 1080)
        desk.show()

        launcher = desk.launcher
        launcher.animate_open()
        self.app.processEvents()
        self.assertTrue(launcher.isVisible())

        sample_app = {
            "id": "vitre-unit-test-app",
            "name": "Unit Test App",
            "exec": "vitre-unit-test",
            "icon": "application-x-executable",
            "path": ""
        }

        # 1. Start drag session
        gpos_start = desk.mapToGlobal(QPoint(500, 300))
        desk.start_app_drag(sample_app, gpos_start)
        self.app.processEvents()

        # Launcher must be closed immediately
        self.assertFalse(launcher.isVisible())
        # Floating preview must be active
        self.assertIsNotNone(desk._drag_preview)
        self.assertTrue(desk._drag_preview.isVisible())

        # 2. Simulate mouse move
        move_ev = QMouseEvent(
            QMouseEvent.Type.MouseMove,
            QPoint(600, 400),
            desk.mapToGlobal(QPoint(600, 400)),
            Qt.LeftButton,
            Qt.LeftButton,
            Qt.NoModifier
        )
        desk.mouseMoveEvent(move_ev)
        self.app.processEvents()
        self.assertEqual(desk._drag_preview.pos(), QPoint(600 - 44, 400 - 41))

        # 3. Simulate drop on desktop
        count_before = len(desk.shortcuts.buttons)
        release_ev = QMouseEvent(
            QMouseEvent.Type.MouseButtonRelease,
            QPoint(600, 400),
            desk.mapToGlobal(QPoint(600, 400)),
            Qt.LeftButton,
            Qt.NoButton,
            Qt.NoModifier
        )
        desk.mouseReleaseEvent(release_ev)
        self.app.processEvents()

        # Drag preview must be removed and shortcut created
        self.assertIsNone(desk._drag_preview)
        self.assertEqual(len(desk.shortcuts.buttons), count_before + 1)
        created_btn = desk.shortcuts.buttons[-1]
        self.assertEqual(created_btn.text(), "Unit Test App")

        # 4. Test cancel via Escape key
        desk.start_app_drag(sample_app, gpos_start)
        self.assertIsNotNone(desk._drag_preview)
        esc_ev = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key_Escape, Qt.NoModifier)
        desk.keyPressEvent(esc_ev)
        self.app.processEvents()
        self.assertIsNone(desk._drag_preview)
        self.assertIsNone(desk._dragging_app)

        # Cleanup
        if created_btn.file_path and created_btn.file_path.exists():
            try:
                created_btn.file_path.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    unittest.main()

