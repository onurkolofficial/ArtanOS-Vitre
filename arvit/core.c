/*
 * core.c â€” Main compositor entry, helpers, focus, output management.
 */
#ifndef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#endif
#ifndef _DEFAULT_SOURCE
#define _DEFAULT_SOURCE 1
#endif
#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#include <getopt.h>
#include <signal.h>
#include <stdio.h>
#include <math.h>
#include <errno.h>
#include <unistd.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>

#include "arvit.h"

/* ------------------------------------------------------------------ */
/* Helpers                                                            */
/* ------------------------------------------------------------------ */

struct wlr_output *first_output(struct arvit_server *server) {
	struct arvit_output *output;
	wl_list_for_each(output, &server->outputs, link) {
		return output->wlr_output;
	}
	return NULL;
}

void size_view_to_output(struct arvit_view *view) {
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
		wlr_xdg_surface_schedule_configure(view->xdg_toplevel->base);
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

void workspace_set_work_area(struct arvit_server *server, int x, int y,
		int width, int height) {
	if (!server) {
		return;
	}
	if (width <= 0 || height <= 0) {
		server->work_area.valid = false;
		return;
	}
	server->work_area.x = x;
	server->work_area.y = y;
	server->work_area.width = width;
	server->work_area.height = height;
	server->work_area.valid = true;
	wlr_log(WLR_INFO, "Arvit: work area %dx%d+%d+%d",
		width, height, x, y);
}

void size_view_to_work_area(struct arvit_view *view) {
	struct arvit_server *server = view ? view->server : NULL;
	struct wlr_output *wlr_output = first_output(server);
	if (!server || !wlr_output) {
		return;
	}

	int out_w, out_h;
	wlr_output_effective_resolution(wlr_output, &out_w, &out_h);

	int x = 0, y = 0, width = out_w, height = out_h;
	if (server->work_area.valid) {
		x = server->work_area.x;
		y = server->work_area.y;
		/* A stale report (panel just resized, screen just changed)
		 * must never produce a zero/negative usable area. */
		if (server->work_area.width > 0 && server->work_area.width <= out_w) {
			width = server->work_area.width;
		}
		if (server->work_area.height > 0 && server->work_area.height <= out_h) {
			height = server->work_area.height;
		}
	}

	if (view->type == ARVIT_VIEW_XDG) {
		view->x = x;
		view->y = y;
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node, x, y);
		}
		int client_h = height;
		if (view->ssd.enabled && client_h > ARVIT_SSD_TITLEBAR_H) {
			client_h -= ARVIT_SSD_TITLEBAR_H;
		}
		wlr_xdg_toplevel_set_size(view->xdg_toplevel,
			(uint32_t)width, (uint32_t)client_h);
		wlr_xdg_surface_schedule_configure(view->xdg_toplevel->base);
		return;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	else {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		if (!s) {
			return;
		}
		wlr_xwayland_surface_configure(s, (int16_t)x, (int16_t)y,
			(uint16_t)width, (uint16_t)height);
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node, x, y);
		}
	}
#endif
}

/* Records the client's current geometry so unmaximize can put it back. */
static void view_save_geometry(struct arvit_view *view) {
	if (!view || view->type != ARVIT_VIEW_XDG || !view->xdg_toplevel) {
		return;
	}
	struct wlr_box geo;
	wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &geo);
	if (geo.width <= 0 || geo.height <= 0) {
		return;
	}
	view->saved_x = view->x;
	view->saved_y = view->y;
	view->saved_width = geo.width;
	view->saved_height = geo.height;
	view->has_saved_geometry = true;
}

bool view_set_maximized(struct arvit_view *view, bool maximized) {
	if (!view || !view->server || view->type != ARVIT_VIEW_XDG
			|| !view->xdg_toplevel) {
		return false;
	}
	/* The desktop is the shell's own surface; it is never maximized.
	 * The fixed-size installer wizard is also locked against maximization. */
	if (view_is_desktop(view) || view_is_installer(view)) {
		return false;
	}
	/* A fullscreen view owns the whole output, so the resize half of
	 * maximize must not run. The flag is still recorded: Qt reports
	 * "no longer maximized" when it enters fullscreen, and that is the
	 * state it expects to get back on exit. Exclusive fullscreen behaves
	 * the same way for games. */
	if (view->fullscreen || view->exclusive_fullscreen) {
		view->maximized = maximized;
		return true;
	}
	if (view->maximized == maximized) {
		return true;
	}

	if (maximized) {
		view_save_geometry(view);
		view->maximized = true;
		size_view_to_work_area(view);
		wlr_xdg_toplevel_set_maximized(view->xdg_toplevel, true);
		wlr_log(WLR_INFO, "Arvit: maximized view %p", (void *)view);
		return true;
	}

	view->maximized = false;
	if (view->has_saved_geometry) {
		view->x = view->saved_x;
		view->y = view->saved_y;
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node,
				view->x, view->y);
		}
		wlr_xdg_toplevel_set_size(view->xdg_toplevel,
			(uint32_t)view->saved_width,
			(uint32_t)view->saved_height);
	} else {
		/* Nothing remembered (client maximized itself before the
		 * compositor saw a size): let the client pick its own. */
		wlr_xdg_toplevel_set_size(view->xdg_toplevel, 0, 0);
	}
	wlr_xdg_toplevel_set_maximized(view->xdg_toplevel, false);
	wlr_xdg_surface_schedule_configure(view->xdg_toplevel->base);
	wlr_log(WLR_INFO, "Arvit: restored geometry of view %p", (void *)view);
	return true;
}

bool view_toggle_maximized(struct arvit_view *view) {
	if (!view) {
		return false;
	}
	return view_set_maximized(view, !view->maximized);
}

/*
 * Shared fullscreen entry/exit.
 *
 * The xdg request listener and the shell's FULLSCREEN control command both
 * end up here. On entry the scene frame steps aside and the view is sized to
 * the whole output (fullscreen deliberately ignores the work area, matching
 * the xdg-shell contract). On exit the view returns to what it was: the work
 * area if it had been maximized, otherwise the geometry saved on the way in.
 */
