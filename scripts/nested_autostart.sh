#!/usr/bin/env bash
# Artan Linux / Vitre Desktop - Nested Autostart inside Arvit
set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$REPO_DIR:$PYTHONPATH"
export XDG_CURRENT_DESKTOP=Vitre
export XDG_SESSION_DESKTOP=Vitre
export QT_QPA_PLATFORM="wayland;xcb"
export QT_WAYLAND_DISABLE_WINDOWDECORATION=1
export XCURSOR_THEME="${XCURSOR_THEME:-vitre_dark}"
export XCURSOR_SIZE="${XCURSOR_SIZE:-24}"

echo "[nested_autostart] Arvit inner WAYLAND_DISPLAY=$WAYLAND_DISPLAY, socket=$XDG_RUNTIME_DIR/arvit.sock"

# Launch Vitre Desktop Shell
exec python3 "$REPO_DIR/src/vitre_shell/main.py" "$@"
