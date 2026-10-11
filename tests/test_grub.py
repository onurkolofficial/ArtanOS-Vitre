"""
Artan Linux GRUB Theme - Unit Tests
Verifies GRUB2 theme structure, 9-slice assets, background images, and configuration files.
"""

import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestArtanGrubTheme(unittest.TestCase):
    def setUp(self):
        self.grub_dir = PROJECT_ROOT / "config" / "grub"
        self.theme_dir = self.grub_dir / "themes" / "artan"
        self.icons_dir = self.theme_dir / "icons"

    def test_theme_txt_specification(self):
        """Tests that theme.txt exists and contains proper layout and styling properties."""
        theme_txt = self.theme_dir / "theme.txt"
        self.assertTrue(theme_txt.exists(), "theme.txt must exist in theme directory")
        
        content = theme_txt.read_text(encoding="utf-8")
        self.assertIn('desktop-image: "background.png"', content)
        self.assertIn('+ boot_menu', content)
        self.assertIn('item_height = 34', content)
        self.assertIn('item_spacing = 14', content)
        self.assertIn('selected_item_pixmap_style = "select_*.png"', content)
        self.assertIn('__timeout__', content)

    def test_background_images_and_fonts(self):
        """Tests that custom frosted glass background and unicode font are correctly packaged."""
        bg_jpg = self.theme_dir / "background.jpg"
        bg_png = self.theme_dir / "background.png"
        font = self.theme_dir / "unicode.pf2"
        
        self.assertTrue(bg_jpg.exists())
        self.assertTrue(bg_png.exists())
        self.assertTrue(font.exists())
        self.assertGreater(bg_jpg.stat().st_size, 10000)
        self.assertGreater(bg_png.stat().st_size, 50000)
        self.assertGreater(font.stat().st_size, 100000)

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
            "artan.png", "debian.png", "gnu-linux.png",
            "recovery.png", "windows.png", "uefi.png", "reboot.png", "shutdown.png"
        ]
        for icon in required_icons:
            icon_path = self.icons_dir / icon
            self.assertTrue(icon_path.exists(), f"Missing icon: {icon}")
            self.assertGreater(icon_path.stat().st_size, 50)

    def test_grub_config_and_installer(self):
        """Tests artan-theme.cfg and install_theme.sh."""
        cfg = self.grub_dir / "artan-theme.cfg"
        self.assertTrue(cfg.exists())
        content = cfg.read_text(encoding="utf-8")
        self.assertIn('GRUB_THEME="/boot/grub/themes/artan/theme.txt"', content)
        self.assertIn('GRUB_TIMEOUT=10', content)
        self.assertIn('GRUB_GFXMODE="1920x1080', content)

        sh = self.grub_dir / "install_theme.sh"
        self.assertTrue(sh.exists())
        sh_content = sh.read_text(encoding="utf-8")
        self.assertIn("update-grub", sh_content)

    def test_live_grub_bootloaders(self):
        """Tests unified GRUB-EFI and GRUB-PC configurations and live boot entries."""
        bootloaders_dir = PROJECT_ROOT / "config" / "bootloaders"
        for target in ["grub-efi", "grub-pc"]:
            g_dir = bootloaders_dir / target
            self.assertTrue(g_dir.exists(), f"Missing bootloader directory: {target}")

            grub_cfg = (g_dir / "grub.cfg").read_text(encoding="utf-8")
            self.assertIn("Artan Linux 1.0.0.202610 Live", grub_cfg)
            self.assertIn("Artan Linux 1.0.0.202610 Live (amd64)", grub_cfg)
            self.assertIn("/boot/grub/themes/artan/theme.txt", grub_cfg)
            self.assertIn("live_kernel", grub_cfg)
            self.assertIn("grub_platform", grub_cfg)

    def test_system_identification_files(self):
        """Tests /etc/os-release, lsb-release, issue, and hostname."""
        sys_dir = PROJECT_ROOT / "config" / "system"
        self.assertTrue(sys_dir.exists())

        os_rel = (sys_dir / "os-release").read_text(encoding="utf-8")
        self.assertIn('NAME="Artan Linux"', os_rel)
        self.assertTrue('PRETTY_NAME="Artan Linux 1.0.0 (Vitre DE)"' in os_rel or 'PRETTY_NAME="Artan Linux 1.0 (Vitre DE)"' in os_rel or 'PRETTY_NAME="Artan Linux 1.0.0.202610 (Vitre DE)"' in os_rel)
        self.assertIn('ID=artan', os_rel)

        lsb_rel = (sys_dir / "lsb-release").read_text(encoding="utf-8")
        self.assertIn('DISTRIB_ID=Artan', lsb_rel)
        self.assertIn('DISTRIB_RELEASE=1.0.0.202610', lsb_rel)

        hostname = (sys_dir / "hostname").read_text(encoding="utf-8")
        self.assertIn("artan", hostname)


if __name__ == "__main__":
    unittest.main()
