#!/usr/bin/env python3
"""
Artan OS Debian Multi-Package (.deb) Generator
Cross-platform builder for generating compliant Debian (.deb) packages
using pure Python ar/tar/gzip implementation.

Outputs packages to the dist/ directory.
"""

import os
import sys
import shutil
import tarfile
from pathlib import Path

# Force UTF-8 on Windows CLI
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
BUILD_ROOT = PROJECT_ROOT / "build" / "deb"
DIST_DIR = PROJECT_ROOT / "dist"

VERSION = "1.0.0.202612"
DEB_VERSION = f"{VERSION}-1"

DESKTOP_DEPENDS = ", ".join(
    [
        "python3",
        "qt6-wayland",
        "qt6-qpa-plugins",
        "python3-pyside6.qtcore",
        "python3-pyside6.qtgui",
        "python3-pyside6.qtwidgets",
        "python3-pyside6.qtsvg",
        "python3-pyside6.qtopengl",
        "python3-pyside6.qtmultimedia",
        "python3-dbus",
        "python3-gi",
        "libnotify-bin",
        "python3-psutil",
        "jq",
        "arvit",
        "swaybg | wbg",
        "pipewire",
        "wireplumber",
        "network-manager",
        "bluez",
        "upower",
        "brightnessctl",
        "fonts-inter | fonts-dejavu",
        "fonts-nanum | fonts-noto-cjk",
        "fonts-thai-tlwg | fonts-noto-core",
        "fonts-deva | fonts-indic | fonts-noto-core",
        "adwaita-icon-theme | papirus-icon-theme",
        "vitre-locales",
    ]
)


