/*
 * deco.c — XDG Server-Side Decorations (SSD) for Vitre Desktop.
 *
 * Provides Vitre-styled acrylic frosted-glass titlebars, window title typography
 * (rendered with Cairo & Pango), and control buttons (—, □, ✕) for external
 * applications (Qt, Foot, GTK, Electron, etc.) that negotiate or need server-side decorations.
 */
#include "arvit.h"
#include <cairo/cairo.h>
#include <pango/pangocairo.h>
#include <wlr/interfaces/wlr_buffer.h>
#include <drm_fourcc.h>

/* Global compositor theme mode: dark by default */
static bool arvit_is_dark_theme = true;

/* ------------------------------------------------------------------ */
/* Color Palettes: Vitre Acrylic Frosted Glass (Dark & Light)          */
/* ------------------------------------------------------------------ */

/* Dark Mode Palette */
static const float ssd_dark_bg_active[4]       = { 0.075f, 0.086f, 0.133f, 0.88f };
static const float ssd_dark_bg_inactive[4]     = { 0.059f, 0.070f, 0.106f, 0.72f };
static const float ssd_dark_top_glow[4]        = { 1.000f, 1.000f, 1.000f, 0.15f };
static const float ssd_dark_bot_line[4]        = { 1.000f, 1.000f, 1.000f, 0.08f };
static const float ssd_dark_frame_border[4]    = { 1.000f, 1.000f, 1.000f, 0.08f };
static const float ssd_dark_border_active[4]   = { 0.231f, 0.510f, 0.965f, 0.85f }; /* Vitre Cyan Active Focus */
static const float ssd_dark_border_inactive[4] = { 1.000f, 1.000f, 1.000f, 0.08f }; /* Vitre Subtle Inactive */
static const float ssd_dark_dot_color[4]       = { 0.231f, 0.510f, 0.965f, 0.90f }; /* Vitre Blue */
static const float ssd_dark_icon_color[4]      = { 0.950f, 0.960f, 0.980f, 0.85f };
static const float ssd_dark_btn_hover[4]       = { 1.000f, 1.000f, 1.000f, 0.12f };
static const float ssd_dark_close_hover[4]     = { 0.937f, 0.267f, 0.267f, 0.95f }; /* Vitre Red */

/* Light Mode Palette */
static const float ssd_light_bg_active[4]       = { 0.941f, 0.945f, 0.961f, 0.92f };
static const float ssd_light_bg_inactive[4]     = { 0.965f, 0.969f, 0.980f, 0.80f };
static const float ssd_light_top_glow[4]        = { 0.000f, 0.000f, 0.000f, 0.06f };
static const float ssd_light_bot_line[4]        = { 0.000f, 0.000f, 0.000f, 0.08f };
static const float ssd_light_frame_border[4]    = { 0.000f, 0.000f, 0.000f, 0.10f };
static const float ssd_light_border_active[4]   = { 0.145f, 0.388f, 0.922f, 0.85f };
static const float ssd_light_border_inactive[4] = { 0.000f, 0.000f, 0.000f, 0.10f };
static const float ssd_light_dot_color[4]       = { 0.145f, 0.388f, 0.922f, 0.95f };
static const float ssd_light_icon_color[4]      = { 0.180f, 0.210f, 0.280f, 0.85f };
static const float ssd_light_btn_hover[4]       = { 0.000f, 0.000f, 0.000f, 0.08f };
static const float ssd_light_close_hover[4]     = { 0.937f, 0.267f, 0.267f, 0.95f };

/* ------------------------------------------------------------------ */
/* Cairo / Pango Buffer Wrapper for Scene Graph Nodes                  */
/* ------------------------------------------------------------------ */

struct arvit_cairo_buffer {
	struct wlr_buffer base;
	cairo_surface_t *surface;
	void *data;
	size_t stride;
};

static void arvit_cairo_buffer_destroy(struct wlr_buffer *wlr_buf) {
	struct arvit_cairo_buffer *buf = wl_container_of(wlr_buf, buf, base);
	if (buf->surface) {
		cairo_surface_destroy(buf->surface);
	}
	if (buf->data) {
		free(buf->data);
	}
	free(buf);
}

