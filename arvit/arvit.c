/*
 * Arvit — Artan-Vitre Wayland compositor / display server (F2).
 *
 * A minimal wlroots-based compositor that hosts the Vitre desktop shell,
 * written against the wlroots 0.18 API (scene-graph rendering, output
 * states, per-object input).
 *
 * Design rules:
 *  - The compositor owns NO application keybindings. Only Ctrl+Alt+F1..F6
 *    (VT switch) is consumed; everything else — including Alt+Tab — goes
 *    straight to the focused client, so the native Vitre switcher overlay
 *    can never be intercepted.
 *  - Output modes are never forced. New outputs use their preferred mode
 *    and wlroots tracks VM window resizes via DRM automatically.
 *  - Client-side decorations always: Vitre draws its own window chrome.
 *  - Rendering, damage tracking and popups are handled by wlr_scene; map
 *    state comes straight from wlr_surface events.map/unmap (labwc 0.8
 *    pattern on wlroots 0.18).
 *
 * Target: wlroots 0.18.x (Debian 13 Trixie, libwlroots-0.18-dev).
 * Xwayland support compiles in only when <wlr/xwayland.h> exists.
 */

#define _POSIX_C_SOURCE 200112L
#include <getopt.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <wayland-server-core.h>
#include <xkbcommon/xkbcommon.h>

#include <wlr/backend.h>
#include <wlr/backend/session.h>
#include <wlr/render/allocator.h>
#include <wlr/render/wlr_renderer.h>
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
#include <wlr/types/wlr_xdg_shell.h>
#include <wlr/util/edges.h>
#include <wlr/util/log.h>

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
#include <wlr/xwayland.h>
#include <xcb/xproto.h>
#define ARVIT_HAVE_XWAYLAND 1
#else
/* Debian builds of wlroots without Xwayland: X11 clients are unsupported,
 * everything else works unchanged. */
#define ARVIT_HAVE_XWAYLAND 0
#endif

#include "config.h"

/* Advertised protocol versions (maximum implemented by wlroots 0.18).
 * Layer-shell v4 is definitive (matches upstream XML); the other two are
 * confirmed against the installed headers before release. */
#ifndef ARVIT_WL_COMPOSITOR_VERSION
#define ARVIT_WL_COMPOSITOR_VERSION 6
#endif
#ifndef ARVIT_XDG_SHELL_VERSION
/* v3: exact labwc 0.8 parity on wlroots 0.18 (all Vitre needs is v1-v3 era;
 * higher versions add nothing this compositor consumes). */
#define ARVIT_XDG_SHELL_VERSION 3
#endif
#ifndef ARVIT_LAYER_SHELL_VERSION
#define ARVIT_LAYER_SHELL_VERSION 4
#endif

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

struct arvit_server {
	struct wl_display *wl_display;
	struct wlr_backend *backend;
	struct wlr_session *session;
	struct wlr_renderer *renderer;
	struct wlr_allocator *allocator;
	struct wlr_compositor *compositor;

	struct wlr_scene *scene;
	struct wlr_scene_output_layout *scene_layout;

	struct wlr_xdg_shell *xdg_shell;
	struct wl_listener new_xdg_toplevel;
	struct wl_listener new_xdg_popup;
	struct wl_listener new_layer_surface;
	struct wlr_layer_shell_v1 *layer_shell;
	struct wl_list views;   /* arvit_view.link, front-to-back */
	struct wl_list layers;  /* arvit_layer.link */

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
	struct wl_list outputs; /* arvit_output.link */
	struct wl_listener new_output;

	struct wlr_session_lock_manager_v1 *lock_manager;
	struct wl_listener new_lock;
	struct wlr_session_lock_v1 *lock; /* active lock, if any */
	bool locked; /* session is locked */
	bool lock_armed; /* listeners linked; guards double cleanup */
	struct wl_listener lock_new_surface;
	struct wl_listener lock_unlock;
	struct wl_listener lock_destroy;
	struct wlr_scene_tree *lock_tree; /* raised fullscreen while locked */
	struct wl_list lock_surfaces; /* arvit_lock_surface.link */
	struct wlr_surface *lock_focus_surface; /* pointer/keyboard target */

	struct arvit_view *focused_view; /* for symmetric (de)activation */
};

struct arvit_output {
	struct wl_list link;
	struct arvit_server *server;
	struct wlr_output *wlr_output;
	struct wlr_scene_output *scene_output;
	struct wl_listener frame;
	struct wl_listener destroy;
};

struct arvit_view {
	struct wl_list link;
	struct arvit_server *server;
	enum arvit_view_type type;
	struct wlr_xdg_toplevel *xdg_toplevel;          /* if XDG */
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	struct wlr_xwayland_surface *xwayland_surface; /* if XWAYLAND */
#endif
	struct wlr_scene_tree *tree;
	struct wl_listener commit; /* initial configure scheduling only */
	struct wl_listener map; /* surface->events.map */
	struct wl_listener unmap; /* surface->events.unmap */
	struct wl_listener destroy;
	struct wl_listener request_move;
	struct wl_listener request_resize;
	struct wl_listener request_maximize;
	struct wl_listener request_fullscreen;
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	struct wl_listener xwayland_configure;
	struct wl_listener xwayland_minimize;
#endif
	bool mapped;
	bool override_redirect; /* X11 menus/tooltips: float, never focus */
	int x, y; /* layout position (XDG); X11 uses xsurface coords */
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
};

struct arvit_lock_surface {
	struct wl_list link; /* server.lock_surfaces */
	struct arvit_server *server;
	struct wlr_session_lock_surface_v1 *lock_surface;
	struct wl_listener map;
	struct wl_listener unmap;
	struct wl_listener destroy;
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

/* ------------------------------------------------------------------ */
/* Helpers                                                            */
/* ------------------------------------------------------------------ */

/* First available output, used for fullscreen/maximize sizing. */
static struct wlr_output *first_output(struct arvit_server *server) {
	struct arvit_output *output;
	wl_list_for_each(output, &server->outputs, link) {
		return output->wlr_output;
	}
	return NULL;
}

/* Size a toplevel to the full output (used for maximize/fullscreen). */
static void size_view_to_output(struct arvit_view *view) {
	struct wlr_output *wlr_output = first_output(view->server);
	if (!wlr_output) {
		return;
	}
	int width, height;
	wlr_output_effective_resolution(wlr_output, &width, &height);
	if (view->type == ARVIT_VIEW_XDG) {
		view->x = 0;
		view->y = 0;
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node, 0, 0);
		}
		wlr_xdg_toplevel_set_size(view->xdg_toplevel,
			width, height);
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	else {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		wlr_xwayland_surface_configure(s, 0, 0,
			(uint16_t)width, (uint16_t)height);
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node, 0, 0);
		}
	}
#endif
}

/* Output scale from ARVIT_SCALE (F2 per-output policy: single knob now,
 * per-output config file lands with arvit.conf). Clamped to [1, 3]. */
static float arvit_output_scale(void) {
	const char *env = getenv("ARVIT_SCALE");
	if (env && env[0]) {
		float s = strtof(env, NULL);
		if (s >= 1.0f && s <= 3.0f) {
			return s;
		}
	}
	return 1.0f;
}

