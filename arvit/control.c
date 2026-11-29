/*
 * control.c â€” Runtime control interface for Arvit compositor.
 *
 * Provides a Unix domain socket at $XDG_RUNTIME_DIR/arvit.sock
 * that accepts single-line commands from the Vitre shell for
 * runtime cursor theme reload and other dynamic changes.
 *
 * Protocol (line-based, max 512 bytes):
 *   CURSOR:<theme>:<size>   â€” Reload cursor theme (e.g. CURSOR:vitre_dark:28)
 *   KEYMAP:<layout>[:variant]  â€” Set xkb keyboard layout via setxkbmap
 *                             (e.g. KEYMAP:tr, KEYMAP:kr:kr104)
 *   PING                    â€” Responds with PONG
 *   WORKSPACE:<n>           â€” Switch active workspace
 *   WORKSPACES              â€” Active workspace + per-workspace counts
 *   TAG:<id>:<workspace>    â€” Move a window to another workspace
 *   MINIMIZE:<id>           â Minimize a window
 *   RESTORE:<id>            â Restore a minimized window
 *   TOGGLE_MIN:<id>         â Toggle a window's minimized state
 *   WORKAREA:<x>,<y>,<w>,<h> â Usable area excluding panels/docks
 *   BIND:<token>:<id>      â Bind a launch token to a window
 *   BEGINMOVE:<token>      â Start an interactive window move
 *   POS:<token>            â Current window position (x,y)
 *   UNBIND:<token>         â Release a token
 *   MAXIMIZE:<id>           â Maximize to the work area
 *   RESTORE_SIZE:<id>       â Restore the pre-maximize geometry
 *   TOGGLE_MAX:<id>         â Toggle a window's maximized state
 *   VIEWSTATE               â€” Per-view workspace/visibility diagnostics
 *   THUMB:<view>:<w>x<h>    — PNG window preview, length-prefixed reply
 *   OVERLAY:<0|1>           -- Raise the shell's desktop surface above the
 *                             application views (1) or drop it back to the
 *                             bottom of the stack (0)
 */

#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#include "arvit.h"

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#include <wlr/util/log.h>

/* ------------------------------------------------------------------ */
/* Socket helpers                                                       */
/* ------------------------------------------------------------------ */

#define CTRL_BUF_SIZE 512
#define CTRL_SOCK_NAME "arvit.sock"

/* ------------------------------------------------------------------ */
/* Bounded formatting                                                   */
/* ------------------------------------------------------------------ */

/*
 * snprintf() returns the length it WOULD have written. When a buffer fills
 * up, accumulating that return value walks the offset past the end of the
 * buffer, so the next call writes out of bounds and the remaining-size
 * argument underflows to a huge value. Every multi-part reply in this file
 * therefore goes through ctrl_appendf(), which clamps and never advances
 * past the last usable byte.
 */
static size_t
ctrl_appendf(char *buf, size_t cap, size_t off, const char *fmt, ...)
{
	if (cap == 0) {
		return 0;
	}
	if (off >= cap - 1) {
		buf[cap - 1] = '\0';
		return cap - 1;
	}

	va_list ap;
	va_start(ap, fmt);
	int n = vsnprintf(buf + off, cap - off, fmt, ap);
	va_end(ap);

	if (n < 0) {
		return off;
	}
	if ((size_t)n >= cap - off) {
		return cap - 1;
	}
	return off + (size_t)n;
}

/* Best-effort reply write. A control client that hangs up mid-reply must
 * never take the compositor down with it, so failures are logged at debug
 * level and otherwise ignored (SIGPIPE is ignored in main()). */
static void
ctrl_write(int fd, const char *data, size_t len)
{
	while (len > 0) {
		ssize_t n = write(fd, data, len);
		if (n > 0) {
			data += n;
			len -= (size_t)n;
			continue;
		}
		if (n < 0 && (errno == EINTR)) {
			continue;
		}
		if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
			/* Peer is not draining. Replies are bounded (a few
			 * KiB) so this only happens for a stalled client;
			 * drop the remainder rather than stall the compositor. */
			wlr_log(WLR_DEBUG, "control: reply buffer full, "
				"dropping %zu bytes", len);
		} else if (n < 0) {
			wlr_log(WLR_DEBUG, "control: write failed: %s",
				strerror(errno));
		}
		return;
	}
}

/*
 * Like ctrl_write(), but for the multi-kilobyte THUMB frame.
 *
 * ctrl_write() deliberately drops whatever does not fit in the socket buffer
 * so a stalled client can never block the compositor. A thumbnail is ~70 kB,
 * which is exactly the size that overflows it, and a client reading in a
 * tight loop would then wait for bytes that were never sent. This variant
 * waits for room, but only for a bounded time: the client is reading, so the
 * wait is microscopic in practice, and a wedged client is abandoned instead
 * of taking the session down with it.
 */
static bool
ctrl_write_blocking(int fd, const char *data, size_t len, int timeout_ms)
{
	int waited = 0;
	while (len > 0) {
		ssize_t n = send(fd, data, len, MSG_NOSIGNAL);
		if (n > 0) {
			data += n;
			len -= (size_t)n;
			continue;
		}
		if (n < 0 && errno == EINTR) {
			continue;
		}
		if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
			if (waited >= timeout_ms) {
				wlr_log(WLR_DEBUG, "control: thumbnail reply "
					"abandoned, peer is not reading");
				return false;
			}
			struct pollfd pfd = {
				.fd = fd,
				.events = POLLOUT,
			};
			int slice = 20;
			int r = poll(&pfd, 1, slice);
			if (r > 0) {
				waited += slice;
			} else if (r < 0 && errno != EINTR) {
				return false;
			}
			continue;
		}
		if (n < 0) {
			wlr_log(WLR_DEBUG, "control: thumbnail write failed: %s",
				strerror(errno));
		}
		return false;
	}
	return true;
}

