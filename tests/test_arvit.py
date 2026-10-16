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

    # --- F5 workspace (virtual desktop) markers ---

    def test_f5_workspace_module_exists(self):
        ws = ARVIT_DIR / "workspace.c"
        self.assertTrue(ws.is_file(), "arvit/workspace.c missing")
        self.assertIn("workspace.c", self.meson)

    def test_f5_workspace_api_surface(self):
        self.assertIn("view_init_workspace", self.src)
        self.assertIn("view_visible_on_active_workspace", self.src)
        self.assertIn("workspace_set_active", self.src)
        self.assertIn("workspace_move_view", self.src)
        self.assertIn("workspace_view_count", self.src)
        self.assertIn("ARVIT_MAX_WORKSPACES", self.src)

    def test_f5_workspace_hides_via_scene_node(self):
        """Hidden windows are disabled in the scene graph, never unmapped:
        unmapping would destroy the client buffer and force a re-map."""
        self.assertIn("wlr_scene_node_set_enabled", self.src)

    def test_f5_desktop_never_hidden_by_workspace(self):
        """Regression: the shell's Desktop surface hosts the wallpaper, panel,
        dock and every embedded window. Treating it as an ordinary view made a
        workspace switch disable its scene node, blanking the screen to a bare
        cursor. It must stay enabled on every workspace, stay focusable, and
        reject TAG requests."""
        ws_src = (ARVIT_DIR / "workspace.c").read_text(encoding="utf-8")

        # view_apply_visibility must force the desktop visible.
        apply_fn = ws_src.split("static void view_apply_visibility")[1]
        apply_fn = apply_fn.split("\n}")[0]
        self.assertIn("view_is_desktop", apply_fn)
        self.assertIn("wlr_scene_node_set_enabled(&view->tree->node, true)",
                      apply_fn)

        # ...and the shared visibility predicate must agree, so focus and
        # hit-testing keep reaching the desktop on non-zero workspaces.
        vis_fn = ws_src.split("bool view_visible_on_active_workspace")[1]
        vis_fn = vis_fn.split("\n}")[0]
        self.assertIn("view_is_desktop", vis_fn)

        # Tagging the desktop must be rejected.
        move_fn = ws_src.split("bool workspace_move_view")[1]
        move_fn = move_fn.split("\n}")[0]
        self.assertIn("view_is_desktop", move_fn)

        # Window counts must exclude the desktop so dock indicators stay sane.
        count_fn = ws_src.split("int workspace_view_count")[1]
        count_fn = count_fn.split("\n}")[0]
        self.assertIn("view_is_desktop", count_fn)

    def test_f5_workspace_control_socket_commands(self):
        # The socket protocol lives in control.c, which is not part of the
        # concatenated ARVIT_SOURCES blob.
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        self.assertIn("WORKSPACE:", control_c)
        self.assertIn("TAG:", control_c)
        self.assertIn("workspace_set_active", control_c)
        self.assertIn("workspace_move_view", control_c)
        # WINDOWS entries must carry the workspace tag so the shell can
        # filter Alt+Tab and dock previews per workspace.
        self.assertIn(r'\"workspace\":%d', control_c)

    def test_f5_workspace_applied_to_hit_testing_and_focus(self):
        """Hit-testing bypasses the scene graph, so it must filter explicitly."""
        self.assertIn("view_visible_on_active_workspace", self.src)

    # --- minimize support markers ---

    def test_minimize_state_on_view(self):
        self.assertIn("minimized", self.src)
        self.assertIn("view_is_visible", self.src)

    def test_minimize_never_unmaps_the_client(self):
        """Wayland has no minimize protocol. The client must stay mapped with
        its buffer intact; minimize hides the scene node. Unmapping would
        destroy the buffer and force the client to re-map and redraw."""
        ws_src = (ARVIT_DIR / "workspace.c").read_text(encoding="utf-8")
        min_fn = ws_src.split("bool view_set_minimized")[1].split("\n\nbool view_toggle")[0]
        self.assertIn("wlr_scene_node_set_enabled", min_fn)
        for forbidden in ("wlr_xdg_toplevel_send_close",
                          "wlr_surface_",
                          "unmap"):
            self.assertNotIn(forbidden, min_fn,
                             f"minimize must not {forbidden}")

    def test_minimize_revokes_focus(self):
        ws_src = (ARVIT_DIR / "workspace.c").read_text(encoding="utf-8")
        min_fn = ws_src.split("bool view_set_minimized")[1].split("\n\nbool view_toggle")[0]
        self.assertIn("wlr_seat_keyboard_clear_focus", min_fn)
        self.assertIn("focus_topmost", min_fn)

    def test_restore_pulls_window_to_active_workspace(self):
        """Restoring a window that lives on another workspace must bring it
        to the current one, otherwise the user restores it into thin air."""
        ws_src = (ARVIT_DIR / "workspace.c").read_text(encoding="utf-8")
        min_fn = ws_src.split("bool view_set_minimized")[1].split("\n\nbool view_toggle")[0]
        self.assertIn("view->workspace = server->active_workspace", min_fn)

    def test_desktop_cannot_be_minimized(self):
        ws_src = (ARVIT_DIR / "workspace.c").read_text(encoding="utf-8")
        min_fn = ws_src.split("bool view_set_minimized")[1].split("\n\nbool view_toggle")[0]
        self.assertIn("view_is_desktop", min_fn)

    def test_minimize_control_socket_commands(self):
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        for cmd in ("MINIMIZE:", "RESTORE:", "TOGGLE_MIN:"):
            self.assertIn(cmd, control_c)
        self.assertIn("view_set_minimized", control_c)
        self.assertIn("view_toggle_minimized", control_c)
        # The shell needs the flag to drive dock indicators.
        self.assertIn(r'\"minimized\":%s', control_c)

    def test_minimize_handled_from_client_request(self):
        """xdg_toplevel.request_minimize lets a client ask to be minimized."""
        xdg_src = (ARVIT_DIR / "xdg.c").read_text(encoding="utf-8")
        self.assertIn("events.request_minimize", xdg_src)
        self.assertIn("xdg_toplevel_request_minimize", xdg_src)

    def test_minimize_excluded_from_focus_and_hit_testing(self):
        self.assertIn("view_is_visible", self.src)

    # --- maximize / work area markers ---

    def test_maximize_remembers_geometry(self):
        """Restore-from-maximize is impossible unless the compositor keeps the
        pre-maximize geometry; resetting to size 0 makes the client choose."""
        core = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        save_fn = core.split("static void view_save_geometry")[1].split("\n\nbool view_set_maximized")[0]
        self.assertIn("saved_width", save_fn)
        self.assertIn("saved_height", save_fn)
        self.assertIn("has_saved_geometry", save_fn)

        max_fn = core.split("bool view_set_maximized")[1].split("\n\nbool view_toggle_maximized")[0]
        self.assertIn("saved_width", max_fn)
        self.assertIn("saved_height", max_fn)
        self.assertIn("wlr_xdg_toplevel_set_maximized", max_fn)

    def test_maximize_uses_work_area(self):
        self.assertIn("size_view_to_work_area", self.src)
        self.assertIn("work_area", self.src)

    def test_work_area_sanitised(self):
        """A stale or malformed report must never yield a zero-sized window."""
        core = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        fn = core.split("void size_view_to_work_area")[1].split("\n\n/* Records")[0]
        self.assertIn("server->work_area.valid", fn)
        self.assertIn("<=", fn)  # clamped against the output size

    def test_work_area_control_command(self):
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        self.assertIn("WORKAREA:", control_c)
        self.assertIn("workspace_set_work_area", control_c)
        for cmd in ("MAXIMIZE:", "RESTORE_SIZE:", "TOGGLE_MAX:"):
            self.assertIn(cmd, control_c)

    def test_desktop_cannot_be_maximized(self):
        core = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        fn = core.split("bool view_set_maximized")[1].split("\n\nbool view_toggle_maximized")[0]
        self.assertIn("view_is_desktop", fn)

    def test_fullscreen_ignores_work_area(self):
        """Fullscreen must cover panels; only maximize respects the work area."""
        xdg_src = (ARVIT_DIR / "xdg.c").read_text(encoding="utf-8")
        fs = xdg_src.split("static void xdg_toplevel_request_fullscreen")[1].split("\n\n")[0]
        self.assertIn("size_view_to_output", fs)
        self.assertNotIn("size_view_to_work_area", fs)

    # --- F6 interactive move markers ---

    def test_f6_move_module_exists(self):
        self.assertTrue((ARVIT_DIR / "move.c").is_file(), "arvit/move.c missing")
        self.assertIn("move.c", self.meson)

    def test_f6_token_bindings(self):
        self.assertIn("move_bind_token", self.src)
        self.assertIn("move_lookup_token", self.src)
        self.assertIn("move_unbind_token", self.src)
        self.assertIn("move_begin", self.src)
        self.assertIn("ARVIT_MOVE_TOKEN_MAX", self.src)

    def test_f6_move_requires_pointer_over_window(self):
        """Without this a replayed IPC message could yank a window across the
        screen while the pointer is somewhere else entirely."""
        move_src = (ARVIT_DIR / "move.c").read_text(encoding="utf-8")
        fn = move_src.split("bool move_begin")[1]
        self.assertIn("pointer_state.focused_surface", fn)
        self.assertIn("wlr_surface_get_root_surface", fn)

    def test_f6_desktop_is_not_movable(self):
        move_src = (ARVIT_DIR / "move.c").read_text(encoding="utf-8")
        fn = move_src.split("bool move_begin")[1]
        self.assertIn("view_is_desktop", fn)

    def test_f6_control_socket_commands(self):
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        for cmd in ("BIND:", "UNBIND:", "BEGINMOVE:", "POS:"):
            self.assertIn(cmd, control_c)
        # strncmp must compare the literal's own length, otherwise the NUL
        # terminator is compared against the next command character and every
        # match silently fails ("unknown command" at runtime).
        self.assertIn('strncmp(buf, "BIND:", 5)', control_c)
        self.assertIn('strncmp(buf, "UNBIND:", 7)', control_c)

    def test_f6_socket_replies_are_newline_terminated(self):
        """Clients read until they see a newline; an unterminated reply makes
        every request time out."""
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        self.assertIn(r'"%d,%d\n"', control_c)

    # --- shell overlay mode ---

    def test_overlay_command_is_wired(self):
        """OVERLAY:<0|1|2> reaches shell_overlay_set()."""
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        self.assertIn('strncmp(buf, "OVERLAY:", 8)', control_c)
        self.assertIn("shell_overlay_set(server, mode)", control_c)
        self.assertIn('strcmp(buf, "OVERLAY:?")', control_c)

    def test_overlay_state_lives_on_the_server(self):
        arvit_h = (ARVIT_DIR / "arvit.h").read_text(encoding="utf-8")
        self.assertIn("int shell_overlay;", arvit_h)
        self.assertIn("struct arvit_view *overlay_saved_focus;", arvit_h)
        self.assertIn("bool overlay_hidden;", arvit_h)
        self.assertIn("int shell_overlay_set(struct arvit_server *server, int mode)", arvit_h)

    def test_overlay_hides_apps_and_raises_desktop(self):
        """The desktop surface must reach the top of the stack while the shell
        overlay is on, or the menu opens behind the applications."""
        core_c = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        fn = core_c.split("int shell_overlay_set")[1].split("\n}\n")[0]
        self.assertIn("overlay_hidden", fn)
        self.assertIn("view_set_minimized(to_hide[i], true)", fn)
        self.assertIn("wlr_scene_node_raise_to_top", fn)
        self.assertIn("wlr_scene_node_lower_to_bottom", fn)
        # focus_view must honour the mode instead of pinning the desktop down.
        focus_fn = core_c.split("void focus_view(")[1].split("\n}\n")[0]
        self.assertIn("server->shell_overlay", focus_fn)
        self.assertIn("wlr_scene_node_raise_to_top", focus_fn)

    def test_overlay_collects_windows_before_hiding_them(self):
        """Hiding a window focuses another one, and focus_view re-orders the
        view list: walking the list while mutating it would leave windows
        unhidden or revisit the same one."""
        core_c = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        fn = core_c.split("int shell_overlay_set")[1].split("\n}\n")[0]
        self.assertIn("to_hide[n_hide++] = view", fn)
        self.assertLess(fn.index("to_hide[n_hide++] = view"),
                        fn.index("view_set_minimized(to_hide[i], true)"))
        self.assertIn("to_restore[n_restore++] = view", fn)
        self.assertLess(fn.index("to_restore[n_restore++] = view"),
                        fn.index("view_set_minimized(to_restore[i], false)"))

    def test_peek_mode_keeps_the_applications(self):
        """A dock window preview draws its cards over the windows it previews;
        hiding them (mode 1) would make the peek pointless."""
        core_c = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        fn = core_c.split("int shell_overlay_set")[1].split("\n}\n")[0]
        # The only place windows are hidden is the mode 1 branch.
        self.assertEqual(fn.count("view_set_minimized(to_hide[i], true)"), 1)
        guard = fn.split("view_set_minimized(to_hide[i], true)")[0]
        self.assertIn("if (mode == 1) {", guard)
        # A peek must not steal the keyboard from the app the user is in.
        self.assertIn("if (mode == 1) {\n\t\t\tfocus_view(desktop", fn.replace("\r\n", "\n"))

    def test_raising_a_window_keeps_the_shell_on_top(self):
        """Focusing an application while the shell is raised must not push the
        desktop surface (and the preview popup on it) back down."""
        core_c = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        focus_fn = core_c.split("void focus_view(")[1].split("\n}\n")[0]
        self.assertIn("view_is_desktop", focus_fn)
        # desktop branch + app branch + the re-raise that follows it
        self.assertEqual(focus_fn.count("wlr_scene_node_raise_to_top"), 3)

    def test_overlay_skips_windows_of_other_workspaces(self):
        """Restoring a view pulls it onto the active workspace, so a window
        tagged elsewhere must never be hidden by the overlay."""
        core_c = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        fn = core_c.split("int shell_overlay_set")[1].split("\n}\n")[0]
        self.assertIn("!view_is_visible(view)", fn)

    def test_overlay_ignores_windows_opened_while_it_is_up(self):
        """The launcher can start an app before its menu finished animating
        out; that window must not punch through the shell surface."""
        xdg_c = (ARVIT_DIR / "xdg.c").read_text(encoding="utf-8")
        fn = xdg_c.split("static void view_handle_map")[1].split("\n}\n")[0]
        self.assertIn("shell_overlay", fn)
        self.assertIn("overlay_hidden", fn)

    def test_windows_report_focus_and_geometry(self):
        """The shell drives the dock highlight and window previews from the
        window list; both need data only the compositor has."""
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        block = control_c.split('strcmp(buf, "WINDOWS")')[1].split("\n\t}\n")[0]
        for field in ("focused", "maximized", "width", "height", "x", "y"):
            self.assertIn(f'\\"{field}\\"', block)
        self.assertIn("server->focused_view == view", block)

    def test_windows_omits_popup_surfaces(self):
        """Menus and tooltips are xdg popups: a dock entry per context menu
        would be nonsense."""
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        block = control_c.split('strcmp(buf, "WINDOWS")')[1].split("\n\t}\n")[0]
        self.assertTrue(
            "WLR_XDG_SURFACE_ROLE_POPUP" in block or "xdg_toplevel->popup" in block
        )

    def test_thumb_downscale_is_sampled(self):
        """Box-filtering every source pixel of a 4K window for a 168x104 card
        is hundreds of milliseconds of work inside the control handler — long
        enough to look like a frozen desktop."""
        thumb_c = (ARVIT_DIR / "thumb.c").read_text(encoding="utf-8")
        fn = thumb_c.split("static uint8_t *downscale_rgba")[1].split("\n}\n")[0]
        self.assertIn("step_x", fn)
        self.assertIn("step_y", fn)
        self.assertIn("max_pixels", thumb_c)

    def test_thumb_reply_is_not_truncated(self):
        """The control socket is non-blocking and ctrl_write() drops whatever
        does not fit, which for a ~70 kB PNG is most of the frame."""
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        self.assertIn("ctrl_write_blocking", control_c)
        self.assertIn("POLLOUT", control_c)
        # The old dropping writer must not be used for the frame any more.
        thumb = control_c.split('strncmp(buf, "THUMB:', 1)[1].split("\n\t}\n")[0]
        self.assertIn("ctrl_write_blocking(client_fd", thumb)
        self.assertNotIn("ctrl_write(client_fd, (const char *)png", thumb)

    def test_thumb_failures_are_logged(self):
        """When a preview falls back to the app icon, the compositor log has
        to say why: no buffer yet, or a format it cannot read back."""
        thumb_c = (ARVIT_DIR / "thumb.c").read_text(encoding="utf-8")
        self.assertIn("thumb: view %p has no buffer yet", thumb_c)
        self.assertIn("read-back of view %p", thumb_c)
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        self.assertIn("no thumbnail for view", control_c)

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

    def test_compositor_blur_control_protocol(self):
        """Verify arvit control.c handles BLUR: and BLUR_ALL: commands and WINDOWS reports blur."""
        control_c = (ARVIT_DIR / "control.c").read_text(encoding="utf-8")
        self.assertIn('strncmp(buf, "BLUR:", 5)', control_c)
        self.assertIn('strncmp(buf, "BLUR_ALL:", 9)', control_c)
        self.assertIn('\\"blur\\":%s', control_c)
        self.assertIn("view_set_blur", control_c)

    def test_compositor_blur_pipeline_in_core(self):
        """Verify arvit core.c and arvit.h declare and implement view_set_blur and blur capture."""
        arvit_h = (ARVIT_DIR / "arvit.h").read_text(encoding="utf-8")
        core_c = (ARVIT_DIR / "core.c").read_text(encoding="utf-8")
        blur_c = (ARVIT_DIR / "blur.c").read_text(encoding="utf-8")
        self.assertIn("view_set_blur", arvit_h)
        self.assertIn("view_is_blur_enabled", arvit_h)
        self.assertIn("view_set_blur", core_c)
        self.assertIn("view_is_blur_enabled", core_c)
        self.assertIn("arvit_blur_capture_begin", blur_c)
        self.assertIn("arvit_blur_render", blur_c)


if __name__ == "__main__":
    unittest.main(verbosity=2)
