/*
 * deco.c — XDG Server-Side Decorations (SSD) for Vitre Desktop.
 *
 * Provides Vitre-styled frosted-glass titlebars (matching VitreHeaderBar and
 * VitreWindowControls), Cairo/Pango anti-aliased vector window controls,
 * rounded top corners, active cyan focus framing, and proper CSD/SSD
 * negotiation so CSD-native apps keep their own titlebars.
 */
#include "arvit.h"
#include <cairo/cairo.h>
#include <pango/pangocairo.h>
#include <wlr/interfaces/wlr_buffer.h>
#include <drm_fourcc.h>
#include <ctype.h>
#include <math.h>
#include <stdio.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define SSD_CORNER_R   12.0
#define SSD_BTN_SIZE   28
#define SSD_BTN_GAP    6
#define SSD_BTN_RIGHT  8
#define SSD_BTN_RADIUS 6.0

/* Global compositor theme mode: dark by default */
static bool arvit_is_dark_theme = true;

/* ------------------------------------------------------------------ */
/* Color Palettes: Vitre UI (Dark & Light)                            */
/* ------------------------------------------------------------------ */

static const float ssd_dark_border_active[4]    = { 0.220f, 0.741f, 0.973f, 1.00f }; /* #38bdf8 Vitre Cyan */
static const float ssd_dark_border_inactive[4]  = { 1.000f, 1.000f, 1.000f, 0.24f };
static const float ssd_light_border_active[4]   = { 0.145f, 0.388f, 0.922f, 1.00f }; /* #2563eb */
static const float ssd_light_border_inactive[4] = { 0.000f, 0.000f, 0.000f, 0.20f };

static bool str_contains_ci(const char *haystack, const char *needle) {
	if (!haystack || !needle || !needle[0]) return false;
	size_t nlen = strlen(needle);
	for (const char *p = haystack; *p; p++) {
		size_t i = 0;
		while (i < nlen && p[i] && tolower((unsigned char)p[i]) == tolower((unsigned char)needle[i])) {
			i++;
		}
		if (i == nlen) return true;
	}
	return false;
}

/* ------------------------------------------------------------------ */
/* Cairo / Pango Buffer Wrapper for Scene Graph Nodes                 */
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

static void cairo_rounded_rect(cairo_t *cr, double x, double y, double w, double h, double r) {
	if (r <= 0.0) {
		cairo_rectangle(cr, x, y, w, h);
		return;
	}
	if (r > w * 0.5) r = w * 0.5;
	if (r > h * 0.5) r = h * 0.5;
	cairo_new_sub_path(cr);
	cairo_arc(cr, x + w - r, y + r, r, -M_PI * 0.5, 0.0);
	cairo_arc(cr, x + w - r, y + h - r, r, 0.0, M_PI * 0.5);
	cairo_arc(cr, x + r, y + h - r, r, M_PI * 0.5, M_PI);
	cairo_arc(cr, x + r, y + r, r, M_PI, M_PI * 1.5);
	cairo_close_path(cr);
}

static void cairo_top_rounded_rect(cairo_t *cr, double x, double y, double w, double h, double r) {
	if (r <= 0.0) {
		cairo_rectangle(cr, x, y, w, h);
		return;
	}
	if (r > w * 0.5) r = w * 0.5;
	if (r > h) r = h;
	cairo_new_sub_path(cr);
	cairo_move_to(cr, x, y + h);
	cairo_line_to(cr, x, y + r);
	cairo_arc(cr, x + r, y + r, r, M_PI, M_PI * 1.5);
	cairo_line_to(cr, x + w - r, y);
	cairo_arc(cr, x + w - r, y + r, r, -M_PI * 0.5, 0.0);
	cairo_line_to(cr, x + w, y + h);
	cairo_close_path(cr);
}

