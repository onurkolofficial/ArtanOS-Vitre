/*
 * workspace.c â€” F5 virtual desktops, F6 interactive window moves.
 */
#include "arvit.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int workspace_clamp(int ws) {
	if (ws < 0) {
		return 0;
	}
	if (ws >= ARVIT_MAX_WORKSPACES) {
		return ARVIT_MAX_WORKSPACES - 1;
	}
	return ws;
}

bool view_visible_on_active_workspace(struct arvit_view *view) {
	if (!view || !view->server) {
		return false;
	}
	/* The desktop is always present on every workspace. */
	if (view_is_desktop(view) || view_is_night_light(view)) {
		return true;
	}
	return view->workspace == view->server->active_workspace;
}

bool view_is_visible(struct arvit_view *view) {
	if (!view || !view->mapped) {
		return false;
	}
	if (view->minimized) {
		return false;
	}
	return view_visible_on_active_workspace(view);
}

bool view_set_minimized(struct arvit_view *view, bool minimized) {
	if (!view || !view->server) {
		return false;
	}
	/* The desktop hosts the panel, dock and wallpaper: it is never
	 * minimized. */
	if (view_is_desktop(view) || view_is_night_light(view)) {
		return false;
	}
	if (view->minimized == minimized) {
		return true;
	}

	struct arvit_server *server = view->server;
	view->minimized = minimized;

	if (minimized) {
		wlr_scene_node_set_enabled(&view->tree->node, false);
		if (server->focused_view == view) {
			server->focused_view = NULL;
			wlr_seat_keyboard_clear_focus(server->seat);
			focus_topmost(server);
		}
		wlr_log(WLR_INFO, "Arvit: minimized view %p", (void *)view);
		return true;
	}

	/* Restoring a window that lives on another workspace brings it here,
	 * otherwise the user would "restore" it into thin air. */
	if (view->workspace != server->active_workspace) {
		view->workspace = server->active_workspace;
	}

	wlr_scene_node_set_enabled(&view->tree->node, true);
	focus_view(view, view_surface(view));
	wlr_log(WLR_INFO, "Arvit: restored view %p to workspace %d",
		(void *)view, server->active_workspace);
	return true;
}

bool view_toggle_minimized(struct arvit_view *view) {
	if (!view) {
		return false;
	}
	return view_set_minimized(view, !view->minimized);
}

void view_init_workspace(struct arvit_view *view) {
	if (!view || !view->server) {
		return;
	}
	/*
	 * A returning app goes back to the workspace it was pinned to. This is
	 * what makes workspace assignment survive logout: views cannot be
	 * persisted, so the mapping is restored from the app id instead.
	 */
	const char *app_id = NULL;
	if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel != NULL) {
		app_id = view->xdg_toplevel->app_id;
	}
	int saved = app_id != NULL ? state_lookup_workspace(app_id) : -1;
	if (saved >= 0) {
		view->workspace = saved;
		return;
	}
	/* New windows inherit whichever workspace is currently shown. */
	view->workspace = view->server->active_workspace;
}

/* Applies the active-workspace visibility rule to a single view. */
static void view_apply_visibility(struct arvit_view *view) {
	if (!view || !view->tree) {
		return;
	}
	/* The desktop surface hosts the wallpaper, panel, dock and every
	 * embedded window â€” it is a permanent fixture of the session, not a
	 * workspace member. Hiding it on a workspace switch would blank the
	 * whole screen. */
	if (view_is_desktop(view) || view_is_night_light(view)) {
		wlr_scene_node_set_enabled(&view->tree->node, true);
		return;
	}
	wlr_scene_node_set_enabled(&view->tree->node, view_is_visible(view));
}

void workspace_set_active(struct arvit_server *server, int ws) {
	if (!server) {
		return;
	}
	int target = workspace_clamp(ws);
	if (target == server->active_workspace) {
		return;
	}
	server->active_workspace = target;
	state_save(server);

	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		view_apply_visibility(view);
	}

	/* Focus must follow the workspace switch: the previously focused view
	 * is now hidden, otherwise keyboard input would go to an invisible
	 * client. */
	if (server->focused_view && !view_is_visible(server->focused_view)) {
		server->focused_view = NULL;
		wlr_seat_keyboard_clear_focus(server->seat);
	}
	focus_topmost(server);
}

bool workspace_move_view(struct arvit_server *server, struct arvit_view *view, int ws) {
	if (!server || !view) {
		return false;
	}
	/* The desktop cannot be tagged: it belongs to the whole session. */
	if (view_is_desktop(view)) {
		return false;
	}
	int target = workspace_clamp(ws);
	if (target == view->workspace) {
		return true;
	}
	view->workspace = target;
	view_apply_visibility(view);
	/* Persist immediately: pinning a window is the user-visible act, and
	 * they may log out right after without switching workspaces. */
	state_save(server);

	if (!view_is_visible(view) && server->focused_view == view) {
		server->focused_view = NULL;
		wlr_seat_keyboard_clear_focus(server->seat);
		focus_topmost(server);
	} else if (view_is_visible(view)) {
		focus_view(view, view_surface(view));
	}
	return true;
}

int workspace_view_count(struct arvit_server *server, int ws) {
	if (!server) {
		return 0;
	}
	bool all = (ws < 0);
	int target = workspace_clamp(ws);
	int count = 0;
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		if (!view->mapped) {
			continue;
		}
		/* Desktop is a permanent fixture, not a workspace member. */
		if (view_is_desktop(view) || view_is_night_light(view)) {
			continue;
		}
		if (all || view->workspace == target) {
			count++;
		}
	}
	return count;
}
