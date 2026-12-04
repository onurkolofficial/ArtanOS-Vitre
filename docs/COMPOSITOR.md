# Arvit Wayland Compositor Specification & Architecture

**Arvit** is the native Wayland compositor and display server designed specifically for **Artan OS** and the **Vitre Desktop Environment**. Built on top of **wlroots 0.18** and written in modern C, Arvit provides hardware-accelerated rendering, real-time GPU multi-pass frosted glass blur shaders, fluid window animations, and native Wayland protocol extensions.

---

## 1. Architectural Highlights

```
+--------------------------------------------------------------------------+
|                        Vitre Desktop Applications                        |
+--------------------------------------------------------------------------+
|  Wayland Client Protocols: xdg-shell, zwlr_layer_shell_v1, ext-session   |
+--------------------------------------------------------------------------+
|                Arvit Wayland Compositor (C / wlroots 0.18)               |
|  +---------------------+  +--------------------+  +--------------------+  |
|  | Multi-Pass GPU Blur |  | Easing Animations  |  | Layer-Shell Manager|  |
|  | (FBO Ping-Pong)     |  | (Frame-Timed Cubic)|  | (Panels, Dock, OSD)|  |
|  +---------------------+  +--------------------+  +--------------------+  |
|  | Window Move/Resize  |  | Output Scale/Modes |  | Per-Surface Budget |  |
|  | (Interactive Hook)  |  | (VirtualBox DRM)   |  | (Vblank Sync)      |  |
|  +---------------------+  +--------------------+  +--------------------+  |
+--------------------------------------------------------------------------+
|                 DRM / KMS / EGL / GLES2 / Libinput / Xwayland            |
+--------------------------------------------------------------------------+
```

