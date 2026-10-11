/*
 * anim.c — F3 Window animation system (open/close opacity fade).
 */
#include "arvit.h"

static double ease_out_cubic(double t) {
	double inv = 1.0 - t;
	return 1.0 - inv * inv * inv;
}

static void find_buffer_node(struct wlr_scene_buffer *buf,
		int x, int y, void *user_data) {
	(void)x; (void)y;
	struct wlr_scene_buffer **out = user_data;
	if (*out) {
		return;
	}
	*out = buf;
}

static struct wlr_scene_buffer *find_scene_buffer(
		struct wlr_scene_tree *tree) {
	struct wlr_scene_buffer *buf = NULL;
	wlr_scene_node_for_each_buffer(&tree->node, find_buffer_node, &buf);
	return buf;
}

void view_resolve_scene_buffer(struct arvit_view *view) {
	if (view->scene_buffer || !view->tree) {
		return;
	}
	view->scene_buffer = find_scene_buffer(view->tree);
}

int animation_tick(void *data) {
	struct arvit_server *server = data;
	if (!server) {
		return 0;
	}
	bool any_armed = false;
	struct arvit_view *view, *tmp;
	wl_list_for_each_safe(view, tmp, &server->views, link) {
		struct arvit_anim *anim = &view->anim;
		if (!anim->armed || anim->type == ARVIT_ANIM_NONE || anim->duration_ms <= 0) {
			continue;
		}

		anim->progress += (1000.0 / ARVIT_ANIM_FPS) / anim->duration_ms;
		if (anim->progress >= 1.0) {
			anim->progress = 1.0;
		}

		double eased = ease_out_cubic(anim->progress);

		if (anim->type == ARVIT_ANIM_OPEN) {
			view_resolve_scene_buffer(view);
			if (view->scene_buffer) {
				wlr_scene_buffer_set_opacity(view->scene_buffer,
					(float)eased);
			}
		} else if (anim->type == ARVIT_ANIM_CLOSE) {
			view_resolve_scene_buffer(view);
			if (view->scene_buffer) {
				wlr_scene_buffer_set_opacity(view->scene_buffer,
					(float)(1.0 - eased));
			}
		}

		if (anim->progress >= 1.0) {
			anim->armed = false;
			if (anim->type == ARVIT_ANIM_OPEN) {
				view_resolve_scene_buffer(view);
				if (view->scene_buffer) {
					wlr_scene_buffer_set_opacity(
						view->scene_buffer, 1.0f);
				}
			} else if (anim->type == ARVIT_ANIM_CLOSE) {
				anim->type = ARVIT_ANIM_NONE;
				if (anim->unmap_deferred) {
					anim->unmap_deferred = false;
					view->mapped = false;
					wlr_log(WLR_DEBUG,
						"Arvit: deferred close anim done, "
						"unmapping view");
					if (server->focused_view == view) {
						server->focused_view = NULL;
						view_activate(view, false);
						focus_topmost(server);
					}
				}
				continue;
			}
			anim->type = ARVIT_ANIM_NONE;
		} else {
			any_armed = true;
		}
	}

	if (any_armed && server->anim_timer) {
		wl_event_source_timer_update(server->anim_timer,
			1000 / ARVIT_ANIM_FPS);
	}
	return 0;
}

void animation_start_open(struct arvit_view *view) {
	if (view_is_desktop(view)) {
		return;
	}
	struct arvit_anim *anim = &view->anim;
	if (!view->server->animations_enabled) {
		return;
	}
	anim->armed = false;
	view_resolve_scene_buffer(view);
	if (!view->scene_buffer) {
		return;
	}
	anim->type = ARVIT_ANIM_OPEN;
	anim->progress = 0.0;
	anim->duration_ms = ARVIT_ANIM_OPEN_MS;
	anim->armed = true;
	wlr_scene_buffer_set_opacity(view->scene_buffer, 0.0f);
	wl_event_source_timer_update(view->server->anim_timer,
		1000 / ARVIT_ANIM_FPS);
}

__attribute__((unused))
void animation_start_close(struct arvit_view *view) {
	if (view_is_desktop(view)) {
		return;
	}
	struct arvit_anim *anim = &view->anim;
	if (!view->server->animations_enabled) {
		return;
	}
	anim->armed = false;
	view_resolve_scene_buffer(view);
	if (!view->scene_buffer) {
		return;
	}
	anim->type = ARVIT_ANIM_CLOSE;
	anim->progress = 0.0;
	anim->duration_ms = ARVIT_ANIM_CLOSE_MS;
	anim->unmap_deferred = true;
	anim->armed = true;
	wlr_scene_buffer_set_opacity(view->scene_buffer, 1.0f);
	wl_event_source_timer_update(view->server->anim_timer,
		1000 / ARVIT_ANIM_FPS);
}
