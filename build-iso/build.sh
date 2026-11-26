#!/usr/bin/env bash
# ==============================================================================
# ArtanOS - Debian Live ISO Automated Build Script
# Creates a bootable hybrid ISO image containing ArtanOS & Vitre Desktop Environment
# ==============================================================================

set -e

DISTRO_NAME="ArtanOS"
DEBIAN_CODENAME="trixie"
ARCH="amd64"
LOCALE="multilang"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
OUTPUT_DIR="$SCRIPT_DIR/output"

DISTRO_VERSION="${DISTRO_VERSION:-1.0.0.202611}"

echo "============================================================"
echo "  🚀 $DISTRO_NAME $DISTRO_VERSION Live ISO İnşa Süreci Başlatılıyor"
echo "  Taban: Debian $DEBIAN_CODENAME ($ARCH) | Masaüstü: Vitre DE"
echo "============================================================"

# Ensure root privileges
if [ "$EUID" -ne 0 ]; then
  echo "[-] Hata: ISO oluşturmak için root yetkileri gereklidir (sudo ./build.sh)."
  exit 1
fi

# Clean command
if [ "$1" = "clean" ] || [ "$1" = "--clean" ]; then
  echo "[+] Eski derleme ve chroot kalıntıları temizleniyor..."
  for work_path in "/var/tmp/artan-iso-work" "/tmp/artan-iso-work" "$SCRIPT_DIR/work"; do
    if [ -d "$work_path" ]; then
      cd "$work_path" && lb clean --purge 2>/dev/null || true
      rm -rf "$work_path"
    fi
  done
  if [ -n "$SUDO_USER" ]; then
    chown -R "$SUDO_USER:$SUDO_USER" "$OUTPUT_DIR" "$PROJECT_ROOT/dist" "$PROJECT_ROOT/build" 2>/dev/null || true
  fi
  echo "[+] Temizleme tamamlandı."
  exit 0
fi

# Determine Build Directory
BUILD_DIR="/var/tmp/artan-iso-work"
echo "[+] Çalışma dizini: $BUILD_DIR (Yerel Linux ext4)"

# Check and install required build tools
REQUIRED_TOOLS=("lb" "debootstrap" "xorriso" "squashfs-tools" "gpgv" "gpg")
MISSING_TOOLS=()
for tool in "${REQUIRED_TOOLS[@]}"; do
  if ! command -v "$tool" &> /dev/null; then
    MISSING_TOOLS+=("$tool")
  fi
done