/* The live wlr_surface behind a view (NULL until mapped). */
static struct wlr_surface *view_surface(struct arvit_view *view) {
	if (view->type == ARVIT_VIEW_XDG) {
		return view->xdg_toplevel->base->surface;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	return view->xwayland_surface->surface;
#else
	return NULL;
#endif
}

static void view_activate(struct arvit_view *view, bool active) {
	if (view->type == ARVIT_VIEW_XDG) {
		wlr_xdg_toplevel_set_activated(view->xdg_toplevel,
			active);
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	else if (!view->override_redirect) {
		wlr_xwayland_surface_activate(view->xwayland_surface, active);
	}
#endif
}

/* ------------------------------------------------------------------ */
/* Focus                                                              */
/* ------------------------------------------------------------------ */

static void focus_view(struct arvit_view *view, struct wlr_surface *surface) {
	/* Note: this function only deals with keyboard focus. */
	if (view == NULL || view->override_redirect) {
		return;
	}
	struct arvit_server *server = view->server;
	struct wlr_seat *seat = server->seat;
	struct wlr_keyboard *keyboard = wlr_seat_get_keyboard(seat);
	struct wlr_surface *prev_surface = seat->keyboard_state.focused_surface;
	if (prev_surface == surface) {
		server->focused_view = view;
		return;
	}
	if (server->focused_view && server->focused_view != view) {
		view_activate(server->focused_view, false);
	}
	/* Move the view to the front of both lists (focus + render order). */
	wl_list_remove(&view->link);
	wl_list_insert(&server->views, &view->link);
	wlr_scene_node_raise_to_top(&view->tree->node);
	view_activate(view, true);
	server->focused_view = view;
	static const struct wlr_keyboard_modifiers empty_mods;
	wlr_seat_keyboard_notify_enter(seat, surface,
		keyboard ? keyboard->keycodes : NULL,
		keyboard ? keyboard->num_keycodes : 0,
		keyboard ? &keyboard->modifiers : &empty_mods);
}

static void focus_layer(struct arvit_server *server,
		struct wlr_surface *surface) {
	struct wlr_keyboard *keyboard = wlr_seat_get_keyboard(server->seat);
	static const struct wlr_keyboard_modifiers empty_mods;
	wlr_seat_keyboard_notify_enter(server->seat, surface,
		keyboard ? keyboard->keycodes : NULL,
		keyboard ? keyboard->num_keycodes : 0,
		keyboard ? &keyboard->modifiers : &empty_mods);
}

/* Focus the topmost mapped view, used when the focused surface unmaps. */
static void focus_topmost(struct arvit_server *server) {
	if (server->locked) {
		/* While locked, focus belongs to the lock surface only. */
		return;
	}
	struct arvit_layer *layer;
	wl_list_for_each(layer, &server->layers, link) {
		if (layer->mapped && layer->layer_surface->current.keyboard_interactive ==
				ZWLR_LAYER_SURFACE_V1_KEYBOARD_INTERACTIVITY_EXCLUSIVE) {
			focus_layer(server, layer->layer_surface->surface);
			return;
		}
	}
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		if (view->mapped) {
			focus_view(view, view_surface(view));
			return;
		}
	}
}

/* ------------------------------------------------------------------ */
/* Keyboard                                                           */
/* ------------------------------------------------------------------ */

static void keyboard_handle_modifiers(struct wl_listener *listener,
		void *data) {
	struct arvit_keyboard *keyboard =
		wl_container_of(listener, keyboard, modifiers);
	(void)data;
	wlr_seat_set_keyboard(keyboard->server->seat, keyboard->keyboard);
	wlr_seat_keyboard_notify_modifiers(keyboard->server->seat,
		&keyboard->keyboard->modifiers);
}

/*
 * Compositor key policy: the ONLY keys Arvit consumes are Ctrl+Alt+F1..F6
 * for VT switching. Everything else — including Alt+Tab, Super keys and
 * function keys — is forwarded to the focused client untouched, so the
 * Vitre shell owns all of its shortcuts by construction.
 */
static bool handle_keybinding(struct arvit_server *server, xkb_keysym_t sym,
		uint32_t modifiers) {
	if (!(modifiers & WLR_MODIFIER_CTRL) || !(modifiers & WLR_MODIFIER_ALT)) {
		return false;
	}
	if (sym < XKB_KEY_F1 || sym > XKB_KEY_F6) {
		return false;
	}
	if (server->session) {
		unsigned vt = (unsigned)(sym - XKB_KEY_F1 + 1);
		wlr_session_change_vt(server->session, vt);
		return true;
	}
	return false;
}

static void keyboard_handle_key(struct wl_listener *listener, void *data) {
	struct arvit_keyboard *keyboard =
		wl_container_of(listener, keyboard, key);
	struct arvit_server *server = keyboard->server;
	struct wlr_keyboard_key_event *event = data;
	struct wlr_seat *seat = server->seat;

	uint32_t keycode = event->keycode + 8;
	const xkb_keysym_t *syms;
	int nsyms = xkb_state_key_get_syms(keyboard->keyboard->xkb_state,
		keycode, &syms);

	bool handled = false;
	if (event->state == WL_KEYBOARD_KEY_STATE_PRESSED) {
		uint32_t modifiers =
			wlr_keyboard_get_modifiers(keyboard->keyboard);
		for (int i = 0; i < nsyms; i++) {
			if (handle_keybinding(server, syms[i], modifiers)) {
				handled = true;
				break;
			}
		}
	}

	if (!handled) {
		wlr_seat_set_keyboard(seat, keyboard->keyboard);
		wlr_seat_keyboard_notify_key(seat, event->time_msec,
			event->keycode, event->state);
	}
}

static void keyboard_handle_destroy(struct wl_listener *listener,
		void *data) {
	struct arvit_keyboard *keyboard =
		wl_container_of(listener, keyboard, destroy);
	(void)data;
	wl_list_remove(&keyboard->modifiers.link);
	wl_list_remove(&keyboard->key.link);
	wl_list_remove(&keyboard->destroy.link);
	wl_list_remove(&keyboard->link);
	free(keyboard);
}

/* XKB rule source: environment first (XKB_DEFAULT_*), compiled-in "us"
 * default otherwise. The session launcher may export layout preferences. */
static void server_new_keyboard(struct arvit_server *server,
		struct wlr_input_device *device) {
	struct wlr_keyboard *kb = wlr_keyboard_from_input_device(device);
	if (!kb) {
		return;
	}
	struct arvit_keyboard *keyboard = calloc(1, sizeof(*keyboard));
	if (!keyboard) {
		return;
	}
	keyboard->server = server;
	keyboard->device = device;
	keyboard->keyboard = kb;

	struct xkb_rule_names rules = {
		.rules = getenv("XKB_DEFAULT_RULES"),
		.model = getenv("XKB_DEFAULT_MODEL"),
		.layout = getenv("XKB_DEFAULT_LAYOUT"),
		.variant = getenv("XKB_DEFAULT_VARIANT"),
		.options = getenv("XKB_DEFAULT_OPTIONS"),
	};
	if (!rules.layout || !rules.layout[0]) {
		rules.layout = "us";
	}

	struct xkb_context *context = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
	struct xkb_keymap *keymap = xkb_keymap_new_from_names(context, &rules,
		XKB_KEYMAP_COMPILE_NO_FLAGS);
	if (keymap) {
		wlr_keyboard_set_keymap(kb, keymap);
		xkb_keymap_unref(keymap);
	}
	xkb_context_unref(context);
	wlr_keyboard_set_repeat_info(kb, 25, 600);

	keyboard->modifiers.notify = keyboard_handle_modifiers;
	wl_signal_add(&kb->events.modifiers, &keyboard->modifiers);
	keyboard->key.notify = keyboard_handle_key;
	wl_signal_add(&kb->events.key, &keyboard->key);
	keyboard->destroy.notify = keyboard_handle_destroy;
	wl_signal_add(&device->events.destroy, &keyboard->destroy);