bool view_set_fullscreen(struct arvit_view *view, bool fullscreen) {
	if (!view || !view->server) {
		return false;
	}
	/* The desktop and the fixed-size installer never go fullscreen; a
	 * preview surface is a thumbnail of another window. Xwayland windows
	 * have no fullscreen protocol here, so refuse instead of half-applying. */
	if (view_is_desktop(view) || view_is_installer(view) || view->is_preview) {
		return false;
	}
	if (view->type != ARVIT_VIEW_XDG || !view->xdg_toplevel) {
		return false;
	}
	if (view->fullscreen == fullscreen) {
		return true;
	}

	if (fullscreen) {
		/* Maximize already remembered the windowed geometry; keeping it
		 * lets exit-fullscreen land back on the maximized size instead of
		 * an arbitrary "let the client choose" configure. */
		if (!view->maximized) {
			view_save_geometry(view);
		}
		view->fullscreen = true;
		if (view->ssd.enabled && view->ssd.tree) {
			wlr_scene_node_set_enabled(&view->ssd.tree->node, false);
		}
		if (view->content_tree) {
			wlr_scene_node_set_position(&view->content_tree->node, 0, 0);
		}
		size_view_to_output(view);
		/* Confirm fullscreen to the client via the xdg-shell protocol, but
		 * only once the surface is initialized (mapped). Calling it during
		 * client start-up on an uninitialized surface triggers
		 * "configure is scheduled for an uninitialized xdg_surface" and can
		 * crash clients such as Chrome. Shell-initiated fullscreen reaches
		 * here only after the view is mapped, so the guard is sufficient. */
		if (view->mapped) {
			wlr_xdg_toplevel_set_fullscreen(view->xdg_toplevel, true);
		}
		wlr_log(WLR_INFO, "Arvit: fullscreen view %p", (void *)view);
		return true;
	}

	view->fullscreen = false;
	if (view->ssd.enabled) {
		if (view->ssd.tree) {
			wlr_scene_node_set_enabled(&view->ssd.tree->node, true);
		}
		if (view->content_tree) {
			wlr_scene_node_set_position(&view->content_tree->node, 0,
				ARVIT_SSD_TITLEBAR_H);
		}
	} else if (view->content_tree) {
		wlr_scene_node_set_position(&view->content_tree->node, 0, 0);
	}
	if (view->mapped) {
		wlr_xdg_toplevel_set_fullscreen(view->xdg_toplevel, false);
	}
	if (view->maximized) {
		size_view_to_work_area(view);
	} else if (view->has_saved_geometry) {
		view->x = view->saved_x;
		view->y = view->saved_y;
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node,
				view->x, view->y);
		}
		wlr_xdg_toplevel_set_size(view->xdg_toplevel,
			(uint32_t)view->saved_width,
			(uint32_t)view->saved_height);
		wlr_xdg_surface_schedule_configure(view->xdg_toplevel->base);
	} else {
		/* Nothing remembered: let the client pick its own size. */
		wlr_xdg_toplevel_set_size(view->xdg_toplevel, 0, 0);
		wlr_xdg_surface_schedule_configure(view->xdg_toplevel->base);
	}
	wlr_log(WLR_INFO, "Arvit: left fullscreen of view %p", (void *)view);
	return true;
}

bool view_toggle_fullscreen(struct arvit_view *view) {
	if (!view) {
		return false;
	}
	return view_set_fullscreen(view, !view->fullscreen);
}

/*
 * Shared exclusive-fullscreen entry/exit for games.
 *
 * Games take over the whole output with no compositor chrome and no
 * work-area restriction. Like fullscreen, the pre-exclusive geometry is
 * remembered so exiting lands back exactly where the game was.
 */
bool view_set_exclusive_fullscreen(struct arvit_view *view, bool exclusive) {
	if (!view || !view->server) {
		return false;
	}
	if (view_is_desktop(view) || view_is_installer(view) || view->is_preview) {
		return false;
	}
	if (view->type != ARVIT_VIEW_XDG || !view->xdg_toplevel) {
		return false;
	}
	if (view->exclusive_fullscreen == exclusive) {
		return true;
	}

	if (exclusive) {
		if (!view->maximized) {
			view_save_geometry(view);
		}
		view->exclusive_fullscreen = true;
		if (view->ssd.enabled && view->ssd.tree) {
			wlr_scene_node_set_enabled(&view->ssd.tree->node, false);
		}
		if (view->content_tree) {
			wlr_scene_node_set_position(&view->content_tree->node, 0, 0);
		}
		if (view->mapped) {
			wlr_xdg_toplevel_set_fullscreen(view->xdg_toplevel, true);
		}
		size_view_to_output(view);
		wlr_log(WLR_INFO, "Arvit: exclusive fullscreen view %p", (void *)view);
		return true;
	}

	view->exclusive_fullscreen = false;
	if (view->ssd.enabled) {
		if (view->ssd.tree) {
			wlr_scene_node_set_enabled(&view->ssd.tree->node, true);
		}
		if (view->content_tree) {
			wlr_scene_node_set_position(&view->content_tree->node, 0,
				ARVIT_SSD_TITLEBAR_H);
		}
	} else if (view->content_tree) {
		wlr_scene_node_set_position(&view->content_tree->node, 0, 0);
	}
	if (view->mapped) {
		wlr_xdg_toplevel_set_fullscreen(view->xdg_toplevel, false);
	}

	if (view->maximized) {
		size_view_to_work_area(view);
	} else if (view->has_saved_geometry) {
		view->x = view->saved_x;
		view->y = view->saved_y;
		if (view->tree) {
			wlr_scene_node_set_position(&view->tree->node,
				view->x, view->y);
		}
		wlr_xdg_toplevel_set_size(view->xdg_toplevel,
			(uint32_t)view->saved_width,
			(uint32_t)view->saved_height);
		wlr_xdg_surface_schedule_configure(view->xdg_toplevel->base);
	} else {
		wlr_xdg_toplevel_set_size(view->xdg_toplevel, 0, 0);
		wlr_xdg_surface_schedule_configure(view->xdg_toplevel->base);
	}
	wlr_log(WLR_INFO, "Arvit: left exclusive fullscreen of view %p",
		(void *)view);
	return true;
}

bool view_toggle_exclusive_fullscreen(struct arvit_view *view) {
	if (!view) {
		return false;
	}
	return view_set_exclusive_fullscreen(view, !view->exclusive_fullscreen);
}

float arvit_output_scale(void) {
	const char *env = getenv("ARVIT_SCALE");
	if (env && env[0]) {
		float s = strtof(env, NULL);
		if (s >= 1.0f && s <= 3.0f) {
			return s;
		}
	}
	return 1.0f;
}

