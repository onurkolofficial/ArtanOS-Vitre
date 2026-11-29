/*
 * state.c — F5 workspace persistence across compositor restarts.
 *
 * Two things survive a logout/login cycle:
 *
 *   1. the workspace that was active when the session ended, so the user
 *      comes back where they left off instead of on workspace 0;
 *   2. the workspace each app's window was pinned to, keyed by app id, so
 *      relaunching an app returns it to the workspace it used to live on.
 *
 * Views themselves cannot be persisted — clients are gone after logout — so
 * (2) is deliberately keyed by app id and applied at map time.
 *
 * Format is a flat "key=value" text file, one entry per line:
 *
 *   active=2
 *   app=vitre-files=1
 *   app=Calculator=3
 *
 * Unknown keys and malformed lines are skipped rather than treated as fatal:
 * a truncated or hand-edited state file must never keep the compositor from
 * starting.
 */
#include "arvit.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/types.h>

/* Saved app-id -> workspace assignments for this session. */
#define STATE_MAX_APPS 64
#define STATE_KEY_LEN 128
#define STATE_PATH_LEN 512

struct state_app {
	char key[STATE_KEY_LEN];
	int workspace;
};

static struct state_app state_apps[STATE_MAX_APPS];
static int state_app_count;
static char state_path[STATE_PATH_LEN];

/* ------------------------------------------------------------------ */

/* Builds $XDG_STATE_HOME/artan/arvit-state, falling back to $HOME/.local/state. */
static bool state_resolve_path(void) {
	const char *dir = getenv("XDG_STATE_HOME");
	/*
	 * base is deliberately smaller than state_path so that appending
	 * "/arvit-state" can never overflow the destination.
	 */
	char base[STATE_PATH_LEN - 16];

	if (dir != NULL && dir[0] != '\0') {
		snprintf(base, sizeof(base), "%s/artan", dir);
	} else {
		const char *home = getenv("HOME");
		if (home == NULL || home[0] == '\0') {
			return false;
		}
		snprintf(base, sizeof(base), "%s/.local/state/artan", home);
	}
	int n = snprintf(state_path, sizeof(state_path), "%s/arvit-state", base);
	if (n < 0 || (size_t)n >= sizeof(state_path)) {
		wlr_log(WLR_ERROR, "state: path too long, persistence disabled");
		state_path[0] = '\0';
		return false;
	}
	return true;
}

static bool state_ensure_dir(void) {
	char dir[STATE_PATH_LEN];
	snprintf(dir, sizeof(dir), "%s", state_path);
	char *slash = strrchr(dir, '/');
	if (slash == NULL) {
		return false;
	}
	*slash = '\0';

	/*
	 * mkdir -p semantics: create every missing component, stopping at the
	 * first one that already exists. Needed because the $HOME fallback walks
	 * through .local/state, which may not exist on a fresh account.
	 */
	for (char *p = dir + 1; *p != '\0'; p++) {
		if (*p != '/') {
			continue;
		}
		*p = '\0';
		if (mkdir(dir, 0700) != 0 && errno != EEXIST) {
			wlr_log(WLR_ERROR, "state: cannot create %s: %s",
				dir, strerror(errno));
			return false;
		}
		*p = '/';
	}
	if (mkdir(dir, 0700) != 0 && errno != EEXIST) {
		wlr_log(WLR_ERROR, "state: cannot create %s: %s",
			dir, strerror(errno));
		return false;
	}
	return true;
}

/* Normalises an app id for use as a state key.
 *
 * Clients are inconsistent about app_id: some send a bare name, some a
 * desktop-file-ish string. Matching is done case-insensitively and on the
 * final path component so "Vitre-Files.desktop" and "files" agree. */
static void state_normalize_key(const char *in, char *out, size_t out_len) {
	if (in == NULL || in[0] == '\0') {
		out[0] = '\0';
		return;
	}
	const char *base = in;
	const char *p;
	for (p = in; *p != '\0'; p++) {
		if (*p == '/' || *p == '.') {
			base = p + 1;
		}
	}
	size_t i = 0;
	for (p = base; *p != '\0' && i + 1 < out_len; p++) {
		out[i++] = (*p >= 'A' && *p <= 'Z') ? (char)(*p - 'A' + 'a') : *p;
	}
	out[i] = '\0';
}

