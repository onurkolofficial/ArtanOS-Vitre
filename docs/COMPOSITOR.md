# 🖥️ Arvit Compositor Plan — "Artan-Vitre" Display Server Roadmap

Goal: run the Vitre desktop on our own compositor, **Arvit**, instead of labwc —
for full ownership of key handling (Alt+Tab), output/resolution policy, blur and
animations, and tighter session integration.

[🇹🇷 Türkçe sürüm](COMPOSITOR.tr.md)

> **Status: F3 fully implemented.** `arvit/` (v1.0.0.202610) adds compositor-driven
> open/close opacity animations (ease-out cubic), GLES2 GPU blur pipeline
> (multi-pass Gaussian frosted glass behind layer surfaces), and per-app
> frame budget tracking (commit-interval EMA, dirty-flag render scheduling).
> All three F3 pillars — animations, blur, frame budgets — are now in place.
>
> **F4 GPU support in progress.** Runtime GPU vendor detection via
> `glGetString(GL_RENDERER)`, automatic NVIDIA/VM quirk application
> (`WLR_NO_HARDWARE_CURSORS`), GPU vendor enum (AMD, Intel, NVIDIA,
> Qualcomm, Mali, virtio, VMware). `docs/HARDWARE_MATRIX.md` documents
> the full GPU/driver/input compatibility matrix.
>
> **F4 security hardening applied.** VT switch blocked during session lock,
> keyboard events not forwarded during lock, layer-shell surfaces rejected
> during lock, keyboard/pointer focus revoked on lock activation, startup
> command hardened (fork error handling, `_exit()` on exec failure,
> `ARVIT_NO_SHELL` for shell-free execution), per-client view limit
> (`ARVIT_MAX_VIEWS=128`).
>
> **F4 touch/gesture support added.** Touchscreen input handling
> (`wl_touch` down/up/motion/cancel/frame with layout coordinate
> conversion), touchpad gesture forwarding (swipe/pinch/hold via
> `zwp_pointer_gestures_v1`), `WL_SEAT_CAPABILITY_TOUCH` dynamic
> capability. Tablet (pen/stylus) deferred to future work.

---

## Table of Contents

