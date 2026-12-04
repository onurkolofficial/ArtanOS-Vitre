/*
 * input.c — Keyboard, pointer, cursor, and seat handling.
 */
#include "arvit.h"

#include <errno.h>
#include <limits.h>
#include <poll.h>
#include <stdio.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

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

/* ------------------------------------------------------------------ */
/* Global media keys                                                  */
/* ------------------------------------------------------------------ */

/*
 * Volume/brightness keys must work no matter which client has keyboard
 * focus.  The hardware action itself (wpctl, brightnessctl, OSD) lives in
 * the shell, so the compositor only forwards a command over the shell's
 * existing Unix socket.
 */
static const char *media_key_command(xkb_keysym_t sym) {
	switch (sym) {
	case XKB_KEY_XF86AudioRaiseVolume:
		return "MEDIA:volume_up\n";
	case XKB_KEY_XF86AudioLowerVolume:
		return "MEDIA:volume_down\n";
	case XKB_KEY_XF86AudioMute:
		return "MEDIA:volume_mute\n";
	case XKB_KEY_XF86AudioMicMute:
		return "MEDIA:mic_mute\n";
	case XKB_KEY_XF86MonBrightnessUp:
		return "MEDIA:brightness_up\n";
	case XKB_KEY_XF86MonBrightnessDown:
		return "MEDIA:brightness_down\n";
	default:
		return NULL;
	}
}

static int connect_shell_socket(const char *path) {
	int fd = socket(AF_UNIX,
		SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
	if (fd < 0) {
		return -1;
	}

	struct sockaddr_un addr = {0};
	addr.sun_family = AF_UNIX;
	snprintf(addr.sun_path, sizeof(addr.sun_path), "%s", path);

	if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
		if (errno != EINPROGRESS) {
			close(fd);
			return -1;
		}
		struct pollfd pfd = {
			.fd = fd,
			.events = POLLOUT,
		};
		if (poll(&pfd, 1, 10) <= 0) {
			close(fd);
			return -1;
		}
		int err = 0;
		socklen_t len = sizeof(err);
		if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &err, &len) < 0 ||
				err != 0) {
			close(fd);
			return -1;
		}
	}

	return fd;
}

static void send_shell_command(const char *command) {
	const char *runtime = getenv("XDG_RUNTIME_DIR");
	char runtime_path[PATH_MAX];
	const char *candidates[2];
	int count = 0;

	if (runtime && runtime[0]) {
		snprintf(runtime_path, sizeof(runtime_path),
			"%s/vitre-shell.sock", runtime);
		candidates[count++] = runtime_path;
	}
	candidates[count++] = "/tmp/vitre-shell.sock";

	for (int i = 0; i < count; i++) {
		int fd = connect_shell_socket(candidates[i]);
		if (fd < 0) {
			continue;
		}
		ssize_t ignored = send(fd, command, strlen(command),
			MSG_NOSIGNAL);
		(void)ignored;
		close(fd);
		return;
	}
}

static bool handle_media_key(xkb_keysym_t sym) {
	const char *command = media_key_command(sym);
	if (!command) {
		return false;
	}
	send_shell_command(command);
	return true;
}

