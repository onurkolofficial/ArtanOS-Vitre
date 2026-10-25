#!/usr/bin/env bash
# Artan Linux / Vitre Desktop - Nested Autostart inside Arvit
set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$REPO_DIR:$PYTHONPATH"
export XDG_CURRENT_DESKTOP=Vitre
export XDG_SESSION_DESKTOP=Vitre
export XDG_SESSION_TYPE="wayland"
export QT_QPA_PLATFORM="wayland;xcb"
unset QT_WAYLAND_DISABLE_WINDOWDECORATION
export QT_WAYLAND_DECORATION="${QT_WAYLAND_DECORATION:-adwaita}"
export XCURSOR_THEME="${XCURSOR_THEME:-vitre_white_glass_24}"
export XCURSOR_SIZE="${XCURSOR_SIZE:-24}"
export XCURSOR_PATH="${HOME}/.local/share/icons:${HOME}/.icons:/usr/share/icons"
export QT_USE_PORTAL=1
export QT_QPA_PLATFORMTHEME="qt6ct"
export GTK_USE_PORTAL=1

# Host WSLg X11 (:0) ekranının iç içe oturuma sızmasını önle (pencerelerin Windows'a kaçmaması için)
unset DISPLAY

# Chromium, Chrome, Electron ve Web tarayıcılarının Arvit Wayland ortamında yerel açılmasını sağla
export OZONE_PLATFORM="wayland"
export ELECTRON_OZONE_PLATFORM_HINT="wayland"
export CHROME_OZONE_PLATFORM_HINT="wayland"
export NIXOS_OZONE_WL="1"
export MOZ_ENABLE_WAYLAND="1"
export GDK_BACKEND="wayland,x11"
export SDL_VIDEODRIVER="wayland,x11"
export CLUTTER_BACKEND="wayland"

# Global font ayarı
gsettings set org.gnome.desktop.interface font-name 'Inter 10' 2>/dev/null || true

# Vitre yapılandırmasındaki aktif temayı (dark/light) kompozitör, GTK ve Qt'ye senkronize et
python3 -c "
try:
    from src.vitre_shell.core.config import config
    from src.vitre_shell.services.theme_sync import sync_system_theme
    mode = config.get('theme.mode', 'dark')
    sync_system_theme(mode)
except Exception as e:
    print('Initial theme sync fallback:', e)
" 2>/dev/null || true

echo "[nested_autostart] Arvit inner WAYLAND_DISPLAY=$WAYLAND_DISPLAY, socket=$XDG_RUNTIME_DIR/arvit.sock"

# Launch Vitre Desktop Shell
exec python3 "$REPO_DIR/src/vitre_shell/main.py" "$@"
