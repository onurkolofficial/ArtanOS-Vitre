/*
 * control.c — Runtime control interface for Arvit compositor.
 *
 * Provides a Unix domain socket at $XDG_RUNTIME_DIR/arvit.sock
 * that accepts single-line commands from the Vitre shell for
 * runtime cursor theme reload and other dynamic changes.
 *
 * Protocol (line-based, max 512 bytes):
 *   CURSOR:<theme>:<size>   — Reload cursor theme (e.g. CURSOR:vitre_dark:28)
 *   PING                    — Responds with PONG
 */

#ifndef _GNU_SOURCE
#define _GNU_SOURCE 1
#endif
#include "arvit.h"

#include <errno.h>
#include <fcntl.h>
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

static int
create_listening_socket(const char *path)
{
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
		if (client_fd >= 0) {
			write(client_fd, "PONG\n", 5);
		}
		return;
	}

	/* WINDOWS: lists all active client windows in JSON */
	if (strcmp(buf, "WINDOWS") == 0) {
		if (client_fd >= 0) {
			char out[4096];
			size_t wlen = 0;
			wlen += snprintf(out + wlen, sizeof(out) - wlen, "[");
			bool first = true;
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if (!view->mapped || view_is_desktop(view)) {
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
				wlen += snprintf(out + wlen, sizeof(out) - wlen,
					"%s{\"id\":\"%p\",\"title\":\"%s\",\"app_id\":\"%s\"}",
					first ? "" : ",", (void *)view, esc_title, esc_app);
				first = false;
				if (wlen >= sizeof(out) - 150) break;
			}
			wlen += snprintf(out + wlen, sizeof(out) - wlen, "]\n");
			write(client_fd, out, wlen);
		}
		return;
	}

	/* FOCUS:<id> */
	if (strncmp(buf, "FOCUS:", 6) == 0) {
		const char *id_str = buf + 6;
		void *target_ptr = NULL;
		if (sscanf(id_str, "%p", &target_ptr) == 1 && target_ptr) {
			struct arvit_view *view;
			wl_list_for_each(view, &server->views, link) {
				if ((void *)view == target_ptr && view->mapped) {
					focus_view(view, view_surface(view));
					if (client_fd >= 0) write(client_fd, "OK\n", 3);
					return;
				}
			}
		}
		if (client_fd >= 0) write(client_fd, "ERR\n", 4);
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
					if (client_fd >= 0) write(client_fd, "OK\n", 3);
					return;
				}
			}
		}
		if (client_fd >= 0) write(client_fd, "ERR\n", 4);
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
		return;
	}

	wlr_log(WLR_ERROR, "control: unknown command '%s'", buf);
}

/* ------------------------------------------------------------------ */
/* Event source callbacks (integrated into Wayland event loop)          */
/* ------------------------------------------------------------------ */

static int
control_fd_handler(int fd, uint32_t mask, void *data)
{
	struct arvit_server *server = data;

	if (mask & WL_EVENT_READABLE) {
		int client_fd = accept4(fd, NULL, NULL,
			SOCK_NONBLOCK | SOCK_CLOEXEC);
		if (client_fd < 0) {
			return WL_EVENT_READABLE;
		}

		char buf[CTRL_BUF_SIZE];
		ssize_t n = read(client_fd, buf, sizeof(buf) - 1);
		if (n > 0) {
			buf[n] = '\0';
			handle_command(server, buf, client_fd);
		}

		close(client_fd);
	}

	return WL_EVENT_READABLE;
}

/* ------------------------------------------------------------------ */
/* Public API                                                           */
/* ------------------------------------------------------------------ */

static char ctrl_path[512];

int
control_init(struct arvit_server *server, struct wl_event_loop *loop)
{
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
		WL_EVENT_READABLE, control_fd_handler, server);

	return 0;
}

void
control_finish(struct arvit_server *server)
{
	if (server->control_source) {
		wl_event_source_remove(server->control_source);
		server->control_source = NULL;
	}
	unlink(ctrl_path);
}
