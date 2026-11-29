<div align="center">

# <img src="artan-icon.png" width=24 height=24> Artan OS

**Debian-Based Modern Frosted Glass (Acrylic) Desktop Operating System**

[![Base](https://img.shields.io/badge/Base-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](https://www.debian.org)
[![Desktop](https://img.shields.io/badge/Desktop-Vitre%20DE%20(PySide6%2FQt6)-38bdf8?logo=qt&logoColor=white)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Display Server](https://img.shields.io/badge/Display%20Server-Wayland%20(Arvit)%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](https://wayland.freedesktop.org)
[![UI Toolkit](https://img.shields.io/badge/Toolkit-Vitre%20UI%20Core-0ea5e9)](src/vitre_ui/)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue)](LICENSE)
[![Version](https://img.shields.io/badge/Version-1.0.0.202611-brightgreen)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Tests](https://img.shields.io/badge/Tests-100%25%20Passing-success)](tests/)

<br>

*Artan OS is a modern desktop operating system built on Debian GNU/Linux, featuring the pure native PySide6/Qt6 **Vitre DE** desktop environment, frosted glass acrylic aesthetics, hardware-accelerated **Arvit Wayland** compositor, modular **Vitre UI** component toolkit, standardized **VitreApplication** lifecycle backbone, Plymouth boot animation, and a unified GRUB2 bootloader.*

[🇹🇷 Türkçe](README.tr.md) • [🖥️ System Requirements](docs/SYSTEM_REQUIREMENTS.md) • [🏗️ Architecture Guide](docs/development/ARCHITECTURE.md) • [🔄 Lifecycle Guide](docs/development/APPLICATION_LIFECYCLE.md) • [💻 CLI & Commands](docs/development/CLI_COMMANDS.md) • [🧩 Widget Catalog](docs/development/WIDGET_CATALOG.md) • [🌐 Localization](docs/development/LOCALIZATION.md) • [📦 Debian Compatibility](docs/Compatibility.md) • [🚀 Getting Started](docs/development/GETTING_STARTED.md) • [📄 Licenses](/LICENSE)

</div>

---

## 🤖 AI Statement

> **Notice:** AI models were utilized during the development, architectural design, and optimization phases of this project.

---

## ✨ Key Features

- 🖥️ **Vitre DE Desktop Shell (`vitre-shell`)** — Pure native PySide6/Qt6 desktop environment with real-time hardware-accelerated acrylic blur shaders, frosted glass aesthetics, interactive top/bottom panels, workspace manager, and flyout quick settings.
- 🏛️ **Vitre UI & Application Architecture (`src/vitre_ui`)** — Unified widget library (`VitreWindow`, `VitreButton`, `VitreCard`, `VitreDialog`, etc.) and standardized application lifecycle backbone (`VitreApplication`).
- 🔄 **Standard Application Lifecycle** — Enterprise-grade lifecycle hooks including `on_init()`, `on_start()`, `on_pause()`, `on_resume()`, `on_theme_changed()`, `on_locale_changed()`, `on_new_instance()`, `on_save_state()`, and `on_terminate()`.
- 🛡️ **Single-Instance & IPC (`SingleInstanceGuard`)** — Native local domain sockets intercept secondary launches, pass command-line arguments to the running primary window, and raise it to the foreground.
- ⚙️ **Persistent Settings & Window Memory** — Automated per-app JSON configuration via `AppSettings` and screen-boundary-safe window geometry restoration via `WindowStateManager`.
- 🎨 **Vitre Demo & SDK Showcase (`vitre-demoapp`)** — Interactive reference application showcasing every Vitre UI widget and visualizing lifecycle transitions in real-time.
- 🚀 **Arvit Wayland Compositor (`arvit`)** — Standalone C / wlroots 0.18 display server engineered for Vitre DE, featuring hardware cursor detection, GPU blur pipeline, frame budget scheduling, and `arvit.sock` control socket.
- 🪟 **Decoupled Top-Level Process Model** — Each Vitre application runs as an independent Wayland client process; stacking, focus, workspaces, and window decorations are managed seamlessly.
- 📁 **21 Native Vitre Applications**:
  - 📁 **Vitre Files (`vitre-files`)** — Acrylic file manager with breadcrumb navigation bar, places sidebar, and grid/list views.
  - 💻 **Vitre Terminal (`vitre-terminal`)** — GPU-accelerated, tabbed, multi-split terminal emulator.
  - ⚙️ **Vitre Settings (`vitre-settings`)** — 11-category system control center for display, audio, network, Bluetooth, and user accounts.
  - 🛍️ **Vitre Store (`vitre-store`)** — 7-category software catalog and APT package manager GUI.
  - 📊 **Vitre System Manager (`vitre-sysman`)** — Live CPU/RAM graphs, process/service control, and startup manager.
  - 🧮 **Vitre Calculator (`vitre-calculator`)** — Standard and Scientific calculation engine with history tape.
  - 📝 **Vitre Notepad (`vitre-notepad`)** — Rich text formatting editor with live Markdown previewer.
  - ⏱️ **Vitre Clock (`vitre-clock`)** — World clock, multi-alarms, stopwatch, and timer.
  - 📷 **Vitre Camera (`vitre-camera`)** — Live viewfinder, photo capture, and video recording.
  - ✉️ **Vitre Mail (`vitre-mail`)** — 3-pane email client supporting Outlook, Gmail, and custom IMAP/SMTP.
  - 🖼️ **Vitre Photos (`vitre-photos`)** — Sub-pixel smooth zooming, filmstrip view, and EXIF inspector.
  - 🎬 **Vitre Videos (`vitre-videos`)** — Hardware-accelerated video playback and subtitle engine.
  - 🖲️ **Vitre Drivers (`vitre-drivers`)** — GPU and hardware driver manager with live telemetry.
  - 🎥 **Vitre Screen Recorder (`vitre-screcorder`)** — HUD control bar for desktop video and screenshot capture.
  - 💾 **Vitre Disk Manager (`vitre-diskman`)** — Partitioning, formatting (ext4/NTFS/FAT32), and USB ISO flasher.
  - 📦 **Vitre Archive (`vitre-archive`)** — Password-protected archive manager (ZIP, TAR, 7Z, RAR, ISO).
  - 📥 **Vitre Deb Installer (`vitre-debinstaller`)** — Local Debian (.deb) package inspector and installer.
  - 🧭 **Vitre Quickstart (`vitre-quickstart`)** — Interactive welcome tour and help center.
  - 🔍 **Vitre Demo & SDK (`vitre-demoapp`)** — Live lifecycle inspector and full UI catalog.
- 🌐 **36-Language Localization Engine (`vitre-locales`)** — GNU gettext binary catalogs and instant runtime translation switching.
- 🔒 **Vitre Greeter & Lock Screen (`vitre-greeter`, `vitre-lock`)** — Frosted glass login/lock screen with PAM authentication.
- 💫 **Plymouth Boot Animation & Unified GRUB2** — Breathing diamond vector animation and acrylic GRUB theme.
- 🔊 **Modern Hardware Integration** — PipeWire audio, NetworkManager, UPower battery monitoring, and BlueZ integration.

---

## 🖥️ System Requirements

Artan OS currently targets **64-bit x86 (`amd64` / `x86_64`)** systems.

| Component | Minimum | Recommended |
| :--- | :--- | :--- |
| **CPU** | 64-bit x86 processor, 2 logical cores | Dual-core 2.0 GHz+ (quad-core for heavy use) |
| **RAM** | 2 GB (live session / light use) | 4 GB (8 GB for development or many apps) |
| **Storage** | 8 GB free disk space | 20 GB+ SSD (40 GB+ with Btrfs snapshots) |
| **Graphics** | Mesa-supported GPU with GLES2/EGL/DRM-KMS (llvmpipe fallback) | Mesa-supported Intel/AMD GPU with hardware GLES2 |
| **Display** | 1280 × 720 | 1920 × 1080 or higher |
| **Firmware** | UEFI (Secure Boot disabled) or Legacy BIOS | UEFI |

The live ISO is approximately 1.6 GB and needs a **4 GB USB drive** (8 GB USB 3.0 recommended). Without a suitable GPU driver, Mesa **llvmpipe** software rendering can still start the desktop, but acrylic blur and animations are disabled or severely reduced.

See the full guide for details on RAM, storage, GPUs, virtual machines, and hardware checks: **[System Requirements](docs/SYSTEM_REQUIREMENTS.md)**.

---

## 📁 Directory Structure

```
ArtanOS-Vitre/
├── arvit/                        # Arvit Wayland Compositor (C / wlroots 0.18 / Meson)
├── src/                          # Native PySide6 (Qt6) Python source packages (21 apps)
│   ├── vitre_ui/                 # Vitre UI Unified Component Toolkit & VitreApplication
│   ├── vitre_demoapp/            # Vitre Demo & SDK Showcase Reference Application
│   ├── vitre_shell/              # Vitre DE Desktop Shell & Compositor Bridge
│   ├── vitre_settings/           # Control Center
│   ├── vitre_terminal/           # Tabbed & Multi-pane Terminal
│   ├── vitre_files/              # Acrylic File Manager
│   ├── vitre_store/              # Software Center & APT package manager
│   ├── vitre_sysman/             # Task & System Manager
│   ├── vitre_calculator/         # Calculator (Standard & Scientific)
│   ├── vitre_notepad/            # Text Editor & Markdown Viewer
│   ├── vitre_clock/              # World Clock, Alarm, Stopwatch, Timer
│   ├── vitre_camera/             # Camera & Video Recorder
│   ├── vitre_mail/               # Email Client
│   ├── vitre_photos/             # Photo Viewer & Editor
│   ├── vitre_videos/             # Media Player
│   ├── vitre_drivers/            # Driver Manager & GPU Telemetry
│   ├── vitre_screcorder/         # Screen Video & Screenshot Recorder
│   ├── vitre_diskman/            # Disk Partitioning & Storage Manager
│   ├── vitre_archive/            # Archive Manager (ZIP, TAR, 7Z, RAR, ISO)
│   ├── vitre_debinstaller/       # Debian (.deb) Package Installer
│   ├── vitre_quickstart/         # Welcome Tour & Help Center
│   └── vitre_locales/            # 36-Language Localization Catalogs
├── config/                       # System configs (GRUB, Plymouth, XDG, Wayland)
├── scripts/                      # Build, test, and Debian packaging (.deb) scripts
├── build-iso/                    # Bootable Debian Live ISO build environment
├── docs/                         # Documentation Hub
│   └── development/              # Developer Guides (Architecture, Lifecycle, Widgets, Setup)
├── tests/                        # Automated unit and integration tests (100% Passing)
├── Makefile                      # Universal Task Runner
└── wallpapers/                   # Artan Dark & Light curated HD wallpapers
```

---

## 🚀 Quickstart

### Prerequisites

- **Python**: 3.10+
- **PySide6**: 6.4+ (Qt 6)
- **Target OS**: Debian 13 (Trixie), Debian 12 (Bookworm), or modern Linux
- **Cross-Platform**: Development works out of the box on Linux, Windows, or macOS

### Running the Vitre Demo App

To explore the Vitre UI component catalog and test the live application lifecycle:

```bash
# Clone the repository
git clone https://github.com/onurkolofficial/ArtanOS-Vitre.git
cd ArtanOS-Vitre

# Launch the Showcase Application
python3 src/vitre_demoapp/main.py

# Test CLI arguments
python3 src/vitre_demoapp/main.py --theme light --locale en
```

### Running the Desktop Shell

```bash
# Preview the full Vitre desktop shell:
make preview
# or:
python3 src/vitre_shell/main.py
```

### Running Native Apps Individually

```bash
python3 src/vitre_files/main.py        # File Manager
python3 src/vitre_terminal/main.py     # Terminal
python3 src/vitre_calculator/main.py   # Calculator
python3 src/vitre_notepad/main.py      # Notepad
python3 src/vitre_settings/main.py     # Settings
```

### Running Automated Test Suites

```bash
# Application lifecycle test suite
python3 -m unittest tests/test_vitre_app_lifecycle.py

# Vitre UI core component test suite
python3 -m unittest tests/test_vitre_ui_core.py

# Run all tests
make test
```

### Building Debian (.deb) Packages

```bash
# Compile all 21 modular Debian packages into dist/:
make deb
# or:
python3 scripts/build_deb.py
```

---

## 📚 Documentation

| Document | Description |
| :--- | :--- |
| [🏗️ Developer Architecture](docs/development/ARCHITECTURE.md) | Vitre DE, Arvit compositor, process model, and VitreApplication design |
| [🔄 Application Lifecycle](docs/development/APPLICATION_LIFECYCLE.md) | State machine, event hooks (`on_init`, `on_start`, etc.), IPC, and settings |
| [💻 CLI & Commands](docs/development/CLI_COMMANDS.md) | Command-line arguments, custom flags, headless execution, and argument routing |
| [🧩 Widget Catalog](docs/development/WIDGET_CATALOG.md) | Vitre UI component catalog (Windows, Buttons, Cards, Inputs, Dialogs) |
| [🌐 Localization & i18n](docs/development/LOCALIZATION.md) | Modular `locales/` layout, gettext `_()`, runtime `retranslate_ui()`, and CLI testing |
| [📦 Debian Compatibility](docs/Compatibility.md) | Wayland/Xwayland, Debian (.deb) packages, GTK/Qt/Electron compatibility architecture |
| [🖥️ System Requirements](docs/SYSTEM_REQUIREMENTS.md) | Minimum and recommended CPU, RAM, storage, GPU, display, and VM requirements |
| [🚀 Getting Started Guide](docs/development/GETTING_STARTED.md) | Step-by-step tutorial to create your first native Artan OS application |
| [📄 License Inventory](LICENSE) | GPL-3.0 License details |

---

## 🤝 Contributing

1. Fork this repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the [GPL-3.0 License](LICENSE).

---

<div align="center">

**Artan OS** • **Vitre DE** — *The power of Debian, the elegance of frosted glass.*

Maintained by: [Onur Kol](https://github.com/onurkolofficial)

</div>
