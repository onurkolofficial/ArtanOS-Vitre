<div align="center">

# 🔺 LinOS Linux

**Modern & Frosted Acrylic Desktop Operating System Built on Debian**

[![Debian](https://img.shields.io/badge/Base-Debian%2012%20Bookworm%20%2F%2013%20Trixie-A81D33?logo=debian&logoColor=white)](#)
[![Display](https://img.shields.io/badge/Display%20Server-Wayland%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](#)
[![Python](https://img.shields.io/badge/UI%20%26%20Services-PySide6%20%2F%20Qt6-3776AB?logo=python&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue)](#license)
[![Version](https://img.shields.io/badge/Version-1.0.0.202609-brightgreen)](#)

<br>

*LinOS is a modular, hardware-accelerated desktop environment built on Debian GNU/Linux with a native PySide6/Qt6 shell, frosted acrylic glass aesthetics, an in-shell window manager, and a unified GRUB2 bootloader.*

[🇹🇷 Türkçe](README.tr.md)

</div>

---

## ✨ Key Features

- 🖥️ **Native PySide6 Desktop Shell** — Fast, hardware-accelerated desktop environment with dynamic blur and glassmorphism (`linos-shell`).
- 🪟 **Embedded Window Manager (`LinOSWindowManager`)** — Integrated window orchestration with active focus, dynamic Z-ordering, dual/single panel modes, and dock previews.
- 🎨 **Dynamic Dark & Light Themes** — Instant single-click switching with live HSL color token propagation.
- 🛍️ **LinOS Store (`linos-store`)** — Software discovery showcase, 7 categorized catalogs, search indexing, detailed application views, and background APT package management.
- 📁 **LinOS Files (`linos-files`)** — Modern file manager with Places sidebar, breadcrumb navigation bar, grid/list layouts, and MIME type handling.
- 💻 **LinOS Terminal (`linos-terminal`)** — Tabbed & split-pane terminal emulator with ANSI VT100 parser, 8 built-in themes, and custom font rendering.
- ⚙️ **LinOS Settings (`linos-settings`)** — 11-category system control center (wallpapers, display resolution, audio, network, bluetooth, power, language, etc.).
- 🚀 **Fedora / Deepin Style Unified GRUB2 Theme** — 9-slice translucent glass card, elevated selection pill, circular vector icons, and unified BIOS/UEFI bootloading.
- 🔊 **Modern Hardware Integration** — PipeWire audio backend, NetworkManager, UPower battery monitoring, BlueZ, and D-Bus services.

---

## 📁 Project Structure

```
LinOS_Linux/
├── src/                          # Native PySide6 / Python 3 source code
│   ├── linos_shell/              # Desktop shell and window manager
│   │   ├── main.py               # Shell entrypoint & window orchestration
│   │   ├── widgets.py            # Panels, dock, control center, notifications
│   │   ├── bridge.py             # D-Bus & IPC bridge
│   │   ├── theme.py              # Frosted glass styling & color token manager
│   │   ├── core/                 # Core services
│   │   │   ├── window_manager.py # LinOSWindowManager (embedded container host)
│   │   │   ├── config.py         # JSON configuration manager
│   │   │   └── event_bus.py      # Pub/Sub EventBus
│   │   └── services/             # Hardware services (Audio, Network, Power…)
│   ├── linos_settings/           # Control Center application
│   ├── linos_terminal/           # Tabbed terminal emulator
│   ├── linos_files/              # Native file manager
│   └── linos_store/              # App Store & package manager
├── config/                       # Configuration files & templates
│   ├── grub/                     # GRUB2 theme & installer scripts
│   ├── bootloaders/              # Live ISO GRUB configurations (grub-efi & grub-pc)
│   ├── system/                   # /etc/os-release, lsb-release, issue, hostname
│   ├── bin/                      # CLI launchers
│   ├── wayland/                  # labwc / Wayfire session scripts
│   └── xdg/                      # XDG .desktop menu entries
├── scripts/                      # Build & automation scripts
│   ├── build_deb.py              # 5 modular Debian (.deb) package builder
│   ├── generate_grub_theme.py    # Unified GRUB theme, bootloader & system ID generator
│   ├── run_qemu.sh               # QEMU test runner (Linux/WSL2)
│   └── run_qemu.ps1              # QEMU test runner (Windows)
├── build-iso/                    # Bootable Debian Live ISO build environment
│   ├── build.sh                  # Live ISO builder (--bootloader "grub-pc,grub-efi")
│   └── package-list.chroot       # ISO base package list
├── wallpapers/                   # Curated HD wallpaper collection
├── tests/                        # 46 automated unit tests
├── Makefile                      # Universal task runner
└── docs/                         # Comprehensive project documentation
```

---

## 🚀 Quick Start

### Requirements

- Python 3.10+
- PySide6 (Qt 6.4+)
- Debian 12 (Bookworm) / Debian 13 (Trixie) (for production desktop)

### Running Desktop in Development Preview

```bash
# Clone repository
git clone https://github.com/onurkolofficial/LinOS_Linux.git
cd LinOS_Linux

# Start shell preview
make preview
# or:
python3 src/linos_shell/main.py
```

### Building Debian (.deb) Packages

```bash
# Build all 5 modular packages:
make deb
# or:
python3 scripts/build_deb.py
```

Built packages are written to `dist/`:
* `linos-desktop_1.0.0.202609-1_all.deb`
* `linos-settings_1.0.0.202609-1_all.deb`
* `linos-terminal_1.0.0.202609-1_all.deb`
* `linos-files_1.0.0.202609-1_all.deb`
* `linos-store_1.0.0.202609-1_all.deb`

### Running the Test Suite

```bash
# Run all 46 unit tests:
make test
# or:
python3 -m unittest discover -s tests -v
```

### Building & Testing Live ISO

```bash
# 1. Build ISO image (requires root)
make iso
# or:
cd build-iso && sudo ./build.sh

# 2. Test in QEMU or VirtualBox
make qemu        # Legacy BIOS Mode
make qemu-uefi   # UEFI Mode (Recommended)
```

---

## 📚 Documentation


---

## 🤝 Contributing

1. Fork this repository
2. Create a new branch (`git checkout -b feature/new-feature`)
3. Commit your changes (`git commit -m 'Add new feature'`)
4. Push the branch (`git push origin feature/new-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the [GPL-3.0 License](LICENSE).

---

<div align="center">

**LinOS Linux** — *The power of Debian, the elegance of modern design.*

Developer: [Onur Kol](https://github.com/onurkolofficial)

</div>
