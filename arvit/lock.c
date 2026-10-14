/*
 * lock.c — Session lock handling (greeters / lockers).
 */
#include "arvit.h"

/* Detaches a lock surface from its server and frees it. */
static void lock_surface_free(struct arvit_lock_surface *ls) {
	if (ls->hooked) {
		wl_list_remove(&ls->map.link);
		wl_list_remove(&ls->unmap.link);
		ls->hooked = false;
	}
	wl_list_remove(&ls->destroy.link);
	wl_list_remove(&ls->link);
	free(ls);
}

static void lock_clear(struct arvit_server *server) {
	struct arvit_lock_surface *ls, *tmp;
	wl_list_for_each_safe(ls, tmp, &server->lock_surfaces, link) {
		lock_surface_free(ls);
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
	/* The surface can be torn down between arming the listener and mapping. */
	if (ls->lock_surface == NULL || ls->lock_surface->surface == NULL) {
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
	if (ls->lock_surface == NULL || ls->lock_surface->surface == NULL) {
		return;
	}
	if (ls->server->lock_focus_surface == ls->lock_surface->surface) {
		ls->server->lock_focus_surface = NULL;
	}
}

static void lock_surface_handle_destroy(struct wl_listener *listener,
		void *data) {
	struct arvit_lock_surface *ls =
		wl_container_of(listener, ls, destroy);
	(void)data;
	if (ls->lock_surface != NULL && ls->lock_surface->surface != NULL &&
			ls->server->lock_focus_surface ==
				ls->lock_surface->surface) {
		ls->server->lock_focus_surface = NULL;
	}
	lock_surface_free(ls);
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

	struct arvit_lock_surface *ls = calloc(1, sizeof(*ls));
	if (!ls) {
		return;
	}
	ls->server = server;
	ls->lock_surface = surface;
	/* The destroy listener is always armed: the client may attach the real
	 * surface after this point, and we still need to reclaim `ls` then. */
	ls->destroy.notify = lock_surface_handle_destroy;
	wl_signal_add(&surface->events.destroy, &ls->destroy);
	wl_list_insert(&server->lock_surfaces, &ls->link);

	/*
	 * surface->surface is NULL when the client created the lock surface
	 * without attaching one (create_surface(NULL)). Dereferencing it to hook
	 * map/unmap used to be a NULL dereference here; the lock surface stays
	 * tracked and simply renders nothing until a surface arrives.
	 */
	if (surface->surface == NULL) {
		return;
	}
	wlr_scene_subsurface_tree_create(server->lock_tree, surface->surface);
	ls->map.notify = lock_surface_handle_map;
	wl_signal_add(&surface->surface->events.map, &ls->map);
	ls->unmap.notify = lock_surface_handle_unmap;
	wl_signal_add(&surface->surface->events.unmap, &ls->unmap);
	ls->hooked = true;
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

void server_new_lock(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_lock);
	struct wlr_session_lock_v1 *lock = data;
	if (server->locked) {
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

	/* F4: Immediately revoke keyboard and pointer focus. */
	wlr_seat_set_keyboard(server->seat, NULL);
	wlr_seat_keyboard_clear_focus(server->seat);
	wlr_seat_pointer_clear_focus(server->seat);

	wlr_session_lock_v1_send_locked(lock);
}