struct wlr_surface *view_surface(struct arvit_view *view) {
	if (!view) {
		return NULL;
	}
	if (view->type == ARVIT_VIEW_XDG) {
		if (!view->xdg_toplevel || !view->xdg_toplevel->base) {
			return NULL;
		}
		return view->xdg_toplevel->base->surface;
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	if (view->type == ARVIT_VIEW_XWAYLAND && view->xwayland_surface) {
		return view->xwayland_surface->surface;
	}
#endif
	return NULL;
}

/* ------------------------------------------------------------------ */
/* View activation                                                    */
/* ------------------------------------------------------------------ */

void view_activate(struct arvit_view *view, bool active) {
	if (!view) {
		return;
	}
	view_ssd_set_active(view, active);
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

static bool is_desktop_identifier(const char *s) {
	if (!s || !s[0]) {
		return false;
	}
	char clean[128];
	size_t len = strlen(s);
	if (len >= 8 && strcasecmp(s + len - 8, ".desktop") == 0) {
		len -= 8;
	}
	if (len >= sizeof(clean)) {
		len = sizeof(clean) - 1;
	}
	memcpy(clean, s, len);
	clean[len] = '\0';

	if (strcasecmp(clean, "vitre-session") == 0 ||
	    strcasecmp(clean, "vitre-shell") == 0 ||
	    strcasecmp(clean, "vitre-desktop") == 0 ||
	    strcasecmp(clean, "desktop") == 0) {
		return true;
	}
	return false;
}

bool is_preview_identifier(const char *s) {
	if (!s || !s[0]) {
		return false;
	}
	if (strcasecmp(s, "dock-preview") == 0 ||
	    strcasecmp(s, "vitre-preview") == 0 ||
	    strcasecmp(s, "windowPreviewPopup") == 0 ||
	    strstr(s, "dock-preview") != NULL ||
	    strstr(s, "preview-popup") != NULL) {
		return true;
	}
	return false;
}

bool is_system_dialog_identifier(const char *s) {
	if (!s || !s[0]) {
		return false;
	}
	if (strcasecmp(s, "vitre-system-dialog") == 0 ||
	    strcasecmp(s, "vitre_system_dialog") == 0 ||
	    strstr(s, "vitre-system-dialog") != NULL ||
	    strstr(s, "vitre_system_dialog") != NULL ||
	    strstr(s, "vitre-dialog") != NULL ||
	    strstr(s, "system-dialog") != NULL ||
	    strstr(s, "screcorder-hud") != NULL ||
	    strstr(s, "recorder-hud") != NULL ||
	    strstr(s, "[Vitre System Dialog]") != NULL) {
		return true;
	}
	return false;
}

bool is_screcorder_hud_identifier(const char *s) {
	if (!s || !s[0]) {
		return false;
	}
	if (strcasecmp(s, "screcorder-hud") == 0 ||
	    strcasecmp(s, "recorder-hud") == 0 ||
	    strstr(s, "screcorder-hud") != NULL ||
	    strstr(s, "recorder-hud") != NULL ||
	    strstr(s, "Vitre Recorder HUD") != NULL ||
	    strstr(s, "vitre_recorder_bar") != NULL) {
		return true;
	}
	return false;
}

bool is_night_light_identifier(const char *s) {
	if (!s || !s[0]) {
		return false;
	}
	if (strcasecmp(s, "vitre-night-light-overlay") == 0 ||
	    strstr(s, "night-light-overlay") != NULL ||
	    strstr(s, "night_light_overlay") != NULL ||
	    strstr(s, "Night Light Overlay") != NULL) {
		return true;
	}
	return false;
}

bool view_is_night_light(struct arvit_view *view) {
	if (!view || view->type != ARVIT_VIEW_XDG || !view->xdg_toplevel) {
		return false;
	}
	return is_night_light_identifier(view->xdg_toplevel->app_id) ||
	       is_night_light_identifier(view->xdg_toplevel->title);
}

bool is_installer_identifier(const char *s) {
	if (!s || !s[0]) {
		return false;
	}
	if (strcasecmp(s, "vitre-installer") == 0 ||
	    strcasecmp(s, "vitre_installer") == 0 ||
	    strcasecmp(s, "vitre-installer.desktop") == 0 ||
	    strstr(s, "vitre-installer") != NULL ||
	    strstr(s, "vitre_installer") != NULL) {
		return true;
	}
	return false;
}

bool view_is_installer(struct arvit_view *view) {
	if (!view) {
		return false;
	}
	/* The installer's full-screen wallpaper backdrop shares the process (and
	 * therefore the "vitre-installer" app_id) with the wizard, but is titled
	 * "Vitre Desktop" so the compositor treats it as the desktop surface.
	 * It must not be locked like the wizard: the desktop backdrop has to be
	 * free to go fullscreen and stay pinned to the bottom of the stack. */
	if (view_is_desktop(view)) {
		return false;
	}
	if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel) {
		if (is_installer_identifier(view->xdg_toplevel->app_id) ||
		    is_installer_identifier(view->xdg_toplevel->title)) {
			return true;
		}
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	else if (view->type == ARVIT_VIEW_XWAYLAND && view->xwayland_surface) {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		if (is_installer_identifier(s->class) ||
		    is_installer_identifier(s->instance) ||
		    is_installer_identifier(s->title)) {
			return true;
		}
	}
#endif
	return false;
}

void center_view_on_output(struct arvit_view *view) {
	if (!view || !view->server) {
		return;
	}
	struct wlr_output *wlr_output = first_output(view->server);
	int out_w = 1920, out_h = 1080;
	if (wlr_output) {
		wlr_output_effective_resolution(wlr_output, &out_w, &out_h);
	}
	struct wlr_box cbox = {0};
	if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel && view->xdg_toplevel->base) {
		wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &cbox);
	}
	int cw = cbox.width > 0 ? cbox.width : 880;
	int ch = cbox.height > 0 ? cbox.height : 600;
	int cx = (out_w - cw) / 2;
	int cy = (out_h - ch) / 2;
	if (cx < 0) cx = 0;
	if (cy < 0) cy = 0;
	if (view->x != cx || view->y != cy) {
		view_set_position(view, cx, cy);
	}
}

