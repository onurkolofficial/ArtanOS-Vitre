/*
 * thumb.c — dock window previews for toplevel (out-of-process) windows.
 *
 * The shell cannot screenshot another client's Wayland window: there is no
 * such protocol. So the compositor does it. This module grabs a view's own
 * buffer, scales it down and encodes it as a PNG, which the shell fetches
 * over the control socket with THUMB:<view>.
 *
 * Two deliberate limitations, both consequences of the wlroots 0.18 public
 * API (which has no offscreen scene rendering — wlr_render_texture and
 * wlr_texture_create were removed):
 *
 *   * The image is the window's own pixels, not a composite of the scene.
 *     Drop shadows and the wallpaper behind translucent windows are absent,
 *     and translucent areas stay transparent in the PNG.
 *   * Capture fails when the client has not attached a buffer yet, or when
 *     the buffer format cannot be read back. Callers must treat that as
 *     "no thumbnail" rather than as an error.
 */
#include "arvit.h"
#include <stdlib.h>
#include <string.h>
#if defined(__has_include)
#if __has_include(<drm_fourcc.h>)
#include <drm_fourcc.h>
#elif __has_include(<libdrm/drm_fourcc.h>)
#include <libdrm/drm_fourcc.h>
#endif
#endif

#ifndef DRM_FORMAT_ARGB8888
#define DRM_FORMAT_ARGB8888 0x34325241
#endif
#ifndef DRM_FORMAT_XRGB8888
#define DRM_FORMAT_XRGB8888 0x34325258
#endif
#ifndef DRM_FORMAT_ABGR8888
#define DRM_FORMAT_ABGR8888 0x34324241
#endif
#ifndef DRM_FORMAT_XBGR8888
#define DRM_FORMAT_XBGR8888 0x34324258
#endif

/* ------------------------------------------------------------------ */
/* PNG encoding                                                        */
/* ------------------------------------------------------------------ */

static uint32_t crc_table[256];
static bool crc_table_ready;

static void crc_init(void) {
	for (uint32_t n = 0; n < 256; n++) {
		uint32_t c = n;
		for (int k = 0; k < 8; k++) {
			c = (c & 1) ? (0xedb88320u ^ (c >> 1)) : (c >> 1);
		}
		crc_table[n] = c;
	}
	crc_table_ready = true;
}

static uint32_t crc32_of(const uint8_t *data, size_t len, uint32_t crc) {
	if (!crc_table_ready) {
		crc_init();
	}
	for (size_t i = 0; i < len; i++) {
		crc = crc_table[(crc ^ data[i]) & 0xff] ^ (crc >> 8);
	}
	return crc;
}

static uint32_t adler32_of(const uint8_t *data, size_t len) {
	uint32_t a = 1, b = 0;
	for (size_t i = 0; i < len; i++) {
		a = (a + data[i]) % 65521;
		b = (b + a) % 65521;
	}
	return (b << 16) | a;
}

/* Growable byte buffer used to assemble the PNG. */
struct buf {
	uint8_t *data;
	size_t len;
	size_t cap;
	bool oom;
};

static void buf_free(struct buf *b) {
	free(b->data);
	b->data = NULL;
	b->len = b->cap = 0;
}

static void buf_reserve(struct buf *b, size_t extra) {
	if (b->oom) {
		return;
	}
	if (b->len + extra <= b->cap) {
		return;
	}
	size_t cap = b->cap ? b->cap : 1024;
	while (cap < b->len + extra) {
		cap *= 2;
	}
	uint8_t *p = realloc(b->data, cap);
	if (p == NULL) {
		free(b->data);
		b->data = NULL;
		b->len = b->cap = 0;
		b->oom = true;
		return;
	}
	b->data = p;
	b->cap = cap;
}

static void buf_put(struct buf *b, const void *src, size_t len) {
	buf_reserve(b, len);
	if (b->oom) {
		return;
	}
	memcpy(b->data + b->len, src, len);
	b->len += len;
}

static void buf_u8(struct buf *b, uint8_t v) {
	buf_put(b, &v, 1);
}

