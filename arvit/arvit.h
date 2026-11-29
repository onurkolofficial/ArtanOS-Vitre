/*
 * arvit.h — Shared header for the Arvit compositor modules.
 *
 * Contains all struct/enum definitions and cross-module function
 * declarations. Every .c module includes this header.
 */
#ifndef ARVIT_H
#define ARVIT_H

#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#ifndef _DEFAULT_SOURCE
#define _DEFAULT_SOURCE 1
#endif
#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <time.h>
#include <wayland-server-core.h>
#include <linux/input-event-codes.h>
#include <xkbcommon/xkbcommon.h>

#include <wlr/backend.h>
#include <wlr/backend/session.h>
#include <wlr/render/allocator.h>
#include <wlr/render/wlr_renderer.h>
#include <wlr/render/pixman.h>
#include <wlr/types/wlr_compositor.h>
#include <wlr/types/wlr_cursor.h>
#include <wlr/types/wlr_data_control_v1.h>
#include <wlr/types/wlr_data_device.h>
#include <wlr/types/wlr_export_dmabuf_v1.h>
#include <wlr/types/wlr_fractional_scale_v1.h>
#include <wlr/types/wlr_input_device.h>
#include <wlr/types/wlr_keyboard.h>
#include <wlr/types/wlr_layer_shell_v1.h>
#include <wlr/types/wlr_output.h>
#include <wlr/types/wlr_output_layout.h>
#include <wlr/types/wlr_output_management_v1.h>
#include <wlr/types/wlr_pointer.h>
#include <wlr/types/wlr_presentation_time.h>
#include <wlr/types/wlr_primary_selection_v1.h>
#include <wlr/types/wlr_scene.h>
#include <wlr/types/wlr_screencopy_v1.h>
#include <wlr/types/wlr_seat.h>
#include <wlr/types/wlr_single_pixel_buffer_v1.h>
#include <wlr/types/wlr_subcompositor.h>
#include <wlr/types/wlr_viewporter.h>
#include <wlr/types/wlr_session_lock_v1.h>
#include <wlr/types/wlr_idle_notify_v1.h>
#include <wlr/types/wlr_idle_inhibit_v1.h>
#include <wlr/types/wlr_xcursor_manager.h>
#include <wlr/types/wlr_xdg_decoration_v1.h>
#include <wlr/types/wlr_xdg_output_v1.h>
#include <wlr/types/wlr_xdg_shell.h>
#include <wlr/util/edges.h>
#include <wlr/util/log.h>

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
#include <wlr/xwayland.h>
#include <xcb/xproto.h>
#define ARVIT_HAVE_XWAYLAND 1
#else
#define ARVIT_HAVE_XWAYLAND 0
#endif

#include "config.h"
#include "blur.h"

/* F4: Touch and gesture support. */
#include <wlr/types/wlr_touch.h>
#include <wlr/types/wlr_pointer_gestures_v1.h>

/* Protocol versions. */
#ifndef ARVIT_WL_COMPOSITOR_VERSION
#define ARVIT_WL_COMPOSITOR_VERSION 6
#endif
#ifndef ARVIT_XDG_SHELL_VERSION
#define ARVIT_XDG_SHELL_VERSION 3
#endif
#ifndef ARVIT_LAYER_SHELL_VERSION
#define ARVIT_LAYER_SHELL_VERSION 4
#endif

/* F4: per-client resource limits. */
#ifndef ARVIT_MAX_VIEWS
#define ARVIT_MAX_VIEWS 128
#endif

/* F5: workspace (virtual desktop) count. */
#ifndef ARVIT_MAX_WORKSPACES
#define ARVIT_MAX_WORKSPACES 4
#endif

/* F6: token -> view binding for interactive window moves.
 *
 * Wayland clients cannot ask to be moved: xdg-shell has no such request and
 * Qt exposes no way to send one. The shell therefore hands each app process
 * a launch token, binds it to the window the app opened, and the app asks the
 * compositor to start an interactive move by quoting that token.
 */
#define ARVIT_MOVE_TOKEN_MAX 64
#define ARVIT_MOVE_TOKEN_LEN 48

struct arvit_move_binding {
	char token[ARVIT_MOVE_TOKEN_LEN];
	struct arvit_view *view;
};

