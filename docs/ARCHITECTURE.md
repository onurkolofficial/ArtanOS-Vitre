# Artan OS & Vitre Desktop Architecture Specification

This document outlines the complete architectural model of **Artan OS** and its native desktop environment, **Vitre DE**.

---

## 1. High-Level Architectural Layers

Artan OS is structured into four decoupled, robust architectural tiers:

```
+==========================================================================+
|                           TIER 4: NATIVE APPLICATIONS                    |
|  Files | Terminal | Settings | Store | Calculator | Photos | Videos | Mail |
+==========================================================================+
|                           TIER 3: VITRE UI FRAMEWORK                     |
|  - Core: VitreRegistry, VitreElementMixin (ID Query), Theme, Responsive  |
|  - Controls: Button, Input, Text, Spacer, Switch, Slider, Segmented, etc.|
|  - Surfaces: VitreLayout (H/V/Grid/Stacked), Card, Window, HeaderBar     |
|  - Dialogs: Alert, Notification, Modal Dialog, File Dialog               |
+==========================================================================+
|                           TIER 2: VITRE DESKTOP SHELL                    |
|  - Top Bar & Universal Dock (Single / Dual Panel Layouts)                |
|  - Application Launcher & Window Switcher (Alt+Tab)                      |
|  - Notification Center, Calendar, Quick Settings, Volume/Brightness OSD  |
|  - Session Guard & Lock Screen (ext-session-lock-v1)                     |
+==========================================================================+
|                     TIER 1: DISPLAY SERVER & KERNEL                      |
|  - Arvit Wayland Compositor (C / wlroots 0.18 / Multi-Pass GPU Blur)     |
|  - Linux Kernel 6.x + DRM/KMS + Mesa GLES2 + Libinput + Wayland          |
+==========================================================================+
```

---

## 2. Tier Details & Responsibilities

### Tier 1: Kernel & Display Server (Arvit)
- **Linux Kernel**: Hardware abstraction, device drivers, evdev input, DRM/KMS graphics.
- **Arvit Wayland Compositor**:
  - Direct hardware access via wlroots 0.18.
  - Multi-pass separable Gaussian blur shader pipeline (`blur.c`) generating real-time frosted glass textures under semi-transparent layers.
  - Layer shell protocol (`zwlr_layer_shell_v1`) assigning z-order and screen work areas for desktop panels.
  - Frame-timed cubic easing window open/close animations.
  - Hotplug multi-monitor handling and automatic virtual machine resolution tracking.

### Tier 2: Vitre Desktop Shell (`src/vitre_shell`)
- **Panel System (`src/vitre_shell/components/panels/`)**: Supports dynamic switching between **Single Panel** (modern dock layout with integrated system tray) and **Dual Panel** (top status bar + bottom floating dock).
- **Dock Bar (`src/vitre_shell/components/dock.py`)**: Live running indicators, pinned applications, badge counters, window activation, and icon reordering.
- **App Launcher (`src/vitre_shell/components/launcher.py`)**: Searchable application grid parsed from `.desktop` files.
- **Window Switcher (`scripts/preview_switcher.py`)**: Hardware-rendered `Alt+Tab` window switcher with live window thumbnails.
- **Session Bridge (`src/vitre_shell/core/bridge.py`)**: D-Bus daemon bridging system events (power state, network status, battery life, sound levels) to the UI.

### Tier 3: Vitre UI Component Toolkit (`src/vitre_ui`)
- **`core`**:
  - `element.py`: `VitreRegistry` and `VitreElementMixin` providing thread-safe, weakref-backed unique element ID registration (`VitreButton.getId("submit_btn")`).
  - `theme.py`: Adaptive color palette management (`VitreTheme`, `VitrePalette`) with dark/light switching and dynamic accent colors.
  - `colors.py`: Semantic color tokens with HSL, RGB, and Hex converters.
  - `responsive.py`: Automatic breakpoint monitoring (`COMPACT`, `MEDIUM`, `EXPANDED`, `LARGE`) and `VitreAdaptiveContainer`.
