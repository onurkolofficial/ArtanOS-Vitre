#!/usr/bin/env python3
"""
LinOS Multi-Package Debian (.deb) Builder
Builds compliant .deb binaries for LinOS Desktop and all standalone modular applications.

Usage:
    python3 scripts/build_deb.py            # Build all packages into dist/
    python3 scripts/build_deb.py --only linos-terminal linos-files
    python3 scripts/build_deb.py --list     # List available packages
"""

import json
import os
import shutil
import sys
import tarfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_ROOT = PROJECT_ROOT / "build_deb_tmp"

with open(PROJECT_ROOT / "package.json", encoding="utf-8") as _f:
    VERSION = json.load(_f)["version"]
DEB_VERSION = f"{VERSION}-1"

APP_NAMES = [
    "terminal", "settings", "store", "files", "sysmon",
    "calculator", "text-editor", "web-browser", "driver-manager",
]

DESKTOP_DEPENDS = ", ".join(
    [
        "python3",
        *[f"linos-{app}" for app in APP_NAMES],
        "labwc | wayfire | sway",
        "pipewire", "wireplumber", "network-manager", "bluez",
        "upower", "brightnessctl", "fonts-inter | fonts-dejavu",
    ]
)


def _app_entry(name: str, section: str, summary: str, body: str):
    return {
        "name": f"linos-{name}",
        "section": section,
        "summary": summary,
        "body": body,
        "depends": "python3",
        "files": [
            (f"config/bin/linos-{name}", "usr/bin", True),
            (f"config/xdg/applications/linos-{name}.desktop", "usr/share/applications", False),
        ],
    }


PACKAGES = [
    {
        "name": "linos-desktop",
        "section": "x11",
        "summary": "LinOS Custom Desktop Environment (Core & Shell)",
        "body": "A modern, modular, and lightweight Wayland-based desktop environment for LinOS.",
        "depends": DESKTOP_DEPENDS,
        "files": [
            ("src", "usr/lib/linos", False),
            ("config", "usr/lib/linos", False),
            ("wallpapers", "usr/share/backgrounds/linos", False),
            ("config/xdg/linos-session.desktop", "usr/share/wayland-sessions", False),
            ("config/wayland/linos-session", "usr/bin", True),
        ],
    },
    _app_entry("terminal", "utils", "LinOS Modern Web Terminal",
               "Standalone, fast, and feature-rich terminal emulator for LinOS."),
    _app_entry("settings", "admin", "LinOS Control Center & Settings",
               "Standalone system settings and preference configuration center for LinOS."),
    _app_entry("store", "gnome", "LinOS Software Center",
               "Application discovery, package management, and software update manager for LinOS."),
    _app_entry("files", "utils", "LinOS File Manager",
               "Intuitive file manager with fast directory navigation and desktop integration."),
    _app_entry("sysmon", "admin", "LinOS System Resource Monitor",
               "Real-time CPU, RAM, NVMe storage, and process resource utilization monitor."),
    _app_entry("calculator", "utils", "LinOS Calculator",
               "Normal and advanced (scientific) calculator with a modern, theme-aware interface."),
    _app_entry("text-editor", "utils", "LinOS Text Editor",
               "Lightweight text and code editor with adjustable font, size, and line numbers."),
    _app_entry("web-browser", "web", "LinOS Web Browser",
               "Tabbed web browser with editable start-page shortcut grid, bookmarks, history, and download manager."),
    _app_entry("driver-manager", "admin", "LinOS Driver Manager",
               "Graphics driver management center for installing, removing and updating GPU drivers."),
]


def calculate_size_kb(directory: Path) -> int:
    total_bytes = 0
    for root, _, files in os.walk(directory):
        for f in files:
            total_bytes += (Path(root) / f).stat().st_size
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

    (build_dir / "debian-binary").write_text("2.0\n", encoding="utf-8")

    for part, source_dir in (("control", control_dir), ("data", data_dir)):
        with tarfile.open(build_dir / f"{part}.tar.gz", "w:gz") as tar:
            for item in sorted(source_dir.iterdir()):
                tar.add(item, arcname=item.name, filter=set_tar_permissions)

    # Write Debian .deb (standard ar archive) in pure Python.
    # This avoids binutils 'ar' temporary file / locking permission errors on WSL DrvFs /mnt/c/ mounts.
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


def build_package(pkg: dict, version: str = DEB_VERSION):
    pkg_name = pkg["name"]
    pkg_build_dir = BUILD_ROOT / pkg_name
    if pkg_build_dir.exists():
        shutil.rmtree(pkg_build_dir)

    data_dir = pkg_build_dir / "data"
    control_dir = pkg_build_dir / "control"
    data_dir.mkdir(parents=True, exist_ok=True)
    control_dir.mkdir(parents=True, exist_ok=True)

    for src_rel, dest_rel, is_exec in pkg["files"]:
        src_path = PROJECT_ROOT / src_rel
        dest_dir = data_dir / dest_rel.lstrip("/")
        dest_dir.mkdir(parents=True, exist_ok=True)

        if src_path.is_file():
            target_file = dest_dir / src_path.name
            shutil.copy2(src_path, target_file)
            if is_exec:
                os.chmod(target_file, 0o755)
        elif src_path.is_dir():
            shutil.copytree(src_path, dest_dir / src_path.name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            raise FileNotFoundError(f"[{pkg_name}] Kaynak bulunamadı: {src_rel}")

    installed_size = calculate_size_kb(data_dir)

    control_content = f"""Package: {pkg_name}
Version: {version}
Section: {pkg['section']}
Priority: optional
Architecture: all
Depends: {pkg['depends']}
Installed-Size: {installed_size}
Maintainer: LinOS Core Team <dev@linos.org>
Homepage: https://github.com/linos-project
Description: {pkg['summary']}
 {pkg['body']}
"""
    (control_dir / "control").write_text(control_content, encoding="utf-8")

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
    print(f"  • [OK] {pkg_name:<22} -> {deb_filename} ({size_kb:.1f} KB)")
    return deb_path


def build_all_deb(only: list = None):
    selected = PACKAGES if not only else [p for p in PACKAGES if p["name"] in only]
    unknown = set(only or []) - {p["name"] for p in PACKAGES}
    if unknown:
        raise ValueError(f"Bilinmeyen paket(ler): {', '.join(sorted(unknown))}")

    print("=" * 65)
    print(f"  LinOS Çoklu Debian (.deb) Paket Derleyici v{VERSION}")
    print("=" * 65)

    if BUILD_ROOT.exists():
        shutil.rmtree(BUILD_ROOT)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_ROOT.mkdir(parents=True, exist_ok=True)

    try:
        for pkg in selected:
            build_package(pkg)
    finally:
        shutil.rmtree(BUILD_ROOT, ignore_errors=True)

    print("=" * 65)
    print(f"  {len(selected)} Debian (.deb) paketi başarıyla dist/ klasörüne derlendi!")
    print("=" * 65)


def main(argv):
    if "--list" in argv:
        for pkg in PACKAGES:
            print(pkg["name"])
        return 0
    only = None
    if "--only" in argv:
        only = argv[argv.index("--only") + 1:]
    build_all_deb(only=only)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
