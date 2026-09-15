#!/bin/sh
# fix_cursor_symlinks.sh — Fix empty cursor files with proper symlinks.
#
# XCursor themes use symlinks to alias cursor names to their canonical
# cursor file. These symlinks were lost (became 0-byte files) likely
# due to Git on Windows not preserving symlinks.
#
# Usage: ./fix_cursor_symlinks.sh [cursor_theme_dir ...]
#   If no arguments given, fixes all vitre_* themes under config/cursors/

set -e

# Standard XCursor symlink mapping: alias -> canonical cursor file
fix_one_dir() {
    _dir="$1/cursors"
    [ -d "$_dir" ] || return 0

    echo "Fixing: $_dir"

    # Map of alias -> target (canonical cursor that has the actual data)
    # Each line: alias:target
    _links="
default:left_ptr
pointer:hand2
grab:openhand
grabbing:closedhand
text:xterm
help:whats_this
move:fleur
progress:left_ptr_watch
wait:left_ptr_watch
no-drop:not-allowed
col-resize:sb_h_double_arrow
row-resize:sb_v_double_arrow
size_hor:sb_h_double_arrow
size_ver:sb_v_double_arrow
size_bdiag:nesw-resize
size_fdiag:nwse-resize
vertical-text:xterm
"

    for _entry in $_links; do
        [ -z "$_entry" ] && continue
        _alias="${_entry%%:*}"
        _target="${_entry#*:}"

        # Only fix if target exists and alias is missing or empty
        if [ -f "$_dir/$_target" ] && [ -s "$_dir/$_target" ]; then
            if [ ! -s "$_dir/$_alias" ]; then
                rm -f "$_dir/$_alias"
                ln -sf "$_target" "$_dir/$_alias"
                echo "  $_alias -> $_target (fixed)"
            fi
        else
            echo "  WARNING: target '$_target' missing or empty, skipping '$_alias'"
        fi
    done
}

# If arguments given, fix those directories
if [ $# -gt 0 ]; then
    for d in "$@"; do
        fix_one_dir "$d"
    done
    exit 0
fi

# Otherwise, find and fix all vitre_* theme dirs under config/cursors/
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CURSORS_DIR="$(cd "$SCRIPT_DIR/../config/cursors" 2>/dev/null && pwd)" || true

if [ -z "$CURSORS_DIR" ] || [ ! -d "$CURSORS_DIR" ]; then
    echo "Error: Cannot find config/cursors/ directory"
    exit 1
fi

for theme_dir in "$CURSORS_DIR"/vitre_*/; do
    [ -d "$theme_dir" ] || continue
    fix_one_dir "$theme_dir"
done

echo "Done."