static bool handle_keybinding(struct arvit_server *server, xkb_keysym_t sym,
		uint32_t modifiers) {
	if (!(modifiers & WLR_MODIFIER_CTRL) || !(modifiers & WLR_MODIFIER_ALT)) {
		return false;
	}
	if (sym < XKB_KEY_F1 || sym > XKB_KEY_F6) {
		return false;
	}
	/* F4: VT switch blocked while session is locked. */
	if (server->locked) {
		return true;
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
	bool media_key = false;
	for (int i = 0; i < nsyms; i++) {
		if (media_key_command(syms[i])) {
			media_key = true;
			break;
		}
	}

	bool handled = false;
	if (event->state == WL_KEYBOARD_KEY_STATE_PRESSED) {
		uint32_t modifiers =
			wlr_keyboard_get_modifiers(keyboard->keyboard);
		for (int i = 0; i < nsyms; i++) {
			if (handle_keybinding(server, syms[i], modifiers)) {
				handled = true;
				break;
			}
			if (handle_media_key(syms[i])) {
				handled = true;
				break;
			}
		}
	}

	if (!handled) {
		/* F4: keyboard events not forwarded during session lock. */
		if (server->locked) {
			return;
		}
		/* The press was consumed above; do not leak its release. */
		if (media_key) {
			return;
		}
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

void server_new_input(struct wl_listener *listener, void *data) {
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
	case WLR_INPUT_DEVICE_TOUCH:
		/* F4: attach touch device to cursor; events are handled
		 * by the cursor touch signal listeners wired in core.c. */
		wlr_cursor_attach_input_device(server->cursor, device);
		server->has_touch = true;
		break;
	default:
		break;
	}
	uint32_t caps = WL_SEAT_CAPABILITY_POINTER;
	if (!wl_list_empty(&server->keyboards)) {
		caps |= WL_SEAT_CAPABILITY_KEYBOARD;
	}
	if (server->has_touch) {
		caps |= WL_SEAT_CAPABILITY_TOUCH;
	}
	wlr_seat_set_capabilities(server->seat, caps);
}

void seat_request_cursor(struct wl_listener *listener, void *data) {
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

void seat_request_set_selection(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, request_set_selection);
	struct wlr_seat_request_set_selection_event *event = data;
	wlr_seat_set_selection(server->seat, event->source, event->serial);
}

/* ------------------------------------------------------------------ */
/* Pointer / hit-testing                                              */
/* ------------------------------------------------------------------ */

static bool view_at(struct arvit_view *view, double lx, double ly,
		struct wlr_surface **surface, double *sx, double *sy) {
	if (!view || !view->mapped) {
		return false;
	}
	if (view_is_night_light(view)) {
		return false;
	}
	if (view->type == ARVIT_VIEW_XDG) {
		if (!view->xdg_toplevel || !view->xdg_toplevel->base) {
			return false;
		}
		struct wlr_box geo_box = {0};
		wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &geo_box);
		double rel_x = lx - view->x;
		double rel_y = ly - view->y;

		/* If view has Vitre SSD enabled */
		if (view->ssd.enabled) {
			int width = view->ssd.width > 0 ? view->ssd.width : (geo_box.width > 0 ? geo_box.width : 640);
			if (rel_x >= 0 && rel_x < width && rel_y >= 0 && rel_y < ARVIT_SSD_TITLEBAR_H) {
				if (surface) *surface = NULL; /* SSD chrome, not client surface */
				if (sx) *sx = rel_x;
				if (sy) *sy = rel_y;
				return true;
			}
			/* Client contents are offset downward by ARVIT_SSD_TITLEBAR_H */
			rel_y -= ARVIT_SSD_TITLEBAR_H;
		}

		double view_sx = rel_x + geo_box.x;
		double view_sy = rel_y + geo_box.y;
		double _sx, _sy;
		struct wlr_surface *_surface = wlr_xdg_surface_surface_at(
			view->xdg_toplevel->base, view_sx, view_sy, &_sx, &_sy);
		if (_surface) {
			if (sx) *sx = _sx;
			if (sy) *sy = _sy;
			if (surface) *surface = _surface;
			return true;
		}
		return false;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	if (view->type == ARVIT_VIEW_XWAYLAND) {
		struct wlr_xwayland_surface *xsurface = view->xwayland_surface;
		if (!xsurface || !xsurface->surface) {
			return false;
		}
		double _sx, _sy;
		struct wlr_surface *_surface = wlr_surface_surface_at(
			xsurface->surface, lx - xsurface->x, ly - xsurface->y,
			&_sx, &_sy);
		if (_surface) {
			if (sx) *sx = _sx;
			if (sy) *sy = _sy;
			if (surface) *surface = _surface;
			return true;
		}
	}
#endif
	return false;
}

static struct arvit_view *desktop_view_at(struct arvit_server *server,
		double lx, double ly, struct wlr_surface **surface,
		double *sx, double *sy) {
	/* Check if desktop has an active popup (e.g. dock context menu, preview)
	 * at this position. Shell popups must take priority over client windows. */
	struct arvit_view *desktop = NULL;
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		if (view->mapped && view_is_desktop(view)) {
			desktop = view;
			break;
		}
	}
	if (desktop && desktop->type == ARVIT_VIEW_XDG && desktop->xdg_toplevel && desktop->xdg_toplevel->base) {
		double view_sx = lx - desktop->x;
		double view_sy = ly - desktop->y;
		double _sx, _sy;
		struct wlr_surface *_surf = wlr_xdg_surface_surface_at(
			desktop->xdg_toplevel->base, view_sx, view_sy, &_sx, &_sy);
		if (_surf && _surf != view_surface(desktop)) {
			if (sx) *sx = _sx;
			if (sy) *sy = _sy;
			if (surface) *surface = _surf;
			return desktop;
		}
	}

	/* 1. Prioritize system dialogs, floating HUD islands, and top previews */
	wl_list_for_each(view, &server->views, link) {
		if (!view_is_visible(view) || (!view->is_system_dialog && !view->is_preview)) {
			continue;
		}
		if (view_at(view, lx, ly, surface, sx, sy)) {
			return view;
		}
	}

	/* 2. Normal application views (including fullscreen backdrops/overlays) */
	wl_list_for_each(view, &server->views, link) {
		if (!view_is_visible(view) || view->is_system_dialog || view->is_preview) {
			continue;
		}
		if (view_at(view, lx, ly, surface, sx, sy)) {
			return view;
		}
	}
	return NULL;
}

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

static void process_cursor_move(struct arvit_server *server, uint32_t time) {
	(void)time;
	struct arvit_view *view = server->grabbed_view;
	if (!view) {
		return;
	}
	int nx = (int)(server->cursor->x - server->grab_x);
	int ny = (int)(server->cursor->y - server->grab_y);
	if (view->type == ARVIT_VIEW_XDG) {
		view_set_position(view, nx, ny);
		return;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	if (view->type == ARVIT_VIEW_XWAYLAND) {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		if (s) {
			wlr_xwayland_surface_configure(s, (int16_t)nx, (int16_t)ny,
				s->width, s->height);
		}
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node, nx, ny);
		}
	}
#endif
}