	wlr_seat_set_keyboard(server->seat, kb);
	wl_list_insert(&server->keyboards, &keyboard->link);
}

static void server_new_pointer(struct arvit_server *server,
		struct wlr_input_device *device) {
	wlr_cursor_attach_input_device(server->cursor, device);
}

static void server_new_input(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_input);
	struct wlr_input_device *device = data;
	switch (device->type) {
	case WLR_INPUT_DEVICE_KEYBOARD:
		server_new_keyboard(server, device);
		break;
	case WLR_INPUT_DEVICE_POINTER:
		server_new_pointer(server, device);
		break;
	default:
		/* Touch / tablet / switch devices are ignored in F2. */
		break;
	}
	uint32_t caps = WL_SEAT_CAPABILITY_POINTER;
	if (!wl_list_empty(&server->keyboards)) {
		caps |= WL_SEAT_CAPABILITY_KEYBOARD;
	}
	wlr_seat_set_capabilities(server->seat, caps);
}

static void seat_request_cursor(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, request_cursor);
	struct wlr_seat_pointer_request_set_cursor_event *event = data;
	struct wlr_seat_client *focused_client =
		server->seat->pointer_state.focused_client;
	if (focused_client == event->seat_client) {
		wlr_cursor_set_surface(server->cursor, event->surface,
			event->hotspot_x, event->hotspot_y);
	}
}

static void seat_request_set_selection(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, request_set_selection);
	struct wlr_seat_request_set_selection_event *event = data;
	wlr_seat_set_selection(server->seat, event->source, event->serial);
}

/* ------------------------------------------------------------------ */
/* Pointer                                                            */
/* ------------------------------------------------------------------ */

static bool view_at(struct arvit_view *view, double lx, double ly,
		struct wlr_surface **surface, double *sx, double *sy) {
	if (!view->mapped) {
		return false;
	}
	if (view->type == ARVIT_VIEW_XDG) {
		double view_sx = lx - view->x;
		double view_sy = ly - view->y;
		double _sx, _sy;
		struct wlr_surface *_surface = wlr_xdg_surface_surface_at(
			view->xdg_toplevel->base, view_sx, view_sy, &_sx, &_sy);
		if (_surface) {
			*sx = _sx;
			*sy = _sy;
			*surface = _surface;
			return true;
		}
		return false;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	struct wlr_xwayland_surface *xsurface = view->xwayland_surface;
	if (!xsurface->surface) {
		return false;
	}
	double _sx, _sy;
	struct wlr_surface *_surface = wlr_surface_surface_at(
		xsurface->surface, lx - xsurface->x, ly - xsurface->y,
		&_sx, &_sy);
	if (_surface) {
		*sx = _sx;
		*sy = _sy;
		*surface = _surface;
		return true;
	}
#endif
	return false;
}

static struct arvit_view *desktop_view_at(struct arvit_server *server,
		double lx, double ly, struct wlr_surface **surface,
		double *sx, double *sy) {
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		if (view_at(view, lx, ly, surface, sx, sy)) {
			return view;
		}
	}
	return NULL;
}

/* Topmost mapped layer surface under the cursor (overlay/top first). */
static struct wlr_surface *layer_surface_at(struct arvit_server *server,
		double lx, double ly, double *sx, double *sy) {
	struct arvit_layer *layer;
	wl_list_for_each(layer, &server->layers, link) {
		if (!layer->mapped) {
			continue;
		}
		uint32_t zone = layer->layer_surface->current.layer;
		if (zone != ZWLR_LAYER_SHELL_V1_LAYER_OVERLAY &&
				zone != ZWLR_LAYER_SHELL_V1_LAYER_TOP) {
			continue;
		}
		double surf_sx, surf_sy;
		struct wlr_surface *surface = wlr_surface_surface_at(
			layer->layer_surface->surface, lx, ly,
			&surf_sx, &surf_sy);
		if (surface) {
			*sx = surf_sx;
			*sy = surf_sy;
			return surface;
		}
	}
	return NULL;
}

static void view_set_position(struct arvit_view *view, int x, int y) {
	if (!view->tree) {
		return;
	}
	if (view->type == ARVIT_VIEW_XDG) {
		view->x = x;
		view->y = y;
	}
	wlr_scene_node_set_position(&view->tree->node, x, y);
}

static void process_cursor_move(struct arvit_server *server, uint32_t time) {
	(void)time;
	struct arvit_view *view = server->grabbed_view;
	int nx = (int)(server->cursor->x - server->grab_x);
	int ny = (int)(server->cursor->y - server->grab_y);
	if (view->type == ARVIT_VIEW_XDG) {
		view_set_position(view, nx, ny);
		return;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	struct wlr_xwayland_surface *s = view->xwayland_surface;
	wlr_xwayland_surface_configure(s, (int16_t)nx, (int16_t)ny,
		s->width, s->height);
	wlr_scene_node_set_position(&view->tree->node, nx, ny);
#endif
}

static void process_cursor_resize(struct arvit_server *server,
		uint32_t time) {
	(void)time;
	struct arvit_view *view = server->grabbed_view;
	double border_x = server->cursor->x - server->grab_x;
	double border_y = server->cursor->y - server->grab_y;
	int new_left = server->grab_geobox.x;
	int new_right = server->grab_geobox.x + server->grab_geobox.width;
	int new_top = server->grab_geobox.y;
	int new_bottom = server->grab_geobox.y + server->grab_geobox.height;

	if (server->resize_edges & WLR_EDGE_TOP) {
		new_top = (int)border_y;
		if (new_top >= new_bottom) {
			new_top = new_bottom - 1;
		}
	} else if (server->resize_edges & WLR_EDGE_BOTTOM) {
		new_bottom = (int)border_y;
		if (new_bottom <= new_top) {
			new_bottom = new_top + 1;
		}
	}
	if (server->resize_edges & WLR_EDGE_LEFT) {
		new_left = (int)border_x;
		if (new_left >= new_right) {
			new_left = new_right - 1;
		}
	} else if (server->resize_edges & WLR_EDGE_RIGHT) {
		new_right = (int)border_x;
		if (new_right <= new_left) {
			new_right = new_left + 1;
		}
	}

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	if (view->type == ARVIT_VIEW_XWAYLAND) {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		wlr_xwayland_surface_configure(s, (int16_t)new_left,
			(int16_t)new_top, (uint16_t)(new_right - new_left),
			(uint16_t)(new_bottom - new_top));
		wlr_scene_node_set_position(&view->tree->node,
			new_left, new_top);
		return;
	}
#endif

	struct wlr_box geo_box;
	wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &geo_box);
	view_set_position(view, new_left - geo_box.x, new_top - geo_box.y);
	wlr_xdg_toplevel_set_size(view->xdg_toplevel,
		new_right - new_left, new_bottom - new_top);
}

static void process_cursor_motion(struct arvit_server *server,
		uint32_t time) {
	if (server->cursor_mode == ARVIT_CURSOR_MOVE) {
		process_cursor_move(server, time);
		return;
	} else if (server->cursor_mode == ARVIT_CURSOR_RESIZE) {
		process_cursor_resize(server, time);
		return;
	}

	struct wlr_seat *seat = server->seat;
	double sx, sy;
	/* While locked, only the lock surface (then nothing) gets pointer. */
	struct wlr_surface *surface = NULL;
	if (server->locked) {
		if (server->lock_focus_surface) {
			double fsx, fsy;
			surface = wlr_surface_surface_at(
				server->lock_focus_surface,
				server->cursor->x, server->cursor->y,
				&fsx, &fsy);
			if (surface) {
				sx = fsx;
				sy = fsy;
			}
		}
		if (surface) {
			wlr_seat_pointer_notify_enter(seat, surface, sx, sy);
			wlr_seat_pointer_notify_motion(seat, time, sx, sy);
		} else {
			wlr_seat_pointer_clear_focus(seat);
		}
		return;
	}
	surface =
		layer_surface_at(server, server->cursor->x, server->cursor->y,
			&sx, &sy);
	if (!surface) {
		struct arvit_view *view = desktop_view_at(server,
			server->cursor->x, server->cursor->y, &surface, &sx, &sy);
		(void)view;
	}
	if (!surface) {
		wlr_cursor_set_xcursor(server->cursor, server->cursor_mgr,
			"left_ptr");
		wlr_seat_pointer_clear_focus(seat);
		return;
	}
	wlr_seat_pointer_notify_enter(seat, surface, sx, sy);
	wlr_seat_pointer_notify_motion(seat, time, sx, sy);
}