/* Returns the saved workspace for an app id, or -1 when unknown. */
int state_lookup_workspace(const char *app_id) {
	char key[STATE_KEY_LEN];
	state_normalize_key(app_id, key, sizeof(key));
	if (key[0] == '\0') {
		return -1;
	}
	for (int i = 0; i < state_app_count; i++) {
		if (strcmp(state_apps[i].key, key) == 0) {
			return state_apps[i].workspace;
		}
	}
	return -1;
}

static void state_record_workspace(const char *app_id, int workspace) {
	char key[STATE_KEY_LEN];
	state_normalize_key(app_id, key, sizeof(key));
	if (key[0] == '\0') {
		return;
	}
	for (int i = 0; i < state_app_count; i++) {
		if (strcmp(state_apps[i].key, key) == 0) {
			state_apps[i].workspace = workspace;
			return;
		}
	}
	if (state_app_count >= STATE_MAX_APPS) {
		return;
	}
	snprintf(state_apps[state_app_count].key, STATE_KEY_LEN, "%s", key);
	state_apps[state_app_count].workspace = workspace;
	state_app_count++;
}

/* Returns the app id used as the persistence key for a view, or NULL. */
static const char *state_view_key(struct arvit_view *view) {
	if (view == NULL) {
		return NULL;
	}
	if (view->type == ARVIT_VIEW_XDG && view->xdg_toplevel != NULL &&
			view->xdg_toplevel->app_id != NULL) {
		return view->xdg_toplevel->app_id;
	}
	return NULL;
}

/* ------------------------------------------------------------------ */

/* Collects the live view -> workspace mapping, replacing what was loaded. */
static void state_collect(struct arvit_server *server) {
	state_app_count = 0;
	struct arvit_view *view;
	wl_list_for_each(view, &server->views, link) {
		if (!view->mapped || view_is_desktop(view) || view_is_night_light(view)) {
			continue;
		}
		const char *key = state_view_key(view);
		if (key != NULL) {
			state_record_workspace(key, view->workspace);
		}
	}
}

bool state_save(struct arvit_server *server) {
	if (server == NULL) {
		return false;
	}
	if (state_path[0] == '\0' && !state_resolve_path()) {
		return false;
	}
	if (!state_ensure_dir()) {
		return false;
	}

	state_collect(server);

	/*
	 * Written via a temporary file and renamed, so a crash mid-write cannot
	 * leave a half-written state file that loses every workspace assignment.
	 */
	char tmp[STATE_PATH_LEN + 8];
	snprintf(tmp, sizeof(tmp), "%s.tmp", state_path);
	FILE *f = fopen(tmp, "w");
	if (f == NULL) {
		wlr_log(WLR_ERROR, "state: cannot open %s for writing: %s",
			tmp, strerror(errno));
		return false;
	}

	fprintf(f, "active=%d\n", server->active_workspace);
	for (int i = 0; i < state_app_count; i++) {
		fprintf(f, "app=%s=%d\n", state_apps[i].key,
			state_apps[i].workspace);
	}

	if (fclose(f) != 0 || rename(tmp, state_path) != 0) {
		wlr_log(WLR_ERROR, "state: failed to commit %s: %s",
			state_path, strerror(errno));
		unlink(tmp);
		return false;
	}
	return true;
}

/* Must run before any view is mapped. */
void state_init(struct arvit_server *server) {
	state_app_count = 0;
	if (!state_resolve_path()) {
		return;
	}
	FILE *f = fopen(state_path, "r");
	if (f == NULL) {
		return;
	}

	char line[STATE_KEY_LEN + 32];
	while (fgets(line, sizeof(line), f) != NULL) {
		size_t len = strlen(line);
		while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) {
			line[--len] = '\0';
		}
		if (len == 0 || line[0] == '#') {
			continue;
		}
		if (strncmp(line, "active=", 7) == 0) {
			server->active_workspace =
				workspace_clamp(atoi(line + 7));
		} else if (strncmp(line, "app=", 4) == 0) {
			char *key = line + 4;
			char *sep = strrchr(key, '=');
			if (sep != NULL && sep != key) {
				*sep = '\0';
				state_record_workspace(key,
					workspace_clamp(atoi(sep + 1)));
			}
		}
	}
	fclose(f);

	wlr_log(WLR_INFO, "state: restored workspace %d with %d app "
		"assignment(s) from %s", server->active_workspace,
		state_app_count, state_path);
}

/* Persists the session just before the compositor exits. */
void state_save_atexit(struct arvit_server *server) {
	state_save(server);
}