bool view_is_desktop(struct arvit_view *view) {
	if (!view) {
		return false;
	}
	if (view->type == ARVIT_VIEW_XDG) {
		if (!view->xdg_toplevel) {
			return false;
		}
		const char *app_id = view->xdg_toplevel->app_id;
		const char *title = view->xdg_toplevel->title;
		if (app_id && is_desktop_identifier(app_id)) {
			if (!title || !title[0] || strcasecmp(title, "Vitre Desktop") == 0 || strcasecmp(title, "desktop") == 0) {
				return true;
			}
		}
		if (title && (strcasecmp(title, "Vitre Desktop") == 0 ||
		              strcasecmp(title, "desktop") == 0)) {
			return true;
		}
	}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	else if (view->type == ARVIT_VIEW_XWAYLAND && view->xwayland_surface) {
		struct wlr_xwayland_surface *s = view->xwayland_surface;
		if (s->class && is_desktop_identifier(s->class)) {
			if (!s->title || !s->title[0] || strcasecmp(s->title, "Vitre Desktop") == 0 || strcasecmp(s->title, "desktop") == 0) {
				return true;
			}
		}
		if (s->instance && is_desktop_identifier(s->instance)) {
			if (!s->title || !s->title[0] || strcasecmp(s->title, "Vitre Desktop") == 0 || strcasecmp(s->title, "desktop") == 0) {
				return true;
			}
		}
		if (s->title && (strcasecmp(s->title, "Vitre Desktop") == 0 ||
		                 strcasecmp(s->title, "desktop") == 0)) {
			return true;
		}
	}
#endif
	return false;
}

/* ------------------------------------------------------------------ */
/* Focus                                                              */
/* ------------------------------------------------------------------ */

void focus_view(struct arvit_view *view, struct wlr_surface *surface) {
	if (view == NULL || view->override_redirect || view->is_preview) {
		return;
	}
	if (view_is_night_light(view)) {
		return;
	}
	if (view->minimized) {
		view_set_minimized(view, false);
		return;
	}
	struct arvit_server *server = view->server;
	/* If a modal system dialog is active, prevent regular views from stealing focus */
	if (!view->is_system_dialog) {
		struct arvit_view *dlg;
		wl_list_for_each(dlg, &server->views, link) {
			if (dlg != view && dlg->mapped && !dlg->minimized && dlg->is_system_dialog) {
				return;
			}
		}
	}
	if (!view_is_desktop(view) && view->workspace != server->active_workspace) {
		view->workspace = server->active_workspace;
		if (view->tree) {
			wlr_scene_node_set_enabled(&view->tree->node, true);
		}
	}
	struct wlr_seat *seat = server->seat;
	struct wlr_keyboard *keyboard = wlr_seat_get_keyboard(seat);
	struct wlr_surface *main_surface = surface ? surface : view_surface(view);
	struct wlr_surface *prev_surface = seat->keyboard_state.focused_surface;
	if (prev_surface == main_surface) {
		server->focused_view = view;
		if (!view_is_desktop(view)) {
			wl_list_remove(&view->link);
			wl_list_insert(&server->views, &view->link);
			if (view->tree) {
				wlr_scene_node_raise_to_top(&view->tree->node);
				/* Keep child/dialog windows raised above their parent window */
				struct arvit_view *child;
				wl_list_for_each(child, &server->views, link) {
					if (child != view && child->mapped && !child->minimized && child->tree
							&& child->type == ARVIT_VIEW_XDG && child->xdg_toplevel
							&& view->type == ARVIT_VIEW_XDG && view->xdg_toplevel
							&& child->xdg_toplevel->parent == view->xdg_toplevel) {
						wl_list_remove(&child->link);
						wl_list_insert(&server->views, &child->link);
						wlr_scene_node_raise_to_top(&child->tree->node);
					}
				}
			}
		}
		view_activate(view, true);
		return;
	}
	if (server->focused_view && server->focused_view != view) {
		view_activate(server->focused_view, false);
	}
	wl_list_remove(&view->link);
	if (view_is_desktop(view)) {
		/* Desktop view stays pinned to bottom of stack so external apps stay visible */
		wl_list_insert(server->views.prev, &view->link);
		if (view->tree) {
			/* While a shell overlay is up (Alt+Tab, panel flyouts) the
			 * desktop surface has to sit *above* the application views,
			 * otherwise the menu the user just opened is invisible. */
			if (server->shell_overlay) {
				wlr_scene_node_raise_to_top(&view->tree->node);
			} else {
				wlr_scene_node_lower_to_bottom(&view->tree->node);
			}
		}
	} else {
		wl_list_insert(&server->views, &view->link);
		if (view->tree) {
			wlr_scene_node_raise_to_top(&view->tree->node);
			/* While the shell is raised, the desktop surface has to
			 * stay on top of the application it just raised —
			 * otherwise a dock preview popup would go behind the
			 * very window it is previewing. */
			if (server->shell_overlay) {
				struct arvit_view *it;
				wl_list_for_each(it, &server->views, link) {
					if (it != view && it->mapped && it->tree
							&& view_is_desktop(it)) {
						wlr_scene_node_raise_to_top(
							&it->tree->node);
						break;
					}
				}
			}
			/* Keep child/dialog windows raised above their parent window */
			struct arvit_view *child;
			wl_list_for_each(child, &server->views, link) {
				if (child != view && child->mapped && !child->minimized && child->tree
						&& child->type == ARVIT_VIEW_XDG && child->xdg_toplevel
						&& view->type == ARVIT_VIEW_XDG && view->xdg_toplevel
						&& child->xdg_toplevel->parent == view->xdg_toplevel) {
					wl_list_remove(&child->link);
					wl_list_insert(&server->views, &child->link);
					wlr_scene_node_raise_to_top(&child->tree->node);
				}
			}
		}
	}
	view_activate(view, true);
	server->focused_view = view;
	if (keyboard != NULL && main_surface != NULL) {
		wlr_seat_keyboard_notify_enter(seat, main_surface,
			keyboard->keycodes, keyboard->num_keycodes,
			&keyboard->modifiers);
	}
}

void focus_layer(struct arvit_server *server,
		struct wlr_surface *surface) {
	struct wlr_keyboard *keyboard = wlr_seat_get_keyboard(server->seat);
	if (keyboard != NULL && surface != NULL) {
		wlr_seat_keyboard_notify_enter(server->seat, surface,
			keyboard->keycodes, keyboard->num_keycodes,
			&keyboard->modifiers);
	}
}