static void buf_be32(struct buf *b, uint32_t v) {
	uint8_t t[4] = {
		(uint8_t)(v >> 24), (uint8_t)(v >> 16),
		(uint8_t)(v >> 8), (uint8_t)v,
	};
	buf_put(b, t, 4);
}

static void buf_chunk(struct buf *b, const char *type,
		const uint8_t *data, size_t len) {
	buf_be32(b, (uint32_t)len);
	size_t crc_start = b->len;
	buf_put(b, type, 4);
	buf_put(b, data, len);
	uint32_t crc = crc32_of(b->data + crc_start, len + 4, 0xffffffffu);
	buf_be32(b, crc ^ 0xffffffffu);
}

/*
 * zlib stream built from stored (uncompressed) deflate blocks. This trades
 * file size for not having to link zlib: a 168x104 thumbnail is ~70 kB raw,
 * which is still trivial to move over a unix socket.
 */
static void buf_zlib_stored(struct buf *b, const uint8_t *raw, size_t len) {
	buf_u8(b, 0x78); /* CMF: deflate, 32 kB window */
	buf_u8(b, 0x01); /* FLG: no dict, fastest */
	size_t off = 0;
	if (len == 0) {
		buf_u8(b, 0x01);
		buf_u8(b, 0x00); buf_u8(b, 0x00);
		buf_u8(b, 0xff); buf_u8(b, 0xff);
	} else {
		while (off < len) {
			size_t chunk = len - off;
			if (chunk > 65535) {
				chunk = 65535;
			}
			uint8_t final = (off + chunk >= len) ? 1 : 0;
			buf_u8(b, final); /* BFINAL, BTYPE=00 (stored) */
			buf_u8(b, (uint8_t)(chunk & 0xff));
			buf_u8(b, (uint8_t)(chunk >> 8));
			buf_u8(b, (uint8_t)(~chunk & 0xff));
			buf_u8(b, (uint8_t)((~chunk >> 8) & 0xff));
			buf_put(b, raw + off, chunk);
			off += chunk;
		}
	}
	buf_be32(b, adler32_of(raw, len));
}

/*
 * Encodes 8-bit RGBA pixels as a PNG. Takes ownership of nothing; returns a
 * malloc'd buffer the caller frees, or NULL on OOM.
 */
uint8_t *thumb_encode_png_rgba(const uint8_t *rgba, uint32_t w, uint32_t h,
		size_t *out_len) {
	if (rgba == NULL || w == 0 || h == 0 || out_len == NULL) {
		return NULL;
	}
	struct buf b = {0};
	static const uint8_t sig[8] = {
		0x89, 'P', 'N', 'G', 0x0d, 0x0a, 0x1a, 0x0a,
	};
	buf_put(&b, sig, sizeof(sig));

	uint8_t ihdr[13];
	ihdr[0] = (uint8_t)(w >> 24); ihdr[1] = (uint8_t)(w >> 16);
	ihdr[2] = (uint8_t)(w >> 8);  ihdr[3] = (uint8_t)w;
	ihdr[4] = (uint8_t)(h >> 24); ihdr[5] = (uint8_t)(h >> 16);
	ihdr[6] = (uint8_t)(h >> 8);  ihdr[7] = (uint8_t)h;
	ihdr[8] = 8;   /* bit depth */
	ihdr[9] = 6;   /* colour type: truecolour with alpha */
	ihdr[10] = 0;  /* deflate */
	ihdr[11] = 0;  /* adaptive filtering */
	ihdr[12] = 0;  /* no interlace */
	buf_chunk(&b, "IHDR", ihdr, sizeof(ihdr));

	/* Raw stream: one filter byte (0 = None) per scanline. */
	const size_t stride = (size_t)w * 4;
	uint8_t *raw = malloc((stride + 1) * h);
	if (raw == NULL) {
		buf_free(&b);
		return NULL;
	}
	for (uint32_t y = 0; y < h; y++) {
		raw[(stride + 1) * y] = 0;
		memcpy(raw + (stride + 1) * y + 1, rgba + stride * y, stride);
	}
	struct buf idat = {0};
	buf_zlib_stored(&idat, raw, (stride + 1) * h);
	free(raw);
	if (idat.oom) {
		buf_free(&idat);
		buf_free(&b);
		return NULL;
	}
	buf_chunk(&b, "IDAT", idat.data, idat.len);
	buf_free(&idat);
	buf_chunk(&b, "IEND", NULL, 0);

	if (b.oom) {
		buf_free(&b);
		return NULL;
	}
	*out_len = b.len;
	return b.data;
}

