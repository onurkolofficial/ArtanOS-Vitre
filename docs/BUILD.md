# 🔨 LinOS Build & Packaging Guide

This document covers building LinOS desktop environment Debian `.deb` packages, building on Windows systems, and creating bootable Live ISO images.

[🇹🇷 Türkçe sürüm](BUILD.tr.md)

---

## Table of Contents

- [Requirements](#requirements)
- [Running in Development & Preview Mode](#running-in-development--preview-mode)
- [Building Debian Packages](#building-debian-packages)
- [Building and Testing on Windows](#building-and-testing-on-windows)
- [Package Dependency Hierarchy](#package-dependency-hierarchy)
- [Package Installation](#package-installation)
- [Creating a Live ISO](#creating-a-live-iso)
- [Version Bumping](#version-bumping)

---

## Requirements

### Development & Preview

| Component | Minimum Version |
| :--- | :--- |
| Python | 3.10+ |
| PySide6 | 6.4+ (Qt6) |
| Operating System | Any (Linux / Windows / macOS) |

### Debian Package Building

| Component | Minimum Version |
| :--- | :--- |
| Python | 3.10+ |
| Operating System | Linux, Windows (native Python or WSL2) |
| `ar` (optional) | binutils package — Python fallback is automatically used if missing |

### Live ISO Creation

| Component | Description |
| :--- | :--- |
| Operating System | Debian 12+ (or WSL2 on Windows) |
| `live-build` | `sudo apt install live-build` |
| `debootstrap` | `sudo apt install debootstrap` |
| `xorriso` | `sudo apt install xorriso` |
| `squashfs-tools` | `sudo apt install squashfs-tools` |
| Root Privileges | `sudo` is required for ISO creation |

---

## Running in Development & Preview Mode

Test the native PySide6 desktop environment during development:

```bash
# Start desktop shell
make preview
# or directly:
python3 src/linos_shell/main.py

# Run individual applications standalone:
python3 src/linos_settings/main.py  # Settings
python3 src/linos_terminal/main.py  # Terminal
python3 src/linos_files/main.py     # Files Manager
python3 src/linos_store/main.py     # Software Store
```

---

## Building Debian Packages

LinOS uses a modular multi-package architecture. A single command builds 5 independent `.deb` packages.

### Build Command

```bash
python3 scripts/build_deb.py            # or: make deb
python3 scripts/build_deb.py --list     # List packages defined in the manifest
python3 scripts/build_deb.py --only linos-terminal linos-files
```

To run the automated build and package verification test:

```bash
python3 -m unittest tests.test_build -v   # or: make test
```

### Output

All packages are written to the `dist/` directory:

```
dist/
├── linos-desktop_1.0.0.202609-1_all.deb   # 1. Desktop shell, window manager & services
├── linos-settings_1.0.0.202609-1_all.deb  # 2. Control Center
├── linos-terminal_1.0.0.202609-1_all.deb  # 3. Tabbed & Multi-Pane Terminal
├── linos-files_1.0.0.202609-1_all.deb     # 4. Native File Manager
└── linos-store_1.0.0.202609-1_all.deb     # 5. Software Store & Package Manager
```

---

## Unified GRUB2 Theme & Bootloader Generation

Generate all GRUB2 assets, Live ISO bootloader configs, and system identification files:

```bash
python3 scripts/generate_grub_theme.py
```
```

---

## Building and Testing on Windows

LinOS packages can be built and tested directly on Windows using two convenient approaches:

### Method A: Native Windows (Pure Python)

The `scripts/build_deb.py` builder and `tests/test_build.py` verification suite are pure Python. Even when `ar` (binutils) is not installed on Windows, a built-in Python `ar` archiver is automatically utilized to generate valid `.deb` binary archives.

1. **Open Terminal** (PowerShell or Windows Terminal):
   ```powershell
   cd c:\Onur\_LinOS_Linux
   ```

2. **Build All Packages:**
   ```powershell
   python scripts/build_deb.py
   ```

3. **Run Build Integrity Verification:**
   ```powershell
   python -m unittest tests.test_build -v
   ```

4. **Inspect Generated Packages:**
   ```powershell
   Get-ChildItem dist\*.deb
   ```

### Method B: Using Windows Subsystem for Linux (WSL2)

To test Debian package installation or compile the bootable Live ISO image on Windows, you can use WSL2 (Debian / Ubuntu):

1. **Start WSL:**
   ```powershell
   wsl -d Debian
   # or
   wsl -d Ubuntu
   ```

2. **Navigate to Repository:**
   ```bash
   cd /mnt/c/Onur/_LinOS_Linux
   ```

3. **Install Build Prerequisites:**
   ```bash
   sudo apt update
   sudo apt install -y python3 binutils live-build debootstrap xorriso squashfs-tools
   ```

4. **Build Packages:**
   ```bash
   python3 scripts/build_deb.py
   ```

5. **Inspect Package Contents:**
   ```bash
   dpkg-deb -c dist/linos-desktop_1.0.0-1_all.deb
   dpkg-deb -I dist/linos-driver-manager_1.0.0-1_all.deb
   dpkg-deb -I dist/linos-web-browser_1.0.0-1_all.deb
   ```

6. **Build Live ISO (inside WSL2):**
   ```bash
   cd build-iso
   sudo ./build.sh
   ```

---

## Package Dependency Hierarchy

```
linos-desktop (Meta Package)
├── Depends: linos-terminal
├── Depends: linos-settings
├── Depends: linos-store
├── Depends: linos-files
├── Depends: linos-sysmon
├── Depends: linos-calculator
├── Depends: linos-text-editor
├── Depends: linos-web-browser
├── Depends: linos-driver-manager
├── Depends: labwc | wayfire | sway
├── Depends: pipewire, wireplumber
├── Depends: network-manager, bluez, upower
└── Depends: fonts-inter | fonts-dejavu
```

When `linos-desktop` is installed, all LinOS applications and Wayland desktop components are automatically pulled in. Individual applications can also be installed standalone.

---

## Package Installation

On Debian or Debian-based Linux distributions:

```bash
# Install the entire LinOS desktop environment (meta package)
sudo dpkg -i dist/linos-desktop_1.0.0-1_all.deb
sudo apt-get install -f    # Resolve dependencies

# Or install a single standalone application
sudo dpkg -i dist/linos-web-browser_1.0.0-1_all.deb
sudo dpkg -i dist/linos-driver-manager_1.0.0-1_all.deb
```

### Installation Paths

| Source | Target Directory |
| :--- | :--- |
| `src/` , `config/` | `/usr/lib/linos/` |
| `wallpapers/*` | `/usr/share/backgrounds/linos/` |
| `config/bin/linos-*` | `/usr/bin/` |
| `config/xdg/applications/*.desktop` | `/usr/share/applications/` |
| `config/xdg/linos-session.desktop` | `/usr/share/wayland-sessions/` |
| `config/wayland/linos-session` | `/usr/bin/` |

---

## Creating a Live ISO

LinOS produces bootable Live ISO images using the `live-build` tool.

### Build Steps (Linux / WSL2)

```bash
cd build-iso

# Optional: Clean previous build artifacts
sudo ./build.sh clean

# Start ISO build
sudo ./build.sh
```

> [!NOTE]
> **Important for WSL2 (Windows Subsystem for Linux) Users:**
> Debian `debootstrap` and `live-build` require Linux device nodes (`mknod` e.g. `/dev/null`) and specific POSIX file permissions. Windows filesystems (`/mnt/c/...`) lack device node support and `/tmp` is mounted with `nodev` in some WSL environments.
> `build.sh` automatically detects this and routes the build workspace to the native Linux ext4 root filesystem (`/var/tmp/linos-iso-work`). It also integrates `gpgv` and `debian-archive-keyring` verification. Once compilation finishes, the resulting `.iso` image is moved directly back to `build-iso/output/`.

### ISO Build Stages:
1. Creates a minimal Debian Bookworm `debootstrap` base environment.
2. Installs packages listed in `package-list.chroot`.
3. Integrates the LinOS desktop shell, modular applications, wallpapers, and session scripts.
4. Sets up the `linos` user with auto-login.
5. Builds a hybrid BIOS + UEFI bootable ISO image.

### Output

```
build-iso/output/LinOS-1.0-amd64.iso
```

---

## 🖥️ Live Testing with QEMU

To test the compiled Live ISO in a QEMU virtual machine, automated runner scripts are provided:

### Testing on Linux / WSL2:

```bash
# Automated launcher with KVM acceleration
./scripts/run_qemu.sh

# With custom RAM and CPU parameters:
RAM=8192 CORES=6 ./scripts/run_qemu.sh

# With a 20GB virtual disk to test the Calamares installer:
./scripts/run_qemu.sh --disk

# To test UEFI boot mode:
./scripts/run_qemu.sh --uefi
```

### Testing on Windows (PowerShell):

```powershell
# Windows QEMU launcher (with WHPX / TCG acceleration)
.\scripts\run_qemu.ps1

# With custom parameters:
.\scripts\run_qemu.ps1 -RamMB 8192 -Cores 6 -CreateDisk
```

---

## Version Bumping

The single source of truth for the project version is the `version` field in `package.json`.
Both `scripts/build_deb.py` (`.deb` packages as `x.y.z-1`) and `build-iso/build.sh`
(ISO image name as `LinOS-x.y-amd64.iso`) read the version from there automatically:

```json
// package.json
{ "version": "1.0.0" }   // ← New version number here
```

Update `debian/changelog` for new releases:

```
linos-desktop (1.0.1-1) trixie; urgency=medium

  * Added linos-web-browser and linos-driver-manager packages.
  * Quick settings and notification icon styling updates.

 -- LinOS Core Team <dev@linos.org>  Mon, 24 Aug 2026 00:00:00 +0300
```
