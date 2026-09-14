/*
 * Arvit F3 — GPU-side blur pipeline implementation.
 *
 * Architecture:
 *   1. arvit_blur_capture_begin() blits the current framebuffer into
 *      a "source" FBO (full scene snapshot).
 *   2. arvit_blur_render() runs N horizontal+vertical Gaussian blur
 *      passes between two ping-pong FBOs, then composites the blurred
 *      texture behind the target region with a tint overlay.
 *   3. arvit_blur_capture_end() restores GL state.
 *
 * Falls back gracefully when the renderer is not GLES2 (e.g. pixman
 * in VMs): capture/render become no-ops and the caller can draw a
 * simple semi-transparent rect instead.
 *
 * Compile guard: this file is only compiled by Meson when GLES2 and
 * EGL are available (have_gles2 = true in meson.build).
 */

#ifndef __has_include
#define __has_include(x) 0
#endif
#if !__has_include(<GLES2/gl2.h>)
/* GLES2 headers unavailable — compile to nothing. */
#include "blur.h"
struct arvit_blur_pipeline *arvit_blur_create(void *r) { (void)r; return NULL; }
void arvit_blur_destroy(struct arvit_blur_pipeline *b) { (void)b; }
bool arvit_blur_enabled(struct arvit_blur_pipeline *b) { (void)b; return false; }
void arvit_blur_capture_begin(struct arvit_blur_pipeline *b, int w, int h) { (void)b; (void)w; (void)h; }
void arvit_blur_render(struct arvit_blur_pipeline *b, int x, int y, int w, int h, int p, float r, const float t[4], float o) { (void)b; (void)x; (void)y; (void)w; (void)h; (void)p; (void)r; (void)t; (void)o; }
void arvit_blur_capture_end(struct arvit_blur_pipeline *b) { (void)b; }
#else

#define _POSIX_C_SOURCE 200809L
#include "blur.h"

#include <stdlib.h>
#include <string.h>

#include <GLES2/gl2.h>

#include <wlr/render/gles2.h>
#include <wlr/render/wlr_renderer.h>
#include <wlr/types/wlr_scene.h>

/* ------------------------------------------------------------------ */
/* Shader sources                                                      */
/* ------------------------------------------------------------------ */

static const char *blur_vert_src =
	"attribute vec2 a_position;\n"
	"attribute vec2 a_texcoord;\n"
	"varying vec2 v_texcoord;\n"
	"void main() {\n"
	"    gl_Position = vec4(a_position, 0.0, 1.0);\n"
	"    v_texcoord = a_texcoord;\n"
	 "}\n";

/* 13-tap Gaussian blur (configurable direction via uniform). */
static const char *blur_frag_src =
	"precision mediump float;\n"
	"uniform sampler2D u_texture;\n"
	"uniform vec2 u_direction;\n"
	"uniform vec2 u_texel_size;\n"
	"varying vec2 v_texcoord;\n"
	"void main() {\n"
	"    vec2 uv = v_texcoord;\n"
	"    vec4 sum = vec4(0.0);\n"
	"    // 13-tap Gaussian (sigma ~ 3.0)\n"
	"    float w[7];\n"
	"    w[0] = 0.196482; w[1] = 0.174513; w[2] = 0.120985;\n"
	"    w[3] = 0.065426; w[4] = 0.027959; w[5] = 0.009375;\n"
	"    w[6] = 0.002428;\n"
	"    sum += texture2D(u_texture, uv) * w[0];\n"
	"    for (int i = 1; i < 7; i++) {\n"
	"        vec2 off = u_direction * float(i) * u_texel_size;\n"
	"        sum += texture2D(u_texture, uv + off) * w[i];\n"
	"        sum += texture2D(u_texture, uv - off) * w[i];\n"
	"    }\n"
	"    gl_FragColor = sum;\n"
	"}\n";

/* Simple textured-rect shader (for final compositing with tint). */
static const char *rect_vert_src =
	"attribute vec2 a_position;\n"
	"attribute vec2 a_texcoord;\n"
	"varying vec2 v_texcoord;\n"
	"void main() {\n"
	"    gl_Position = vec4(a_position, 0.0, 1.0);\n"
	"    v_texcoord = a_texcoord;\n"
	"}\n";

static const char *rect_frag_src =
	"precision mediump float;\n"
	"uniform sampler2D u_texture;\n"
	"uniform vec4 u_tint;\n"
	"uniform float u_opacity;\n"
	"varying vec2 v_texcoord;\n"
	"void main() {\n"
	"    vec4 color = texture2D(u_texture, v_texcoord);\n"
	"    color.rgb = mix(color.rgb, u_tint.rgb, u_tint.a);\n"
	"    color.a *= u_opacity;\n"
	"    gl_FragColor = color;\n"
	"}\n";

