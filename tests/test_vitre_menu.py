import sys
import unittest
from unittest import mock
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon, QPixmap, QColor, QFont, QFontMetrics, QImage, QShowEvent
from PySide6.QtCore import Qt, QSize, QPoint, QRect

from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_ui.core.theme import VitreTheme
from src.vitre_ui.core.svgicons import SvgIconHelper


class TestVitreMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        VitreTheme.set_mode("dark")
        self.theme = VitreTheme.current()
        self.menu = VitreMenu(theme=self.theme, menu_width=250)

    def tearDown(self):
        self.menu.close()
        self.menu.deleteLater()

    def test_default_fixed_width_and_custom_width(self):
        """Verifies default fixed width is 250px and customizable."""
        self.assertEqual(self.menu.menu_width(), 250)
        self.assertEqual(self.menu.minimumWidth(), 250)
        self.assertEqual(self.menu.maximumWidth(), 250)
        self.assertEqual(self.menu.sizeHint().width(), 250)

        # Update width to 280
        self.menu.set_menu_width(280)
        self.assertEqual(self.menu.menu_width(), 280)
        self.assertEqual(self.menu.minimumWidth(), 280)
        self.assertEqual(self.menu.maximumWidth(), 280)
        self.assertEqual(self.menu.sizeHint().width(), 280)

    def test_four_icon_structures(self):
        """
        Verifies the 4 standard structural menu configurations requested by the user:
        1: [BOŞ] [METİN] [BOŞ]
        2: [SİMGE] [METİN] [BOŞ]
        3: [SİMGE] [METİN] [SİMGE]
        4: [BOŞ] [METİN] [SİMGE]
        """
        # 1: [BOŞ] [METİN] [BOŞ]
        a1 = self.menu.add_action("Plain Action")
        self.assertIsNone(a1.property("_vitre_left_icon"))
        self.assertIsNone(a1.property("_vitre_right_icon"))

        # 2: [SİMGE] [METİN] [BOŞ]
        a2 = self.menu.add_action("Copy Action", left_icon="copy")
        self.assertEqual(a2.property("_vitre_left_icon"), "copy")
        self.assertIsNone(a2.property("_vitre_right_icon"))

        # 3: [SİMGE] [METİN] [SİMGE]
        a3 = self.menu.add_action("External Action", left_icon="copy", right_icon="arrow-up-right")
        self.assertEqual(a3.property("_vitre_left_icon"), "copy")
        self.assertEqual(a3.property("_vitre_right_icon"), "arrow-up-right")

        # 4: [BOŞ] [METİN] [SİMGE]
        a4 = self.menu.add_action("Settings Action", right_icon="settings")
        self.assertIsNone(a4.property("_vitre_left_icon"))
        self.assertEqual(a4.property("_vitre_right_icon"), "settings")

    def test_text_elision_calculation(self):
        """Verifies text elision with ellipsis ('...') for long labels in fixed-width menu."""
        long_text = "Bu çok uzun bir menü seçeneği başlığıdır ve sabit genişlikli bağlam menüsüne sığmayacaktır."
        a_long = self.menu.add_action(long_text, left_icon="file", right_icon="star")

        fm = self.menu.fontMetrics()
        # Full text exceeds 160px available content width
        self.assertGreater(fm.horizontalAdvance(long_text), 160)

        # Elided text must be shorter and end with an ellipsis
        elided = fm.elidedText(long_text, Qt.TextElideMode.ElideRight, 160)
        self.assertLessEqual(fm.horizontalAdvance(elided), 160)
        self.assertTrue(elided.endswith("…") or elided.endswith("..."))

    def test_static_icon_helpers(self):
        """Verifies set_action_left_icon, set_action_right_icon, and set_action_icons."""
        act = self.menu.addAction("Test Helper")
        VitreMenu.set_action_left_icon(act, "cut", reserve_space=True)
        self.assertEqual(act.property("_vitre_left_icon"), "cut")
        self.assertTrue(act.property("_vitre_reserve_left"))

        VitreMenu.set_action_right_icon(act, "chevron-right")
        self.assertEqual(act.property("_vitre_right_icon"), "chevron-right")

        VitreMenu.set_action_icons(act, left_icon="trash", right_icon="star")
        self.assertEqual(act.property("_vitre_left_icon"), "trash")
        self.assertEqual(act.property("_vitre_right_icon"), "star")

    def test_submenus_inherit_properties(self):
        """Verifies submenus inherit theme and width from parent VitreMenu."""
        sub = self.menu.add_submenu("Submenu Title", left_icon="folder", right_icon="chevron-right")
        self.assertIsInstance(sub, VitreMenu)
        self.assertEqual(sub.menu_width(), self.menu.menu_width())
        self.assertEqual(sub.theme, self.theme)

    def test_action_callback_trigger(self):
        """Verifies triggered callback executes cleanly."""
        called = []
        act = self.menu.add_action("Trigger Test", callback=lambda: called.append(True))
        act.trigger()
        self.app.processEvents()
        self.assertEqual(called, [True])

    def test_render_all_structures_to_image(self):
        """Verifies paintEvent successfully renders all 4 structures and long text offscreen."""
        # Add 1 of each structure plus separator, long text, checkable, and shortcut
        self.menu.add_action("1: Empty Left and Right")
        self.menu.add_action("2: Left Icon Only", left_icon="copy")
        self.menu.add_action("3: Both Icons", left_icon="star", right_icon="arrow-up-right")
        self.menu.add_action("4: Right Icon Only", right_icon="settings")
        self.menu.add_separator()
        self.menu.add_action(
            "Long Action With Ellipsis That Overflow Standard Geometry",
            left_icon="file",
            shortcut="Ctrl+L"
        )
        self.menu.add_action("Checkable Item", checkable=True, checked=True)
        self.menu.add_action("Disabled Item", left_icon="trash", enabled=False)

        self.menu.show()
        self.app.processEvents()

        # Render offscreen
        img = QImage(self.menu.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        self.menu.render(img)

        self.assertFalse(img.isNull())
        self.assertEqual(img.width(), 250)
        self.assertGreater(img.height(), 150)

    def test_render_light_mode_and_alignment(self):
        """Verifies rendering in light theme mode and with align_icons=False."""
        VitreTheme.set_mode("light")
        light_menu = VitreMenu(theme=VitreTheme.current(), menu_width=240, align_icons=False)
        light_menu.add_action("Plain item without left icon")
        light_menu.add_action("Item with right icon", right_icon="check")
        light_menu.show()
        self.app.processEvents()

        img = QImage(light_menu.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        light_menu.render(img)

        self.assertFalse(img.isNull())
        self.assertEqual(img.width(), 240)
        light_menu.close()
        light_menu.deleteLater()
        VitreTheme.set_mode("dark")

    def test_dynamic_theme_resolution_and_icon_colors(self):
        """Verifies VitreMenu defaults to active VitreTheme and updates icon colors for light and dark modes."""
        VitreTheme.set_mode("light")
        menu_light = VitreMenu()
        self.assertEqual(menu_light._get_theme_icon_color(), "#0f172a")

        VitreTheme.set_mode("dark")
        menu_dark = VitreMenu()
        self.assertIn(menu_dark._get_theme_icon_color().lower(), ["#ffffff", "#f8fafc"])

        # Test apply_palette
        menu_light.apply_palette(VitreTheme.palette(is_dark=False))
        self.assertEqual(menu_light._get_theme_icon_color(), "#0f172a")

        menu_light.close()
        menu_light.deleteLater()
        menu_dark.close()
        menu_dark.deleteLater()

    def test_menu_action_svg_icons(self):
        """Verifies that common menu icons (file, zoom, refresh, maximize, chevrons, check_square) resolve to SVGs and not fallback tiles."""
        required_icons = [
            "file", "file-plus", "file_plus", "file-text", "file_text",
            "folder-open", "folder_open", "chevron-right", "chevron_right",
            "zoom-in", "zoom_in", "zoom-out", "zoom_out",
            "refresh-cw", "refresh_cw", "maximize", "check-square", "check_square"
        ]
        for ic in required_icons:
            norm = SvgIconHelper.ALIASES.get(ic.lower(), ic.lower())
            has_svg = (norm in SvgIconHelper.SVGS) or (norm.replace("-", "_") in SvgIconHelper.SVGS)
            self.assertTrue(has_svg, f"Icon '{ic}' (resolved to '{norm}') should have an SVG in SvgIconHelper.SVGS")
            pm = SvgIconHelper.pixmap(ic, "#38bdf8", 16)
            self.assertFalse(pm.isNull(), f"Pixmap for '{ic}' must not be null")


class TestVitreMenuScreenClamping(unittest.TestCase):
    """Verifies VitreMenu clamps its position to stay within screen boundaries."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        VitreTheme.set_mode("dark")
        self.theme = VitreTheme.current()
        self.menu = VitreMenu(theme=self.theme, menu_width=250)
        # Add some actions so sizeHint() returns a realistic height
        self.menu.add_action("Option One")
        self.menu.add_action("Option Two")
        self.menu.add_action("Option Three")

        # Mock screen: 800x600 available geometry at (0, 0)
        self.mock_screen = mock.MagicMock()
        self.mock_screen.availableGeometry.return_value = QRect(0, 0, 800, 600)

        self._screen_at_patcher = mock.patch.object(
            QApplication, "screenAt", return_value=self.mock_screen
        )
        self._primary_screen_patcher = mock.patch.object(
            QApplication, "primaryScreen", return_value=self.mock_screen
        )
        self._screen_at_patcher.start()
        self._primary_screen_patcher.start()

    def tearDown(self):
        self._screen_at_patcher.stop()
        self._primary_screen_patcher.stop()
        self.menu.close()
        self.menu.deleteLater()

    def test_clamp_right_edge(self):
        """Menu positioned near right edge must be clamped to stay on screen."""
        # Screen: 0..800 wide. Menu width: 250. Menu must not extend past x=800.
        self.menu.move(600, 100)
        event = QShowEvent()
        self.menu.showEvent(event)
        menu_right = self.menu.pos().x() + self.menu.sizeHint().width()
        self.assertLessEqual(menu_right, 800 - 4, "Menu right edge must not exceed screen")

    def test_clamp_left_edge(self):
        """Menu positioned off the left edge must be clamped."""
        self.menu.move(-100, 100)
        event = QShowEvent()
        self.menu.showEvent(event)
        self.assertGreaterEqual(self.menu.pos().x(), 0, "Menu left edge must stay on screen")

    def test_clamp_bottom_edge(self):
        """Menu positioned near bottom edge must be clamped upward."""
        self.menu.move(100, 500)
        event = QShowEvent()
        self.menu.showEvent(event)
        menu_bottom = self.menu.pos().y() + self.menu.sizeHint().height()
        self.assertLessEqual(menu_bottom, 600 - 4, "Menu bottom edge must not exceed screen")

    def test_clamp_top_edge(self):
        """Menu positioned off the top edge must be clamped downward."""
        self.menu.move(100, -100)
        event = QShowEvent()
        self.menu.showEvent(event)
        self.assertGreaterEqual(self.menu.pos().y(), 0, "Menu top edge must stay on screen")

    def test_no_clamp_when_fully_on_screen(self):
        """Menu fully on screen must not be repositioned horizontally (only anim offset)."""
        self.menu.move(100, 100)
        event = QShowEvent()
        self.menu.showEvent(event)
        # X should not change; Y may differ by animation offset (-6)
        self.assertEqual(self.menu.pos().x(), 100, "Menu X should not move when already on screen")
        self.assertGreaterEqual(self.menu.pos().y(), 0, "Menu Y should stay on screen")


if __name__ == "__main__":
    unittest.main()