static bool arvit_cairo_buffer_begin_data_ptr_access(struct wlr_buffer *wlr_buf,
		uint32_t flags, void **data, uint32_t *format, size_t *stride) {
	(void)flags;
	struct arvit_cairo_buffer *buf = wl_container_of(wlr_buf, buf, base);
	*data = buf->data;
	*stride = buf->stride;
	*format = DRM_FORMAT_ARGB8888;
	return true;
}

static void arvit_cairo_buffer_end_data_ptr_access(struct wlr_buffer *wlr_buf) {
	(void)wlr_buf;
}

static const struct wlr_buffer_impl arvit_cairo_buffer_impl = {
	.destroy = arvit_cairo_buffer_destroy,
	.begin_data_ptr_access = arvit_cairo_buffer_begin_data_ptr_access,
	.end_data_ptr_access = arvit_cairo_buffer_end_data_ptr_access,
};

static struct wlr_buffer *arvit_render_title_buffer(const char *title, int max_w, int h, bool is_dark) {
	if (max_w < 10) max_w = 10;
	if (h < 10) h = 10;

	struct arvit_cairo_buffer *buf = calloc(1, sizeof(*buf));
	if (!buf) return NULL;

	int stride = cairo_format_stride_for_width(CAIRO_FORMAT_ARGB32, max_w);
	buf->stride = (size_t)stride;
	buf->data = calloc(1, stride * h);
	if (!buf->data) {
		free(buf);
		return NULL;
	}

	buf->surface = cairo_image_surface_create_for_data(
		(unsigned char *)buf->data, CAIRO_FORMAT_ARGB32, max_w, h, stride);
	if (!buf->surface || cairo_surface_status(buf->surface) != CAIRO_STATUS_SUCCESS) {
		if (buf->surface) cairo_surface_destroy(buf->surface);
		free(buf->data);
		free(buf);
		return NULL;
	}

	wlr_buffer_init(&buf->base, &arvit_cairo_buffer_impl, max_w, h);

	cairo_t *cr = cairo_create(buf->surface);
	if (!cr) {
		wlr_buffer_drop(&buf->base);
		return NULL;
	}

	cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
	cairo_paint(cr);
	cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

	PangoLayout *layout = pango_cairo_create_layout(cr);
	const char *display_text = (title && title[0]) ? title : "Application";
	pango_layout_set_text(layout, display_text, -1);

	PangoFontDescription *desc = pango_font_description_from_string("Inter, Ubuntu, Cantarell, Sans Semi-Bold 10");
	pango_layout_set_font_description(layout, desc);
	pango_font_description_free(desc);

	pango_layout_set_width(layout, max_w * PANGO_SCALE);
	pango_layout_set_ellipsize(layout, PANGO_ELLIPSIZE_END);

	int text_w = 0, text_h = 0;
	pango_layout_get_pixel_size(layout, &text_w, &text_h);

	int y = (h - text_h) / 2;
	cairo_move_to(cr, 0, y > 0 ? y : 0);

	if (is_dark) {
		cairo_set_source_rgba(cr, 0.97f, 0.98f, 0.99f, 0.92f);
	} else {
		cairo_set_source_rgba(cr, 0.06f, 0.09f, 0.16f, 0.92f);
	}

	pango_cairo_show_layout(cr, layout);
	g_object_unref(layout);
	cairo_destroy(cr);
	cairo_surface_flush(buf->surface);

	return &buf->base;
}

/* ------------------------------------------------------------------ */
/* View SSD Lifecycle                                                 */
/* ------------------------------------------------------------------ */

bool view_wants_ssd(struct arvit_view *view) {
	if (!view || view->type != ARVIT_VIEW_XDG || !view->xdg_toplevel) {
		return false;
	}
	if (view_is_desktop(view) || view->is_preview || view->is_system_dialog) {
		return false;
	}
	if (view->xdg_toplevel->parent != NULL) {
		return false;
	}
	const char *aid = view->xdg_toplevel->app_id;
	const char *title = view->xdg_toplevel->title;
	if (aid) {
		if (strncmp(aid, "vitre-", 6) == 0 || strstr(aid, "vitre") != NULL ||
				strstr(aid, "overlay") != NULL || strstr(aid, "transition") != NULL) {
			return false;
		}
	}
	if (title) {
		if (strncmp(title, "vitre-", 6) == 0 || strcasecmp(title, "Vitre Desktop") == 0 ||
				strstr(title, "overlay") != NULL || strstr(title, "transition") != NULL) {
			return false;
		}
	}
	return true;
}

