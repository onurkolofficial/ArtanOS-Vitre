#!/bin/bash
# ArtanOS GRUB Theme & Boot Menu Generator Installer Script
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "[-] This script must be run as root (sudo ./install_theme.sh)"
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "[+] Installing ArtanOS GRUB theme..."
THEME_DIR="/boot/grub/themes/artan"
mkdir -p "$THEME_DIR"
cp -r "$SCRIPT_DIR/themes/artan"/* "$THEME_DIR/"

mkdir -p /etc/default/grub.d
cp "$SCRIPT_DIR/artan-theme.cfg" /etc/default/grub.d/artan-theme.cfg

if [ -d "$SCRIPT_DIR/grub.d" ]; then
    echo "[+] Installing ArtanOS custom GRUB menu generators (/etc/grub.d/10_artan_linux)..."
    mkdir -p /etc/grub.d
    cp "$SCRIPT_DIR/grub.d"/* /etc/grub.d/
    chmod +x /etc/grub.d/10_artan_linux 2>/dev/null || true
    # Disable standard Debian 10_linux to prevent duplicate menu entries
    chmod -x /etc/grub.d/10_linux /etc/grub.d/20_linux_xen /etc/grub.d/20_memtest86+ 2>/dev/null || true
fi

if [ -f "$SCRIPT_DIR/../bin/artan-snapshot" ]; then
    cp "$SCRIPT_DIR/../bin/artan-snapshot" /usr/bin/artan-snapshot
    chmod +x /usr/bin/artan-snapshot
fi

if command -v update-grub >/dev/null 2>&1; then
    echo "[+] Updating GRUB bootloader configuration..."
    update-grub
elif command -v grub-mkconfig >/dev/null 2>&1; then
    echo "[+] Updating GRUB bootloader configuration via grub-mkconfig..."
    grub-mkconfig -o /boot/grub/grub.cfg
fi

echo "[OK] ArtanOS GRUB theme and boot menu structure installed successfully!"