- **`surfaces`**:
  - `layout.py`: Fluent container layouts (`VitreLayout`, `VitreRow`, `VitreColumn`, `VitreGrid`, `VitreStack`) with unified margin and spacing APIs.
  - `window.py`: Top-level window scaffolds with integrated acrylic blur backdrops, standard header bars, and native compositor drag handlers.
- **`controls`**:
  - `spacer.py`: Flexible layout spacing (`VitreSpacer`) supporting expanding stretchers, fixed dimensions, and divider lines.
  - `button.py`, `input.py`, `text.py`, `card.py`, `checkbox.py`, `switch.py`, `slider.py`, `segmented.py`, `list.py`.
- **`dialogs`**:
  - `dialog.py`, `alert.py`, `notification.py`, `popup.py`, `tooltip.py`.

### Tier 4: Native Application Suite
Every application is structured as an isolated, standalone client process:
- `vitre_files`: Native acrylic file manager with tabs, dual-pane mode, file operations, and previews.
- `vitre_terminal`: High-performance terminal emulator with acrylic transparency, tabs, and font rendering.
- `vitre_settings`: Central control center for desktop appearance, panels, display, sound, power, and apps.
- `vitre_store`: Graphical software center supporting Debian package repositories and Flatpak.
- `vitre_calculator`: Scientific and standard calculator with acrylic memory history.
- `vitre_notepad`: Markdown-enabled text editor with live preview and syntax highlighting.
- `vitre_photos`: Image viewer and organizer with filters and transformations.
- `vitre_videos`: Video player with playlist drawer and minimal HUD controls.
- `vitre_mail`: Acrylic email client with multi-account support.
- `vitre_debinstaller`: Graphical single-package installer for `.deb` binaries.
- `vitre_diskman`: Partition and storage management utility.
- `vitre_drivers`: Proprietary GPU and hardware driver configuration tool.
- `vitre_screcorder`: Top-center fixed horizontal acrylic island panel for screenshots (full screen/area selection) and screen video recording.
- `vitre_sysman`: Task manager with live CPU/RAM/Disk performance graphs.
- `vitre_clock`: World clock, stopwatch, timer, and alarms.
- `vitre_installer`: Fixed-size (`880x600`), centered, non-movable frosted-glass (`VitreWindow`) ArtanOS system installation wizard running in `artan.mode=install` session mode (with Btrfs `@, @home, @snapshots` / `ext4`, `unsquashfs`, `chroot`, GRUB2 `10_artan_linux`, and `artan-snapshot` integration).

---

## 3. Inter-Process Communication (IPC)

```
+------------------+         Local Unix Domain Socket         +------------------+
| Second Instance  | ---------------------------------------> | Primary Instance |
|  CLI Invocation  |                                          | (Active Window)  |
+------------------+                                          +------------------+
                                                                       |
                                                                       v
                                                              Raises to front /
                                                              Opens requested tab
```

1. **`SingleInstanceGuard`**: Ensures only one process instance runs per application ID (`app_id`). In administrator mode (`--as-admin`), domain sockets are isolated via `_admin` suffix to prevent collisions with unprivileged sessions.
2. **Socket Communication**: Subsequent launches stream their command-line arguments (e.g. file paths to open) over local domain sockets to the primary instance.
3. **Global Event Broadcasts**: Vitre Shell broadcasts desktop-wide events (such as palette changes, dark/light toggle, and language switching) to all active client windows in real time.

---

## 4. System Lightbox Architecture & Administrator Elevation

1. **`VitreSystemDialog`**: All system-level modal operations (file deletion confirmation, administrator authentication, open with application) render as frameless, fullscreen GPU-dimmed frosted acrylic lightbox overlays.
2. **Compositor Alignment (`arvit/xdg.c`)**: Fullscreen system dialogs are explicitly clamped to `(0, 0)` coordinates without desktop margins or top panel offsets.
3. **Secure Privilege Elevation**: Passwords are authenticated locally through Linux PAM (`libpam.so.0`) via Python `ctypes`. Validated processes launch under Wayland session environment with `--as-admin` and `VITRE_ADMIN=1` flags.
