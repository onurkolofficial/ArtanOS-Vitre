<div align="center">

# 🔺 LinOS Linux

**Modern Desktop Operating System Built on Debian**

[![Debian](https://img.shields.io/badge/Base-Debian%2012%20Bookworm-A81D33?logo=debian&logoColor=white)](#)
[![Wayland](https://img.shields.io/badge/Display%20Server-Wayland-ffbc00?logo=wayland&logoColor=white)](#)
[![Python](https://img.shields.io/badge/Backend-Python%203-3776AB?logo=python&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue)](#license)
[![Version](https://img.shields.io/badge/Version-1.0.0-brightgreen)](#)

<br>

*LinOS is a modular, lightweight desktop environment built on top of Debian GNU/Linux with a Wayland-native compositor, a modern web-based shell UI, PipeWire audio, and independently packaged applications.*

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
│   │       │       └── sysmon.css
│   │       └── js/
│   │           ├── app.js        # LinOSShell orchestration engine
│   │           └── apps/         # Modular application JavaScript
│   │               ├── terminal.js   # LinOSTerminal class
│   │               ├── store.js      # LinOSStore class
│   │               ├── settings.js   # LinOSSettings class
│   │               ├── files.js      # LinOSFiles class
│   │               └── sysmon.js     # LinOSSysMon class
│   └── linos_settings/           # Standalone settings application
│       └── main.py
├── config/                       # Configuration files
│   ├── linos-default-config.json # Default desktop settings
│   ├── bin/                      # Application launcher scripts
│   ├── wayland/                  # Wayland session launcher
│   └── xdg/                     # XDG .desktop menu entries
├── debian/                       # Debian packaging definitions
│   ├── control                   # Multi-package definitions
│   ├── linos-desktop.install
│   ├── linos-terminal.install
│   ├── linos-settings.install
│   ├── linos-store.install
│   ├── linos-files.install
│   └── linos-sysmon.install
├── scripts/                      # Build and helper scripts
│   └── build_deb.py              # Multi-package .deb builder
├── build-iso/                    # Live ISO creation
│   ├── build.sh                  # Debian Live ISO build script
│   └── package-list.chroot       # ISO package list
├── wallpapers/                   # HD wallpaper collection
├── tests/                        # Unit tests
│   └── test_services.py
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

# Launch the desktop environment in preview mode
python3 src/linos_shell/main.py --preview

# Or specify a custom port
python3 src/linos_shell/main.py --port 3000
```

The browser will open automatically and display the LinOS desktop environment.

### Building Debian Packages

```bash
python3 scripts/build_deb.py
```

Compiled `.deb` packages are written to the `dist/` directory. See [docs/BUILD.md](docs/BUILD.md) for details.

### Creating a Live ISO

```bash
cd build-iso
sudo ./build.sh
```

The generated ISO file will be located in `build-iso/output/`.

---

## 📦 Debian Packages

LinOS follows a modular packaging architecture. Each application can be installed independently:

| Package | Description |
| :--- | :--- |
| `linos-desktop` | Core desktop shell, panels, dock, and Wayland session (meta package) |
| `linos-terminal` | Integrated web terminal emulator |
| `linos-settings` | System control center and settings application |
| `linos-store` | Software center, package manager, and update manager |
| `linos-files` | File manager |
| `linos-sysmon` | System resource and process monitor |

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
| **Desktop Shell** | HTML5 + CSS3 + JavaScript (custom modular architecture) |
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
