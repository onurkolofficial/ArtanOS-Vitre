/*
 * xdg.c — XDG toplevel, popup, and Xwayland handling.
 */
#include "arvit.h"

/* ------------------------------------------------------------------ */
/* XDG toplevels                                                      */
/* ------------------------------------------------------------------ */

static void view_handle_commit(struct wl_listener *listener, void *data) {
	struct arvit_view *view = wl_container_of(listener, view, commit);
	(void)data;
	struct wlr_xdg_surface *xdg_surface = view->xdg_toplevel->base;
	wlr_log(WLR_DEBUG, "Arvit: surface commit (configured=%d, mapped=%d)",
		xdg_surface->configured,
		xdg_surface->surface->mapped);
	if (xdg_surface->initial_commit) {
		wlr_log(WLR_DEBUG, "Arvit: scheduling initial configure");
		wlr_xdg_toplevel_set_size(view->xdg_toplevel, 0, 0);
		wlr_xdg_surface_schedule_configure(xdg_surface);
	}
	if (view->ssd.enabled) {
		view_ssd_update(view);
	}
	if (view->mapped && view_is_installer(view)) {
		center_view_on_output(view);
	}
	view_resolve_scene_buffer(view);

	/* F3: per-app frame budget — track commit timing. */
	if (view->server->frame_budget_enabled) {
		struct timespec ts;
		clock_gettime(CLOCK_MONOTONIC, &ts);
		uint64_t now_ns = (uint64_t)ts.tv_sec * 1000000000ULL
			+ (uint64_t)ts.tv_nsec;
		if (view->frame_budget.last_commit_ns > 0) {
			uint64_t delta_ns = now_ns
				- view->frame_budget.last_commit_ns;
			double delta_ms = (double)delta_ns / 1000000.0;
			view->frame_budget.avg_commit_ms =
				0.8 * view->frame_budget.avg_commit_ms
				+ 0.2 * delta_ms;
		}
		view->frame_budget.last_commit_ns = now_ns;
		view->frame_budget.commit_count++;
		view->frame_budget.dirty = true;
	}
}

