#!/usr/bin/env python3
"""
LinOS GRUB2 Theme Asset Generator
Generates pixel-perfect 9-slice translucent glass graphics, icons, and theme.txt for GRUB.
Uses PySide6 QPainter for vector rendering.
"""

import os
import sys
import shutil
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QRect, QRectF, QPointF, QSize
from PySide6.QtGui import (
    QImage, QPainter, QColor, QBrush, QPen, QPainterPath,
    QLinearGradient, QFont, QPixmap
)

from src.linos_shell.qlinos.svgicons import SvgIconHelper


def generate_9slice_box(prefix: str, output_dir: Path, bg_color: QColor, border_color: QColor, corner_radius: int = 8, border_width: int = 2):
    """
    Generates 9 PNG slice images for GRUB pixmap_style:
    prefix_nw.png, prefix_n.png, prefix_ne.png,
    prefix_w.png,  prefix_c.png, prefix_e.png,
    prefix_sw.png, prefix_s.png, prefix_se.png
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    size = corner_radius * 2 + 10  # e.g. 26x26 for 8px radius
    full_img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    full_img.fill(Qt.transparent)

    painter = QPainter(full_img)
    painter.setRenderHint(QPainter.Antialiasing)

    # Draw rounded rect
    rect = QRectF(border_width / 2.0, border_width / 2.0, size - border_width, size - border_width)
    path = QPainterPath()
    path.addRoundedRect(rect, corner_radius, corner_radius)

    painter.fillPath(path, QBrush(bg_color))
    pen = QPen(border_color, border_width)
    painter.strokePath(path, pen)
    painter.end()

    cr = corner_radius + border_width
    cw = size - 2 * cr
    ch = size - 2 * cr

    # Slices
    # Top row
    nw = full_img.copy(0, 0, cr, cr)
    n  = full_img.copy(cr, 0, cw, cr)
    ne = full_img.copy(size - cr, 0, cr, cr)

    # Middle row
    w = full_img.copy(0, cr, cr, ch)
    c = full_img.copy(cr, cr, cw, ch)
    e = full_img.copy(size - cr, cr, cr, ch)

    # Bottom row
    sw = full_img.copy(0, size - cr, cr, cr)
    s  = full_img.copy(cr, size - cr, cw, cr)
    se = full_img.copy(size - cr, size - cr, cr, cr)

    nw.save(str(output_dir / f"{prefix}_nw.png"))
    n.save(str(output_dir / f"{prefix}_n.png"))
    ne.save(str(output_dir / f"{prefix}_ne.png"))
    w.save(str(output_dir / f"{prefix}_w.png"))
    c.save(str(output_dir / f"{prefix}_c.png"))
    e.save(str(output_dir / f"{prefix}_e.png"))
    sw.save(str(output_dir / f"{prefix}_sw.png"))
    s.save(str(output_dir / f"{prefix}_s.png"))
    se.save(str(output_dir / f"{prefix}_se.png"))


def generate_logo(output_path: Path):
    """Generates modern glowing LinOS branding badge."""
    img = QImage(320, 64, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)

    # Draw cyan diamond logo icon
    icon_pix = SvgIconHelper.pixmap("linos", "#38bdf8", 40)
    painter.drawPixmap(8, 12, icon_pix)

    # Text "LinOS Linux"
    font = QFont("Inter", 24, QFont.Bold)
    font.setStyleStrategy(QFont.PreferAntialias)
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(60, 42, "LinOS")

    font_sub = QFont("Inter", 24, QFont.Light)
    painter.setFont(font_sub)
    painter.setPen(QColor("#38bdf8"))
    painter.drawText(160, 42, "Linux")

    painter.end()
    img.save(str(output_path))


def generate_icon(icon_name: str, color_hex: str, output_path: Path):
    """Generates standard 32x32 icon for GRUB boot menu entries."""
    img = QImage(32, 32, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)
    pix = SvgIconHelper.pixmap(icon_name, color_hex, 26)
    painter.drawPixmap(3, 3, pix)
    painter.end()
    img.save(str(output_path))


def build_grub_theme():
    app = QApplication.instance() or QApplication(sys.argv)

    theme_dir = PROJECT_ROOT / "config" / "grub" / "themes" / "linos"
    icons_dir = theme_dir / "icons"
    theme_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)

    # 1. Wallpaper 3 Copy (both JPG and converted PNG)
    src_wp = PROJECT_ROOT / "wallpapers" / "wallpaper_3.jpg"
    dest_wp_jpg = theme_dir / "background.jpg"
    dest_wp_png = theme_dir / "background.png"

    if src_wp.exists():
        shutil.copy2(src_wp, dest_wp_jpg)
        wp_img = QImage(str(src_wp))
        if not wp_img.isNull():
            wp_img.save(str(dest_wp_png), "PNG")
        print(f"[OK] Background image generated from wallpaper_3.jpg -> {dest_wp_jpg.name}")

    # 2. Elevated Selection Pill 9-Slice (Translucent frosted glass highlight pill)
    sel_bg = QColor(255, 255, 255, 48)         # rgba(255, 255, 255, 0.19)
    sel_border = QColor(255, 255, 255, 75)     # rgba(255, 255, 255, 0.29)
    generate_9slice_box("select", theme_dir, sel_bg, sel_border, corner_radius=10, border_width=1)
    print("[OK] Selection 9-slice glass highlight generated (select_*.png)")

    # 3. Elevated Container Menu Box 9-Slice (Frosted translucent dark card with large 18px corners)
    box_bg = QColor(15, 23, 42, 115)          # rgba(15, 23, 42, 0.45)
    box_border = QColor(255, 255, 255, 42)    # rgba(255, 255, 255, 0.16)
    generate_9slice_box("box", theme_dir, box_bg, box_border, corner_radius=18, border_width=1)
    print("[OK] Elevated Menu Box container 9-slice generated (box_*.png)")

    # 4. Branding Logo
    generate_logo(theme_dir / "logo.png")
    print("[OK] Branding logo generated (logo.png)")

    # 5. Icons for GRUB Menu Items (Monochromatic crisp white / light cyan)
    icons_map = {
        "linos.png": ("linos", "#ffffff"),
        "debian.png": ("linos", "#ffffff"),
        "gnu-linux.png": ("terminal", "#ffffff"),
        "recovery.png": ("settings", "#ffffff"),
        "windows.png": ("display", "#ffffff"),
        "uefi.png": ("zap", "#ffffff"),
        "reboot.png": ("refresh", "#ffffff"),
        "shutdown.png": ("power", "#ffffff"),
    }
    for fname, (iname, icol) in icons_map.items():
        generate_icon(iname, icol, icons_dir / fname)
    print("[OK] Boot menu icons generated in icons/")

    # 6. Generate theme.txt matching the reference image layout
    theme_txt_content = """# ===========================================================================