/* ------------------------------------------------------------------ */
/* Enums                                                              */
/* ------------------------------------------------------------------ */

enum arvit_cursor_mode {
	ARVIT_CURSOR_PASSTHROUGH,
	ARVIT_CURSOR_MOVE,
	ARVIT_CURSOR_RESIZE,
};

enum arvit_view_type {
	ARVIT_VIEW_XDG,
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	ARVIT_VIEW_XWAYLAND,
#endif
};

enum arvit_anim_type {
	ARVIT_ANIM_NONE,
	ARVIT_ANIM_OPEN,
	ARVIT_ANIM_CLOSE,
};

enum arvit_gpu_vendor {
	ARVIT_GPU_UNKNOWN,
	ARVIT_GPU_AMD,
	ARVIT_GPU_INTEL,
	ARVIT_GPU_NVIDIA,
	ARVIT_GPU_QUALCOMM,
	ARVIT_GPU_ARM_MALI,
	ARVIT_GPU_BOCHS_VIRTIO,
	ARVIT_GPU_VMWARE,
	ARVIT_GPU_VIRTUALBOX,
};

/* ------------------------------------------------------------------ */
/* Structs                                                            */
/* ------------------------------------------------------------------ */

struct arvit_anim {
	enum arvit_anim_type type;
	double progress;
	double duration_ms;
	bool armed;
	bool unmap_deferred;
};

struct arvit_gpu_info {
	enum arvit_gpu_vendor vendor;
	char vendor_name[64];
	char renderer_string[128];
	bool has_hw_cursor;
	bool needs_no_hw_cursor;
};

/* Forward declaration for blur pipeline (defined in blur.h). */
struct arvit_blur_pipeline;

struct arvit_server {
	struct wl_display *wl_display;
	struct wlr_backend *backend;
	struct wlr_session *session;
	struct wlr_renderer *renderer;
	struct wlr_allocator *allocator;
	struct wlr_compositor *compositor;

	struct wlr_scene *scene;
	struct wlr_scene_output_layout *scene_layout;

	struct wlr_scene_tree *layer_background;
	struct wlr_scene_tree *layer_bottom;
	struct wlr_scene_tree *views_tree;
	struct wlr_scene_tree *layer_top;
	struct wlr_scene_tree *layer_overlay;

	struct wlr_xdg_shell *xdg_shell;
	struct wl_listener new_xdg_toplevel;
	struct wl_listener new_xdg_popup;
	struct wl_listener new_layer_surface;
	struct wl_listener new_toplevel_decoration;
	struct wlr_layer_shell_v1 *layer_shell;
	struct wl_list views;
	struct wl_list layers;

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	struct wlr_xwayland *xwayland;
	struct wl_listener new_xwayland;
#endif

	struct wlr_cursor *cursor;
	struct wlr_xcursor_manager *cursor_mgr;
	struct wl_listener cursor_motion;
	struct wl_listener cursor_motion_absolute;
	struct wl_listener cursor_button;
	struct wl_listener cursor_axis;
	struct wl_listener cursor_frame;

	struct wlr_seat *seat;
	struct wl_listener new_input;
	struct wl_listener request_cursor;
	struct wl_listener request_set_selection;
	struct wl_list keyboards;
	enum arvit_cursor_mode cursor_mode;
	struct arvit_view *grabbed_view;
	double grab_x, grab_y;
	struct wlr_box grab_geobox;
	uint32_t resize_edges;

	struct wlr_output_layout *output_layout;
	struct wlr_output_manager_v1 *output_manager;
	struct wl_listener output_manager_apply;
	struct wl_listener output_manager_test;
	struct wl_list outputs;
	struct wl_listener new_output;

	/* F5: workspace (virtual desktop) state. */
	int active_workspace;
	/* Usable area inside the output, excluding panels/docks. The shell
	 * publishes this because panels are child widgets of its own desktop
	 * surface and invisible to the compositor. */
	struct {
		int x, y, width, height;
		bool valid;
	} work_area;

	struct wlr_session_lock_manager_v1 *lock_manager;
	struct wl_listener new_lock;
	struct wlr_session_lock_v1 *lock;
	bool locked;
	bool lock_armed;
	struct wl_listener lock_new_surface;
	struct wl_listener lock_unlock;
	struct wl_listener lock_destroy;
	struct wlr_scene_tree *lock_tree;
	struct wl_list lock_surfaces;
	struct wlr_surface *lock_focus_surface;