static void process_cursor_resize(struct arvit_server *server,
		uint32_t time) {
	(void)time;
	struct arvit_view *view = server->grabbed_view;
	if (!view) {
		return;
	}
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
	int rw = new_right - new_left;
	int rh = new_bottom - new_top;
	if (view->ssd.enabled && rh > ARVIT_SSD_TITLEBAR_H) {
		rh -= ARVIT_SSD_TITLEBAR_H;
	}
	view_set_position(view, new_left - geo_box.x, new_top - geo_box.y);
	wlr_xdg_toplevel_set_size(view->xdg_toplevel, rw, rh);
}

static struct wlr_surface *ptr_grab_surface = NULL;
static double ptr_grab_origin_x = 0.0;
static double ptr_grab_origin_y = 0.0;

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

	/* Implicit pointer grab: while a mouse button is held down, keep sending
	 * motion events to the surface where the drag started (e.g. desktop
	 * marquee selection continuing smoothly behind open windows) instead of
	 * switching pointer focus to another window mid-drag.
	 *
	 * The focused_surface check was dropped: once the cursor moves over a
	 * focused application window wlroots retargets pointer focus there and
	 * the desktop marquee would freeze. Instead we forcibly re-enter the
	 * grab surface on every motion so Qt keeps receiving cursor updates and
	 * the rubber band keeps tracking under the finger/mouse. */
	if (seat->pointer_state.button_count > 0 && ptr_grab_surface) {
		double gsx = server->cursor->x - ptr_grab_origin_x;
		double gsy = server->cursor->y - ptr_grab_origin_y;
		wlr_seat_pointer_notify_enter(seat, ptr_grab_surface, gsx, gsy);
		wlr_seat_pointer_notify_motion(seat, time, gsx, gsy);
		wlr_seat_pointer_notify_frame(seat);
		return;
	}

	surface =
		layer_surface_at(server, server->cursor->x, server->cursor->y,
			&sx, &sy);
	struct arvit_view *view = NULL;
	if (!surface) {
		view = desktop_view_at(server,
			server->cursor->x, server->cursor->y, &surface, &sx, &sy);
	}

	/* Clear SSD hover states on any view that is no longer hovered */
	struct arvit_view *v;
	wl_list_for_each(v, &server->views, link) {
		if (v->ssd.enabled && v->ssd.hover != ARVIT_SSD_HOVER_NONE) {
			if (v != view || surface != NULL) {
				view_ssd_handle_motion(v, -1, -1);
			}
		}
	}

	if (view && view->mapped && view->ssd.enabled && !surface) {
		/* Pointer is directly over this view's SSD titlebar */
		view_ssd_handle_motion(view, sx, sy);
		wlr_cursor_set_xcursor(server->cursor, server->cursor_mgr, "left_ptr");
		wlr_seat_pointer_clear_focus(seat);
		wlr_seat_pointer_notify_frame(seat);
		return;
	}

	if (!surface) {
		ptr_grab_surface = NULL;
		wlr_cursor_set_xcursor(server->cursor, server->cursor_mgr,
			"left_ptr");
		wlr_seat_pointer_clear_focus(seat);
		return;
	}
	if (seat->pointer_state.button_count == 0) {
		ptr_grab_surface = surface;
		ptr_grab_origin_x = server->cursor->x - sx;
		ptr_grab_origin_y = server->cursor->y - sy;
	}
	wlr_seat_pointer_notify_enter(seat, surface, sx, sy);
	wlr_seat_pointer_notify_motion(seat, time, sx, sy);
	wlr_seat_pointer_notify_frame(seat);
}