static void draw_app_icon(cairo_t *cr, const char *app_id, const char *title,
		double x, double y, double sz, bool is_dark) {
	bool is_term = str_contains_ci(app_id, "foot") ||
		str_contains_ci(app_id, "term") ||
		str_contains_ci(app_id, "alacritty") ||
		str_contains_ci(app_id, "kitty") ||
		str_contains_ci(app_id, "konsole") ||
		str_contains_ci(app_id, "wezterm") ||
		str_contains_ci(title, "terminal");

	cairo_save(cr);
	cairo_rounded_rect(cr, x, y, sz, sz, 4.5);
	if (is_term) {
		cairo_set_source_rgba(cr, 0.09, 0.14, 0.24, 0.95);
		cairo_fill_preserve(cr);
		cairo_set_source_rgba(cr, 0.220, 0.741, 0.973, 0.90);
		cairo_set_line_width(cr, 1.3);
		cairo_stroke(cr);

		/* Crisp >_ prompt */
		cairo_set_source_rgba(cr, 0.220, 0.741, 0.973, 1.0);
		cairo_set_line_width(cr, 1.6);
		cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
		cairo_set_line_join(cr, CAIRO_LINE_JOIN_ROUND);
		cairo_move_to(cr, x + 4.5, y + 5.5);
		cairo_line_to(cr, x + 8.0, y + 9.0);
		cairo_line_to(cr, x + 4.5, y + 12.5);
		cairo_stroke(cr);

		cairo_move_to(cr, x + 9.5, y + 12.5);
		cairo_line_to(cr, x + 13.5, y + 12.5);
		cairo_stroke(cr);
	} else {
		if (is_dark) {
			cairo_set_source_rgba(cr, 0.220, 0.741, 0.973, 0.22);
		} else {
			cairo_set_source_rgba(cr, 0.145, 0.388, 0.922, 0.16);
		}
		cairo_fill_preserve(cr);
		if (is_dark) {
			cairo_set_source_rgba(cr, 0.220, 0.741, 0.973, 0.92);
		} else {
			cairo_set_source_rgba(cr, 0.145, 0.388, 0.922, 0.92);
		}
		cairo_set_line_width(cr, 1.3);
		cairo_stroke(cr);

		/* Inner app window glyph */
		cairo_rounded_rect(cr, x + 4.5, y + 4.5, sz - 9.0, sz - 9.0, 2.0);
		cairo_set_line_width(cr, 1.4);
		cairo_stroke(cr);
	}
	cairo_restore(cr);
}

static void draw_control_button(cairo_t *cr, double bx, double by, double bsz,
		enum arvit_ssd_hover kind, bool hovered, bool active, bool maximized, bool is_dark) {
	cairo_save(cr);

	/* Hover pill (matching VitreWindowControls 28x28, 6px radius) */
	if (hovered) {
		cairo_rounded_rect(cr, bx, by, bsz, bsz, SSD_BTN_RADIUS);
		if (kind == ARVIT_SSD_HOVER_CLOSE) {
			cairo_set_source_rgba(cr, 0.937, 0.267, 0.267, 0.90);
		} else if (is_dark) {
			cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.10);
		} else {
			cairo_set_source_rgba(cr, 0.0, 0.0, 0.0, 0.07);
		}
		cairo_fill(cr);
	}

	double cx = bx + bsz * 0.5;
	double cy = by + bsz * 0.5;
	double alpha = active ? 0.92 : 0.65;
	if (hovered && kind == ARVIT_SSD_HOVER_CLOSE) {
		cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 1.0);
	} else if (is_dark) {
		cairo_set_source_rgba(cr, 0.96, 0.97, 0.99, alpha);
	} else {
		cairo_set_source_rgba(cr, 0.15, 0.18, 0.25, alpha);
	}

	cairo_set_line_width(cr, 1.35);
	cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND);
	cairo_set_line_join(cr, CAIRO_LINE_JOIN_ROUND);

	if (kind == ARVIT_SSD_HOVER_MIN) {
		cairo_move_to(cr, cx - 5.0, cy + 0.5);
		cairo_line_to(cr, cx + 5.0, cy + 0.5);
		cairo_stroke(cr);
	} else if (kind == ARVIT_SSD_HOVER_MAX) {
		if (!maximized) {
			cairo_rounded_rect(cr, cx - 4.5, cy - 4.5, 9.0, 9.0, 1.2);
			cairo_stroke(cr);
		} else {
			/* Restore: two overlapping squares */
			cairo_rounded_rect(cr, cx - 4.5, cy - 2.5, 7.0, 7.0, 1.0);
			cairo_stroke(cr);
			cairo_move_to(cr, cx - 2.0, cy - 4.5);
			cairo_line_to(cr, cx + 4.5, cy - 4.5);
			cairo_line_to(cr, cx + 4.5, cy + 2.0);
			cairo_stroke(cr);
		}
	} else if (kind == ARVIT_SSD_HOVER_CLOSE) {
		cairo_move_to(cr, cx - 4.5, cy - 4.5);
		cairo_line_to(cr, cx + 4.5, cy + 4.5);
		cairo_move_to(cr, cx + 4.5, cy - 4.5);
		cairo_line_to(cr, cx - 4.5, cy + 4.5);
		cairo_stroke(cr);
	}

	cairo_restore(cr);
}