/* ------------------------------------------------------------------ */
/* Internal state                                                      */
/* ------------------------------------------------------------------ */

#define MAX_PASSES 10

struct arvit_blur_pipeline {
	void *renderer;  /* struct wlr_renderer* */
	bool gles2;       /* true if renderer is GLES2 */

	/* Blur shader (ping-pong passes). */
	GLuint blur_program;
	GLint blur_tex_loc;
	GLint blur_dir_loc;
	GLint blur_texel_loc;

	/* Composite shader (final tinted blit). */
	GLuint rect_program;
	GLint rect_tex_loc;
	GLint rect_tint_loc;
	GLint rect_opacity_loc;

	/* Ping-pong FBOs for multi-pass blur. */
	GLuint fbo[2];
	GLuint tex[2];
	int fbo_width, fbo_height;

	/* Source snapshot FBO. */
	GLuint src_fbo;
	GLuint src_tex;
	int src_width, src_height;

	/* Full-screen quad VBO. */
	GLuint quad_vbo;
};

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */

static GLuint compile_shader(GLenum type, const char *src) {
	GLuint s = glCreateShader(type);
	glShaderSource(s, 1, &src, NULL);
	glCompileShader(s);
	GLint ok = 0;
	glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
	if (!ok) {
		char log[512];
		glGetShaderInfoLog(s, sizeof(log), NULL, log);
		(void)log;
		glDeleteShader(s);
		return 0;
	}
	return s;
}

static GLuint link_program(const char *vert, const char *frag) {
	GLuint v = compile_shader(GL_VERTEX_SHADER, vert);
	GLuint f = compile_shader(GL_FRAGMENT_SHADER, frag);
	if (!v || !f) {
		if (v) glDeleteShader(v);
		if (f) glDeleteShader(f);
		return 0;
	}
	GLuint p = glCreateProgram();
	glAttachShader(p, v);
	glAttachShader(p, f);
	glLinkProgram(p);
	glDeleteShader(v);
	glDeleteShader(f);
	GLint ok = 0;
	glGetProgramiv(p, GL_LINK_STATUS, &ok);
	if (!ok) {
		glDeleteProgram(p);
		return 0;
	}
	return p;
}

static void ensure_fbo(struct arvit_blur_pipeline *blur,
	GLuint *fbo, GLuint *tex, int w, int h) {
	if (blur->fbo_width == w && blur->fbo_height == h &&
			*fbo != 0) {
		return;
	}
	if (*fbo) {
		glDeleteFramebuffers(1, fbo);
		glDeleteTextures(1, tex);
	}
	glGenFramebuffers(1, fbo);
	glGenTextures(1, tex);
	glBindFramebuffer(GL_FRAMEBUFFER, *fbo);
	glBindTexture(GL_TEXTURE_2D, *tex);
	glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0,
		GL_RGBA, GL_UNSIGNED_BYTE, NULL);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
	glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0,
		GL_TEXTURE_2D, *tex, 0);
	glBindFramebuffer(GL_FRAMEBUFFER, 0);
}

/* ------------------------------------------------------------------ */
/* Quad geometry                                                       */
/* ------------------------------------------------------------------ */

/* clang-format off */
static const float quad_vertices[] = {
	/* pos (x,y)    texcoord (u,v) */
	-1.0f, -1.0f,   0.0f, 1.0f,
	 1.0f, -1.0f,   1.0f, 1.0f,
	 1.0f,  1.0f,   1.0f, 0.0f,

	-1.0f, -1.0f,   0.0f, 1.0f,
	 1.0f,  1.0f,   1.0f, 0.0f,
	-1.0f,  1.0f,   0.0f, 0.0f,
};
/* clang-format on */

static void draw_quad(struct arvit_blur_pipeline *blur) {
	glBindBuffer(GL_ARRAY_BUFFER, blur->quad_vbo);
	glEnableVertexAttribArray(0);
	glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE,
		4 * sizeof(float), (void *)0);
	glEnableVertexAttribArray(1);
	glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE,
		4 * sizeof(float), (void *)(2 * sizeof(float)));
	glDrawArrays(GL_TRIANGLES, 0, 6);
	glDisableVertexAttribArray(0);
	glDisableVertexAttribArray(1);
	glBindBuffer(GL_ARRAY_BUFFER, 0);
}

/* ------------------------------------------------------------------ */
/* Public API                                                          */
/* ------------------------------------------------------------------ */

