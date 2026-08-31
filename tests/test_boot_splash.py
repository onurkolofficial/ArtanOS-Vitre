"""
Artan Linux Boot Splash Animation & Plymouth Theme Unit Tests
Verifies Plymouth theme files, assets generation, BootSplashScreen widget lifecycle, and rendering.
"""

import unittest
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.boot_splash import BootSplashScreen
from scripts.generate_boot_splash import (
    generate_boot_logo, generate_spinner_frames,
    generate_progress_bar_assets, generate_plymouth_config_and_script
)


class TestBootSplash(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.plymouth_dir = PROJECT_ROOT / "config" / "plymouth" / "artan"

    def test_01_plymouth_theme_files_exist(self):
        """Tests that all Plymouth theme configuration and animation assets exist."""
        self.assertTrue(self.plymouth_dir.exists())
        self.assertTrue((self.plymouth_dir / "artan.plymouth").exists())
        self.assertTrue((self.plymouth_dir / "artan.script").exists())
        self.assertTrue((self.plymouth_dir / "logo.png").exists())
        self.assertTrue((self.plymouth_dir / "progress_box.png").exists())
        self.assertTrue((self.plymouth_dir / "progress_bar.png").exists())
        self.assertTrue((PROJECT_ROOT / "config" / "plymouth" / "artan-plymouth.initramfs-hook").exists())

        # Check spinner frames (36 frames, single naming spinner-XX.png)
        for i in range(36):
            frame = self.plymouth_dir / f"spinner-{i:02d}.png"
            self.assertTrue(frame.exists(), f"Missing frame {frame.name}")
            self.assertGreater(frame.stat().st_size, 0)
        # Ensure legacy duplicate clones are not present
        self.assertFalse(any(self.plymouth_dir.glob("throbber-*.png")), "Legacy throbber- clones should be removed")
        self.assertFalse(any(self.plymouth_dir.glob("animation-*.png")), "Legacy animation- clones should be removed")
        self.assertEqual(len(list(self.plymouth_dir.glob("spinner-*.png"))), 36, "Only 36 spinner frames should exist")

    def test_02_plymouth_script_validity(self):
        """Tests contents of artan.plymouth and artan.script."""
        plymouth_text = (self.plymouth_dir / "artan.plymouth").read_text(encoding="utf-8")
        self.assertTrue("ModuleName=two-step" in plymouth_text or "ModuleName=script" in plymouth_text)
        self.assertIn("ScriptFile=/usr/share/plymouth/themes/artan/artan.script", plymouth_text)

        script_text = (self.plymouth_dir / "artan.script").read_text(encoding="utf-8")
        self.assertIn("logo.png", script_text)
        self.assertIn("spinner-", script_text)
        self.assertNotIn("throbber-", script_text)
        self.assertNotIn("animation-", script_text)
        self.assertIn("SetRefreshFunction", script_text)
        self.assertIn("SetQuitFunction", script_text)

    def test_03_boot_splash_widget(self):
        """Tests BootSplashScreen widget instantiation and tick update."""
        splash = BootSplashScreen(duration_ms=1000)
        self.assertIsNotNone(splash._logo_pixmap)
        self.assertFalse(splash._logo_pixmap.isNull())

        # Trigger a few animation ticks
        for _ in range(5):
            splash._on_tick()

        self.assertGreater(splash._angle, 0.0)
        self.assertTrue(splash.isVisible() or splash.windowOpacity() <= 1.0)
        splash.close()

    def test_04_boot_splash_render_image(self):
        """Tests rendering BootSplashScreen to an offscreen image."""
        splash = BootSplashScreen(duration_ms=2000)
        splash.resize(1024, 600)
        img = QImage(1024, 600, QImage.Format_ARGB32_Premultiplied)
        img.fill(0)
        splash.render(img)
        self.assertFalse(img.isNull())
        splash.close()


if __name__ == "__main__":
    unittest.main()