PACKAGES = [
    {
        "name": "arvit",
        "section": "x11",
        "arch": "amd64",
        "summary": "Arvit - Lightweight wlroots-based Wayland Compositor",
        "body": "Minimal, high-performance wlroots-based Wayland compositor and display server "
                "designed for the Vitre desktop environment and standalone Wayland sessions.",
        "depends": "libwlroots-0.18 | libwlroots, libwayland-server0, libwayland-client0, libxkbcommon0, libpixman-1-0, libseat1, libgles2, libegl1",
        "files": [
            ("arvit/arvit.desktop", "usr/share/wayland-sessions", False),
            ("arvit/build/arvit", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-locales",
        "section": "localization",
        "summary": "Vitre Desktop Environment - Localization and Translation Catalogs",
        "body": "Internationalization and localization package for Artan OS Vitre desktop. "
                "Provides GNU gettext binary catalogs, Debian system locale integration, "
                "and Python localization runtime for all native Artan applications.",
        "depends": "python3",
        "files": [
            ("src/vitre_locales", "usr/lib/artan/src", False),
            ("usr/share/locale", "usr/share", False),
            ("po", "usr/share/vitre", False),
        ],
    },
    {
        "name": "vitre-desktop",
        "section": "x11",
        "summary": "Artan OS Native Desktop Environment (PySide6 Shell)",
        "body": "A modern, modular, and lightweight Wayland-based desktop environment "
                "with a native PySide6 shell for the Debian-based Artan OS distribution.",
        "depends": DESKTOP_DEPENDS,
        "replaces": "linos-desktop, linos-shell, linos-settings",
        "conflicts": "linos-desktop, linos-shell, linos-settings",
        "files": [
            ("src", "usr/lib/artan", False),
            ("config", "usr/lib/artan", False),
            ("wallpapers", "usr/share/backgrounds/artan", False),
            ("config/xdg/vitre-session.desktop", "usr/share/wayland-sessions", False),
            ("config/xdg/vitre-settings.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-terminal.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-files.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-store.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-sysman.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-diskman.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-screcorder.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-drivers.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-photos.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-videos.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-notepad.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-mail.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-calculator.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-archive.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-clock.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-camera.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-debinstaller.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-quickstart.desktop", "usr/share/applications", False),
            ("config/xdg/vitre-installer.desktop", "usr/share/applications", False),
            ("config/xdg/xdg-desktop-portal", "usr/share/xdg-desktop-portal", False),
            ("config/xdg/autostart/vitre-mail.desktop", "etc/xdg/autostart", False),
            ("config/wayland/vitre-session", "usr/bin", True),
            ("config/bin/vitre-settings", "usr/bin", True),
            ("config/bin/vitre-terminal", "usr/bin", True),
            ("config/bin/vitre-files", "usr/bin", True),
            ("config/bin/vitre-store", "usr/bin", True),
            ("config/bin/vitre-sysman", "usr/bin", True),
            ("config/bin/vitre-diskman", "usr/bin", True),
            ("config/bin/vitre-screcorder", "usr/bin", True),
            ("config/bin/vitre-drivers", "usr/bin", True),
            ("config/bin/vitre-photos", "usr/bin", True),
            ("config/bin/vitre-videos", "usr/bin", True),
            ("config/bin/vitre-notepad", "usr/bin", True),
            ("config/bin/vitre-mail", "usr/bin", True),
            ("config/bin/vitre-calculator", "usr/bin", True),
            ("config/bin/vitre-archive", "usr/bin", True),
            ("config/bin/vitre-clock", "usr/bin", True),
            ("config/bin/vitre-camera", "usr/bin", True),
            ("config/bin/vitre-debinstaller", "usr/bin", True),
            ("config/bin/vitre-quickstart", "usr/bin", True),
            ("config/bin/vitre-installer", "usr/bin", True),
            ("config/bin/artan-snapshot", "usr/bin", True),
            ("config/bin/artanfetch", "usr/bin", True),
            ("config/bin/neofetch", "usr/bin", True),
            ("config/grub/themes/artan", "usr/share/grub/themes/artan", False),
            ("config/grub/themes/artan", "boot/grub/themes/artan", False),
            ("config/grub/artan-theme.cfg", "etc/default/grub.d", False),
            ("config/grub/grub.d/10_artan_linux", "etc/grub.d", True),
            ("config/system/os-release", "usr/lib", False),
            ("config/system/lsb-release", "etc", False),
            ("config/system/issue", "etc", False),
            ("config/system/issue.net", "etc", False),
            ("config/wayland/autostart", "usr/lib/artan/config/wayland", True),
            ("config/cursors", "usr/share/icons", False),
        ],
    },
    {
        "name": "vitre-settings",
        "section": "utils",
        "summary": "Vitre Settings - Native Control Center Application",
        "body": "Comprehensive native PySide6 system control center for Artan OS. "
                "Provides hardware configuration, network, audio, multi-monitor display, "
                "theming, keyboard layouts, power profiles, and system preferences.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, python3-psutil, vitre-desktop",
        "replaces": "linos-settings",
        "conflicts": "linos-settings",
        "files": [
            ("src/vitre_settings", "usr/lib/artan/src", False),
            ("config/xdg/vitre-settings.desktop", "usr/share/applications", False),
            ("config/bin/vitre-settings", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-terminal",
        "section": "utils",
        "summary": "Vitre Terminal - Native Terminal Emulator",
        "body": "Modern, fast, tabbed PySide6 terminal emulator for Artan OS. "
                "Provides tabs, split panes, ANSI TrueColor palettes, customizable font sizes, "
                "acrylic frosted glass themes, search, and integrated shortcuts.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_terminal", "usr/lib/artan/src", False),
            ("config/xdg/vitre-terminal.desktop", "usr/share/applications", False),
            ("config/bin/vitre-terminal", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-files",
        "section": "utils",
        "summary": "Vitre Files - Native Desktop File Manager",
        "body": "Modern, fast, and feature-rich PySide6 file manager for Artan OS. "
                "Provides places sidebar, breadcrumbs navigation, grid and list views, "
                "acrylic frosted glass styling, search filtering, and comprehensive file operations.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_files", "usr/lib/artan/src", False),
            ("config/xdg/vitre-files.desktop", "usr/share/applications", False),
            ("config/bin/vitre-files", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-store",
        "section": "utils",
        "summary": "Vitre Store - Native Application Store & Software Center",
        "body": "Modern, fast, and curated software center and application store for Artan OS. "
                "Provides discover showcase, category explorer, app reviews, screenshot previews, "
                "and seamless background package installation and updates.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_store", "usr/lib/artan/src", False),
            ("config/xdg/vitre-store.desktop", "usr/share/applications", False),
            ("config/bin/vitre-store", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-sysman",
        "section": "utils",
        "summary": "Vitre System Manager - Native Task & Resource Monitor",
        "body": "Modern, fast, and feature-rich PySide6 system manager for Artan OS. "
                "Provides live CPU/RAM dashboards, application and process tables, "
                "system services control, and startup (autostart) management.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_sysman", "usr/lib/artan/src", False),
            ("config/xdg/vitre-sysman.desktop", "usr/share/applications", False),
            ("config/bin/vitre-sysman", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-diskman",
        "section": "utils",
        "summary": "Vitre Disk Manager - Advanced Partition & Storage Manager",
        "body": "Modern, fast, and feature-rich PySide6 disk management utility for Artan OS. "
                "Provides partition creation, deletion, formatting (ext4, NTFS, FAT32, Btrfs), "
                "resizing, mount/unmount controls, and bootable USB flashing.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_diskman", "usr/lib/artan/src", False),
            ("config/xdg/vitre-diskman.desktop", "usr/share/applications", False),
            ("config/bin/vitre-diskman", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-screcorder",
        "section": "utils",
        "summary": "Vitre Screen Recorder - Native Recording & Screenshot Tool",
        "body": "Modern, fast, and feature-rich PySide6 screen video recorder and screenshot tool "
                "for Artan OS. Provides full-screen and area capture, fixed top HUD control bar, "
                "dimming overlay, and integration with system shortcut keys.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_screcorder", "usr/lib/artan/src", False),
            ("config/xdg/vitre-screcorder.desktop", "usr/share/applications", False),
            ("config/bin/vitre-screcorder", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-drivers",
        "section": "utils",
        "summary": "Vitre Drivers - Native Driver Manager & GPU Control Center",
        "body": "Modern PySide6 driver manager for Artan OS. Provides hardware driver "
                "installation, removal and update (APT/pkexec), categorized device views "
                "(graphics, network, audio), live GPU metrics (NVIDIA/Intel/AMD), "
                "system tray vendor logo, and dedicated GPU settings window.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_drivers", "usr/lib/artan/src", False),
            ("config/xdg/vitre-drivers.desktop", "usr/share/applications", False),
            ("config/bin/vitre-drivers", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-photos",
        "section": "graphics",
        "summary": "Vitre Photos - Native Photo Viewer & Image Editor",
        "body": "Modern, fast, and feature-rich PySide6 photo viewer and image editor "
                "for Artan OS. Provides image viewing with smooth sub-pixel zoom, "
                "filmstrip thumbnail browsing, slideshow, EXIF inspection, cropping, "
                "color adjustments, creative filters, markups, and format conversion.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtsvg, vitre-desktop",
        "files": [
            ("src/vitre_photos", "usr/lib/artan/src", False),
            ("config/xdg/vitre-photos.desktop", "usr/share/applications", False),
            ("config/bin/vitre-photos", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-videos",
        "section": "video",
        "summary": "Vitre Videos - Native Media Player & Video Library",
        "body": "Modern, fast, and feature-rich PySide6 video player and media library "
                "for Artan OS. Provides hardware-accelerated video playback, "
                "playlist navigation, speed control, audio/subtitle track selection, "
                "aspect ratio controls, snapshots, and recent videos management.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtmultimedia, python3-pyside6.qtmultimediawidgets, vitre-desktop",
        "files": [
            ("src/vitre_videos", "usr/lib/artan/src", False),
            ("config/xdg/vitre-videos.desktop", "usr/share/applications", False),
            ("config/bin/vitre-videos", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-notepad",
        "section": "editors",
        "summary": "Vitre Notepad - Native Text Editor & Markdown Viewer",
        "body": "Modern, fast, and feature-rich PySide6 text editor and Markdown viewer "
                "for Artan OS. Provides rich typography controls (bold, italic, underline, "
                "font sizes, font families), real-time Markdown live preview, find and replace, "
                "document statistics, word wrap, and clean export capabilities.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, vitre-desktop",
        "files": [
            ("src/vitre_notepad", "usr/lib/artan/src", False),
            ("config/xdg/vitre-notepad.desktop", "usr/share/applications", False),
            ("config/bin/vitre-notepad", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-mail",
        "section": "mail",
        "summary": "Vitre Mail - Native Email Client for Artan OS",
        "body": "Modern, fast, and feature-rich email client for Artan OS. "
                "Supports Outlook, Gmail, Hotmail, Corporate/Work (Exchange/IMAP), "
                "University/School (.edu), and custom IMAP/SMTP accounts in a compact 3-pane layout.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, vitre-desktop",
        "files": [
            ("src/vitre_mail", "usr/lib/artan/src", False),
            ("config/xdg/vitre-mail.desktop", "usr/share/applications", False),
            ("config/xdg/autostart/vitre-mail.desktop", "etc/xdg/autostart", False),
            ("config/bin/vitre-mail", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-calculator",
        "section": "math",
        "summary": "Vitre Calculator - Native Standard & Scientific Calculator",
        "body": "Modern, fast, and feature-rich PySide6 calculator for Artan OS. "
                "Provides Standard (normal) and Scientific (advanced) calculation modes, "
                "memory operations, calculation history tape with instant recall, trigonometry, "
                "logarithms, roots, powers, factorials, and frosted acrylic glass styling.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, vitre-desktop",
        "files": [
            ("src/vitre_calculator", "usr/lib/artan/src", False),
            ("config/xdg/vitre-calculator.desktop", "usr/share/applications", False),
            ("config/bin/vitre-calculator", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-archive",
        "section": "utils",
        "summary": "Vitre Archive Manager - Native ZIP, RAR, TAR, 7Z & ISO Manager",
        "body": "Modern, fast, and feature-rich PySide6 archive manager for Artan OS. "
                "Opens, creates and extracts ZIP, TAR, TAR.GZ, 7Z, RAR (extract) and ISO images "
                "with 7Zip/WinRAR-compatible output, file-manager and desktop context-menu "
                "integration, password support, and frosted acrylic glass styling.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, vitre-desktop",
        "files": [
            ("src/vitre_archive", "usr/lib/artan/src", False),
            ("config/xdg/vitre-archive.desktop", "usr/share/applications", False),
            ("config/bin/vitre-archive", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-clock",
        "section": "utils",
        "summary": "Vitre Clock - Native World Clock, Alarm, Stopwatch & Timer Suite",
        "body": "Modern, fast, and feature-rich PySide6 clock suite for Artan OS. "
                "Provides world clock with interactive timezone search, multiple alarms "
                "with snooze and custom sounds, precision stopwatch with lap records, "
                "and versatile countdown timer with frosted acrylic glass styling.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, vitre-desktop",
        "files": [
            ("src/vitre_clock", "usr/lib/artan/src", False),
            ("config/xdg/vitre-clock.desktop", "usr/share/applications", False),
            ("config/bin/vitre-clock", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-camera",
        "section": "video",
        "summary": "Vitre Camera - Native Camera & Video Recording Suite",
        "body": "Modern, fast, and feature-rich PySide6 camera suite for Artan OS. "
                "Provides live viewfinder, photo capture with countdown timer and composition grid, "
                "video recording with elapsed timer, camera device switching, resolution selection, "
                "and frosted acrylic glass styling.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, python3-pyside6.qtmultimedia, python3-pyside6.qtmultimediawidgets, vitre-desktop",
        "files": [
            ("src/vitre_camera", "usr/lib/artan/src", False),
            ("config/xdg/vitre-camera.desktop", "usr/share/applications", False),
            ("config/bin/vitre-camera", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-debinstaller",
        "section": "utils",
        "summary": "Vitre Package Installer - Native Debian Package (.deb) Installer",
        "body": "Modern, fast, and feature-rich PySide6 package installer for Artan OS. "
                "Provides drag-and-drop package installation, package inspection (control metadata, "
                "dependencies, file listings), package version comparison, and native dpkg/pkexec integration.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, vitre-desktop",
        "files": [
            ("src/vitre_debinstaller", "usr/lib/artan/src", False),
            ("config/xdg/vitre-debinstaller.desktop", "usr/share/applications", False),
            ("config/bin/vitre-debinstaller", "usr/bin", True),
        ],
    },
    {
        "name": "vitre-quickstart",
        "section": "utils",
        "summary": "Vitre Quickstart - Artan OS System Guide, Interactive Tour & Help Center",
        "body": "Modern, fast, and feature-rich system guide and interactive help center for Artan OS. "
                "Provides desktop onboarding tour, 16 native apps showcase with direct launcher, "
                "keyboard shortcuts cheat sheet, customization tips, FAQs, and live system diagnostics.",
        "depends": "python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, vitre-desktop",
        "files": [
            ("src/vitre_quickstart", "usr/lib/artan/src", False),
            ("config/xdg/vitre-quickstart.desktop", "usr/share/applications", False),
            ("config/bin/vitre-quickstart", "usr/bin", True),
        ],
    },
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
    tarinfo.pax_headers = {}  # Clear PAX extended headers to prevent tar header 120 warning
    if tarinfo.isdir():
        tarinfo.mode = 0o755
    elif (
        tarinfo.name.endswith("postinst")
        or "/bin/" in tarinfo.name
        or tarinfo.name.startswith("usr/bin/")
        or tarinfo.name.startswith("./usr/bin/")
        or tarinfo.name.endswith(".sh")
    ):
        tarinfo.mode = 0o755
    else:
        tarinfo.mode = 0o644
    return tarinfo


CRLF_EXTENSIONS = {".py", ".sh", ".desktop", ".json", ".css", ".js", ".md", ".txt", ".conf"}
CRLF_NAMES = {
    "control", "postinst", "vitre-settings", "vitre-terminal",
    "vitre-session", "autostart", "artanfetch", "neofetch",
    "vitre-files", "vitre-store", "vitre-sysman", "vitre-diskman", "vitre-drivers", "vitre-screcorder", "vitre-photos", "vitre-videos",
    "vitre-notepad", "vitre-mail", "vitre-calculator", "vitre-archive", "vitre-clock", "vitre-camera", "vitre-debinstaller", "vitre-quickstart"
}


def normalize_file_crlf(file_path: Path):
    """Ensure all scripts and config files use Unix LF line endings without reading non-text files."""
    try:
        if file_path.suffix.lower() in CRLF_EXTENSIONS or file_path.name.lower() in CRLF_NAMES:
            content = file_path.read_bytes()
            if b"\r\n" in content:
                file_path.write_bytes(content.replace(b"\r\n", b"\n"))
    except Exception:
        pass


def package_deb(build_dir: Path, output_deb_path: Path):
    """Creates a standard compliant Debian .deb archive in pure Python."""
    control_dir = build_dir / "control"
    data_dir = build_dir / "data"

    # Debian binary format version MUST be strictly 2.0 with a single Unix LF newline (no CRLF).
    (build_dir / "debian-binary").write_bytes(b"2.0\n")

    # Build control.tar.gz and data.tar.gz in strict GNU tar format with balanced compression
    for part, source_dir in (("control", control_dir), ("data", data_dir)):
        tar_path = build_dir / f"{part}.tar.gz"
        with tarfile.open(tar_path, "w:gz", compresslevel=6, format=tarfile.GNU_FORMAT) as tar:
            for item in sorted(source_dir.iterdir()):
                tar.add(item, arcname=item.name, filter=set_tar_permissions)

    # Write Debian .deb (standard ar archive)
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
            # ar header format: filename(16), mtime(12), uid(6), gid(6), mode(8), size(10), trailer(2)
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
            normalize_file_crlf(target_file)
            if is_exec:
                os.chmod(target_file, 0o755)
        elif src_path.is_dir():
            target = dest_dir / src_path.name
            ignore_fn = shutil.ignore_patterns("__pycache__", "*.pyc")
            for root, dirs, files in os.walk(src_path):
                dirs[:] = [d for d in dirs if d != "__pycache__"]
                rel = Path(root).relative_to(src_path)
                dst = target / rel
                dst.mkdir(parents=True, exist_ok=True)
                ignored = ignore_fn(root, files)
                for f in files:
                    if f not in ignored:
                        src_file = Path(root) / f
                        dst_file = dst / f
                        try:
                            shutil.copy2(src_file, dst_file)
                        except shutil.SameFileError:
                            pass
                        normalize_file_crlf(dst_file)
        else:
            raise FileNotFoundError(f"[{pkg_name}] Kaynak bulunamadı: {src_rel}")

    # Ensure Debian copyright file exists in /usr/share/doc/<pkg_name>/copyright
    doc_dir = data_dir / "usr" / "share" / "doc" / pkg_name
    doc_dir.mkdir(parents=True, exist_ok=True)
    debian_copyright = PROJECT_ROOT / "debian" / "copyright"
    if debian_copyright.exists():
        shutil.copy2(debian_copyright, doc_dir / "copyright")
        normalize_file_crlf(doc_dir / "copyright")

    installed_size = calculate_size_kb(data_dir)

    extra_fields = ""
    if pkg.get("replaces"):
        extra_fields += f"Replaces: {pkg['replaces']}\n"
    if pkg.get("conflicts"):
        extra_fields += f"Conflicts: {pkg['conflicts']}\n"
    control_content = f"""Package: {pkg_name}
Version: {version}
Section: {pkg['section']}
Priority: optional
Architecture: {pkg.get('arch', 'all')}
Depends: {pkg['depends']}
{extra_fields}Installed-Size: {installed_size}
Maintainer: Artan OS Core Team <dev@artanlinux.org>
Homepage: https://github.com/onurkolofficial/ArtanOS-Vitre
Description: {pkg['summary']}
 {pkg['body']}
""".replace("\r\n", "\n")
    (control_dir / "control").write_bytes(control_content.encode("utf-8"))

    postinst_content = f"""#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    rm -f /usr/share/applications/linos-*.desktop /usr/local/share/applications/linos-*.desktop /etc/xdg/autostart/linos-*.desktop 2>/dev/null || true
    rm -f /usr/bin/linos-* /usr/local/bin/linos-* 2>/dev/null || true
    echo "[Artan OS] {pkg_name} successfully configured."
fi
exit 0
""".replace("\r\n", "\n")
    postinst = control_dir / "postinst"
    postinst.write_bytes(postinst_content.encode("utf-8"))
    os.chmod(postinst, 0o755)

    deb_filename = f"{pkg_name}_{version}_{pkg.get('arch', 'all')}.deb"
    deb_path = DIST_DIR / deb_filename
    package_deb(pkg_build_dir, deb_path)
    size_kb = deb_path.stat().st_size / 1024
    print(f"  • [OK] {pkg_name:<22} -> {deb_filename} ({size_kb:.1f} KB)")
    return deb_path


def build_all_deb(only: list = None, parallel: bool = True, force_locales: bool = False):
    selected = PACKAGES if not only else [p for p in PACKAGES if p["name"] in only]
    unknown = set(only or []) - {p["name"] for p in PACKAGES}
    if unknown:
        raise ValueError(f"Bilinmeyen paket(ler): {', '.join(sorted(unknown))}")

    print("=" * 65)
    print(f"  Artan OS Çoklu Debian (.deb) Paket Derleyici v{VERSION}")
    print("=" * 65)

    if BUILD_ROOT.exists():
        shutil.rmtree(BUILD_ROOT)
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    if not os.access(DIST_DIR, os.W_OK):
        try:
            os.chmod(DIST_DIR, 0o777)
        except Exception:
            pass
        if not os.access(DIST_DIR, os.W_OK):
            raise PermissionError(
                f"'{DIST_DIR}' klasörüne yazma izni yok. Daha önce 'sudo' veya 'root' ile derleme yapılmış olabilir.\n"
                f"Lütfen şu komutu çalıştırarak klasör sahibini düzeltin:\n"
                f"  sudo chown -R $USER:$USER dist build"
            )

    locale_dir = PROJECT_ROOT / "usr" / "share" / "locale"
    locales_exist = locale_dir.exists() and any(locale_dir.iterdir())
    if force_locales or not locales_exist:
        try:
            from scripts.compile_locales import main as compile_locales_main
            print("[I18N] Locales (.po -> .mo) derleniyor...")
            compile_locales_main()
        except Exception as e:
            print(f"[I18N WARN] Locales derleme atlandı: {e}")
    else:
        print("[I18N] Güncel dil katalogları mevcut, derleme atlandı.")

    built = []
    if parallel and len(selected) > 1:
        import concurrent.futures
        max_workers = min(len(selected), os.cpu_count() or 4)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(build_package, pkg, DEB_VERSION) for pkg in selected]
            for future in concurrent.futures.as_completed(futures):
                built.append(future.result())
    else:
        for pkg in selected:
            built.append(build_package(pkg, DEB_VERSION))

    print("=" * 65)
    print(f"  {len(built)} Debian (.deb) paketi başarıyla dist/ klasörüne derlendi!")
    print("=" * 65)
    return built


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Artan OS Debian (.deb) Paket Derleyici")
    parser.add_argument("--only", nargs="+", help="Sadece belirtilen paketleri derle")
    parser.add_argument("--no-parallel", action="store_true", help="Tek iş parçacığında sıralı derle")
    parser.add_argument("--force-locales", action="store_true", help="Dil dosyalarını zorla yeniden derle")
    args = parser.parse_args()
    build_all_deb(args.only, parallel=not args.no_parallel, force_locales=args.force_locales)
