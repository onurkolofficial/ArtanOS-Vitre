#!/bin/bash
# Artan Linux GRUB Theme Installer Script
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "[-] This script must be run as root (sudo ./install_theme.sh)"
    exit 1
fi

echo "[+] Installing Artan Linux GRUB theme..."
THEME_DIR="/boot/grub/themes/artan"
mkdir -p "$THEME_DIR"
cp -r "$(dirname "$0")/themes/artan"/* "$THEME_DIR/"

mkdir -p /etc/default/grub.d
cp "$(dirname "$0")/artan-theme.cfg" /etc/default/grub.d/artan-theme.cfg

if command -v update-grub >/dev/null 2>&1; then
    echo "[+] Updating GRUB bootloader configuration..."
    update-grub
elif command -v grub-mkconfig >/dev/null 2>&1; then
    echo "[+] Updating GRUB bootloader configuration via grub-mkconfig..."
    grub-mkconfig -o /boot/grub/grub.cfg
fi

echo "[OK] Artan Linux GRUB theme installed successfully!"
