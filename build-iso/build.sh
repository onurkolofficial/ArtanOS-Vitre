#!/usr/bin/env bash
# ==============================================================================
# LinOS Linux - Debian Live ISO Automated Build Script
# Creates a bootable hybrid ISO image containing LinOS Custom Desktop Environment
# ==============================================================================

set -e

DISTRO_NAME="LinOS"
DEBIAN_CODENAME="trixie"
ARCH="amd64"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
OUTPUT_DIR="$SCRIPT_DIR/output"

DISTRO_VERSION="${DISTRO_VERSION:-1.0.0.202609}"

echo "============================================================"
echo "  🚀 $DISTRO_NAME $DISTRO_VERSION Live ISO İnşa Süreci Başlatılıyor"
echo "  Taban: Debian $DEBIAN_CODENAME ($ARCH)"
echo "============================================================"

# Ensure root privileges
if [ "$EUID" -ne 0 ]; then
  echo "[-] Hata: ISO oluşturmak için root yetkileri gereklidir (sudo ./build.sh)."
  exit 1
fi

# Clean command
if [ "$1" = "clean" ] || [ "$1" = "--clean" ]; then
  echo "[+] Eski derleme ve chroot kalıntıları temizleniyor..."
  for work_path in "/var/tmp/linos-iso-work" "/tmp/linos-iso-work" "$SCRIPT_DIR/work"; do
    if [ -d "$work_path" ]; then
      cd "$work_path" && lb clean --purge 2>/dev/null || true
      rm -rf "$work_path"
    fi
  done
  echo "[+] Temizleme tamamlandı."
  exit 0
fi

# Determine Build Directory
# IMPORTANT:
# 1) Windows mounts (/mnt/c/...) lack Linux mknod/device nodes, causing "tar failed" errors.
# 2) In WSL, /tmp is mounted as tmpfs with 'nodev' flag, blocking /dev/null and causing apt-key permission errors.
# Therefore, we build in /var/tmp/linos-iso-work (native ext4 rootfs with full dev node support).
BUILD_DIR="/var/tmp/linos-iso-work"
echo "[+] Çalışma dizini: $BUILD_DIR (Yerel Linux ext4)"

# Check and install required build tools (including gpgv & gnupg for repository signature verification)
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

echo "[+] live-build yapılandırması hazırlanıyor..."
lb config \
  --distribution "$DEBIAN_CODENAME" \
  --architecture "$ARCH" \
  --archive-areas "main contrib non-free non-free-firmware" \
  --mirror-bootstrap "http://deb.debian.org/debian/" \
  --mirror-binary "http://deb.debian.org/debian/" \
  --debootstrap-options "--include=apt,ca-certificates,gnupg,gpgv,debian-archive-keyring" \
  --keyring-packages "debian-archive-keyring" \
  --bootappend-live "boot=live components quiet splash username=linos hostname=linos" \
  --apt-source-archives false \
  --bootloader "grub-pc,grub-efi" \
  --iso-application "$DISTRO_NAME Linux" \
  --iso-publisher "$DISTRO_NAME Team" \
  --iso-volume "$DISTRO_NAME-$DISTRO_VERSION-$ARCH" \
  --memtest "memtest86+" \
  --win32-loader false

# Copy package lists
mkdir -p config/package-lists
cp "$SCRIPT_DIR/package-list.chroot" config/package-lists/linos.list.chroot