void server_cursor_motion(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_motion);
	struct wlr_pointer_motion_event *event = data;
	wlr_cursor_move(server->cursor, NULL,
		event->delta_x, event->delta_y);
	process_cursor_motion(server, event->time_msec);
}

void server_cursor_motion_absolute(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_motion_absolute);
	struct wlr_pointer_motion_absolute_event *event = data;
	wlr_cursor_warp_absolute(server->cursor, &event->pointer->base,
		event->x, event->y);
	process_cursor_motion(server, event->time_msec);
}

void server_cursor_button(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_button);
	struct wlr_pointer_button_event *event = data;

	if (server->locked) {
		wlr_seat_pointer_notify_button(server->seat,
			event->time_msec, event->button, event->state);
		wlr_seat_pointer_notify_frame(server->seat);
		return;
	}

	/* Capture the surface under the cursor when the first pointer button is
	 * pressed (button_count transitions 0 → 1). wlroots has already incremented
	 * button_count by the time this handler runs, so we compare against the
	 * previous count to detect the transition. While any button is held, motion
	 * events are delivered to this capture surface even if the pointer moves
	 * over another window — this lets desktop marquee selection continue
	 * smoothly behind applications instead of freezing when focus retargets. */
	if (event->state == WL_POINTER_BUTTON_STATE_PRESSED &&
	    server->seat->pointer_state.button_count == 1) {
		double csx = 0, csy = 0;
		struct wlr_surface *csurface =
		    layer_surface_at(server, server->cursor->x, server->cursor->y,
			&csx, &csy);
		if (!csurface) {
			struct arvit_view *cview =
			    desktop_view_at(server, server->cursor->x, server->cursor->y,
				&csurface, &csx, &csy);
			(void)cview;
		}
		if (csurface) {
			ptr_grab_surface = csurface;
			ptr_grab_origin_x = server->cursor->x - csx;
			ptr_grab_origin_y = server->cursor->y - csy;
		}
	}

	/* If releasing a button: end interactive move/resize or implicit pointer
	 * grab without switching focus to whatever window is under the release
	 * position. */
	if (event->state == WL_POINTER_BUTTON_STATE_RELEASED) {
		if (server->cursor_mode != ARVIT_CURSOR_PASSTHROUGH) {
			server->cursor_mode = ARVIT_CURSOR_PASSTHROUGH;
			server->grabbed_view = NULL;
			ptr_grab_surface = NULL;
			wlr_seat_pointer_notify_frame(server->seat);
			process_cursor_motion(server, event->time_msec);
			return;
		}
		if (ptr_grab_surface &&
				server->seat->pointer_state.focused_surface == ptr_grab_surface) {
			wlr_seat_pointer_notify_button(server->seat,
				event->time_msec, event->button, event->state);
			wlr_seat_pointer_notify_frame(server->seat);
			if (server->seat->pointer_state.button_count == 0) {
				ptr_grab_surface = NULL;
				process_cursor_motion(server, event->time_msec);
			}
			return;
		}
	}

	double sx = 0, sy = 0;
	struct wlr_surface *surface =
		layer_surface_at(server, server->cursor->x, server->cursor->y,
			&sx, &sy);

	struct arvit_view *view = NULL;
	if (!surface) {
		view = desktop_view_at(server,
			server->cursor->x, server->cursor->y, &surface, &sx, &sy);
	}

	if (view && view->mapped && view->ssd.enabled && !surface) {
		/* Click was on the SSD titlebar */
		ptr_grab_surface = NULL;
		focus_view(view, view_surface(view));
		view_ssd_handle_button(view, sx, sy, event->button, event->state, event->time_msec);
		wlr_seat_pointer_notify_frame(server->seat);
		return;
	}

	if (surface) {
		if (server->seat->pointer_state.button_count == 0) {
			ptr_grab_surface = surface;
			ptr_grab_origin_x = server->cursor->x - sx;
			ptr_grab_origin_y = server->cursor->y - sy;
		}
		wlr_seat_pointer_notify_enter(server->seat, surface, sx, sy);
	}

	if (view && view->mapped) {
		struct arvit_view *active_child = NULL;
		struct arvit_view *cv;
		wl_list_for_each(cv, &server->views, link) {
			if (cv != view && cv->mapped && !cv->minimized && cv->tree
					&& cv->type == ARVIT_VIEW_XDG && cv->xdg_toplevel
					&& view->type == ARVIT_VIEW_XDG && view->xdg_toplevel
					&& cv->xdg_toplevel->parent == view->xdg_toplevel) {
				active_child = cv;
				break;
			}
		}
		if (active_child) {
			focus_view(view, surface ? surface : view_surface(view));
			focus_view(active_child, view_surface(active_child));
		} else {
			focus_view(view, surface ? surface : view_surface(view));
		}
	}

	wlr_seat_pointer_notify_button(server->seat,
		event->time_msec, event->button, event->state);
	wlr_seat_pointer_notify_frame(server->seat);

	if (event->state == WL_POINTER_BUTTON_STATE_RELEASED) {
		server->cursor_mode = ARVIT_CURSOR_PASSTHROUGH;
		server->grabbed_view = NULL;
		return;
	}

	if (view && view->mapped) {
		wlr_log(WLR_DEBUG, "Arvit: click layout=%.0f,%.0f -> "
			"surface=%.0f,%.0f (reqscale=%.1f)",
			server->cursor->x, server->cursor->y, sx, sy,
			arvit_output_scale());

		/* Super (Logo) or Alt + Click allows moving/resizing any window */
		struct wlr_keyboard *kb = wlr_seat_get_keyboard(server->seat);
		uint32_t mods = kb ? wlr_keyboard_get_modifiers(kb) : 0;
		if (!view_is_desktop(view) && (mods & (WLR_MODIFIER_LOGO | WLR_MODIFIER_ALT))) {
			if (event->button == BTN_LEFT) {
				begin_interactive(view, ARVIT_CURSOR_MOVE, 0);
				return;
			} else if (event->button == BTN_RIGHT) {
				begin_interactive(view, ARVIT_CURSOR_RESIZE, WLR_EDGE_BOTTOM | WLR_EDGE_RIGHT);
				return;
			}
		}
	}
}

