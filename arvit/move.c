/*
 * move.c — F6: interactive window moves for frameless Wayland clients.
 *
 * xdg-shell has no "move me" request and Qt exposes no way to send one, so
 * a frameless client cannot move its own window: QWidget.move() is a no-op
 * on Wayland and the position is the compositor's decision alone.
 *
 * The shell hands every app process a launch token (VITRE_WINDOW_TOKEN),
 * binds it to the window the app opened via `BIND:<token>:<window id>`, and
 * the app starts a drag by quoting that token in `BEGINMOVE:<token>`.
 *
 * From there the compositor drives the drag with its existing pointer grab:
 * the client keeps rendering its full window and simply gets moved, which
 * is exactly how a native window behaves.
 */
#include "arvit.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void move_bind_token(struct arvit_server *server, const char *token,
		struct arvit_view *view) {
	if (!server || !token || !view || !token[0]) {
		return;
	}

	/* Refresh an existing binding: app windows are rebuilt on relaunch. */
	for (int i = 0; i < ARVIT_MOVE_TOKEN_MAX; i++) {
		if (strcmp(server->move_bindings[i].token, token) == 0) {
			server->move_bindings[i].view = view;
			return;
		}
	}
	for (int i = 0; i < ARVIT_MOVE_TOKEN_MAX; i++) {
		if (server->move_bindings[i].token[0] == '\0') {
			snprintf(server->move_bindings[i].token,
				ARVIT_MOVE_TOKEN_LEN, "%s", token);
			server->move_bindings[i].view = view;
			wlr_log(WLR_DEBUG, "move: bound token '%s' -> %p",
				token, (void *)view);
			return;
		}
	}
	wlr_log(WLR_ERROR, "move: token table full, ignoring '%s'", token);
}

struct arvit_view *move_lookup_token(struct arvit_server *server,
		const char *token) {
	if (!server || !token || !token[0]) {
		return NULL;
	}
	for (int i = 0; i < ARVIT_MOVE_TOKEN_MAX; i++) {
		if (strcmp(server->move_bindings[i].token, token) == 0) {
			struct arvit_view *target = server->move_bindings[i].view;
			if (!target) {
				return NULL;
			}
			/* Safety guard: verify target is still present in active server->views */
			struct arvit_view *v;
			bool alive = false;
			wl_list_for_each(v, &server->views, link) {
				if (v == target) {
					alive = true;
					break;
				}
			}
			if (!alive) {
				server->move_bindings[i].token[0] = '\0';
				server->move_bindings[i].view = NULL;
				return NULL;
			}
			return target;
		}
	}
	return NULL;
}

void move_unbind_token(struct arvit_server *server, const char *token) {
	if (!server || !token) {
		return;
	}
	for (int i = 0; i < ARVIT_MOVE_TOKEN_MAX; i++) {
		if (strcmp(server->move_bindings[i].token, token) == 0) {
			server->move_bindings[i].token[0] = '\0';
			server->move_bindings[i].view = NULL;
			return;
		}
	}
}

void move_unbind_view(struct arvit_server *server, struct arvit_view *view) {
	if (!server || !view) {
		return;
	}
	for (int i = 0; i < ARVIT_MOVE_TOKEN_MAX; i++) {
		if (server->move_bindings[i].view == view) {
			server->move_bindings[i].token[0] = '\0';
			server->move_bindings[i].view = NULL;
		}
	}
}

bool move_begin(struct arvit_server *server, const char *token) {
	struct arvit_view *view = move_lookup_token(server, token);
	if (!view || !view->mapped || !view->tree) {
		wlr_log(WLR_ERROR, "move: no live window for token '%s'",
			token ? token : "(null)");
		return false;
	}
	if (view_is_desktop(view) || view_is_installer(view)) {
		return false;
	}

	/* The pointer must really be over the window. Without this check a
	 * stray or replayed IPC message could yank a window across the
	 * screen from the other side of the display. */
	struct wlr_surface *focused = server->seat
		? server->seat->pointer_state.focused_surface : NULL;
	if (!focused ||
			wlr_surface_get_root_surface(focused) != view_surface(view)) {
		wlr_log(WLR_ERROR,
			"move: pointer is not over the window (token '%s')", token);
		return false;
	}

	focus_view(view, view_surface(view));

	/* begin_interactive() re-derives the grab origin from the cursor, so
	 * the window follows the pointer from the exact spot grabbed. */
	if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel) {
		double sx = 0, sy = 0;
		double lx = server->cursor ? server->cursor->x : 0;
		double ly = server->cursor ? server->cursor->y : 0;
		struct wlr_surface *hit = wlr_xdg_surface_surface_at(
			view->xdg_toplevel->base, lx - view->x, ly - view->y,
			&sx, &sy);
		if (!hit) {
			wlr_log(WLR_ERROR, "move: pointer left the window surface");
			return false;
		}
	}

	begin_interactive(view, ARVIT_CURSOR_MOVE, 0);
	if (server->cursor_mode != ARVIT_CURSOR_MOVE) {
		wlr_log(WLR_ERROR, "move: interactive grab refused");
		return false;
	}

	wlr_log(WLR_INFO, "move: interactive move started for %p",
		(void *)view);
	return true;
}

bool resize_begin(struct arvit_server *server, const char *token, uint32_t edges) {
	struct arvit_view *view = move_lookup_token(server, token);
	if (!view || !view->mapped || !view->tree) {
		wlr_log(WLR_ERROR, "resize: no live window for token '%s'",
			token ? token : "(null)");
		return false;
	}
	if (view_is_desktop(view) || view_is_installer(view)) {
		return false;
	}

	struct wlr_surface *focused = server->seat
		? server->seat->pointer_state.focused_surface : NULL;
	if (!focused ||
			wlr_surface_get_root_surface(focused) != view_surface(view)) {
		wlr_log(WLR_ERROR,
			"resize: pointer is not over the window (token '%s')", token);
		return false;
	}

	focus_view(view, view_surface(view));

	if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel) {
		double sx = 0, sy = 0;
		double lx = server->cursor ? server->cursor->x : 0;
		double ly = server->cursor ? server->cursor->y : 0;
		struct wlr_surface *hit = wlr_xdg_surface_surface_at(
			view->xdg_toplevel->base, lx - view->x, ly - view->y,
			&sx, &sy);
		if (!hit) {
			wlr_log(WLR_ERROR, "resize: pointer left the window surface");
			return false;
		}
	}

	begin_interactive(view, ARVIT_CURSOR_RESIZE, edges);
	if (server->cursor_mode != ARVIT_CURSOR_RESIZE) {
		wlr_log(WLR_ERROR, "resize: interactive grab refused");
		return false;
	}

	wlr_log(WLR_INFO, "resize: interactive resize started for %p (edges %u)",
		(void *)view, edges);
	return true;
}