void view_ssd_init(struct arvit_view *view) {
	if (!view || !view->tree || view->ssd.enabled) {
		return;
	}

	struct arvit_ssd *ssd = &view->ssd;
	memset(ssd, 0, sizeof(*ssd));

	ssd->tree = wlr_scene_tree_create(view->tree);
	if (!ssd->tree) {
		return;
	}
	wlr_scene_node_set_position(&ssd->tree->node, 0, 0);

	struct wlr_box geo = {0};
	if (view->xdg_toplevel && view->xdg_toplevel->base) {
		wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &geo);
	}
	int w = geo.width > 0 ? geo.width : 640;
	int h = geo.height > 0 ? geo.height : 480;
	ssd->width = w;
	ssd->height = h;

	const float *bg_col = arvit_is_dark_theme ? ssd_dark_bg_active : ssd_light_bg_active;
	const float *top_glow_col = arvit_is_dark_theme ? ssd_dark_top_glow : ssd_light_top_glow;
	const float *bot_line_col = arvit_is_dark_theme ? ssd_dark_bot_line : ssd_light_bot_line;
	const float *frame_col = arvit_is_dark_theme ? ssd_dark_frame_border : ssd_light_frame_border;
	const float *dot_col = arvit_is_dark_theme ? ssd_dark_dot_color : ssd_light_dot_color;
	const float *icon_col = arvit_is_dark_theme ? ssd_dark_icon_color : ssd_light_icon_color;
	const float *btn_h = arvit_is_dark_theme ? ssd_dark_btn_hover : ssd_light_btn_hover;
	const float *close_h = arvit_is_dark_theme ? ssd_dark_close_hover : ssd_light_close_hover;

	/* 1. Frosted background */
	ssd->bg = wlr_scene_rect_create(ssd->tree, w, ARVIT_SSD_TITLEBAR_H, bg_col);
	if (ssd->bg) {
		wlr_scene_node_set_position(&ssd->bg->node, 0, 0);
	}

	/* 2. Top glow */
	ssd->top_border = wlr_scene_rect_create(ssd->tree, w, 1, top_glow_col);
	if (ssd->top_border) {
		wlr_scene_node_set_position(&ssd->top_border->node, 0, 0);
	}

	/* 3. Bottom divider */
	ssd->bot_border = wlr_scene_rect_create(ssd->tree, w, 1, bot_line_col);
	if (ssd->bot_border) {
		wlr_scene_node_set_position(&ssd->bot_border->node, 0, ARVIT_SSD_TITLEBAR_H - 1);
	}

	/* 4. Frame borders (left, right, bottom) */
	ssd->left_border = wlr_scene_rect_create(ssd->tree, 1, h + ARVIT_SSD_TITLEBAR_H, frame_col);
	if (ssd->left_border) {
		wlr_scene_node_set_position(&ssd->left_border->node, 0, 0);
	}

	ssd->right_border = wlr_scene_rect_create(ssd->tree, 1, h + ARVIT_SSD_TITLEBAR_H, frame_col);
	if (ssd->right_border) {
		wlr_scene_node_set_position(&ssd->right_border->node, w - 1, 0);
	}

	ssd->bottom_border = wlr_scene_rect_create(ssd->tree, w, 1, frame_col);
	if (ssd->bottom_border) {
		wlr_scene_node_set_position(&ssd->bottom_border->node, 0, h + ARVIT_SSD_TITLEBAR_H - 1);
	}

	/* 5. App Dot / Accent */
	ssd->app_dot = wlr_scene_rect_create(ssd->tree, 8, 8, dot_col);
	if (ssd->app_dot) {
		wlr_scene_node_set_position(&ssd->app_dot->node, 14, 13);
	}

	/* 6. Window Title Buffer (Cairo/Pango typography) */
	const char *title = NULL;
	if (view->xdg_toplevel) {
		title = view->xdg_toplevel->title ? view->xdg_toplevel->title : view->xdg_toplevel->app_id;
	}
	int title_max_w = w - 160;
	if (title_max_w < 40) title_max_w = 40;
	struct wlr_buffer *tbuf = arvit_render_title_buffer(title, title_max_w, ARVIT_SSD_TITLEBAR_H, arvit_is_dark_theme);
	if (tbuf) {
		ssd->title_buf = wlr_scene_buffer_create(ssd->tree, tbuf);
		if (ssd->title_buf) {
			wlr_scene_node_set_position(&ssd->title_buf->node, 30, 0);
		}
		wlr_buffer_drop(tbuf);
	}

	/* 7. Buttons */
	/* Close Hover */
	ssd->btn_close_hover = wlr_scene_rect_create(ssd->tree, 44, ARVIT_SSD_TITLEBAR_H, close_h);
	if (ssd->btn_close_hover) {
		wlr_scene_node_set_position(&ssd->btn_close_hover->node, w - 44, 0);
		wlr_scene_node_set_enabled(&ssd->btn_close_hover->node, false);
	}

	/* Close Icon: ✕ formed by center and 4 corners */
	int cx = w - 22, cy = 17;
	ssd->btn_close_icons[0] = wlr_scene_rect_create(ssd->tree, 4, 4, icon_col);
	if (ssd->btn_close_icons[0]) wlr_scene_node_set_position(&ssd->btn_close_icons[0]->node, cx - 2, cy - 2);
	ssd->btn_close_icons[1] = wlr_scene_rect_create(ssd->tree, 2, 2, icon_col);
	if (ssd->btn_close_icons[1]) wlr_scene_node_set_position(&ssd->btn_close_icons[1]->node, cx - 4, cy - 4);
	ssd->btn_close_icons[2] = wlr_scene_rect_create(ssd->tree, 2, 2, icon_col);
	if (ssd->btn_close_icons[2]) wlr_scene_node_set_position(&ssd->btn_close_icons[2]->node, cx + 2, cy - 4);
	ssd->btn_close_icons[3] = wlr_scene_rect_create(ssd->tree, 2, 2, icon_col);
	if (ssd->btn_close_icons[3]) wlr_scene_node_set_position(&ssd->btn_close_icons[3]->node, cx - 4, cy + 2);
	ssd->btn_close_icons[4] = wlr_scene_rect_create(ssd->tree, 2, 2, icon_col);
	if (ssd->btn_close_icons[4]) wlr_scene_node_set_position(&ssd->btn_close_icons[4]->node, cx + 2, cy + 2);

	/* Maximize Hover */
	ssd->btn_max_hover = wlr_scene_rect_create(ssd->tree, 38, ARVIT_SSD_TITLEBAR_H, btn_h);
	if (ssd->btn_max_hover) {
		wlr_scene_node_set_position(&ssd->btn_max_hover->node, w - 82, 0);
		wlr_scene_node_set_enabled(&ssd->btn_max_hover->node, false);
	}

	/* Maximize Icon: □ 10x10 square with 2px borders */
	int mx = w - 63, my = 17;
	ssd->btn_max_icons[0] = wlr_scene_rect_create(ssd->tree, 10, 2, icon_col);
	if (ssd->btn_max_icons[0]) wlr_scene_node_set_position(&ssd->btn_max_icons[0]->node, mx - 5, my - 5);
	ssd->btn_max_icons[1] = wlr_scene_rect_create(ssd->tree, 10, 2, icon_col);
	if (ssd->btn_max_icons[1]) wlr_scene_node_set_position(&ssd->btn_max_icons[1]->node, mx - 5, my + 3);
	ssd->btn_max_icons[2] = wlr_scene_rect_create(ssd->tree, 2, 10, icon_col);
	if (ssd->btn_max_icons[2]) wlr_scene_node_set_position(&ssd->btn_max_icons[2]->node, mx - 5, my - 5);
	ssd->btn_max_icons[3] = wlr_scene_rect_create(ssd->tree, 2, 10, icon_col);
	if (ssd->btn_max_icons[3]) wlr_scene_node_set_position(&ssd->btn_max_icons[3]->node, mx + 3, my - 5);

	/* Minimize Hover */
	ssd->btn_min_hover = wlr_scene_rect_create(ssd->tree, 38, ARVIT_SSD_TITLEBAR_H, btn_h);
	if (ssd->btn_min_hover) {
		wlr_scene_node_set_position(&ssd->btn_min_hover->node, w - 120, 0);
		wlr_scene_node_set_enabled(&ssd->btn_min_hover->node, false);
	}

	/* Minimize Icon: — 10x2 horizontal bar */
	int nx = w - 101, ny = 20;
	ssd->btn_min_icon = wlr_scene_rect_create(ssd->tree, 10, 2, icon_col);
	if (ssd->btn_min_icon) {
		wlr_scene_node_set_position(&ssd->btn_min_icon->node, nx - 5, ny);
	}

	ssd->enabled = true;
	view->blur_enabled = true;

	/* Position content tree right below the titlebar */
	if (view->content_tree) {
		wlr_scene_node_set_position(&view->content_tree->node, 0, ARVIT_SSD_TITLEBAR_H);
	}
}