static void view_handle_map(struct wl_listener *listener, void *data) {
	struct arvit_view *view = wl_container_of(listener, view, map);
	(void)data;
	struct wlr_surface *surface = view_surface(view);
	view->mapped = true;
	/* The client's requested state is the authority: a window that was
	 * closed while fullscreen and reopened windowed must not leave a stale
	 * flag behind that keeps the shell's chrome hidden. */
	view->fullscreen = view->xdg_toplevel->requested.fullscreen;
	wlr_log(WLR_DEBUG, "Arvit: view mapped (%s)",
		view->xdg_toplevel->app_id ?
		view->xdg_toplevel->app_id : "?");
	if (view_wants_ssd(view)) {
		view_ssd_init(view);
	}
	if (view_is_installer(view)) {
		center_view_on_output(view);
	} else if (view->xdg_toplevel->requested.fullscreen) {
		size_view_to_output(view);
		/* The surface is now initialized; confirm fullscreen to the client. */
		wlr_xdg_toplevel_set_fullscreen(view->xdg_toplevel, true);
	} else if (view->xdg_toplevel->requested.maximized) {
		size_view_to_output(view);
	} else if (view->xdg_toplevel->parent != NULL) {
		/* Center child/dialog views relative to parent or screen */
		struct wlr_output *wlr_output = first_output(view->server);
		int out_w = 1920, out_h = 1080;
		if (wlr_output) {
			wlr_output_effective_resolution(wlr_output, &out_w, &out_h);
		}
		struct wlr_box cbox = {0};
		if (view->xdg_toplevel && view->xdg_toplevel->base) {
			wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &cbox);
		}
		int cw = cbox.width > 0 ? cbox.width : 450;
		int ch = cbox.height > 0 ? cbox.height : 260;

		/* Fullscreen or lightbox dialog covering display must align at (0, 0) without padding */
		if (cw >= out_w - 40 && ch >= out_h - 60) {
			view_set_position(view, 0, 0);
		} else {
			struct arvit_view *pv;
			bool positioned = false;
			wl_list_for_each(pv, &view->server->views, link) {
				if (pv->type == ARVIT_VIEW_XDG && pv->xdg_toplevel == view->xdg_toplevel->parent && pv->mapped) {
					struct wlr_box pbox = {0};
					wlr_xdg_surface_get_geometry(pv->xdg_toplevel->base, &pbox);
					int pw = pbox.width > 0 ? pbox.width : 800;
					int ph = pbox.height > 0 ? pbox.height : 600;
					int cx = pv->x + (pw - cw) / 2;
					int cy = pv->y + (ph - ch) / 2;
					if (cw < pw - 40 && cx < 10) cx = 10;
					if (ch < ph - 40 && cy < 30) cy = 30;
					view_set_position(view, cx, cy);
					positioned = true;
					break;
				}
			}
			if (!positioned) {
				int cx = (out_w - cw) / 2;
				int cy = (out_h - ch) / 2;
				if (cw < out_w - 40 && cx < 10) cx = 10;
				if (ch < out_h - 40 && cy < 30) cy = 30;
				view_set_position(view, cx, cy);
			}
		}
	}
	/* F3: auto-enable GPU blur for Vitre apps and blur-enabled toplevels */
	const char *aid = view->xdg_toplevel->app_id;
	const char *title = view->xdg_toplevel->title;
	if (is_night_light_identifier(aid) || is_night_light_identifier(title)) {
		/* The Night Light tint is a click-through, always-on-top overlay.
		 * Keep it in the top-most scene tree so application windows,
		 * panels, flyouts and notifications never cover it. */
		if (view->server->layer_overlay && view->tree) {
			wlr_scene_node_reparent(&view->tree->node,
					view->server->layer_overlay);
			wlr_scene_node_raise_to_top(&view->tree->node);
		}
		view->blur_enabled = false;
		wlr_log(WLR_DEBUG, "Arvit: night light overlay mapped to layer_overlay");
		return;
	}
	bool is_screcorder = is_screcorder_hud_identifier(aid) || is_screcorder_hud_identifier(title);
	if (is_screcorder) {
		view->is_system_dialog = true;
		if (view->server->layer_top && view->tree) {
			wlr_scene_node_reparent(&view->tree->node, view->server->layer_top);
		}
		struct wlr_output *wlr_output = first_output(view->server);
		int out_w = 1920, out_h = 1080;
		if (wlr_output) {
			wlr_output_effective_resolution(wlr_output, &out_w, &out_h);
		}
		struct wlr_box cbox = {0};
		if (view->xdg_toplevel && view->xdg_toplevel->base) {
			wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &cbox);
		}
		int cw = cbox.width > 0 ? cbox.width : 680;
		int cx = (out_w - cw) / 2;
		int cy = 60;
		view_set_position(view, cx, cy);
	}
	if (!view->is_preview && (is_preview_identifier(aid) || is_preview_identifier(title))) {
		view->is_preview = true;
		if (view->server->layer_top && view->tree) {
			wlr_scene_node_reparent(&view->tree->node, view->server->layer_top);
		}
	}
	if (!view->is_system_dialog && (is_system_dialog_identifier(aid) || is_system_dialog_identifier(title))) {
		view->is_system_dialog = true;
		if (view->server->layer_top && view->tree) {
			wlr_scene_node_reparent(&view->tree->node, view->server->layer_top);
		}
		/* Center standalone system dialogs (settings, alerts) that have no
		 * transient parent; child dialogs are already centered by the parent
		 * branch above. Near-fullscreen lightboxes are pinned to (0, 0). */
		if (view->xdg_toplevel && view->xdg_toplevel->parent == NULL &&
				!view->xdg_toplevel->requested.fullscreen &&
				!view->xdg_toplevel->requested.maximized) {
			struct wlr_output *wlr_output = first_output(view->server);
			int out_w = 1920, out_h = 1080;
			if (wlr_output) {
				wlr_output_effective_resolution(wlr_output, &out_w, &out_h);
			}
			struct wlr_box cbox = {0};
			if (view->xdg_toplevel->base) {
				wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &cbox);
			}
			int cw = cbox.width > 0 ? cbox.width : 480;
			int ch = cbox.height > 0 ? cbox.height : 410;
			if (cw >= out_w - 40 && ch >= out_h - 60) {
				view_set_position(view, 0, 0);
			} else {
				int cx = (out_w - cw) / 2;
				int cy = (out_h - ch) / 2;
				if (cx < 10) cx = 10;
				if (cy < 30) cy = 30;
				view_set_position(view, cx, cy);
			}
		}
	}
	if (is_screcorder || (aid && (strncmp(aid, "vitre-", 6) == 0 || strstr(aid, "vitre") != NULL))) {
		view->blur_enabled = true;
	}
	animation_start_open(view);
	if (view->is_preview) {
		wlr_log(WLR_DEBUG, "Arvit: preview view mapped to layer_top");
		return;
	}
	/* A window that maps while a shell overlay is up (the launcher can
	 * start an app before its menu has finished animating out) must not
	 * punch through the desktop surface. It is tagged so that closing the
	 * overlay brings it back. System dialogs always stay visible. */
	if (view->server->shell_overlay && !view_is_desktop(view) && !view->is_system_dialog) {
		view->overlay_hidden = true;
		view_set_minimized(view, true);
		return;
	}
	focus_view(view, surface);
}

