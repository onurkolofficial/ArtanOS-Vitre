# 🔨 LinOS Build & Packaging Guide

This document covers building LinOS desktop environment Debian `.deb` packages and creating bootable Live ISO images.

[🇹🇷 Türkçe sürüm](BUILD.tr.md)

---

## Table of Contents

- [Requirements](#requirements)
- [Running in Development Mode](#running-in-development-mode)
- [Building Debian Packages](#building-debian-packages)
- [Creating a Live ISO](#creating-a-live-iso)
- [Version Bumping](#version-bumping)

---

## Requirements

### Development & Preview

| Component | Minimum Version |
| :--- | :--- |
| Python | 3.10+ |
| Web Browser | Firefox 115+ / Chromium 120+ |
| Operating System | Any (Windows / Linux / macOS) |

### Debian Package Building

| Component | Minimum Version |
| :--- | :--- |
| Python | 3.10+ |
| Operating System | Linux (or WSL) |
| `ar` (optional) | binutils package — Python fallback is used if unavailable |

### Live ISO Creation

| Component | Description |
| :--- | :--- |
| Operating System | Debian 12+ or Ubuntu 22.04+ |
| `live-build` | `sudo apt install live-build` |
| `debootstrap` | `sudo apt install debootstrap` |
| `xorriso` | `sudo apt install xorriso` |
| `squashfs-tools` | `sudo apt install squashfs-tools` |
| Root Privileges | `sudo` is required for ISO creation |

---

## Running in Development Mode

The LinOS desktop environment can be previewed in any browser during development:

```bash
# Start with default settings (port 8080, browser opens automatically)
python3 src/linos_shell/main.py

# Start with a specific port
python3 src/linos_shell/main.py --port 3000

# Do not open browser automatically (server only)
python3 src/linos_shell/main.py --no-browser

# Launch in preview mode
python3 src/linos_shell/main.py --preview
```

Once started, the desktop is accessible at `http://127.0.0.1:8080/src/linos_shell/ui/index.html`.

### Command Line Parameters

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `--port PORT` | `8080` | HTTP server port number |
| `--no-browser` | `false` | Prevent the browser from opening automatically |
| `--preview` | `false` | Launch in preview mode |

---

## Building Debian Packages

LinOS uses a multi-binary package architecture. A single command builds 6 independent `.deb` packages.

### Build Command

```bash
python3 scripts/build_deb.py
```

### Output

All packages are written to the `dist/` directory:

```
dist/
├── linos-desktop_1.0.0-1_all.deb      # Meta package (core desktop)
├── linos-terminal_1.0.0-1_all.deb     # Terminal emulator
├── linos-settings_1.0.0-1_all.deb     # Control center
├── linos-store_1.0.0-1_all.deb        # Software center
├── linos-files_1.0.0-1_all.deb        # File manager
└── linos-sysmon_1.0.0-1_all.deb       # System monitor
```

### Package Dependency Hierarchy

```
linos-desktop (meta package)
├── Depends: linos-terminal
├── Depends: linos-settings
├── Depends: linos-store
├── Depends: linos-files
├── Depends: linos-sysmon
├── Depends: labwc | wayfire | sway
├── Depends: pipewire, wireplumber
├── Depends: network-manager, bluez, upower
└── Depends: fonts-inter | fonts-dejavu
```

When `linos-desktop` is installed, all sub-packages are automatically pulled in. Individual applications can also be installed standalone.

### Installation

```bash
# Install all LinOS components (meta package)
sudo dpkg -i dist/linos-desktop_1.0.0-1_all.deb
sudo apt-get install -f    # Resolve dependencies

# Or install a single application
sudo dpkg -i dist/linos-terminal_1.0.0-1_all.deb
```

### Installation Paths

Each package installs its files to standard Debian directories:

| Source | Target |
| :--- | :--- |
| `src/` , `config/` | `/usr/lib/linos/` |
| `wallpapers/*` | `/usr/share/backgrounds/linos/` |
| `config/bin/linos-*` | `/usr/bin/` |
| `config/xdg/applications/*.desktop` | `/usr/share/applications/` |
| `config/xdg/linos-session.desktop` | `/usr/share/wayland-sessions/` |
| `config/wayland/linos-session` | `/usr/bin/` |

---

## Creating a Live ISO

LinOS can produce a bootable Live ISO image using the `live-build` tool.

### Build Steps

```bash
cd build-iso
sudo ./build.sh
```

This process:
1. Creates a minimal Debian Bookworm `debootstrap` environment
2. Installs packages listed in `package-list.chroot`
3. Copies the LinOS desktop shell, wallpapers, and session files
4. Creates a `linos` user (auto-login enabled)
5. Compiles a hybrid BIOS + UEFI bootable ISO image

### Output

```
build-iso/output/LinOS-1.0-amd64.iso
```

### ISO Contents

| Component | Description |
| :--- | :--- |
| Linux Kernel 6.x | Debian stable kernel |
| labwc + Wayfire | Wayland compositor options |
| PipeWire | Audio subsystem |
| NetworkManager | Network management |
| Firefox ESR | Default web browser |
| Calamares | Graphical installer wizard |
| Nautilus | Default file manager |
| LinOS Desktop | Custom desktop environment |

---

## Version Bumping

To update the package version, change the `version` variable in `scripts/build_deb.py`:

```python
# Inside scripts/build_deb.py
version = "1.0.0-1"   # ← New version number here
```

Version information in `debian/control` is automatically written by `build_deb.py` into the control file during compilation.

The `debian/changelog` file should also be updated for new releases:

```
linos-desktop (1.0.1-1) bookworm; urgency=medium

  * Description of new features

 -- LinOS Core Team <dev@linos.org>  Fri, 22 Aug 2026 00:00:00 +0300
```