static void server_cursor_motion(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_motion);
	struct wlr_pointer_motion_event *event = data;
	/* NULL device: move without per-device constraints (the output layout
	 * still constrains the motion). */
	wlr_cursor_move(server->cursor, NULL,
		event->delta_x, event->delta_y);
	process_cursor_motion(server, event->time_msec);
}

static void server_cursor_motion_absolute(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_motion_absolute);
	struct wlr_pointer_motion_absolute_event *event = data;
	wlr_cursor_warp_absolute(server->cursor, NULL, event->x, event->y);
	process_cursor_motion(server, event->time_msec);
}

static void server_cursor_button(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_button);
	struct wlr_pointer_button_event *event = data;
	wlr_seat_pointer_notify_button(server->seat,
		event->time_msec, event->button, event->state);
	if (event->state == WL_POINTER_BUTTON_STATE_RELEASED) {
		server->cursor_mode = ARVIT_CURSOR_PASSTHROUGH;
		return;
	}
	if (server->locked) {
		/* Locked: no refocus, button goes to the lock surface. */
		return;
	}
	double sx, sy;
	struct wlr_surface *surface;
	struct arvit_view *view = desktop_view_at(server,
		server->cursor->x, server->cursor->y, &surface, &sx, &sy);
	if (view) {
		focus_view(view, surface);
	}
}

static void server_cursor_axis(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_axis);
	struct wlr_pointer_axis_event *event = data;
	wlr_seat_pointer_notify_axis(server->seat,
		event->time_msec, event->orientation, event->delta,
		event->delta_discrete, event->source,
		event->relative_direction);
}

static void server_cursor_frame(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_frame);
	(void)data;
	wlr_seat_pointer_notify_frame(server->seat);
}

/* ------------------------------------------------------------------ */
/* Outputs (scene commits the frame)                                  */
/* ------------------------------------------------------------------ */

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
/* X11 map tracking needs no signal names: the frame loop polls for
 * surface presence + mapped transitions (robust against header renames). */
static void xwayland_poll_views(struct arvit_server *server) {
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		if (view->type != ARVIT_VIEW_XWAYLAND) {
			continue;
		}
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		bool is_mapped = s->surface && s->surface->mapped;
		if (is_mapped && !view->mapped) {
			view->mapped = true;
			if (!view->tree) {
				view->tree = wlr_scene_tree_create(
					&server->scene->tree);
				wlr_scene_node_set_position(&view->tree->node,
					s->x, s->y);
			}
			wlr_scene_node_set_enabled(&view->tree->node, true);
			wlr_scene_subsurface_tree_create(view->tree,
				s->surface);
			if (!view->override_redirect) {
				focus_view(view, s->surface);
			}
		} else if (!is_mapped && view->mapped) {
			view->mapped = false;
			if (view->tree) {
				wlr_scene_node_destroy(&view->tree->node);
				view->tree = NULL;
			}
			if (server->focused_view == view) {
				server->focused_view = NULL;
				focus_topmost(server);
			}
		}
	}
}
#endif

static void output_frame(struct wl_listener *listener, void *data) {
	struct arvit_output *output =
		wl_container_of(listener, output, frame);
	(void)data;
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	xwayland_poll_views(output->server);
#endif
	/* Scene renders + damage-tracks; then explicitly release clients
	 * waiting for frame callbacks so nothing ever freezes. */
	struct timespec now;
	clock_gettime(CLOCK_MONOTONIC, &now);
	wlr_scene_output_commit(output->scene_output, NULL);
	wlr_scene_output_send_frame_done(output->scene_output, &now);
}

static void output_handle_destroy(struct wl_listener *listener, void *data) {
	struct arvit_output *output =
		wl_container_of(listener, output, destroy);
	(void)data;
	/* Detach from the layout first so cursor mapping never references
	 * a dead output; scene drops the output with it. */
	struct arvit_server *server = output->server;
	wlr_scene_output_destroy(output->scene_output);
	wlr_output_layout_remove(server->output_layout, output->wlr_output);
	wl_list_remove(&output->frame.link);
	wl_list_remove(&output->destroy.link);
	wl_list_remove(&output->link);
	free(output);
}

static void server_new_output(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_output);
	struct wlr_output *wlr_output = data;

	/* The output needs render + allocator before commit/cursor use. */
	if (!wlr_output_init_render(wlr_output, server->allocator,
			server->renderer)) {
		wlr_log(WLR_ERROR, "Unable to init output rendering");
		return;
	}

	/*
	 * Never force a mode: use the preferred one and let DRM track VM
	 * window resizes on its own (this removes the old forced-mode
	 * behavior that caused overscan in VirtualBox).
	 */
	struct wlr_output_state state;
	wlr_output_state_init(&state);
	wlr_output_state_set_enabled(&state, true);
	if (!wl_list_empty(&wlr_output->modes)) {
		wlr_output_state_set_mode(&state,
			wlr_output_preferred_mode(wlr_output));
	}
	wlr_output_state_set_scale(&state, arvit_output_scale());
	if (!wlr_output_commit_state(wlr_output, &state)) {
		wlr_output_state_finish(&state);
		return;
	}
	wlr_output_state_finish(&state);

	struct arvit_output *output = calloc(1, sizeof(*output));
	if (!output) {
		return;
	}
	output->wlr_output = wlr_output;
	output->server = server;
	output->scene_output =
		wlr_scene_output_create(server->scene, wlr_output);
	if (!output->scene_output) {
		free(output);
		return;
	}
	output->frame.notify = output_frame;
	wl_signal_add(&wlr_output->events.frame, &output->frame);
	output->destroy.notify = output_handle_destroy;
	wl_signal_add(&wlr_output->events.destroy, &output->destroy);
	wl_list_insert(&server->outputs, &output->link);

	struct wlr_output_layout_output *lo =
		wlr_output_layout_add_auto(server->output_layout, wlr_output);
	wlr_scene_output_layout_add_output(server->scene_layout, lo,
		output->scene_output);
}

/* ------------------------------------------------------------------ */
/* XDG toplevels (wlroots 0.18 pattern: new_toplevel signal +         */
/* initial configure on initial commit)                               */
/* ------------------------------------------------------------------ */

static void view_handle_commit(struct wl_listener *listener, void *data) {
	struct arvit_view *view = wl_container_of(listener, view, commit);
	(void)data;
	struct wlr_xdg_surface *xdg_surface = view->xdg_toplevel->base;
	wlr_log(WLR_DEBUG, "Arvit: surface commit (configured=%d, mapped=%d)",
		xdg_surface->configured,
		xdg_surface->surface->mapped);
	/* wlroots 0.18 pattern (tinywl): on initial commit, send a configure
	 * with size 0,0 so the client picks its own dimensions. */
	if (xdg_surface->initial_commit) {
		wlr_log(WLR_DEBUG, "Arvit: scheduling initial configure");
		wlr_xdg_toplevel_set_size(view->xdg_toplevel, 0, 0);
	}
}

