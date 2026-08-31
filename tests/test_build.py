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
            deb_path = DIST_DIR / f"{pkg['name']}_{DEB_VERSION}_all.deb"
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
