# Arvit — Artan-Vitre Wayland Compositor (F3)

Minimal wlroots-based display server / compositor that hosts the Vitre
desktop shell. See `docs/COMPOSITOR.md` for the full roadmap (F1–F4).

## Design rules

- **Minimal compositor keybindings.** `Ctrl+Alt+F1..F6` (VT switch) and the
  standard XF86 volume/mute/brightness keys are consumed; media keys are
  forwarded to the shell over `vitre-shell.sock` so they work regardless of
  which client has focus. Everything else — including `Alt+Tab` — goes
  straight to the focused client, so the native Vitre switcher can never be
  intercepted.
- **No forced output modes.** New outputs use their preferred mode; wlroots
  tracks VirtualBox/QEMU window resizes via DRM automatically.
- **Client-side decorations always.** Vitre draws its own window chrome.
- Shell is expected as one fullscreen xdg-shell toplevel; X11 legacy apps
  run as floating foreign toplevels via lazy Xwayland.

## F2 additions over F1

Xwayland views (move/resize via configure, fullscreen/maximize honored),
`ARVIT_SCALE` per-launch output scale, output hotplug detach,
ext-session-lock + idle-inhibit plumbing, crash-to-fallback session
accounting in `vitre-session` (healthy 90s+ run clears the crash counter).

## F3 additions over F2

Compositor-driven window open/close animations: frame-timed opacity
fade-in (open, 150 ms) and fade-out (close, 120 ms) using
`wlr_scene_buffer_set_opacity`. Easing via ease-out cubic curve.
Animations are driven by a single `wl_event_loop` timer shared across
all views. Controlled by `ARVIT_ANIMATIONS` environment variable
(`off` disables compositor animations; Vitre shell animations remain).

GPU-side blur (frosted glass): GLES2 multi-pass Gaussian blur behind
layer-shell surfaces (panels, dock, launcher, notifications). FBO
ping-pong with configurable passes (1–10) and radius (1.0–20.0).
Auto-detected by layer namespace. Controlled by `ARVIT_BLUR=off`,
`ARVIT_BLUR_RADIUS`, `ARVIT_BLUR_PASSES` environment variables.

Per-app frame budget: tracks per-surface commit timing (exponential
moving average), marks dirty surfaces, and updates frame accounting
after each output frame. Compositor renders at DRM vblank cadence;
commit-interval data enables diagnostics and future throttling.
Controlled by `ARVIT_FRAME_BUDGET=off` to disable.

## Dependencies (Debian 13 Trixie)

```bash
sudo apt install meson ninja-build gcc pkg-config \
  libwlroots-0.18-dev libwayland-dev wayland-protocols libxkbcommon-dev \
  libxcb1-dev libxcb-icccm4-dev
# Runtime for X11 apps (only if built with Xwayland, see below):
sudo apt install xwayland
```

Note: Debian trixie ships wlroots without Xwayland support, so on Debian
the X11 paths compile out automatically (`ARVIT_HAVE_XWAYLAND=0`,
"built without Xwayland" in the log) — everything else works unchanged.
On wlroots builds with Xwayland, the same binary supports X11 clients.

Note: Debian's wlroots dev package omits the generated protocol headers,
so Meson generates the server headers at build time with `wayland-scanner`
— wlroots-internal ones from the vendored `protocol/*.xml`, upstream ones
from the system `wayland-protocols` package.

## Build & Install

```bash
cd arvit
meson setup build --prefix=/usr
ninja -C build
sudo ninja -C build install
```

This installs:
- `/usr/bin/arvit` (compositor binary)
- `/usr/share/wayland-sessions/arvit.desktop` (XDG Wayland session for login managers like GDM/LightDM/SDDM)

## Packaging for Other Distributions

Arvit provides standard packaging templates under `arvit/packaging/`:

### 1. Debian / Ubuntu (`.deb`)
To build the standalone `.deb` package:
```bash
python3 scripts/build_deb.py --only arvit
# Output generated in dist/arvit_<version>_amd64.deb
```

### 2. Arch Linux / AUR (`PKGBUILD`)
```bash
cd arvit/packaging
makepkg -si
```

### 3. Fedora / RHEL / openSUSE (`.rpm`)
```bash
rpmbuild -ba arvit/packaging/arvit.spec
```

## Usage

```
arvit [-s startup command]
```

`vitre-session` launches `arvit -s <autostart>` as the sole compositor.
Keyboard layout defaults to `us`; override with `XKB_DEFAULT_LAYOUT`
(e.g. `XKB_DEFAULT_LAYOUT=tr`). Output scale via `ARVIT_SCALE` (1.0–3.0,
default 1.0). `ARVIT_ANIMATIONS=off` disables compositor animations
(Vitre shell animations remain unaffected).

## Remaining limits (→ F3+ / F4)

No touch/tablet input, no input-method (IME), single-sensible multi-output
(auto left-to-right, exclusive zones ignored),
NVIDIA matrix and security review pending (F4).

