<div align="center">

# <img src="artan-icon.png" width=24 height=24> Artan Linux

**Modern & Frosted Acrylic Desktop Operating System Built on Debian**

[![Base](https://img.shields.io/badge/Base-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](https://www.debian.org)
[![Desktop](https://img.shields.io/badge/Desktop-Vitre%20DE%20(PySide6%2FQt6)-38bdf8?logo=qt&logoColor=white)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Display Server](https://img.shields.io/badge/Display%20Server-Wayland%20(Arvit)%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](https://wayland.freedesktop.org)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue)](LICENSE)
[![Version](https://img.shields.io/badge/Version-1.0.0.202609-brightgreen)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Tests](https://img.shields.io/badge/Tests-108%20Passing-success)](tests/)

<br>

*Artan Linux is a modern, modular, hardware-accelerated desktop operating system built on Debian GNU/Linux featuring **Vitre DE** — a native PySide6/Qt6 desktop environment with frosted acrylic glass aesthetics, an integrated window manager, modular native applications, Plymouth boot splash, and a unified GRUB2 bootloader.*

[🇹🇷 Türkçe](README.tr.md) • [ Lincenses](docs/LICENSES.md) • [🏗️ Architecture](docs/ARCHITECTURE.md) • [🔨 Build Guide](docs/BUILD.md) • [🧪 Testing](docs/TESTING.md) • [🧪 Languages](docs/LANGUAGES.md)

</div>

---

## 🤖 Artificial Intelligence Notice

> **Notice:** AI models were utilized during the development of this project.

---

## ✨ Key Features

- 🖥️ **Vitre DE Desktop Shell (`vitre-shell`)** — Pure native PySide6/Qt6 desktop environment with dynamic real-time blur, frosted acrylic glass styling, interactive top/bottom panels, workspace switcher, and flyout quick settings.
- 🪟 **Integrated Window Manager (`VitreWindowManager`)** — Native in-shell window host managing titlebars, frosted glass acrylic borders, shadow layers, dynamic Z-ordering, dock previews, drag-scrolling, and multi-monitor geometry.
- 🎨 **Dynamic Dark & Light Themes** — Single-click live theme switching with real-time HSL color token propagation across all shell components and standalone apps.
- 🛍️ **Vitre Store (`vitre-store`)** — Modern software center featuring 7 categorized catalogs, live search indexing, rich app details, and asynchronous APT package installation/removal.
- 📁 **Vitre Files (`vitre-files`)** — Native file manager with Places sidebar, breadcrumb navigation, grid/list view modes, MIME type handling, and file operation capabilities.
- 💻 **Vitre Terminal (`vitre-terminal`)** — Feature-rich tabbed and split-pane terminal emulator with ANSI VT100/xterm parser, truecolor support, 8 built-in themes, and custom font rendering.
- ⚙️ **Vitre Settings (`vitre-settings`)** — 11-category system control center for display & resolution, PipeWire audio, NetworkManager Wi-Fi/Ethernet, Bluetooth, power management, user accounts, and localization.
- 🔒 **Vitre Greeter & Lock Screen (`vitre-greeter`, `vitre-lock`)** — Glassmorphic login and lock screen with PAM authentication, multi-user selector, and live ISO passwordless login fallback.
- 💫 **Glowing Plymouth Boot Splash** — Vector cyan diamond logo with breathing glow animation, 36-frame rotating spinner, progress bar, and interactive LUKS password prompt.
- 🚀 **Unified GRUB2 Theme** — 9-slice translucent glass card, elevated selection pill, circular vector boot icons, and unified BIOS/UEFI bootloaders.
- 🔊 **Modern Hardware Integration** — PipeWire audio routing, NetworkManager, UPower battery monitoring, BlueZ, and D-Bus services.
- ⚡ **Performance-First Pipeline** — Split service polling (1s light / 3s heavy), cached system-info statics, capped working-resolution blur with debounced regeneration, cached icon/noise rendering, snapshot diffing, and software-rendering-aware animations (`scripts/perf_probe.py`).
- 🪟 **Vitre-Owned Alt+Tab** — The Arvit compositor keybindings for window switching are disabled so the native Vitre switcher overlay always receives `Alt+Tab`.
- 🖥️ **VM-Aware Session** — No forced output mode: the compositor follows the VirtualBox/QEMU window size automatically (`VITRE_FORCE_RESOLUTION` overrides when needed).

---

## 📁 Project Structure

```
ArtanOS-Vitre/
├── src/                          # Native PySide6 (Qt6) Python source code
│   ├── vitre_shell/              # Vitre DE Desktop Shell & Window Manager
│   │   ├── main.py               # Shell entrypoint & desktop lifecycle
│   │   ├── widgets.py            # Panels, dock, status pills, control center
│   │   ├── boot_splash.py        # Boot splash animation widget
│   │   ├── greeter.py            # Login screen (VitreGreeter)
│   │   ├── lock_screen.py        # Session lock overlay
│   │   ├── bridge.py             # Hardware & service bridge
│   │   ├── theme.py              # Frosted glass styling & HSL color tokens
│   │   ├── qvitre/               # Core QWidget extensions & vector icons
│   │   ├── core/                 # Window manager, config, event bus
│   │   └── services/             # Audio, Network, Battery, Power, Auth services
│   ├── vitre_settings/           # Vitre Settings Control Center
│   ├── vitre_terminal/           # Vitre Terminal (tabbed & split-pane)
│   ├── vitre_files/              # Vitre Files (native file manager)
│   ├── vitre_store/              # Vitre Store (software store & package manager)
│   └── vitre_sysman/             # Vitre System Manager (task & resource monitor)
├── config/                       # Configuration files & system templates
│   ├── grub/                     # GRUB2 theme & installer scripts
│   ├── bootloaders/              # Live ISO GRUB configurations (grub-efi & grub-pc)
│   ├── plymouth/                 # Plymouth boot splash theme & hook
│   ├── system/                   # /etc/os-release, lsb-release, issue, hostname
│   ├── bin/                      # CLI launcher wrappers
│   ├── wayland/                  # Arvit compositor and Wayfire/sway configs
│   └── xdg/                      # XDG .desktop menu entries & session descriptors
├── scripts/                      # Build, test & automation scripts
│   ├── build_deb.py              # 7 modular Debian (.deb) package builder
│   ├── perf_probe.py             # Performance probe (poll/blur/cache checks)
│   ├── generate_grub_theme.py    # Unified GRUB theme & bootloader generator
│   ├── generate_boot_splash.py   # Plymouth boot animation generator
│   ├── run_qemu.sh               # QEMU live test runner (Linux/WSL2)
│   └── run_qemu.ps1              # QEMU live test runner (Windows PowerShell)
├── build-iso/                    # Bootable Debian Live ISO build environment
│   ├── build.sh                  # Live ISO builder (live-build wrapper)
│   └── package-list.chroot       # ISO base package dependencies
├── wallpapers/                   # Curated HD wallpapers (Artan Dark & Light)
├── tests/                        # 108 automated unit tests (100% pass)
├── Makefile                      # Universal task runner
└── docs/                         # Comprehensive project documentation
    ├── ARCHITECTURE.md           # Architecture design document
    ├── BUILD.md                  # Build & Debian packaging guide
    └── TESTING.md                # Testing strategy & validation guide
```

---

## 🚀 Quick Start

### Requirements

- **Python**: 3.10+
- **PySide6**: 6.4+ (Qt 6)
- **Target OS**: Debian 12 (Bookworm) / Debian 13 (Trixie), or any modern Linux distribution
- **Development**: Runs natively on Linux, Windows, or macOS

### Running Desktop in Development Preview

```bash
# Clone the repository
git clone https://github.com/onurkolofficial/ArtanOS-Vitre.git
cd ArtanOS-Vitre

# Start the Vitre Desktop shell
make preview
# or:
python3 src/vitre_shell/main.py

# Run individual applications standalone:
python3 src/vitre_settings/main.py  # Vitre Settings
python3 src/vitre_terminal/main.py  # Vitre Terminal
python3 src/vitre_files/main.py     # Vitre Files
python3 src/vitre_store/main.py     # Vitre Store
```

### Building Debian (.deb) Packages

```bash
# Build all 7 modular packages into dist/:
make deb
# or:
python3 scripts/build_deb.py
```

Built packages:
- `dist/vitre-locales_1.0.0.202609-1_all.deb` — Localization & translation catalogs
- `dist/vitre-desktop_1.0.0.202609-1_all.deb` — Desktop shell, window manager, greeter, lock screen & services
- `dist/vitre-settings_1.0.0.202609-1_all.deb` — System Control Center
- `dist/vitre-terminal_1.0.0.202609-1_all.deb` — Tabbed & split-pane terminal emulator
- `dist/vitre-files_1.0.0.202609-1_all.deb` — Native file manager
- `dist/vitre-store_1.0.0.202609-1_all.deb` — Software Store & package manager
- `dist/vitre-sysman_1.0.0.202609-1_all.deb` — System Manager & resource monitor

### Running the Test Suite

```bash
# Run all 108 automated unit tests:
make test
# or:
python3 -m unittest discover -s tests -v
```

### Building & Testing Live ISO

```bash
# 1. Build bootable ISO image (requires Debian/Ubuntu root or WSL2)
make iso
# or:
cd build-iso && sudo ./build.sh

# 2. Test ISO in QEMU:
make qemu        # Legacy BIOS Mode
make qemu-uefi   # UEFI Mode (Recommended)
```

Live session notes:
- **Alt+Tab belongs to Vitre** — Arvit compositor keybindings are disabled; the native overlay always receives the keys.
- **VM resolution follows the window** — no forced output mode (`wlr-randr` only pins scale to 1.0); set `VITRE_FORCE_RESOLUTION=1920x1080` to pin a mode.
- **Lean app set** — the ISO ships no Calamares installer, no `pavucontrol`, and no KDE System Settings (purged via chroot hook; audio lives in Vitre Settings / Quick Settings).
- **Animation budget** — flyouts slide everywhere; opacity fades are skipped only under software rendering (VM). Override with `VITRE_ANIMATIONS=full|minimal`.

---

## 📚 Documentation

| Document | Description |
| :--- | :--- |
| [🏗️ Architecture Guide](docs/ARCHITECTURE.md) | Layered architecture, PySide6 components, D-Bus services, and window manager lifecycle |
| [🔨 Build & Packaging Guide](docs/BUILD.md) | Debian packaging (`.deb`), ISO construction, dependencies, and deployment |
| [🧪 Testing Guide](docs/TESTING.md) | 108-test automated suite, widget verification, PAM testing, and mock fallbacks |
| [🖥️ Arvit Compositor Plan](docs/COMPOSITOR.md) | Own wlroots-based display server roadmap: phases, effort/risk, repo impact |

---

## 🤝 Contributing

1. Fork this repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the [GPL-3.0 License](LICENSE).

---

<div align="center">

**Artan Linux** • **Vitre DE** — *The power of Debian, the elegance of modern design.*

Developer: [Onur Kol](https://github.com/onurkolofficial)

</div>