void view_ssd_update(struct arvit_view *view) {
	if (!view || !view->ssd.enabled || !view->ssd.tree) {
		return;
	}
	struct arvit_ssd *ssd = &view->ssd;
	struct wlr_box geo = {0};
	if (view->xdg_toplevel && view->xdg_toplevel->base) {
		wlr_xdg_surface_get_geometry(view->xdg_toplevel->base, &geo);
	}
	int w = geo.width > 0 ? geo.width : ssd->width;
	int h = geo.height > 0 ? geo.height : ssd->height;
	if (w <= 0) w = 640;
	if (h <= 0) h = 480;

	ssd->width = w;
	ssd->height = h;

	if (ssd->bg) {
		wlr_scene_rect_set_size(ssd->bg, w, ARVIT_SSD_TITLEBAR_H);
	}
	if (ssd->top_border) {
		wlr_scene_rect_set_size(ssd->top_border, w, 1);
	}
	if (ssd->bot_border) {
		wlr_scene_rect_set_size(ssd->bot_border, w, 1);
	}
	if (ssd->left_border) {
		wlr_scene_rect_set_size(ssd->left_border, 1, h + ARVIT_SSD_TITLEBAR_H);
	}
	if (ssd->right_border) {
		wlr_scene_rect_set_size(ssd->right_border, 1, h + ARVIT_SSD_TITLEBAR_H);
		wlr_scene_node_set_position(&ssd->right_border->node, w - 1, 0);
	}
	if (ssd->bottom_border) {
		wlr_scene_rect_set_size(ssd->bottom_border, w, 1);
		wlr_scene_node_set_position(&ssd->bottom_border->node, 0, h + ARVIT_SSD_TITLEBAR_H - 1);
	}

	/* Update title text buffer */
	const char *title = NULL;
	if (view->xdg_toplevel) {
		title = view->xdg_toplevel->title ? view->xdg_toplevel->title : view->xdg_toplevel->app_id;
	}
	int title_max_w = w - 160;
	if (title_max_w < 40) title_max_w = 40;
	struct wlr_buffer *tbuf = arvit_render_title_buffer(title, title_max_w, ARVIT_SSD_TITLEBAR_H, arvit_is_dark_theme);
	if (tbuf) {
		if (!ssd->title_buf) {
			ssd->title_buf = wlr_scene_buffer_create(ssd->tree, tbuf);
			if (ssd->title_buf) {
				wlr_scene_node_set_position(&ssd->title_buf->node, 30, 0);
			}
		} else {
			wlr_scene_buffer_set_buffer(ssd->title_buf, tbuf);
		}
		wlr_buffer_drop(tbuf);
	}

	/* Update buttons position */
	if (ssd->btn_close_hover) {
		wlr_scene_node_set_position(&ssd->btn_close_hover->node, w - 44, 0);
	}
	int cx = w - 22, cy = 17;
	if (ssd->btn_close_icons[0]) wlr_scene_node_set_position(&ssd->btn_close_icons[0]->node, cx - 2, cy - 2);
	if (ssd->btn_close_icons[1]) wlr_scene_node_set_position(&ssd->btn_close_icons[1]->node, cx - 4, cy - 4);
	if (ssd->btn_close_icons[2]) wlr_scene_node_set_position(&ssd->btn_close_icons[2]->node, cx + 2, cy - 4);
	if (ssd->btn_close_icons[3]) wlr_scene_node_set_position(&ssd->btn_close_icons[3]->node, cx - 4, cy + 2);
	if (ssd->btn_close_icons[4]) wlr_scene_node_set_position(&ssd->btn_close_icons[4]->node, cx + 2, cy + 2);

	if (ssd->btn_max_hover) {
		wlr_scene_node_set_position(&ssd->btn_max_hover->node, w - 82, 0);
	}
	int mx = w - 63, my = 17;
	if (ssd->btn_max_icons[0]) wlr_scene_node_set_position(&ssd->btn_max_icons[0]->node, mx - 5, my - 5);
	if (ssd->btn_max_icons[1]) wlr_scene_node_set_position(&ssd->btn_max_icons[1]->node, mx - 5, my + 3);
	if (ssd->btn_max_icons[2]) wlr_scene_node_set_position(&ssd->btn_max_icons[2]->node, mx - 5, my - 5);
	if (ssd->btn_max_icons[3]) wlr_scene_node_set_position(&ssd->btn_max_icons[3]->node, mx + 3, my - 5);

	if (ssd->btn_min_hover) {
		wlr_scene_node_set_position(&ssd->btn_min_hover->node, w - 120, 0);
	}
	int nx = w - 101, ny = 20;
	if (ssd->btn_min_icon) {
		wlr_scene_node_set_position(&ssd->btn_min_icon->node, nx - 5, ny);
	}

	if (view->content_tree) {
		wlr_scene_node_set_position(&view->content_tree->node, 0, ARVIT_SSD_TITLEBAR_H);
	}
}

