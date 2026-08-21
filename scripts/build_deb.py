#!/usr/bin/env python3
"""
LinOS Desktop Debian Package (.deb) Builder
Builds compliant .deb binaries from debian/ specs and project sources.
"""

import os
import sys
import shutil
import tarfile
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build_deb_tmp"


def calculate_size_kb(directory: Path) -> int:
    total_bytes = 0
    for root, _, files in os.walk(directory):
        for f in files:
            fp = Path(root) / f
            total_bytes += fp.stat().st_size
    return max(1, total_bytes // 1024)


def build_deb():
    print("=" * 60)
    print("  📦 LinOS Desktop Debian Paketi (.deb) Derleniyor")
    print("=" * 60)

    # Clean previous build directories
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    data_dir = BUILD_DIR / "data"
    control_dir = BUILD_DIR / "control"
    data_dir.mkdir()
    control_dir.mkdir()

    # Define target install paths
    usr_lib_linos = data_dir / "usr" / "lib" / "linos"
    usr_share_bg = data_dir / "usr" / "share" / "backgrounds" / "linos"
    usr_share_sessions = data_dir / "usr" / "share" / "wayland-sessions"
    usr_bin = data_dir / "usr" / "bin"

    usr_lib_linos.mkdir(parents=True, exist_ok=True)
    usr_share_bg.mkdir(parents=True, exist_ok=True)
    usr_share_sessions.mkdir(parents=True, exist_ok=True)
    usr_bin.mkdir(parents=True, exist_ok=True)

    print("[+] Kaynak dosyalar kopyalanıyor...")
    # Copy src
    shutil.copytree(PROJECT_ROOT / "src", usr_lib_linos / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # Copy config
    shutil.copytree(PROJECT_ROOT / "config", usr_lib_linos / "config", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # Copy wallpapers
    shutil.copytree(PROJECT_ROOT / "wallpapers", usr_share_bg, dirs_exist_ok=True)
    # Copy desktop session
    shutil.copy(PROJECT_ROOT / "config" / "xdg" / "linos-session.desktop", usr_share_sessions / "linos-session.desktop")
    # Copy session script
    session_bin = usr_bin / "linos-session"
    shutil.copy(PROJECT_ROOT / "config" / "wayland" / "linos-session", session_bin)
    os.chmod(session_bin, 0o755)

    # Calculate installed size
    installed_size = calculate_size_kb(data_dir)

    # Prepare debian control file
    control_content = f"""Package: linos-desktop
Version: 1.0.0-1
Section: x11
Priority: optional
Architecture: all
Depends: python3, labwc | wayfire | sway, pipewire, pipewire-pulse, wireplumber, network-manager, bluez, upower, brightnessctl, fonts-inter | fonts-dejavu, alsa-utils
Recommends: firefox-esr | chromium, nautilus | thunar, alacritty | foot | gnome-terminal
Installed-Size: {installed_size}
Maintainer: LinOS Core Team <dev@linos.org>
Homepage: https://github.com/linos-project
Description: LinOS Custom Desktop Environment
 A modern, modular, and lightweight Wayland-based desktop environment
 specifically crafted for the Debian-based LinOS Linux distribution.
 Includes modern status bar, app launcher, control center, dynamic wallpaper engine,
 and notification daemon.
"""
    (control_dir / "control").write_text(control_content, encoding="utf-8")

    # Post-install script
    postinst_content = """#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    echo "[LinOS] Desktop environment successfully registered."
fi
exit 0
"""
    postinst = control_dir / "postinst"
    postinst.write_text(postinst_content, encoding="utf-8")
    os.chmod(postinst, 0o755)

    print("[+] Arşivler oluşturuluyor (control.tar.gz & data.tar.gz)...")
    # Create debian-binary
    (BUILD_DIR / "debian-binary").write_text("2.0\n", encoding="utf-8")

    # Create control.tar.gz
    with tarfile.open(BUILD_DIR / "control.tar.gz", "w:gz") as tar:
        for item in control_dir.iterdir():
            tar.add(item, arcname=item.name)

    # Create data.tar.gz
    with tarfile.open(BUILD_DIR / "data.tar.gz", "w:gz") as tar:
        for item in data_dir.iterdir():
            tar.add(item, arcname=item.name)

    # Package into .deb using ar or python fallback
    deb_filename = "linos-desktop_1.0.0-1_all.deb"
    deb_path = DIST_DIR / deb_filename

    ar_bin = shutil.which("ar")
    if ar_bin:
        cmd = [ar_bin, "rcs", str(deb_path), "debian-binary", "control.tar.gz", "data.tar.gz"]
        subprocess.check_call(cmd, cwd=str(BUILD_DIR))
    else:
        # Simple ar archive creator in Python
        with open(deb_path, "wb") as out_f:
            out_f.write(b"!<arch>\n")
            for fname in ["debian-binary", "control.tar.gz", "data.tar.gz"]:
                fpath = BUILD_DIR / fname
                data = fpath.read_bytes()
                header = f"{fname:<16}{int(fpath.stat().st_mtime):<12}0     0     100644  {len(data):<10}`\n".encode("ascii")
                out_f.write(header)
                out_f.write(data)
                if len(data) % 2 != 0:
                    out_f.write(b"\n")

    # Cleanup temporary build dir
    shutil.rmtree(BUILD_DIR, ignore_errors=True)

    size_mb = deb_path.stat().st_size / (1024 * 1024)
    print("=" * 60)
    print("  ✅ Başarılı! Debian paketi hazırlandı:")
    print(f"  📁 {deb_path} ({size_mb:.2f} MB)")
    print("=" * 60)


if __name__ == "__main__":
    build_deb()