	struct arvit_view *focused_view;

	/* Shell overlay mode (control.c OVERLAY): the shell's desktop surface
	 * is raised above the application views so its panels, flyouts and
	 * Alt+Tab switcher are actually visible.
	 *
	 *   0  off, the desktop surface is pinned to the bottom as usual
	 *   1  a modal shell surface (launcher, panel flyout, Alt+Tab): the
	 *      applications are hidden for the duration
	 *   2  a peek (dock window preview): the applications stay on screen,
	 *      the shell only draws its panels and the preview popup over them
	 *
	 * Windows hidden by mode 1 are tagged `overlay_hidden` on the view and
	 * restored when it is turned off. */
	int shell_overlay;
	struct arvit_view *overlay_saved_focus;

	/* F3: animation infrastructure */
	struct wl_event_source *anim_timer;
	bool animations_enabled;

	/* F3: GPU blur pipeline */
	struct arvit_blur_pipeline *blur;
	int blur_passes;
	float blur_radius;
	bool blur_all_views;

	/* F3: per-app frame budget tracking */
	bool frame_budget_enabled;

	/* F4: GPU vendor detection and quirks */
	struct arvit_gpu_info gpu;

	/* F4: Touch and gesture support */
	struct wlr_pointer_gestures_v1 *gestures;
	bool has_touch;
	struct wl_listener cursor_touch_down;
	struct wl_listener cursor_touch_up;
	struct wl_listener cursor_touch_motion;
	struct wl_listener cursor_touch_cancel;
	struct wl_listener cursor_touch_frame;
	struct wl_listener cursor_swipe_begin;
	struct wl_listener cursor_swipe_update;
	struct wl_listener cursor_swipe_end;
	struct wl_listener cursor_pinch_begin;
	struct wl_listener cursor_pinch_update;
	struct wl_listener cursor_pinch_end;
	struct wl_listener cursor_hold_begin;
	struct wl_listener cursor_hold_end;

	/* Runtime control socket (control.c) */
	struct wl_event_source *control_source;
	struct wl_list control_conns;
	struct arvit_move_binding move_bindings[ARVIT_MOVE_TOKEN_MAX];
};

struct arvit_output {
	struct wl_list link;
	struct arvit_server *server;
	struct wlr_output *wlr_output;
	struct wlr_scene_output *scene_output;
	struct wl_listener frame;
	struct wl_listener destroy;
};

#define ARVIT_SSD_TITLEBAR_H 46

enum arvit_ssd_hover {
	ARVIT_SSD_HOVER_NONE = 0,
	ARVIT_SSD_HOVER_TITLE,
	ARVIT_SSD_HOVER_MIN,
	ARVIT_SSD_HOVER_MAX,
	ARVIT_SSD_HOVER_CLOSE,
};

struct arvit_ssd {
	bool enabled;
	bool active;
	int width;
	int height;
	struct wlr_scene_tree *tree;
	struct wlr_scene_buffer *titlebar_buf;
	struct wlr_scene_rect *left_border;
	struct wlr_scene_rect *right_border;
	struct wlr_scene_rect *bottom_border;

	enum arvit_ssd_hover hover;
	uint32_t last_click_time;

	/* Render cache so commits don't re-rasterize unchanged titlebars */
	char cached_title[256];
	char cached_app_id[128];
	bool cached_active;
	bool cached_maximized;
	bool cached_dark;
	enum arvit_ssd_hover cached_hover;
	int cached_width;
};

