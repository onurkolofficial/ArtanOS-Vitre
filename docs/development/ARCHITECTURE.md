# Vitre Application Architecture Guide

Welcome to the **Vitre Desktop Environment (Vitre DE)** Application Architecture Guide. This document provides a complete technical overview of the architecture powering native applications on **Artan OS**.

---

## 1. Architectural Overview

Vitre applications follow a modern, decoupled native desktop model based on **PySide6 (Qt 6)** and **Wayland / Arvit Compositor**.

```
+--------------------------------------------------------------------------+
|                        Artan OS Desktop                               |
+--------------------------------------------------------------------------+
|  Vitre Shell (Top/Bottom Panels, Dock, App Launcher, Notification Center)|
+--------------------------------------------------------------------------+
|  Arvit Wayland Compositor (C / wlroots 0.18 - GPU Acrylic Blur Shaders)   |
+--------------------------------------------------------------------------+
|  Native Vitre Applications (vitre_files, vitre_calculator, etc.)         |
|  +--------------------------------------------------------------------+  |
|  | VitreApplication Core Framework (Lifecycle, IPC, Settings, State)   |  |
|  +--------------------------------------------------------------------+  |
|  | Vitre UI Component Toolkit (VitreWindow, Buttons, Cards, Dialogs)  |  |
+--------------------------------------------------------------------------+
```

### Key Pillars:
1. **Independent Process Isolation**: Each Vitre application runs as an independent top-level Wayland client process managed by the Arvit compositor.
2. **Unified Application Backbone (`VitreApplication`)**: Standardized lifecycle hooks (`on_init`, `on_start`, `on_theme_changed`, `on_new_instance`, `on_terminate`).
3. **Hardware-Accelerated Frosted Glass (`VitreWindow` & Arvit)**: Translucent acrylic window scaffolds that negotiate with Arvit's GPU blur shader pipeline.
4. **Single-Instance IPC Guard**: Native Unix/local domain sockets intercept subsequent launches and pass command-line arguments to the running primary window.
5. **Zero Boilerplate Persistence**: Automated JSON settings (`AppSettings`) and window geometry management (`WindowStateManager`).

---

## 2. Process & Window Hierarchy

Every native Vitre desktop application is constructed with two primary classes:

```python
from src.vitre_ui import VitreApplication, VitreWindow
```

### The Separation of Concerns:
- **`VitreApplication` (Controller & Lifecycle Core)**:
  - Manages `QApplication` lifecycle and event loop.
  - Owns `AppSettings` (`~/.config/artan/apps/<app_id>/settings.json`).
  - Manages IPC (`SingleInstanceGuard`) over `QLocalServer`.
  - Listens to global desktop signals (theme changes, language changes, system sleep/resume).
  - Handles CLI arguments (`--theme`, `--locale`, `--debug`, `--version`, and file paths).

- **`VitreWindow` (View & Material Surface)**:
  - Frameless top-level window with native live acrylic blur backdrop (`FrostedGlassMixin`).
  - Standard `VitreHeaderBar` with app icon, title, slot area, and `VitreWindowControls` (Min, Max/Restore, Close).
  - Native window movement hooks for Wayland compositor integration.
  - Built-in tabbed document interface support (`enable_tabs()`).

---

## 3. Directory Layout Standard (Modular Folder Architecture)

Native and third-party Vitre applications adhere to a clean, modular package structure (MVC/MVVM):

```
src/vitre_<appname>/
├── __init__.py               # Package exports (App, Window, Version)
├── main.py                   # Clean CLI entry point (VitreApp().run())
├── app.py                    # Subclass of VitreApplication (Lifecycle, services, IPC)
├── window.py                 # Subclass of VitreWindow (UI scaffold, header, tabs)
│
├── views/                    # [Screens & Pages] (QStackedWidget / Tab contents)
│   ├── __init__.py
│   ├── main_view.py          # Primary application screen view
│   └── settings_view.py      # Optional secondary / settings view
│
├── widgets/                  # [Component Building Blocks] (Reusable UI widgets)
│   ├── __init__.py
│   ├── header_widget.py      # Custom toolbar / status bar parts
│   ├── sidebar_widget.py     # Navigation drawer / side panel
│   └── content_card.py       # Reusable card or list item surface
│
├── controllers/              # [Orchestration] (Bridge between View and Core/Data)
│   ├── __init__.py
│   └── main_controller.py   # User events -> Business logic -> View updates
│
├── core/                     # [Business Logic & Backend] (PURE PYTHON - No QtWidgets)
│   ├── __init__.py
│   ├── engine.py             # Core processing engine, algorithms
│   └── constants.py          # Enums, constants, configuration limits
│
├── data/                     # [Data Layer & Persistence]
│   ├── __init__.py
│   ├── models/               # Data classes & schemas (Entity, ItemModel, dataclasses)
│   │   ├── __init__.py
│   │   └── item_model.py
│   └── storage/              # Persistence (JSON/SQLite read/write, repository)
│       ├── __init__.py
│       └── storage_manager.py
│
├── assets/                   # [Static Media & Graphics]
│   ├── icons/                # Vector SVG & PNG icons
│   └── images/               # Media graphics
│
└── locales/                  # [App-Specific Localization & Catalogs]
    ├── tr/               # Turkish message catalogs (tr.json / .mo)
    └── en/               # English message catalogs (en.json / .mo)
```