static int
create_listening_socket(const char *path){
	unlink(path);

	int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
	if (fd < 0) {
		wlr_log(WLR_ERROR, "control: socket() failed: %s",
			strerror(errno));
		return -1;
	}

	struct sockaddr_un addr;
	memset(&addr, 0, sizeof(addr));
	addr.sun_family = AF_UNIX;
	snprintf(addr.sun_path, sizeof(addr.sun_path), "%s", path);

	if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
		wlr_log(WLR_ERROR, "control: bind(%s) failed: %s",
			path, strerror(errno));
		close(fd);
		return -1;
	}

	if (listen(fd, 1) < 0) {
		wlr_log(WLR_ERROR, "control: listen() failed: %s",
			strerror(errno));
		close(fd);
		unlink(path);
		return -1;
	}

	wlr_log(WLR_INFO, "control: listening on %s", path);
	return fd;
}

/* ------------------------------------------------------------------ */
/* Cursor theme reload                                                  */
/* ------------------------------------------------------------------ */

/*
 * Reloads the cursor theme at runtime.
 * Finds the theme directory, destroys old xcursor_manager,
 * creates a new one, and re-applies the cursor to the pointer.
 *
 * Theme directory naming: {theme}_{size}/cursors/
 * Search order:
 *   1. /usr/share/icons/{theme}_{size}/cursors/
 *   2. ~/.local/share/icons/{theme}_{size}/cursors/
 */
static void
reload_cursor_theme(struct arvit_server *server,
	const char *theme, int size)
{
	char cand_full[256];
	snprintf(cand_full, sizeof(cand_full), "%s_%d",
		theme ? theme : "vitre_dark", size);

	const char *cands[8];
	int ncands = 0;
	cands[ncands++] = cand_full;
	if (theme) {
		cands[ncands++] = theme;
	}
	cands[ncands++] = "vitre_dark_24";
	cands[ncands++] = "vitre_dark";
	cands[ncands++] = "default";
	cands[ncands++] = "Adwaita";

	char theme_path[512];
	const char *search_dirs[4] = { NULL };
	int nsearch = 0;
	search_dirs[nsearch++] = "/usr/share/icons";

	char home_path[256];
	const char *home = getenv("HOME");
	if (home) {
		snprintf(home_path, sizeof(home_path),
			"%s/.local/share/icons", home);
		search_dirs[nsearch++] = home_path;
	}

	const char *env_cursor_dir = getenv("ARVIT_CURSOR_DIR");
	if (env_cursor_dir) {
		search_dirs[nsearch++] = env_cursor_dir;
	}

	const char *found_path = NULL;
	const char *found_dir = NULL;
	const char *found_theme = NULL;
	for (int c = 0; c < ncands && !found_path; c++) {
		for (int i = 0; i < nsearch && search_dirs[i]; i++) {
			snprintf(theme_path, sizeof(theme_path),
				"%s/%s/cursors", search_dirs[i], cands[c]);
			char check[600];
			snprintf(check, sizeof(check), "%s/left_ptr", theme_path);
			FILE *f = fopen(check, "r");
			if (!f) {
				snprintf(check, sizeof(check), "%s/default", theme_path);
				f = fopen(check, "r");
			}
			if (f) {
				fclose(f);
				found_path = theme_path;
				found_dir = search_dirs[i];
				found_theme = cands[c];
				break;
			}
		}
	}

	/* Destroy old cursor manager */
	if (server->cursor_mgr) {
		wlr_xcursor_manager_destroy(server->cursor_mgr);
		server->cursor_mgr = NULL;
	}

	/* Create new cursor manager */
	if (found_path && found_theme) {
		wlr_log(WLR_INFO,
			"control: cursor reload theme=%s size=%d path=%s",
			found_theme, size, found_path);
		setenv("XCURSOR_PATH", found_dir, 1);
		server->cursor_mgr = wlr_xcursor_manager_create(
			found_theme, size);
	} else {
		wlr_log(WLR_INFO,
			"control: cursor theme not found, "
			"using default");
		server->cursor_mgr = wlr_xcursor_manager_create(
			NULL, size);
	}

	wlr_xcursor_manager_load(server->cursor_mgr,
		arvit_output_scale());
	wlr_cursor_set_xcursor(server->cursor, server->cursor_mgr,
		"left_ptr");

	wlr_log(WLR_INFO, "control: cursor theme reloaded successfully");
}

/* ------------------------------------------------------------------ */
/* Command parser                                                       */
/* ------------------------------------------------------------------ */