- [1. One Clarification: Compositor = Display Server](#1-one-clarification-compositor--display-server)
- [2. Route Decision](#2-route-decision)
- [3. Target Architecture](#3-target-architecture)
- [4. Protocol Scope (MVP → Full)](#4-protocol-scope-mvp--full)
- [5. Phases & Acceptance Criteria](#5-phases--acceptance-criteria)
- [6. Effort & Risk Analysis](#6-effort--risk-analysis)
- [7. Repository Impact](#7-repository-impact)
- [8. Standing Rule: Arvit Is the Sole Compositor](#8-standing-rule-arvit-is-the-sole-compositor)

---

## 1. One Clarification: Compositor = Display Server

On Wayland there is no separate "display server + compositor" pair as on X11.
**The compositor IS the display server**: it owns DRM/KMS modesetting, input
(libinput), GPU buffers (GBM/EGL), and speaks the Wayland protocols to clients.
So "Arvit" is a single component: a Wayland compositor / display server that
hosts Vitre as its shell client.

## 2. Route Decision

| Route | What it means | Verdict |
| :--- | :--- | :--- |
| **A. wlroots-based Arvit (C)** | Own compositor built on `wlroots` (same foundation as labwc, Sway). We own policy (keys, outputs, animations); wlroots owns DRM, input, protocols plumbing. | **Recommended.** 10–100× less work than from-scratch, full control where it matters. A labwc fork or a `tinywl`-style minimal base are both valid starting points. |
| B. QtWayland C++ compositor | `QtWaylandCompositor` module in C++/Qt, Vitre shell stays Python. Nicer Qt integration, but same protocol long-tail as A and a second toolchain to maintain. | Backup option. Revisit if deep Qt scene-graph integration becomes a hard requirement. |
| C. From-scratch (no wlroots) | Own DRM/KMS, GBM/EGL, libinput, xkbcommon, every protocol, Xwayland. | **Ruled out.** Team-scale, multi-year work (NVIDIA quirks alone are a project). Nothing in our pain list requires it. |
| D. Python compositor | `pywayland`-style compositor hosting real clients. | Ruled out. GC pauses + GIL on the input/frame path; no production precedent. |

Why A solves our actual pains: Alt+Tab can never be intercepted again (no
competing compositor keymap), output policy is ours (VM auto-follow without
`wlr-randr` hacks), and blur/animation can move to the GPU over time.

## 3. Target Architecture

```
┌────────────────────────────────────────────────────────────┐
│ Arvit (C, wlroots) — display server + compositor           │
│  key policy • output policy • scene-graph • blur/effects   │
│  app windows: stacking, focus, workspaces, move, resize    │
│  Xwayland rootful (later phases)                           │
└───────────────┬────────────────────────────────────────────┘
                │ Wayland protocols (xdg-shell, layer-shell, …
┌───────────────↓──────────────┐  ┌──────────────────────────┐
│ Vitre Shell (PySide6)        │  │ Vitre Apps (PySide6)     │
│  layer-shell client:         │  │  xdg-shell clients:      │
│  panels, dock, launcher,     │  │  terminal, files,        │
│  Alt+Tab, OSD                │  │  settings, mail,         │
│  (arvit.sock →               │  │  photos…                 │
│   FOCUS/CLOSE/MINIMIZE/      │  │  one OS process each     │
│   RESTORE/WORKSPACE)         │  │                          │
└──────────────────────────────┘  └──────────────────────────┘
```

Vitre stays Python/Qt. Arvit is a C component that replaced labwc in
`vitre-session`'s candidate list. Two channels connect the shell to it:

1. **Standard Wayland** — `xdg-shell` for application windows, `wlr-layer-shell`
   for panels and dock, `wl-seat` for input, `wlr-screencopy` for thumbnails.
2. **The Arvit control socket** — a small line-based Unix socket at
   `$XDG_RUNTIME_DIR/arvit.sock` (fallback `/tmp/arvit.sock`) that lets the shell
   *drive* compositor-owned windows it cannot address over Wayland itself. This
   exists specifically because the applications are top-level clients.

### Control Socket Commands

The protocol is newline-delimited ASCII with a 512-byte line limit. Window ids
are the `%p` view pointers returned by `WINDOWS`.

| Command | Purpose | Caller |
| :--- | :--- | :--- |
| `PING` / `WINDOWS` / `WORKSPACES` / `VIEWSTATE` | Health probe and JSON state dumps | shell, diagnostics |
| `BIND:<token>:<id>` / `UNBIND:<token>` | Associate a launch token with a mapped view | `toplevel_apps.py` |
| `FOCUS:<id>` / `CLOSE:<id>` | Raise or destroy a window | `external_windows.py` |
| `MINIMIZE:<id>` / `RESTORE:<id>` / `TOGGLE_MIN:<id>` | Visibility control | `external_windows.py` |
| `MAXIMIZE:<id>` / `RESTORE_SIZE:<id>` / `TOGGLE_MAX:<id>` | Size control | shell |
| `BEGINMOVE:<token>` / `POS:<token>` | Interactive move (client-initiated drag) | `core/window_move.py` |
| `WORKSPACE:<n>` / `TAG:<id>:<ws>` | Workspace switching and assignment | `workspace_service.py` |
| `WORKAREA:x,y,w,h` | Panel-aware usable area | `workspace_service.py` |
| `THUMB:<view>:<w>x<h>` | Live thumbnail PNG for dock previews | `external_windows.py` |
| `OVERLAY:<0\|1\|2>` / `OVERLAY:?` | Raise/drop the shell surface above the apps | `main.py` |
| `CURSOR:<theme>:<size>` | Hardware cursor theming | `cursor_service.py` |

`WINDOWS` reports `focused`, `maximized` and the `x`/`y`/`width`/`height` of
each view alongside its id and title: focus and geometry are properties of the
compositor, and the shell needs both (dock highlight, window previews).

### Why Shell Menus Need OVERLAY

The shell draws its entire UI — panels, dock, launcher, quick settings, the
Alt+Tab switcher — as child widgets of one desktop surface, and the compositor
keeps that surface at the bottom of the view stack. Everything the shell shows
is therefore drawn *under* the application windows.

`OVERLAY` has two modes on top of "off":

| Mode | Used by | Applications |
| :--- | :--- | :--- |
| `1` | launcher, panel flyouts, Alt+Tab, notification centre | hidden; the shell takes the keyboard |
| `2` | dock window preview | stay exactly where they are, shell draws over them |

Mode 1 is modal: the windows it hid are tagged `overlay_hidden` on the view
and restored when the overlay closes — windows the user had already minimized
stay minimized, and windows tagged to another workspace are left alone
(restoring one would drag it onto the active workspace). A window that maps
while the overlay is up is tagged and hidden too, so the launcher cannot punch
a new window through the menu that is still animating out.

Mode 2 is a peek. The shell makes its desktop surface see-through and hides the
wallpaper, so the application windows show through the parts of the surface
that are empty while the dock, the panels and the preview popup draw over them.
It does not take the keyboard: the user is still working in that application.
Focusing any window re-raises the shell surface afterwards, otherwise the
application that just gained focus would cover the popup previewing it.

`WINDOWS` also omits xdg popups, and the shell drops its own surfaces by app
id, so menus and dialogs do not each get a taskbar entry.

### Why Apps Cannot Move Themselves

Under Wayland a client has no privileged way to reposition its own surface —
that is the compositor's job. So the interaction is inverted: the user drags the
app's title bar, the app sends `BEGINMOVE:<token>`, and the compositor follows
with `POS:<token>` until the drag ends. `src/vitre_shell/core/window_move.py`
wraps this in `install_titlebar_drag(widget)`, which each top-level app calls
from its window constructor. The `token` is minted per launch by
`toplevel_apps.launch()` and injected as `VITRE_WINDOW_TOKEN`, so concurrent
instances of the same app stay distinguishable.

## 4. Protocol Scope (MVP → Full)

MVP (usable daily driver for us):
`xdg-shell` (toplevels, popups), `wlr-layer-shell` (panels/dock/launcher),
`xdg-output`, `wl-seat` (keyboard/pointer), `wl-shm` + `linux-dmabuf` (buffers),
`xdg-decoration` (server-side-mode negotiate → Vitre draws its own).

Later: `wlr-screencopy` (screenshots/thumbnails), `ext-idle-notify`
(lock/idle), `input-method` (IME/CJK), tablet, full Xwayland (X11 legacy apps),
multi-GPU / hotplug robustness.

## 5. Phases & Acceptance Criteria

- **F0 — Decision spike (done via this doc).** Exit: route A confirmed.
- **F1 — Arvit MVP.** Minimal wlroots compositor (or labwc fork): single
  output, keyboard/pointer, launches `vitre-session`, Vitre owns Alt+Tab by
  construction, VM window resize tracked. Packaged as `arvit` `.deb`,
  first candidate in `vitre-session` (at the time, labwc was kept as a
  fallback — superseded by the standing rule in §8).
  *Accept: ISO boots to Vitre on Arvit in QEMU + VirtualBox; no `wlr-randr` workaround needed; Alt+Tab never escapes to a foreign switcher.*
- **F2 — Parity.** Multi-output, per-output scale, Xwayland, session
  lock/idle, output hotplug, crash-to-fallback (compositor crash returns to
  login, never a black freeze).
  *Accept: dual-monitor + X11 app (e.g. legacy toolkit) work; unplug/replug survives.*
- **F3 — Signature.** GPU-side blur behind shell surfaces, compositor-driven
  window open/close animations, per-app frame budgets.
  *Accept: probe + manual checklist (TESTING.md §7) green on bare metal and VM.*
- **F4 — Hardware matrix & hardening.** NVIDIA (proprietary + NVK), AMD/Intel
  dGPU+iGPU, touchpads/tablets, security review (client isolation, no shell
  escapes), wlroots version-tracking policy.
  *Accept: documented matrix green; fuzz/negative protocol tests pass.*

## 6. Effort & Risk Analysis

Honest solo-developer, part-time ranges (assume wlroots familiarity is built
along the way, not present on day one):

| Phase | Estimate | Biggest unknown |
| :--- | :--- | :--- |
| F1 MVP | 2–4 months | wlroots scene-graph + output setup learning curve |
| F2 Parity | 3–6 months | Xwayland + hotplug edge cases |
| F3 Signature | 2–3 months | Effect pipeline without regressing VM fluidity |
| F4 Matrix/hardening | ongoing | NVIDIA behavior, wlroots API churn |

Risks and mitigations:

1. **Compositor crash = session loss.** Mitigation: watchdog in
   `vitre-session` (already crash-counts) + F2 crash-to-login fallback.
2. **wlroots API churn.** Mitigation: pin to Debian Trixie `wlroots`
   version; upgrade on our schedule, not upstream's.
3. **NVIDIA.** Mitigation: F4 gate — Nouveau/NVK first, proprietary driver
   explicitly in the matrix before claiming support.
4. **Maintenance burden.** A compositor is a forever-component. Mitigation:
   keep the Arvit policy layer thin; push generic fixes upstream to wlroots.
   (The labwc fallback assumed here was later removed — see §8.)
5. **Security.** A display server is a trust boundary. Mitigation: F4 review;
   no custom privileged protocols in F1–F2.

## 7. Repository Impact

- New: `arvit/` (C source, Meson build), `config/wayland/arvit/` (Arvit
  config + autostart hook), `debian/` entry or `arvit/` packaging for the
  `arvit` `.deb`.
- Modified: `config/wayland/vitre-session` (Arvit first candidate),
  `build-iso/package-list.chroot` (add `arvit`; the labwc fallback entry was
   later dropped),
  `docs/TESTING.md` §7 (Arvit matrix rows), this roadmap.
- Unchanged: Vitre shell language; layer-shell contract. The shell additionally
  depends on the control socket (see §3) to drive top-level app windows.

## 8. Standing Rule: Arvit Is the Sole Compositor

Arvit is now the sole compositor. `labwc` has been removed from the
fallback chain, build scripts, package dependencies, and UI strings.
`vitre-session` sets `CANDIDATES="arvit"` and falls back only to Xvfb + X11 if
Wayland cannot start at all. The former labwc configuration lives in
`backup/labwc-config-backup/` for historical reference.