void server_cursor_axis(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_axis);
	struct wlr_pointer_axis_event *event = data;
	wlr_seat_pointer_notify_axis(server->seat,
		event->time_msec, event->orientation, event->delta,
		event->delta_discrete, event->source,
		event->relative_direction);
	wlr_seat_pointer_notify_frame(server->seat);
}

void server_cursor_frame(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_frame);
	(void)data;
	wlr_seat_pointer_notify_frame(server->seat);
}

/* ------------------------------------------------------------------ */
/* F4: Touch event handlers                                           */
/* ------------------------------------------------------------------ */

/* Hit-test a single view for touch coordinates. */
static bool view_at_touch(struct arvit_view *view, double lx, double ly,
		struct wlr_surface **surface, double *sx, double *sy) {
	if (!view->mapped || view_is_night_light(view)) {
		return false;
	}
	if (view->type == ARVIT_VIEW_XDG) {
		double rel_x = lx - view->x;
		double rel_y = ly - view->y;
		if (view->ssd.enabled) {
			rel_y -= ARVIT_SSD_TITLEBAR_H;
		}
		double view_sx = rel_x;
		double view_sy = rel_y;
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
	if (view->type == ARVIT_VIEW_XWAYLAND) {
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
	}
#endif
	return false;
}

void server_cursor_touch_down(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_touch_down);
	struct wlr_touch_down_event *event = data;
	struct wlr_seat *seat = server->seat;

	double lx, ly;
	wlr_cursor_absolute_to_layout_coords(server->cursor,
		&event->touch->base, event->x, event->y, &lx, &ly);

	double sx, sy;
	struct wlr_surface *surface = NULL;

	/* Check layer surfaces first (overlay/top), then views. */
	struct arvit_layer *layer;
	wl_list_for_each(layer, &server->layers, link) {
		if (!layer->mapped) {
			continue;
		}
		double surf_sx, surf_sy;
		struct wlr_surface *s = wlr_surface_surface_at(
			layer->layer_surface->surface, lx, ly,
			&surf_sx, &surf_sy);
		if (s) {
			surface = s;
			sx = surf_sx;
			sy = surf_sy;
			break;
		}
	}
	if (!surface) {
		struct arvit_view *view;
		/* 1. Prioritize system dialogs / HUDs */
		wl_list_for_each(view, &server->views, link) {
			if (!view_is_visible(view) || (!view->is_system_dialog && !view->is_preview)) {
				continue;
			}
			if (view_at_touch(view, lx, ly, &surface, &sx, &sy)) {
				break;
			}
		}
		/* 2. Normal application views */
		if (!surface) {
			wl_list_for_each(view, &server->views, link) {
				if (!view_is_visible(view) || view->is_system_dialog || view->is_preview) {
					continue;
				}
				if (view_at_touch(view, lx, ly, &surface, &sx, &sy)) {
					break;
				}
			}
		}
	}

	if (surface) {
		wlr_seat_touch_notify_down(seat, surface,
			event->time_msec, event->touch_id, sx, sy);
	}
}

