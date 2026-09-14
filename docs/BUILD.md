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

You can launch the complete Vitre Desktop Environment shell or run any of its constituent applications standalone directly from the repository.

### Running Vitre Desktop Shell

```bash
# Start full desktop environment preview
make preview
# or run directly:
python3 src/vitre_shell/main.py
```

### Running Standalone Applications

Each modular application includes its own independent entrypoint:

```bash
# 1. Vitre Settings (System Control Center)
python3 src/vitre_settings/main.py

# 2. Vitre Terminal (Tabbed & Split-Pane Terminal)
python3 src/vitre_terminal/main.py

# 3. Vitre Files (Native File Manager)
python3 src/vitre_files/main.py

# 4. Vitre Store (Software Store & Package Manager)
python3 src/vitre_store/main.py
```

---

## 3. Building Debian (.deb) Packages

Artan Linux uses a multi-package architecture configured in `debian/control` and managed by `scripts/build_deb.py`.

### Build Commands

```bash
# Build all 7 modular packages into dist/:
make deb
# or:
python3 scripts/build_deb.py

# Build specific packages only:
python3 scripts/build_deb.py --only vitre-terminal vitre-files
```

### Output Package Artifacts

All built `.deb` packages are placed in the `dist/` directory:

| Package | Filename | Contents |
| :--- | :--- | :--- |
| **`vitre-locales`** | `dist/vitre-locales_1.0.0.202609-1_all.deb` | Localization & translation catalogs (gettext `.mo`, system locales) |
| **`vitre-desktop`** | `dist/vitre-desktop_1.0.0.202609-1_all.deb` | Shell, window manager, greeter, lock screen, services, icons, wallpapers |
| **`vitre-settings`** | `dist/vitre-settings_1.0.0.202609-1_all.deb` | System Settings Control Center, 11 category views, desktop launcher |
| **`vitre-terminal`** | `dist/vitre-terminal_1.0.0.202609-1_all.deb` | Tabbed terminal emulator, VT100 parser, themes |
| **`vitre-files`** | `dist/vitre-files_1.0.0.202609-1_all.deb` | Native file manager, Places sidebar, breadcrumb bar |
| **`vitre-store`** | `dist/vitre-store_1.0.0.202609-1_all.deb` | Software Store, category catalogs, APT background manager |
| **`vitre-sysman`** | `dist/vitre-sysman_1.0.0.202609-1_all.deb` | System Manager, live CPU/RAM dashboards, process & service control |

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

The `build-iso/` directory provides a `live-build` environment that creates a bootable hybrid ISO (`Artan-Linux-1.0.0.202609-amd64.iso`).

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
2. Installs core packages listed in `build-iso/package-list.chroot` (Python 3, PySide6, PipeWire, NetworkManager, Arvit). Recommends/suggests are disabled (`--apt-recommends false --apt-suggests false`) to keep the image lean.
3. Compiles and installs the 7 modular Vitre DE `.deb` packages from `dist/`.
4. Copies GRUB2 theme, Plymouth animation, wallpapers, and XDG session configs into the live filesystem.
5. Compresses the root filesystem into SquashFS and generates the hybrid ISO image.

### Live Session Defaults (`build-iso/`, `config/wayland/`)

- **Lean app set** — `package-list.chroot` ships no Calamares installer and no `pavucontrol` (audio is managed via Vitre Settings / Quick Settings). A chroot hook additionally purges `systemsettings` / `kdesystemsettings` / `calamares*` / `pavucontrol` leftovers and their `.desktop` files.
- **Alt+Tab belongs to Vitre** — Arvit owns the key bindings directly, and `config/wayland/wayfire.ini` drops the `switcher` / `fast-switcher` plugins, so the native overlay always receives the keys.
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
| `make deb` | `python3 scripts/build_deb.py` | Builds all 7 modular `.deb` packages into `dist/` |
| `make locales` | `python3 scripts/compile_locales.py` | Compiles translation catalogs (`.po` → `.mo`) |
| `make test` | `python3 -m unittest discover -s tests -v` | Executes the full automated unit test suite |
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