if [ ${#MISSING_TOOLS[@]} -gt 0 ]; then
  echo "[!] Gerekli araçlar eksik: ${MISSING_TOOLS[*]}"
  echo "[+] Paketler yükleniyor: apt-get update && apt-get install -y live-build debootstrap xorriso squashfs-tools gpgv gnupg debian-archive-keyring ca-certificates"
  apt-get update && apt-get install -y live-build debootstrap xorriso squashfs-tools gpgv gnupg debian-archive-keyring ca-certificates
fi

# Clean previous build dir if exists
if [ -d "$BUILD_DIR" ]; then
  echo "[+] Önceki derleme alanı temizleniyor..."
  cd "$BUILD_DIR" && lb clean --purge 2>/dev/null || true
  rm -rf "$BUILD_DIR"
fi

# Create clean build workspace and output dir
mkdir -p "$BUILD_DIR" "$OUTPUT_DIR"
cd "$BUILD_DIR"

# Compile latest translations if compiler script is available
if [ -f "$PROJECT_ROOT/scripts/compile_locales.py" ]; then
  echo "[+] Dil çeviri katalogları (.mo/.po) derleniyor..."
  python3 "$PROJECT_ROOT/scripts/compile_locales.py" 2>/dev/null || true
fi

echo "[+] live-build yapılandırması hazırlanıyor..."
lb config \
  --distribution "$DEBIAN_CODENAME" \
  --architecture "$ARCH" \
  --archive-areas "main contrib non-free non-free-firmware" \
  --mirror-bootstrap "http://deb.debian.org/debian/" \
  --mirror-binary "http://deb.debian.org/debian/" \
  --debootstrap-options "--include=apt,ca-certificates,gnupg,gpgv,debian-archive-keyring" \
  --keyring-packages "debian-archive-keyring" \
  --bootappend-live "boot=live components quiet splash plymouth.ignore-serial-consoles plymouth.theme=artan username=artan hostname=artan locales=tr_TR.UTF-8 keyboard-layouts=tr" \
  --apt-source-archives false \
  --apt-recommends false \
  --bootloader "grub-pc,grub-efi" \
  --iso-application "ArtanOS" \
  --iso-publisher "ArtanOS Core Team" \
  --iso-volume "ArtanOS" \
  --memtest "memtest86+" \
  --win32-loader false

# Copy package lists (Clean CRLF, comments and empty lines)
echo "[+] Paket listesi temizleniyor ve hazırlanıyor..."
mkdir -p config/package-lists
tr -d '\r' < "$SCRIPT_DIR/package-list.chroot" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' | grep -v '^#' | grep -v '^$' > config/package-lists/artan.list.chroot

# Copy Custom ArtanOS Bootloaders
echo "[+] ArtanOS Özel GRUB2 Başlatıcı Yapılandırması ekleniyor..."
mkdir -p config/bootloaders
if [ -d "$PROJECT_ROOT/config/bootloaders" ]; then
  cp -r "$PROJECT_ROOT/config/bootloaders"/* config/bootloaders/ 2>/dev/null || true
fi

# Copy GRUB themes and configs into bootloaders, binary, and chroot overlays
mkdir -p config/bootloaders/grub-efi/themes/artan
mkdir -p config/bootloaders/grub-pc/themes/artan
mkdir -p config/includes.binary/boot/grub/themes/artan
mkdir -p config/includes.binary/themes/artan
mkdir -p config/includes.binary/boot/grub/fonts
mkdir -p config/includes.chroot/boot/grub/themes/artan
mkdir -p config/includes.chroot/usr/share/grub/themes/artan
mkdir -p config/includes.chroot/boot/grub/fonts

if [ -d "$PROJECT_ROOT/config/grub/themes/artan" ]; then
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/bootloaders/grub-efi/themes/artan/ 2>/dev/null || true
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/bootloaders/grub-pc/themes/artan/ 2>/dev/null || true
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/includes.binary/boot/grub/themes/artan/ 2>/dev/null || true
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/includes.binary/themes/artan/ 2>/dev/null || true
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/includes.chroot/boot/grub/themes/artan/ 2>/dev/null || true
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/includes.chroot/usr/share/grub/themes/artan/ 2>/dev/null || true
fi

if [ -f "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" ]; then
  cp "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" config/includes.binary/boot/grub/grub.cfg 2>/dev/null || true
  cp "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" config/includes.binary/boot/grub/config.cfg 2>/dev/null || true
  cp "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" config/includes.binary/boot/grub/live.cfg 2>/dev/null || true
fi

# Copy unicode.pf2 into all GRUB font paths
for font_loc in \
  "$PROJECT_ROOT/config/grub/themes/artan/unicode.pf2" \
  "$PROJECT_ROOT/config/bootloaders/grub-pc/unicode.pf2" \
  "/usr/share/grub/unicode.pf2" \
  "/boot/grub/fonts/unicode.pf2" \
  "/usr/share/grub2/unicode.pf2"; do
  if [ -f "$font_loc" ]; then
    cp "$font_loc" config/bootloaders/grub-efi/unicode.pf2 2>/dev/null || true
    cp "$font_loc" config/bootloaders/grub-pc/unicode.pf2 2>/dev/null || true
    cp "$font_loc" config/includes.binary/boot/grub/unicode.pf2 2>/dev/null || true
    cp "$font_loc" config/includes.binary/boot/grub/fonts/unicode.pf2 2>/dev/null || true
    cp "$font_loc" config/includes.binary/boot/grub/themes/artan/unicode.pf2 2>/dev/null || true
    cp "$font_loc" config/includes.chroot/boot/grub/unicode.pf2 2>/dev/null || true
    cp "$font_loc" config/includes.chroot/boot/grub/fonts/unicode.pf2 2>/dev/null || true
    cp "$font_loc" config/includes.chroot/boot/grub/themes/artan/unicode.pf2 2>/dev/null || true
    break
  fi
done

# Copy Vitre Desktop Environment and modular apps into chroot overlay
mkdir -p config/includes.chroot/usr/lib/artan
mkdir -p config/includes.chroot/usr/share/backgrounds/artan
mkdir -p config/includes.chroot/usr/share/wayland-sessions
mkdir -p config/includes.chroot/usr/share/applications
mkdir -p config/includes.chroot/usr/bin
mkdir -p config/includes.chroot/etc
mkdir -p config/includes.chroot/usr/lib
mkdir -p config/includes.chroot/etc/systemd/system/getty@tty1.service.d

# Ensure tty1 autologin drop-in is copied to chroot overlay
cat << 'EOF_GETTY_INC' > config/includes.chroot/etc/systemd/system/getty@tty1.service.d/autologin.conf
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin artan --noclear %I $TERM
Type=idle
EOF_GETTY_INC

echo "[+] Vitre Masaüstü Ortamı, Modüler Uygulamalar ve Duvar Kağıtları ekleniyor..."
cp -r "$PROJECT_ROOT/src" config/includes.chroot/usr/lib/artan/
cp -r "$PROJECT_ROOT/config" config/includes.chroot/usr/lib/artan/
cp -r "$PROJECT_ROOT/wallpapers"/* config/includes.chroot/usr/share/backgrounds/artan/
cp "$PROJECT_ROOT/config/xdg/vitre-session.desktop" config/includes.chroot/usr/share/wayland-sessions/
cp "$PROJECT_ROOT/config/wayland/vitre-session" config/includes.chroot/usr/bin/
chmod +x config/includes.chroot/usr/bin/vitre-session
chmod +x config/includes.chroot/usr/lib/artan/config/wayland/autostart 2>/dev/null || true

# Generate system-wide XDG configuration (Qt6ct, GTK 3.0, GTK 4.0 Vitre Themes) from Vitre UI
mkdir -p config/includes.chroot/etc/xdg
python3 -c "
import sys
sys.path.insert(0, '$PROJECT_ROOT')
from src.vitre_ui.styles import export_system_themes
from pathlib import Path
export_system_themes(Path('config/includes.chroot/etc/xdg'), mode='dark', is_system=True)
" 2>/dev/null || true

# Copy Vitre Cursor Themes into system-wide icon directories (/usr/share/icons)
echo "[+] Vitre İmleç Temaları (/usr/share/icons) ekleniyor..."
mkdir -p config/includes.chroot/usr/share/icons
if [ -d "$PROJECT_ROOT/config/cursors" ]; then
  cp -r "$PROJECT_ROOT/config/cursors"/* config/includes.chroot/usr/share/icons/
  # Create standard symlinks for size-independent and fallback lookups
  ln -sf vitre_dark_24 config/includes.chroot/usr/share/icons/vitre_dark
  ln -sf vitre_dark_24 config/includes.chroot/usr/share/icons/vitre_dark_28
  ln -sf vitre_light_24 config/includes.chroot/usr/share/icons/vitre_light
  ln -sf vitre_light_24 config/includes.chroot/usr/share/icons/vitre_light_28
  ln -sf vitre_white_glass_24 config/includes.chroot/usr/share/icons/vitre_white_glass
  ln -sf vitre_white_glass_24 config/includes.chroot/usr/share/icons/vitre_white_glass_28
  ln -sf vitre_black_glass_24 config/includes.chroot/usr/share/icons/vitre_black_glass
  ln -sf vitre_black_glass_24 config/includes.chroot/usr/share/icons/vitre_black_glass_28
  # Do NOT symlink 'default' directly because /usr/share/icons/default already exists
  # as a directory in Debian chroot (adwaita-icon-theme), which causes rsync error code 23
  # ('cannot delete non-empty directory / could not make way for new symlink').
  # Instead, configure default/index.theme properly as a directory.
  mkdir -p config/includes.chroot/usr/share/icons/default
  cat << 'EOF_DEF_CURSOR' > config/includes.chroot/usr/share/icons/default/index.theme
[Icon Theme]
Name=Default
Comment=Default Cursor Theme
Inherits=vitre_dark_24
EOF_DEF_CURSOR
fi

# Build Arvit compositor from source on the build host.
# Non-fatal: if the toolchain is missing, the ISO still works via
# sway/wayfire fallbacks (vitre-session tries arvit first).
echo "[+] Arvit bileştiricisi derleniyor..."
ARVIT_SRC="$PROJECT_ROOT/arvit"
ARVIT_BIN="$ARVIT_SRC/build/arvit"
if [ -d "$ARVIT_SRC" ] && command -v gcc >/dev/null 2>&1 && command -v meson >/dev/null 2>&1 && command -v ninja >/dev/null 2>&1; then
  if ! pkg-config --exists wlroots-0.18 2>/dev/null && ! pkg-config --exists wlroots 2>/dev/null; then
    echo "[!] wlroots geliştirme paketi yok, kurulması deneniyor (başarısız olursa atlanır)..."
    apt-get install -y libwlroots-0.18-dev libwayland-dev wayland-protocols libxkbcommon-dev libxcb1-dev libxcb-icccm4-dev 2>/dev/null || \
    apt-get install -y libwlroots-dev libwayland-dev wayland-protocols libxkbcommon-dev libxcb1-dev libxcb-icccm4-dev 2>/dev/null || true
  fi
  if (pkg-config --exists wlroots-0.18 2>/dev/null || pkg-config --exists wlroots 2>/dev/null); then
    if [ ! -f "$ARVIT_SRC/build/build.ninja" ]; then
      (cd "$ARVIT_SRC" && meson setup build 2>/dev/null) || true
    else
      (cd "$ARVIT_SRC" && meson setup build --reconfigure 2>/dev/null) || \
        (cd "$ARVIT_SRC" && meson setup build 2>/dev/null) || true
    fi
    (ninja -C "$ARVIT_SRC/build" 2>/dev/null) || echo "[!] Arvit derlenemedi."
  else
    echo "[!] wlroots bulunamadı, Arvit atlanıyor."
  fi
else
  echo "[!] gcc/meson/ninja yok, Arvit atlanıyor."
fi
if [ -x "$ARVIT_BIN" ]; then
  cp "$ARVIT_BIN" config/includes.chroot/usr/bin/arvit
  chmod +x config/includes.chroot/usr/bin/arvit
  echo "[+] Arvit ISO'ya eklendi: /usr/bin/arvit"
fi

# Copy compiled system locale catalogs
mkdir -p config/includes.chroot/usr/share/locale
if [ -d "$PROJECT_ROOT/usr/share/locale" ]; then
  echo "[+] Çok dilli sistem gettext katalogları (/usr/share/locale) ekleniyor..."
  cp -r "$PROJECT_ROOT/usr/share/locale"/* config/includes.chroot/usr/share/locale/ 2>/dev/null || true
fi

# Copy System Identification & Distro Branding
if [ -d "$PROJECT_ROOT/config/system" ]; then
  echo "[+] ArtanOS Sistem Kimliği (/etc/os-release, /etc/issue, hostname) ekleniyor..."
  cp "$PROJECT_ROOT/config/system/os-release" config/includes.chroot/usr/lib/os-release 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/os-release" config/includes.chroot/etc/os-release 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/lsb-release" config/includes.chroot/etc/lsb-release 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/issue" config/includes.chroot/etc/issue 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/issue.net" config/includes.chroot/etc/issue.net 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/hostname" config/includes.chroot/etc/hostname 2>/dev/null || true
fi

# Copy Arvit desktop session entry
if [ -f "$PROJECT_ROOT/config/xdg/arvit.desktop" ]; then
  cp "$PROJECT_ROOT/config/xdg/arvit.desktop" config/includes.chroot/usr/share/wayland-sessions/ 2>/dev/null || true
fi

# Copy application launchers and desktop entries
if [ -d "$PROJECT_ROOT/config/bin" ]; then
  cp -r "$PROJECT_ROOT/config/bin"/* config/includes.chroot/usr/bin/
  chmod +x config/includes.chroot/usr/bin/*
fi

if [ -d "$PROJECT_ROOT/config/xdg" ]; then
  cp -r "$PROJECT_ROOT/config/xdg"/*.desktop config/includes.chroot/usr/share/applications/ 2>/dev/null || true
fi

if [ -d "$PROJECT_ROOT/config/xdg/xdg-desktop-portal" ]; then
  mkdir -p config/includes.chroot/usr/share/xdg-desktop-portal
  cp -r "$PROJECT_ROOT/config/xdg/xdg-desktop-portal"/* config/includes.chroot/usr/share/xdg-desktop-portal/ 2>/dev/null || true
fi



# Copy ArtanOS GRUB Boot Theme & Custom Menu Generators
echo "[+] ArtanOS GRUB Başlatıcı Teması ve Menü Üreticileri ekleniyor..."
mkdir -p config/includes.chroot/boot/grub/themes/artan config/includes.chroot/usr/share/grub/themes/artan config/includes.chroot/etc/default/grub.d config/includes.chroot/etc/grub.d
if [ -d "$PROJECT_ROOT/config/grub/themes/artan" ]; then
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/includes.chroot/boot/grub/themes/artan/
  cp -r "$PROJECT_ROOT/config/grub/themes/artan"/* config/includes.chroot/usr/share/grub/themes/artan/
  cp "$PROJECT_ROOT/config/grub/artan-theme.cfg" config/includes.chroot/etc/default/grub.d/artan-theme.cfg
fi
if [ -d "$PROJECT_ROOT/config/grub/grub.d" ]; then
  cp -r "$PROJECT_ROOT/config/grub/grub.d"/* config/includes.chroot/etc/grub.d/
  chmod +x config/includes.chroot/etc/grub.d/* 2>/dev/null || true
fi

# Copy ArtanOS Plymouth Boot Splash Animation Theme & Daemon Config
echo "[+] ArtanOS Plymouth Önyükleme Animasyonu Teması ve Initramfs Yapılandırması ekleniyor..."
mkdir -p config/includes.chroot/usr/share/plymouth/themes/artan config/includes.chroot/etc/plymouth config/includes.chroot/etc/initramfs-tools/conf.d config/includes.chroot/etc/initramfs-tools/conf-hooks.d config/includes.chroot/etc/initramfs-tools/hooks
if [ -d "$PROJECT_ROOT/config/plymouth/artan" ]; then
  cp -r "$PROJECT_ROOT/config/plymouth/artan"/* config/includes.chroot/usr/share/plymouth/themes/artan/
fi
if [ -f "$PROJECT_ROOT/config/plymouth/plymouthd.conf" ]; then
  cp "$PROJECT_ROOT/config/plymouth/plymouthd.conf" config/includes.chroot/etc/plymouth/plymouthd.conf
fi
if [ -f "$PROJECT_ROOT/config/plymouth/artan-plymouth.initramfs-hook" ]; then
  cp "$PROJECT_ROOT/config/plymouth/artan-plymouth.initramfs-hook" config/includes.chroot/etc/initramfs-tools/hooks/artan-plymouth
  chmod +x config/includes.chroot/etc/initramfs-tools/hooks/artan-plymouth
fi

# Line ending normalization
if command -v sed >/dev/null 2>&1; then
  find config/includes.chroot/usr/share/plymouth/themes/artan -type f \( -name "*.plymouth" -o -name "*.script" \) -exec sed -i 's/\r$//' {} \; 2>/dev/null || true
  sed -i 's/\r$//' config/includes.chroot/etc/plymouth/plymouthd.conf 2>/dev/null || true
  sed -i 's/\r$//' config/includes.chroot/etc/initramfs-tools/hooks/artan-plymouth 2>/dev/null || true
fi

cat << 'EOF_PLY' > config/includes.chroot/etc/initramfs-tools/conf.d/plymouth
FRAMEBUFFER=y
SPLASH=true
EOF_PLY
cp config/includes.chroot/etc/initramfs-tools/conf.d/plymouth config/includes.chroot/etc/initramfs-tools/conf-hooks.d/plymouth

cat << 'EOF_MODS' >> config/includes.chroot/etc/initramfs-tools/modules
virtio-gpu
bochs-drm
vboxvideo
drm
drm_kms_helper
EOF_MODS

# Create live user autologin hook
mkdir -p config/hooks/live
cat << 'EOF' > config/hooks/live/99-artan-setup.chroot
#!/bin/sh
set -e
echo "ArtanOS chroot yapılandırılıyor..."

# Plymouth Configuration
mkdir -p /etc/initramfs-tools/conf.d /etc/initramfs-tools/conf-hooks.d /etc/initramfs-tools/hooks /etc/plymouth
cat << 'EOF_PLY_CHROOT' > /etc/initramfs-tools/conf.d/plymouth
FRAMEBUFFER=y
SPLASH=true
EOF_PLY_CHROOT
cp /etc/initramfs-tools/conf.d/plymouth /etc/initramfs-tools/conf-hooks.d/plymouth

cat << 'PLYMOUTH_CONF' > /etc/plymouth/plymouthd.conf
[Daemon]
Theme=artan
ShowDelay=0
DeviceTimeout=8
PLYMOUTH_CONF

if [ -f /sbin/plymouthd ] && [ ! -f /usr/sbin/plymouthd ]; then
  ln -s /sbin/plymouthd /usr/sbin/plymouthd 2>/dev/null || true
fi
if [ -f /usr/sbin/plymouthd ] && [ ! -f /sbin/plymouthd ]; then
  ln -s /usr/sbin/plymouthd /sbin/plymouthd 2>/dev/null || true
fi
if [ -f /bin/plymouth ] && [ ! -f /usr/bin/plymouth ]; then
  ln -s /bin/plymouth /usr/bin/plymouth 2>/dev/null || true
fi
if [ -f /usr/bin/plymouth ] && [ ! -f /bin/plymouth ]; then
  ln -s /usr/bin/plymouth /bin/plymouth 2>/dev/null || true
fi

if [ -f /etc/initramfs-tools/hooks/artan-plymouth ]; then
  chmod +x /etc/initramfs-tools/hooks/artan-plymouth
fi

if [ -f /usr/share/plymouth/themes/artan/artan.plymouth ]; then
  update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/artan/artan.plymouth 200 2>/dev/null || true
  update-alternatives --set default.plymouth /usr/share/plymouth/themes/artan/artan.plymouth 2>/dev/null || true
fi

if command -v plymouth-set-default-theme >/dev/null 2>&1; then
  plymouth-set-default-theme -R artan 2>/dev/null || plymouth-set-default-theme artan 2>/dev/null || true
fi

if command -v update-initramfs >/dev/null 2>&1; then
  echo "[+] Plymouth teması ve plymouthd initramfs içine paketleniyor..."
  update-initramfs -u -k all 2>/dev/null || true
fi

# Locale configuration (Turkish default + multi-language UTF-8 generation)
if [ -f /etc/locale.gen ]; then
  echo "[+] Sistem yerel ayarları (locales) yapılandırılıyor..."
  sed -i 's/^# *\(en_US.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(tr_TR.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(de_DE.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(fr_FR.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(ru_RU.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(ar_SA.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(zh_CN.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(ja_JP.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(es_ES.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(pt_PT.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(pl_PL.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  sed -i 's/^# *\(fa_IR.UTF-8 UTF-8\)/\1/' /etc/locale.gen
  locale-gen 2>/dev/null || true
fi
mkdir -p /etc/default
echo "LANG=tr_TR.UTF-8" > /etc/default/locale

# Hostname setup
echo "artan" > /etc/hostname
if ! grep -q "127.0.1.1 artan" /etc/hosts 2>/dev/null; then
  echo "127.0.1.1 artan" >> /etc/hosts
fi

if [ -f /usr/lib/os-release ]; then
  cp /usr/lib/os-release /etc/os-release 2>/dev/null || true
fi

# Activate ArtanOS GRUB menu generator (10_artan_linux) and disable default Debian 10_linux
if [ -f /etc/grub.d/10_artan_linux ]; then
  chmod +x /etc/grub.d/10_artan_linux 2>/dev/null || true
  chmod -x /etc/grub.d/10_linux /etc/grub.d/20_linux_xen /etc/grub.d/20_memtest86+ 2>/dev/null || true
fi
if [ -f /usr/bin/artan-snapshot ]; then
  chmod +x /usr/bin/artan-snapshot 2>/dev/null || true
fi

# Strip unwanted apps pulled in as dependencies/recommends:
# - KDE System Settings (systemsettings / kdesystemsettings / plasma-systemsettings)
# - Debian Calamares installer (ileride kendi yükleyicimiz gelecek)
# - Volume Control (pavucontrol — ses Vitre üzerinden yönetiliyor)
echo "[+] Gereksiz uygulamalar temizleniyor (systemsettings, calamares, pavucontrol)..."
apt-get purge -y \
  systemsettings kdesystemsettings plasma-systemsettings \
  calamares calamares-settings-debian calamares-settings-* \
  pavucontrol \
  2>/dev/null || true
apt-get autoremove --purge -y 2>/dev/null || true
rm -f /usr/share/applications/org.kde.systemsettings.desktop \
  /usr/share/applications/systemsettings.desktop \
  /usr/share/applications/kdesystemsettings.desktop \
  /usr/share/applications/calamares*.desktop \
  /usr/share/applications/org.pulseaudio.pavucontrol.desktop \
  /usr/share/applications/pavucontrol*.desktop 2>/dev/null || true

# Configure systemd getty auto-login for tty1 (boot directly to desktop)
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat << 'EOF_AUTOLOGIN' > /etc/systemd/system/getty@tty1.service.d/autologin.conf
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin artan --noclear %I $TERM
Type=idle
EOF_AUTOLOGIN

# Enable seatd service for unprivileged Wayland DRM/KMS session access
if command -v systemctl >/dev/null 2>&1; then
  systemctl enable seatd.service 2>/dev/null || true
fi

# Create default live user 'artan'
if ! id -u artan >/dev/null 2>&1; then
  useradd -m -s /bin/bash -G sudo,audio,video,render,input,plugdev,netdev -p "" artan
fi
usermod -aG sudo,audio,video,render,input,plugdev,netdev,_seatd,seat artan 2>/dev/null || true
passwd -d artan 2>/dev/null || true
mkdir -p /etc/sudoers.d
echo "artan ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/artan
chmod 0440 /etc/sudoers.d/artan

mkdir -p /home/artan
cat > /home/artan/.bash_profile << 'PROFILE'
# ArtanOS - Vitre Desktop Autostart
if [ -z "$WAYLAND_DISPLAY" ] && [ -z "$DISPLAY" ]; then
  if [ "$(tty)" = "/dev/tty1" ]; then
    _c=$(cat /tmp/.vitre-session-crashes 2>/dev/null || echo 0)
    if [ "$_c" -ge 3 ]; then
      echo "[ArtanOS] Oturum baslatilamadi. Hata kaydi: cat /tmp/vitre-session.log"
      echo "Elle baslatmak icin: /usr/bin/vitre-session"
    else
      echo $((_c+1)) > /tmp/.vitre-session-crashes
      /usr/bin/vitre-session
    fi
  fi
fi
PROFILE
chown artan:artan /home/artan/.bash_profile
chmod 644 /home/artan/.bash_profile

# Configure Default System and User Cursor Theme
if [ -d /usr/share/icons/vitre_dark_24 ]; then
  mkdir -p /usr/share/icons/default /home/artan/.icons/default /home/artan/.local/share/icons
  cat << 'EOF_CURSOR' > /usr/share/icons/default/index.theme
[Icon Theme]
Name=Default
Comment=Default Cursor Theme
Inherits=vitre_dark_24
EOF_CURSOR
  cat << 'EOF_USER_CURSOR' > /home/artan/.icons/default/index.theme
[Icon Theme]
Name=Default
Comment=Default Cursor Theme
Inherits=vitre_dark_24
EOF_USER_CURSOR
  for cdir in /usr/share/icons/vitre_*; do
    [ -d "$cdir" ] || continue
    ln -sfn "$cdir" "/home/artan/.local/share/icons/$(basename "$cdir")" 2>/dev/null || true
  done
  chown -R artan:artan /home/artan/.icons /home/artan/.local 2>/dev/null || true
fi

# Ensure archive helper libraries are ready
python3 -c "import rarfile, py7zr, pycdlib, pyzipper" 2>/dev/null || {
  python3 -m pip install --break-system-packages rarfile py7zr pycdlib pyzipper 2>/dev/null || true
}
EOF
chmod +x config/hooks/live/99-artan-setup.chroot

# Binary kernel symlinks hook
cat << 'EOF' > config/hooks/live/01-kernel-symlinks.binary
#!/bin/sh
set -e
echo "[+] Binary Hook: Live çekirdek ve initrd sembolik bağları oluşturuluyor..."
if [ -d binary/live ]; then
  for k in binary/live/vmlinuz-*; do
    if [ -f "$k" ]; then
      ln -sf "$(basename "$k")" binary/live/vmlinuz 2>/dev/null || cp "$k" binary/live/vmlinuz 2>/dev/null || true
      break
    fi
  done
  for i in binary/live/initrd.img-*; do
    if [ -f "$i" ]; then
      ln -sf "$(basename "$i")" binary/live/initrd.img 2>/dev/null || cp "$i" binary/live/initrd.img 2>/dev/null || true
      break
    fi
  done
fi
EOF
chmod +x config/hooks/live/01-kernel-symlinks.binary

# Universal CRLF normalization on text/script files only (NEVER touch binary files like PNG, JPG, PF2)
echo "[+] Yapılandırma ve kanca dosyalarının satır sonları (CRLF -> LF) normalize ediliyor..."
find config/ -type f \( \
  -name "*.sh" -o -name "*.cfg" -o -name "*.txt" -o -name "*.desktop" \
  -o -name "*.conf" -o -name "*.service" -o -name "*.xml" -o -name "*.ini" \
  -o -name "*.json" -o -name "*.py" -o -name "*.chroot" -o -name "*.list" \
  -o -name "*.binary" -o -name "*.script" -o -name "*.plymouth" \
  -o -name "autostart" -o -name "environment" -o -name "os-release" \
  -o -name "lsb-release" -o -name "issue" -o -name "hostname" \
  -o -name "vitre-*" -o -name "artan-*" -o -name "*_artan_*" \
\) -exec sed -i 's/\r$//' {} + 2>/dev/null || true

# Fix WSL/NTFS artifact issues: strip extended attributes and remove broken symlinks
# When cp -r copies files from /mnt/c/ (NTFS via WSL), 9P bridge may attach
# xattrs that cause rsync (used internally by live-build) to fail with code 23.
echo "[+] WSL/NTFS xattr ve kırık symlink temizliği yapılıyor..."
find config/includes.chroot -type f -exec setfattr -x user.DOSATTRIB {} \; 2>/dev/null || true
find config/includes.chroot -type f -exec setfattr -x security.selinux {} \; 2>/dev/null || true
find config/includes.chroot -xtype l -delete 2>/dev/null || true

echo "[+] ISO İmajı Derleniyor (Bu işlem internet hızınıza bağlı olarak birkaç dakika sürebilir)..."
lb build

# Find and move generated ISO to output directory
ISO_FILE=$(ls -1 live-image-*.iso 2>/dev/null | head -n 1)
if [ -n "$ISO_FILE" ] && [ -f "$ISO_FILE" ]; then
  TARGET_ISO="$OUTPUT_DIR/${DISTRO_NAME}-${DISTRO_VERSION}-${LOCALE}-${ARCH}.iso"
  mkdir -p "$OUTPUT_DIR"

  COPIED=0
  if mv "$ISO_FILE" "$TARGET_ISO" 2>/dev/null; then
    COPIED=1
  elif cp "$ISO_FILE" "$TARGET_ISO" 2>/dev/null; then
    COPIED=1
  elif dd if="$ISO_FILE" of="$TARGET_ISO" bs=4M conv=fdatasync status=progress 2>/dev/null; then
    COPIED=1
  fi

  if [ "$COPIED" -eq 1 ] && [ -s "$TARGET_ISO" ]; then
    echo "============================================================"
    echo "  ✅ Başarılı! Boot edilebilir ISO hazırlandı:"
    echo "  📁 $TARGET_ISO"
    echo "  📦 Boyut: $(du -h "$TARGET_ISO" | cut -f1)"
    echo "============================================================"
    echo "[+] Geçici çalışma alanı temizleniyor..."
    cd "$SCRIPT_DIR" && rm -rf "$BUILD_DIR"
    if [ -n "$SUDO_USER" ]; then
      chown -R "$SUDO_USER:$SUDO_USER" "$OUTPUT_DIR" "$PROJECT_ROOT/dist" "$PROJECT_ROOT/build" 2>/dev/null || true
    fi
    exit 0
  else
    echo "[-] Hata: ISO kopyalanamadı."
    exit 1
  fi
else
  echo "[-] Hata: ISO derleme çıktısı üretilemedi."
  exit 1
fi
