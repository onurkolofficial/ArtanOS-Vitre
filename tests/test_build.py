#!/usr/bin/env python3
"""
Artan Linux Debian package build & integrity tests.
Builds every .deb defined in the build_deb manifest and verifies the artifacts in dist/.

Run:
    python -m unittest discover -s tests -v
    python tests/test_build.py
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from build_deb import PACKAGES, DEB_VERSION, DIST_DIR, build_all_deb


class TestDebBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_all_deb()

    def test_manifest_is_consistent(self):
        names = [p["name"] for p in PACKAGES]
        self.assertEqual(len(names), len(set(names)), "Paket isimleri benzersiz olmalı")
        self.assertIn("vitre-desktop", names)
        self.assertIn("vitre-clock", names)
        self.assertIn("vitre-camera", names)
        for pkg in PACKAGES:
            for key in ("name", "section", "summary", "body", "depends", "files"):
                self.assertIn(key, pkg, f"{pkg.get('name', '?')} paketinde '{key}' eksik")

    def test_all_sources_exist(self):
        for pkg in PACKAGES:
            for src_rel, _, _ in pkg["files"]:
                self.assertTrue(
                    (PROJECT_ROOT / src_rel).exists(),
                    f"{pkg['name']}: kaynak bulunamadı -> {src_rel}",
                )

    def test_all_artifacts_built(self):
        missing = []
        for pkg in PACKAGES:
            arch = pkg.get("arch", "all")
            deb_path = DIST_DIR / f"{pkg['name']}_{DEB_VERSION}_{arch}.deb"
            if deb_path.is_file() and deb_path.stat().st_size > 0:
                size_kb = deb_path.stat().st_size / 1024
                print(f"  [OK] {pkg['name']:<22} -> {deb_path.name} ({size_kb:.1f} KB)")
            else:
                missing.append(pkg["name"])
        self.assertFalse(missing, f"Eksik/bozuk paketler: {', '.join(missing)}")

    def test_iso_package_list_integrity_and_line_endings(self):
        """Tests that build-iso files have no CRLF corruption and package list is clean."""
        pkg_list_path = PROJECT_ROOT / "build-iso" / "package-list.chroot"
        self.assertTrue(pkg_list_path.exists())
        
        raw_bytes = pkg_list_path.read_bytes()
        self.assertNotIn(b"\r\n", raw_bytes, "package-list.chroot dosyası CRLF (\\r\\n) içermemeli")
        self.assertNotIn(b"\r", raw_bytes, "package-list.chroot dosyası \\r içermemeli")

        lines = [line.strip() for line in pkg_list_path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
        self.assertGreater(len(lines), 30)
        for pkg in lines:
            self.assertFalse(" " in pkg, f"Geçersiz paket adı: '{pkg}'")
            self.assertFalse("\r" in pkg, f"Paket adında \\r kalıntısı: '{pkg}'")

    def test_grub_and_plymouth_assets_integrity(self):
        """Tests that GRUB and Plymouth PNG assets have valid magic headers and theme.txt uses GNU Unifont."""
        from PySide6.QtGui import QImage
        
        # Test GRUB theme.txt
        theme_txt = PROJECT_ROOT / "config" / "grub" / "themes" / "artan" / "theme.txt"
        self.assertTrue(theme_txt.exists())
        content = theme_txt.read_text(encoding="utf-8")
        self.assertIn("GNU Unifont Regular 16", content)

        # Test GRUB png assets
        for p in (PROJECT_ROOT / "config" / "grub" / "themes" / "artan").rglob("*.png"):
            with open(p, "rb") as f:
                hdr = f.read(8)
            self.assertEqual(hdr, b"\x89PNG\r\n\x1a\n", f"Bozuk GRUB PNG başlığı: {p.name}")
            img = QImage(str(p))
            self.assertFalse(img.isNull(), f"QImage açılamadı: {p.name}")

        # Test Plymouth png assets
        for p in (PROJECT_ROOT / "config" / "plymouth" / "artan").glob("*.png"):
            with open(p, "rb") as f:
                hdr = f.read(8)
            self.assertEqual(hdr, b"\x89PNG\r\n\x1a\n", f"Bozuk Plymouth PNG başlığı: {p.name}")
            img = QImage(str(p))
            self.assertFalse(img.isNull(), f"QImage açılamadı: {p.name}")

        # Test wallpaper_3.jpg
        wp3 = PROJECT_ROOT / "wallpapers" / "wallpaper_3.jpg"
        self.assertTrue(wp3.exists())
        img = QImage(str(wp3))
        self.assertFalse(img.isNull(), "wallpaper_3.jpg açılamadı")
        self.assertGreaterEqual(img.width(), 1920)

    def test_licenses_and_copyright_integrity(self):
        """Tests that root LICENSE, debian/copyright, docs/LICENSES.md, and wallpaper credits exist."""
        # 1. Root LICENSE
        license_path = PROJECT_ROOT / "LICENSE"
        self.assertTrue(license_path.exists(), "Root LICENSE file missing")
        content = license_path.read_text(encoding="utf-8")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", content)
        self.assertIn("Version 3, 29 June 2007", content)

        # 2. debian/copyright
        copyright_path = PROJECT_ROOT / "debian" / "copyright"
        self.assertTrue(copyright_path.exists(), "debian/copyright missing")
        cp_content = copyright_path.read_text(encoding="utf-8")
        self.assertIn("Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/", cp_content)
        self.assertIn("Upstream-Name: ArtanOS-Vitre", cp_content)
        self.assertIn("License: GPL-3.0-or-later", cp_content)

        # 3. docs/LICENSES.md & wallpapers/CREDITS.md
        self.assertTrue((PROJECT_ROOT / "docs" / "LICENSES.md").exists(), "docs/LICENSES.md missing")
        self.assertTrue((PROJECT_ROOT / "wallpapers" / "CREDITS.md").exists(), "wallpapers/CREDITS.md missing")

        # 4. Verify all 8 wallpapers exist and are valid non-null images
        from PySide6.QtGui import QImage
        expected_wallpapers = [
            "wallpaper_1.jpg", "wallpaper_2.jpg", "wallpaper_3.jpg",
            "wallpaper_4.jpg", "wallpaper_5.jpg", "wallpaper_6.jpg",
            "wallpaper_7.png", "wallpaper_8.png",
        ]
        for wp_name in expected_wallpapers:
            wp_file = PROJECT_ROOT / "wallpapers" / wp_name
            self.assertTrue(wp_file.exists(), f"Wallpaper missing: {wp_name}")
            img = QImage(str(wp_file))
            self.assertFalse(img.isNull(), f"Wallpaper failed to load: {wp_name}")
            self.assertGreaterEqual(img.width(), 1920, f"Wallpaper width < 1920: {wp_name}")

        # 5. Verify /usr/share/doc/<pkg>/copyright exists in built packages
        for pkg in PACKAGES:
            doc_cp = PROJECT_ROOT / "build" / "deb" / pkg["name"] / "data" / "usr" / "share" / "doc" / pkg["name"] / "copyright"
            self.assertTrue(doc_cp.exists(), f"[{pkg['name']}] /usr/share/doc copyright file missing")
            self.assertGreater(doc_cp.stat().st_size, 100, f"[{pkg['name']}] copyright file empty")


if __name__ == "__main__":
    unittest.main(verbosity=2)