static void view_handle_unmap(struct wl_listener *listener, void *data) {
	struct arvit_view *view = wl_container_of(listener, view, unmap);
	(void)data;
	if (view->anim.type == ARVIT_ANIM_CLOSE && view->anim.unmap_deferred) {
		wlr_log(WLR_DEBUG, "Arvit: close anim running, deferring unmap");
		return;
	}
	if (view->ssd.enabled) {
		view_ssd_destroy(view);
	}
	view->mapped = false;
	view->anim.armed = false;
	view->anim.type = ARVIT_ANIM_NONE;
	view->scene_buffer = NULL;
	wlr_log(WLR_DEBUG, "Arvit: view unmapped");
	if (view->server->grabbed_view == view) {
		view->server->grabbed_view = NULL;
		view->server->cursor_mode = ARVIT_CURSOR_PASSTHROUGH;
	}
	if (view->server->focused_view == view) {
		view->server->focused_view = NULL;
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
	if (view->server->overlay_saved_focus == view) {
		/* The overlay is about to restore focus to this view. */
		view->server->overlay_saved_focus = NULL;
	}
	view->anim.armed = false;
	view->anim.type = ARVIT_ANIM_NONE;
	view->scene_buffer = NULL;
	if (view->ssd.enabled) {
		view_ssd_destroy(view);
	}
	wl_list_remove(&view->commit.link);
	wl_list_remove(&view->map.link);
	wl_list_remove(&view->unmap.link);
	wl_list_remove(&view->destroy.link);
	wl_list_remove(&view->request_move.link);
	wl_list_remove(&view->request_resize.link);
	wl_list_remove(&view->request_maximize.link);
	wl_list_remove(&view->request_fullscreen.link);
	wl_list_remove(&view->request_minimize.link);
	wl_list_remove(&view->set_title.link);
	move_unbind_view(view->server, view);
	if (view->tree) {
		wlr_scene_node_destroy(&view->tree->node);
		view->tree = NULL;
	}
	wl_list_remove(&view->link);
	struct arvit_server *server = view->server;
	free(view);
	focus_topmost(server);
}

void begin_interactive(struct arvit_view *view,
		enum arvit_cursor_mode mode, uint32_t edges) {
	if (!view || !view->mapped || view_is_installer(view)) {
		return;
	}
	struct arvit_server *server = view->server;
	struct wlr_surface *focused_surface =
		server->seat->pointer_state.focused_surface;
	if (focused_surface &&
			wlr_surface_get_root_surface(focused_surface) != view_surface(view)) {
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

static void xdg_toplevel_request_minimize(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, request_minimize);
	(void)data;
	wlr_log(WLR_INFO, "Arvit: minimize request for %s",
		view->xdg_toplevel->app_id ? view->xdg_toplevel->app_id : "?");
	view_set_minimized(view, true);
}

static void xdg_toplevel_set_title(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, set_title);
	(void)data;
	if (view_is_night_light(view) && view->server->layer_overlay && view->tree) {
		wlr_scene_node_reparent(&view->tree->node,
				view->server->layer_overlay);
		wlr_scene_node_raise_to_top(&view->tree->node);
		view->blur_enabled = false;
		if (view->server->focused_view == view) {
			view->server->focused_view = NULL;
			wlr_seat_keyboard_clear_focus(view->server->seat);
			focus_topmost(view->server);
		}
	}
	if (view->ssd.enabled) {
		view_ssd_update(view);
	}
}

static void xdg_toplevel_request_maximize(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, request_maximize);
	(void)data;
	if (view_is_installer(view)) {
		return;
	}
	if (view->xdg_toplevel->requested.maximized) {
		view_set_maximized(view, true);
	} else {
		view_set_maximized(view, false);
	}
}

static void xdg_toplevel_request_fullscreen(struct wl_listener *listener,
		void *data) {
	struct arvit_view *view =
		wl_container_of(listener, view, request_fullscreen);
	(void)data;
	if (view_is_installer(view)) {
		return;
	}
	wlr_log(WLR_DEBUG, "Arvit: fullscreen request (want=%d)",
		view->xdg_toplevel->requested.fullscreen);
	/* The client asked; the shared helper owns the sizing, the frame
	 * teardown and all state bookkeeping. */
	view_set_fullscreen(view, view->xdg_toplevel->requested.fullscreen);
}