void view_ssd_update_colors(struct arvit_view *view, bool active) {
	if (!view || !view->ssd.enabled) {
		return;
	}
	struct arvit_ssd *ssd = &view->ssd;
	const float *bg = arvit_is_dark_theme
		? (active ? ssd_dark_bg_active : ssd_dark_bg_inactive)
		: (active ? ssd_light_bg_active : ssd_light_bg_inactive);
	if (ssd->bg) {
		wlr_scene_rect_set_color(ssd->bg, bg);
	}

	const float *tg = arvit_is_dark_theme ? ssd_dark_top_glow : ssd_light_top_glow;
	const float *bl = arvit_is_dark_theme ? ssd_dark_bot_line : ssd_light_bot_line;
	if (ssd->top_border) {
		wlr_scene_rect_set_color(ssd->top_border, active ? tg : bl);
	}
	if (ssd->bot_border) {
		wlr_scene_rect_set_color(ssd->bot_border, bl);
	}

	const float *bc = arvit_is_dark_theme
		? (active ? ssd_dark_border_active : ssd_dark_border_inactive)
		: (active ? ssd_light_border_active : ssd_light_border_inactive);
	if (ssd->left_border) wlr_scene_rect_set_color(ssd->left_border, bc);
	if (ssd->right_border) wlr_scene_rect_set_color(ssd->right_border, bc);
	if (ssd->bottom_border) wlr_scene_rect_set_color(ssd->bottom_border, bc);

	const float *dot = arvit_is_dark_theme ? ssd_dark_dot_color : ssd_light_dot_color;
	if (ssd->app_dot) wlr_scene_rect_set_color(ssd->app_dot, dot);

	const float *ic = arvit_is_dark_theme ? ssd_dark_icon_color : ssd_light_icon_color;
	if (ssd->btn_min_icon) wlr_scene_rect_set_color(ssd->btn_min_icon, ic);
	for (int i = 0; i < 4; i++) {
		if (ssd->btn_max_icons[i]) wlr_scene_rect_set_color(ssd->btn_max_icons[i], ic);
	}
	for (int i = 0; i < 5; i++) {
		if (ssd->btn_close_icons[i]) wlr_scene_rect_set_color(ssd->btn_close_icons[i], ic);
	}

	/* Re-render title text with active/theme color */
	view_ssd_update(view);
}

