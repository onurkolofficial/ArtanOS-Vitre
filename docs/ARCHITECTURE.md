# 🏗️ Artan Linux & Vitre DE Architecture Design Document

This document provides a comprehensive technical overview of **Artan Linux** (operating system) and **Vitre DE** (desktop environment), including layer design, PySide6 component hierarchy, window management, system services, and boot subsystems.

[🇹🇷 Türkçe sürüm](ARCHITECTURE.tr.md)

---

## Table of Contents

- [1. Overview](#1-overview)
- [2. System Architecture Diagram](#2-system-architecture-diagram)
- [3. Architectural Layers](#3-architectural-layers)
- [4. Vitre Desktop Shell (`vitre-shell`)](#4-vitre-desktop-shell-vitre-shell)
- [5. In-Shell Window Manager (`VitreWindowManager`)](#5-in-shell-window-manager-vitrewindowmanager)
- [6. Theme Engine & Dynamic HSL Color Tokens](#6-theme-engine--dynamic-hsl-color-tokens)
- [7. Core Services & Hardware Integration](#7-core-services--hardware-integration)
- [8. Modular Native Applications](#8-modular-native-applications)
- [9. Boot & Authentication Subsystems](#9-boot--authentication-subsystems)
- [10. Wayland Session & Startup Lifecycle](#10-wayland-session--startup-lifecycle)
- [11. Packaging Architecture](#11-packaging-architecture)

---

## 1. Overview

**Artan Linux** is a Debian-based Linux distribution engineered with a focus on modern aesthetic design, modularity, and high-performance native desktop computing. 

**Vitre DE** (*Vitre Desktop Environment*) is the default graphical user interface, built entirely with **Python 3** and **PySide6 (Qt6)**. Vitre DE replaces traditional heavy web-based desktop wrappers with hardware-accelerated, native Qt widgets, GPU-rendered blur effects, and an integrated container window manager.

### Key Architectural Principles

1. **Pure Native Execution** — Zero web-view wrappers or Node.js runtime overhead. All UI components inherit from native Qt classes (`QWidget`, `QGraphicsEffect`, `QPainter`).
2. **Dynamic Glassmorphism** — Real-time acrylic blur with fallback rendering across Linux, Windows (DWM AccentPolicy), and macOS.
3. **Modular Distribution** — Decoupled Debian packaging allowing individual components (Terminal, Files, Settings, Store) to be updated independently.
4. **Resilient Hardware Abstraction** — Direct D-Bus and subsystem communication (PipeWire, NetworkManager, UPower, BlueZ, PAM) with built-in development mock fallbacks.

---

## 2. System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              USER INTERFACE                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                           Vitre Desktop (PySide6)                           │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ VitreWindowManager (In-Shell Window Manager & Host)                    │  │
│  │  ├── Vitre Settings (src/vitre_settings/)                             │  │
│  │  ├── Vitre Terminal (src/vitre_terminal/)                             │  │
│  │  ├── Vitre Files    (src/vitre_files/)                                │  │
│  │  ├── Vitre Store    (src/vitre_store/)                                │  │
│  │  └── Vitre Shell Native Widgets (Panel, Dock, Flyouts, QuickTiles)     │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Vitre Theme Engine (HSL Dynamic Token Resolver + SVG Vector Engine)   │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                          CORE SERVICES & HARDWARE                           │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ ServiceBridge (Central Polling & D-Bus Event Dispatcher)               │  │
│  │  ├── AudioService        (PipeWire / WirePlumber / wpctl)             │  │
│  │  ├── NetworkService      (NetworkManager / nmcli / D-Bus)             │  │
│  │  ├── BatteryService      (UPower / sysfs)                             │  │
│  │  ├── BluetoothService    (BlueZ / bluetoothctl)                       │  │
│  │  ├── BrightnessService   (brightnessctl / sysfs)                      │  │
│  │  ├── AuthService         (Linux PAM / Shadow / libpam.so.0)           │  │
│  │  ├── SessionService      (logind / systemd / Session Lock)            │  │
│  │  ├── AppsManager         (XDG Desktop Entry Indexer & Search)         │  │
│  │  └── PackageManager      (APT / dpkg background worker)               │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                     WAYLAND COMPOSITOR / DISPLAY SERVER                     │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ labwc (wlroots) / Wayfire / X11 Server                                 │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────────────┤
│                         DEBIAN SYSTEM & KERNEL                              │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Linux Kernel 6.x + systemd + PipeWire + UPower + NetworkManager        │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Architectural Layers

| Layer | Primary Technologies | Responsibility |
| :--- | :--- | :--- |
| **Layer 5: Applications** | PySide6, Qt6, Python 3 | End-user applications (`vitre-settings`, `vitre-terminal`, `vitre-files`, `vitre-store`) |
| **Layer 4: Desktop Shell** | PySide6, `VitreWindowManager`, `qvitre` | Panels, Dock, App Launcher, Workspace Bar, Notification Center, OSD, Lock Screen |
| **Layer 3: Core & Services** | Python `ctypes`, `dbus`, `asyncio`, PAM | Service singleton managers, configuration store, event bus, hardware communication |
| **Layer 2: Compositor & Session** | `labwc`, `wlroots`, `xwayland` | Wayland compositing, seat management, input event dispatching, server decoration bypass |
| **Layer 1: System Base** | Debian GNU/Linux 12/13, systemd, GRUB2 | Linux kernel, hardware drivers, audio routing (PipeWire), boot splash (Plymouth) |

---

## 4. Vitre Desktop Shell (`vitre-shell`)

The desktop shell (`src/vitre_shell/main.py`) acts as the top-level orchestration environment:

### Component Hierarchy

```
DesktopWindow (QWidget)
├── WallpaperWidget (QPainter background with aspect-ratio scaling)
├── DesktopMarqueeLayer (Multi-file selection rectangle & shortcut grid)
├── VitreWindowManager (Container host for embedded application windows)
├── TopPanel / BottomPanel (PanelContainer)
│   ├── BrandButton (Cyan diamond vector logo, triggers App Launcher)
│   ├── WorkspaceBar (Multi-workspace switcher 1-4)
│   ├── TaskbarGroup (Running application buttons with active window tracking)
│   ├── StatusPill (Wi-Fi, Bluetooth, Audio, Battery icon aggregation)
│   ├── ClockWidget (Formatted date/time trigger for Calendar flyout)
│   └── NotificationBadgeButton (Unread badge & flyout trigger)
├── VitreDock (Floating glass dock with pinned apps, active indicators, and zoom animations)
├── AppLauncherFlyout (Categorized XDG application grid with live fuzzy search)
├── QuickSettingsFlyout (Slider controls for Volume/Brightness, QuickTiles for Wi-Fi/BT)
├── NotificationFlyout (Dismissible notification cards with timestamping)
└── OSDOverlay (Centered HUD indicator for volume, mute, and brightness changes)
```

---

## 5. In-Shell Window Manager (`VitreWindowManager`)

`src/vitre_shell/core/window_manager.py` provides an embedded window orchestration framework capable of hosting modular Qt applications inside the unified desktop space:

### Window Lifecycle & Features

1. **Frameless Acrylic Container (`VitreWindowContainer`)**:
   - **Header / Titlebar**: Custom glass titlebar with title, icon, minimize, maximize/restore, and close buttons.
   - **Acrylic Borders & Shadows**: QPainter 9-slice rounded corners with outer drop-shadow borders (`QGraphicsDropShadowEffect`).
   - **Z-Order Management**: Windows are stacked with dynamic layering; clicking inside any window brings it to top focus.
2. **Work Area Geometry Calculation**:
   - Automatically adapts available maximize geometry based on panel configuration:
     - *Dual Panel Mode*: Safe work area excludes both top and bottom panel margins.
     - *Single Bottom Panel Mode*: Maximizes to top edge (`y = 0`) while preserving bottom panel margin.
     - *Hidden / Dock Mode*: Full screen work area.
3. **2D Drag-Scrolling & Resizing**:
   - Built-in edge-grip resizing (8 directions: N, S, E, W, NW, NE, SW, SE) with intelligent drag-scroll preservation.
4. **Dock Minimization & Active Restoration**:
   - Minimizing animates the container towards the dock. Clicking a dock icon toggles active focus or restores the minimized container.

---

## 6. Theme Engine & Dynamic HSL Color Tokens

`src/vitre_shell/theme.py` and `src/vitre_shell/qvitre/` drive the visual identity of Artan Linux.

### HSL Color Model & Glass Tokens

| Token Name | Dark Mode Value | Light Mode Value | Usage |
| :--- | :--- | :--- | :--- |
| `accent` | `#38bdf8` (Cyan 400) | `#0284c7` (Cyan 600) | Primary branding, buttons, active indicators |
| `bg_glass` | `rgba(15, 23, 42, 0.72)` | `rgba(255, 255, 255, 0.78)` | Main panels, floating dock, window containers |
| `card_bg` | `rgba(30, 41, 59, 0.65)` | `rgba(241, 245, 249, 0.75)` | Settings cards, flyouts, store grid items |
| `border_glass` | `rgba(255, 255, 255, 0.12)` | `rgba(0, 0, 0, 0.08)` | Outer acrylic glass border lines |
| `text_main` | `#f8fafc` (Slate 50) | `#0f172a` (Slate 900) | Primary headers, labels, and text |
| `text_muted` | `#94a3b8` (Slate 400) | `#64748b` (Slate 500) | Subtitles, descriptions, timestamps |

### Vector Icon Engine (`SvgIconHelper`)

- `src/vitre_shell/qvitre/svgicons.py` provides crisp vector icon generation for over 60 standard system icons.
- Renders scalable SVGs with customized dynamic fill/stroke colors on the fly, eliminating blurred PNG assets on high-DPI (4K) displays.

---

## 7. Core Services & Hardware Integration

System services are implemented as singletons in `src/vitre_shell/services/` and coordinated by `ServiceBridge` in `src/vitre_shell/bridge.py`:

```
┌────────────────────────────────────────────────────────┐
│                     ServiceBridge                      │
│        (Central Event Loop & Service Coordinator)       │
└───────┬──────────────┬──────────────┬───────────┬──────┘
        │              │              │           │
   ┌────▼────┐   ┌─────▼────┐   ┌─────▼────┐ ┌────▼─────┐
   │ Audio   │   │ Network  │   │ Battery  │ │ Power/   │
   │ Service │   │ Service  │   │ Service  │ │ Session  │
   └────┬────┘   └─────┬────┘   └─────┬────┘ └────┬─────┘
        │              │              │           │
   PipeWire/     NetworkManager/    UPower/     logind/
     wpctl          nmcli / D-Bus    sysfs       systemd
```

- **AudioService (`audio.py`)**: Interacts directly with PipeWire and WirePlumber (`wpctl`) to control sink/source volume, mute state, and real-time VU-meter data.
- **NetworkService (`network.py`)**: Communicates with NetworkManager via D-Bus / `nmcli` to scan SSIDs, track Wi-Fi signal strength, and manage Ethernet/VPN connections.
- **BatteryService (`battery.py`)**: Reads battery level, charging status, and power consumption rate via UPower D-Bus interface.
- **BluetoothService (`bluetooth.py`)**: Discovers nearby Bluetooth peripherals, handles pairing, and manages connected audio devices via BlueZ.
- **AuthService (`auth_service.py`)**: Implements PAM authentication via `libpam.so.0` using pure Python `ctypes`, supporting standard user logins, password changes, and Live ISO passwordless access.
- **PackageManager (`package_manager.py`)**: Asynchronous worker performing non-blocking APT operations (`apt-get install`, `apt-get update`, `apt-get remove`) with progress reporting.

---

## 8. Modular Native Applications

Artan Linux ships with 4 core native applications that can run embedded inside `VitreWindowManager` or standalone:

```
src/
├── vitre_settings/   # Vitre Settings Control Center
│   ├── main.py       # Standalone launcher
│   ├── window.py     # SettingsWindow container & navigation sidebar
│   └── views/        # 11 Modular views (Display, Sound, Network, Appearance, Users…)
├── vitre_terminal/   # Vitre Terminal Emulator
│   ├── main.py       # Standalone launcher
│   ├── window.py     # TerminalWindow with tab bar & pane splitter
│   ├── vt_parser.py  # ANSI VT100 / xterm escape code parser
│   ├── buffer.py     # Screen buffer, history lines, cursor state
│   └── themes.py     # 8 Built-in color schemes (Vitre Dark, Cyberpunk, Matrix…)
├── vitre_files/      # Vitre Files File Manager
│   ├── main.py       # Standalone launcher
│   ├── window.py     # FilesWindow container & toolbar
│   ├── sidebar.py    # Places navigation (Home, Desktop, Documents, Root…)
│   └── view.py       # Grid & List icon views with MIME icons
└── vitre_store/      # Vitre Software Store
    ├── main.py       # Standalone launcher
    ├── window.py     # StoreWindow with category sidebar & search
    ├── catalog.py    # 7 Application categories & package definitions
    └── package_mgr.py # Asynchronous background package manager
```

---

## 9. Boot & Authentication Subsystems

### Plymouth Boot Splash Theme (`config/plymouth/artan`)

- **Theme Engine**: `artan.plymouth` + `artan.script`
- **Visuals**: Centered cyan diamond vector logo with subtle sinusoidal breathing glow, 36-frame smooth rotating spinner, and progress bar.
- **Interactive Prompts**: Clean glass text box and bullet points for LUKS disk encryption unlock.

### Unified GRUB2 Theme (`config/grub/themes/artan`)

- **Theme Structure**: Acrylic frosted glass container (`box_*.png`), elevated blue selection pill (`select_*.png`), and scalable boot icons (`artan.png`, `debian.png`, `windows.png`, `recovery.png`, `uefi.png`).
- **Bootloader Configurations**: Generates unified `grub.cfg` for both BIOS (`grub-pc`) and UEFI (`grub-efi`) targets with versioned live kernel detection.

---

## 10. Wayland Session & Startup Lifecycle

1. **Display Manager / Greeter**:
   - `vitre-greeter` displays the frosted acrylic login window.
   - User authenticates via PAM against `/etc/pam.d/login`.
2. **Session Launch**:
   - `wayland-session` launches `labwc` compositor with configuration from `config/wayland/labwc/rc.xml`.
3. **Shell Initialization**:
   - `vitre-shell` starts as the primary bottom layer (`layer="bottom"`), bypassing server decorations.
   - `ServiceBridge` starts background polling and connects hardware signals to UI elements.

---

## 11. Packaging Architecture

Artan Linux uses a 5-package modular Debian layout built via `scripts/build_deb.py`:

```
dist/
├── vitre-desktop_1.0.0.202609-1_all.deb   # Core shell, window manager, services, wallpapers
├── vitre-settings_1.0.0.202609-1_all.deb  # Vitre Settings Control Center
├── vitre-terminal_1.0.0.202609-1_all.deb  # Vitre Terminal emulator
├── vitre-files_1.0.0.202609-1_all.deb     # Vitre Files file manager
└── vitre-store_1.0.0.202609-1_all.deb     # Vitre Store package center
```

All packages adhere to standard Debian directory hierarchies (`/usr/lib/artan/`, `/usr/bin/`, `/usr/share/applications/`, `/usr/share/backgrounds/artan/`).
