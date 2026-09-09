import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtCore import Qt
from src.vitre_shell.theme import Theme
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_files.toolbar import FilesToolbar
from src.vitre_files.sidebar import PlacesSidebar

class TestLightThemeElements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_theme_light_mode_colors(self):
        theme = Theme({"theme": {"mode": "light"}})
        self.assertEqual(theme.mode, "light")
        self.assertEqual(theme.text_secondary, "#334155")
        self.assertEqual(theme.text_muted, "#475569")
        self.assertEqual(theme.placeholder_color, "#475569")
        
        # Test stylesheet replacement
        css = theme.stylesheet()
        self.assertIn("#475569", css)
        self.assertNotIn("var(--text-placeholder)", css)

        # Test application palette
        theme.apply(self.app)
        pal = self.app.palette()
        self.assertEqual(pal.color(QPalette.ColorRole.PlaceholderText).name(), "#475569")

    def test_svgicons_disabled_color_luminance(self):
        # Dark color -> disabled state should have muted dark color, not white
        ic_dark = SvgIconHelper.icon("chevron_left", color="#334155", size=16)
        dis_pm = ic_dark.pixmap(16, 16, QIcon.Mode.Disabled)
        img = dis_pm.toImage()
        # Find non-transparent pixel and check its RGB values
        found_pixel = False
        for y in range(img.height()):
            for x in range(img.width()):
                px = img.pixelColor(x, y)
                if px.alpha() > 20:
                    found_pixel = True
                    # Should be dark (red/green/blue well below 100), not white (255)
                    self.assertLess(px.red(), 100)
                    self.assertLess(px.green(), 100)
                    self.assertLess(px.blue(), 100)
                    break
            if found_pixel:
                break
        self.assertTrue(found_pixel)

    def test_sidebar_header_in_light_theme(self):
        theme = Theme({"theme": {"mode": "light"}})
        sb = PlacesSidebar(theme=theme)
        sb.update_theme(theme)

        # Ensure no child label has hardcoded white stylesheet
        headers = sb.findChildren(object, "sidebarHeader")
        self.assertTrue(len(headers) >= 2)
        for h in headers:
            # Inline stylesheet should be empty so that sb stylesheet rules apply
            self.assertEqual(h.styleSheet().strip(), "")

        # Sidebar stylesheet should contain #475569 for sidebarHeader
        self.assertIn("color: #475569;", sb.styleSheet())

    def test_toolbar_light_theme_icons_and_search(self):
        theme = Theme({"theme": {"mode": "light"}})
        tb = FilesToolbar(theme=theme)
        tb.update_theme(theme)

        # Toolbar stylesheet should have dark placeholder color
        self.assertIn("placeholder-text-color: #475569;", tb.styleSheet())
        self.assertNotIn("opacity: 0.35;", tb.styleSheet())

        # Test disabled button icon
        tb.btn_back.setEnabled(False)
        dis_pm = tb.btn_back.icon().pixmap(14, 14, QIcon.Mode.Disabled)
        img = dis_pm.toImage()
        found_pixel = False
        for y in range(img.height()):
            for x in range(img.width()):
                px = img.pixelColor(x, y)
                if px.alpha() > 20:
                    found_pixel = True
                    # Check that disabled icon is dark, not white
                    self.assertLess(px.red(), 100)
                    self.assertLess(px.green(), 100)
                    self.assertLess(px.blue(), 100)
                    break
            if found_pixel:
                break
        self.assertTrue(found_pixel)

if __name__ == "__main__":
    unittest.main()
