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
OUTPUT_DIR="$(pwd)/output"
BUILD_DIR="$(pwd)/work"

echo "============================================================"
echo "  🚀 $DISTRO_NAME $DISTRO_VERSION Live ISO İnşa Süreci Başlatılıyor"
echo "  Taban: Debian $DEBIAN_CODENAME ($ARCH)"
echo "============================================================"

# Ensure root privileges
if [ "$EUID" -ne 0 ]; then
  echo "[-] Hata: ISO oluşturmak için root yetkileri gereklidir (sudo ./build.sh)."
  exit 1
fi

# Check required build tools
REQUIRED_TOOLS=("lb" "debootstrap" "xorriso" "squashfs-tools")
for tool in "${REQUIRED_TOOLS[@]}"; do
  if ! command -v "$tool" &> /dev/null; then
    echo "[!] $tool bulunamadı, yükleniyor: apt-get install -y live-build debootstrap xorriso squashfs-tools"
    apt-get update && apt-get install -y live-build debootstrap xorriso squashfs-tools
    break
  fi
done

# Create clean build workspace
mkdir -p "$BUILD_DIR" "$OUTPUT_DIR"
cd "$BUILD_DIR"

echo "[+] live-build yapılandırması hazırlanıyor..."
lb config \
  --distribution "$DEBIAN_CODENAME" \
  --architecture "$ARCH" \
  --archive-areas "main contrib non-free non-free-firmware" \
  --mirror-bootstrap "http://deb.debian.org/debian/" \
  --mirror-binary "http://deb.debian.org/debian/" \
  --bootloader "syslinux,grub-efi" \
  --iso-application "$DISTRO_NAME Linux" \
  --iso-publisher "$DISTRO_NAME Team" \
  --iso-volume "$DISTRO_NAME-$DISTRO_VERSION-$ARCH" \
  --memtest "memtest86+" \
  --win32-loader false

# Copy package lists
mkdir -p config/package-lists
cp ../package-list.chroot config/package-lists/linos.list.chroot

# Copy LinOS Desktop Environment into chroot overlay
mkdir -p config/includes.chroot/usr/lib/linos
mkdir -p config/includes.chroot/usr/share/backgrounds/linos
mkdir -p config/includes.chroot/usr/share/wayland-sessions
mkdir -p config/includes.chroot/usr/bin

echo "[+] LinOS Masaüstü Ortamı ve Duvar Kağıtları ekleniyor..."
cp -r ../../src config/includes.chroot/usr/lib/linos/
cp -r ../../config config/includes.chroot/usr/lib/linos/
cp -r ../../wallpapers/* config/includes.chroot/usr/share/backgrounds/linos/
cp ../../config/xdg/linos-session.desktop config/includes.chroot/usr/share/wayland-sessions/
cp ../../config/wayland/linos-session config/includes.chroot/usr/bin/
chmod +x config/includes.chroot/usr/bin/linos-session

# Create live user autologin hook
mkdir -p config/hooks/live
cat << 'EOF' > config/hooks/live/99-linos-setup.chroot
#!/bin/sh
set -e
echo "LinOS chroot yapılandırılıyor..."
useradd -m -s /bin/bash -G sudo,audio,video,plugdev,netdev -p "" linos || true
echo "linos ALL=(ALL) NOPASSWD: ALL" >> /etc/sudoers.d/linos
EOF
chmod +x config/hooks/live/99-linos-setup.chroot

echo "[+] ISO İmajı Derleniyor (Bu işlem birkaç dakika sürebilir)..."
lb build

# Move generated ISO to output directory
if ls live-image-amd64.hybrid.iso 1> /dev/null 2>&1; then
  mv live-image-amd64.hybrid.iso "$OUTPUT_DIR/${DISTRO_NAME}-${DISTRO_VERSION}-${ARCH}.iso"
  echo "============================================================"
  echo "  ✅ Başarılı! Boot edilebilir ISO hazırlandı:"
  echo "  📁 $OUTPUT_DIR/${DISTRO_NAME}-${DISTRO_VERSION}-${ARCH}.iso"
  echo "============================================================"
else
  echo "[-] ISO derleme çıktısı üretilemedi."
  exit 1
fi