# Copy Custom LinOS Bootloaders (Unified GRUB-PC & GRUB-EFI with wallpaper_3 & LinOS branding)
echo "[+] LinOS Özel GRUB2 Başlatıcı Yapılandırması ekleniyor..."
mkdir -p config/bootloaders
if [ -d "$PROJECT_ROOT/config/bootloaders" ]; then
  cp -r "$PROJECT_ROOT/config/bootloaders"/* config/bootloaders/ 2>/dev/null || true
fi

# Copy GRUB themes and configs into binary and chroot overlays
mkdir -p config/includes.binary/boot/grub/themes/linos
mkdir -p config/includes.binary/boot/grub/fonts
mkdir -p config/includes.chroot/boot/grub/themes/linos
mkdir -p config/includes.chroot/boot/grub/fonts

if [ -d "$PROJECT_ROOT/config/grub/themes/linos" ]; then
  cp -r "$PROJECT_ROOT/config/grub/themes/linos"/* config/includes.binary/boot/grub/themes/linos/ 2>/dev/null || true
  cp -r "$PROJECT_ROOT/config/grub/themes/linos"/* config/includes.chroot/boot/grub/themes/linos/ 2>/dev/null || true
fi

if [ -f "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" ]; then
  cp "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" config/includes.binary/boot/grub/grub.cfg 2>/dev/null || true
  cp "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" config/includes.binary/boot/grub/config.cfg 2>/dev/null || true
  cp "$PROJECT_ROOT/config/bootloaders/grub-pc/grub.cfg" config/includes.binary/boot/grub/live.cfg 2>/dev/null || true
fi

# Copy unicode.pf2 from build host if available
for font_loc in /usr/share/grub/unicode.pf2 /boot/grub/fonts/unicode.pf2 /usr/share/grub2/unicode.pf2; do
  if [ -f "$font_loc" ]; then
    cp "$font_loc" config/includes.binary/boot/grub/fonts/ 2>/dev/null || true
    cp "$font_loc" config/includes.binary/boot/grub/themes/linos/ 2>/dev/null || true
    cp "$font_loc" config/includes.chroot/boot/grub/fonts/ 2>/dev/null || true
    cp "$font_loc" config/includes.chroot/boot/grub/themes/linos/ 2>/dev/null || true
    break
  fi
done

# Copy LinOS Desktop Environment and modular apps into chroot overlay
mkdir -p config/includes.chroot/usr/lib/linos
mkdir -p config/includes.chroot/usr/share/backgrounds/linos
mkdir -p config/includes.chroot/usr/share/wayland-sessions
mkdir -p config/includes.chroot/usr/share/applications
mkdir -p config/includes.chroot/usr/bin
mkdir -p config/includes.chroot/etc
mkdir -p config/includes.chroot/usr/lib

echo "[+] LinOS Masaüstü Ortamı, Modüler Uygulamalar ve Duvar Kağıtları ekleniyor..."
cp -r "$PROJECT_ROOT/src" config/includes.chroot/usr/lib/linos/
cp -r "$PROJECT_ROOT/config" config/includes.chroot/usr/lib/linos/
cp -r "$PROJECT_ROOT/wallpapers"/* config/includes.chroot/usr/share/backgrounds/linos/
cp "$PROJECT_ROOT/config/xdg/linos-session.desktop" config/includes.chroot/usr/share/wayland-sessions/
cp "$PROJECT_ROOT/config/wayland/linos-session" config/includes.chroot/usr/bin/
chmod +x config/includes.chroot/usr/bin/linos-session
chmod +x config/includes.chroot/usr/lib/linos/config/wayland/autostart 2>/dev/null || true

# Copy System Identification & Distro Branding (LinOS Linux 1.0)
if [ -d "$PROJECT_ROOT/config/system" ]; then
  echo "[+] LinOS Sistem Kimliği (/etc/os-release, /etc/issue, hostname) ekleniyor..."
  cp "$PROJECT_ROOT/config/system/os-release" config/includes.chroot/usr/lib/os-release 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/os-release" config/includes.chroot/etc/os-release 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/lsb-release" config/includes.chroot/etc/lsb-release 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/issue" config/includes.chroot/etc/issue 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/issue.net" config/includes.chroot/etc/issue.net 2>/dev/null || true
  cp "$PROJECT_ROOT/config/system/hostname" config/includes.chroot/etc/hostname 2>/dev/null || true
fi

# Copy labwc, wayfire and sway configurations
mkdir -p config/includes.chroot/etc/xdg/labwc config/includes.chroot/etc/skel/.config/labwc config/includes.chroot/etc/wayfire config/includes.chroot/etc/sway config/includes.chroot/etc/skel/.config/sway config/includes.chroot/etc/skel/.config/wayfire
if [ -d "$PROJECT_ROOT/config/wayland/labwc" ]; then
  cp -r "$PROJECT_ROOT/config/wayland/labwc"/* config/includes.chroot/etc/xdg/labwc/
  cp -r "$PROJECT_ROOT/config/wayland/labwc"/* config/includes.chroot/etc/skel/.config/labwc/
  chmod +x config/includes.chroot/etc/xdg/labwc/autostart 2>/dev/null || true
  chmod +x config/includes.chroot/etc/skel/.config/labwc/autostart 2>/dev/null || true
fi
if [ -f "$PROJECT_ROOT/config/wayland/wayfire.ini" ]; then
  cp "$PROJECT_ROOT/config/wayland/wayfire.ini" config/includes.chroot/etc/wayfire/wayfire.ini
  cp "$PROJECT_ROOT/config/wayland/wayfire.ini" config/includes.chroot/etc/skel/.config/wayfire/wayfire.ini
fi
if [ -f "$PROJECT_ROOT/config/wayland/sway.conf" ]; then
  cp "$PROJECT_ROOT/config/wayland/sway.conf" config/includes.chroot/etc/sway/config
  cp "$PROJECT_ROOT/config/wayland/sway.conf" config/includes.chroot/etc/skel/.config/sway/config
fi

# Copy application launchers and desktop entries
if [ -d "$PROJECT_ROOT/config/bin" ]; then
  cp -r "$PROJECT_ROOT/config/bin"/* config/includes.chroot/usr/bin/
  chmod +x config/includes.chroot/usr/bin/*
fi

if [ -d "$PROJECT_ROOT/config/xdg" ]; then
  cp -r "$PROJECT_ROOT/config/xdg"/*.desktop config/includes.chroot/usr/share/applications/ 2>/dev/null || true
fi

# Copy LinOS GRUB Boot Theme
echo "[+] LinOS GRUB Başlatıcı Teması ekleniyor..."
mkdir -p config/includes.chroot/boot/grub/themes/linos config/includes.chroot/usr/share/grub/themes/linos config/includes.chroot/etc/default/grub.d
if [ -d "$PROJECT_ROOT/config/grub/themes/linos" ]; then
  cp -r "$PROJECT_ROOT/config/grub/themes/linos"/* config/includes.chroot/boot/grub/themes/linos/
  cp -r "$PROJECT_ROOT/config/grub/themes/linos"/* config/includes.chroot/usr/share/grub/themes/linos/
  cp "$PROJECT_ROOT/config/grub/linos-theme.cfg" config/includes.chroot/etc/default/grub.d/linos-theme.cfg
fi

# Chromium kiosk politikaları (translate kapatma, DevTools uyarısını engelle vs.)
if [ -f "$PROJECT_ROOT/config/chromium/policies/managed/linos.json" ]; then
  mkdir -p config/includes.chroot/etc/chromium/policies/managed
  mkdir -p config/includes.chroot/etc/chromium-browser/policies/managed
  cp "$PROJECT_ROOT/config/chromium/policies/managed/linos.json" config/includes.chroot/etc/chromium/policies/managed/linos.json
  cp "$PROJECT_ROOT/config/chromium/policies/managed/linos.json" config/includes.chroot/etc/chromium-browser/policies/managed/linos.json
fi

# Create live user autologin hook
mkdir -p config/hooks/live
cat << 'EOF' > config/hooks/live/99-linos-setup.chroot
#!/bin/sh
set -e
echo "LinOS chroot yapılandırılıyor..."

# Sistem İsmi ve Hostname Yapılandırması
echo "linos" > /etc/hostname
if ! grep -q "127.0.1.1 linos" /etc/hosts 2>/dev/null; then
  echo "127.0.1.1 linos" >> /etc/hosts
fi

# /etc/os-release güvenceye al
if [ -f /usr/lib/os-release ]; then
  cp /usr/lib/os-release /etc/os-release 2>/dev/null || true
fi

if ! id -u linos >/dev/null 2>&1; then
  useradd -m -s /bin/bash -G sudo,audio,video,render,input,plugdev,netdev -p "" linos
fi
mkdir -p /etc/sudoers.d
echo "linos ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/linos
chmod 0440 /etc/sudoers.d/linos
# Otomatik masaüstü başlatma: tty1'e autologin sonrası linos-session'ı çalıştır
# (manuel test için: tty1'de `linos-session` komutu da aynı işi yapar)
mkdir -p /home/linos
cat > /home/linos/.bash_profile << 'PROFILE'
# tty1 autologin sonrasi masaustunu baslat; donguye girmesini engelle
if [ -z "$WAYLAND_DISPLAY" ] && [ -z "$DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ]; then
  _c=$(cat /tmp/.linos-session-crashes 2>/dev/null || echo 0)
  if [ "$_c" -ge 3 ]; then
    echo "[LinOS] Oturum baslatilamadi. Hata kaydi: cat /tmp/linos-session.log veya cat /tmp/linos.log"
    echo "Elle baslatmak icin: /usr/bin/linos-session"
  else
    echo $((_c+1)) > /tmp/.linos-session-crashes
    /usr/bin/linos-session
  fi
fi
PROFILE
chown linos:linos /home/linos/.bash_profile
chmod 644 /home/linos/.bash_profile
EOF
chmod +x config/hooks/live/99-linos-setup.chroot

echo "[+] ISO İmajı Derleniyor (Bu işlem internet hızınıza bağlı olarak birkaç dakika sürebilir)..."
lb build

# Find and move generated ISO to output directory
ISO_FILE=$(ls -1 live-image-*.iso 2>/dev/null | head -n 1)
if [ -n "$ISO_FILE" ] && [ -f "$ISO_FILE" ]; then
  TARGET_ISO="$OUTPUT_DIR/${DISTRO_NAME}-${DISTRO_VERSION}-${ARCH}.iso"
  mkdir -p "$OUTPUT_DIR"

  # NOT: ISO'yu Windows (DrvFS /mnt/c) bölümüne taşırken "Cannot allocate memory"
  # hatası sık görülür. Bu yüzden mv -> cp -> dd sırasıyla deneriz; hepsi başarısız
  # olursa ISO'yu Linux tarafında KORUYUP yolunu bildiririz (BUILD_DIR silinmez).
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
    # Geçici çalışma alanını temizle (ISO artık güvende)
    echo "[+] Geçici çalışma alanı temizleniyor..."
    cd "$SCRIPT_DIR" && rm -rf "$BUILD_DIR"
    exit 0
  else
    echo "[-] Hata: ISO Windows bölümüne kopyalanamadı (WSL DrvFS 'Cannot allocate memory')."
    echo "[+] ISO Linux tarafında korunuyor:"
    echo "    $PWD/$ISO_FILE"
    echo "[+] Öneri: WSL belleğini artırın (~/.wslconfig -> memory=8GB) ve şunu deneyin:"
    echo "    cp '$PWD/$ISO_FILE' '/mnt/c/Onur/_LinOS_Linux/build-iso/output/'"
    echo "[+] Veya QEMU'yu doğrudan WSL içinden çalıştırın:"
    echo "    ./scripts/run_qemu.sh '$PWD/$ISO_FILE'"
    # ISO'yu KAYBETMEMEK için BUILD_DIR silinmiyor.
    exit 1
  fi
else
  echo "[-] Hata: ISO derleme çıktısı üretilemedi."
  exit 1
fi
