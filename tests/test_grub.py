"""
LinOS GRUB Theme - Unit Tests
Verifies GRUB2 theme structure, 9-slice assets, background images, and configuration files.
"""

import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestLinOSGrubTheme(unittest.TestCase):
    def setUp(self):
        self.grub_dir = PROJECT_ROOT / "config" / "grub"
        self.theme_dir = self.grub_dir / "themes" / "linos"
        self.icons_dir = self.theme_dir / "icons"

    def test_theme_txt_specification(self):
        """Tests that theme.txt exists and contains proper layout and styling properties."""
        theme_txt = self.theme_dir / "theme.txt"
        self.assertTrue(theme_txt.exists(), "theme.txt must exist in theme directory")
        
        content = theme_txt.read_text(encoding="utf-8")
        self.assertIn('desktop-image: "background.png"', content)
        self.assertIn('+ boot_menu', content)
        self.assertIn('selected_item_pixmap_style = "select_*.png"', content)
        self.assertIn('menu_pixmap_style = "box_*.png"', content)
        self.assertIn('Use', content)

    def test_background_images(self):
        """Tests that wallpaper_3 is correctly packaged as background image in theme."""
        bg_jpg = self.theme_dir / "background.jpg"
        bg_png = self.theme_dir / "background.png"
        
        self.assertTrue(bg_jpg.exists())
        self.assertTrue(bg_png.exists())
        self.assertGreater(bg_jpg.stat().st_size, 100000)
        self.assertGreater(bg_png.stat().st_size, 100000)

    def test_9slice_glass_slices(self):
        """Tests that 9-slice selection and box slices all exist and are non-empty."""
        slices = ["nw", "n", "ne", "w", "c", "e", "sw", "s", "se"]
        
        for prefix in ("select", "box"):
            for s in slices:
                p = self.theme_dir / f"{prefix}_{s}.png"
                self.assertTrue(p.exists(), f"Missing slice: {p.name}")
                self.assertGreater(p.stat().st_size, 10)

    def test_logo_and_icons(self):
        """Tests that branding logo and boot icons exist."""
        logo = self.theme_dir / "logo.png"
        self.assertTrue(logo.exists())
        self.assertGreater(logo.stat().st_size, 50)

        required_icons = [
            "linos.png", "debian.png", "gnu-linux.png",
            "recovery.png", "windows.png", "uefi.png", "reboot.png", "shutdown.png"
        ]
        for icon in required_icons:
            icon_path = self.icons_dir / icon
            self.assertTrue(icon_path.exists(), f"Missing icon: {icon}")
            self.assertGreater(icon_path.stat().st_size, 50)

    def test_grub_config_and_installer(self):
        """Tests linos-theme.cfg and install_theme.sh."""
        cfg = self.grub_dir / "linos-theme.cfg"
        self.assertTrue(cfg.exists())
        content = cfg.read_text(encoding="utf-8")
        self.assertIn('GRUB_THEME="/boot/grub/themes/linos/theme.txt"', content)
        self.assertIn('GRUB_GFXMODE="1920x1080', content)

        sh = self.grub_dir / "install_theme.sh"
        self.assertTrue(sh.exists())
        sh_content = sh.read_text(encoding="utf-8")
        self.assertIn("update-grub", sh_content)

    def test_isolinux_and_syslinux_bootloader(self):
        """Tests ISOLINUX / SYSLINUX splash, configuration, and LinOS branding."""
        iso_dir = PROJECT_ROOT / "config" / "bootloaders" / "isolinux"
        self.assertTrue(iso_dir.exists())

        splash = iso_dir / "splash.png"
        self.assertTrue(splash.exists())
        self.assertGreater(splash.stat().st_size, 50000)

        menu_cfg = (iso_dir / "menu.cfg").read_text(encoding="utf-8")
        self.assertIn("LinOS 1.0 Live", menu_cfg)
        self.assertIn("LinOS 1.0 Live (amd64)", menu_cfg)

        stdmenu_cfg = (iso_dir / "stdmenu.cfg").read_text(encoding="utf-8")
        self.assertIn("splash.png", stdmenu_cfg)
        self.assertIn("#38bdf8", stdmenu_cfg)

    def test_system_identification_files(self):
        """Tests /etc/os-release, lsb-release, issue, and hostname."""
        sys_dir = PROJECT_ROOT / "config" / "system"
        self.assertTrue(sys_dir.exists())

        os_rel = (sys_dir / "os-release").read_text(encoding="utf-8")
        self.assertIn('NAME="LinOS"', os_rel)
        self.assertIn('PRETTY_NAME="LinOS Linux 1.0 (amd64)"', os_rel)
        self.assertIn('ID=linos', os_rel)

        lsb_rel = (sys_dir / "lsb-release").read_text(encoding="utf-8")
        self.assertIn('DISTRIB_ID=LinOS', lsb_rel)
        self.assertIn('DISTRIB_RELEASE=1.0', lsb_rel)

        hostname = (sys_dir / "hostname").read_text(encoding="utf-8")
        self.assertIn("linos", hostname)


if __name__ == "__main__":
    unittest.main()