---

## 4. Interaction with the Arvit Compositor

- **Blur & Transparency**:
  When `VitreWindow.show()` is called, it communicates with the Arvit compositor via `enable_window_blur()`. The compositor samples the desktop background behind the window's geometry and applies a high-performance, two-pass Gaussian blur with a subtle noise texture.
- **Window Dragging & Snapping**:
  Frameless windows implement compositor drag protocols through `header_bar.mousePressEvent()`. On Wayland, this initiates compositor-level window moves and edge snapping without client-side lag.
- **Locked & Centered Installer Window (`vitre-installer`)**:
  Created with `VitreWindow(..., movable=False, resizable=False, maximizable=False, show_window_controls=False, centered_on_screen=True, app_id="vitre-installer")`, the installer wizard is automatically centered on the output by the Arvit compositor (`arvit/xdg.c`, `arvit/deco.c`, `arvit/move.c`), excluded from SSD decorations, and locked against move/resize/maximize requests (`ARVIT_CURSOR_MOVE` / `ARVIT_CURSOR_RESIZE`).

- **Fullscreen & Exclusive Fullscreen**:
  Vitre applications (e.g. `vitre-photos` F11/toolbar/slideshow, `vitre-videos`) request fullscreen through `VitrePhotosWindow.set_fullscreen()` / `toggle_fullscreen()`, which delegates to the Arvit compositor via `FULLSCREEN:<pid>` / `UNFULLSCREEN:<pid>` / `TOGGLE_FS:<pid>` on the arvit control socket. Games can use exclusive fullscreen via `EXCLUSIVE_FULLSCREEN:<pid>` / `UNEXCLUSIVE_FULLSCREEN:<pid>` / `TOGGLE_EXCLUSIVE_FS:<pid>`. Both modes share one restore rule: exiting fullscreen returns the window to its pre-fullscreen geometry (maximized or saved windowed size). Fullscreen state is reported in the compositor's `WINDOWS` JSON as `"fullscreen"` / `"exclusive_fullscreen"`, allowing the Vitre Shell to hide panels and dock while a fullscreen app owns the output. See [`docs/COMPOSITOR.md`](../COMPOSITOR.md#8-fullscreen--exclusive-fullscreen-policy) for the full specification.

---

## 5. `artan.mode=install` Session Routing & `vitre_installer` Architecture

ArtanOS Live ISO media and the native installer wizard (`src/vitre_installer/`) enforce a unified, dedicated installation mode:

1. **Live USB GRUB Menu (`config/bootloaders/grub-efi/grub.cfg`)**:
   - **`Install ArtanOS` (`--class artan`)**: Default entry (`0`); appends `artan.mode=install` to the kernel command line.
   - **`Start ArtanOS Live` (`--class live`)**: Boots the full interactive Vitre desktop shell.
   - **`Advanced / Troubleshooting` (`--class recovery`)**: Safe graphics install/live boot and `Memtest86+`.
2. **Session Routing (`config/wayland/autostart` & `vitre-session`)**:
   - When `/proc/cmdline` contains `artan.mode=install` (or `/tmp/artan-force-install-mode` is set), `vitre-shell` (panels, dock, desktop shortcuts) is **not** launched.
   - Instead, `swaybg` renders `wallpaper_3.jpg`, `SharedBlurProvider.ensure_wallpaper_blur_cache()` warms up the acrylic blur cache, and `vitre-installer --install-session` launches directly.
   - Clicking **"Install ArtanOS"** inside the Live Desktop displays `InstallModeConfirmDialog`; upon confirmation, all open desktop apps and `vitre-shell` are terminated and the session restarts in pure Install Mode.
3. **Installed System GRUB2 & Btrfs Snapshot Architecture (`config/grub/grub.d/10_artan_linux` & `config/bin/artan-snapshot`)**:
   - Upon installation, `/etc/grub.d/10_artan_linux` generates 4 clean boot entries via `update-grub`:
     1. `ArtanOS` (`--class artan`)
     2. `ArtanOS Safe Mode` (`--class artan --class recovery`)
     3. `Backup Snapshot` (`submenu 'Backup Snapshot' --class snapshot --class recovery`): Dynamically lists bootable Btrfs snapshots under `/.snapshots` (`@snapshots`) created by `artan-snapshot create`.
     4. `Recovery` (`--class recovery`): Boots `systemd.unit=rescue.target`.

---

## 5. Next Steps

- Read the [Application Lifecycle Guide](APPLICATION_LIFECYCLE.md) to understand state machine hooks and session persistence.
- Explore the [Widget Catalog](WIDGET_CATALOG.md) for available UI components.
- Follow [Getting Started](GETTING_STARTED.md) to build your first native Artan OS application.
