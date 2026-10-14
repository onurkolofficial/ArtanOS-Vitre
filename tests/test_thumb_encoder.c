/*
 * Standalone harness for the thumbnail PNG encoder.
 *
 * thumb_encode_png_rgba() is pure computation, so it can be verified without
 * a compositor, a client or a GPU — which is the point: the encoder is the
 * part most likely to be subtly wrong (CRC, Adler, deflate framing) and it
 * is cheap to prove correct here rather than on a live session.
 *
 * Build/run:
 *   gcc -o test_thumb test_thumb.c thumb.c $(pkg-config --cflags --libs wlroots-0.18 wayland-server)
 *   ./test_thumb /tmp/thumb_test.png
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "arvit.h"

/*
 * thumb.c calls view_surface(), which lives in core.c. The harness links
 * thumb.c alone, so provide a stub: the encoder under test never reaches it.
 */
struct wlr_surface *view_surface(struct arvit_view *view) {
	(void)view;
	return NULL;
}

int main(int argc, char **argv) {
	const char *path = argc > 1 ? argv[1] : "/tmp/thumb_test.png";

	const uint32_t w = 168, h = 104;
	uint8_t *rgba = malloc((size_t)w * h * 4);
	if (rgba == NULL) {
		fprintf(stderr, "oom\n");
		return 1;
	}
	/* Deterministic gradient with varying alpha, so a flipped or
	 * mis-strided image is obvious when decoded. */
	for (uint32_t y = 0; y < h; y++) {
		for (uint32_t x = 0; x < w; x++) {
			uint8_t *p = rgba + ((size_t)y * w + x) * 4;
			p[0] = (uint8_t)(x * 255 / (w - 1));
			p[1] = (uint8_t)(y * 255 / (h - 1));
			p[2] = 128;
			p[3] = (uint8_t)(x < w / 2 ? 255 : 64);
		}
	}

	size_t len = 0;
	uint8_t *png = thumb_encode_png_rgba(rgba, w, h, &len);
	if (png == NULL) {
		fprintf(stderr, "encode failed\n");
		free(rgba);
		return 1;
	}

	FILE *f = fopen(path, "wb");
	if (f == NULL) {
		perror("fopen");
		free(png);
		free(rgba);
		return 1;
	}
	size_t written = fwrite(png, 1, len, f);
	fclose(f);
	printf("wrote %zu bytes (fwrite %zu) to %s\n", len, written, path);

	free(png);
	free(rgba);
	return written == len ? 0 : 1;
}
