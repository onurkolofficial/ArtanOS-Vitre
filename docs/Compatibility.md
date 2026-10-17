# Debian (.deb) & Third-Party Application Compatibility

This document explains how **Artan Linux** and the **Vitre Desktop Environment (Vitre DE)** ensure 100% seamless compatibility with standard Debian (`.deb`) packages and external software ecosystems (GTK, Qt, Electron, Flatpak, Wine/Proton, Steam).

---

## 1. Compatibility Overview

Artan Linux is built directly on **Debian GNU/Linux** (Trixie/Bookworm). Installing applications via `apt`, `dpkg`, or GUI software stores operates natively with zero translation overhead or container penalties.

```
+-------------------------------------------------------------------------------+
|                       Artan Linux Desktop Environment                         |
+-------------------------------------------------------------------------------+
|   Native Vitre Applications        |      External Debian (.deb) Apps         |
|   (vitre_files, vitre_calc, etc.)  |      (Firefox, VLC, GIMP, VS Code)       |
|                                    |                                          |
|   Framework:                       |      Toolkits:                           |
|   - VitreApplication Lifecycle     |      - GTK 3 / GTK 4                     |
|   - Vitre UI (Acrylic Blur)        |      - Standard Qt 5 / Qt 6              |
|   - SingleInstance IPC             |      - Electron / Chromium               |
+------------------------------------+------------------------------------------+
|                  Arvit Wayland Compositor (C / wlroots)                       |
|   - xdg_shell protocol (Native Wayland clients)                               |
|   - Xwayland server (Legacy X11 applications & Games)                         |
+-------------------------------------------------------------------------------+
|                  Debian GNU/Linux Base System & Linux Kernel                  |
+-------------------------------------------------------------------------------+
```

---

## 2. Why External Applications Run Seamlessly

### 1. Universal Display Protocols (Wayland & Xwayland)
- The window manager and display server in Artan Linux is **Arvit** (C / wlroots 0.18).
- Modern applications (such as Firefox, Chromium, mpv, OBS Studio) connect directly via the native Wayland `xdg_shell` protocol.
- Legacy X11 applications and Windows games running under Wine/Steam communicate through transparent **Xwayland** acceleration.
- Window stacking, resizing, workspace placement, and focus management are performed by Arvit at the compositor level, completely independent of the application framework.

### 2. Role of `VitreApplication` vs. Standard Apps
`VitreApplication` is an **Application-Level Framework (SDK)**, analogous to:
- GNOME's `AdwApplication` / `GtkApplication`
- KDE's `KApplication`

Just as GNOME runs Qt-based VLC and Electron-based Slack without conflict, Artan Linux runs GTK, Qt, and Electron applications natively alongside acrylic Vitre applications.

### 3. XDG Desktop Integration (Launcher & Dock)
When you install a Debian package (`sudo apt install vlc`):
- It places its `.desktop` metadata file into `/usr/share/applications/`.
- **Vitre Launcher** strictly adheres to the **Freedesktop (XDG) Desktop Entry Specification**.
- The application immediately appears in the launcher, search results, and category filters with its native icon.
- Running external windows are detected via `arvit.sock` and integrated into the Vitre Dock and Panel for minimizing, maximizing, and task switching.

### 4. System Theming & Cursor Consistency
- **Cursor Themes**: Managed globally via `cursor_service` and Xcursor symlinks (`/usr/share/icons/default/index.theme`), providing consistent cursor tracking across both Vitre and foreign applications.
- **GTK Theme Bridge**: Standard GTK applications inherit system dark/light preferences via `/etc/gtk-3.0/settings.ini` and `gsettings`.
- **Audio Architecture**: Routed through modern **PipeWire** and WirePlumber for low-latency multi-stream playback.

---

## 3. Compatibility Matrix

| Category | Typical Applications | Runtime Layer | Compatibility |
| :--- | :--- | :--- | :---: |
| **Native Vitre Apps** | Files, Terminal, Calc, Notepad, Settings | Python / PySide6 / VitreApplication | **100% Native** (Acrylic Glass) |
| **Debian GTK Apps** | Firefox, GIMP, Inkscape, LibreOffice | Wayland / GTK 3 / GTK 4 | **100% Full Compatibility** |
| **Debian Qt Apps** | VLC, Krita, VirtualBox, OBS Studio | Wayland / Qt 5 / Qt 6 | **100% Full Compatibility** |
| **Electron Apps** | VS Code, Discord, Spotify, Slack | Wayland (`--enable-features=UseOzonePlatform`) | **100% Full Compatibility** |
| **Gaming & Wine** | Steam, Lutris, Heroic, Proton games | Xwayland + Vulkan / OpenGL | **100% Full Compatibility** |

---