static void view_handle_map(struct wl_listener *listener, void *data) {
	struct arvit_view *view = wl_container_of(listener, view, map);
	(void)data;
	struct wlr_surface *surface = view_surface(view);
	view->mapped = true;
	wlr_log(WLR_DEBUG, "Arvit: view mapped (%s)",
		view->xdg_toplevel->app_id ?
		view->xdg_toplevel->app_id : "?");
	/* Honor a pending fullscreen/maximize on first map. */
	if (view->xdg_toplevel->requested.fullscreen ||
			view->xdg_toplevel->requested.maximized) {
		size_view_to_output(view);
	}
	focus_view(view, surface);
}

static void view_handle_unmap(struct wl_listener *listener, void *data) {
	struct arvit_view *view = wl_container_of(listener, view, unmap);
	(void)data;
	view->mapped = false;
	wlr_log(WLR_DEBUG, "Arvit: view unmapped");
	if (view->server->focused_view == view) {
		view->server->focused_view = NULL;
		view_activate(view, false);
		focus_topmost(view->server);
	}
}

static void view_handle_destroy(struct wl_listener *listener, void *data) {
	struct arvit_view *view = wl_container_of(listener, view, destroy);
	(void)data;
	if (view->server->grabbed_view == view) {
		view->server->grabbed_view = NULL;
		view->server->cursor_mode = ARVIT_CURSOR_PASSTHROUGH;
	}
	if (view->server->focused_view == view) {
		view->server->focused_view = NULL;
	}
	wl_list_remove(&view->commit.link);
	wl_list_remove(&view->map.link);
	wl_list_remove(&view->unmap.link);
	wl_list_remove(&view->destroy.link);
	wl_list_remove(&view->request_move.link);
	wl_list_remove(&view->request_resize.link);
	wl_list_remove(&view->request_maximize.link);
	wl_list_remove(&view->request_fullscreen.link);
	if (view->tree) {
		wlr_scene_node_destroy(&view->tree->node);
	}
	wl_list_remove(&view->link);
	struct arvit_server *server = view->server;
	free(view);
	focus_topmost(server);
}

static void begin_interactive(struct arvit_view *view,
		enum arvit_cursor_mode mode, uint32_t edges) {
	struct arvit_server *server = view->server;
	struct wlr_surface *focused_surface =
		server->seat->pointer_state.focused_surface;
	if (view_surface(view) != focused_surface) {
		return;
	}
	server->grabbed_view = view;
	server->cursor_mode = mode;

	int base_x, base_y;
	struct wlr_box geo_box;
	if (view->type == ARVIT_VIEW_XDG) {
		wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &geo_box);
		base_x = view->x;
		base_y = view->y;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	else {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		geo_box.x = 0;
		geo_box.y = 0;
		geo_box.width = s->width;
		geo_box.height = s->height;
		base_x = s->x;
		base_y = s->y;
	}
#endif

	if (mode == ARVIT_CURSOR_MOVE) {
		server->grab_x = server->cursor->x - base_x;
		server->grab_y = server->cursor->y - base_y;
	} else {
		double border_x = (base_x + geo_box.x) +
			((edges & WLR_EDGE_RIGHT) ? geo_box.width : 0);
		double border_y = (base_y + geo_box.y) +
			((edges & WLR_EDGE_BOTTOM) ? geo_box.height : 0);
		server->grab_x = server->cursor->x - border_x;
		server->grab_y = server->cursor->y - border_y;
		server->grab_geobox = geo_box;
		server->grab_geobox.x += base_x;
		server->grab_geobox.y += base_y;
		server->resize_edges = edges;
	}
}

static void xdg_toplevel_request_move(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view = wl_container_of(listener, view, request_move);
	(void)data;
	begin_interactive(view, ARVIT_CURSOR_MOVE, 0);
}

static void xdg_toplevel_request_resize(struct wl_listener *listener,
		void *data) {
	struct wlr_xdg_toplevel_resize_event *event = data;
	struct arvit_view *view =
		wl_container_of(listener, view, request_resize);
	begin_interactive(view, ARVIT_CURSOR_RESIZE, event->edges);
}

static void xdg_toplevel_request_maximize(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, request_maximize);
	(void)data;
	if (view->xdg_toplevel->requested.maximized) {
		size_view_to_output(view);
	}
}

static void xdg_toplevel_request_fullscreen(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, request_fullscreen);
	(void)data;
	if (view->xdg_toplevel->requested.fullscreen) {
		/* The Vitre shell runs fullscreen: honor it immediately. */
		size_view_to_output(view);
	}
}

static void server_new_xdg_toplevel(struct wl_listener *listener,
		void *data) {
	/* wlroots 0.18: new_toplevel signal delivers a wlr_xdg_toplevel*
	 * directly — the role is already assigned, no check needed. */
	struct arvit_server *server =
		wl_container_of(listener, server, new_xdg_toplevel);
	struct wlr_xdg_toplevel *xdg_toplevel = data;
	struct wlr_xdg_surface *xdg_surface = xdg_toplevel->base;

	struct arvit_view *view = calloc(1, sizeof(*view));
	if (!view) {
		return;
	}
	view->server = server;
	view->type = ARVIT_VIEW_XDG;
	view->xdg_toplevel = xdg_toplevel;
	view->tree = wlr_scene_xdg_surface_create(&server->scene->tree,
		xdg_surface);
	xdg_surface->data = view->tree;

	/* labwc parity: tell the client our preferred scale up-front so it
	 * can pick dimensions before configuring itself. */
	wlr_fractional_scale_v1_notify_scale(xdg_surface->surface,
		arvit_output_scale());

	view->commit.notify = view_handle_commit;
	wl_signal_add(&xdg_surface->surface->events.commit, &view->commit);
	view->map.notify = view_handle_map;
	wl_signal_add(&xdg_surface->surface->events.map, &view->map);
	view->unmap.notify = view_handle_unmap;
	wl_signal_add(&xdg_surface->surface->events.unmap, &view->unmap);
	view->destroy.notify = view_handle_destroy;
	wl_signal_add(&xdg_toplevel->events.destroy, &view->destroy);

	view->request_move.notify = xdg_toplevel_request_move;
	wl_signal_add(&xdg_toplevel->events.request_move, &view->request_move);
	view->request_resize.notify = xdg_toplevel_request_resize;
	wl_signal_add(&xdg_toplevel->events.request_resize, &view->request_resize);
	view->request_maximize.notify = xdg_toplevel_request_maximize;
	wl_signal_add(&xdg_toplevel->events.request_maximize,
			&view->request_maximize);
	view->request_fullscreen.notify = xdg_toplevel_request_fullscreen;
	wl_signal_add(&xdg_toplevel->events.request_fullscreen,
			&view->request_fullscreen);

	wl_list_insert(&server->views, &view->link);
}

/* ------------------------------------------------------------------ */
/* XDG popups                                                         */
/* ------------------------------------------------------------------ */

struct arvit_popup {
	struct wlr_xdg_popup *xdg_popup;
	struct wl_listener commit;
	struct wl_listener destroy;
};

static void xdg_popup_commit(struct wl_listener *listener, void *data) {
	struct arvit_popup *popup = wl_container_of(listener, popup, commit);
	(void)data;
	if (popup->xdg_popup->base->initial_commit) {
		wlr_xdg_surface_schedule_configure(popup->xdg_popup->base);
	}
}