static struct wlr_buffer *arvit_render_titlebar_buffer(int w, int h,
		const char *title, const char *app_id,
		bool active, bool maximized, bool is_dark, enum arvit_ssd_hover hover) {
	if (w < 60) w = 60;
	if (h < 20) h = 20;

	struct arvit_cairo_buffer *buf = calloc(1, sizeof(*buf));
	if (!buf) return NULL;

	int stride = cairo_format_stride_for_width(CAIRO_FORMAT_ARGB32, w);
	buf->stride = (size_t)stride;
	buf->data = calloc(1, (size_t)stride * (size_t)h);
	if (!buf->data) {
		free(buf);
		return NULL;
	}

	buf->surface = cairo_image_surface_create_for_data(
		(unsigned char *)buf->data, CAIRO_FORMAT_ARGB32, w, h, stride);
	if (!buf->surface || cairo_surface_status(buf->surface) != CAIRO_STATUS_SUCCESS) {
		if (buf->surface) cairo_surface_destroy(buf->surface);
		free(buf->data);
		free(buf);
		return NULL;
	}

	wlr_buffer_init(&buf->base, &arvit_cairo_buffer_impl, w, h);

	cairo_t *cr = cairo_create(buf->surface);
	if (!cr) {
		wlr_buffer_drop(&buf->base);
		return NULL;
	}

	/* Clear transparent corners */
	cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
	cairo_paint(cr);
	cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

	double radius = maximized ? 0.0 : SSD_CORNER_R;
	double bw = maximized ? 0.0 : (active ? 2.0 : 1.0);
	double inset = bw * 0.5;

	/* 1. Rounded header background */
	cairo_top_rounded_rect(cr, inset, inset, (double)w - bw, (double)h - inset,
		radius > inset ? radius - inset : 0.0);
	if (is_dark) {
		if (active) {
			cairo_set_source_rgba(cr, 0.043, 0.059, 0.098, 0.90); /* #0b0f19 frosted dark */
		} else {
			cairo_set_source_rgba(cr, 0.043, 0.059, 0.098, 0.78);
		}
	} else {
		if (active) {
			cairo_set_source_rgba(cr, 0.973, 0.980, 0.988, 0.92);
		} else {
			cairo_set_source_rgba(cr, 0.973, 0.980, 0.988, 0.82);
		}
	}
	cairo_fill(cr);

	/* 2. Subtle bottom divider line under headerbar */
	cairo_save(cr);
	if (is_dark) {
		cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.08);
	} else {
		cairo_set_source_rgba(cr, 0.0, 0.0, 0.0, 0.08);
	}
	cairo_set_line_width(cr, 1.0);
	cairo_move_to(cr, bw, (double)h - 0.5);
	cairo_line_to(cr, (double)w - bw, (double)h - 0.5);
	cairo_stroke(cr);
	cairo_restore(cr);

	/* 3. Outer focus border along left, top-left arc, top, top-right arc, right */
	if (bw > 0.0) {
		double r = radius > inset ? radius - inset : 0.0;
		cairo_new_sub_path(cr);
		cairo_move_to(cr, inset, (double)h);
		if (r > 0.0) {
			cairo_line_to(cr, inset, inset + r);
			cairo_arc(cr, inset + r, inset + r, r, M_PI, M_PI * 1.5);
			cairo_line_to(cr, (double)w - inset - r, inset);
			cairo_arc(cr, (double)w - inset - r, inset + r, r, -M_PI * 0.5, 0.0);
			cairo_line_to(cr, (double)w - inset, (double)h);
		} else {
			cairo_line_to(cr, inset, inset);
			cairo_line_to(cr, (double)w - inset, inset);
			cairo_line_to(cr, (double)w - inset, (double)h);
		}
		if (active) {
			if (is_dark) {
				cairo_set_source_rgba(cr, 0.220, 0.741, 0.973, 1.0);
			} else {
				cairo_set_source_rgba(cr, 0.145, 0.388, 0.922, 1.0);
			}
		} else {
			if (is_dark) {
				cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.24);
			} else {
				cairo_set_source_rgba(cr, 0.0, 0.0, 0.0, 0.20);
			}
		}
		cairo_set_line_width(cr, bw);
		cairo_stroke(cr);
	}

	/* 4. Left App Icon (18x18 at x=12, y=(46-18)/2=14) */
	draw_app_icon(cr, app_id, title, 12.0, ((double)h - 18.0) * 0.5, 18.0, is_dark);

	/* 5. Title Typography (matching VitreHeaderBar 13px SemiBold) */
	double title_x = 38.0;
	double buttons_w = SSD_BTN_RIGHT + 3 * SSD_BTN_SIZE + 2 * SSD_BTN_GAP + 12;
	int title_max_w = w - (int)title_x - (int)buttons_w;
	if (title_max_w > 20) {
		PangoLayout *layout = pango_cairo_create_layout(cr);
		const char *display_text = (title && title[0]) ? title : ((app_id && app_id[0]) ? app_id : "Application");
		pango_layout_set_text(layout, display_text, -1);

		PangoFontDescription *desc = pango_font_description_from_string("Inter, Segoe UI, Ubuntu, Sans Semi-Bold 10");
		pango_layout_set_font_description(layout, desc);
		pango_font_description_free(desc);

		pango_layout_set_width(layout, title_max_w * PANGO_SCALE);
		pango_layout_set_ellipsize(layout, PANGO_ELLIPSIZE_END);

		int text_w = 0, text_h = 0;
		pango_layout_get_pixel_size(layout, &text_w, &text_h);
		int ty = (h - text_h) / 2;
		cairo_move_to(cr, title_x, ty > 0 ? (double)ty : 0.0);

		double t_alpha = active ? 0.96 : 0.70;
		if (is_dark) {
			cairo_set_source_rgba(cr, 0.97, 0.98, 1.0, t_alpha);
		} else {
			cairo_set_source_rgba(cr, 0.06, 0.09, 0.16, t_alpha);
		}
		pango_cairo_show_layout(cr, layout);
		g_object_unref(layout);
	}

	/* 6. Right Window Controls (—, □, ✕) */
	double by = ((double)h - (double)SSD_BTN_SIZE) * 0.5;
	double close_x = (double)(w - SSD_BTN_RIGHT - SSD_BTN_SIZE);
	double max_x   = close_x - (double)(SSD_BTN_GAP + SSD_BTN_SIZE);
	double min_x   = max_x - (double)(SSD_BTN_GAP + SSD_BTN_SIZE);

	if (min_x > title_x + 12.0) {
		draw_control_button(cr, min_x, by, SSD_BTN_SIZE, ARVIT_SSD_HOVER_MIN,
			hover == ARVIT_SSD_HOVER_MIN, active, maximized, is_dark);
	}
	if (max_x > title_x + 12.0) {
		draw_control_button(cr, max_x, by, SSD_BTN_SIZE, ARVIT_SSD_HOVER_MAX,
			hover == ARVIT_SSD_HOVER_MAX, active, maximized, is_dark);
	}
	draw_control_button(cr, close_x, by, SSD_BTN_SIZE, ARVIT_SSD_HOVER_CLOSE,
		hover == ARVIT_SSD_HOVER_CLOSE, active, maximized, is_dark);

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
	if (view_is_night_light(view)) {
		return false;
	}
	if (view->client_prefers_csd) {
		return false;
	}
	if (view_is_desktop(view) || view_is_installer(view) || view->is_preview || view->is_system_dialog) {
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

static void view_ssd_sync_borders(struct arvit_view *view) {
	struct arvit_ssd *ssd = &view->ssd;
	bool active = ssd->active;
	bool maximized = view->maximized;
	int w = ssd->width;
	int h = ssd->height;
	int bw = maximized ? 0 : (active ? 2 : 1);

	const float *bc = arvit_is_dark_theme
		? (active ? ssd_dark_border_active : ssd_dark_border_inactive)
		: (active ? ssd_light_border_active : ssd_light_border_inactive);

	if (ssd->left_border) {
		wlr_scene_node_set_enabled(&ssd->left_border->node, bw > 0);
		if (bw > 0) {
			wlr_scene_rect_set_color(ssd->left_border, bc);
			wlr_scene_rect_set_size(ssd->left_border, bw, h);
			wlr_scene_node_set_position(&ssd->left_border->node, 0, ARVIT_SSD_TITLEBAR_H);
		}
	}
	if (ssd->right_border) {
		wlr_scene_node_set_enabled(&ssd->right_border->node, bw > 0);
		if (bw > 0) {
			wlr_scene_rect_set_color(ssd->right_border, bc);
			wlr_scene_rect_set_size(ssd->right_border, bw, h);
			wlr_scene_node_set_position(&ssd->right_border->node, w - bw, ARVIT_SSD_TITLEBAR_H);
		}
	}
	if (ssd->bottom_border) {
		wlr_scene_node_set_enabled(&ssd->bottom_border->node, bw > 0);
		if (bw > 0) {
			wlr_scene_rect_set_color(ssd->bottom_border, bc);
			wlr_scene_rect_set_size(ssd->bottom_border, w, bw);
			wlr_scene_node_set_position(&ssd->bottom_border->node, 0, ARVIT_SSD_TITLEBAR_H + h - bw);
		}
	}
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
	ssd->active = (view->server && view->server->focused_view == view);

	const float *bc = arvit_is_dark_theme
		? (ssd->active ? ssd_dark_border_active : ssd_dark_border_inactive)
		: (ssd->active ? ssd_light_border_active : ssd_light_border_inactive);

	ssd->left_border = wlr_scene_rect_create(ssd->tree, 2, h, bc);
	ssd->right_border = wlr_scene_rect_create(ssd->tree, 2, h, bc);
	ssd->bottom_border = wlr_scene_rect_create(ssd->tree, w, 2, bc);

	ssd->enabled = true;
	view->blur_enabled = true;

	/* Position content tree right below the titlebar */
	if (view->content_tree) {
		wlr_scene_node_set_position(&view->content_tree->node, 0, ARVIT_SSD_TITLEBAR_H);
	}

	view_ssd_update(view);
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

	view_ssd_sync_borders(view);

	const char *title = (view->xdg_toplevel && view->xdg_toplevel->title) ? view->xdg_toplevel->title : "";
	const char *app_id = (view->xdg_toplevel && view->xdg_toplevel->app_id) ? view->xdg_toplevel->app_id : "";

	bool cache_hit = ssd->titlebar_buf != NULL &&
		ssd->cached_width == w &&
		ssd->cached_active == ssd->active &&
		ssd->cached_maximized == view->maximized &&
		ssd->cached_dark == arvit_is_dark_theme &&
		ssd->cached_hover == ssd->hover &&
		strncmp(ssd->cached_title, title, sizeof(ssd->cached_title) - 1) == 0 &&
		strncmp(ssd->cached_app_id, app_id, sizeof(ssd->cached_app_id) - 1) == 0;

	if (!cache_hit) {
		struct wlr_buffer *buf = arvit_render_titlebar_buffer(
			w, ARVIT_SSD_TITLEBAR_H, title, app_id,
			ssd->active, view->maximized, arvit_is_dark_theme, ssd->hover);
		if (buf) {
			if (!ssd->titlebar_buf) {
				ssd->titlebar_buf = wlr_scene_buffer_create(ssd->tree, buf);
				if (ssd->titlebar_buf) {
					wlr_scene_node_set_position(&ssd->titlebar_buf->node, 0, 0);
				}
			} else {
				wlr_scene_buffer_set_buffer(ssd->titlebar_buf, buf);
			}
			wlr_buffer_drop(buf);

			snprintf(ssd->cached_title, sizeof(ssd->cached_title), "%s", title);
			snprintf(ssd->cached_app_id, sizeof(ssd->cached_app_id), "%s", app_id);
			ssd->cached_width = w;
			ssd->cached_active = ssd->active;
			ssd->cached_maximized = view->maximized;
			ssd->cached_dark = arvit_is_dark_theme;
			ssd->cached_hover = ssd->hover;
		}
	}

	if (view->content_tree) {
		wlr_scene_node_set_position(&view->content_tree->node, 0, ARVIT_SSD_TITLEBAR_H);
	}
}

void view_ssd_update_colors(struct arvit_view *view, bool active) {
	if (!view || !view->ssd.enabled) {
		return;
	}
	view->ssd.active = active;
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
			view_ssd_update(view);
		}
		return false;
	}

	int w = view->ssd.width;
	double close_x1 = (double)(w - SSD_BTN_RIGHT - SSD_BTN_SIZE);
	double close_x2 = (double)(w - SSD_BTN_RIGHT);
	double max_x1   = close_x1 - (double)(SSD_BTN_GAP + SSD_BTN_SIZE);
	double max_x2   = close_x1 - (double)SSD_BTN_GAP;
	double min_x1   = max_x1 - (double)(SSD_BTN_GAP + SSD_BTN_SIZE);
	double min_x2   = max_x1 - (double)SSD_BTN_GAP;

	enum arvit_ssd_hover h = ARVIT_SSD_HOVER_TITLE;
	if (rel_x >= close_x1 && rel_x < close_x2) {
		h = ARVIT_SSD_HOVER_CLOSE;
	} else if (rel_x >= max_x1 && rel_x < max_x2) {
		h = ARVIT_SSD_HOVER_MAX;
	} else if (rel_x >= min_x1 && rel_x < min_x2) {
		h = ARVIT_SSD_HOVER_MIN;
	}

	if (view->ssd.hover != h) {
		view->ssd.hover = h;
		view_ssd_update(view);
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
	double close_x1 = (double)(w - SSD_BTN_RIGHT - SSD_BTN_SIZE);
	double close_x2 = (double)(w - SSD_BTN_RIGHT);
	double max_x1   = close_x1 - (double)(SSD_BTN_GAP + SSD_BTN_SIZE);
	double max_x2   = close_x1 - (double)SSD_BTN_GAP;
	double min_x1   = max_x1 - (double)(SSD_BTN_GAP + SSD_BTN_SIZE);
	double min_x2   = max_x1 - (double)SSD_BTN_GAP;

	if (rel_x >= close_x1 && rel_x < close_x2) {
		wlr_log(WLR_INFO, "Arvit SSD: Close clicked for view %p", (void *)view);
		if (view->xdg_toplevel) {
			wlr_xdg_toplevel_send_close(view->xdg_toplevel);
		}
		return true;
	}
	if (rel_x >= max_x1 && rel_x < max_x2) {
		wlr_log(WLR_INFO, "Arvit SSD: Maximize clicked for view %p", (void *)view);
		view_toggle_maximized(view);
		return true;
	}
	if (rel_x >= min_x1 && rel_x < min_x2) {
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
	if (view->content_tree) {
		wlr_scene_node_set_position(&view->content_tree->node, 0, 0);
	}
}

/* ------------------------------------------------------------------ */
/* XDG toplevel decoration protocol handlers                          */
/* ------------------------------------------------------------------ */

static struct arvit_view *find_view_for_toplevel(struct arvit_server *server,
		struct wlr_xdg_toplevel *toplevel) {
	if (!server || !toplevel) return NULL;
	struct arvit_view *v;
	wl_list_for_each(v, &server->views, link) {
		if (v->type == ARVIT_VIEW_XDG && v->xdg_toplevel == toplevel) {
			return v;
		}
	}
	return NULL;
}

static void apply_decoration_mode(struct arvit_server *server,
		struct wlr_xdg_toplevel_decoration_v1 *deco) {
	if (!deco) return;
	struct arvit_view *view = find_view_for_toplevel(server, deco->toplevel);
	if (deco->requested_mode == WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE) {
		wlr_xdg_toplevel_decoration_v1_set_mode(deco,
			WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_CLIENT_SIDE);
		if (view) {
			view->client_prefers_csd = true;
			if (view->ssd.enabled) {
				view_ssd_destroy(view);
			} else if (view->content_tree) {
				wlr_scene_node_set_position(&view->content_tree->node, 0, 0);
			}
		}
	} else {
		wlr_xdg_toplevel_decoration_v1_set_mode(deco,
			WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE);
		if (view) {
			view->client_prefers_csd = false;
			if (view->mapped && view_wants_ssd(view) && !view->ssd.enabled) {
				view_ssd_init(view);
			}
		}
	}
}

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
	struct arvit_decoration *handler =
		wl_container_of(listener, handler, request_mode);
	struct wlr_xdg_toplevel_decoration_v1 *deco = data ? data : handler->xdg_deco;
	apply_decoration_mode(handler->server, deco);
}

void server_new_toplevel_decoration(struct wl_listener *listener,
		void *data) {
	struct arvit_server *server =
		wl_container_of(listener, server, new_toplevel_decoration);
	struct wlr_xdg_toplevel_decoration_v1 *deco = data;

	apply_decoration_mode(server, deco);

	struct arvit_decoration *handler = calloc(1, sizeof(*handler));
	if (!handler) {
		return;
	}
	handler->server = server;
	handler->xdg_deco = deco;
	handler->destroy.notify = decoration_handle_destroy;
	wl_signal_add(&deco->events.destroy, &handler->destroy);
	handler->request_mode.notify = decoration_handle_request_mode;
	wl_signal_add(&deco->events.request_mode, &handler->request_mode);
}
