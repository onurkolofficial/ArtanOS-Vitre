# 🏗️ LinOS Architectural Design Document

This document describes the overall architecture of the LinOS desktop environment, its layer structure, inter-module relationships, and data flow.

[🇹🇷 Türkçe sürüm](ARCHITECTURE.tr.md)

---

## Table of Contents

- [Overview](#overview)
- [Architectural Layers](#architectural-layers)
- [System Diagram](#system-diagram)
- [Backend: Python Services](#backend-python-services)
- [Frontend: Desktop Shell](#frontend-desktop-shell)
- [Modular Application Architecture](#modular-application-architecture)
- [Configuration System](#configuration-system)
- [Wayland Session Flow](#wayland-session-flow)
- [Package Architecture](#package-architecture)
- [Design Decisions](#design-decisions)

---

## Overview

LinOS is a Wayland-native desktop environment built on top of Debian GNU/Linux. Architecturally, it consists of two main layers:

1. **Python Backend** — System services, configuration management, and HTTP server
2. **Web Frontend** — HTML/CSS/JS based modular desktop shell

The backend handles communication with system hardware (audio, network, battery, display); the frontend provides the user interface, window management, and application experience.

```
┌──────────────────────────────────────────────────────────┐
│                        User                              │
├──────────────────────────────────────────────────────────┤
│              Web Frontend (HTML/CSS/JS)                  │
│  ┌──────────────────────────────────────────────────┐    │
│  │ LinOSShell (app.js) — Orchestration Engine       │    │
│  │  ├── LinOSTerminal (terminal.js)                 │    │
│  │  ├── LinOSStore (store.js)                       │    │
│  │  ├── LinOSSettings (settings.js)                 │    │
│  │  ├── LinOSFiles (files.js)                       │    │
│  │  └── LinOSSysMon (sysmon.js)                     │    │
│  └──────────────────────────────────────────────────┘    │
├──────────────────────────────────────────────────────────┤
│              Python Backend (HTTP Server)                │
│  ┌──────────────────────────────────────────────────┐    │
│  │ main.py — HTTP Server + Service Launcher         │    │
│  │  ├── core/config.py — Configuration Manager      │    │
│  │  ├── core/event_bus.py — Event Bus               │    │
│  │  └── services/ — System Services                 │    │
│  └──────────────────────────────────────────────────┘    │
├──────────────────────────────────────────────────────────┤
│            Wayland Compositor (labwc / Wayfire)          │
├──────────────────────────────────────────────────────────┤
│            Linux Kernel + PipeWire + NetworkManager      │
└──────────────────────────────────────────────────────────┘
```

---

## Architectural Layers

### Layer 1: Linux Kernel & System Infrastructure

| Component | Responsibility |
| :--- | :--- |
| **Linux Kernel** | Hardware drivers, file system, process management |
| **systemd** | Service management, session startup |
| **PipeWire + WirePlumber** | Audio input/output, audio routing |
| **NetworkManager** | Wi-Fi, Ethernet, VPN connection management |
| **UPower** | Battery status monitoring |
| **brightnessctl** | Screen brightness control |
| **BlueZ** | Bluetooth device management |

### Layer 2: Wayland Compositor

| Component | Responsibility |
| :--- | :--- |
| **labwc** (primary) | Window layout, window decorations |
| **Wayfire** (alternative) | Effects-rich compositor, animations |
| **XWayland** | Backward compatibility for X11 applications |

### Layer 3: Python Backend

The layer that starts system services, manages configurations, and serves the Web UI over HTTP.

### Layer 4: Web Frontend

The layer that runs inside a browser/WebView and renders the desktop interface. All window management, dock, panels, app launcher, and built-in applications live in this layer.

---

## System Diagram

```
                     ┌───────────────────────────┐
                     │      linos-session         │
                     │   (Wayland Session Starter) │
                     └──────────┬────────────────┘
                                │
                  ┌─────────────┼─────────────┐
                  │             │             │
                  ▼             ▼             ▼
          ┌──────────┐  ┌──────────┐  ┌──────────────┐
          │ PipeWire │  │ labwc    │  │ main.py      │
          │ Audio    │  │ Compositor│  │ HTTP Server  │
          └──────────┘  └──────────┘  └──────┬───────┘
                                             │
                                    ┌────────┼────────┐
                                    │        │        │
                                    ▼        ▼        ▼
                              ┌────────┐ ┌──────┐ ┌────────┐
                              │ config │ │ bus  │ │services│
                              │ .py    │ │ .py  │ │ /*.py  │
                              └────────┘ └──────┘ └────────┘
```

---

## Backend: Python Services

### Entry Point: `src/linos_shell/main.py`

`main.py` is the application entry point. Its responsibilities:
1. Parse command line arguments (`--port`, `--no-browser`, `--preview`)
2. Import and start all system services
3. Open a local HTTP server based on `http.server`
4. Serve the Web UI

### Core Modules (`core/`)

#### `config.py` — Configuration Manager
- Reads the `config/linos-default-config.json` file
- Provides dot-notation access to nested keys: `config.get("theme", "mode")`
- Returns default values
- Manages runtime setting changes

#### `event_bus.py` — Event Bus (Pub/Sub)
- Loosely coupled inter-service communication
- `bus.subscribe(event_name, callback)` — Subscribe to an event
- `bus.emit(event_name, data)` — Publish an event
- Example events: `volume_changed`, `network_changed`, `battery_update`

### System Services (`services/`)

Each service is a singleton module that communicates with the relevant hardware component.

| Service | File | Responsibility |
| :--- | :--- | :--- |
| **AudioService** | `audio.py` | Volume control via PipeWire/wpctl |
| **NetworkService** | `network.py` | Wi-Fi SSID, signal strength, connection status |
| **BatteryService** | `battery.py` | Battery percentage and charging state via UPower |
| **BluetoothService** | `bluetooth.py` | Device scanning and connection via BlueZ |
| **BrightnessService** | `brightness.py` | Screen brightness via brightnessctl |
| **NotificationService** | `notifications.py` | Notification creation and display |
| **AppsManager** | `apps_manager.py` | XDG .desktop file indexing |
| **WallpaperService** | `wallpaper_service.py` | Wallpaper scanning and management |
| **PackageManager** | `package_manager.py` | APT package querying and installation |
| **SystemInfoService** | `system_info.py` | OS, kernel, hostname information |
| **SessionService** | `session.py` | Session lock, logout, reboot |

---

## Frontend: Desktop Shell

### File Organization

```
src/linos_shell/ui/
├── index.html              # HTML skeleton (DOM structure)
├── css/
│   ├── style.css           # Core styles (theme, panel, dock, window manager)
│   └── apps/               # Application-specific styles
│       ├── terminal.css
│       ├── store.css
│       ├── settings.css
│       ├── files.css
│       └── sysmon.css
└── js/
    ├── app.js              # LinOSShell main orchestration class
    └── apps/               # Application-specific JavaScript modules
        ├── terminal.js     # LinOSTerminal
        ├── store.js        # LinOSStore
        ├── settings.js     # LinOSSettings
        ├── files.js        # LinOSFiles
        └── sysmon.js       # LinOSSysMon
```

### `LinOSShell` Class (`app.js`)

The main orchestration engine. Its responsibilities:

| Area | Responsibility |
| :--- | :--- |
| **State Management** | Theme, panel mode, dock configuration, wallpaper |
| **Window Management** | Open, close, drag, resize, z-ordering |
| **Dock / Taskbar** | Pinned apps, running app indicators |
| **Panel System** | Top and bottom panels, clock, status icons |
| **App Launcher** | Panel and fullscreen grid, search, filtering |
| **Notifications** | Toast notification system |
| **Quick Settings** | Wi-Fi, volume, brightness, and battery popup |
| **Desktop Shortcuts** | Drag, select, edit, delete |
| **App Delegation** | Delegating render work to sub-modules |

### Startup Flow

```
DOMContentLoaded
    │
    ├── new LinOSShell()
    │   ├── Load state (localStorage)
    │   ├── Instantiate application modules
    │   │   ├── new LinOSTerminal(this)
    │   │   ├── new LinOSStore(this)
    │   │   ├── new LinOSSettings(this)
    │   │   ├── new LinOSFiles(this)
    │   │   └── new LinOSSysMon(this)
    │   ├── Apply theme
    │   └── Configure panels
    │
    └── this.init()
        ├── Load wallpaper
        ├── Render dock
        ├── Render panels
        ├── Start clock
        ├── Set up event listeners
        ├── Load desktop shortcuts
        └── Prepare session dialog
```

---

## Modular Application Architecture

Each built-in application is an independent JavaScript class. Common interface:

```javascript
class LinOSAppModule {
    constructor(shell) {
        this.shell = shell;  // Reference to the main LinOSShell
    }

    render(container) {
        // Writes the application's HTML into the DOM container
        // Binds event listeners
    }
}
```

### Module → Shell Communication

Application modules communicate with the main shell via the `this.shell` reference:

```javascript
// Open an app from the Store
this.shell.openApp('browser');

// Show a toast notification
this.shell.showToast('Title', 'Description', '🎉');

// Toggle theme (from Settings)
this.shell.toggleTheme();

// Update launcher app list
this.shell.renderLauncherApps();
```

### Shell → Module Delegation

`LinOSShell.renderAppContent()` calls the respective module's `render()` method when a window is opened:

```javascript
renderAppContent(appId, containerId) {
    const container = document.getElementById(containerId);
    if (appId === 'terminal')      this.terminalApp.render(container);
    if (appId === 'store')         this.storeApp.render(container);
    if (appId === 'settings')      this.settingsApp.render(container);
    if (appId === 'files')         this.filesApp.render(container);
    if (appId === 'sysmon')        this.sysmonApp.render(container);
    if (appId === 'calculator')    this.calculatorApp.render(container);
    if (appId === 'texteditor')    this.textEditorApp.render(container);
    if (appId === 'webbrowser')    this.webBrowserApp.render(container);
    if (appId === 'drivermanager') this.driverManagerApp.render(container);
}
```

### Backward Compatibility Proxy Methods

Existing HTML `onclick` attributes call shell methods directly, such as `linOS.openStoreAppDetail(...)`. These calls are routed to modules via proxy methods:

```javascript
// Proxy methods in app.js
openStoreAppDetail(appId) { this.storeApp.openAppDetail(appId); }
selectStoreTab(tab)       { this.storeApp.selectTab(tab); }
selectSettingsTab(tab)    { this.settingsApp.selectTab(tab); }
```

---

## Configuration System

### Configuration File

`config/linos-default-config.json` — Defines all default settings for the desktop environment.

### Configuration Sections

```json
{
  "version": "1.0.0",
  "theme":   { "mode", "accentColor", "blurEnabled", ... },
  "panel":   { "mode", "height", "topFloating", "dockWidth", ... },
  "dock":    { "enabled", "position", "size", "pinnedApps", ... },
  "wallpaper": { "current", "mode", "slideshow", ... },
  "launcher":  { "style", "columns", "hotkey", ... },
  "notifications": { "enabled", "timeoutMs", "position", ... }
}
```

### Runtime State

User preferences are persisted on the frontend via `localStorage`:

| Key | Stored Information |
| :--- | :--- |
| `linos_state` | Theme, panel mode, dock configuration |
| `linos_launcher_state` | View mode, icon size, sort order |
| `linos_installed_store_apps` | Installed store applications |
| `linos_pinned_apps` | Apps pinned to the dock |
| `linos_desktop_shortcuts` | Desktop shortcut positions |

---

## Wayland Session Flow

On a real Debian system, when a session is started:

```
Login Screen (GDM / SDDM)
    │
    └── linos-session.desktop is selected
            │
            └── /usr/bin/linos-session runs
                    │
                    ├── Environment variables are set
                    │   (XDG_CURRENT_DESKTOP=LinOS, Wayland, PipeWire...)
                    │
                    ├── PipeWire + WirePlumber are started
                    │
                    ├── main.py --no-browser & (background)
                    │   └── HTTP server + services are started
                    │
                    └── exec labwc (Wayland compositor)
                        └── LinOS shell is rendered inside the compositor
```

---

## Package Architecture

LinOS uses the Debian multi-binary package architecture:

```
linos-desktop (Meta Package)
│
├── Depends ──► linos-terminal
├── Depends ──► linos-settings
├── Depends ──► linos-store
├── Depends ──► linos-files
├── Depends ──► linos-sysmon
├── Depends ──► linos-calculator
├── Depends ──► linos-text-editor
├── Depends ──► linos-web-browser
├── Depends ──► linos-driver-manager
│
├── Depends ──► labwc | wayfire | sway
├── Depends ──► pipewire, wireplumber
├── Depends ──► network-manager, bluez, upower
└── Depends ──► fonts-inter | fonts-dejavu
```

### Package File Structure

Each sub-package contains the following files:

```
linos-terminal/
├── /usr/bin/linos-terminal                          # Launcher shell script
└── /usr/share/applications/linos-terminal.desktop   # XDG menu entry
```

The `linos-desktop` meta package contains the core desktop files:

```
linos-desktop/
├── /usr/lib/linos/src/          # Python backend + Web UI source code
├── /usr/lib/linos/config/       # Configuration files
├── /usr/share/backgrounds/linos/  # Wallpapers
├── /usr/share/wayland-sessions/ # Session .desktop file
└── /usr/bin/linos-session       # Wayland session launcher
```

---

## Design Decisions

### Why Web-Based UI?

- **Rapid Prototyping** — Visual development is very fast with HTML/CSS/JS
- **Theme Flexibility** — Instant theme switching via CSS custom properties
- **Portability** — Preview in a browser, run as a WebView on Wayland
- **Modularity** — Each application is an independent JS file

### Why Python Backend?

- **System Access** — Hardware communication via `subprocess`, `psutil`, `dbus`
- **Lightweight** — Minimal dependencies using the standard library
- **Debian Compatibility** — Python 3 is available on every Debian system

### Why Modular Application Files?

- **Maintainability** — Focused modules instead of a 4000-line monolithic file
- **Independent Packaging** — Each application can be distributed as a separate `.deb`
- **Parallel Development** — Different applications can be developed simultaneously
- **Reusability** — Modules can be reused in other projects

### Why Debian?

- **Stability** — Debian Stable offers long-term reliability
- **Package Ecosystem** — Extensive software support with 60,000+ packages
- **Community** — Large and active developer community
- **Standards** — Standard package management with dpkg/apt