void server_cursor_touch_up(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_touch_up);
	struct wlr_touch_up_event *event = data;
	wlr_seat_touch_notify_up(server->seat,
		event->time_msec, event->touch_id);
}

void server_cursor_touch_motion(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_touch_motion);
	struct wlr_touch_motion_event *event = data;
	struct wlr_seat *seat = server->seat;

	double lx, ly;
	wlr_cursor_absolute_to_layout_coords(server->cursor,
		&event->touch->base, event->x, event->y, &lx, &ly);

	double sx, sy;
	struct wlr_surface *surface = NULL;

	struct arvit_view *view;
	/* 1. Prioritize system dialogs / HUDs */
	wl_list_for_each(view, &server->views, link) {
		if (!view_is_visible(view) || (!view->is_system_dialog && !view->is_preview)) {
			continue;
		}
		if (view_at_touch(view, lx, ly, &surface, &sx, &sy)) {
			break;
		}
	}
	/* 2. Normal application views */
	if (!surface) {
		wl_list_for_each(view, &server->views, link) {
			if (!view_is_visible(view) || view->is_system_dialog || view->is_preview) {
				continue;
			}
			if (view_at_touch(view, lx, ly, &surface, &sx, &sy)) {
				break;
			}
		}
	}

	if (surface) {
		wlr_seat_touch_notify_motion(seat,
			event->time_msec, event->touch_id, sx, sy);
	}
}