# LinOS Modern Frosted Acrylic Glass GRUB2 Boot Theme
# ===========================================================================

# Canvas Settings
desktop-image: "background.png"
desktop-color: "#0f172a"
title-text: ""

# ---------------------------------------------------------------------------
# Elevated Frosted Glass Boot Menu Card
# ---------------------------------------------------------------------------
+ boot_menu {
    left = 50%-270
    top = 50%-130
    width = 540
    height = 260
    menu_pixmap_style = "box_*.png"

    # Items layout & typography
    item_height = 46
    item_padding = 10
    item_spacing = 6
    icon_width = 22
    icon_height = 22

    item_font = "DejaVu Sans Regular 14"
    item_color = "#cbd5e1"

    # Translucent glass highlight pill
    selected_item_font = "DejaVu Sans Regular 14"
    selected_item_color = "#ffffff"
    selected_item_pixmap_style = "select_*.png"
}

# ---------------------------------------------------------------------------
# Timeout Notification & Progress
# ---------------------------------------------------------------------------
+ label {
    top = 85%
    left = 50%-250
    width = 500
    height = 20
    align = "center"
    color = "#94a3b8"
    font = "DejaVu Sans Regular 11"
    text = "@TIMEOUT_NOTIFICATION_LONG@"
}

# ---------------------------------------------------------------------------
# Bottom Action Hint
# ---------------------------------------------------------------------------
+ label {
    top = 92%
    left = 50%-300
    width = 600
    height = 20
    align = "center"
    color = "#86efac"
    font = "DejaVu Sans Regular 11"
    text = "Use \u2191 and \u2193 keys to change selection, Enter to confirm"
}
"""
    (theme_dir / "theme.txt").write_text(theme_txt_content, encoding="utf-8")
    print("[OK] theme.txt written successfully")

    # 7. Generate /etc/default/grub.d/linos-theme.cfg
    grub_cfg_content = """# LinOS GRUB Theme Configuration
GRUB_THEME="/boot/grub/themes/linos/theme.txt"
GRUB_GFXMODE="1920x1080,1366x768,1024x768,auto"
GRUB_GFXPAYLOAD_LINUX="keep"
GRUB_TIMEOUT=5
GRUB_TIMEOUT_STYLE=menu
"""
    grub_cfg_path = PROJECT_ROOT / "config" / "grub" / "linos-theme.cfg"
    grub_cfg_path.write_text(grub_cfg_content, encoding="utf-8")
    print(f"[OK] linos-theme.cfg generated at {grub_cfg_path}")

    # 8. Generate install_theme.sh
    install_sh = """#!/bin/bash
# LinOS GRUB Theme Installer Script
set -e

if [ "$(id -u)" -ne 0 ]; then
    echo "[-] This script must be run as root (sudo ./install_theme.sh)"
    exit 1
fi

echo "[+] Installing LinOS GRUB theme..."
THEME_DIR="/boot/grub/themes/linos"
mkdir -p "$THEME_DIR"
cp -r "$(dirname "$0")/themes/linos"/* "$THEME_DIR/"

mkdir -p /etc/default/grub.d
cp "$(dirname "$0")/linos-theme.cfg" /etc/default/grub.d/linos-theme.cfg

if command -v update-grub >/dev/null 2>&1; then
    echo "[+] Updating GRUB bootloader configuration..."
    update-grub
elif command -v grub-mkconfig >/dev/null 2>&1; then
    echo "[+] Updating GRUB bootloader configuration via grub-mkconfig..."
    grub-mkconfig -o /boot/grub/grub.cfg
fi

echo "[OK] LinOS GRUB theme installed successfully!"
"""
    install_sh_path = PROJECT_ROOT / "config" / "grub" / "install_theme.sh"
    install_sh_path.write_text(install_sh, encoding="utf-8")
    print(f"[OK] install_theme.sh generated at {install_sh_path}")


if __name__ == "__main__":
    build_grub_theme()
