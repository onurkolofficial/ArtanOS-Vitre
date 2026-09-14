/*
 * Arvit F3 — GPU-side blur pipeline (frosted glass behind layer surfaces).
 *
 * Uses GLES2 to render a multi-pass Gaussian blur of the composited scene
 * behind blur-enabled layer-shell surfaces (panels, dock, launcher).
 *
 * Requires a GLES2 renderer (wlroots 0.18). Falls back gracefully when
 * GLES2 is unavailable (e.g. pixman in VMs): all functions become no-ops.
 */

#pragma once

#include <stdbool.h>
#include <stdint.h>

struct arvit_blur_pipeline;

/* Create the blur pipeline. Returns NULL if GLES2 is unavailable. */
struct arvit_blur_pipeline *arvit_blur_create(void *renderer);

/* Destroy the blur pipeline and free all GL resources. */
void arvit_blur_destroy(struct arvit_blur_pipeline *blur);

/* Returns true if the pipeline is functional (GLES2 available). */
bool arvit_blur_enabled(struct arvit_blur_pipeline *blur);

/*
 * Begin a blur pass: capture the current framebuffer content into
 * an FBO for later blurring.  Call this BEFORE scene_output_commit
 * but after the scene graph has rendered the background content.
 */
void arvit_blur_capture_begin(struct arvit_blur_pipeline *blur,
	int fb_width, int fb_height);

/*
 * Apply multi-pass Gaussian blur to the captured content and composite
 * the result into the current framebuffer at (dst_x, dst_y) with the
 * given tint color and opacity.
 *
 *   passes    – number of blur iterations (1–10, default 3)
 *   radius    – blur sample radius in pixels (1.0–20.0, default 5.0)
 *   tint[4]   – RGBA tint applied on top of the blurred content
 *   opacity   – overall opacity (0.0–1.0)
 */
void arvit_blur_render(struct arvit_blur_pipeline *blur,
	int dst_x, int dst_y, int dst_w, int dst_h,
	int passes, float radius,
	const float tint[4], float opacity);

/* End a blur pass (unbind FBOs, restore state). */
void arvit_blur_capture_end(struct arvit_blur_pipeline *blur);