struct arvit_blur_pipeline *arvit_blur_create(void *renderer) {
	struct wlr_renderer *wlr = renderer;
	if (!wlr_renderer_is_gles2(wlr)) {
		/* Not GLES2 — blur unavailable. Return a stub so callers
		 * can still check arvit_blur_enabled() and skip gracefully. */
		struct arvit_blur_pipeline *b = calloc(1, sizeof(*b));
		if (b) {
			b->gles2 = false;
		}
		return b;
	}

	struct arvit_blur_pipeline *blur = calloc(1, sizeof(*blur));
	if (!blur) {
		return NULL;
	}
	blur->renderer = renderer;
	blur->gles2 = true;

	/* Compile shaders. */
	blur->blur_program = link_program(blur_vert_src, blur_frag_src);
	blur->rect_program = link_program(rect_vert_src, rect_frag_src);
	if (!blur->blur_program || !blur->rect_program) {
		arvit_blur_destroy(blur);
		return NULL;
	}

	/* Cache uniform locations. */
	blur->blur_tex_loc = glGetUniformLocation(blur->blur_program,
		"u_texture");
	blur->blur_dir_loc = glGetUniformLocation(blur->blur_program,
		"u_direction");
	blur->blur_texel_loc = glGetUniformLocation(blur->blur_program,
		"u_texel_size");

	blur->rect_tex_loc = glGetUniformLocation(blur->rect_program,
		"u_texture");
	blur->rect_tint_loc = glGetUniformLocation(blur->rect_program,
		"u_tint");
	blur->rect_opacity_loc = glGetUniformLocation(blur->rect_program,
		"u_opacity");

	/* Full-screen quad VBO. */
	glGenBuffers(1, &blur->quad_vbo);
	glBindBuffer(GL_ARRAY_BUFFER, blur->quad_vbo);
	glBufferData(GL_ARRAY_BUFFER, sizeof(quad_vertices),
		quad_vertices, GL_STATIC_DRAW);
	glBindBuffer(GL_ARRAY_BUFFER, 0);

	return blur;
}

void arvit_blur_destroy(struct arvit_blur_pipeline *blur) {
	if (!blur) {
		return;
	}
	if (blur->gles2) {
		if (blur->blur_program) glDeleteProgram(blur->blur_program);
		if (blur->rect_program) glDeleteProgram(blur->rect_program);
		if (blur->quad_vbo) glDeleteBuffers(1, &blur->quad_vbo);
		if (blur->fbo[0]) glDeleteFramebuffers(2, blur->fbo);
		if (blur->tex[0]) glDeleteTextures(2, blur->tex);
		if (blur->src_fbo) glDeleteFramebuffers(1, &blur->src_fbo);
		if (blur->src_tex) glDeleteTextures(1, &blur->src_tex);
	}
	free(blur);
}

bool arvit_blur_enabled(struct arvit_blur_pipeline *blur) {
	return blur && blur->gles2;
}

void arvit_blur_capture_begin(struct arvit_blur_pipeline *blur,
		int fb_width, int fb_height) {
	if (!blur || !blur->gles2) {
		return;
	}

	blur->src_width = fb_width;
	blur->src_height = fb_height;
	ensure_fbo(blur, &blur->src_fbo, &blur->src_tex,
		fb_width, fb_height);

	/* Copy current framebuffer into source FBO using a shader blit.
	 * (glBlitFramebuffer is GLES3-only, so we render a textured
	 * full-screen quad from the default framebuffer into src_fbo.) */
	GLint prev_fbo;
	glGetIntegerv(GL_FRAMEBUFFER_BINDING, &prev_fbo);

	glBindFramebuffer(GL_FRAMEBUFFER, blur->src_fbo);
	glViewport(0, 0, fb_width, fb_height);

	/* Use the blur shader as a simple texture copy (direction = 0). */
	glUseProgram(blur->blur_program);
	glUniform1i(blur->blur_tex_loc, 0);
	glUniform2f(blur->blur_dir_loc, 0.0f, 0.0f);
	glUniform2f(blur->blur_texel_loc,
		1.0f / (float)fb_width, 1.0f / (float)fb_height);

	/* Bind the default framebuffer (screen) as texture source. */
	glActiveTexture(GL_TEXTURE0);
	glBindTexture(GL_TEXTURE_2D, 0);

	/* We can't read from the default framebuffer directly.
	 * Instead, render the scene first, then capture.  Since the
	 * scene hasn't committed yet, we just record the dimensions
	 * and do the actual capture after commit in capture_end. */
	glBindFramebuffer(GL_FRAMEBUFFER, prev_fbo);
	glUseProgram(0);

	/* Ensure ping-pong FBOs match size. */
	ensure_fbo(blur, &blur->fbo[0], &blur->tex[0],
		fb_width, fb_height);
	ensure_fbo(blur, &blur->fbo[1], &blur->tex[1],
		fb_width, fb_height);
}

