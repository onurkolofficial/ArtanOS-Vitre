#!/usr/bin/env bash
# ==============================================================================
# Artan Linux / Vitre Desktop - WSLg Nested Canlı Geliştirme Oturumu
#
# Windows 11 üzerinde WSL2 + WSLg kullanarak Arvit Wayland Kompozitörü ve
# Vitre Shell ortamını (Dock, Üst Bar, Uygulamalar, Alt+Tab, Frosted Blur)
# tek bir komutla iç içe (nested) pencere olarak çalıştırır.
# ==============================================================================

set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "============================================================"
echo "  Artan Linux / Vitre Desktop - WSLg Canlı Test Oturumu"
echo "============================================================"

# 1. WSLg Runtime ve Çevre Değişkenleri
USER_ID="$(id -u)"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$USER_ID}"
mkdir -p "$XDG_RUNTIME_DIR" 2>/dev/null || export XDG_RUNTIME_DIR="/tmp/run-$USER_ID"
mkdir -p "$XDG_RUNTIME_DIR" 2>/dev/null || true

# WSLg Wayland soketi (/mnt/wslg/runtime-dir/wayland-0) bağlantısı
if [ -S "/mnt/wslg/runtime-dir/wayland-0" ] && [ ! -e "$XDG_RUNTIME_DIR/wayland-0" ]; then
    ln -sfn /mnt/wslg/runtime-dir/wayland-0 "$XDG_RUNTIME_DIR/wayland-0" 2>/dev/null || true
fi

export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}"
export DISPLAY="${DISPLAY:-:0}"

# 2. Vitre Tema & Cursor Yapılandırmasını Hazırla
echo "-> Vitre temaları (Qt6, GTK, İmleç) kontrol ediliyor..."
mkdir -p "$HOME/.local/share/icons" "$HOME/.config"
for theme in vitre_dark_24 vitre_dark_48 vitre_light_24 vitre_light_48 \
             vitre_white_glass_24 vitre_white_glass_48 vitre_black_glass_24 vitre_black_glass_48; do
    if [ -d "$REPO_DIR/config/cursors/$theme" ] && [ ! -e "$HOME/.local/share/icons/$theme" ]; then
        ln -sfn "$REPO_DIR/config/cursors/$theme" "$HOME/.local/share/icons/$theme" 2>/dev/null || true
    fi
done

# Qt6 & GTK Vitre Temalarını doğrudan Vitre UI stillerinden senkronize et
python3 -c "
import sys
sys.path.insert(0, '$REPO_DIR')
from src.vitre_ui.styles import export_system_themes
export_system_themes(mode='dark')
" 2>/dev/null || true


# Chrome / Chromium Wayland bayraklarını yapılandır
echo "--ozone-platform=wayland" > "$HOME/.config/chrome-flags.conf" 2>/dev/null || true
echo "--enable-features=WaylandWindowDecorations" >> "$HOME/.config/chrome-flags.conf" 2>/dev/null || true
cp "$HOME/.config/chrome-flags.conf" "$HOME/.config/google-chrome-flags.conf" 2>/dev/null || true

# 3. Arvit Derlemesi (güncel kodu bağla)
if [ -f "$REPO_DIR/arvit/build/build.ninja" ]; then
    ninja -C "$REPO_DIR/arvit/build"
elif [ ! -f "$REPO_DIR/arvit/build/arvit" ]; then
    echo "-> Arvit kompozitör derleniyor..."
    python3 "$REPO_DIR/scripts/build_arvit.py" --build-only
fi

# 4. Eski oturum artıklarını temizle
rm -f "$XDG_RUNTIME_DIR/arvit.sock" "/tmp/arvit.sock" 2>/dev/null || true
rm -f "$XDG_RUNTIME_DIR"/wayland-[1-9]* 2>/dev/null || true

chmod +x "$REPO_DIR/scripts/nested_autostart.sh"

cleanup() {
    echo ""
    echo "-> Oturum sonlandırılıyor, temizlik yapılıyor..."
    pkill -P $$ 2>/dev/null || true
    rm -f "$XDG_RUNTIME_DIR/arvit.sock" "/tmp/arvit.sock" 2>/dev/null || true
    rm -f "$XDG_RUNTIME_DIR"/wayland-[1-9]* 2>/dev/null || true
    echo "-> Bitti."
}
trap cleanup EXIT INT TERM

# 5. Arvit'i WSLg üzerinde nested olarak başlat
echo "-> Arvit kompozitörü başlatılıyor (Host: $WAYLAND_DISPLAY)..."
echo "-> 💡 İpucu: Windows Alt+Tab'ı yakaladığında Vitre menüsünü 'Ctrl+Tab' veya 'F6' ile açabilirsiniz."
echo "-> Çıkmak için pencereyi kapatın veya bu terminalde Ctrl+C tuşlayın."
echo "------------------------------------------------------------"

chmod +x "$REPO_DIR/arvit/build/arvit"
exec "$REPO_DIR/arvit/build/arvit" -s "$REPO_DIR/scripts/nested_autostart.sh"