void focus_topmost(struct arvit_server *server) {
	if (server->locked) {
		return;
	}
	struct arvit_layer *layer;
	wl_list_for_each(layer, &server->layers, link) {
		if (layer->mapped && layer->layer_surface && layer->layer_surface->surface &&
				layer->layer_surface->current.keyboard_interactive ==
				ZWLR_LAYER_SURFACE_V1_KEYBOARD_INTERACTIVITY_EXCLUSIVE) {
			focus_layer(server, layer->layer_surface->surface);
			return;
		}
	}
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		/* Skip views hidden on another workspace or minimized:
		 * they are not on screen, so they must never take focus. */
		if (view_is_night_light(view)) {
			continue;
		}
		if (view_is_visible(view)) {
			focus_view(view, view_surface(view));
			return;
		}
	}
	wlr_seat_keyboard_clear_focus(server->seat);
}

/* ------------------------------------------------------------------ */
/* Shell overlay                                                       */
/* ------------------------------------------------------------------ */

/*
 * The Vitre shell draws its own UI (panels, dock, launcher, quick settings,
 * Alt+Tab switcher) as child widgets of a single desktop surface. That
 * surface is pinned to the bottom of the view stack, so anything the shell
 * shows is behind the application windows it is supposed to appear over.
 *
 * There is no layer-shell surface in the picture, so the only lever the
 * compositor has is the stacking order. Two modes:
 *
 *   mode 1 (modal menus) also hides the application views. A launcher, a
 *   panel flyout or the Alt+Tab switcher is a full-screen surface: the apps
 *   go away, the blurred desktop shows through and the menu is readable.
 *
 *   mode 2 (dock window preview) only lifts the shell above the apps, which
 *   stay exactly where they are — the preview popup draws its own cards
 *   over them, like a taskbar thumbnail strip.
 *
 * Windows hidden by mode 1 are tagged `overlay_hidden` rather than being
 * remembered in a side list, so a window destroyed while the overlay is up
 * cannot leave a dangling pointer behind, and a window that was already
 * minimized stays minimized when the overlay closes.
 */
int shell_overlay_set(struct arvit_server *server, int mode) {
	if (!server) {
		return server ? server->shell_overlay : 0;
	}
	if (mode < 0) {
		mode = 0;
	}
	if (mode > 2) {
		mode = 2;
	}
	if (server->shell_overlay == mode) {
		return server->shell_overlay;
	}

	struct arvit_view *view;
	struct arvit_view *desktop = NULL;
	wl_list_for_each(view, &server->views, link) {
		if (view->mapped && view_is_desktop(view)) {
			desktop = view;
		}
	}
	if (!desktop || !desktop->tree) {
		/* No desktop surface mapped: nothing to raise. */
		return server->shell_overlay;
	}

	int previous = server->shell_overlay;

	if (mode != 0) {
		if (mode == 1) {
			server->overlay_saved_focus = server->focused_view;
		}
		/* Set before touching any view: hiding or raising calls
		 * focus_topmost()/focus_view(), which must not drop the desktop
		 * back down. */
		server->shell_overlay = mode;
		if (mode == 1) {
			/* Hiding a window can focus another one, and focus_view
			 * re-orders the view list. The windows to hide are
			 * therefore collected first and only then acted upon:
			 * mutating the list while walking it would silently
			 * leave windows unhidden, or revisit the same one. */
			struct arvit_view *to_hide[ARVIT_MAX_VIEWS];
			size_t n_hide = 0;
			wl_list_for_each(view, &server->views, link) {
				/* Only views that are actually on screen are
				 * hidden. A window on another workspace is
				 * left alone: restoring it would drag it
				 * onto the active workspace. */
				if (view == desktop || view_is_night_light(view) ||
						!view_is_visible(view)) {
					continue;
				}
				if (n_hide < ARVIT_MAX_VIEWS) {
					to_hide[n_hide++] = view;
				}
			}
			for (size_t i = 0; i < n_hide; i++) {
				to_hide[i]->overlay_hidden = true;
				view_set_minimized(to_hide[i], true);
			}
		}
		wlr_scene_node_raise_to_top(&desktop->tree->node);
		/* A peek must not steal the keyboard from the application the
		 * user is still working in; only a modal surface takes focus. */
		if (mode == 1) {
			focus_view(desktop, view_surface(desktop));
		}
		wlr_log(WLR_INFO, "Arvit: shell overlay mode %d", mode);
		return server->shell_overlay;
	}

	server->shell_overlay = 0;
	/* Same re-ordering hazard as above: view_set_minimized() focuses the
	 * window it restores, which moves it in the list. */
	{
		struct arvit_view *to_restore[ARVIT_MAX_VIEWS];
		size_t n_restore = 0;
		wl_list_for_each(view, &server->views, link) {
			if (view->overlay_hidden) {
				view->overlay_hidden = false;
				if (view->mapped && view->minimized &&
						n_restore < ARVIT_MAX_VIEWS) {
					to_restore[n_restore++] = view;
				}
			}
		}
		for (size_t i = 0; i < n_restore; i++) {
			view_set_minimized(to_restore[i], false);
		}
	}
	wlr_scene_node_lower_to_bottom(&desktop->tree->node);

	if (server->overlay_saved_focus && server->overlay_saved_focus->mapped
			&& view_is_visible(server->overlay_saved_focus)) {
		focus_view(server->overlay_saved_focus,
			view_surface(server->overlay_saved_focus));
	} else {
		focus_topmost(server);
	}
	server->overlay_saved_focus = NULL;
	wlr_log(WLR_INFO, "Arvit: shell overlay disabled (was %d)", previous);
	return server->shell_overlay;
}

/* ------------------------------------------------------------------ */
/* View positioning                                                   */
/* ------------------------------------------------------------------ */

void view_set_position(struct arvit_view *view, int x, int y) {
	if (!view || !view->tree) {
		return;
	}
	if (view->type == ARVIT_VIEW_XDG) {
		view->x = x;
		view->y = y;
	}
	wlr_scene_node_set_position(&view->tree->node, x, y);
}

void view_set_blur(struct arvit_view *view, bool enabled) {
	if (!view) {
		return;
	}
	view->blur_enabled = enabled;
}

