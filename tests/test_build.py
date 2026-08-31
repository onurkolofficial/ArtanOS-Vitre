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


if __name__ == "__main__":
    unittest.main(verbosity=2)
