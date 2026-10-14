# 🔨 Artan Linux & Vitre DE Build & Packaging Guide

This guide describes how to run Vitre DE in development preview mode, build modular Debian (`.deb`) packages, generate GRUB/Plymouth boot themes, and produce bootable Live ISO images.

[🇹🇷 Türkçe sürüm](BUILD.tr.md)

---

## Table of Contents

- [1. System Requirements](#1-system-requirements)
- [2. Development & Preview Mode](#2-development--preview-mode)
- [3. Building Debian (.deb) Packages](#3-building-debian-deb-packages)
- [4. Generating Boot Themes & Assets](#4-generating-boot-themes--assets)
- [5. Building Bootable Live ISO Images](#5-building-bootable-live-iso-images)
- [6. Testing with QEMU](#6-testing-with-qemu)
- [7. Makefile Task Reference](#7-makefile-task-reference)

---

## 1. System Requirements

### Development & Preview

| Component | Minimum Version | Note |
| :--- | :--- | :--- |
| **Python** | 3.10+ | Required for all shell components and services |
| **PySide6** | 6.4+ (Qt6) | Native graphical widget toolkit |
| **OS** | Linux, Windows, macOS | Shell and apps run cross-platform in development |

### Debian Packaging (`.deb`)

| Component | Minimum Version | Note |
| :--- | :--- | :--- |
| **Python** | 3.10+ | Used by `scripts/build_deb.py` |
| **`ar` / `tar`** | Standard | Built-in Python fallback is used if `ar` is unavailable on Windows |

### Bootable Live ISO Generation

| Component | Package / Tool | Note |
| :--- | :--- | :--- |
| **Debian / Ubuntu Host** | Debian 12 (Bookworm) / Ubuntu 22.04+ | Root / `sudo` privileges required |
| **`live-build`** | `sudo apt install live-build` | Live ISO construction framework |
| **`debootstrap`** | `sudo apt install debootstrap` | Debian bootstrap package fetcher |
| **`xorriso`** | `sudo apt install xorriso` | ISO9660 filesystem image generator |
| **`squashfs-tools`** | `sudo apt install squashfs-tools` | Rootfs compressor |

---

## 2. Development & Preview Mode

You can launch the complete Vitre Desktop Environment shell, or start any of its applications on its own directly from the repository.

### Running Vitre Desktop Shell

```bash
# Start full desktop environment preview
make preview
# or run directly:
python3 src/vitre_shell/main.py
```

### Running Applications

Every Vitre application is an independent **top-level Wayland client process**. The shell launches them this way too — `toplevel_apps.launch()` spawns `src/<module>/main.py` with `subprocess.Popen` and drives the resulting windows over the Arvit control socket. Running one by hand uses the exact same entry point:

```bash
# Core Applications:
python3 src/vitre_settings/main.py     # Vitre Settings Control Center
python3 src/vitre_terminal/main.py     # Vitre Terminal
python3 src/vitre_files/main.py        # Vitre Files File Manager
python3 src/vitre_store/main.py        # Vitre Software Store
python3 src/vitre_sysman/main.py       # Vitre System Manager

# Utilities & Tools:
python3 src/vitre_archive/main.py      # Vitre Archive Manager (ZIP, TAR, 7Z, RAR, ISO)
python3 src/vitre_quickstart/main.py   # Vitre Quick Start & System Guide
python3 src/vitre_debinstaller/main.py # Vitre Package Installer (.deb)
python3 src/vitre_calculator/main.py   # Vitre Calculator (Standard & Scientific)
python3 src/vitre_clock/main.py        # Vitre Clock Suite (World, Alarm, Stopwatch, Timer)

# Media & Productivity:
python3 src/vitre_camera/main.py       # Vitre Camera & Video Recording
python3 src/vitre_mail/main.py         # Vitre Mail Client (Outlook, Gmail, IMAP/SMTP)
python3 src/vitre_notepad/main.py      # Vitre Notepad & Markdown Editor
python3 src/vitre_photos/main.py       # Vitre Photos Viewer & Editor
python3 src/vitre_videos/main.py       # Vitre Videos Media Player

# Hardware & System Administration:
python3 src/vitre_drivers/main.py      # Vitre Drivers Manager & GPU Control Center
python3 src/vitre_screcorder/main.py   # Vitre Screen Recorder & Screenshot HUD
python3 src/vitre_diskman/main.py      # Vitre Disk Manager & Partition Tool
```

---

## 3. Building Debian (.deb) Packages

Artan Linux uses a 21-package modular architecture managed by `scripts/build_deb.py`.

### Build Commands

```bash
# Build all 21 modular packages into dist/:
make deb
# or:
python3 scripts/build_deb.py

# Build specific packages only:
python3 scripts/build_deb.py --only vitre-terminal vitre-files vitre-archive
```

### Output Package Artifacts

All built `.deb` packages are placed in the `dist/` directory:

| Package | Filename | Contents |
| :--- | :--- | :--- |
| **`arvit`** | `dist/arvit_1.0.0.202610-1_amd64.deb` | Arvit Wayland Compositor & display server binary |
| **`vitre-locales`** | `dist/vitre-locales_1.0.0.202610-1_all.deb` | 36-language localization catalogs (gettext `.mo`, system locales) |
| **`vitre-desktop`** | `dist/vitre-desktop_1.0.0.202610-1_all.deb` | Shell, in-shell window manager, greeter, lock screen, services, all `.desktop` entries, launcher wrappers, icons, wallpapers |
| **`vitre-settings`** | `dist/vitre-settings_1.0.0.202610-1_all.deb` | System Settings Control Center, 11 category views, desktop launcher |
| **`vitre-terminal`** | `dist/vitre-terminal_1.0.0.202610-1_all.deb` | Tabbed terminal emulator, VT100 parser, themes |
| **`vitre-files`** | `dist/vitre-files_1.0.0.202610-1_all.deb` | Native file manager, Places sidebar, breadcrumb bar |
| **`vitre-store`** | `dist/vitre-store_1.0.0.202610-1_all.deb` | Software Store, category catalogs, APT background manager |
| **`vitre-sysman`** | `dist/vitre-sysman_1.0.0.202610-1_all.deb` | System Manager, live CPU/RAM dashboards, process & service control |
| **`vitre-archive`** | `dist/vitre-archive_1.0.0.202610-1_all.deb` | Archive Manager (ZIP, TAR, 7Z, RAR extract, ISO), AES encryption |
| **`vitre-quickstart`** | `dist/vitre-quickstart_1.0.0.202610-1_all.deb` | System Guide, onboarding tour, 16 native apps launcher, help center |
| **`vitre-debinstaller`** | `dist/vitre-debinstaller_1.0.0.202610-1_all.deb` | Debian package (.deb) installer, metadata inspect, dependency check |
| **`vitre-camera`** | `dist/vitre-camera_1.0.0.202610-1_all.deb` | Camera suite, live viewfinder, photo capture, video recording |
| **`vitre-clock`** | `dist/vitre-clock_1.0.0.202610-1_all.deb` | World Clock, multiple alarms, precision stopwatch, countdown timer |
| **`vitre-calculator`** | `dist/vitre-calculator_1.0.0.202610-1_all.deb` | Standard & Scientific calculation modes, history tape, memory registers |
| **`vitre-mail`** | `dist/vitre-mail_1.0.0.202610-1_all.deb` | Email client (Outlook, Gmail, Exchange/IMAP, .edu, custom SMTP) |
| **`vitre-notepad`** | `dist/vitre-notepad_1.0.0.202610-1_all.deb` | Rich text editor, real-time Markdown live preview, word statistics |
| **`vitre-photos`** | `dist/vitre-photos_1.0.0.202610-1_all.deb` | Photo viewer, sub-pixel zoom, filmstrip, slideshow, EXIF, filters |
| **`vitre-videos`** | `dist/vitre-videos_1.0.0.202610-1_all.deb` | Video player, hardware-accelerated playback, subtitles, playlists |
| **`vitre-drivers`** | `dist/vitre-drivers_1.0.0.202610-1_all.deb` | Driver manager, live GPU telemetry, NVIDIA/AMD/Intel settings |
| **`vitre-screcorder`** | `dist/vitre-screcorder_1.0.0.202610-1_all.deb` | Screen video recording & screenshot HUD tool, area capture |
| **`vitre-diskman`** | `dist/vitre-diskman_1.0.0.202610-1_all.deb` | Disk partition & storage manager, formatting, bootable USB flasher |

### Installing Built Packages on Debian

```bash
sudo dpkg -i dist/*.deb
sudo apt-get install -f # Resolve any missing system runtime dependencies
```

---

## 4. Generating Boot Themes & Assets

Artan Linux includes automated asset generators that produce pixel-crisp vector graphics for GRUB2 and Plymouth:

### Generate Unified GRUB2 Theme & Bootloaders

```bash
python3 scripts/generate_grub_theme.py
```
This script:
1. Renders 9-slice acrylic glass card slices (`select_*.png`, `box_*.png`)
2. Generates circular vector boot icons in `config/grub/themes/artan/icons/`
3. Copies `unicode.pf2` to `config/bootloaders/grub-efi/` and `config/bootloaders/grub-pc/`
4. Writes `/etc/os-release`, `/etc/lsb-release`, `/etc/issue`, and `/etc/hostname` system identification files

### Generate Plymouth Boot Splash Animation

```bash
python3 scripts/generate_boot_splash.py
```
This script:
1. Renders the centered glowing cyan diamond logo (`logo.png`)
2. Generates 36 rotation frames (`spinner-00.png` .. `spinner-35.png`)
3. Generates progress box, progress bar, password bullet, and lock icons
4. Generates `artan.plymouth`, `artan.script`, and `plymouthd.conf` with `ShowDelay=0`

---

## 5. Building Bootable Live ISO Images

The `build-iso/` directory provides a `live-build` environment that creates a bootable hybrid ISO (`Artan-1.0.0.202610-multilang-amd64.iso`).

### Build Steps (Root Required)

```bash
# 1. Navigate to ISO build directory
cd build-iso

# 2. Execute build script
sudo ./build.sh

# Or from project root:
make iso
```

### Build Workflow Summary

1. `live-build` bootstraps a Debian 13 Trixie base system (`debootstrap`).
2. Installs core packages listed in `build-iso/package-list.chroot` (Python 3, PySide6, PipeWire, NetworkManager, Arvit). Recommended packages are disabled (`--apt-recommends false`) to keep the image lean.
3. Copies the `src/` tree into the chroot at `/usr/lib/artan/src`, so the session runs directly from source (`/usr/bin/vitre-*` launchers resolve to `python3 /usr/lib/artan/src/<app>/main.py`). Pre-built `.deb` packages are an alternative deployment path — see §3 — but are not installed by the ISO build itself.
4. Copies GRUB2 theme, Plymouth animation, wallpapers, and XDG session configs into the live filesystem.
5. Compresses the root filesystem into SquashFS and generates the hybrid ISO image.

### Live Session Defaults (`build-iso/`, `config/wayland/`)

- **Lean app set** — `package-list.chroot` ships no Calamares installer and no `pavucontrol` (audio is managed via Vitre Settings / Quick Settings). A chroot hook additionally purges `systemsettings` / `kdesystemsettings` / `calamares*` / `pavucontrol` leftovers and their `.desktop` files.
- **Alt+Tab belongs to Vitre** — Arvit owns the key bindings directly and `vitre-session` starts only Arvit (the old `wayfire.ini` plugin override is no longer in the chain), so the native overlay always receives the keys.
- **VM resolution follows the window** — `config/wayland/autostart` never forces an output mode (only pins scale to 1.0); Arvit/wlroots tracks the VirtualBox/QEMU window via DRM. Set `VITRE_FORCE_RESOLUTION=1920x1080` to pin a mode.
- **Animation budget** — flyouts always slide; opacity fades are skipped only under software rendering (auto-detected in the VM). Override with `VITRE_ANIMATIONS=full|minimal`.

---

## 6. Testing with QEMU

You can test the built Live ISO in a hardware-accelerated virtual machine without leaving your development environment.

### Linux / WSL2

```bash
# Run in Legacy BIOS mode:
make qemu
# or:
./scripts/run_qemu.sh

# Run in UEFI mode (Recommended):
make qemu-uefi
# or:
./scripts/run_qemu.sh --uefi
```

### Windows (PowerShell)

```powershell
# Run default ISO test in QEMU:
.\scripts\run_qemu.ps1

# Run with UEFI firmware and custom memory:
.\scripts\run_qemu.ps1 -Uefi -Memory 4G
```

---

## 7. Makefile Task Reference

| Target | Command | Description |
| :--- | :--- | :--- |
| `make preview` | `python3 src/vitre_shell/main.py` | Launches Vitre Desktop in interactive development mode |
| `make preview-switcher` | `python3 scripts/preview_switcher.py` | Opens the Alt+Tab switcher with test windows |
| `make deb` | `python3 scripts/build_deb.py` | Builds all 21 modular `.deb` packages into `dist/` |
| `make locales` | `python3 scripts/compile_locales.py` | Compiles translation catalogs (`.po` → `.mo`) |
| `make test` | `python3 scripts/run_tests.py` | Executes the full automated unit test suite (memory-optimized runner) |
| `make test-services` | `python3 -m unittest tests.test_services -v` | Runs shell service tests |
| `make test-build` | `python3 -m unittest tests.test_build -v` | Runs package build & integrity tests |
| `make iso` | `cd build-iso && sudo ./build.sh` | Builds the bootable Live ISO image |
| `make iso-clean` | `cd build-iso && sudo ./build.sh clean` | Cleans the ISO build workspace |
| `make qemu` | `./scripts/run_qemu.sh` | Runs the Live ISO in QEMU BIOS mode |
| `make qemu-uefi` | `./scripts/run_qemu.sh --uefi` | Runs the Live ISO in QEMU UEFI mode |
| `make qemu-disk` | `./scripts/run_qemu.sh --disk` | Runs the ISO in QEMU with a 20G test disk |
| `make generate-boot` | `python3 scripts/generate_boot_splash.py` | Regenerates Plymouth boot assets |
| `make generate-grub` | `python3 scripts/generate_grub_theme.py` | Regenerates GRUB theme & bootloaders |
| `make clean` | `rm -rf dist build_deb_tmp` | Cleans temporary build artifacts |