bool view_is_blur_enabled(struct arvit_view *view) {
	if (!view) {
		return false;
	}
	if (view->server && view->server->blur_all_views) {
		return true;
	}
	return view->blur_enabled;
}

/* ------------------------------------------------------------------ */
/* Outputs                                                            */
/* ------------------------------------------------------------------ */

static void output_frame(struct wl_listener *listener, void *data) {
	struct arvit_output *output =
		wl_container_of(listener, output, frame);
	(void)data;
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
	xwayland_poll_views(output->server);
#endif

	struct timespec now;
	clock_gettime(CLOCK_MONOTONIC, &now);

	wlr_scene_output_commit(output->scene_output, NULL);
	wlr_scene_output_send_frame_done(output->scene_output, &now);

	/* F3: per-app frame budget. */
	if (output->server->frame_budget_enabled) {
		uint64_t now_ns = (uint64_t)now.tv_sec * 1000000000ULL
			+ (uint64_t)now.tv_nsec;
		struct arvit_view *view;
		wl_list_for_each(view, &output->server->views, link) {
			if (!view->mapped) {
				continue;
			}
			view->frame_budget.frame_count++;
			view->frame_budget.dirty = false;
			view->frame_budget.last_frame_ns = now_ns;
			view->frame_budget.commit_count = 0;
		}
	}
}

static void output_manager_update_configuration(struct arvit_server *server) {
	if (!server || !server->output_manager) {
		return;
	}
	struct wlr_output_configuration_v1 *config =
		wlr_output_configuration_v1_create();
	if (!config) {
		return;
	}
	struct arvit_output *output;
	wl_list_for_each(output, &server->outputs, link) {
		struct wlr_output_configuration_head_v1 *head =
			wlr_output_configuration_head_v1_create(config,
				output->wlr_output);
		if (!head) {
			continue;
		}
		struct wlr_box box = {0};
		wlr_output_layout_get_box(server->output_layout,
			output->wlr_output, &box);
		head->state.x = box.x;
		head->state.y = box.y;
	}
	wlr_output_manager_v1_set_configuration(server->output_manager, config);
}

static void output_manager_handle_apply(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server = wl_container_of(listener, server,
		output_manager_apply);
	struct wlr_output_configuration_v1 *config = data;

	size_t states_len = 0;
	struct wlr_backend_output_state *states =
		wlr_output_configuration_v1_build_state(config, &states_len);
	bool ok = states &&
		wlr_backend_test(server->backend, states, states_len);

	if (ok) {
		ok = wlr_backend_commit(server->backend, states, states_len);
	}

	if (ok) {
		struct wlr_output_configuration_head_v1 *head;
		wl_list_for_each(head, &config->heads, link) {
			if (!head->state.output) {
				continue;
			}
			wlr_output_layout_add(server->output_layout,
				head->state.output, head->state.x, head->state.y);
		}
	}

	if (ok) {
		wlr_output_configuration_v1_send_succeeded(config);
	} else {
		wlr_output_configuration_v1_send_failed(config);
	}
	free(states);
	output_manager_update_configuration(server);
}

static void output_manager_handle_test(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server = wl_container_of(listener, server,
		output_manager_test);
	struct wlr_output_configuration_v1 *config = data;

	size_t states_len = 0;
	struct wlr_backend_output_state *states =
		wlr_output_configuration_v1_build_state(config, &states_len);
	bool ok = states &&
		wlr_backend_test(server->backend, states, states_len);

	if (ok) {
		wlr_output_configuration_v1_send_succeeded(config);
	} else {
		wlr_output_configuration_v1_send_failed(config);
	}
	free(states);
}

static void output_handle_destroy(struct wl_listener *listener, void *data) {
	struct arvit_output *output =
		wl_container_of(listener, output, destroy);
	(void)data;
	struct arvit_server *server = output->server;
	wlr_scene_output_destroy(output->scene_output);
	wlr_output_layout_remove(server->output_layout, output->wlr_output);
	wl_list_remove(&output->frame.link);
	wl_list_remove(&output->destroy.link);
	wl_list_remove(&output->link);
	free(output);
	output_manager_update_configuration(server);
}

