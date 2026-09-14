# Arvit Hardware Compatibility Matrix

Status legend:
- **Green** — Tested, works out of the box
- **Yellow** — Works with known workarounds (env vars / config)
- **Red** — Known broken, not supported yet
- **Untested** — Not yet validated

## GPU Vendor Matrix

| GPU | Driver | Status | Notes |
|:---|:---|:---|:---|
| AMD (RDNA 1+) | AMDGPU (mesa) | Green | Default path; `wlr_renderer_autocreate` picks GLES2 |
| AMD (GCN) | AMDGPU (mesa) | Green | Same as RDNA |
| AMD (pre-GCN) | Radeon (mesa) | Yellow | May need `WLR_NO_HARDWARE_CURSORS=1` |
| Intel (Gen 9+) | i915 (mesa) | Green | Works natively; best laptop support |
| Intel (Gen 7-8) | i915 (mesa) | Green | Older Broadwell/Cherryview, works |
| NVIDIA (Turing+) | Nouveau | Yellow | Limited reclocking; `WLR_NO_HARDWARE_CURSORS=1` may be needed |
| NVIDIA (Turing+) | NVK (Vulkan) | Yellow | Experimental; `WLR_RENDERER=vulkan` |
| NVIDIA (Turing+) | Proprietary 535+ | Yellow | EGLStream path; `WLR_NO_HARDWARE_CURSORS=1` required |
| NVIDIA (pre-Turing) | Nouveau | Red | No reclocking; very slow |
| Qualcomm Adreno | Freedreno (mesa) | Untested | ARM targets; standard DRM/KMS path |
| ARM Mali | Panfrost (mesa) | Untested | ARM targets; standard DRM/KMS path |
| VirtualBox | VMSVGA | Green | `WLR_RENDERER=pixman` in VMs; software fallback |
| QEMU | virtio-gpu | Green | `WLR_RENDERER=pixman` or `llvmpipe` |
| VMware | vmwgfx | Yellow | May need `WLR_NO_HARDWARE_CURSORS=1` |

## Renderer Selection

Arvit uses `wlr_renderer_autocreate()` which selects:

1. **GLES2** (default on real hardware) — Full feature set including blur
2. **Vulkan** (if available and `WLR_RENDERER=vulkan`) — Experimental
3. **Pixman** (software, fallback or `WLR_RENDERER=pixman`) — No blur

### Environment Variables

| Variable | Values | Default | Effect |
|:---|:---|:---|:---|
| `WLR_RENDERER` | `gles2`, `vulkan`, `pixman` | auto | Force renderer backend |
| `WLR_NO_HARDWARE_CURSORS` | `0`, `1` | `0` | Disable HW cursor planes (NVIDIA/VM fix) |
| `WLR_RENDERER_ALLOW_SOFTWARE` | `0`, `1` | `0` | Allow software renderer fallback |
| `LIBGL_ALWAYS_SOFTWARE` | `0`, `1` | `0` | Force Mesa software rendering |
| `ARVIT_SCALE` | `1.0`–`3.0` | `1.0` | Per-output scale factor |
| `ARVIT_BLUR` | `on`, `off` | `on` | GPU blur pipeline toggle |
| `ARVIT_ANIMATIONS` | `on`, `off` | `on` | Window animations toggle |
| `ARVIT_FRAME_BUDGET` | `on`, `off` | `on` | Per-app frame tracking |

## Multi-GPU

| Scenario | Status | Notes |
|:---|:---|:---|
| Single GPU (any vendor) | Green | Standard DRM/KMS path |
| dGPU + iGPU (hybrid) | Yellow | Needs `WLR_DRM_DEVICES` or automatic enumeration |
| eGPU (Thunderbolt) | Untested | Hotplug supported via output hotplug listener |
| NVIDIA Optimus | Yellow | iGPU renders, dGPU offloads; needs env var tuning |

## Input Devices

| Device | Status | Notes |
|:---|:---|:---|
| Mouse (USB/PS2) | Green | Standard pointer via libinput |
| Touchpad (basic) | Green | Works as pointer device |
| Touchpad (gestures) | Green | `zwp_pointer_gestures_v1` — swipe/pinch/hold forwarded to clients |
| Touchscreen | Green | `wl_touch` — down/up/motion/cancel/frame with layout coordinate conversion |
| Tablet (pen/stylus) | Red | `wlr_tablet_v2` not implemented (protocol header issue; deferred) |
| Trackball | Green | Standard pointer |
| Gamepad | Red | Not implemented |

## Testing Commands

```bash
# Check GPU info
glxinfo | grep "OpenGL vendor"
vulkaninfo | grep "vendorName"

# Check wlroots renderer
WLR_RENDERER=gles2 arvit -s /usr/bin/vitre-session

# Force software rendering (VMs)
WLR_RENDERER=pixman WLR_NO_HARDWARE_CURSORS=1 arvit -s /usr/bin/vitre-session

# Check for NVIDIA
lspci | grep -i nvidia
cat /proc/driver/nvidia/version
```