struct arvit_view {
	struct wl_list link;
	struct arvit_server *server;
	enum arvit_view_type type;
	struct wlr_xdg_toplevel *xdg_toplevel;
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	struct wlr_xwayland_surface *xwayland_surface;
#endif
	struct wlr_scene_tree *tree;
	struct wlr_scene_tree *content_tree;
	struct arvit_ssd ssd;
	struct wl_listener commit;
	struct wl_listener map;
	struct wl_listener unmap;
	struct wl_listener destroy;
	struct wl_listener request_move;
	struct wl_listener request_resize;
	struct wl_listener request_maximize;
	struct wl_listener request_fullscreen;
	struct wl_listener request_minimize;
	struct wl_listener set_title;
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	struct wl_listener xwayland_configure;
	struct wl_listener xwayland_minimize;
#endif
	bool mapped;
	bool override_redirect;
	int x, y;
	/* F5: workspace index this view lives on. */
	int workspace;
	/* Minimized views stay mapped (buffer intact) but are hidden from the
	 * scene graph, focus and hit-testing. */
	bool minimized;
	/* Hidden by shell overlay mode rather than by the user, so it can be
	 * restored without resurrecting a window the user had minimized. */
	bool overlay_hidden;
	/* Maximized state plus the geometry to return to when unmaximizing.
	 * Without this the compositor can only reset the client to "choose a
	 * size", which makes restore-from-maximize impossible. */
	bool maximized;
	/* Fullscreen may be requested by the client (F11 in the app) or by the
	 * shell (FULLSCREEN:<id>). Both routes share view_set_fullscreen() so a
	 * window that enters one way and leaves the other still lands back on
	 * the geometry it had. */
	bool fullscreen;
	/* Exclusive (system) fullscreen for games: the client takes over the
	 * whole output with no compositor chrome and no work-area restriction.
	 * Like fullscreen, both the client (xdg request) and the shell
	 * (EXCLUSIVE_FULLSCREEN:<id>) share view_set_exclusive_fullscreen(). */
	bool exclusive_fullscreen;
	bool has_saved_geometry;
	int saved_x, saved_y, saved_width, saved_height;
	struct arvit_anim anim;
	struct wlr_scene_buffer *scene_buffer;
	bool blur_enabled;
	bool is_preview;
	bool is_system_dialog;
	bool client_prefers_csd;

	struct {
		uint64_t last_commit_ns;
		uint64_t last_frame_ns;
		uint32_t commit_count;
		uint32_t frame_count;
		double   avg_commit_ms;
		bool     dirty;
	} frame_budget;
};

struct arvit_layer {
	struct wl_list link;
	struct arvit_server *server;
	struct wlr_layer_surface_v1 *layer_surface;
	struct wlr_scene_tree *tree;
	struct wl_listener map;
	struct wl_listener unmap;
	struct wl_listener destroy;
	bool mapped;
	bool blur_enabled;
};

struct arvit_lock_surface {
	struct wl_list link;
	struct arvit_server *server;
	struct wlr_session_lock_surface_v1 *lock_surface;
	struct wl_listener map;
	struct wl_listener unmap;
	struct wl_listener destroy;
	/*
	 * False until map/unmap are hooked onto a non-NULL wlr_surface. A client
	 * may create the lock surface with create_surface(NULL) and attach the
	 * real surface later, so these listeners are not always registered.
	 * wl_list_remove() on a zeroed listener is undefined, so teardown must
	 * consult this flag rather than removing unconditionally.
	 */
	bool hooked;
};

struct arvit_keyboard {
	struct wl_list link;
	struct arvit_server *server;
	struct wlr_input_device *device;
	struct wlr_keyboard *keyboard;
	struct wl_listener modifiers;
	struct wl_listener key;
	struct wl_listener destroy;
};

struct arvit_popup {
	struct wlr_xdg_popup *xdg_popup;
	struct wl_listener commit;
	struct wl_listener destroy;
};

struct arvit_decoration {
	struct arvit_server *server;
	struct wlr_xdg_toplevel_decoration_v1 *xdg_deco;
	struct wl_listener destroy;
	struct wl_listener request_mode;
};

/* Per-client state for the arvit.sock control channel. */
struct arvit_control_conn {
	struct wl_list link;
	struct arvit_server *server;
	int fd;
	struct wl_event_source *source;
	size_t len;
	char buf[1024];
};

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (core.c)                        */
/* ------------------------------------------------------------------ */

struct wlr_output *first_output(struct arvit_server *server);
void size_view_to_output(struct arvit_view *view);
/* Resizes the view to the shell-reported work area (falls back to the full
 * output when the shell has not published one). */
void size_view_to_work_area(struct arvit_view *view);
/* Maximizes/unmaximizes, remembering the pre-maximize geometry. */
bool view_set_maximized(struct arvit_view *view, bool maximized);
bool view_toggle_maximized(struct arvit_view *view);
/* Enters/leaves fullscreen. Used by the client's own xdg request and by the
 * shell's FULLSCREEN control command, so both paths share one restore rule. */
