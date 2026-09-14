/*
 * deco.c — XDG decoration handling (always client-side).
 */
#include "arvit.h"

void decoration_handle_destroy(struct wl_listener *listener, void *data) {
	struct arvit_decoration *deco =
		wl_container_of(listener, deco, destroy);
	(void)data;
	wl_list_remove(&deco->destroy.link);
	wl_list_remove(&deco->request_mode.link);
	free(deco);
}

void decoration_handle_request_mode(struct wl_listener *listener,
		void *data) {
	struct wlr_xdg_toplevel_decoration_v1 *deco = data;
	(void)listener;
	wlr_xdg_toplevel_decoration_v1_set_mode(deco,
		WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE);
}

void server_new_toplevel_decoration(struct wl_listener *listener,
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