static void
handle_command(struct arvit_server *server, const char *cmd, int client_fd)
{
	/* Trim trailing whitespace/newline */
	char buf[CTRL_BUF_SIZE];
	size_t len = strlen(cmd);
	while (len > 0 && (cmd[len - 1] == '\n' || cmd[len - 1] == '\r'
			|| cmd[len - 1] == ' ')) {
		len--;
	}
	if (len == 0 || len >= sizeof(buf)) {
		return;
	}
	memcpy(buf, cmd, len);
	buf[len] = '\0';

	wlr_log(WLR_INFO, "control: received command '%s'", buf);

	/* PING / PONG */
	if (strcmp(buf, "PING") == 0) {
		wlr_log(WLR_INFO, "control: PONG");
		ctrl_write(client_fd, "PONG\n", 5);
		return;
	}

	/* WINDOWS: lists all active client windows in JSON */
	if (strcmp(buf, "WINDOWS") == 0) {
		if (client_fd >= 0) {
			char out[8192];
			size_t wlen = 0;
			wlen = ctrl_appendf(out, sizeof(out), wlen, "[");
			bool first = true;
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if (!view->mapped || view_is_desktop(view) || view->is_preview ||
						view_is_night_light(view)) {
					continue;
				}
				/* xdg popups are menus and tooltips, not windows:
				 * listing them would give the dock a taskbar entry
				 * for every open context menu. */
				if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel
						&& view->xdg_toplevel->base
						&& view->xdg_toplevel->base->role == WLR_XDG_SURFACE_ROLE_POPUP) {
					continue;
				}
				const char *title = "";
				const char *app_id = "";
				if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel) {
					title = view->xdg_toplevel->title ? view->xdg_toplevel->title : "";
					app_id = view->xdg_toplevel->app_id ? view->xdg_toplevel->app_id : "";
				}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
				else if (view->type == ARVIT_VIEW_XWAYLAND && view->xwayland_surface) {
					title = view->xwayland_surface->title ? view->xwayland_surface->title : "";
					app_id = view->xwayland_surface->class ? view->xwayland_surface->class : "";
				}
#endif
				if (!title[0] && !app_id[0]) {
					continue;
				}
				/* The shell drives the dock from this list: it needs to
				 * know which window the compositor considers focused
				 * (for the active-app highlight) and where each window
				 * actually sits, because Wayland clients never learn
				 * their own geometry. */
				int vw = 0, vh = 0;
				struct wlr_box vgeo;
				memset(&vgeo, 0, sizeof(vgeo));
				if (view->type == ARVIT_VIEW_XDG
						&& view->xdg_toplevel) {
					wlr_xdg_surface_get_geometry(
						view->xdg_toplevel->base, &vgeo);
					vw = vgeo.width;
					vh = vgeo.height;
				}
				bool focused = (server->focused_view == view);
				char esc_title[128] = {0};
				char esc_app[64] = {0};
				for (int i = 0, j = 0; title[i] && j < 120; i++) {
					if (title[i] == '"' || title[i] == '\\') esc_title[j++] = '\\';
					esc_title[j++] = title[i];
				}
				for (int i = 0, j = 0; app_id[i] && j < 60; i++) {
					if (app_id[i] == '"' || app_id[i] == '\\') esc_app[j++] = '\\';
					esc_app[j++] = app_id[i];
				}
				wlen = ctrl_appendf(out, sizeof(out), wlen,
					"%s{\"id\":\"%p\",\"title\":\"%s\",\"app_id\":\"%s\",\"workspace\":%d,\"minimized\":%s,\"focused\":%s,\"maximized\":%s,\"fullscreen\":%s,\"blur\":%s,\"x\":%d,\"y\":%d,\"width\":%d,\"height\":%d}",
					first ? "" : ",", (void *)view, esc_title, esc_app,
					view->workspace,
					view->minimized ? "true" : "false",
					focused ? "true" : "false",
					view->maximized ? "true" : "false",
					view->fullscreen ? "true" : "false",
					view->exclusive_fullscreen ? "true" : "false",
					view->blur_enabled ? "true" : "false",
					view->x, view->y, vw, vh);
				first = false;
			}
			wlen = ctrl_appendf(out, sizeof(out), wlen, "]\n");
			ctrl_write(client_fd, out, wlen);
		}
		return;
	}

	/* F5: VIEWSTATE â€” per-view workspace + scene-node visibility.
 *
 * Diagnostics for the class of bug where a workspace switch blanks the
 * screen: the shell's Desktop surface must stay enabled on every workspace.
 * A desktop view is intentionally omitted from WINDOWS (it is not a user
 * window), so VIEWSTATE is the only way to assert its visibility.
 */
	if (strcmp(buf, "VIEWSTATE") == 0) {
		if (client_fd >= 0) {
			char out[4096];
			size_t wlen = 0;
			wlen += snprintf(out + wlen, sizeof(out) - wlen, "[");
			bool first = true;
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if (view_is_night_light(view)) {
					continue;
				}
				/* wlr_scene_node_coords() returns false when the node or any ancestor is
			 * disabled, which is exactly the visibility question here.
			 * It dereferences its out-params, so pass real ints. */
				int dummy_lx = 0, dummy_ly = 0;
				bool enabled = view->tree
					? wlr_scene_node_coords(&view->tree->node,
						&dummy_lx, &dummy_ly)
					: false;
				const char *title = "";
				const char *app_id = "";
				if (view->type == ARVIT_VIEW_XDG
						&& view->xdg_toplevel) {
					title = view->xdg_toplevel->title
						? view->xdg_toplevel->title : "";
					app_id = view->xdg_toplevel->app_id
						? view->xdg_toplevel->app_id : "";
				}
				wlen = ctrl_appendf(out, sizeof(out), wlen,
					"%s{\"id\":\"%p\",\"title\":\"%s\",\"app_id\":\"%s\","
					"\"workspace\":%d,\"mapped\":%s,\"desktop\":%s,"
					"\"enabled\":%s,\"minimized\":%s}",
					first ? "" : ",", (void *)view, title, app_id,
					view->workspace,
					view->mapped ? "true" : "false",
					view_is_desktop(view) ? "true" : "false",
					enabled ? "true" : "false",
					view->minimized ? "true" : "false");
				first = false;
			}
			wlen = ctrl_appendf(out, sizeof(out), wlen, "]\n");
			ctrl_write(client_fd, out, wlen);
		}
		return;
	}

	/* F5: WORKSPACE:<n> — switch the active workspace. */
	/* F6: BIND:<token>:<id> | UNBIND:<token> | BEGINMOVE:<token> | BEGINRESIZE:<token>:<edges> | POS:<token> | SETPOS:<token>:<x>:<y> */
	if (strncmp(buf, "BIND:", 5) == 0 ||
			strncmp(buf, "UNBIND:", 7) == 0 ||
			strncmp(buf, "BEGINMOVE:", 10) == 0 ||
			strncmp(buf, "BEGINRESIZE:", 12) == 0 ||
			strncmp(buf, "SETPOS:", 7) == 0 ||
			strncmp(buf, "POS:", 4) == 0) {
		char token[ARVIT_MOVE_TOKEN_LEN] = {0};
		const char *rest = strchr(buf, ':') + 1;

		if (strncmp(buf, "SETPOS:", 7) == 0) {
			const char *c1 = strchr(rest, ':');
			if (!c1) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			const char *c2 = strchr(c1 + 1, ':');
			if (!c2) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			size_t tlen = (size_t)(c1 - rest);
			if (tlen >= sizeof(token)) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			memcpy(token, rest, tlen);
			token[tlen] = '\0';
			int px = atoi(c1 + 1);
			int py = atoi(c2 + 1);
			struct arvit_view *view = move_lookup_token(server, token);
			if (!view) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			view_set_position(view, px, py);
			ctrl_write(client_fd, "OK\n", 3);
			return;
		} else if (strncmp(buf, "BEGINRESIZE:", 12) == 0) {
			const char *colon = strchr(rest, ':');
			if (!colon) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			size_t tlen = (size_t)(colon - rest);
			if (tlen >= sizeof(token)) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			memcpy(token, rest, tlen);
			token[tlen] = '\0';
			uint32_t edges = (uint32_t)atoi(colon + 1);
			bool ok = resize_begin(server, token, edges);
			ctrl_write(client_fd, ok ? "OK\n" : "ERR\n", ok ? 3 : 4);
			return;
		} else if (strncmp(buf, "POS:", 4) == 0) {
			snprintf(token, sizeof(token), "%s", rest);
		} else if (strncmp(buf, "UNBIND:", 7) == 0) {
			snprintf(token, sizeof(token), "%s", rest);
			move_unbind_token(server, token);
			ctrl_write(client_fd, "OK\n", 3);
			return;
		} else if (strncmp(buf, "BIND:", 5) == 0) {
			char *colon = strchr(rest, ':');
			if (!colon) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			*colon = '\0';
			snprintf(token, sizeof(token), "%s", rest);
			void *target_ptr = NULL;
			if (sscanf(colon + 1, "%p", &target_ptr) != 1
					|| !target_ptr) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view == target_ptr && view->mapped) {
					move_bind_token(server, token, view);
					ctrl_write(client_fd, "OK\n", 3);
					return;
				}
			}
			ctrl_write(client_fd, "ERR\n", 4);
			return;
		} else {
			snprintf(token, sizeof(token), "%s", rest);
		}

		struct arvit_view *view = move_lookup_token(server, token);
		if (!view) {
			ctrl_write(client_fd, "ERR\n", 4);
			return;
		}
		if (strncmp(buf, "POS:", 4) == 0) {
			char out[64];
			/* The newline is part of the frame: clients read
			 * until they see one. */
			int n = snprintf(out, sizeof(out), "%d,%d\n",
				view->x, view->y);
			ctrl_write(client_fd, out, (size_t)n);
			return;
		}
		/* BEGINMOVE */
		bool ok = move_begin(server, token);
		ctrl_write(client_fd, ok ? "OK\n" : "ERR\n", ok ? 3 : 4);
		return;
	}

	/* BLUR:<token|id>:<0|1> | BLUR_ALL:<0|1> — Dynamic GPU compositor blur toggle */
	if (strncmp(buf, "BLUR:", 5) == 0 || strncmp(buf, "BLUR_ALL:", 9) == 0) {
		bool all = (strncmp(buf, "BLUR_ALL:", 9) == 0);
		const char *rest = all ? (buf + 9) : (buf + 5);
		int enabled = 1;
		char token_or_id[128] = {0};
		const char *colon = strrchr(rest, ':');
		if (colon && !all) {
			enabled = atoi(colon + 1);
			size_t len = (size_t)(colon - rest);
			if (len < sizeof(token_or_id)) {
				memcpy(token_or_id, rest, len);
				token_or_id[len] = '\0';
			}
		} else if (all) {
			enabled = atoi(rest);
			server->blur_all_views = (enabled != 0);
			ctrl_write(client_fd, "OK\n", 3);
			return;
		} else {
			snprintf(token_or_id, sizeof(token_or_id), "%s", rest);
		}

		if (strcmp(token_or_id, "ALL") == 0 || strcmp(token_or_id, "GLOBAL") == 0) {
			server->blur_all_views = (enabled != 0);
			ctrl_write(client_fd, "OK\n", 3);
			return;
		}

		struct arvit_view *view = NULL;
		void *target_ptr = NULL;
		if (sscanf(token_or_id, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *v;
			wl_list_for_each(v, &server->views, link) {
				if ((void *)v == target_ptr && v->mapped) {
					view = v;
					break;
				}
			}
		}
		if (!view) {
			view = move_lookup_token(server, token_or_id);
		}
		if (view) {
			view_set_blur(view, enabled != 0);
			ctrl_write(client_fd, "OK\n", 3);
			return;
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* WORKAREA:<x>,<y>,<w>,<h> — usable area excluding panels/docks.
	 * The shell's panels are child widgets of its desktop surface, so the
	 * compositor cannot infer them on its own. */
	if (strncmp(buf, "WORKAREA:", 9) == 0) {
		int x = 0, y = 0, w = 0, h = 0;
		if (sscanf(buf + 9, "%d,%d,%d,%d", &x, &y, &w, &h) == 4) {
			workspace_set_work_area(server, x, y, w, h);
			ctrl_write(client_fd, "OK\n", 3);
		} else {
			wlr_log(WLR_ERROR,
				"control: WORKAREA format: "
				"WORKAREA:<x>,<y>,<width>,<height>");
			ctrl_write(client_fd, "ERR\n", 4);
		}
		return;
	}

	/* MAXIMIZE:<id> | RESTORE_SIZE:<id> | TOGGLE_MAX:<id> */
	if (strncmp(buf, "MAXIMIZE:", 9) == 0 ||
			strncmp(buf, "RESTORE_SIZE:", 13) == 0 ||
			strncmp(buf, "TOGGLE_MAX:", 11) == 0) {
		bool toggle = (strncmp(buf, "TOGGLE_MAX:", 11) == 0);
		bool maximize = toggle || (strncmp(buf, "MAXIMIZE:", 9) == 0);
		const char *rest = strchr(buf, ':') + 1;

		void *target_ptr = NULL;
		if (sscanf(rest, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view != target_ptr || !view->mapped) {
					continue;
				}
				bool ok = toggle
					? view_toggle_maximized(view)
					: view_set_maximized(view, maximize);
				ctrl_write(client_fd, ok ? "OK\n" : "ERR\n", ok ? 3 : 4);
				return;
			}
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* FULLSCREEN:<id> | UNFULLSCREEN:<id> | TOGGLE_FS:<id>
	 *
	 * The application normally asks for fullscreen itself (F11, a video
	 * player, a slideshow). The shell needs the same control for the cases
	 * where it is the one deciding - the window switcher, "show desktop"
	 * policy - and for tests. arvit remains authoritative: the command only
	 * requests the state, and the client's own configure completes it. */
	if (strncmp(buf, "FULLSCREEN:", 11) == 0 ||
			strncmp(buf, "UNFULLSCREEN:", 13) == 0 ||
			strncmp(buf, "TOGGLE_FS:", 10) == 0) {
		const char *rest;
		bool fullscreen_cmd;
		bool toggle_cmd = (strncmp(buf, "TOGGLE_FS:", 10) == 0);
		if (strncmp(buf, "UNFULLSCREEN:", 13) == 0) {
			fullscreen_cmd = false;
			rest = buf + 13;
		} else if (toggle_cmd) {
			fullscreen_cmd = true;
			rest = buf + 10;
		} else {
			fullscreen_cmd = true;
			rest = buf + 11;
		}

		void *target_ptr = NULL;
		if (sscanf(rest, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view != target_ptr || !view->mapped) {
					continue;
				}
				bool ok = toggle_cmd
					? view_toggle_fullscreen(view)
					: view_set_fullscreen(view, fullscreen_cmd);
				ctrl_write(client_fd, ok ? "OK\n" : "ERR\n", ok ? 3 : 4);
				return;
			}
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* EXCLUSIVE_FULLSCREEN:<id> | UNEXCLUSIVE_FULLSCREEN:<id> |
	 * TOGGLE_EXCLUSIVE_FS:<id> — exclusive (system) fullscreen for games. */
	if (strncmp(buf, "EXCLUSIVE_FULLSCREEN:", 21) == 0 ||
			strncmp(buf, "UNEXCLUSIVE_FULLSCREEN:", 23) == 0 ||
			strncmp(buf, "TOGGLE_EXCLUSIVE_FS:", 20) == 0) {
		const char *rest;
		bool exclusive_cmd;
		bool toggle_cmd = (strncmp(buf, "TOGGLE_EXCLUSIVE_FS:", 20) == 0);
		if (strncmp(buf, "UNEXCLUSIVE_FULLSCREEN:", 23) == 0) {
			exclusive_cmd = false;
			rest = buf + 23;
		} else if (toggle_cmd) {
			exclusive_cmd = true;
			rest = buf + 20;
		} else {
			exclusive_cmd = true;
			rest = buf + 21;
		}

		void *target_ptr = NULL;
		if (sscanf(rest, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view != target_ptr || !view->mapped) {
					continue;
				}
				bool ok = toggle_cmd
					? view_toggle_exclusive_fullscreen(view)
					: view_set_exclusive_fullscreen(view, exclusive_cmd);
				ctrl_write(client_fd, ok ? "OK\n" : "ERR\n", ok ? 3 : 4);
				return;
			}
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* MINIMIZE:<id> | RESTORE:<id> | TOGGLE_MIN:<id> */
	if (strncmp(buf, "MINIMIZE:", 9) == 0 ||
			strncmp(buf, "RESTORE:", 8) == 0 ||
			strncmp(buf, "TOGGLE_MIN:", 11) == 0) {
		const char *rest;
		bool minimize_cmd;
		bool toggle_cmd = (strncmp(buf, "TOGGLE_MIN:", 11) == 0);
		if (strncmp(buf, "MINIMIZE:", 9) == 0) {
			minimize_cmd = true;
			rest = buf + 9;
		} else if (strncmp(buf, "RESTORE:", 8) == 0) {
			minimize_cmd = false;
			rest = buf + 8;
		} else {
			minimize_cmd = true;
			rest = buf + 11;
		}

		void *target_ptr = NULL;
		if (sscanf(rest, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view != target_ptr || !view->mapped) {
					continue;
				}
				bool ok = toggle_cmd
					? view_toggle_minimized(view)
					: view_set_minimized(view, minimize_cmd);
				ctrl_write(client_fd, ok ? "OK\n" : "ERR\n", ok ? 3 : 4);
				return;
			}
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* F5: WORKSPACE:<n> — switch the active workspace. */
	/* THUMB:<view_ptr>:<w>x<h> — PNG preview of a window's own buffer.
	 *
	 * The reply is binary and much larger than a normal line reply, so the
	 * frame is explicitly length-prefixed: one "THUMBOK:<len>\n" header
	 * followed by exactly <len> raw bytes. Clients must read <len> rather
	 * than scan for a newline past the header. */
	if (strncmp(buf, "THUMB:", 6) == 0) {
		char *dims = strchr(buf + 6, ':');
		void *target_ptr = NULL;
		unsigned tw = 0, th = 0;
		if (dims == NULL ||
				sscanf(dims + 1, "%ux%u", &tw, &th) != 2 ||
				sscanf(buf + 6, "%p", &target_ptr) != 1 ||
				target_ptr == NULL) {
			ctrl_write(client_fd, "THUMBERR\n", 9);
			return;
		}
		/* Clamped so a buggy or hostile client cannot request a capture
		 * large enough to exhaust compositor memory. */
		if (tw == 0 || th == 0 || tw > 512 || th > 512) {
			ctrl_write(client_fd, "THUMBERR\n", 9);
			return;
		}

		struct arvit_view *tview = NULL, *it;
		wl_list_for_each(it, &server->views, link) {
			if ((void *)it == target_ptr && it->mapped) {
				tview = it;
				break;
			}
		}
		if (tview == NULL) {
			ctrl_write(client_fd, "THUMBERR\n", 9);
			return;
		}

		size_t len = 0;
		uint8_t *png = thumb_capture(server, tview, tw, th, &len);
		if (png == NULL) {
			/* No buffer yet, or a format the renderer cannot read
			 * back. The dock falls back to the app icon. The reason
			 * is logged by thumb_capture; keep this one too so the
			 * failing view is identifiable in the compositor log. */
			wlr_log(WLR_DEBUG, "control: no thumbnail for view %p",
				(void *)tview);
			ctrl_write(client_fd, "THUMBERR\n", 9);
			return;
		}
		char hdr[32];
		int hn = snprintf(hdr, sizeof(hdr), "THUMBOK:%zu\n", len);
		ctrl_write(client_fd, hdr, (size_t)hn);
		ctrl_write_blocking(client_fd, (const char *)png, len, 500);
		free(png);
		return;
	}

	if (strncmp(buf, "WORKSPACE:", 10) == 0) {
		int ws = atoi(buf + 10);
		int target = workspace_clamp(ws);
		workspace_set_active(server, target);
		ctrl_write(client_fd, "OK\n", 3);
		return;
	}

	/* F5: WORKSPACES â€” active index plus per-workspace window counts. */
	if (strcmp(buf, "WORKSPACES") == 0) {
		char out[256];
		size_t n = 0;
		n = ctrl_appendf(out, sizeof(out), n,
			"{\"active\":%d,\"count\":%d,\"windows\":[",
			server->active_workspace, ARVIT_MAX_WORKSPACES);
		for (int ws = 0; ws < ARVIT_MAX_WORKSPACES; ws++) {
			n = ctrl_appendf(out, sizeof(out), n, "%s%d",
				ws ? "," : "", workspace_view_count(server, ws));
		}
		n = ctrl_appendf(out, sizeof(out), n, "]}\n");
		ctrl_write(client_fd, out, n);
		return;
	}

	/* F5: TAG:<id_or_token>:<workspace> — move a view to another workspace. */
	if (strncmp(buf, "TAG:", 4) == 0) {
		char *rest = buf + 4;
		char *colon = strchr(rest, ':');
		if (!colon) {
			wlr_log(WLR_ERROR,
				"control: TAG format: TAG:<id_or_token>:<workspace>");
			ctrl_write(client_fd, "ERR\n", 4);
			return;
		}
		*colon = '\0';
		int ws = atoi(colon + 1);

		struct arvit_view *tok_view = move_lookup_token(server, rest);
		if (tok_view && tok_view->mapped) {
			workspace_move_view(server, tok_view, ws);
			ctrl_write(client_fd, "OK\n", 3);
			return;
		}

		void *target_ptr = NULL;
		if (sscanf(rest, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view == target_ptr && view->mapped) {
					workspace_move_view(server, view, ws);
					ctrl_write(client_fd, "OK\n", 3);
					return;
				}
			}
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* FOCUS:<id|token> or RAISE:<id|token> */
	if (strncmp(buf, "FOCUS:", 6) == 0 || strncmp(buf, "RAISE:", 6) == 0) {
		const char *id_str = buf + 6;
		struct arvit_view *tok_view = move_lookup_token(server, id_str);
		if (tok_view && tok_view->mapped) {
			focus_view(tok_view, view_surface(tok_view));
			ctrl_write(client_fd, "OK\n", 3);
			return;
		}

		void *target_ptr = NULL;
		if (sscanf(id_str, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view == target_ptr && view->mapped) {
					focus_view(view, view_surface(view));
					ctrl_write(client_fd, "OK\n", 3);
					return;
				}
			}
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* CLOSE:<id> */
	if (strncmp(buf, "CLOSE:", 6) == 0) {
		const char *id_str = buf + 6;
		void *target_ptr = NULL;
		if (sscanf(id_str, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view == target_ptr && view->mapped) {
					if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel) {
						wlr_xdg_toplevel_send_close(view->xdg_toplevel);
					}
#if defined(ARVIT_HAVE_XWAYLAND) && ARVIT_HAVE_XWAYLAND
					else if (view->type == ARVIT_VIEW_XWAYLAND && view->xwayland_surface) {
						wlr_xwayland_surface_close(view->xwayland_surface);
					}
#endif
					ctrl_write(client_fd, "OK\n", 3);
					return;
				}
			}
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* BLUR:? — query the current GPU blur settings. */
	if (strcmp(buf, "BLUR:?") == 0) {
		char out[64];
		int n = snprintf(out, sizeof(out), "%d:%.1f:%d\n",
			server->blur ? 1 : 0, server->blur_radius, server->blur_passes);
		ctrl_write(client_fd, out, (size_t)n);
		return;
	}

	/* BLUR:<0|1>[:radius[:passes]] — dynamic GPU blur control. */
	if (strncmp(buf, "BLUR:", 5) == 0) {
		const char *p = buf + 5;
		int enable = 1;
		float radius = server->blur_radius;
		int passes = server->blur_passes;
		if (sscanf(p, "%d:%f:%d", &enable, &radius, &passes) >= 1) {
			if (radius < 1.0f) radius = 1.0f;
			if (radius > 20.0f) radius = 20.0f;
			if (passes < 1) passes = 1;
			if (passes > 10) passes = 10;
			if (enable && !server->blur) {
				server->blur = arvit_blur_create(server->renderer);
			} else if (!enable && server->blur) {
				arvit_blur_destroy(server->blur);
				server->blur = NULL;
			}
			server->blur_radius = radius;
			server->blur_passes = passes;
			wlr_log(WLR_INFO, "Arvit IPC: blur updated (enable=%d, radius=%.1f, passes=%d)",
				enable, radius, passes);
			ctrl_write(client_fd, "OK\n", 3);
			return;
		}
		ctrl_write(client_fd, "ERR\n", 4);
		return;
	}

	/* OVERLAY:? — query the current shell overlay state. */
	if (strcmp(buf, "OVERLAY:?") == 0) {
		char out[8];
		int n = snprintf(out, sizeof(out), "%d\n", server->shell_overlay);
		ctrl_write(client_fd, out, (size_t)n);
		return;
	}

	/* OVERLAY:<0|1|2> — raise/drop the shell's desktop surface.
	 * 1 hides the application windows, 2 keeps them on screen. */
	if (strncmp(buf, "OVERLAY:", 8) == 0) {
		int mode = atoi(buf + 8);
		if (mode < 0) {
			mode = 0;
		} else if (mode > 2) {
			mode = 2;
		}
		/* ERR when the desktop surface is not mapped yet: the mode
		 * could not be entered. */
		int after = shell_overlay_set(server, mode);
		bool ok = (after == mode);
		ctrl_write(client_fd, ok ? "OK\n" : "ERR\n", ok ? 3 : 4);
		return;
	}

	/* CURSOR:<theme>:<size> */
	if (strncmp(buf, "CURSOR:", 7) == 0) {
		char *p = buf + 7;
		char *sep = strchr(p, ':');
		if (!sep) {
			wlr_log(WLR_ERROR,
				"control: CURSOR format: CURSOR:<theme>:<size>");
			return;
		}
		*sep = '\0';
		const char *theme = p;
		int size = atoi(sep + 1);
		if (size < 8) size = 8;
		if (size > 128) size = 128;

		/* Update env vars so future clients pick up the change */
		setenv("XCURSOR_THEME", theme, 1);
		char size_str[16];
		snprintf(size_str, sizeof(size_str), "%d", size);
		setenv("XCURSOR_SIZE", size_str, 1);

		reload_cursor_theme(server, theme, size);
		ctrl_write(client_fd, "OK\n", 3);
		return;
	}

	/* THEME:<dark|light> — Switch compositor-side SSD theme */
	if (strncmp(buf, "THEME:", 6) == 0) {
		const char *mode = buf + 6;
		bool is_dark = (strcasecmp(mode, "light") != 0);
		arvit_set_theme_mode(server, is_dark);
		ctrl_write(client_fd, "OK\n", 3);
		return;
	}

	/* KEYMAP:<layout>[:variant] — set xkb keyboard layout via wlr seat keymap.
	 * Works on pure Wayland compositors (no XWayland required). */
	if (strncmp(buf, "KEYMAP:", 7) == 0) {
		const char *p = buf + 7;
		char *sep = strchr(p, ':');
		char layout[64] = {0};
		char variant[64] = {0};

		if (sep) {
			size_t layout_len = (size_t)(sep - p);
			if (layout_len == 0 || layout_len >= sizeof(layout)) {
				ctrl_write(client_fd, "ERR\n", 4);
				return;
			}
			memcpy(layout, p, layout_len);
			layout[layout_len] = '\0';
			snprintf(variant, sizeof(variant), "%s", sep + 1);
		} else {
			snprintf(layout, sizeof(layout), "%s", p);
		}

		if (layout[0] == '\0') {
			ctrl_write(client_fd, "ERR\n", 4);
			return;
		}

		struct wlr_keyboard *keyboard = wlr_seat_get_keyboard(server->seat);
		if (!keyboard) {
			wlr_log(WLR_ERROR, "control: no keyboard on seat, cannot set keymap");
			ctrl_write(client_fd, "ERR\n", 4);
			return;
		}

		struct xkb_rule_names names = {
			.rules = "evdev",
			.model = "pc105",
			.layout = layout,
			.variant = variant[0] ? variant : NULL,
			.options = NULL,
		};

		struct xkb_context *ctx = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
		struct xkb_keymap *keymap = xkb_keymap_new_from_names(
			ctx, &names, XKB_KEYMAP_COMPILE_NO_FLAGS);
		xkb_context_unref(ctx);
		if (!keymap) {
			wlr_log(WLR_ERROR, "control: failed to create keymap for %s", layout);
			ctrl_write(client_fd, "ERR\n", 4);
			return;
		}

		wlr_keyboard_set_keymap(keyboard, keymap);
		xkb_keymap_unref(keymap);
		wlr_seat_keyboard_notify_modifiers(server->seat, 0);
		wlr_seat_set_keyboard(server->seat, keyboard);

		wlr_log(WLR_INFO, "control: keyboard layout set to %s (variant=%s)",
			layout, variant[0] ? variant : "(none)");
		ctrl_write(client_fd, "OK\n", 3);
		return;
	}

	wlr_log(WLR_ERROR, "control: unknown command '%s'", buf);
}

/* ------------------------------------------------------------------ */
/* Event source callbacks (integrated into Wayland event loop)          */
/* ------------------------------------------------------------------ */

/*
 * Client connections are tracked individually instead of being served by a
 * single read-and-close. A previous implementation read once and closed:
 *
 *   - A command split across two TCP/Unix segments was truncated, so the
 *     tail was parsed as garbage ("unknown command") or silently dropped.
 *   - read() returning EAGAIN (the peer had connected but not yet written)
 *     was indistinguishable from EOF, so the connection was dropped before
 *     the command ever arrived.
 *   - The reply was written to a socket the peer had already closed, which
 *     raised SIGPIPE and took the whole compositor down.
 *
 * Now each connection keeps a line buffer and is closed only on EOF, error
 * or hangup. SIGPIPE is ignored in main(), so ctrl_write() can never kill us.
 */

static void control_conn_destroy(struct arvit_control_conn *conn) {
	if (!conn) {
		return;
	}
	if (conn->source) {
		wl_event_source_remove(conn->source);
		conn->source = NULL;
	}
	if (conn->fd >= 0) {
		close(conn->fd);
		conn->fd = -1;
	}
	wl_list_remove(&conn->link);
	free(conn);
}

static int
control_conn_handler(int fd, uint32_t mask, void *data)
{
	struct arvit_control_conn *conn = data;
	struct arvit_server *server = conn->server;

	if (mask & WL_EVENT_READABLE) {
		for (;;) {
			if (conn->len + 1 >= sizeof(conn->buf)) {
				/* Overlong line without a newline: drop the
				 * connection rather than desynchronise the
				 * stream. */
				wlr_log(WLR_DEBUG,
					"control: oversized command, dropping client");
				control_conn_destroy(conn);
				return 0;
			}

			ssize_t n = read(fd, conn->buf + conn->len,
				sizeof(conn->buf) - conn->len - 1);
			if (n == 0) {
				/* Peer closed. Flush any complete trailing
				 * line, then drop the connection. */
				if (conn->len > 0) {
					conn->buf[conn->len] = '\0';
					handle_command(server, conn->buf, fd);
				}
				control_conn_destroy(conn);
				return 0;
			}
			if (n < 0) {
				if (errno == EINTR) {
					continue;
				}
				if (errno == EAGAIN || errno == EWOULDBLOCK) {
					/* Nothing more buffered right now. */
					break;
				}
				control_conn_destroy(conn);
				return 0;
			}

			conn->len += (size_t)n;
			conn->buf[conn->len] = '\0';

			/* Dispatch every complete line that arrived. */
			char *start = conn->buf;
			char *nl;
			while ((nl = strchr(start, '\n')) != NULL) {
				*nl = '\0';
				handle_command(server, start, fd);
				start = nl + 1;
			}
			size_t remaining = strlen(start);
			if (remaining > 0 && start != conn->buf) {
				memmove(conn->buf, start, remaining);
			}
			conn->len = remaining;
			conn->buf[conn->len] = '\0';

			if ((size_t)n < sizeof(conn->buf) - conn->len - 1) {
				/* Short read: the peer has nothing more for
				 * now. Wait for the next readable event. */
				break;
			}
		}
	}

	if (mask & (WL_EVENT_HANGUP | WL_EVENT_ERROR)) {
		control_conn_destroy(conn);
		return 0;
	}

	return 0;
}

static int
control_accept_handler(int fd, uint32_t mask, void *data)
{
	struct arvit_server *server = data;

	if (mask & (WL_EVENT_HANGUP | WL_EVENT_ERROR)) {
		return 0;
	}
	if (!(mask & WL_EVENT_READABLE)) {
		return 0;
	}

	for (;;) {
		int client_fd = accept4(fd, NULL, NULL,
			SOCK_NONBLOCK | SOCK_CLOEXEC);
		if (client_fd < 0) {
			if (errno == EINTR) {
				continue;
			}
			/* EAGAIN: connection queue drained. */
			break;
		}

		struct arvit_control_conn *conn =
			calloc(1, sizeof(*conn));
		if (!conn) {
			close(client_fd);
			break;
		}
		conn->server = server;
		conn->fd = client_fd;
		conn->len = 0;
		conn->buf[0] = '\0';
		wl_list_insert(&server->control_conns, &conn->link);

		conn->source = wl_event_loop_add_fd(
			wl_display_get_event_loop(server->wl_display),
			client_fd, WL_EVENT_READABLE, control_conn_handler, conn);
		if (!conn->source) {
			control_conn_destroy(conn);
			break;
		}
	}

	return 0;
}

/* ------------------------------------------------------------------ */
/* Public API                                                           */
/* ------------------------------------------------------------------ */

static char ctrl_path[512];

int
control_init(struct arvit_server *server, struct wl_event_loop *loop)
{
	wl_list_init(&server->control_conns);

	if (!getenv("XDG_RUNTIME_DIR")) {
		wlr_log(WLR_ERROR, "control: XDG_RUNTIME_DIR is unset, "
			"falling back to /tmp for %s", CTRL_SOCK_NAME);
	}

	const char *runtime = getenv("XDG_RUNTIME_DIR");
	if (!runtime) {
		runtime = "/tmp";
	}

	snprintf(ctrl_path, sizeof(ctrl_path), "%s/%s",
		runtime, CTRL_SOCK_NAME);

	int fd = create_listening_socket(ctrl_path);
	if (fd < 0) {
		wlr_log(WLR_ERROR, "control: failed to create control socket");
		return -1;
	}

	server->control_source = wl_event_loop_add_fd(loop, fd,
		WL_EVENT_READABLE, control_accept_handler, server);

	return server->control_source ? 0 : -1;
}

void
control_finish(struct arvit_server *server)
{
	struct arvit_control_conn *conn, *tmp;
	wl_list_for_each_safe(conn, tmp, &server->control_conns, link) {
		control_conn_destroy(conn);
	}
	if (server->control_source) {
		wl_event_source_remove(server->control_source);
		server->control_source = NULL;
	}
	unlink(ctrl_path);
}
