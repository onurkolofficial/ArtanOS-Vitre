#!/usr/bin/env bash
# ==============================================================================
# LinOS Linux - Debian Live ISO Automated Build Script
# Creates a bootable hybrid ISO image containing LinOS Custom Desktop Environment
# ==============================================================================

set -e

DISTRO_NAME="LinOS"
DISTRO_VERSION="1.0"
DEBIAN_CODENAME="bookworm"
ARCH="amd64"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
OUTPUT_DIR="$SCRIPT_DIR/output"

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
  --apt-source-archives false \
  --bootloader "syslinux,grub-efi" \
  --iso-application "$DISTRO_NAME Linux" \
  --iso-publisher "$DISTRO_NAME Team" \
  --iso-volume "$DISTRO_NAME-$DISTRO_VERSION-$ARCH" \
  --memtest "memtest86+" \
  --win32-loader false

# Copy package lists
mkdir -p config/package-lists
cp "$SCRIPT_DIR/package-list.chroot" config/package-lists/linos.list.chroot

# Copy LinOS Desktop Environment and modular apps into chroot overlay
mkdir -p config/includes.chroot/usr/lib/linos
mkdir -p config/includes.chroot/usr/share/backgrounds/linos
mkdir -p config/includes.chroot/usr/share/wayland-sessions
mkdir -p config/includes.chroot/usr/share/applications
mkdir -p config/includes.chroot/usr/bin

echo "[+] LinOS Masaüstü Ortamı, Modüler Uygulamalar ve Duvar Kağıtları ekleniyor..."
cp -r "$PROJECT_ROOT/src" config/includes.chroot/usr/lib/linos/
cp -r "$PROJECT_ROOT/config" config/includes.chroot/usr/lib/linos/
cp -r "$PROJECT_ROOT/wallpapers"/* config/includes.chroot/usr/share/backgrounds/linos/
cp "$PROJECT_ROOT/config/xdg/linos-session.desktop" config/includes.chroot/usr/share/wayland-sessions/
cp "$PROJECT_ROOT/config/wayland/linos-session" config/includes.chroot/usr/bin/
chmod +x config/includes.chroot/usr/bin/linos-session

# Copy application launchers and desktop entries
if [ -d "$PROJECT_ROOT/config/bin" ]; then
  cp -r "$PROJECT_ROOT/config/bin"/* config/includes.chroot/usr/bin/
  chmod +x config/includes.chroot/usr/bin/*
fi

if [ -d "$PROJECT_ROOT/config/xdg/applications" ]; then
  cp -r "$PROJECT_ROOT/config/xdg/applications"/*.desktop config/includes.chroot/usr/share/applications/
fi

# Create live user autologin hook
mkdir -p config/hooks/live
cat << 'EOF' > config/hooks/live/99-linos-setup.chroot
#!/bin/sh
set -e
echo "LinOS chroot yapılandırılıyor..."
if ! id -u linos >/dev/null 2>&1; then
  useradd -m -s /bin/bash -G sudo,audio,video,plugdev,netdev -p "" linos
fi
mkdir -p /etc/sudoers.d
echo "linos ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/linos
chmod 0440 /etc/sudoers.d/linos
EOF
chmod +x config/hooks/live/99-linos-setup.chroot

echo "[+] ISO İmajı Derleniyor (Bu işlem internet hızınıza bağlı olarak birkaç dakika sürebilir)..."
lb build

# Find and move generated ISO to output directory
ISO_FILE=$(ls -1 live-image-*.iso 2>/dev/null | head -n 1)
if [ -n "$ISO_FILE" ] && [ -f "$ISO_FILE" ]; then
  TARGET_ISO="$OUTPUT_DIR/${DISTRO_NAME}-${DISTRO_VERSION}-${ARCH}.iso"
  mv "$ISO_FILE" "$TARGET_ISO"
  echo "============================================================"
  echo "  ✅ Başarılı! Boot edilebilir ISO hazırlandı:"
  echo "  📁 $TARGET_ISO"
  echo "============================================================"
  # Optional cleanup of build workspace
  echo "[+] Geçici çalışma alanı temizleniyor..."
  cd "$SCRIPT_DIR" && rm -rf "$BUILD_DIR"
else
  echo "[-] Hata: ISO derleme çıktısı üretilemedi."
  exit 1
fi
