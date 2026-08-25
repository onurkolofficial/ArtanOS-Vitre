<div align="center">

# 🔺 LinOS Linux

**Modern Desktop Operating System Built on Debian**

[![Debian](https://img.shields.io/badge/Base-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](#)
[![Wayland](https://img.shields.io/badge/Display%20Server-Wayland-ffbc00?logo=wayland&logoColor=white)](#)
[![Python](https://img.shields.io/badge/Backend-Python%203-3776AB?logo=python&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue)](#license)
[![Version](https://img.shields.io/badge/Version-1.0.0-brightgreen)](#)

<br>

*LinOS is a modular, lightweight desktop environment built on top of Debian GNU/Linux with a Wayland-native compositor, a modern PySide6 (Qt6) native shell, PipeWire audio, and a lightweight, modular system service layer.*

[🇹🇷 Türkçe](README.tr.md)

</div>

---

## ✨ Features

- 🖥️ **Wayland-Native Desktop** — Custom shell running on labwc / Wayfire compositor
- 🎨 **Dark & Light Theme** — Instant switch between pure dark and pure light modes
- 🔲 **Modular Panel System** — Single bottom bar or dual top-bottom bar configuration
- 📦 **LinOS Store** — APT & Flatpak based software discovery, install, and update center
- ⚙️ **Control Center** — Wallpaper, panel, display, sound, and network settings in one place
- 💻 **Web Terminal** — Integrated terminal emulator with command history and clipboard support
- 📁 **File Manager** — Fast directory navigation with desktop shortcut integration
- 📊 **System Monitor** — Real-time CPU, RAM, NVMe storage, and process tracking
- 🔊 **PipeWire Audio** — Low-latency modern audio subsystem
- 🌐 **NetworkManager** — Wi-Fi, Ethernet, and Bluetooth connectivity management
- 🖼️ **Dynamic Wallpapers** — 7 pre-installed HD wallpapers with live preview

---

## 📁 Project Structure

```
LinOS_Linux/
├── src/                          # Source code
│   ├── linos_shell/              # Main desktop shell
│   │   ├── main.py               # Application launcher & HTTP server
│   │   ├── core/                 # Core modules
│   │   │   ├── config.py         # Configuration manager
│   │   │   └── event_bus.py      # Event bus (pub/sub)
│   │   ├── services/             # System services (Python)
│   │   │   ├── audio.py          # PipeWire audio control
│   │   │   ├── network.py        # Network connection manager
│   │   │   ├── battery.py        # Battery status monitoring
│   │   │   ├── bluetooth.py      # Bluetooth device management
│   │   │   ├── brightness.py     # Screen brightness control
│   │   │   ├── notifications.py  # Notification system
│   │   │   ├── apps_manager.py   # .desktop application indexer
│   │   │   ├── wallpaper_service.py  # Wallpaper service
│   │   │   ├── package_manager.py    # APT package manager
│   │   │   ├── system_info.py    # System information
│   │   │   └── session.py        # Session management
│   │   └── ui/                   # User interface (Web)
│   │       ├── index.html        # Main HTML skeleton
│   │       ├── css/
│   │       │   ├── style.css     # Core desktop styles
│   │       │   └── apps/         # Modular application styles
│   │       │       ├── terminal.css
│   │       │       ├── store.css
│   │       │       ├── settings.css
│   │       │       ├── files.css
│   │       │       ├── calculator.css
│   │       │       ├── drivermanager.css
│   │       │       ├── files.css
│   │       │       ├── settings.css
│   │       │       ├── store.css
│   │       │       ├── sysmon.css
│   │       │       ├── terminal.css
│   │       │       ├── texteditor.css
│   │       │       └── webbrowser.css
│   │       └── js/
│   │           ├── app.js        # LinOSShell orchestration engine
│   │           └── apps/         # Modular application JavaScript
│   │               ├── calculator.js     # LinOSCalculator class
│   │               ├── drivermanager.js  # LinOSDriverManager class
│   │               ├── files.js          # LinOSFiles class
│   │               ├── settings.js       # LinOSSettings class
│   │               ├── store.js          # LinOSStore class
│   │               ├── sysmon.js         # LinOSSysMon class
│   │               ├── terminal.js       # LinOSTerminal class
│   │               ├── texteditor.js     # LinOSTextEditor class
│   │               └── webbrowser.js     # LinOSWebBrowser class
│   └── linos_settings/           # Standalone settings application
│       └── main.py
├── config/                       # Configuration files
│   ├── linos-default-config.json # Default desktop settings
│   ├── bin/                      # Application launcher scripts
│   ├── wayland/                  # Wayland session launcher
│   └── xdg/                     # XDG .desktop menu entries
├── debian/                       # Debian packaging definitions
│   ├── control                   # Multi-package definitions
│   ├── linos-calculator.install
│   ├── linos-desktop.install
│   ├── linos-driver-manager.install
│   ├── linos-files.install
│   ├── linos-settings.install
│   ├── linos-store.install
│   ├── linos-sysmon.install
│   ├── linos-terminal.install
│   ├── linos-text-editor.install
│   └── linos-web-browser.install
├── scripts/                      # Build and helper scripts
│   ├── build_deb.py              # Multi-package .deb builder (10 packages)
│   ├── run_qemu.sh               # QEMU Live ISO test runner (Linux/WSL2)
│   ├── run_qemu.ps1              # QEMU Live ISO test runner (Windows)
│   └── preview.js                # Local Node.js preview server
├── build-iso/                    # Live ISO creation
│   ├── build.sh                  # Debian Live ISO build script
│   └── package-list.chroot       # ISO package list
├── wallpapers/                   # HD wallpaper collection
├── tests/                        # Unit tests
│   ├── test_services.py          # Shell service tests
│   └── test_build.py             # Package build & integrity tests
├── Makefile                      # Unified task runner (Linux/WSL)
└── docs/                         # Project documentation
    ├── BUILD.md                  # Build and packaging guide
    ├── TESTING.md                # Testing strategy and guide
    └── ARCHITECTURE.md           # Architectural design document
```

---

## 🚀 Quick Start

### Requirements

- Python 3.10+
- A modern web browser (for development / preview)
- Debian 12+ (for real desktop installation)

### Running in Development Mode

```bash
# Clone the repository
git clone https://github.com/onurkolofficial/LinOS_Linux.git
cd LinOS_Linux

# Launch the native (PySide6) desktop shell
python3 src/linos_shell/main.py
```

On a Wayland session it opens fullscreen as the desktop shell; **Super** toggles the application launcher.

The shell supports two panel layouts, selected via `panel.mode` in `config/linos-default-config.json`:
- `"bottom"` — a single bottom bar (launcher + tray + clock + power) with the dock above it.
- `"dual"` — a top bar (launcher, workspace dots, centered clock, status pill, notifications) plus a bottom bar (power), with the dock between them.

The shell is fully internationalized (`src/linos_shell/i18n.py`). The active language is chosen by `locale` in the config (`"auto"` follows the system `LANG`/`LANGUAGE`, or a code such as `"tr"`, `"en"`, `"de"`, `"fr"`, `"es"`, `"it"`, `"pt"`, `"ru"`, `"nl"`, `"zh"`, `"ja"`, `"ar"`). All UI strings are translatable; right-to-left layouts (e.g. Arabic) are handled automatically. To add a language, append a translation table to `CATALOG` — missing keys fall back to English.

### Building and Verifying Debian Packages

```bash
# Build all 10 packages
python3 scripts/build_deb.py        # or: make deb / npm run build:deb

# Run all tests (services + package build integrity)
python3 -m unittest discover -s tests -v   # or: make test / npm test
```

Compiled `.deb` packages are written to the `dist/` directory. See [docs/BUILD.md](docs/BUILD.md) for Windows and Linux build instructions.

### Creating and Testing Live ISO with QEMU

```bash
# 1. Build the ISO (WSL / Linux)
make iso                 # or: cd build-iso && sudo ./build.sh

# 2. Test with QEMU (Linux/WSL2)
make qemu                # options: make qemu-uefi, make qemu-disk
# or directly:
./scripts/run_qemu.sh [--uefi] [--disk] [--ram 8192] [--cores 6]

# From Windows PowerShell:
.\scripts\run_qemu.ps1 [-Uefi] [-CreateDisk] [-RamMB 8192] [-Cores 6]
```

The generated ISO file will be located in `build-iso/output/LinOS-1.0-amd64.iso`.

---

## 📦 Debian Packages

LinOS follows a modular packaging architecture. Each application can be installed independently:

| Package | Description |
| :--- | :--- |
| `linos-desktop` | Core desktop shell (PySide6 native: panel, dock, launcher, wallpaper, notifications), system services, and Wayland session |

> **Note:** The previous web-based shell and the bundled web applications
> (terminal, settings, store, files, sysmon, calculator, text-editor,
> web-browser, driver-manager) have been removed. Their sources are archived
> under `.BackupWeb/` and can be restored if needed.

```bash
# Install all LinOS components (meta package)
sudo dpkg -i dist/linos-desktop_1.0.0-1_all.deb

# Or install a single application
sudo dpkg -i dist/linos-terminal_1.0.0-1_all.deb
```

---

## 📚 Documentation

| Document | Contents |
| :--- | :--- |
| [docs/BUILD.md](docs/BUILD.md) | Build environment, .deb packaging, and Live ISO creation |
| [docs/TESTING.md](docs/TESTING.md) | Testing strategy, unit tests, and manual verification |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architectural design, layers, modules, and data flow |

> 🇹🇷 Turkish versions are available: [BUILD.tr.md](docs/BUILD.tr.md) · [TESTING.tr.md](docs/TESTING.tr.md) · [ARCHITECTURE.tr.md](docs/ARCHITECTURE.tr.md)

---

## 🛠️ Technology Stack

| Layer | Technology |
| :--- | :--- |
| **OS Base** | Debian 12 (Bookworm) / Debian 13 (Trixie) |
| **Display Server** | Wayland (labwc / Wayfire compositor) |
| **Desktop Shell** | PySide6 (Qt6) native widgets — panel, dock, launcher, notifications |
| **System Services** | Python 3 (config, event bus, audio, network, battery…) |
| **Audio Subsystem** | PipeWire + WirePlumber |
| **Network Management** | NetworkManager + wpasupplicant |
| **Package Management** | APT + Flatpak |
| **Fonts** | Inter, JetBrains Mono |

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