void view_ssd_set_active(struct arvit_view *view, bool active) {
	view_ssd_update_colors(view, active);
}

void arvit_set_theme_mode(struct arvit_server *server, bool is_dark) {
	arvit_is_dark_theme = is_dark;
	if (!server) return;
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		if (view->ssd.enabled) {
			view_ssd_update_colors(view, server->focused_view == view);
		}
	}
}

bool view_ssd_handle_motion(struct arvit_view *view, double rel_x, double rel_y) {
	if (!view || !view->ssd.enabled) {
		return false;
	}
	if (rel_y < 0 || rel_y >= ARVIT_SSD_TITLEBAR_H) {
		if (view->ssd.hover != ARVIT_SSD_HOVER_NONE) {
			view->ssd.hover = ARVIT_SSD_HOVER_NONE;
			if (view->ssd.btn_close_hover) wlr_scene_node_set_enabled(&view->ssd.btn_close_hover->node, false);
			if (view->ssd.btn_max_hover) wlr_scene_node_set_enabled(&view->ssd.btn_max_hover->node, false);
			if (view->ssd.btn_min_hover) wlr_scene_node_set_enabled(&view->ssd.btn_min_hover->node, false);
		}
		return false;
	}

	int w = view->ssd.width;
	enum arvit_ssd_hover h = ARVIT_SSD_HOVER_TITLE;
	if (rel_x >= w - 44 && rel_x < w) {
		h = ARVIT_SSD_HOVER_CLOSE;
	} else if (rel_x >= w - 82 && rel_x < w - 44) {
		h = ARVIT_SSD_HOVER_MAX;
	} else if (rel_x >= w - 120 && rel_x < w - 82) {
		h = ARVIT_SSD_HOVER_MIN;
	}

	view->ssd.hover = h;
	if (view->ssd.btn_close_hover) {
		wlr_scene_node_set_enabled(&view->ssd.btn_close_hover->node, h == ARVIT_SSD_HOVER_CLOSE);
	}
	if (view->ssd.btn_max_hover) {
		wlr_scene_node_set_enabled(&view->ssd.btn_max_hover->node, h == ARVIT_SSD_HOVER_MAX);
	}
	if (view->ssd.btn_min_hover) {
		wlr_scene_node_set_enabled(&view->ssd.btn_min_hover->node, h == ARVIT_SSD_HOVER_MIN);
	}

	return true;
}