### Core Design Principles
1. **Client-Side Decorations (CSD)**: Arvit delegates all window chrome to Vitre UI (`VitreHeaderBar` and `VitreWindowControls`). The compositor provides zero extraneous window borders.
2. **Dedicated Layer Shell Surface Hosting**: Specialized desktop surfaces (top bar, bottom dock, application launcher, notifications, lock screen) are managed via `zwlr_layer_shell_v1` with explicit layer placement (`BACKGROUND`, `BOTTOM`, `TOP`, `OVERLAY`).
3. **Compositor Passthrough Keybindings**: Minimal compositor keyboard interception. Virtual console switching (`Ctrl+Alt+F1..F6`) and the standard XF86 volume/mute/brightness keys are consumed; media keys are forwarded to the shell over `vitre-shell.sock` so they work regardless of focus. All other client shortcuts (such as `Alt+Tab` for Vitre's switcher) pass directly to the focused client.
4. **Hardware-Accelerated Frosted Glass**: Dedicated GLES2 shader pipeline applying horizontal and vertical multi-pass Gaussian blur behind acrylic surfaces.
5. **Dynamic Mode Tracking**: DRM connectors automatically track window resizing under hypervisors (VirtualBox, QEMU, KVM) without manual display configuration.

---

## 2. GPU Frosted Glass Shader Pipeline (`blur.c`)

Arvit features an in-compositor GPU blur system that renders the acrylic backdrop for Vitre UI surfaces:

### Technical Execution:
- **Offscreen Framebuffer Objects (FBO)**: A ping-pong pair of texture buffers (`fbo[2]`).
- **Separable Multi-Pass Gaussian Blur**: Rendered in two orthogonal passes per iteration (horizontal then vertical) to reduce computational complexity from $O(R^2)$ to $O(2R)$.
- **Layer Namespace Filter**: Automatically inspects `wlr_layer_surface_v1` namespaces (`vitre-panel`, `vitre-dock`, `vitre-launcher`, `vitre-osd`, `vitre-notification`) and applies blur exclusively beneath translucent acrylic regions.
- **Occlusion Culling**: Skips rendering for obscured surface regions to maximize GPU battery efficiency.

### Configuration Environment Variables:
| Variable | Default | Description |
| :--- | :--- | :--- |
| `ARVIT_BLUR` | `on` | Set to `off` to disable compositor blur shaders. |
| `ARVIT_BLUR_RADIUS` | `8.0` | Blur spread radius (float, range `1.0` - `20.0`). |
| `ARVIT_BLUR_PASSES` | `3` | Number of ping-pong blur passes (integer, range `1` - `10`). |

---

## 3. Window Animation System (`anim.c`)

Window lifecycle transitions are rendered at the compositor level using frame-timed scene opacity and geometry transforms:

- **Window Open (Fade & Scale In)**: 150 ms ease-out cubic curve ($f(t) = 1 - (1-t)^3$), fading opacity from `0.0` to `1.0` while gently scaling into position.
- **Window Close (Fade Out)**: 120 ms ease-out transition fading surface opacity before unmapping.
- **Shared Event Loop Timer**: A single `wl_event_loop` timer drives animations across all active views simultaneously to minimize thread contention and CPU overhead.
- **Override Flag**: Set `ARVIT_ANIMATIONS=off` to disable compositor transitions on resource-constrained hardware.

---

## 4. Layer Shell & Desktop Integration (`layer.c`)

Arvit coordinates with the Vitre Shell using Wayland layer-shell protocol:

```
+-------------------------------------------------------+
| OVERLAY LAYER: Lock Screen, Global OSD, Fullscreen Popups
+-------------------------------------------------------+
| TOP LAYER: Notifications, App Launcher, Quick Settings
+-------------------------------------------------------+
| BOTTOM LAYER: Top Menu Bar, Bottom Dock
+-------------------------------------------------------+
| BACKGROUND LAYER: Wallpaper Canvas
+-------------------------------------------------------+
```

Each surface requests exclusive zone margins. Arvit recalculates client work areas whenever panels are docked, hidden, or toggled between Single and Dual Panel modes.

---

## 5. Supported Wayland Protocols

Arvit implements both standard and extended Wayland protocols:
- `wayland.xml` (Core display, surface, pointer, keyboard, touch)
- `xdg-shell.xml` (Desktop windows, popups, dialogs, positioners)
- `wlr-layer-shell-unstable-v1.xml` (Shell panels, docks, desktop widgets)
- `ext-session-lock-v1.xml` (Secure Wayland lock screen protocol)
- `idle-inhibit-unstable-v1.xml` (Media playback sleep suppression)
- `virtual-keyboard-unstable-v1.xml` & `virtual-pointer-unstable-v1.xml` (On-screen input)
- `xwayland-shell-v1.xml` (Legacy X11 compatibility bridge)

---

## 6. Building & Running Arvit

### Prerequisites (Debian 13 Trixie / Ubuntu):
```bash
sudo apt install meson ninja-build gcc pkg-config \
  libwlroots-0.18-dev libwayland-dev wayland-protocols \
  libxkbcommon-dev libxcb1-dev libxcb-icccm4-dev xwayland
```

### Build Commands:
```bash
cd arvit
meson setup build --prefix=/usr
ninja -C build
sudo ninja -C build install
```

### Running Nested for Development:
```bash
# In WSLg or existing X11/Wayland desktop:
./scripts/run_wsl_nested.sh
```

---

## 7. Roadmap & Milestones (F1 – F4)

- **F1 (Foundation)**: Core wlroots 0.18 setup, DRM output management, basic XDG shell client rendering.
- **F2 (Desktop Shell & Xwayland)**: Layer-shell protocol, multi-monitor hotplug, scale detection, Xwayland fallback, session lock protocol.
- **F3 (Visual Polish)**: GPU multi-pass Gaussian blur shaders, ease-out cubic window animations, per-surface commit frame budgeting.
- **F4 (Hardware Optimization)**: Direct scanout for fullscreen clients, tearing protocol for low-latency gaming, HDR color profiles.

---

## 8. Fullscreen & Exclusive Fullscreen Policy

Arvit supports two fullscreen modes that share one restore rule: a window that enters fullscreen one way and leaves the other still lands back on the geometry it had before entering.

### 8.1 Fullscreen (F11, video players, slideshow)

A standard fullscreen request comes from either:
- **The client** via the `xdg-shell` `set_fullscreen` protocol (F11 in Vitre Photos / videos), or
- **The shell** via the Arvit control socket command `FULLSCREEN:<pid>` (or `UNFULLSCREEN:<pid>` / `TOGGLE_FS:<pid>`).

Both routes share `view_set_fullscreen()`:

| Step | Action |
| :--- | :--- |
| Entry | Save windowed geometry (unless maximized); hide the SSD title-bar frame; size the view to the whole output (ignoring the work area). |
| Exit | Restore to maximized work-area if it was maximized; otherwise restore saved geometry; re-enable the title-bar frame. |

The compositor remains authoritative: the command only requests the state, and the client's own configure completes it. The surface position/fullscreen state is only confirmed via protocol once the surface is mapped (`view->mapped`), so starting an app already-fullscreen (e.g. Chrome on WSL) never triggers "configure is scheduled for an uninitialized xdg_surface".

Fullscreen state is reported in `WINDOWS` JSON output as `"fullscreen":true|false`, so the Vitre Shell can hide its panels and dock while a fullscreen app owns the output.

### 8.2 Exclusive (System) Fullscreen — Games

Exclusive fullscreen is for games: the client takes over the entire output with no compositor chrome and no work-area restriction. It shares the same restore rule as standard fullscreen.

| Command | Effect |
| :--- | :--- |
| `EXCLUSIVE_FULLSCREEN:<pid>` | Enter exclusive fullscreen |
| `UNEXCLUSIVE_FULLSCREEN:<pid>` | Leave exclusive fullscreen |
| `TOGGLE_EXCLUSIVE_FS:<pid>` | Toggle exclusive fullscreen |

State is reported in `WINDOWS` JSON as `"exclusive_fullscreen":true|false`. While exclusive fullscreen is active, maximized/restore operations only record the flag — they do not resize — so exiting exclusive fullscreen returns the game to its previous windowed or maximized geometry.

Both fullscreen modes deliberately ignore the shell-reported work area so they can cover panels, matching the xdg-shell contract.