static void xdg_popup_destroy(struct wl_listener *listener, void *data) {
	struct arvit_popup *popup = wl_container_of(listener, popup, destroy);
	(void)data;
	wl_list_remove(&popup->commit.link);
	wl_list_remove(&popup->destroy.link);
	free(popup);
}

static void server_new_xdg_popup(struct wl_listener *listener, void *data) {
	(void)listener;
	struct wlr_xdg_popup *xdg_popup = data;

	struct arvit_popup *popup = calloc(1, sizeof(*popup));
	if (!popup) {
		return;
	}
	popup->xdg_popup = xdg_popup;

	/* Parent scene tree stored in xdg_surface->data by
	 * server_new_xdg_toplevel (or a parent popup). */
	struct wlr_xdg_surface *parent =
		wlr_xdg_surface_try_from_wlr_surface(xdg_popup->parent);
	if (parent) {
		struct wlr_scene_tree *parent_tree = parent->data;
		if (parent_tree) {
			xdg_popup->base->data =
				wlr_scene_xdg_surface_create(parent_tree,
					xdg_popup->base);
		}
	}

	popup->commit.notify = xdg_popup_commit;
	wl_signal_add(&xdg_popup->base->surface->events.commit, &popup->commit);
	popup->destroy.notify = xdg_popup_destroy;
	wl_signal_add(&xdg_popup->events.destroy, &popup->destroy);
}

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
/* ------------------------------------------------------------------ */
/* Xwayland (X11 legacy applications)                                 */
/* ------------------------------------------------------------------ */

static void xwayland_handle_destroy(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view = wl_container_of(listener, view, destroy);
	(void)data;
	if (view->server->grabbed_view == view) {
		view->server->grabbed_view = NULL;
		view->server->cursor_mode = ARVIT_CURSOR_PASSTHROUGH;
	}
	if (view->server->focused_view == view) {
		view->server->focused_view = NULL;
	}
	wl_list_remove(&view->destroy.link);
	wl_list_remove(&view->xwayland_configure.link);
	wl_list_remove(&view->xwayland_minimize.link);
	if (view->tree) {
		wlr_scene_node_destroy(&view->tree->node);
	}
	wl_list_remove(&view->link);
	struct arvit_server *server = view->server;
	free(view);
	focus_topmost(server);
}

/* Honor client geometry requests unless fullscreen. */
static void xwayland_surface_configure(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, xwayland_configure);
	struct wlr_xwayland_surface_configure_event *event = data;
	struct wlr_xwayland_surface *s = view->xwayland_surface;
	if (s->fullscreen) {
		return;
	}
	int16_t x = (event->mask & XCB_CONFIG_WINDOW_X) ? event->x : s->x;
	int16_t y = (event->mask & XCB_CONFIG_WINDOW_Y) ? event->y : s->y;
	uint16_t w = (event->mask & XCB_CONFIG_WINDOW_WIDTH)
		? event->width : s->width;
	uint16_t h = (event->mask & XCB_CONFIG_WINDOW_HEIGHT)
		? event->height : s->height;
	if (w == 0 || h == 0) {
		return;
	}
	wlr_xwayland_surface_configure(s, x, y, w, h);
	if (view->tree) {
		wlr_scene_node_set_position(&view->tree->node, x, y);
	}
}

static void xwayland_surface_fullscreen(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, request_fullscreen);
	(void)data;
	if (view->xwayland_surface->fullscreen) {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		struct wlr_output *wlr_output = first_output(view->server);
		if (wlr_output) {
			int width, height;
			wlr_output_effective_resolution(wlr_output,
				&width, &height);
			wlr_xwayland_surface_configure(s, 0, 0,
				(uint16_t)width, (uint16_t)height);
			if (view->tree) {
				wlr_scene_node_set_position(&view->tree->node,
					0, 0);
			}
		}
	}
}

/* Minimize has no target in a single-shell session: keep the window. */
static void xwayland_surface_minimize(struct wl_listener *listener,
		void *data) {
	(void)listener;
	(void)data;
}

static void server_new_xwayland_surface(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_xwayland);
	struct wlr_xwayland_surface *xsurface = data;

	struct arvit_view *view = calloc(1, sizeof(*view));
	if (!view) {
		return;
	}
	view->server = server;
	view->type = ARVIT_VIEW_XWAYLAND;
	view->xwayland_surface = xsurface;
	view->override_redirect = xsurface->override_redirect;
	/* Scene tree is created on first map (surface exists only then). */
	view->tree = NULL;

	view->destroy.notify = xwayland_handle_destroy;
	wl_signal_add(&xsurface->events.destroy, &view->destroy);
	view->xwayland_configure.notify = xwayland_surface_configure;
	wl_signal_add(&xsurface->events.request_configure,
		&view->xwayland_configure);
	view->request_fullscreen.notify = xwayland_surface_fullscreen;
	wl_signal_add(&xsurface->events.request_fullscreen,
		&view->request_fullscreen);
	view->xwayland_minimize.notify = xwayland_surface_minimize;
	wl_signal_add(&xsurface->events.request_minimize,
		&view->xwayland_minimize);

	wl_list_insert(&server->views, &view->link);
}
#endif

/* ------------------------------------------------------------------ */
/* Layer shell (configure at creation, map/unmap direct)              */
/* ------------------------------------------------------------------ */

static void layer_handle_map(struct wl_listener *listener, void *data) {
	struct arvit_layer *layer = wl_container_of(listener, layer, map);
	(void)data;
	layer->mapped = true;
	if (layer->layer_surface->current.keyboard_interactive ==
			ZWLR_LAYER_SURFACE_V1_KEYBOARD_INTERACTIVITY_EXCLUSIVE) {
		focus_layer(layer->server, layer->layer_surface->surface);
	}
}

static void layer_handle_unmap(struct wl_listener *listener, void *data) {
	struct arvit_layer *layer = wl_container_of(listener, layer, unmap);
	(void)data;
	layer->mapped = false;
	focus_topmost(layer->server);
}

static void layer_handle_destroy(struct wl_listener *listener, void *data) {
	struct arvit_layer *layer = wl_container_of(listener, layer, destroy);
	(void)data;
	wl_list_remove(&layer->map.link);
	wl_list_remove(&layer->unmap.link);
	wl_list_remove(&layer->destroy.link);
	wlr_scene_node_destroy(&layer->tree->node);
	wl_list_remove(&layer->link);
	struct arvit_server *server = layer->server;
	free(layer);
	focus_topmost(server);
}

static void server_new_layer_surface(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_layer_surface);
	struct wlr_layer_surface_v1 *layer_surface = data;

	struct arvit_layer *layer = calloc(1, sizeof(*layer));
	if (!layer) {
		return;
	}
	layer->server = server;
	layer->layer_surface = layer_surface;
	layer->tree = wlr_scene_tree_create(&server->scene->tree);
	wlr_scene_layer_surface_v1_create(layer->tree, layer_surface);

	layer->map.notify = layer_handle_map;
	wl_signal_add(&layer_surface->surface->events.map, &layer->map);
	layer->unmap.notify = layer_handle_unmap;
	wl_signal_add(&layer_surface->surface->events.unmap, &layer->unmap);
	layer->destroy.notify = layer_handle_destroy;
	wl_signal_add(&layer_surface->events.destroy, &layer->destroy);

	/* MVP placement: origin of the target (or first) output. Exclusive
	 * zones and anchoring refinements land with multi-output work (F2+). */
	struct wlr_output *wlr_output =
		layer_surface->output ? layer_surface->output
			: first_output(server);
	int width = 0, height = 0;
	if (wlr_output) {
		wlr_output_effective_resolution(wlr_output, &width, &height);
	}
	uint32_t want_w = layer_surface->current.desired_width;
	uint32_t want_h = layer_surface->current.desired_height;
	wlr_layer_surface_v1_configure(layer_surface,
		want_w ? want_w : (uint32_t)width,
		want_h ? want_h : (uint32_t)height);

	wl_list_insert(&server->layers, &layer->link);
}