bool view_ssd_handle_button(struct arvit_view *view, double rel_x, double rel_y,
		uint32_t button, uint32_t state, uint32_t time) {
	if (!view || !view->ssd.enabled) {
		return false;
	}
	if (rel_y < 0 || rel_y >= ARVIT_SSD_TITLEBAR_H) {
		return false;
	}

	if (state != WL_POINTER_BUTTON_STATE_PRESSED) {
		return true;
	}

#ifndef BTN_LEFT
#define BTN_LEFT 0x110
#endif
	if (button != BTN_LEFT) {
		return true;
	}

	int w = view->ssd.width;
	if (rel_x >= w - 44 && rel_x < w) {
		wlr_log(WLR_INFO, "Arvit SSD: Close clicked for view %p", (void *)view);
		if (view->xdg_toplevel) {
			wlr_xdg_toplevel_send_close(view->xdg_toplevel);
		}
		return true;
	}
	if (rel_x >= w - 82 && rel_x < w - 44) {
		wlr_log(WLR_INFO, "Arvit SSD: Maximize clicked for view %p", (void *)view);
		view_toggle_maximized(view);
		return true;
	}
	if (rel_x >= w - 120 && rel_x < w - 82) {
		wlr_log(WLR_INFO, "Arvit SSD: Minimize clicked for view %p", (void *)view);
		view_set_minimized(view, true);
		return true;
	}

	/* Titlebar drag / double-click to maximize */
	if (time - view->ssd.last_click_time < 300) {
		view_toggle_maximized(view);
	} else {
		begin_interactive(view, ARVIT_CURSOR_MOVE, 0);
	}
	view->ssd.last_click_time = time;
	return true;
}

void view_ssd_destroy(struct arvit_view *view) {
	if (!view || !view->ssd.enabled) {
		return;
	}
	if (view->ssd.tree) {
		wlr_scene_node_destroy(&view->ssd.tree->node);
		view->ssd.tree = NULL;
	}
	memset(&view->ssd, 0, sizeof(view->ssd));
}

/* ------------------------------------------------------------------ */
/* XDG toplevel decoration protocol handlers                          */
/* ------------------------------------------------------------------ */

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
		WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE);
}

void server_new_toplevel_decoration(struct wl_listener *listener,
		void *data) {
	struct wlr_xdg_toplevel_decoration_v1 *deco = data;
	(void)listener;
	wlr_xdg_toplevel_decoration_v1_set_mode(deco,
		WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE);

	struct arvit_decoration *handler = calloc(1, sizeof(*handler));
	if (!handler) {
		return;
	}
	handler->destroy.notify = decoration_handle_destroy;
	wl_signal_add(&deco->events.destroy, &handler->destroy);
	handler->request_mode.notify = decoration_handle_request_mode;
	wl_signal_add(&deco->events.request_mode, &handler->request_mode);
}
