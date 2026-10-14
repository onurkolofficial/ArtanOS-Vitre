<div align="center">

# <img src="artan-icon.png" width=24 height=24> Artan Linux

**Modern & Frosted Acrylic Desktop Operating System Built on Debian**

[![Base](https://img.shields.io/badge/Base-Debian%2013%20Trixie-A81D33?logo=debian&logoColor=white)](https://www.debian.org)
[![Desktop](https://img.shields.io/badge/Desktop-Vitre%20DE%20(PySide6%2FQt6)-38bdf8?logo=qt&logoColor=white)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Display Server](https://img.shields.io/badge/Display%20Server-Wayland%20(Arvit)%20%2F%20X11-ffbc00?logo=wayland&logoColor=white)](https://wayland.freedesktop.org)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue)](LICENSE)
[![Version](https://img.shields.io/badge/Version-1.0.0.202610-brightgreen)](https://github.com/onurkolofficial/ArtanOS-Vitre)
[![Tests](https://img.shields.io/badge/Tests-889%20Passing-success)](tests/)

<br>

*Artan Linux is a modern, modular, hardware-accelerated desktop operating system built on Debian GNU/Linux featuring **Vitre DE** — a native PySide6/Qt6 desktop environment with frosted acrylic glass aesthetics, a compositor-owned window model for native applications, Plymouth boot splash, and a unified GRUB2 bootloader.*

[🇹🇷 Türkçe](README.tr.md) • [ Licenses](docs/LICENSES.md) • [🏗️ Architecture](docs/ARCHITECTURE.md) • [🔨 Build Guide](docs/BUILD.md) • [🧪 Testing](docs/TESTING.md) • [🌐 Languages](docs/LANGUAGES.md)

</div>

---

## 🤖 Artificial Intelligence Notice

> **Notice:** AI models were utilized during the development of this project.

---

## ✨ Key Features

- 🖥️ **Vitre DE Desktop Shell (`vitre-shell`)** — Pure native PySide6/Qt6 desktop environment with dynamic real-time blur, frosted acrylic glass styling, interactive top/bottom panels, workspace switcher, and flyout quick settings.
- 🪟 **Top-Level Application Model** — Every Vitre app runs as its own Wayland toplevel client process, so the compositor owns stacking, focus, workspaces, and animation. The shell launches them with `subprocess.Popen` and drives them over the Arvit control socket (`services/toplevel_apps.py`, `services/external_windows.py`).
- 🧩 **In-Shell Window Manager (`VitreWindowManager`)** — Native in-process host for shell sub-windows (dialogs, sheets, launcher panes): acrylic borders, titlebars, shadow layers, dynamic Z-ordering, and work-area geometry. App windows no longer live here.
- 🚀 **Arvit Wayland Compositor (`arvit`)** — Minimal, high-performance wlroots-based display server purpose-built for Vitre DE, featuring hardware cursor detection, GPU blur pipeline, frame budget scheduling, native key handling, and the `arvit.sock` control socket.
- 🧭 **Vitre Quick Start (`vitre-quickstart`)** — Interactive desktop onboarding tour, welcome wizard, 16 native apps launcher, and system help center.
- 📦 **Vitre Archive Manager (`vitre-archive`)** — High-performance archive manager supporting ZIP, TAR, TAR.GZ, TAR.BZ2, TAR.XZ, 7Z, RAR (extract), and ISO with AES encryption, password dialogs, and desktop context-menu integration.
- 📥 **Vitre Package Installer (`vitre-debinstaller`)** — Native Debian package (.deb) installer with drag-and-drop support, package metadata inspection, dependency resolution, version comparison, and pkexec integration.
- 📷 **Vitre Camera (`vitre-camera`)** — Modern camera suite with live viewfinder, photo capture, video recording, composition grid, and multi-camera switching.
- ⏱️ **Vitre Clock Suite (`vitre-clock`)** — Comprehensive time tool featuring World Clock with timezone search, multiple alarms with snooze, precision stopwatch with lap history, and countdown timer.
- 🧮 **Vitre Calculator (`vitre-calculator`)** — Standard and Scientific calculator modes, calculation history tape, memory registers, trigonometry, logarithms, and powers.
- ✉️ **Vitre Mail (`vitre-mail`)** — Sleek 3-pane email client supporting Outlook, Gmail, Exchange/IMAP, .edu academic accounts, and custom IMAP/SMTP configurations.
- 📝 **Vitre Notepad (`vitre-notepad`)** — Rich text editor with real-time Markdown live preview, font styling, word count statistics, find and replace, and export capabilities.
- 🖼️ **Vitre Photos (`vitre-photos`)** — Smooth sub-pixel zoom photo viewer, filmstrip thumbnail bar, slideshow, EXIF inspector, image cropping, and creative color filters.
- 🎬 **Vitre Videos (`vitre-videos`)** — Hardware-accelerated media player supporting multi-track audio and subtitles, aspect ratio control, playlists, snapshots, and speed adjustments.
- 🖲️ **Vitre Drivers Manager (`vitre-drivers`)** — Categorized GPU, Wi-Fi, and audio driver installer and updater with live GPU telemetry and vendor configuration panels.
- 🎥 **Vitre Screen Recorder (`vitre-screcorder`)** — Native video screen recorder and screenshot tool with top HUD bar, area capture, and shortcut key bindings.
- 💾 **Vitre Disk Manager (`vitre-diskman`)** — Advanced disk partitioning, formatting (ext4, NTFS, FAT32, Btrfs), mount/unmount management, and bootable USB image flasher.
- 🛍️ **Vitre Store (`vitre-store`)** — Curated software center featuring 7 categorized catalogs, live search indexing, rich app details, and asynchronous APT package management.
- 📁 **Vitre Files (`vitre-files`)** — Native file manager with Places sidebar, breadcrumb navigation, grid/list view modes, MIME type handling, and robust file operations.
- 💻 **Vitre Terminal (`vitre-terminal`)** — Feature-rich tabbed and split-pane terminal emulator with ANSI VT100/xterm parser, truecolor support, 8 built-in themes, and custom font rendering.
- ⚙️ **Vitre Settings (`vitre-settings`)** — 11-category system control center for display & resolution, PipeWire audio, NetworkManager Wi-Fi/Ethernet, Bluetooth, power management, user accounts, and localization.
- 📊 **Vitre System Manager (`vitre-sysman`)** — Real-time CPU/RAM dashboards, application and process tables, system services controller, and autostart manager.
- 🌐 **36-Language Localization Engine (`vitre-locales`)** — Deep internationalization supporting 36 global languages with GNU gettext binary catalogs and runtime live retranslation.
- 🔒 **Vitre Greeter & Lock Screen (`vitre-greeter`, `vitre-lock`)** — Glassmorphic login and lock screen with PAM authentication, multi-user selector, and live ISO passwordless login fallback.
- 💫 **Glowing Plymouth Boot Splash** — Vector cyan diamond logo with breathing glow animation, 36-frame rotating spinner, progress bar, and interactive LUKS password prompt.
- 🚀 **Unified GRUB2 Theme** — 9-slice translucent glass card, elevated selection pill, circular vector boot icons, and unified BIOS/UEFI bootloaders.
- 🔊 **Modern Hardware Integration** — PipeWire audio routing, NetworkManager, UPower battery monitoring, BlueZ, and D-Bus services.
- ⚡ **Performance-First Pipeline** — Split service polling (1s light / 3s heavy), cached system-info statics, capped working-resolution blur with debounced regeneration, cached icon/noise rendering, snapshot diffing, and software-rendering-aware animations (`scripts/perf_probe.py`).
- 🪟 **Vitre-Owned Alt+Tab** — Arvit compositor keybindings for window switching are coordinated so the native Vitre switcher overlay always receives `Alt+Tab`.
- 🖥️ **VM-Aware Session** — No forced output mode: the compositor follows the VirtualBox/QEMU window size automatically (`VITRE_FORCE_RESOLUTION` overrides when needed).

---

## 📁 Project Structure

```
ArtanOS-Vitre/
├── arvit/                        # Arvit Wayland Compositor (C / wlroots 0.18 / Meson)
├── src/                          # Native PySide6 (Qt6) Python source code (20 packages)
│   ├── vitre_shell/              # Vitre DE Desktop Shell, in-shell WM & compositor bridge
│   ├── vitre_settings/           # Vitre Settings Control Center
│   ├── vitre_terminal/           # Vitre Terminal (tabbed & split-pane)
│   ├── vitre_files/              # Vitre Files (native file manager)
│   ├── vitre_store/              # Vitre Store (software store & package manager)
│   ├── vitre_sysman/             # Vitre System Manager (task & resource monitor)
│   ├── vitre_archive/            # Vitre Archive Manager (ZIP, TAR, 7Z, RAR, ISO)
│   ├── vitre_quickstart/         # Vitre Quick Start & System Guide
│   ├── vitre_debinstaller/       # Vitre Package Installer (.deb)
│   ├── vitre_camera/             # Vitre Camera & Video Recording
│   ├── vitre_clock/              # Vitre Clock Suite (World, Alarm, Stopwatch, Timer)
│   ├── vitre_calculator/         # Vitre Calculator (Standard & Scientific)
│   ├── vitre_mail/               # Vitre Mail Client (Outlook, Gmail, IMAP/SMTP)
│   ├── vitre_notepad/            # Vitre Notepad & Markdown Viewer
│   ├── vitre_photos/             # Vitre Photos Viewer & Editor
│   ├── vitre_videos/             # Vitre Videos Media Player
│   ├── vitre_drivers/            # Vitre Drivers & GPU Control Center
│   ├── vitre_screcorder/         # Vitre Screen Recorder & Screenshot HUD
│   ├── vitre_diskman/            # Vitre Disk Manager & Partition Tool
│   └── vitre_locales/            # 36-Language Localization Catalogs & Runtime
├── config/                       # Configuration files & system templates
│   ├── grub/                     # GRUB2 theme & installer scripts
│   ├── bootloaders/              # Live ISO GRUB configurations (grub-efi & grub-pc)
│   ├── plymouth/                 # Plymouth boot splash theme & hook
│   ├── system/                   # /etc/os-release, lsb-release, issue, hostname
│   ├── bin/                      # CLI launcher wrappers (vitre-*, artanfetch)
│   ├── wayland/                  # Arvit compositor and session scripts
│   └── xdg/                      # XDG .desktop menu entries & session descriptors
├── scripts/                      # Build, test & automation scripts
│   ├── build_deb.py              # 21 modular Debian (.deb) package builder
│   ├── build_arvit.py            # Arvit compositor build wrapper
│   ├── run_tests.py              # Memory-optimized fast unit test runner
│   ├── perf_probe.py             # Performance probe (poll/blur/cache checks)
│   ├── preview_switcher.py       # Standalone Alt+Tab switcher preview harness
│   ├── generate_grub_theme.py    # Unified GRUB theme & bootloader generator
│   ├── generate_boot_splash.py   # Plymouth boot animation generator
│   ├── generate_xcursor_themes.py# Xcursor theme pack generator
│   ├── fix_cursor_symlinks.sh    # Cursor theme symlink repair helper
│   ├── compile_locales.py        # gettext .po -> .mo locale compiler
│   ├── update_files_locales.py   # Refresh vitre_files translation catalog
│   ├── update_progress_locales.py# Refresh vitrE progress/status strings
│   ├── run_qemu.sh               # QEMU live test runner (Linux/WSL2)
│   └── run_qemu.ps1              # QEMU live test runner (Windows PowerShell)
├── build-iso/                    # Bootable Debian Live ISO build environment
│   ├── build.sh                  # Live ISO builder (live-build wrapper)
│   └── package-list.chroot       # ISO base package dependencies
├── wallpapers/                   # Curated HD wallpapers (Artan Dark & Light)
├── tests/                        # Automated unit tests (100% pass)
├── Makefile                      # Universal task runner
└── docs/                         # Comprehensive project documentation
    ├── ARCHITECTURE.md           # Architecture design document
    ├── BUILD.md                  # Build & Debian packaging guide
    ├── TESTING.md                # Testing strategy & validation guide
    ├── COMPOSITOR.md             # Arvit Wayland compositor roadmap & architecture
    ├── LANGUAGES.md              # 36-language localization & i18n guide
    ├── HARDWARE_MATRIX.md        # Hardware & GPU compatibility matrix
    └── LICENSES.md               # License inventory & compliance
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
```

### Running Applications

Each Vitre application is an independent top-level Wayland client. The shell
launches them as separate processes, but you can also start any of them by hand
with the same entry point:

```bash
python3 src/vitre_archive/main.py      # Vitre Archive Manager
python3 src/vitre_quickstart/main.py   # Vitre Quick Start & System Guide
python3 src/vitre_debinstaller/main.py # Vitre Package Installer
python3 src/vitre_settings/main.py     # Vitre Settings Control Center
python3 src/vitre_terminal/main.py     # Vitre Terminal
python3 src/vitre_files/main.py        # Vitre Files File Manager
python3 src/vitre_store/main.py        # Vitre Software Store
python3 src/vitre_sysman/main.py       # Vitre System Manager
python3 src/vitre_calculator/main.py   # Vitre Calculator
python3 src/vitre_clock/main.py        # Vitre Clock Suite
python3 src/vitre_camera/main.py       # Vitre Camera
python3 src/vitre_notepad/main.py      # Vitre Notepad
python3 src/vitre_mail/main.py         # Vitre Mail Client
python3 src/vitre_photos/main.py       # Vitre Photos Viewer
python3 src/vitre_videos/main.py       # Vitre Videos Player
python3 src/vitre_drivers/main.py      # Vitre Drivers Manager
python3 src/vitre_screcorder/main.py   # Vitre Screen Recorder
python3 src/vitre_diskman/main.py      # Vitre Disk Manager
```

> **Wayland note.** App windows are managed by the compositor, so a standalone
> app cannot move itself. When you launch one by hand, export
> `VITRE_WINDOW_TOKEN` and the shell will bind it, or simply resize/move it with
> the compositor. See [docs/ARCHITECTURE.md §5](docs/ARCHITECTURE.md) for details.

### Building Debian (.deb) Packages

```bash
# Build all 21 modular packages into dist/:
make deb
# or:
python3 scripts/build_deb.py
```

Built packages:
- `dist/arvit_1.0.0.202610-1_amd64.deb` — Arvit Wayland Compositor & display server
- `dist/vitre-locales_1.0.0.202610-1_all.deb` — 36-language localization & translation catalogs
- `dist/vitre-desktop_1.0.0.202610-1_all.deb` — Desktop shell, in-shell window manager, greeter, lock screen & services
- `dist/vitre-settings_1.0.0.202610-1_all.deb` — System Control Center
- `dist/vitre-terminal_1.0.0.202610-1_all.deb` — Tabbed & split-pane terminal emulator
- `dist/vitre-files_1.0.0.202610-1_all.deb` — Native file manager
- `dist/vitre-store_1.0.0.202610-1_all.deb` — Software Store & package manager
- `dist/vitre-sysman_1.0.0.202610-1_all.deb` — System Manager & resource monitor
- `dist/vitre-archive_1.0.0.202610-1_all.deb` — Archive Manager (ZIP, TAR, 7Z, RAR, ISO)
- `dist/vitre-quickstart_1.0.0.202610-1_all.deb` — Quick Start, Onboarding Tour & Help Center
- `dist/vitre-debinstaller_1.0.0.202610-1_all.deb` — Debian package (.deb) installer
- `dist/vitre-camera_1.0.0.202610-1_all.deb` — Camera & video recording suite
- `dist/vitre-clock_1.0.0.202610-1_all.deb` — World Clock, Alarm, Stopwatch & Timer
- `dist/vitre-calculator_1.0.0.202610-1_all.deb` — Standard & Scientific calculator
- `dist/vitre-mail_1.0.0.202610-1_all.deb` — Email client (Outlook, Gmail, IMAP/SMTP)
- `dist/vitre-notepad_1.0.0.202610-1_all.deb` — Text editor & Markdown live preview
- `dist/vitre-photos_1.0.0.202610-1_all.deb` — Photo viewer & image editor
- `dist/vitre-videos_1.0.0.202610-1_all.deb` — Video player & media library
- `dist/vitre-drivers_1.0.0.202610-1_all.deb` — Driver manager & GPU control center
- `dist/vitre-screcorder_1.0.0.202610-1_all.deb` — Screen video & screenshot tool
- `dist/vitre-diskman_1.0.0.202610-1_all.deb` — Disk partition & storage manager

### Running the Test Suite

```bash
# Run automated test suite:
make test
# or:
python3 scripts/run_tests.py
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
- **Apps are compositor clients** — every Vitre app runs as its own top-level Wayland window; the shell only launches and drives them (focus, close, minimize, workspace) over the `arvit.sock` control socket.
- **Alt+Tab belongs to Vitre** — Arvit compositor keybindings are coordinated so the native overlay always receives the keys.
- **VM resolution follows the window** — no forced output mode (`wlr-randr` only pins scale to 1.0); set `VITRE_FORCE_RESOLUTION=1920x1080` to pin a mode.
- **Lean app set** — the ISO ships no Calamares installer, no `pavucontrol`, and no KDE System Settings (purged via chroot hook; audio lives in Vitre Settings / Quick Settings).
- **Animation budget** — flyouts slide everywhere; opacity fades are skipped only under software rendering (VM). Override with `VITRE_ANIMATIONS=full|minimal`.

---

## 📚 Documentation

| Document | Description |
| :--- | :--- |
| [🏗️ Architecture Guide](docs/ARCHITECTURE.md) | Layered architecture, PySide6 components, D-Bus services, top-level app model, and the in-shell window manager |
| [🔨 Build & Packaging Guide](docs/BUILD.md) | 21 modular Debian packages (`.deb`), ISO construction, dependencies, and deployment |
| [🧪 Testing Guide](docs/TESTING.md) | Automated test suite, widget verification, PAM testing, and mock fallbacks |
| [🖥️ Arvit Compositor Plan](docs/COMPOSITOR.md) | Dedicated wlroots-based display server roadmap, blur pipeline, and architecture |
| [🌐 Languages & i18n Guide](docs/LANGUAGES.md) | 36-language localization engine, gettext compilation, and translation parity |
| [🎮 Hardware Matrix](docs/HARDWARE_MATRIX.md) | GPU vendor, driver, multi-GPU, and input compatibility matrix |
| [📄 License Inventory](docs/LICENSES.md) | GPL-3.0 license declarations, upstream credits, and font/asset licensing |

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