bool view_set_fullscreen(struct arvit_view *view, bool fullscreen);
bool view_toggle_fullscreen(struct arvit_view *view);
/* Enters/leaves exclusive fullscreen (games). Same restore rule as fullscreen:
 * the window returns to its pre-exclusive geometry on exit. */
bool view_set_exclusive_fullscreen(struct arvit_view *view, bool exclusive);
bool view_toggle_exclusive_fullscreen(struct arvit_view *view);
/* Sets the usable area reported by the shell. */
void workspace_set_work_area(struct arvit_server *server, int x, int y,
	int width, int height);
/* F6: interactive move support driven by launch tokens. */
void move_bind_token(struct arvit_server *server, const char *token,
	struct arvit_view *view);
struct arvit_view *move_lookup_token(struct arvit_server *server,
	const char *token);
void move_unbind_token(struct arvit_server *server, const char *token);
void move_unbind_view(struct arvit_server *server, struct arvit_view *view);
bool move_begin(struct arvit_server *server, const char *token);
bool resize_begin(struct arvit_server *server, const char *token, uint32_t edges);
float arvit_output_scale(void);
struct wlr_surface *view_surface(struct arvit_view *view);
void view_activate(struct arvit_view *view, bool active);
void focus_view(struct arvit_view *view, struct wlr_surface *surface);
void focus_layer(struct arvit_server *server, struct wlr_surface *surface);
void focus_topmost(struct arvit_server *server);
void view_set_position(struct arvit_view *view, int x, int y);
void center_view_on_output(struct arvit_view *view);
bool view_is_desktop(struct arvit_view *view);
bool view_is_installer(struct arvit_view *view);
bool is_installer_identifier(const char *s);
bool is_preview_identifier(const char *s);
bool is_system_dialog_identifier(const char *s);
bool is_screcorder_hud_identifier(const char *s);
bool is_night_light_identifier(const char *s);
bool view_is_night_light(struct arvit_view *view);
/* Raises (mode 1 or 2) or drops back (mode 0) the shell's desktop surface
 * above the application views. Mode 1 hides the application windows for the
 * duration, mode 2 leaves them visible. */
int shell_overlay_set(struct arvit_server *server, int mode);
void begin_interactive(struct arvit_view *view, enum arvit_cursor_mode mode, uint32_t edges);
void view_set_blur(struct arvit_view *view, bool enabled);
bool view_is_blur_enabled(struct arvit_view *view);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (workspace.c)                    */
/* ------------------------------------------------------------------ */

/* Clamps to [0, ARVIT_MAX_WORKSPACES-1]. */
int workspace_clamp(int ws);
/* Assigns a freshly created view to the active workspace. */
void view_init_workspace(struct arvit_view *view);
/* True when the view belongs to the currently visible workspace. */
bool view_visible_on_active_workspace(struct arvit_view *view);
/* True when the view should currently be on screen (not minimized, on the
 * active workspace, and never the minimizable desktop surface). */
bool view_is_visible(struct arvit_view *view);
/* Minimizes/restores a view. Restoring also moves it onto the active
 * workspace so the user actually sees it. Returns false for the desktop. */
bool view_set_minimized(struct arvit_view *view, bool minimized);
bool view_toggle_minimized(struct arvit_view *view);
/* Switches the active workspace and re-applies view visibility. */
void workspace_set_active(struct arvit_server *server, int ws);
/* Moves a view to another workspace (hides it if leaving the active one). */
bool workspace_move_view(struct arvit_server *server, struct arvit_view *view, int ws);
/* Number of mapped views on the given workspace (-1 for all). */
int workspace_view_count(struct arvit_server *server, int ws);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (anim.c)                        */
/* ------------------------------------------------------------------ */

void view_resolve_scene_buffer(struct arvit_view *view);
void animation_start_open(struct arvit_view *view);
void animation_start_close(struct arvit_view *view);
int  animation_tick(void *data);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (xdg.c)                         */
/* ------------------------------------------------------------------ */

void xwayland_poll_views(struct arvit_server *server);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (gpu.c)                         */
/* ------------------------------------------------------------------ */

void arvit_detect_gpu(struct arvit_server *srv);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (layer.c)                       */
/* ------------------------------------------------------------------ */

void server_new_layer_surface(struct wl_listener *listener, void *data);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (lock.c)                        */
/* ------------------------------------------------------------------ */