void server_cursor_touch_cancel(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_touch_cancel);
	struct wlr_touch_cancel_event *event = data;
	wlr_seat_touch_notify_cancel(server->seat,
		server->seat->pointer_state.focused_client);
	(void)event;
}

void server_cursor_touch_frame(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_touch_frame);
	(void)data;
	wlr_seat_touch_notify_frame(server->seat);
}

/* ------------------------------------------------------------------ */
/* F4: Touchpad gesture forwarding (swipe / pinch / hold)             */
/* ------------------------------------------------------------------ */

void server_cursor_swipe_begin(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_swipe_begin);
	struct wlr_pointer_swipe_begin_event *event = data;
	wlr_pointer_gestures_v1_send_swipe_begin(server->gestures,
		server->seat, event->time_msec, event->fingers);
}

void server_cursor_swipe_update(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_swipe_update);
	struct wlr_pointer_swipe_update_event *event = data;
	wlr_pointer_gestures_v1_send_swipe_update(server->gestures,
		server->seat, event->time_msec, event->dx, event->dy);
}

void server_cursor_swipe_end(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_swipe_end);
	struct wlr_pointer_swipe_end_event *event = data;
	wlr_pointer_gestures_v1_send_swipe_end(server->gestures,
		server->seat, event->time_msec, event->cancelled);
}

void server_cursor_pinch_begin(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_pinch_begin);
	struct wlr_pointer_pinch_begin_event *event = data;
	wlr_pointer_gestures_v1_send_pinch_begin(server->gestures,
		server->seat, event->time_msec, event->fingers);
}

void server_cursor_pinch_update(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_pinch_update);
	struct wlr_pointer_pinch_update_event *event = data;
	wlr_pointer_gestures_v1_send_pinch_update(server->gestures,
		server->seat, event->time_msec, event->dx, event->dy,
		event->scale, event->rotation);
}

void server_cursor_pinch_end(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_pinch_end);
	struct wlr_pointer_pinch_end_event *event = data;
	wlr_pointer_gestures_v1_send_pinch_end(server->gestures,
		server->seat, event->time_msec, event->cancelled);
}

void server_cursor_hold_begin(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_hold_begin);
	struct wlr_pointer_hold_begin_event *event = data;
	wlr_pointer_gestures_v1_send_hold_begin(server->gestures,
		server->seat, event->time_msec, event->fingers);
}

void server_cursor_hold_end(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, cursor_hold_end);
	struct wlr_pointer_hold_end_event *event = data;
	wlr_pointer_gestures_v1_send_hold_end(server->gestures,
		server->seat, event->time_msec, event->cancelled);
}