static void server_new_output(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_output);
	struct wlr_output *wlr_output = data;

	if (!wlr_output_init_render(wlr_output, server->allocator,
			server->renderer)) {
		wlr_log(WLR_ERROR, "Unable to init output rendering");
		return;
	}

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
	output_manager_update_configuration(server);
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
	/* A control-socket client that hangs up mid-reply must not kill the
	 * compositor: SIGPIPE's default action is process termination. */
	signal(SIGPIPE, SIG_IGN);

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

	/* F4: Automatic VM / software-fallback detection before backend creation. */
	if (!getenv("WLR_RENDERER")) {
		bool is_vm = false;
		FILE *f = fopen("/sys/class/dmi/id/product_name", "r");
		if (f) {
			char buf[128] = {0};
			if (fgets(buf, sizeof(buf), f)) {
				if (strstr(buf, "VirtualBox") || strstr(buf, "QEMU") ||
				    strstr(buf, "KVM") || strstr(buf, "VMware") ||
				    strstr(buf, "Bochs")) {
					is_vm = true;
				}
			}
			fclose(f);
		}
		if (!is_vm) {
			FILE *f2 = fopen("/sys/class/dmi/id/sys_vendor", "r");
			if (f2) {
				char buf[128] = {0};
				if (fgets(buf, sizeof(buf), f2)) {
					if (strstr(buf, "innotek") || strstr(buf, "QEMU") ||
					    strstr(buf, "VMware") || strstr(buf, "Oracle")) {
						is_vm = true;
					}
				}
				fclose(f2);
			}
		}
		if (!is_vm) {
			if (access("/sys/module/vmwgfx", F_OK) == 0 ||
			    access("/sys/module/vboxvideo", F_OK) == 0 ||
			    access("/sys/module/bochs", F_OK) == 0 ||
			    access("/sys/module/virtio_gpu", F_OK) == 0 ||
			    access("/sys/module/qxl", F_OK) == 0) {
				is_vm = true;
			}
		}
		if (is_vm) {
			wlr_log(WLR_INFO, "Arvit: VM detected via DMI/sysfs -> "
				"forcing WLR_NO_HARDWARE_CURSORS=1, WLR_RENDERER_ALLOW_SOFTWARE=1");
			setenv("WLR_NO_HARDWARE_CURSORS", "1", 1);
			setenv("WLR_RENDERER_ALLOW_SOFTWARE", "1", 1);
		}
	}

	struct arvit_server server = {0};
	server.active_workspace = 0;
	/* F5: restore the previous session's layout before any client maps, so
	 * returning apps land on the workspace they were pinned to. */
	state_init(&server);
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
		wlr_log(WLR_INFO, "Arvit: Hardware GLES2 renderer failed (e.g. VM without 3D acceleration). "
			"Falling back to Pixman software renderer...");
		server.renderer = wlr_pixman_renderer_create();
	}
	if (!server.renderer) {
		wlr_log(WLR_ERROR, "Unable to create renderer (both GLES2 and Pixman failed)");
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

	/* F4: Detect GPU vendor and apply driver quirks. */
	arvit_detect_gpu(&server);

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
	/* xdg-output exposes per-output logical size/position. wf-recorder and
	 * other screen recorders require it and abort with
	 * "compositor doesn't support xdg-output-unstable-v1" without it. */
	wlr_xdg_output_manager_v1_create(server.wl_display, server.output_layout);

	/* Standard wlr-output-management protocol: lets wlr-randr (Settings >
	 * Display) change mode, rotation and scale on native Wayland. */
	server.output_manager = wlr_output_manager_v1_create(server.wl_display);
	if (server.output_manager) {
		server.output_manager->data = &server;
		server.output_manager_apply.notify = output_manager_handle_apply;
		wl_signal_add(&server.output_manager->events.apply,
			&server.output_manager_apply);
		server.output_manager_test.notify = output_manager_handle_test;
		wl_signal_add(&server.output_manager->events.test,
			&server.output_manager_test);
	}
	server.scene_layout =
		wlr_scene_attach_output_layout(server.scene,
			server.output_layout);

	server.layer_background = wlr_scene_tree_create(&server.scene->tree);
	server.layer_bottom = wlr_scene_tree_create(&server.scene->tree);
	server.views_tree = wlr_scene_tree_create(&server.scene->tree);
	server.layer_top = wlr_scene_tree_create(&server.scene->tree);
	server.layer_overlay = wlr_scene_tree_create(&server.scene->tree);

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

	server.lock_manager =
		wlr_session_lock_manager_v1_create(server.wl_display);
	server.new_lock.notify = server_new_lock;
	wl_signal_add(&server.lock_manager->events.new_lock,
		&server.new_lock);
	wlr_idle_notifier_v1_create(server.wl_display);
	wlr_idle_inhibit_v1_create(server.wl_display);

	/* F4: Pointer gestures (touchpad swipe/pinch/hold forwarding). */
	server.gestures = wlr_pointer_gestures_v1_create(server.wl_display);

	struct wlr_xdg_decoration_manager_v1 *xdg_decor_mgr =
		wlr_xdg_decoration_manager_v1_create(server.wl_display);
	server.new_toplevel_decoration.notify = server_new_toplevel_decoration;
	wl_signal_add(&xdg_decor_mgr->events.new_toplevel_decoration,
		&server.new_toplevel_decoration);

	server.cursor = wlr_cursor_create();
	if (!server.cursor) {
		wlr_log(WLR_ERROR, "Unable to create cursor");
		wlr_backend_destroy(server.backend);
		wl_display_destroy(server.wl_display);
		return 1;
	}
	wlr_cursor_attach_output_layout(server.cursor, server.output_layout);

	/* Cursor theme: read XCURSOR_THEME + XCURSOR_SIZE env vars. */
	const char *cursor_theme = getenv("XCURSOR_THEME");
	int cursor_size = 24;
	const char *cursor_size_str = getenv("XCURSOR_SIZE");
	if (cursor_size_str) {
		cursor_size = atoi(cursor_size_str);
		if (cursor_size < 8) cursor_size = 8;
		if (cursor_size > 128) cursor_size = 128;
	}

	/*
	 * Robust Cursor Theme Resolution:
	 * Searches candidate theme names in priority order:
	 *   1. {theme}_{size} (e.g. "vitre_dark_24")
	 *   2. {theme} (as-is, e.g. "vitre_dark_24" or "vitre_dark")
	 *   3. "vitre_dark_24"
	 *   4. "vitre_dark"
	 *   5. "default"
	 *   6. "Adwaita"
	 */
	char cand_full[256];
	snprintf(cand_full, sizeof(cand_full), "%s_%d",
		cursor_theme ? cursor_theme : "vitre_dark", cursor_size);

	const char *cands[8];
	int ncands = 0;
	cands[ncands++] = cand_full;
	if (cursor_theme) {
		cands[ncands++] = cursor_theme;
	}
	cands[ncands++] = "vitre_dark_24";
	cands[ncands++] = "vitre_dark";
	cands[ncands++] = "default";
	cands[ncands++] = "Adwaita";

	char theme_path[512];
	const char *search_dirs[4] = { NULL };
	int nsearch = 0;
	search_dirs[nsearch++] = "/usr/share/icons";

	/* Build home path: ~/.local/share/icons */
	char home_path[256];
	const char *home = getenv("HOME");
	if (home) {
		snprintf(home_path, sizeof(home_path),
			"%s/.local/share/icons", home);
		search_dirs[nsearch++] = home_path;
	}

	/* Optional: ARVIT_CURSOR_DIR env var for dev/testing */
	const char *env_cursor_dir = getenv("ARVIT_CURSOR_DIR");
	if (env_cursor_dir) {
		search_dirs[nsearch++] = env_cursor_dir;
	}

	const char *found_path = NULL;
	const char *found_dir = NULL;
	const char *found_theme = NULL;
	for (int c = 0; c < ncands && !found_path; c++) {
		for (int i = 0; i < nsearch && search_dirs[i]; i++) {
			snprintf(theme_path, sizeof(theme_path), "%s/%s/cursors",
				search_dirs[i], cands[c]);
			/* Quick check: does left_ptr or default exist? */
			char check[600];
			snprintf(check, sizeof(check), "%s/left_ptr", theme_path);
			FILE *f = fopen(check, "r");
			if (!f) {
				snprintf(check, sizeof(check), "%s/default", theme_path);
				f = fopen(check, "r");
			}
			if (f) {
				fclose(f);
				found_path = theme_path;
				found_dir = search_dirs[i];
				found_theme = cands[c];
				break;
			}
		}
	}

	if (found_path && found_theme) {
		wlr_log(WLR_INFO, "Arvit: cursor theme=%s size=%d path=%s",
			found_theme, cursor_size, found_path);
		setenv("XCURSOR_PATH", found_dir, 1);
		server.cursor_mgr = wlr_xcursor_manager_create(
			found_theme, cursor_size);
	} else {
		wlr_log(WLR_INFO, "Arvit: cursor theme not found, "
			"using default");
		server.cursor_mgr = wlr_xcursor_manager_create(NULL,
			cursor_size);
	}
	wlr_xcursor_manager_load(server.cursor_mgr,
		arvit_output_scale());
	wlr_cursor_set_xcursor(server.cursor, server.cursor_mgr,
		"left_ptr");

	/* F3: window animation infrastructure. */
	server.animations_enabled = true;
	const char *anim_env = getenv("ARVIT_ANIMATIONS");
	if (anim_env && strcmp(anim_env, "off") == 0) {
		server.animations_enabled = false;
	}
	server.anim_timer = wl_event_loop_add_timer(loop,
		animation_tick, &server);

	/* F5: Runtime control socket for cursor theme reload etc. */
	control_init(&server, loop);
	wl_event_source_timer_update(server.anim_timer, 0);

	/* F3: GPU blur pipeline. */
	server.blur = arvit_blur_create(server.renderer);
	server.blur_passes = 3;
	server.blur_radius = 5.0f;
	const char *blur_env = getenv("ARVIT_BLUR");
	if (blur_env && strcmp(blur_env, "off") == 0) {
		arvit_blur_destroy(server.blur);
		server.blur = NULL;
	}
	const char *br_env = getenv("ARVIT_BLUR_RADIUS");
	if (br_env) {
		server.blur_radius = strtof(br_env, NULL);
		if (server.blur_radius < 1.0f) server.blur_radius = 1.0f;
		if (server.blur_radius > 20.0f) server.blur_radius = 20.0f;
	}
	const char *bp_env = getenv("ARVIT_BLUR_PASSES");
	if (bp_env) {
		server.blur_passes = atoi(bp_env);
		if (server.blur_passes < 1) server.blur_passes = 1;
		if (server.blur_passes > 10) server.blur_passes = 10;
	}
	if (arvit_blur_enabled(server.blur)) {
		wlr_log(WLR_INFO, "Arvit: GPU blur enabled (passes=%d, "
			"radius=%.1f)", server.blur_passes,
			server.blur_radius);
	}

	/* F3: per-app frame budget tracking. */
	server.frame_budget_enabled = true;
	const char *fb_env = getenv("ARVIT_FRAME_BUDGET");
	if (fb_env && strcmp(fb_env, "off") == 0) {
		server.frame_budget_enabled = false;
	}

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

	/* F4: Touch event listeners. */
	server.cursor_touch_down.notify = server_cursor_touch_down;
	wl_signal_add(&server.cursor->events.touch_down,
		&server.cursor_touch_down);
	server.cursor_touch_up.notify = server_cursor_touch_up;
	wl_signal_add(&server.cursor->events.touch_up,
		&server.cursor_touch_up);
	server.cursor_touch_motion.notify = server_cursor_touch_motion;
	wl_signal_add(&server.cursor->events.touch_motion,
		&server.cursor_touch_motion);
	server.cursor_touch_cancel.notify = server_cursor_touch_cancel;
	wl_signal_add(&server.cursor->events.touch_cancel,
		&server.cursor_touch_cancel);
	server.cursor_touch_frame.notify = server_cursor_touch_frame;
	wl_signal_add(&server.cursor->events.touch_frame,
		&server.cursor_touch_frame);

	/* F4: Touchpad gesture forwarding (swipe / pinch / hold). */
	server.cursor_swipe_begin.notify = server_cursor_swipe_begin;
	wl_signal_add(&server.cursor->events.swipe_begin,
		&server.cursor_swipe_begin);
	server.cursor_swipe_update.notify = server_cursor_swipe_update;
	wl_signal_add(&server.cursor->events.swipe_update,
		&server.cursor_swipe_update);
	server.cursor_swipe_end.notify = server_cursor_swipe_end;
	wl_signal_add(&server.cursor->events.swipe_end,
		&server.cursor_swipe_end);
	server.cursor_pinch_begin.notify = server_cursor_pinch_begin;
	wl_signal_add(&server.cursor->events.pinch_begin,
		&server.cursor_pinch_begin);
	server.cursor_pinch_update.notify = server_cursor_pinch_update;
	wl_signal_add(&server.cursor->events.pinch_update,
		&server.cursor_pinch_update);
	server.cursor_pinch_end.notify = server_cursor_pinch_end;
	wl_signal_add(&server.cursor->events.pinch_end,
		&server.cursor_pinch_end);
	server.cursor_hold_begin.notify = server_cursor_hold_begin;
	wl_signal_add(&server.cursor->events.hold_begin,
		&server.cursor_hold_begin);
	server.cursor_hold_end.notify = server_cursor_hold_end;
	wl_signal_add(&server.cursor->events.hold_end,
		&server.cursor_hold_end);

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
		/* F4: startup command hardening. */
		pid_t pid = fork();
		if (pid < 0) {
			wlr_log(WLR_ERROR, "Arvit: fork() for startup "
				"command failed: %s", strerror(errno));
		} else if (pid == 0) {
			if (getenv("ARVIT_NO_SHELL")) {
				char *argv[] = { startup_cmd, NULL };
				execvp(startup_cmd, argv);
			} else {
				execl("/bin/sh", "/bin/sh", "-c", startup_cmd,
					(void *)NULL);
			}
			wlr_log(WLR_ERROR, "Arvit: exec of startup command "
				"failed: %s", strerror(errno));
			_exit(EXIT_FAILURE);
		}
	}
	wlr_log(WLR_INFO, "Arvit " ARVIT_VERSION
		" running on WAYLAND_DISPLAY=%s", socket);
	wl_display_run(server.wl_display);

	if (server.anim_timer) {
		wl_event_source_remove(server.anim_timer);
		server.anim_timer = NULL;
	}
	control_finish(&server);
	/* F5: persist the final workspace layout before tearing down. */
	state_save_atexit(&server);
	arvit_blur_destroy(server.blur);
	wl_display_destroy_clients(server.wl_display);
	wl_display_destroy(server.wl_display);
	return 0;
}