/* ------------------------------------------------------------------ */
/* Capture                                                             */
/* ------------------------------------------------------------------ */

/*
 * Converts one read-back pixel to RGBA. Handles the four 32-bit formats a
 * Wayland client realistically produces on a little-endian host.
 */
static void pixel_to_rgba(uint32_t px, uint32_t format, uint8_t *out) {
	switch (format) {
	case DRM_FORMAT_ARGB8888:
	case DRM_FORMAT_XRGB8888:
	case WL_SHM_FORMAT_ARGB8888:
	case WL_SHM_FORMAT_XRGB8888:
		out[0] = (uint8_t)(px >> 16);
		out[1] = (uint8_t)(px >> 8);
		out[2] = (uint8_t)px;
		out[3] = (format == DRM_FORMAT_ARGB8888 || format == WL_SHM_FORMAT_ARGB8888) ?
			(uint8_t)(px >> 24) : 0xff;
		return;
	case DRM_FORMAT_ABGR8888:
	case DRM_FORMAT_XBGR8888:
		out[0] = (uint8_t)(px & 0xff);
		out[1] = (uint8_t)((px >> 8) & 0xff);
		out[2] = (uint8_t)((px >> 16) & 0xff);
		out[3] = (format == DRM_FORMAT_ABGR8888) ?
			(uint8_t)(px >> 24) : 0xff;
		return;
	default:
		out[0] = out[1] = out[2] = 0;
		out[3] = 0;
		return;
	}
}

/*
 * Box-filters `src` (sw x sh RGBA) down to exactly dw x dh RGBA.
 *
 * Sampled, not exhaustive: the destination is at most a couple of hundred
 * pixels across, while the source is a full desktop-sized window. Reading
 * every source pixel of every destination box is O(sw*sh) work for a 168x104
 * thumbnail — a few hundred milliseconds per window on a software renderer,
 * which is long enough to freeze the whole session while the compositor sits
 * in the control handler. At most 4x4 samples per destination box is
 * indistinguishable at this size and turns the capture into a fixed few
 * hundred microseconds.
 */
static uint8_t *downscale_rgba(const uint8_t *src, uint32_t sw, uint32_t sh,
		uint32_t dw, uint32_t dh) {
	uint8_t *dst = malloc((size_t)dw * dh * 4);
	if (dst == NULL) {
		return NULL;
	}
	for (uint32_t y = 0; y < dh; y++) {
		uint32_t y0 = (uint32_t)((uint64_t)y * sh / dh);
		uint32_t y1 = (uint32_t)((uint64_t)(y + 1) * sh / dh);
		if (y1 <= y0) {
			y1 = y0 + 1;
		}
		for (uint32_t x = 0; x < dw; x++) {
			uint32_t x0 = (uint32_t)((uint64_t)x * sw / dw);
			uint32_t x1 = (uint32_t)((uint64_t)(x + 1) * sw / dw);
			if (x1 <= x0) {
				x1 = x0 + 1;
			}
			uint32_t step_x = (x1 - x0) / 4;
			uint32_t step_y = (y1 - y0) / 4;
			if (step_x == 0) {
				step_x = 1;
			}
			if (step_y == 0) {
				step_y = 1;
			}
			uint64_t acc[4] = {0, 0, 0, 0};
			uint64_t n = 0;
			for (uint32_t sy = y0; sy < y1; sy += step_y) {
				for (uint32_t sx = x0; sx < x1; sx += step_x) {
					const uint8_t *p = src +
						((size_t)sy * sw + sx) * 4;
					acc[0] += p[0];
					acc[1] += p[1];
					acc[2] += p[2];
					acc[3] += p[3];
					n++;
				}
			}
			uint8_t *o = dst + ((size_t)y * dw + x) * 4;
			if (n == 0) {
				o[0] = o[1] = o[2] = o[3] = 0;
				continue;
			}
			o[0] = (uint8_t)(acc[0] / n);
			o[1] = (uint8_t)(acc[1] / n);
			o[2] = (uint8_t)(acc[2] / n);
			o[3] = (uint8_t)(acc[3] / n);
		}
	}
	return dst;
}

