#!/usr/bin/env python3
"""
Arvit compositor F1 MVP static tests (no compiler / Qt required).

Verifies the compositor source, session integration and packaging hooks:
- arvit/arvit.c exists and targets the wlroots 0.18 API surface
- no compositor-level window-switcher keybindings (Alt+Tab passes through)
- vitre-session tries arvit first with sway/wayfire fallback
- build.sh compiles Arvit non-fatally; build_arvit.py packages the .deb
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

ARVIT_DIR = PROJECT_ROOT / "arvit"
ARVIT_SOURCES = [
    ARVIT_DIR / "core.c",
    ARVIT_DIR / "input.c",
    ARVIT_DIR / "xdg.c",
    ARVIT_DIR / "layer.c",
    ARVIT_DIR / "lock.c",
    ARVIT_DIR / "anim.c",
    ARVIT_DIR / "gpu.c",
    ARVIT_DIR / "deco.c",
    ARVIT_DIR / "arvit.h",
]
MESON = ARVIT_DIR / "meson.build"
SESSION = PROJECT_ROOT / "config" / "wayland" / "vitre-session"
BUILD_SH = PROJECT_ROOT / "build-iso" / "build.sh"
BUILD_ARVIT = PROJECT_ROOT / "scripts" / "build_arvit.py"


class TestArvitMvp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Concatenate all split source files for marker tests.
        parts = []
        for f in ARVIT_SOURCES:
            if f.is_file():
                parts.append(f.read_text(encoding="utf-8"))
        cls.src = "\n".join(parts)
        cls.meson = MESON.read_text(encoding="utf-8")
        cls.session = SESSION.read_text(encoding="utf-8")
        cls.build_sh = BUILD_SH.read_text(encoding="utf-8")

    def test_sources_exist(self):
        for f in ARVIT_SOURCES:
            self.assertTrue(f.is_file(), f"{f.name} missing")
        self.assertTrue(MESON.is_file(), "arvit/meson.build missing")

    def test_wlroots_018_api_surface(self):
        for marker in (
            "wlr_backend_autocreate",
            "wl_display_add_socket_auto",
            "wlr_renderer_init_wl_display",
            "wlr_xdg_shell_create",
            "wlr_layer_shell_v1_create",
            "wlr_output_preferred_mode",
            "wlr_seat_create",
            "wlr_xdg_decoration_manager_v1_create",
            # 0.18 scene-graph rendering + state-based outputs + objects
            "wlr_scene_create",
            "wlr_scene_output_commit",
            "wlr_scene_xdg_surface_create",
            "wlr_output_commit_state",
            "wlr_output_state_set_enabled",
            "wlr_keyboard_from_input_device",
            "wlr_scene_output_send_frame_done",
            "wlr_renderer_autocreate",
            "wlr_allocator_autocreate",
            "wlr_output_init_render",
            "ARVIT_XDG_SHELL_VERSION",
        ):
            self.assertIn(marker, self.src, f"missing wlroots API use: {marker}")
        # Removed pre-0.18 APIs must not come back.
        for stale in (
            "wlr_renderer_begin",
            "wlr_render_texture_with_matrix",
            "wlr_output_attach_render",
            "wlr_output_render_software_cursors",
            "wlr_output_set_mode(",
            "wlr_output_enable(",
            "wlr_backend_get_renderer",
        ):
            self.assertNotIn(stale, self.src, f"stale API still used: {stale}")

    def test_no_compositor_window_switcher(self):
        # The compositor must never grab Alt+Tab: only Ctrl+Alt+Fx (VT).
        self.assertNotIn("XKB_KEY_Tab", self.src)
        self.assertNotIn("XKB_KEY_ISO_Left_Tab", self.src)
        self.assertIn("WLR_MODIFIER_CTRL", self.src)
        self.assertIn("XKB_KEY_F1", self.src)
        self.assertIn("wlr_session_change_vt", self.src)

    def test_no_forced_output_mode(self):
        # Preferred mode only; hardcoded mode values must not exist outside
        # comments describing the old (removed) forced-mode behavior.
        self.assertIn("wlr_output_preferred_mode", self.src)
        self.assertNotIn("wlr_output_set_custom_mode", self.src)
        for line in self.src.splitlines():
            if "1920x1080" in line or "1600x900" in line:
                self.assertTrue(
                    "forced" in line or "old" in line,
                    f"hardcoded mode outside explanatory comment: {line.strip()}",
                )

    def test_fullscreen_shell_honored(self):
        self.assertIn("request_fullscreen", self.src)
        self.assertIn("request_maximize", self.src)
        self.assertIn("wlr_xdg_toplevel_set_size", self.src)
        # 0.18 needs an explicit initial configure or clients never map
        # (labwc 0.8 pattern: schedule on initial_commit + scale notify).
        self.assertIn("wlr_xdg_surface_schedule_configure", self.src)
        self.assertIn("initial_commit", self.src)
        self.assertIn("wlr_fractional_scale_v1_notify_scale", self.src)
        # Map state comes straight from wlr_surface map/unmap signals.
        self.assertIn("events.map", self.src)
        self.assertIn("events.unmap", self.src)

    def test_startup_command_support(self):
        self.assertIn('"s:h"', self.src)
        self.assertIn("startup_cmd", self.src)
        self.assertIn("WAYLAND_DISPLAY", self.src)

    def test_meson_targets_wlroots_018(self):
        self.assertIn("wlroots-0.18", self.meson)
        self.assertIn("wayland-server", self.meson)
        self.assertIn("xkbcommon", self.meson)

    def test_xwayland_conditional_and_polled(self):
        # Xwayland compiles only when the headers provide it; map tracking
        # polls instead of guessing signal names.
        self.assertIn("ARVIT_HAVE_XWAYLAND", self.src)
        self.assertIn("xwayland_poll_views", self.src)
        self.assertNotIn("associate", self.src)
        self.assertIn("has_header_symbol", self.meson)

    def test_meson_generates_protocol_headers(self):
        # Debian omits generated protocol headers: meson must create them.
        self.assertIn("wayland-scanner", self.meson)
        self.assertIn("server-header", self.meson)
        self.assertIn("wayland-protocols", self.meson)
        self.assertIn("WLR_USE_UNSTABLE", self.meson)
        for xml in (
            "protocol/wlr-layer-shell-unstable-v1.xml",
            "protocol/wlr-data-control-unstable-v1.xml",
            "protocol/wlr-export-dmabuf-unstable-v1.xml",
            "protocol/wlr-screencopy-unstable-v1.xml",
        ):
            self.assertTrue(
                (PROJECT_ROOT / "arvit" / xml).is_file(),
                f"vendored protocol missing: {xml}",
            )
        # Legacy kde decoration manager is intentionally not advertised.
        self.assertNotIn("wlr_server_decoration_manager_create", self.src)

    def test_session_prefers_arvit_with_fallback(self):
        self.assertIn('CANDIDATES="arvit', self.session)
        self.assertIn("arvit -s", self.session)

    def test_build_sh_compiles_arvit_non_fatally(self):
        self.assertIn("ARVIT_SRC", self.build_sh)
        self.assertIn("meson setup build", self.build_sh)
        self.assertIn("usr/bin/arvit", self.build_sh)

    def test_build_arvit_packages_amd64_deb(self):
        text = BUILD_ARVIT.read_text(encoding="utf-8")
        self.assertIn('"arch": "amd64"', text)
        self.assertIn("build_package", text)

    # --- F2 parity markers ---

    def test_xwayland_support(self):
        for marker in (
            "wlr_xwayland_create",
            "wlr_xwayland_set_seat",
            "request_configure",
            "XCB_CONFIG_WINDOW",
            "override_redirect",
            "wlr_xwayland_surface_activate",
        ):
            self.assertIn(marker, self.src, f"missing Xwayland use: {marker}")

    def test_output_scale_and_hotplug(self):
        self.assertIn("ARVIT_SCALE", self.src)
        self.assertIn("wlr_output_state_set_scale", self.src)
        self.assertIn("wlr_output_layout_remove", self.src)

    def test_session_lock_and_idle(self):
        for marker in (
            "wlr_session_lock_manager_v1_create",
            "wlr_session_lock_v1_send_locked",
            "wlr_session_lock_surface_v1_configure",
            "wlr_idle_notifier_v1_create",
            "wlr_idle_inhibit_v1_create",
        ):
            self.assertIn(marker, self.src, f"missing lock/idle use: {marker}")

    def test_crash_to_fallback_accounting(self):
        self.assertIn(".vitre-session-crashes", self.session)
        self.assertIn("-ge 90", self.session)

    def test_meson_f2_deps(self):
        self.assertIn("xcb", self.meson)
        self.assertIn("xcb-icccm", self.meson)

    def test_arvit_deb_depends_xwayland(self):
        text = BUILD_ARVIT.read_text(encoding="utf-8")
        self.assertIn("xwayland", text)

    # --- F3 window animation markers ---

    def test_f3_animation_infrastructure(self):
        """F3: compositor-side open/close animation system exists."""
        for marker in (
            "arvit_anim",
            "ARVIT_ANIM_OPEN",
            "ARVIT_ANIM_CLOSE",
            "ARVIT_ANIM_NONE",
            "animation_tick",
            "animation_start_open",
            "animation_start_close",
            "ease_out_cubic",
            "wlr_scene_buffer_set_opacity",
            "wl_event_loop_add_timer",
            "ARVIT_ANIMATIONS",
        ):
            self.assertIn(marker, self.src, f"missing F3 animation: {marker}")

    def test_f3_animation_lifecycle_hooks(self):
        """F3: animations are triggered from view map/unmap/destroy."""
        self.assertIn("animation_start_open", self.src)
        # animation_start_open must be called inside view_handle_map
        in_map = False
        for line in self.src.splitlines():
            if "view_handle_map" in line and "static" in line:
                in_map = True
            elif in_map and line.strip().startswith("static"):
                in_map = False
            elif in_map and "animation_start_open" in line:
                break
        else:
            self.fail("animation_start_open not called in view_handle_map")

    def test_f3_animation_scene_buffer(self):
        """F3: scene_buffer pointer cached in arvit_view for opacity."""
        self.assertIn("scene_buffer", self.src)
        self.assertIn("view_resolve_scene_buffer", self.src)
        self.assertIn("find_scene_buffer", self.src)

    def test_f3_animation_config_defines(self):
        """F3: animation timing constants in config.h."""
        cfg = (PROJECT_ROOT / "arvit" / "config.h.in").read_text(
            encoding="utf-8"
        )
        for marker in (
            "ARVIT_ANIM_OPEN_MS",
            "ARVIT_ANIM_CLOSE_MS",
            "ARVIT_ANIM_FPS",
        ):
            self.assertIn(marker, cfg, f"missing config.h define: {marker}")

    # --- F3 GPU blur (frosted glass) markers ---

    def test_f3_blur_pipeline_exists(self):
        """F3: blur.h and blur.c source files exist."""
        self.assertTrue(
            (PROJECT_ROOT / "arvit" / "blur.h").is_file(),
            "arvit/blur.h missing",
        )
        self.assertTrue(
            (PROJECT_ROOT / "arvit" / "blur.c").is_file(),
            "arvit/blur.c missing",
        )

    def test_f3_blur_api_markers(self):
        """F3: blur pipeline API functions declared in blur.h."""
        blur_h = (PROJECT_ROOT / "arvit" / "blur.h").read_text(
            encoding="utf-8"
        )
        for marker in (
            "arvit_blur_create",
            "arvit_blur_destroy",
            "arvit_blur_enabled",
            "arvit_blur_capture_begin",
            "arvit_blur_render",
            "arvit_blur_capture_end",
        ):
            self.assertIn(marker, blur_h, f"missing blur API: {marker}")

    def test_f3_blur_gles2_implementation(self):
        """F3: blur.c contains GLES2 shader pipeline."""
        blur_c = (PROJECT_ROOT / "arvit" / "blur.c").read_text(
            encoding="utf-8"
        )
        for marker in (
            "glCreateProgram",
            "glCreateShader",
            "glGenFramebuffers",
            "glFramebufferTexture2D",
            "GL_VERTEX_SHADER",
            "GL_FRAGMENT_SHADER",
            "mediump float",
            "Gaussian",
        ):
            self.assertIn(marker, blur_c, f"missing GLES2 blur: {marker}")

    def test_f3_blur_layer_detection(self):
        """F3: compositor detects blur-enabled layers by namespace."""
        for ns in ("panel", "dock", "launcher", "notifications"):
            self.assertIn(f'"{ns}"', self.src,
                f"missing blur namespace: {ns}")

    def test_f3_blur_config_env_vars(self):
        """F3: ARVIT_BLUR, ARVIT_BLUR_RADIUS, ARVIT_BLUR_PASSES."""
        for env in ("ARVIT_BLUR", "ARVIT_BLUR_RADIUS", "ARVIT_BLUR_PASSES"):
            self.assertIn(env, self.src, f"missing env var: {env}")

    def test_f3_blur_meson_integration(self):
        """F3: meson.build includes blur.c and GLES2 deps."""
        self.assertIn("blur.c", self.meson)
        self.assertIn("glesv2", self.meson)
        self.assertIn("egl", self.meson)

    # --- F3 per-app frame budget markers ---

    def test_f3_frame_budget_tracking(self):
        """F3: frame_budget struct fields in arvit_view."""
        for field in (
            "last_commit_ns",
            "last_frame_ns",
            "commit_count",
            "frame_count",
            "avg_commit_ms",
            "dirty",
        ):
            self.assertIn(field, self.src,
                f"missing frame_budget field: {field}")

    def test_f3_frame_budget_commit_hook(self):
        """F3: view_handle_commit records commit timestamps."""
        self.assertIn("avg_commit_ms", self.src)
        self.assertIn("commit_count++", self.src)

    def test_f3_frame_budget_output_hook(self):
        """F3: output_frame updates per-view frame accounting."""
        self.assertIn("frame_count++", self.src)
        self.assertIn("commit_count = 0", self.src)

    def test_f3_frame_budget_env_var(self):
        """F3: ARVIT_FRAME_BUDGET env var support."""
        self.assertIn("ARVIT_FRAME_BUDGET", self.src)
        self.assertIn("frame_budget_enabled", self.src)

    # --- F4 hardware matrix markers ---

    def test_f4_gpu_vendor_enum(self):
        """F4: GPU vendor enum defined in compositor."""
        for vendor in ("ARVIT_GPU_UNKNOWN", "ARVIT_GPU_AMD", "ARVIT_GPU_INTEL",
                       "ARVIT_GPU_NVIDIA", "ARVIT_GPU_BOCHS_VIRTIO"):
            self.assertIn(vendor, self.src, f"missing GPU vendor: {vendor}")

    def test_f4_gpu_detection_function(self):
        """F4: arvit_detect_gpu function exists."""
        self.assertIn("arvit_detect_gpu", self.src)

    def test_f4_gpu_info_struct(self):
        """F4: GPU info struct with vendor fields."""
        self.assertIn("struct arvit_gpu_info", self.src)
        self.assertIn("vendor_name", self.src)
        self.assertIn("renderer_string", self.src)
        self.assertIn("needs_no_hw_cursor", self.src)

    def test_f4_nvidia_detection(self):
        """F4: NVIDIA GPU detected from renderer string."""
        self.assertIn("NVIDIA", self.src)
        self.assertIn("needs_no_hw_cursor", self.src)

    def test_f4_nvidia_quirk_auto_set(self):
        """F4: auto-sets WLR_NO_HARDWARE_CURSORS for NVIDIA."""
        self.assertIn("WLR_NO_HARDWARE_CURSORS", self.src)

    def test_f4_gl_renderer_detection(self):
        """F4: uses glGetString for GPU identification."""
        self.assertIn("glGetString", self.src)
        self.assertIn("GL_RENDERER", self.src)

    # --- F4 security hardening markers ---

    def test_f4_vt_switch_blocked_during_lock(self):
        """F4: VT switch is blocked while session is locked."""
        self.assertIn("server->locked", self.src)
        # handle_keybinding should check locked state before VT switch
        self.assertIn("wlr_session_change_vt", self.src)

    def test_f4_keyboard_blocked_during_lock(self):
        """F4: keyboard events not forwarded to clients during lock."""
        self.assertIn("server->locked", self.src)
        # keyboard_handle_key should return early when locked
        self.assertIn("wlr_seat_keyboard_notify_key", self.src)

    def test_f4_layer_shell_blocked_during_lock(self):
        """F4: layer-shell surfaces rejected during session lock."""
        self.assertIn("wlr_layer_surface_v1_destroy", self.src)
        self.assertIn("server->locked", self.src)

    def test_f4_startup_hardening(self):
        """F4: startup command uses fork/exec with error handling."""
        self.assertIn("fork()", self.src)
        self.assertIn("_exit(EXIT_FAILURE)", self.src)
        self.assertIn("strerror(errno)", self.src)

    def test_f4_no_shell_option(self):
        """F4: ARVIT_NO_SHELL env var for direct exec without shell."""
        self.assertIn("ARVIT_NO_SHELL", self.src)
        self.assertIn("execvp", self.src)

    def test_f4_max_views_limit(self):
        """F4: ARVIT_MAX_VIEWS limits concurrent surface count."""
        self.assertIn("ARVIT_MAX_VIEWS", self.src)
        self.assertIn("view_count", self.src)

    def test_f4_lock_focus_revocation(self):
        """F4: keyboard/pointer focus cleared when lock activates."""
        self.assertIn("wlr_seat_keyboard_clear_focus", self.src)
        self.assertIn("wlr_seat_pointer_clear_focus", self.src)

    # --- F4 touch/gesture support markers ---

    def test_f4_touch_device_handling(self):
        """F4: WLR_INPUT_DEVICE_TOUCH handled in server_new_input."""
        self.assertIn("WLR_INPUT_DEVICE_TOUCH", self.src)
        self.assertIn("has_touch", self.src)
        self.assertIn("WL_SEAT_CAPABILITY_TOUCH", self.src)

    def test_f4_touch_event_handlers(self):
        """F4: touch down/up/motion/cancel/frame handlers exist."""
        for handler in (
            "server_cursor_touch_down",
            "server_cursor_touch_up",
            "server_cursor_touch_motion",
            "server_cursor_touch_cancel",
            "server_cursor_touch_frame",
        ):
            self.assertIn(handler, self.src, f"missing: {handler}")

    def test_f4_touch_coordinate_conversion(self):
        """F4: touch uses wlr_cursor_absolute_to_layout_coords."""
        self.assertIn("wlr_cursor_absolute_to_layout_coords", self.src)
        self.assertIn("wlr_seat_touch_notify_down", self.src)
        self.assertIn("wlr_seat_touch_notify_motion", self.src)

    def test_f4_gesture_forwarding(self):
        """F4: swipe/pinch/hold gesture events forwarded to clients."""
        for handler in (
            "server_cursor_swipe_begin",
            "server_cursor_swipe_update",
            "server_cursor_swipe_end",
            "server_cursor_pinch_begin",
            "server_cursor_pinch_update",
            "server_cursor_pinch_end",
            "server_cursor_hold_begin",
            "server_cursor_hold_end",
        ):
            self.assertIn(handler, self.src, f"missing: {handler}")

    def test_f4_pointer_gestures_protocol(self):
        """F4: wlr_pointer_gestures_v1_create called in main."""
        self.assertIn("wlr_pointer_gestures_v1_create", self.src)
        self.assertIn("wlr_pointer_gestures_v1_send_swipe_begin", self.src)
        self.assertIn("wlr_pointer_gestures_v1_send_pinch_update", self.src)

    def test_f4_gesture_cursor_signals(self):
        """F4: cursor gesture signals wired (swipe/pinch/hold)."""
        for signal in (
            "cursor->events.swipe_begin",
            "cursor->events.pinch_begin",
            "cursor->events.hold_begin",
            "cursor->events.touch_down",
        ):
            self.assertIn(signal, self.src, f"missing signal: {signal}")

    # --- VM safeguards & session robustness ---

    def test_vm_safeguards_in_session(self):
        """Verify vitre-session has multi-layered VM detection and pixman/software fallback."""
        self.assertIn("WLR_RENDERER=pixman", self.session)
        self.assertIn("LIBGL_ALWAYS_SOFTWARE=1", self.session)
        self.assertIn("/sys/module/vmwgfx", self.session)
        self.assertIn("WLR_NO_HARDWARE_CURSORS=1", self.session)

    def test_vm_detection_in_core(self):
        """Verify arvit core.c has DMI/sysfs VM detection."""
        self.assertIn("/sys/class/dmi/id/product_name", self.src)
        self.assertIn("/sys/module/vmwgfx", self.src)
        self.assertIn("pixman", self.src)

    def test_autostart_vboxclient_guarded(self):
        """Verify autostart guards VBoxClient-all to only run under X11."""
        autostart_path = PROJECT_ROOT / "config" / "wayland" / "autostart"
        if autostart_path.is_file():
            content = autostart_path.read_text(encoding="utf-8")
            self.assertIn('[ -n "$DISPLAY" ]', content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
