# Vitre Application Architecture Guide

Welcome to the **Vitre Desktop Environment (Vitre DE)** Application Architecture Guide. This document provides a complete technical overview of the architecture powering native applications on **Artan Linux**.

---

## 1. Architectural Overview

Vitre applications follow a modern, decoupled native desktop model based on **PySide6 (Qt 6)** and **Wayland / Arvit Compositor**.

```
+--------------------------------------------------------------------------+
|                        Artan Linux Desktop                               |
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

---

## 5. Next Steps

- Read the [Application Lifecycle Guide](APPLICATION_LIFECYCLE.md) to understand state machine hooks and session persistence.
- Explore the [Widget Catalog](WIDGET_CATALOG.md) for available UI components.
- Follow [Getting Started](GETTING_STARTED.md) to build your first native Artan Linux application.
