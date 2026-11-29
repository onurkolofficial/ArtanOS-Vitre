# Artan OS & Vitre DE Build & Packaging Guide

This guide describes how to build, test, package, and create bootable ISO images for **Artan OS** and the **Vitre Desktop Environment**.

---

## 1. System Requirements & Dependencies

> Looking for end-user hardware requirements (CPU, RAM, disk, GPU)? See [System Requirements](SYSTEM_REQUIREMENTS.md). This section covers the build environment only.

### Recommended Build Environments:
- **Debian 13 (Trixie)** (Target Distribution)
- **Ubuntu 24.04 LTS**
- **WSL2 with WSLg** (Ubuntu/Debian under Windows 11)
- **Arch Linux** (for development / nested previews)

### Required Development Packages:
```bash
# Core Toolchain:
sudo apt update && sudo apt install -y \
  build-essential gcc meson ninja-build pkg-config \
  python3 python3-pip python3-dev python3-pyside6 gettext

# Wayland & Compositor Libraries:
sudo apt install -y \
  libwlroots-0.18-dev libwayland-dev wayland-protocols \
  libxkbcommon-dev libxcb1-dev libxcb-icccm4-dev xwayland

# Packaging & ISO Generation Tools:
sudo apt install -y \
  dpkg-dev debhelper live-build debootstrap squashfs-tools \
  xorriso isolinux syslinux-efi grub-pc-bin grub-efi-amd64-bin mtools
```

---

## 2. Quick Command Reference (`Makefile`)

Artan OS includes a top-level `Makefile` task runner:

| Make Target | Description |
| :--- | :--- |
| `make preview` | Launches the native PySide6 desktop shell in development preview. |
| `make preview-arvit` | Launches nested Arvit compositor + Vitre shell inside WSLg or X11. |
| `make preview-switcher`| Launches the `Alt+Tab` switcher with mock test windows. |
| `make test` | Runs the full unit test suite with memory optimization. |
| `make arvit` | Builds and installs the Arvit Wayland compositor. |
| `make locales` | Compiles `.po` translation files into binary `.mo` catalogs. |
| `make deb` | Packages all system components into standalone `.deb` files in `dist/`. |
| `make iso` | Builds the bootable hybrid Debian Live ISO image (requires `sudo`). |
| `make qemu` | Boots the compiled ISO in QEMU (BIOS mode). |
| `make qemu-uefi` | Boots the compiled ISO in QEMU (UEFI OVMF mode). |
| `make clean` | Purges build artifacts, temporary directories, and Python caches. |

---

## 3. Building the Arvit Compositor

To compile and install Arvit standalone:

```bash
cd arvit
meson setup build --prefix=/usr
ninja -C build
sudo ninja -C build install
```

This installs:
- `/usr/bin/arvit`: The Wayland compositor executable.
- `/usr/share/wayland-sessions/arvit.desktop`: Display manager session file (GDM/LightDM/SDDM).

---

## 4. Compiling Translation Catalogs (Locales)

To ensure all applications display translated strings:

```bash
python3 scripts/compile_locales.py
```
This iterates over all 36 language catalogs in `po/` and compiles `.po` files into binary `.mo` catalogs under `src/vitre_locales/`.

---

## 5. Building Debian Packages (`.deb`)

The automated packaging pipeline is driven by `scripts/build_deb.py`:

```bash
# Build all packages into dist/:
python3 scripts/build_deb.py

# Build only the compositor package:
python3 scripts/build_deb.py --only arvit

# Build only the desktop shell:
python3 scripts/build_deb.py --only vitre-shell

# Clean packaging workspace:
python3 scripts/build_deb.py --clean
```

Generated packages in `dist/`:
- `arvit_<version>_amd64.deb`
- `vitre-shell_<version>_amd64.deb`
- `vitre-ui_<version>_all.deb`
- `vitre-apps_<version>_all.deb`
- `vitre-wallpapers_<version>_all.deb`
- `vitre-cursors_<version>_all.deb`

---

## 6. Building the Bootable Live ISO & Installer Architecture

The ISO builder creates a complete bootable Artan OS installation image featuring the native **Frosted-Vitre UI System Installer (`vitre-installer`)** and custom GRUB2 bootloader architecture:

```bash
cd build-iso
sudo ./build.sh
```

### Build Stages:
1. **Debootstrap**: Bootstraps clean Debian Trixie base system.
2. **Package & Tool Ingestion**: Installs packages from `build-iso/package-list.chroot` including Btrfs/UEFI partitioning utilities (`btrfs-progs`, `dosfstools`, `parted`, `efibootmgr`, `squashfs-tools`, `rsync`) and all native Vitre applications.
3. **Live GRUB2 & `artan.mode=install` Session Routing**:
   - Configures the Live ISO GRUB menu with **`Install ArtanOS`** (`artan.mode=install`, default entry `0`), **`Start ArtanOS Live`**, and **`Advanced / Troubleshooting`**.
   - When booted with `artan.mode=install`, `autostart` bypasses `vitre-shell` and launches `vitre-installer` centered over `wallpaper_3.jpg`.
   - Embeds `/etc/grub.d/10_artan_linux` (`ArtanOS`, `ArtanOS Safe Mode`, `Backup Snapshot`, `Recovery`) and `/usr/bin/artan-snapshot` for Btrfs snapshot management on installed systems.
4. **SquashFS Compression**: Compresses the root filesystem into `filesystem.squashfs`.
5. **Hybrid ISO Assembly**: Generates hybrid UEFI + Legacy BIOS bootable ISO.

### Cleaning ISO Workspace:
```bash
cd build-iso
sudo ./build.sh clean
```

---

## 7. Testing in Virtualization (QEMU & VirtualBox)

### Quick QEMU Test:
```bash
# Standard BIOS:
./scripts/run_qemu.sh

# UEFI mode with OVMF:
./scripts/run_qemu.sh --uefi

# With 20GB test disk for testing Calamares disk installation:
./scripts/run_qemu.sh --disk
```

### VirtualBox Testing:
- Create a Linux (Debian 64-bit) VM with 4GB RAM, 2 vCPUs, and 128MB VRAM.
- Set Graphics Controller to **VBoxSVGA**.
- Attach the generated ISO and boot into the live session.