void server_new_xdg_toplevel(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_xdg_toplevel);
	struct wlr_xdg_toplevel *xdg_toplevel = data;
	struct wlr_xdg_surface *xdg_surface = xdg_toplevel->base;

	/* F4: resource limit. */
	int view_count = 0;
	struct arvit_view *v;
	wl_list_for_each(v, &server->views, link) {
		view_count++;
	}
	if (view_count >= ARVIT_MAX_VIEWS) {
		wlr_log(WLR_ERROR, "Arvit: max views (%d) reached, "
			"rejecting new toplevel", ARVIT_MAX_VIEWS);
		wlr_xdg_toplevel_send_close(xdg_toplevel);
		return;
	}

	struct arvit_view *view = calloc(1, sizeof(*view));
	if (!view) {
		return;
	}
	view->server = server;
	view->type = ARVIT_VIEW_XDG;
	view->xdg_toplevel = xdg_toplevel;
	view_init_workspace(view);

	const char *aid = xdg_toplevel->app_id;
	const char *title = xdg_toplevel->title;
	bool is_preview = is_preview_identifier(aid) || is_preview_identifier(title);
	view->is_preview = is_preview;
	bool is_dialog = is_system_dialog_identifier(aid) || is_system_dialog_identifier(title);
	view->is_system_dialog = is_dialog;
	bool is_night_light = is_night_light_identifier(aid) || is_night_light_identifier(title);

	struct wlr_scene_tree *target_parent;
	if (is_night_light && server->layer_overlay) {
		target_parent = server->layer_overlay;
	} else if ((is_preview || is_dialog) && server->layer_top) {
		target_parent = server->layer_top;
	} else {
		target_parent = server->views_tree ? server->views_tree : &server->scene->tree;
	}

	if (view_wants_ssd(view)) {
		view->tree = wlr_scene_tree_create(target_parent);
		view->content_tree = wlr_scene_xdg_surface_create(view->tree, xdg_surface);
		xdg_surface->data = view->content_tree;
	} else {
		view->tree = wlr_scene_xdg_surface_create(target_parent, xdg_surface);
		view->content_tree = NULL;
		xdg_surface->data = view->tree;
	}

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
	view->request_minimize.notify = xdg_toplevel_request_minimize;
	wl_signal_add(&xdg_toplevel->events.request_minimize,
			&view->request_minimize);
	view->set_title.notify = xdg_toplevel_set_title;
	wl_signal_add(&xdg_toplevel->events.set_title,
			&view->set_title);

	wl_list_insert(&server->views, &view->link);
}

/* ------------------------------------------------------------------ */
/* XDG popups                                                         */
/* ------------------------------------------------------------------ */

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

void server_new_xdg_popup(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_xdg_popup);
	struct wlr_xdg_popup *xdg_popup = data;

	struct arvit_popup *popup = calloc(1, sizeof(*popup));
	if (!popup) {
		return;
	}
	popup->xdg_popup = xdg_popup;

	struct wlr_xdg_surface *parent =
		wlr_xdg_surface_try_from_wlr_surface(xdg_popup->parent);
	if (parent) {
		struct wlr_scene_tree *parent_tree = parent->data;
		if (parent_tree) {
			bool parent_is_desktop = false;
			struct arvit_view *v;
			wl_list_for_each(v, &server->views, link) {
				if (v->type == ARVIT_VIEW_XDG && v->xdg_toplevel &&
				    v->xdg_toplevel->base == parent) {
					if (view_is_desktop(v)) {
						parent_is_desktop = true;
					}
					break;
				}
			}
			struct wlr_scene_tree *target_tree = (parent_is_desktop && server->layer_top)
				? server->layer_top : parent_tree;
			xdg_popup->base->data =
				wlr_scene_xdg_surface_create(target_tree,
					xdg_popup->base);
		}
	}

	popup->commit.notify = xdg_popup_commit;
	wl_signal_add(&xdg_popup->base->surface->events.commit, &popup->commit);
	popup->destroy.notify = xdg_popup_destroy;
	wl_signal_add(&xdg_popup->events.destroy, &popup->destroy);
}

/* ------------------------------------------------------------------ */
/* Xwayland                                                           */
/* ------------------------------------------------------------------ */

#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND

void xwayland_poll_views(struct arvit_server *server) {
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
					server->views_tree ? server->views_tree : &server->scene->tree);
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
	wl_list_remove(&view->request_fullscreen.link);
	wl_list_remove(&view->xwayland_minimize.link);
	if (view->tree) {
		wlr_scene_node_destroy(&view->tree->node);
		view->tree = NULL;
	}
	wl_list_remove(&view->link);
	struct arvit_server *server = view->server;
	free(view);
	focus_topmost(server);
}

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

static void xwayland_surface_minimize(struct wl_listener *listener,
		void *data) {
	(void)listener;
	(void)data;
}

void server_new_xwayland_surface(struct wl_listener *listener,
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
	view_init_workspace(view);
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

#endif /* ARVIT_HAVE_XWAYLAND */
