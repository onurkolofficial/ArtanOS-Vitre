/*
 * layer.c — Layer shell surface handling.
 */
#include "arvit.h"

static void layer_handle_map(struct wl_listener *listener, void *data) {
	struct arvit_layer *layer = wl_container_of(listener, layer, map);
	(void)data;
	layer->mapped = true;
	if (layer->server->locked) {
		return;
	}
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

void server_new_layer_surface(struct wl_listener *listener, void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_layer_surface);
	struct wlr_layer_surface_v1 *layer_surface = data;

	/* F4: Block layer-shell surfaces during session lock. */
	if (server->locked) {
		wlr_layer_surface_v1_destroy(layer_surface);
		return;
	}

	struct arvit_layer *layer = calloc(1, sizeof(*layer));
	if (!layer) {
		return;
	}
	layer->server = server;
	layer->layer_surface = layer_surface;
	struct wlr_scene_tree *parent = server->layer_top ? server->layer_top : &server->scene->tree;
	if (server->layer_background && server->layer_top) {
		switch (layer_surface->current.layer) {
		case ZWLR_LAYER_SHELL_V1_LAYER_BACKGROUND:
			parent = server->layer_background;
			break;
		case ZWLR_LAYER_SHELL_V1_LAYER_BOTTOM:
			parent = server->layer_bottom;
			break;
		case ZWLR_LAYER_SHELL_V1_LAYER_TOP:
			parent = server->layer_top;
			break;
		case ZWLR_LAYER_SHELL_V1_LAYER_OVERLAY:
			parent = server->layer_overlay;
			break;
		}
	}
	layer->tree = wlr_scene_tree_create(parent);
	wlr_scene_layer_surface_v1_create(layer->tree, layer_surface);

	layer->map.notify = layer_handle_map;
	wl_signal_add(&layer_surface->surface->events.map, &layer->map);
	layer->unmap.notify = layer_handle_unmap;
	wl_signal_add(&layer_surface->surface->events.unmap, &layer->unmap);
	layer->destroy.notify = layer_handle_destroy;
	wl_signal_add(&layer_surface->events.destroy, &layer->destroy);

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

	/* F3: detect blur-enabled layer surfaces by namespace. */
	const char *ns = layer_surface->namespace;
	if (ns && server->blur && arvit_blur_enabled(server->blur)) {
		if (strcmp(ns, "panel") == 0 ||
				strcmp(ns, "dock") == 0 ||
				strcmp(ns, "launcher") == 0 ||
				strcmp(ns, "notifications") == 0 ||
				strcmp(ns, "quick-settings") == 0 ||
				strcmp(ns, "calendar") == 0) {
			layer->blur_enabled = true;
			wlr_log(WLR_DEBUG,
				"Arvit: blur enabled for layer '%s'", ns);
		}
	}

	wl_list_insert(&server->layers, &layer->link);
}
