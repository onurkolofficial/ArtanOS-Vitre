#!/usr/bin/env python3
"""
LinOS Build & Test Verification Script
Builds all Debian (.deb) packages and verifies artifact integrity in dist/.
"""

import os
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Import the builder from build_deb
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from build_deb import build_all_deb, DIST_DIR

EXPECTED_PACKAGES = [
    "linos-desktop",
    "linos-terminal",
    "linos-settings",
    "linos-store",
    "linos-files",
    "linos-sysmon",
    "linos-calculator",
    "linos-text-editor",
    "linos-web-browser",
    "linos-driver-manager"
]


def test_build():
    print("=" * 65)
    print("  [TEST] LinOS Paket Derleme ve Bütünlük Doğrulama Testi")
    print("=" * 65)

    # 1. Derleme adımını çalıştır
    build_all_deb()

    # 2. dist/ çıktısını kontrol et
    print("\n🔍 Paket Bütünlüğü Denetleniyor...")
    missing = []
    found = []

    version = "1.0.0-1"
    for pkg in EXPECTED_PACKAGES:
        deb_name = f"{pkg}_{version}_all.deb"
        deb_path = DIST_DIR / deb_name
        if deb_path.is_file() and deb_path.stat().st_size > 0:
            size_kb = deb_path.stat().st_size / 1024
            found.append((pkg, deb_name, size_kb))
            print(f"  [OK] {pkg:<22} -> {deb_name} ({size_kb:.1f} KB)")
        else:
            missing.append(pkg)
            print(f"  [FAIL] {pkg:<22} -> BULUNAMADI!")

    print("=" * 65)
    if missing:
        print(f"  [ERROR] Test Başarısız! {len(missing)} paket eksik: {', '.join(missing)}")
        sys.exit(1)
    else:
        print(f"  [SUCCESS] Test Başarılı! Toplam {len(found)}/{len(EXPECTED_PACKAGES)} paket eksiksiz derlendi.")
        print("=" * 65)


if __name__ == "__main__":
    test_build()