/* ------------------------------------------------------------------ */
/* Session lock (greeters / lockers take over the outputs)            */
/* ------------------------------------------------------------------ */

static void lock_clear(struct arvit_server *server) {
	struct arvit_lock_surface *ls, *tmp;
	wl_list_for_each_safe(ls, tmp, &server->lock_surfaces, link) {
		wl_list_remove(&ls->map.link);
		wl_list_remove(&ls->unmap.link);
		wl_list_remove(&ls->destroy.link);
		wl_list_remove(&ls->link);
		free(ls);
	}
	server->locked = false;
	server->lock = NULL;
	server->lock_focus_surface = NULL;
	if (server->lock_tree) {
		wlr_scene_node_destroy(&server->lock_tree->node);
		server->lock_tree = NULL;
	}
	focus_topmost(server);
}

/* Idempotent: unlock and destroy can both fire for one lock. */
static void lock_cleanup(struct arvit_server *server) {
	if (!server->lock_armed) {
		return;
	}
	server->lock_armed = false;
	wl_list_remove(&server->lock_new_surface.link);
	wl_list_remove(&server->lock_unlock.link);
	wl_list_remove(&server->lock_destroy.link);
	lock_clear(server);
}

static void lock_surface_handle_map(struct wl_listener *listener,
		void *data) {
	struct arvit_lock_surface *ls =
		wl_container_of(listener, ls, map);
	(void)data;
	if (!ls->server->locked) {
		return;
	}
	ls->server->lock_focus_surface = ls->lock_surface->surface;
	focus_layer(ls->server, ls->lock_surface->surface);
}

static void lock_surface_handle_unmap(struct wl_listener *listener,
		void *data) {
	struct arvit_lock_surface *ls =
		wl_container_of(listener, ls, unmap);
	(void)data;
	if (ls->server->lock_focus_surface == ls->lock_surface->surface) {
		ls->server->lock_focus_surface = NULL;
	}
}

static void lock_surface_handle_destroy(struct wl_listener *listener,
		void *data) {
	struct arvit_lock_surface *ls =
		wl_container_of(listener, ls, destroy);
	(void)data;
	if (ls->server->lock_focus_surface == ls->lock_surface->surface) {
		ls->server->lock_focus_surface = NULL;
	}
	wl_list_remove(&ls->map.link);
	wl_list_remove(&ls->unmap.link);
	wl_list_remove(&ls->destroy.link);
	wl_list_remove(&ls->link);
	free(ls);
}

static void lock_handle_new_surface(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, lock_new_surface);
	struct wlr_session_lock_surface_v1 *surface = data;
	if (surface->output) {
		int width, height;
		wlr_output_effective_resolution(surface->output,
			&width, &height);
		wlr_session_lock_surface_v1_configure(surface,
			(uint32_t)width, (uint32_t)height);
	}
	if (!server->lock_tree) {
		server->lock_tree =
			wlr_scene_tree_create(&server->scene->tree);
		wlr_scene_node_raise_to_top(&server->lock_tree->node);
	}
	if (surface->surface) {
		wlr_scene_subsurface_tree_create(server->lock_tree,
			surface->surface);
	}
	struct arvit_lock_surface *ls = calloc(1, sizeof(*ls));
	if (!ls) {
		return;
	}
	ls->server = server;
	ls->lock_surface = surface;
	ls->map.notify = lock_surface_handle_map;
	wl_signal_add(&surface->surface->events.map, &ls->map);
	ls->unmap.notify = lock_surface_handle_unmap;
	wl_signal_add(&surface->surface->events.unmap, &ls->unmap);
	ls->destroy.notify = lock_surface_handle_destroy;
	wl_signal_add(&surface->events.destroy, &ls->destroy);
	wl_list_insert(&server->lock_surfaces, &ls->link);
	/* Route keyboard to the lock surface as soon as it exists. */
	server->lock_focus_surface = surface->surface;
	focus_layer(server, surface->surface);
}

static void lock_handle_unlock(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, lock_unlock);
	(void)data;
	lock_cleanup(server);
}

static void lock_handle_destroy(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, lock_destroy);
	(void)data;
	lock_cleanup(server);
}

static void server_new_lock(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_lock);
	struct wlr_session_lock_v1 *lock = data;
	if (server->locked) {
		/* Already locked: abort the superseding request. */
		wlr_session_lock_v1_destroy(lock);
		return;
	}
	server->locked = true;
	server->lock = lock;
	server->lock_armed = true;
	server->lock_tree = NULL;
	server->lock_focus_surface = NULL;
	server->focused_view = NULL;
	server->lock_new_surface.notify = lock_handle_new_surface;
	wl_signal_add(&lock->events.new_surface, &server->lock_new_surface);
	server->lock_unlock.notify = lock_handle_unlock;
	wl_signal_add(&lock->events.unlock, &server->lock_unlock);
	server->lock_destroy.notify = lock_handle_destroy;
	wl_signal_add(&lock->events.destroy, &server->lock_destroy);
	wlr_session_lock_v1_send_locked(lock);
}

/* ------------------------------------------------------------------ */
/* Decorations: always client-side (Vitre draws its own chrome)       */
/* ------------------------------------------------------------------ */

struct arvit_decoration {
	struct wl_listener destroy;
	struct wl_listener request_mode;
};

static void decoration_handle_destroy(struct wl_listener *listener,
		void *data) {
	struct arvit_decoration *deco =
		wl_container_of(listener, deco, destroy);
	(void)data;
	wl_list_remove(&deco->destroy.link);
	wl_list_remove(&deco->request_mode.link);
	free(deco);
}

static void decoration_handle_request_mode(struct wl_listener *listener,
		void *data) {
	struct wlr_xdg_toplevel_decoration_v1 *deco = data;
	(void)listener;
	wlr_xdg_toplevel_decoration_v1_set_mode(deco,
		WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE);
}

static void server_new_toplevel_decoration(struct wl_listener *listener,
		void *data) {
	struct wlr_xdg_toplevel_decoration_v1 *deco = data;
	(void)listener;
	wlr_xdg_toplevel_decoration_v1_set_mode(deco,
		WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE);

	struct arvit_decoration *handler = calloc(1, sizeof(*handler));
	if (!handler) {
		return;
	}
	handler->destroy.notify = decoration_handle_destroy;
	wl_signal_add(&deco->events.destroy, &handler->destroy);
	handler->request_mode.notify = decoration_handle_request_mode;
	wl_signal_add(&deco->events.request_mode, &handler->request_mode);
}

/* ------------------------------------------------------------------ */
/* Main                                                               */
/* ------------------------------------------------------------------ */

static void print_usage(const char *prog) {
	printf("Usage: %s [-s startup command]\n"
		"\n"
		"Arvit " ARVIT_VERSION " - Artan-Vitre Wayland compositor (F2).\n"
		"Example: %s -s /usr/bin/vitre-session\n",
		prog, prog);
}