void server_new_lock(struct wl_listener *listener, void *data);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (state.c)                       */
/* ------------------------------------------------------------------ */

/* Must be called before any view is mapped; restores the session layout. */
void state_init(struct arvit_server *server);
/* Writes the current workspace layout to disk (atomic rename). */
bool state_save(struct arvit_server *server);
/* Convenience wrapper used by the shutdown path. */
void state_save_atexit(struct arvit_server *server);
/* Saved workspace for an app id, or -1 when the app has none recorded. */
int state_lookup_workspace(const char *app_id);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (thumb.c)                       */
/* ------------------------------------------------------------------ */

/*
 * Captures a view's own buffer as a PNG scaled to fit tw x th (never
 * upscaled). Returns a malloc'd buffer, or NULL when the view has no
 * readable buffer yet — callers must treat NULL as "no thumbnail".
 */
uint8_t *thumb_capture(struct arvit_server *server, struct arvit_view *view,
	uint32_t tw, uint32_t th, size_t *out_len);
/* Exposed separately so the encoder can be unit-tested without a renderer. */
uint8_t *thumb_encode_png_rgba(const uint8_t *rgba, uint32_t w, uint32_t h,
	size_t *out_len);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (input.c)                       */
/* ------------------------------------------------------------------ */

void server_cursor_motion(struct wl_listener *listener, void *data);
void server_cursor_motion_absolute(struct wl_listener *listener, void *data);
void server_cursor_button(struct wl_listener *listener, void *data);
void server_cursor_axis(struct wl_listener *listener, void *data);
void server_cursor_frame(struct wl_listener *listener, void *data);
void server_new_input(struct wl_listener *listener, void *data);
void seat_request_cursor(struct wl_listener *listener, void *data);
void seat_request_set_selection(struct wl_listener *listener, void *data);

/* F4: Touch event handlers. */
void server_cursor_touch_down(struct wl_listener *listener, void *data);
void server_cursor_touch_up(struct wl_listener *listener, void *data);
void server_cursor_touch_motion(struct wl_listener *listener, void *data);
void server_cursor_touch_cancel(struct wl_listener *listener, void *data);
void server_cursor_touch_frame(struct wl_listener *listener, void *data);

/* F4: Touchpad gesture forwarding. */
void server_cursor_swipe_begin(struct wl_listener *listener, void *data);
void server_cursor_swipe_update(struct wl_listener *listener, void *data);
void server_cursor_swipe_end(struct wl_listener *listener, void *data);
void server_cursor_pinch_begin(struct wl_listener *listener, void *data);
void server_cursor_pinch_update(struct wl_listener *listener, void *data);
void server_cursor_pinch_end(struct wl_listener *listener, void *data);
void server_cursor_hold_begin(struct wl_listener *listener, void *data);
void server_cursor_hold_end(struct wl_listener *listener, void *data);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (xdg.c)                         */
/* ------------------------------------------------------------------ */

void server_new_xdg_toplevel(struct wl_listener *listener, void *data);
void server_new_xdg_popup(struct wl_listener *listener, void *data);
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
void server_new_xwayland_surface(struct wl_listener *listener, void *data);
#endif

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (deco.c)                        */
/* ------------------------------------------------------------------ */

void server_new_toplevel_decoration(struct wl_listener *listener, void *data);
bool view_wants_ssd(struct arvit_view *view);
void view_ssd_init(struct arvit_view *view);
void view_ssd_update(struct arvit_view *view);
void view_ssd_set_active(struct arvit_view *view, bool active);
bool view_ssd_handle_motion(struct arvit_view *view, double rel_x, double rel_y);
bool view_ssd_handle_button(struct arvit_view *view, double rel_x, double rel_y,
	uint32_t button, uint32_t state, uint32_t time);
void view_ssd_destroy(struct arvit_view *view);
void view_ssd_update_colors(struct arvit_view *view, bool active);
void arvit_set_theme_mode(struct arvit_server *server, bool is_dark);

/* ------------------------------------------------------------------ */
/* Cross-module function declarations (control.c)                      */
/* ------------------------------------------------------------------ */

int  control_init(struct arvit_server *server, struct wl_event_loop *loop);
void control_finish(struct arvit_server *server);

#endif /* ARVIT_H */