uint8_t *thumb_capture(struct arvit_server *server, struct arvit_view *view,
		uint32_t tw, uint32_t th, size_t *out_len) {
	if (server == NULL || view == NULL || out_len == NULL ||
			tw == 0 || th == 0) {
		return NULL;
	}
	struct wlr_surface *surface = view_surface(view);
	if (surface == NULL) {
		return NULL;
	}

	struct wlr_texture *tex = wlr_surface_get_texture(surface);
	if (tex == NULL) {
		/* The client has not attached a buffer yet. */
		wlr_log(WLR_DEBUG, "thumb: view %p has no buffer yet",
			(void *)view);
		return NULL;
	}

	uint32_t sw = tex->width, sh = tex->height;
	uint32_t format = wlr_texture_preferred_read_format(tex);
	uint8_t *raw = NULL;
	uint8_t *png = NULL;
	uint8_t *scaled = NULL;

	/* A read-back needs two full-size RGBA buffers. Beyond this the cost is
	 * not worth a dock preview, and refusing keeps a huge (or malformed)
	 * buffer from turning a hover into an allocation the compositor cannot
	 * satisfy. */
	const uint64_t max_pixels = (uint64_t)4096 * 4096;
	if ((uint64_t)sw * (uint64_t)sh > max_pixels) {
		wlr_log(WLR_DEBUG, "thumb: view %p is too large to read back "
			"(%ux%u)", (void *)view, sw, sh);
		return NULL;
	}

	if (sw > 0 && sh > 0 &&
			(format == DRM_FORMAT_ARGB8888 ||
			 format == DRM_FORMAT_XRGB8888 ||
			 format == DRM_FORMAT_ABGR8888 ||
			 format == DRM_FORMAT_XBGR8888 ||
			 format == WL_SHM_FORMAT_ARGB8888 ||
			 format == WL_SHM_FORMAT_XRGB8888 ||
			 format == WL_SHM_FORMAT_ABGR8888 ||
			 format == WL_SHM_FORMAT_XBGR8888)) {
		uint32_t stride = sw * 4;
		raw = malloc((size_t)stride * sh);
		if (raw != NULL) {
			struct wlr_texture_read_pixels_options opts = {0};
			opts.data = raw;
			opts.format = format;
			opts.stride = stride;
			if (!wlr_texture_read_pixels(tex, &opts)) {
				wlr_log(WLR_DEBUG, "thumb: read-back of view %p "
					"failed (renderer may not support it for this "
					"buffer)", (void *)view);
				free(raw);
				raw = NULL;
			}
		}
	} else {
		wlr_log(WLR_DEBUG, "thumb: view %p has no readable buffer "
			"(%ux%u fmt %s)", (void *)view, sw, sh,
			format == 0 ? "none" : "unsupported");
	}

	if (raw == NULL) {
		return NULL;
	}

	/* Normalise to RGBA before scaling so there is one conversion path. */
	uint8_t *rgba = malloc((size_t)sw * sh * 4);
	if (rgba == NULL) {
		free(raw);
		return NULL;
	}
	for (uint32_t i = 0; i < sw * sh; i++) {
		uint32_t px;
		memcpy(&px, raw + (size_t)i * 4, 4);
		pixel_to_rgba(px, format, rgba + (size_t)i * 4);
	}
	free(raw);

	/* Never upscale: a window smaller than the card keeps its real size and
	 * the dock scales it down, so previews stay sharp. */
	uint32_t dw = tw, dh = th;
	if (sw < tw || sh < th) {
		dw = sw;
		dh = sh;
	}
	scaled = downscale_rgba(rgba, sw, sh, dw, dh);
	free(rgba);
	if (scaled == NULL) {
		return NULL;
	}

	png = thumb_encode_png_rgba(scaled, dw, dh, out_len);
	free(scaled);
	return png;
}