int main(int argc, char *argv[]) {
	wlr_log_init(WLR_DEBUG, NULL);
	char *startup_cmd = NULL;

	int c;
	while ((c = getopt(argc, argv, "s:h")) != -1) {
		switch (c) {
		case 's':
			startup_cmd = optarg;
			break;
		case 'h':
		default:
			print_usage(argv[0]);
			return 0;
		}
	}
	if (optind < argc) {
		print_usage(argv[0]);
		return 0;
	}

	struct arvit_server server = {0};
	server.wl_display = wl_display_create();
	if (!server.wl_display) {
		wlr_log(WLR_ERROR, "Unable to create Wayland display");
		return 1;
	}
	struct wl_event_loop *loop =
		wl_display_get_event_loop(server.wl_display);
	server.backend = wlr_backend_autocreate(loop, &server.session);
	if (!server.backend) {
		wlr_log(WLR_ERROR, "Unable to create backend");
		wl_display_destroy(server.wl_display);
		return 1;
	}
	server.renderer = wlr_renderer_autocreate(server.backend);
	if (!server.renderer) {
		wlr_log(WLR_ERROR, "Unable to create renderer");
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}
	server.allocator =
		wlr_allocator_autocreate(server.backend, server.renderer);
	if (!server.allocator) {
		wlr_log(WLR_ERROR, "Unable to create allocator");
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}
	wlr_renderer_init_wl_display(server.renderer, server.wl_display);

	/* Hands-off protocol globals. Versions below match the maximum
	 * implemented by wlroots 0.18 for each interface. */
	server.compositor = wlr_compositor_create(server.wl_display,
		ARVIT_WL_COMPOSITOR_VERSION, server.renderer);
	wlr_subcompositor_create(server.wl_display);
	wlr_data_device_manager_create(server.wl_display);
	wlr_export_dmabuf_manager_v1_create(server.wl_display);
	wlr_screencopy_manager_v1_create(server.wl_display);
	wlr_data_control_manager_v1_create(server.wl_display);
	wlr_primary_selection_v1_device_manager_create(server.wl_display);
	wlr_viewporter_create(server.wl_display);
	wlr_single_pixel_buffer_manager_v1_create(server.wl_display);
	wlr_fractional_scale_manager_v1_create(server.wl_display, 1);
	wlr_presentation_create(server.wl_display, server.backend);

	server.scene = wlr_scene_create();
	if (!server.scene) {
		wlr_log(WLR_ERROR, "Unable to create scene");
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}

	server.output_layout = wlr_output_layout_create(server.wl_display);
	if (!server.output_layout) {
		wlr_log(WLR_ERROR, "Unable to create output layout");
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}
	server.scene_layout =
		wlr_scene_attach_output_layout(server.scene,
			server.output_layout);

	wl_list_init(&server.outputs);
	wl_list_init(&server.lock_surfaces);
	server.new_output.notify = server_new_output;
	wl_signal_add(&server.backend->events.new_output, &server.new_output);

	wl_list_init(&server.views);
	server.xdg_shell = wlr_xdg_shell_create(server.wl_display,
		ARVIT_XDG_SHELL_VERSION);
	server.new_xdg_toplevel.notify = server_new_xdg_toplevel;
	wl_signal_add(&server.xdg_shell->events.new_toplevel,
			&server.new_xdg_toplevel);
	server.new_xdg_popup.notify = server_new_xdg_popup;
	wl_signal_add(&server.xdg_shell->events.new_popup,
			&server.new_xdg_popup);

	wl_list_init(&server.layers);
	server.layer_shell = wlr_layer_shell_v1_create(server.wl_display,
		ARVIT_LAYER_SHELL_VERSION);
	server.new_layer_surface.notify = server_new_layer_surface;
	wl_signal_add(&server.layer_shell->events.new_surface,
		&server.new_layer_surface);

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	/* F2: Xwayland (lazy — the X server spawns on first X11 client). */
	server.xwayland = wlr_xwayland_create(server.wl_display,
		server.compositor, true);
	if (server.xwayland) {
		server.new_xwayland.notify = server_new_xwayland_surface;
		wl_signal_add(&server.xwayland->events.new_surface,
			&server.new_xwayland);
	} else {
		wlr_log(WLR_ERROR, "Unable to create Xwayland "
			"(X11 clients will not run)");
	}
#else
	wlr_log(WLR_INFO, "Arvit built without Xwayland "
		"(X11 clients unsupported)");
#endif

	/* F2: session lock + idle inhibition plumbing. */
	server.lock_manager =
		wlr_session_lock_manager_v1_create(server.wl_display);
	server.new_lock.notify = server_new_lock;
	wl_signal_add(&server.lock_manager->events.new_lock,
		&server.new_lock);
	wlr_idle_notifier_v1_create(server.wl_display);
	wlr_idle_inhibit_v1_create(server.wl_display);

	/* Decorations: Vitre always draws its own window chrome, negotiated
	 * over xdg-decoration (the legacy kde server-decoration manager is
	 * intentionally not advertised). */
	struct wlr_xdg_decoration_manager_v1 *xdg_decor_mgr =
		wlr_xdg_decoration_manager_v1_create(server.wl_display);
	static struct wl_listener new_toplevel_decoration;
	new_toplevel_decoration.notify = server_new_toplevel_decoration;
	wl_signal_add(&xdg_decor_mgr->events.new_toplevel_decoration,
		&new_toplevel_decoration);

	server.cursor = wlr_cursor_create();
	if (!server.cursor) {
		wlr_log(WLR_ERROR, "Unable to create cursor");
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}
	wlr_cursor_attach_output_layout(server.cursor, server.output_layout);
	server.cursor_mgr = wlr_xcursor_manager_create(NULL, 24);
	wlr_xcursor_manager_load(server.cursor_mgr, 1);
	wlr_cursor_set_xcursor(server.cursor, server.cursor_mgr, "left_ptr");

	server.cursor_motion.notify = server_cursor_motion;
	wl_signal_add(&server.cursor->events.motion, &server.cursor_motion);
	server.cursor_motion_absolute.notify = server_cursor_motion_absolute;
	wl_signal_add(&server.cursor->events.motion_absolute,
		&server.cursor_motion_absolute);
	server.cursor_button.notify = server_cursor_button;
	wl_signal_add(&server.cursor->events.button, &server.cursor_button);
	server.cursor_axis.notify = server_cursor_axis;
	wl_signal_add(&server.cursor->events.axis, &server.cursor_axis);
	server.cursor_frame.notify = server_cursor_frame;
	wl_signal_add(&server.cursor->events.frame, &server.cursor_frame);

	wl_list_init(&server.keyboards);
	server.new_input.notify = server_new_input;
	wl_signal_add(&server.backend->events.new_input, &server.new_input);
	server.seat = wlr_seat_create(server.wl_display, "seat0");
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	if (server.xwayland) {
		wlr_xwayland_set_seat(server.xwayland, server.seat);
	}
#endif
	server.request_cursor.notify = seat_request_cursor;
	wl_signal_add(&server.seat->events.request_set_cursor,
		&server.request_cursor);
	server.request_set_selection.notify = seat_request_set_selection;
	wl_signal_add(&server.seat->events.request_set_selection,
		&server.request_set_selection);

	const char *socket = wl_display_add_socket_auto(server.wl_display);
	if (!socket) {
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}

	if (!wlr_backend_start(server.backend)) {
		wlr_log(WLR_ERROR, "Unable to start backend");
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}

	setenv("WAYLAND_DISPLAY", socket, 1);
	if (startup_cmd) {
		if (fork() == 0) {
			execl("/bin/sh", "/bin/sh", "-c", startup_cmd, (void *)NULL);
		}
	}
	wlr_log(WLR_INFO, "Arvit " ARVIT_VERSION
		" running on WAYLAND_DISPLAY=%s", socket);
	wl_display_run(server.wl_display);

	wl_display_destroy_clients(server.wl_display);
	wl_display_destroy(server.wl_display);
	return 0;
}