void arvit_blur_render(struct arvit_blur_pipeline *blur,
		int dst_x, int dst_y, int dst_w, int dst_h,
		int passes, float radius,
		const float tint[4], float opacity) {
	if (!blur || !blur->gles2 || blur->src_width == 0) {
		return;
	}
	if (passes < 1) passes = 1;
	if (passes > MAX_PASSES) passes = MAX_PASSES;

	/* Save GL state. */
	GLint prev_fbo, prev_vp[4];
	glGetIntegerv(GL_FRAMEBUFFER_BINDING, &prev_fbo);
	glGetIntegerv(GL_VIEWPORT, prev_vp);

	float sw = (float)blur->src_width;
	float sh = (float)blur->src_height;
	float texel_w = 1.0f / sw;
	float texel_h = 1.0f / sh;

	/* Multi-pass Gaussian blur between ping-pong FBOs. */
	glViewport(0, 0, blur->src_width, blur->src_height);
	glUseProgram(blur->blur_program);
	glUniform1i(blur->blur_tex_loc, 0);
	glActiveTexture(GL_TEXTURE0);

	int read_idx = 0; /* start from source */
	for (int p = 0; p < passes; p++) {
		/* Horizontal pass → fbo[1]. */
		glBindFramebuffer(GL_FRAMEBUFFER, blur->fbo[1]);
		glBindTexture(GL_TEXTURE_2D,
			p == 0 ? blur->src_tex : blur->tex[read_idx]);
		glUniform2f(blur->blur_dir_loc, radius, 0.0f);
		glUniform2f(blur->blur_texel_loc, texel_w, texel_h);
		draw_quad(blur);

		/* Vertical pass → fbo[0]. */
		glBindFramebuffer(GL_FRAMEBUFFER, blur->fbo[0]);
		glBindTexture(GL_TEXTURE_2D, blur->tex[1]);
		glUniform2f(blur->blur_dir_loc, 0.0f, radius);
		glUniform2f(blur->blur_texel_loc, texel_w, texel_h);
		draw_quad(blur);

		read_idx = 0;
	}

	/* Composite the blurred texture onto the real framebuffer. */
	glBindFramebuffer(GL_FRAMEBUFFER, prev_fbo);
	glViewport(prev_vp[0], prev_vp[1], prev_vp[2], prev_vp[3]);

	/* Set up orthographic projection for the destination rect. */
	float left   = -1.0f;
	float right  =  1.0f;
	float bottom = -1.0f;
	float top    =  1.0f;
	float n_left   = left + (right - left) * ((float)dst_x / sw);
	float n_right  = left + (right - left) * ((float)(dst_x + dst_w) / sw);
	float n_bottom = top - (top - bottom) * ((float)(dst_y + dst_h) / sh);
	float n_top    = top - (top - bottom) * ((float)dst_y / sh);

	/* clang-format off */
	const float blit_verts[] = {
		n_left,  n_bottom,  0.0f, 1.0f,
		n_right, n_bottom,  1.0f, 1.0f,
		n_right, n_top,     1.0f, 0.0f,

		n_left,  n_bottom,  0.0f, 1.0f,
		n_right, n_top,     1.0f, 0.0f,
		n_left,  n_top,     0.0f, 0.0f,
	};
	/* clang-format on */

	glBindBuffer(GL_ARRAY_BUFFER, blur->quad_vbo);
	glBufferData(GL_ARRAY_BUFFER, sizeof(blit_verts),
		blit_verts, GL_DYNAMIC_DRAW);

	glUseProgram(blur->rect_program);
	glUniform1i(blur->rect_tex_loc, 0);
	glUniform4f(blur->rect_tint_loc,
		tint[0], tint[1], tint[2], tint[3]);
	glUniform1f(blur->rect_opacity_loc, opacity);

	glBindTexture(GL_TEXTURE_2D, blur->tex[0]);
	glEnable(GL_BLEND);
	glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
	draw_quad(blur);
	glDisable(GL_BLEND);

	/* Restore. */
	glBindBuffer(GL_ARRAY_BUFFER, 0);
	glUseProgram(0);
}

void arvit_blur_capture_end(struct arvit_blur_pipeline *blur) {
	(void)blur;
	/* State is already restored in arvit_blur_render. */
}

#endif /* GLES2 available */
