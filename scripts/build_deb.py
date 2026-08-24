#!/usr/bin/env python3
"""
LinOS Multi-Package Debian (.deb) Builder
Builds compliant .deb binaries for LinOS Desktop and all standalone modular applications.
"""

import os
import sys
import shutil
import tarfile
import subprocess
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_ROOT = PROJECT_ROOT / "build_deb_tmp"


def calculate_size_kb(directory: Path) -> int:
    total_bytes = 0
    for root, _, files in os.walk(directory):
        for f in files:
            fp = Path(root) / f
            total_bytes += fp.stat().st_size
    return max(1, total_bytes // 1024)


def set_tar_permissions(tarinfo):
    """Normalize file permissions and ownership for Debian package compliance."""
    tarinfo.uid = 0
    tarinfo.gid = 0
    tarinfo.uname = "root"
    tarinfo.gname = "root"
    if tarinfo.isdir():
        tarinfo.mode = 0o755
    elif (
        tarinfo.name.endswith("postinst")
        or "/bin/" in tarinfo.name
        or tarinfo.name.startswith("usr/bin/")
        or tarinfo.name.startswith("./usr/bin/")
    ):
        tarinfo.mode = 0o755
    else:
        tarinfo.mode = 0o644
    return tarinfo


def package_deb(build_dir: Path, output_deb_path: Path):
    """Creates a Debian .deb archive purely in Python to ensure cross-platform compatibility on Linux, WSL, and Windows."""
    control_dir = build_dir / "control"
    data_dir = build_dir / "data"

    # 1. Create debian-binary (4 bytes)
    debian_binary_path = build_dir / "debian-binary"
    debian_binary_path.write_text("2.0\n", encoding="utf-8")

    # 2. Create control.tar.gz
    control_tar_path = build_dir / "control.tar.gz"
    with tarfile.open(control_tar_path, "w:gz") as tar:
        for item in sorted(control_dir.iterdir()):
            tar.add(item, arcname=item.name, filter=set_tar_permissions)

    # 3. Create data.tar.gz
    data_tar_path = build_dir / "data.tar.gz"
    with tarfile.open(data_tar_path, "w:gz") as tar:
        for item in sorted(data_dir.iterdir()):
            tar.add(item, arcname=item.name, filter=set_tar_permissions)

    # 4. Write Debian .deb (standard ar archive) in pure Python
    # This avoids binutils 'ar' temporary file / locking permission errors on WSL DrvFs /mnt/c/ mounts
    if output_deb_path.exists():
        try:
            output_deb_path.unlink()
        except Exception:
            pass

    with open(output_deb_path, "wb") as out_f:
        out_f.write(b"!<arch>\n")
        for fname in ["debian-binary", "control.tar.gz", "data.tar.gz"]:
            fpath = build_dir / fname
            data = fpath.read_bytes()
            mtime = int(fpath.stat().st_mtime)
            header = f"{fname:<16}{mtime:<12}0     0     100644  {len(data):<10}`\n".encode("ascii")
            out_f.write(header)
            out_f.write(data)
            if len(data) % 2 != 0:
                out_f.write(b"\n")


def build_package(pkg_name: str, version: str, section: str, desc_summary: str, desc_body: str, depends: str, files_map: list):
    pkg_build_dir = BUILD_ROOT / pkg_name
    if pkg_build_dir.exists():
        shutil.rmtree(pkg_build_dir)
    
    data_dir = pkg_build_dir / "data"
    control_dir = pkg_build_dir / "control"
    data_dir.mkdir(parents=True, exist_ok=True)
    control_dir.mkdir(parents=True, exist_ok=True)

    # Copy files according to mapping: (source_rel_path, target_dest_dir, is_executable)
    for src_rel, dest_rel, is_exec in files_map:
        src_path = PROJECT_ROOT / src_rel
        dest_dir = data_dir / dest_rel.lstrip("/")
        dest_dir.mkdir(parents=True, exist_ok=True)

        if src_path.is_file():
            target_file = dest_dir / src_path.name
            shutil.copy2(src_path, target_file)
            if is_exec:
                os.chmod(target_file, 0o755)
        elif src_path.is_dir():
            shutil.copytree(src_path, dest_dir / src_path.name, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    installed_size = calculate_size_kb(data_dir)

    control_content = f"""Package: {pkg_name}
Version: {version}
Section: {section}
Priority: optional
Architecture: all
Depends: {depends}
Installed-Size: {installed_size}
Maintainer: LinOS Core Team <dev@linos.org>
Homepage: https://github.com/linos-project
Description: {desc_summary}
 {desc_body}
"""
    (control_dir / "control").write_text(control_content, encoding="utf-8")

    # Post-install script
    postinst_content = f"""#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    echo "[LinOS] {pkg_name} successfully configured."
fi
exit 0
"""
    postinst = control_dir / "postinst"
    postinst.write_text(postinst_content, encoding="utf-8")
    os.chmod(postinst, 0o755)

    deb_filename = f"{pkg_name}_{version}_all.deb"
    deb_path = DIST_DIR / deb_filename
    package_deb(pkg_build_dir, deb_path)
    size_kb = deb_path.stat().st_size / 1024
    print(f"  • [OK] {pkg_name:<16} ➔ {deb_filename} ({size_kb:.1f} KB)")


def build_all_deb():
    print("=" * 65)
    print("  📦 LinOS Çoklu Debian (.deb) Paket Derleyici Başlatıldı")
    print("=" * 65)

    if BUILD_ROOT.exists():
        shutil.rmtree(BUILD_ROOT)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_ROOT.mkdir(parents=True, exist_ok=True)

    version = "1.0.0-1"

    # 1. linos-desktop (Meta & Shell)
    desktop_files = [
        ("src", "usr/lib/linos", False),
        ("config", "usr/lib/linos", False),
        ("wallpapers", "usr/share/backgrounds/linos", False),
        ("config/xdg/linos-session.desktop", "usr/share/wayland-sessions", False),
        ("config/wayland/linos-session", "usr/bin", True)
    ]
    build_package(
        pkg_name="linos-desktop",
        version=version,
        section="x11",
        desc_summary="LinOS Custom Desktop Environment (Core & Shell)",
        desc_body="A modern, modular, and lightweight Wayland-based desktop environment for LinOS.",
        depends="python3, linos-terminal, linos-settings, linos-store, linos-files, linos-sysmon, linos-calculator, linos-text-editor, linos-web-browser, linos-driver-manager, labwc | wayfire | sway, pipewire, wireplumber, network-manager, bluez, upower, brightnessctl, fonts-inter | fonts-dejavu",
        files_map=desktop_files
    )

    # 2. linos-terminal
    terminal_files = [
        ("config/bin/linos-terminal", "usr/bin", True),
        ("config/xdg/applications/linos-terminal.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-terminal",
        version=version,
        section="utils",
        desc_summary="LinOS Modern Web Terminal",
        desc_body="Standalone, fast, and feature-rich terminal emulator for LinOS.",
        depends="python3",
        files_map=terminal_files
    )

    # 3. linos-settings
    settings_files = [
        ("config/bin/linos-settings", "usr/bin", True),
        ("config/xdg/applications/linos-settings.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-settings",
        version=version,
        section="admin",
        desc_summary="LinOS Control Center & Settings",
        desc_body="Standalone system settings and preference configuration center for LinOS.",
        depends="python3",
        files_map=settings_files
    )

    # 4. linos-store
    store_files = [
        ("config/bin/linos-store", "usr/bin", True),
        ("config/xdg/applications/linos-store.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-store",
        version=version,
        section="gnome",
        desc_summary="LinOS Software Center",
        desc_body="Application discovery, package management, and software update manager for LinOS.",
        depends="python3",
        files_map=store_files
    )

    # 5. linos-files
    files_app_files = [
        ("config/bin/linos-files", "usr/bin", True),
        ("config/xdg/applications/linos-files.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-files",
        version=version,
        section="utils",
        desc_summary="LinOS File Manager",
        desc_body="Intuitive file manager with fast directory navigation and desktop integration.",
        depends="python3",
        files_map=files_app_files
    )

    # 6. linos-sysmon
    sysmon_files = [
        ("config/bin/linos-sysmon", "usr/bin", True),
        ("config/xdg/applications/linos-sysmon.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-sysmon",
        version=version,
        section="admin",
        desc_summary="LinOS System Resource Monitor",
        desc_body="Real-time CPU, RAM, NVMe storage, and process resource utilization monitor.",
        depends="python3",
        files_map=sysmon_files
    )

    # 7. linos-calculator
    calculator_files = [
        ("config/bin/linos-calculator", "usr/bin", True),
        ("config/xdg/applications/linos-calculator.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-calculator",
        version=version,
        section="utils",
        desc_summary="LinOS Calculator",
        desc_body="Normal and advanced (scientific) calculator with a modern, theme-aware interface.",
        depends="python3",
        files_map=calculator_files
    )

    # 8. linos-text-editor
    texteditor_files = [
        ("config/bin/linos-text-editor", "usr/bin", True),
        ("config/xdg/applications/linos-text-editor.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-text-editor",
        version=version,
        section="utils",
        desc_summary="LinOS Text Editor",
        desc_body="Lightweight text and code editor with adjustable font, size, and line numbers.",
        depends="python3",
        files_map=texteditor_files
    )

    # 9. linos-web-browser
    webbrowser_files = [
        ("config/bin/linos-web-browser", "usr/bin", True),
        ("config/xdg/applications/linos-web-browser.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-web-browser",
        version=version,
        section="web",
        desc_summary="LinOS Web Browser",
        desc_body="Tabbed web browser with editable start-page shortcut grid, bookmarks, history, and download manager.",
        depends="python3",
        files_map=webbrowser_files
    )

    # 10. linos-driver-manager
    drivermanager_files = [
        ("config/bin/linos-driver-manager", "usr/bin", True),
        ("config/xdg/applications/linos-driver-manager.desktop", "usr/share/applications", False)
    ]
    build_package(
        pkg_name="linos-driver-manager",
        version=version,
        section="admin",
        desc_summary="LinOS Driver Manager",
        desc_body="Graphics driver management center for installing, removing and updating GPU drivers.",
        depends="python3",
        files_map=drivermanager_files
    )

    # Cleanup temporary build dir
    shutil.rmtree(BUILD_ROOT, ignore_errors=True)

    print("=" * 65)
    print("  🎉 Tüm Debian (.deb) paketleri başarıyla dist/ klasörüne derlendi!")
    print("=" * 65)


if __name__ == "__main__":
    build_all_deb()
