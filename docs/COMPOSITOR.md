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
│  Xwayland rootful (later phases)                           │
└───────────────┬────────────────────────────────────────────┘
                │ Wayland protocols (xdg-shell, layer-shell, …)
┌───────────────▼────────────────────────────────────────────┐
│ Vitre Desktop (Python/PySide6, unchanged language)         │
│  layer-shell client: panels, dock, launcher, Alt+Tab, OSD  │
│  embedded apps via VitreWindowManager (as today)           │
└────────────────────────────────────────────────────────────┘
```

Vitre stays Python/Qt. Arvit is a new C component that replaces labwc in
`vitre-session`'s candidate list; the shell protocol between them is standard
Wayland (+ `wlr-layer-shell`), not custom IPC — so labwc remains a working
fallback at every phase.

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
  first candidate in `vitre-session`, labwc kept as fallback.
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
   keep the Arvit policy layer thin; push generic fixes upstream to wlroots;
   labwc fallback never removed.
5. **Security.** A display server is a trust boundary. Mitigation: F4 review;
   no custom privileged protocols in F1–F2.

## 7. Repository Impact

- New: `arvit/` (C source, Meson build), `config/wayland/arvit/` (Arvit
  config + autostart hook), `debian/` entry or `arvit/` packaging for the
  `arvit` `.deb`.
- Modified: `config/wayland/vitre-session` (Arvit first candidate),
  `build-iso/package-list.chroot` (add `arvit`, keep `labwc` fallback),
  `docs/TESTING.md` §7 (Arvit matrix rows), this roadmap.
- Unchanged: Vitre shell language and architecture; layer-shell contract.

## 8. Standing Rule: Arvit Is the Sole Compositor

Arvit is now the sole compositor. `labwc` has been removed from the
fallback chain, build scripts, package dependencies, and UI strings.
The `config/wayland/labwc/` directory is preserved in
`backup/labwc-config-backup/` for historical reference. sway/wayfire/weston
remain as last-resort fallbacks.
