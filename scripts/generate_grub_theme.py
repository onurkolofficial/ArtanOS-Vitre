#!/usr/bin/env python3
"""
Artan OS GRUB2 Theme Asset Generator
Generates pixel-perfect 9-slice translucent glass graphics, icons, and theme.txt for GRUB.
Uses PySide6 QPainter for vector rendering.
"""

import os
import sys
import shutil
from pathlib import Path
from typing import Optional

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication, QGraphicsScene, QGraphicsBlurEffect
from PySide6.QtCore import Qt, QRect, QRectF, QPointF, QSize
from PySide6.QtGui import (
    QImage, QPainter, QColor, QBrush, QPen, QPainterPath,
    QLinearGradient, QFont, QPixmap
)

from src.vitre_ui.core.svgicons import SvgIconHelper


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
    """Generates modern glowing Artan OS branding badge."""
    img = QImage(214, 64, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)

    # Draw cyan diamond logo icon
    icon_pix = SvgIconHelper.pixmap("artan", "#38bdf8", 40)
    painter.drawPixmap(8, 12, icon_pix)

    # Text "Artan OS"
    font = QFont("Inter", 24, QFont.Bold)
    font.setStyleStrategy(QFont.PreferAntialias)
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(60, 42, "Artan")

    font_sub = QFont("Inter", 24, QFont.Light)
    painter.setFont(font_sub)
    painter.setPen(QColor("#38bdf8"))
    painter.drawText(160, 42, "OS")

    painter.end()
    img.save(str(output_path))


def generate_icon(icon_name: str, color_hex: str, output_path: Path):
    """
    Generates circular badge icon for GRUB boot menu entries (Fedora / Deepin style).
    Renders a soft translucent circular disc with crisp vector icon inside.
    """
    size = 36
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)

    # 1. Draw translucent circular disc
    circle_rect = QRectF(1.0, 1.0, size - 2.0, size - 2.0)
    painter.setBrush(QBrush(QColor(255, 255, 255, 45)))
    painter.setPen(QPen(QColor(255, 255, 255, 75), 1.2))
    painter.drawEllipse(circle_rect)

    # 2. Draw icon centered inside circle
    icon_size = 20
    pix = SvgIconHelper.pixmap(icon_name, color_hex, icon_size)
    offset = (size - icon_size) // 2
    painter.drawPixmap(offset, offset, pix)
    painter.end()
    img.save(str(output_path))


def generate_frosted_glass_background(src_wp_path: Path, out_png: Path, out_jpg: Path):
    """
    Generates a 1920x1080 Full HD GRUB2 background based on wallpaper_8.png
    featuring a centered frosted acrylic glass card (drop shadow, multi-pass blurred wallpaper,
    acrylic tint, specular highlight, cyan glass border, and internal divider).
    """
    canvas_w, canvas_h = 1920, 1080
    if src_wp_path.exists():
        src_img = QImage(str(src_wp_path))
    else:
        src_img = QImage()

    if src_img.isNull():
        print(f"[!] Warning: Source wallpaper {src_wp_path} not found or invalid. Creating fallback canvas.")
        base = QImage(canvas_w, canvas_h, QImage.Format_ARGB32_Premultiplied)
        base.fill(QColor("#0f172a"))
    else:
        scaled = src_img.scaled(
            canvas_w, canvas_h,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        )
        crop_x = (scaled.width() - canvas_w) // 2
        crop_y = (scaled.height() - canvas_h) // 2
        base = scaled.copy(crop_x, crop_y, canvas_w, canvas_h)

    # 1. Card Geometry: Exactly centered 720x440 card
    card_w, card_h = 720, 440
    card_x = (canvas_w - card_w) // 2   # 600
    card_y = (canvas_h - card_h) // 2   # 320
    radius = 20.0

    # 2. Extract card region with generous padding for rich, silky Gaussian blur
    pad = 120
    sub_x = max(0, card_x - pad)
    sub_y = max(0, card_y - pad)
    sub_w = min(canvas_w - sub_x, card_w + pad * 2)
    sub_h = min(canvas_h - sub_y, card_h + pad * 2)

    sub_img = base.copy(sub_x, sub_y, sub_w, sub_h)
    pm = QPixmap.fromImage(sub_img)
    scene = QGraphicsScene()
    item = scene.addPixmap(pm)
    blur = QGraphicsBlurEffect()
    blur.setBlurRadius(75)
    blur.setBlurHints(QGraphicsBlurEffect.QualityHint)
    item.setGraphicsEffect(blur)

    blurred = QImage(sub_w, sub_h, QImage.Format_ARGB32_Premultiplied)
    blurred.fill(Qt.transparent)
    bp = QPainter(blurred)
    bp.setRenderHint(QPainter.Antialiasing, True)
    bp.setRenderHint(QPainter.SmoothPixmapTransform, True)
    scene.render(bp, QRectF(0, 0, sub_w, sub_h), QRectF(0, 0, sub_w, sub_h))
    bp.end()

    painter = QPainter(base)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)

    # 3. Outer soft ambient drop shadow (elevates the glass card)
    for spread, alpha in [(16, 20), (10, 40), (4, 75)]:
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(
            QRectF(card_x - spread / 2.0, card_y - spread / 3.0, card_w + spread, card_h + spread),
            radius + spread / 2.0, radius + spread / 2.0
        )
        painter.fillPath(shadow_path, QBrush(QColor(0, 0, 0, alpha)))

    # 4. Clip to the rounded card surface and draw acrylic glass
    card_path = QPainterPath()
    card_path.addRoundedRect(QRectF(card_x, card_y, card_w, card_h), radius, radius)
    painter.save()
    painter.setClipPath(card_path)

    # A. Draw smooth blurred wallpaper slice
    painter.drawImage(sub_x, sub_y, blurred)

    # B. Semi-translucent dark acrylic tint (WITHOUT top specular highlight glare)
    tint_color = QColor(12, 18, 30, 195)
    painter.fillPath(card_path, QBrush(tint_color))

    painter.restore()

    # 5. Vitre Signature Glass Border
    # Outer cyan highlight
    border_pen = QPen(QColor(56, 189, 248, 160), 1.5)
    painter.setPen(border_pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(card_x + 0.5, card_y + 0.5, card_w - 1, card_h - 1), radius, radius)

    # Inner hairline highlight
    inner_pen = QPen(QColor(255, 255, 255, 45), 1.0)
    painter.setPen(inner_pen)
    painter.drawRoundedRect(QRectF(card_x + 1.5, card_y + 1.5, card_w - 3, card_h - 3), radius - 1, radius - 1)

    # Subtle divider line above the countdown label
    painter.setPen(QPen(QColor(255, 255, 255, 30), 1.0))
    div_y = card_y + card_h - 52
    painter.drawLine(int(card_x + 30), int(div_y), int(card_x + card_w - 30), int(div_y))

    painter.end()

    out_png.parent.mkdir(parents=True, exist_ok=True)
    base.save(str(out_png), "PNG")
    base.save(str(out_jpg), "JPG", 95)
    print(f"[OK] Frosted acrylic glass background generated -> {out_png.name} & {out_jpg.name}")


def generate_grub_screenshot(bg_png: Path, out_screenshot: Path, overlay_png: Optional[Path] = None):
    """
    Renders the unified 1920x1080 GRUB2 boot menu screenshot matching the active theme,
    featuring the updated blurred background, glass card, selection pill, item icons, and countdown.
    """
    if not bg_png.exists():
        print(f"[!] Background {bg_png} does not exist for screenshot generation.")
        return

    canvas = QImage(str(bg_png))
    if canvas.isNull():
        return

    overlay_img = None
    if overlay_png and overlay_png.exists():
        overlay_img = QImage(str(overlay_png))

    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    if overlay_img and not overlay_img.isNull():
        painter.drawImage(0, 0, overlay_img)
    painter.end()

    out_screenshot.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(str(out_screenshot), "PNG")
    print(f"[OK] New GRUB Menu screenshot exported -> {out_screenshot}")


def build_grub_theme():
    app = QApplication.instance() or QApplication(sys.argv)

    theme_dir = PROJECT_ROOT / "config" / "grub" / "themes" / "artan"
    icons_dir = theme_dir / "icons"
    theme_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)

    # 1. Background Image (wallpaper_8 with Centered Frosted Acrylic Glass Card)
    src_wp = PROJECT_ROOT / "wallpapers" / "wallpaper_8.png"
    if not src_wp.exists():
        src_wp = PROJECT_ROOT / "wallpapers" / "wallpaper_3.jpg"

    dest_wp_jpg = theme_dir / "background.jpg"
    dest_wp_png = theme_dir / "background.png"

    generate_frosted_glass_background(src_wp, dest_wp_png, dest_wp_jpg)

    # 2. Modern Selection Pill 9-Slice (Vitre cyan glass pill with 8px rounded corners for 34px items)
    sel_bg = QColor(56, 189, 248, 55)          # rgba(56, 189, 248, 0.22) - luminous cyan glass
    sel_border = QColor(56, 189, 248, 180)      # rgba(56, 189, 248, 0.70) - crisp cyan glass border
    generate_9slice_box("select", theme_dir, sel_bg, sel_border, corner_radius=8, border_width=1)
    print("[OK] Selection 9-slice cyan glass highlight generated (select_*.png)")

    # 3. Container Menu Box 9-Slice (Minimal / Transparent for background glass box)
    box_bg = QColor(15, 23, 42, 0)             # Fully transparent center as background already has frosted glass box
    box_border = QColor(255, 255, 255, 0)
    generate_9slice_box("box", theme_dir, box_bg, box_border, corner_radius=16, border_width=1)
    print("[OK] Container 9-slice generated (box_*.png)")

    # 4. Branding Logo
    generate_logo(theme_dir / "logo.png")
    print("[OK] Branding logo generated (logo.png)")

    # 5. Icons for GRUB Menu Items (Crisp white circular badge icons)
    icons_map = {
        "artan.png": ("artan", "#ffffff"),
        "live.png": ("play", "#ffffff"),
        "snapshot.png": ("refresh", "#ffffff"),
        "debian.png": ("artan", "#ffffff"),
        "gnu-linux.png": ("terminal", "#ffffff"),
        "recovery.png": ("settings", "#ffffff"),
        "windows.png": ("display", "#ffffff"),
        "uefi.png": ("zap", "#ffffff"),
        "reboot.png": ("refresh", "#ffffff"),
        "shutdown.png": ("power", "#ffffff"),
    }
    for fname, (iname, icol) in icons_map.items():
        icon_target = icons_dir / fname
        if not icon_target.exists():
            generate_icon(iname, icol, icon_target)
    print("[OK] Circular boot menu icons checked/generated in icons/")

    # 6. Generate theme.txt matching centered frosted acrylic glass card layout
    theme_txt_content = """# ===========================================================================
# Artan OS Modern Frosted Acrylic Glass GRUB2 Boot Theme
# ===========================================================================

# Canvas Settings
desktop-image: "background.png"
desktop-color: "#0c121e"
title-text: ""

# ---------------------------------------------------------------------------
# Frosted Glass Boot Menu Card (Centered inside 720x440 frosted glass card)
# ---------------------------------------------------------------------------
+ boot_menu {
    left = 50%-330
    top = 50%-190
    width = 660
    height = 340

    # Modern 34px item height layout with clean spacing
    item_height = 34
    item_padding = 14
    item_spacing = 14
    icon_width = 20
    icon_height = 20

    item_font = "GNU Unifont Regular 16"
    item_color = "#cbd5e1"

    # Modern translucent glass pill highlight
    selected_item_font = "GNU Unifont Regular 16"
    selected_item_color = "#ffffff"
    selected_item_pixmap_style = "select_*.png"
}

# ---------------------------------------------------------------------------
# Timeout Notification & Countdown (Positioned inside frosted glass card)
# ---------------------------------------------------------------------------
+ label {
    id = "__timeout__"
    text = "Booting automatically in %d seconds..."
    top = 50%+185
    left = 50%-330
    width = 660
    height = 24
    align = "center"
    color = "#38bdf8"
    font = "GNU Unifont Regular 16"
}
"""
    (theme_dir / "theme.txt").write_text(theme_txt_content, encoding="utf-8")
    print("[OK] theme.txt written successfully")

    # 7. Generate /etc/default/grub.d/artan-theme.cfg
    grub_cfg_content = """# ArtanOS GRUB Theme & Bootloader Configuration
GRUB_DISTRIBUTOR="ArtanOS"
GRUB_DEFAULT=0
GRUB_THEME="/boot/grub/themes/artan/theme.txt"
GRUB_GFXMODE="1920x1080,1366x768,1024x768,800x600,auto"
GRUB_GFXPAYLOAD_LINUX="keep"
GRUB_TIMEOUT=10
GRUB_TIMEOUT_STYLE=menu
GRUB_RECORDFAIL_TIMEOUT=10
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash plymouth.ignore-serial-consoles plymouth.theme=artan"
GRUB_DISABLE_RECOVERY="true"
GRUB_DISABLE_SUBMENU="y"

# Self-healing guard: disable default Debian 10_linux when ArtanOS 10_artan_linux is active
if [ -x /etc/grub.d/10_artan_linux ] && [ -x /etc/grub.d/10_linux ]; then
    chmod -x /etc/grub.d/10_linux 2>/dev/null || true
fi
"""
    grub_cfg_path = PROJECT_ROOT / "config" / "grub" / "artan-theme.cfg"
    grub_cfg_path.write_text(grub_cfg_content, encoding="utf-8")
    print(f"[OK] artan-theme.cfg generated at {grub_cfg_path}")

    # 8. Generate install_theme.sh
    install_sh = """#!/bin/bash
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
"""
    install_sh_path = PROJECT_ROOT / "config" / "grub" / "install_theme.sh"
    install_sh_path.write_text(install_sh, encoding="utf-8")
    print(f"[OK] install_theme.sh generated at {install_sh_path}")

    # 9. Copy unicode.pf2 to theme and bootloader directories
    bootloaders_dir = PROJECT_ROOT / "config" / "bootloaders"
    src_font = theme_dir / "unicode.pf2"
    if src_font.exists():
        for target in ["grub-efi", "grub-pc"]:
            g_dir = bootloaders_dir / target
            g_dir.mkdir(parents=True, exist_ok=True)
            dst_font = g_dir / "unicode.pf2"
            if dst_font.exists():
                try:
                    os.chmod(dst_font, 0o666)
                except Exception:
                    pass
            shutil.copy2(src_font, dst_font)
        print("[OK] unicode.pf2 copied to bootloaders (grub-efi & grub-pc)")

    # 10. Generate Live ISO Unified GRUB2 Bootloaders (grub-efi & grub-pc)
    grub_live_cfg = """# Artan OS Unified GRUB2 Bootloader Configuration
set default="0"
set timeout=10

# 1. Platform-Specific Video & Graphics Modules
if [ "${grub_platform}" = "efi" ]; then
    insmod efi_gop
    insmod efi_uga
else
    insmod video_bochs
    insmod video_cirrus
    insmod vbe
    insmod vga
fi
insmod all_video
insmod gfxterm
insmod png
insmod jpeg
insmod font
insmod gfxmenu
insmod regexp

# 2. Robust Font Loading (Multiple fallbacks)
if [ -f $prefix/unicode.pf2 ]; then
    loadfont $prefix/unicode.pf2
fi
if [ -f $prefix/themes/artan/unicode.pf2 ]; then
    loadfont $prefix/themes/artan/unicode.pf2
fi
if [ -f /boot/grub/unicode.pf2 ]; then
    loadfont /boot/grub/unicode.pf2
fi
if [ -f /boot/grub/fonts/unicode.pf2 ]; then
    loadfont /boot/grub/fonts/unicode.pf2
fi
if [ -f /boot/grub/themes/artan/unicode.pf2 ]; then
    loadfont /boot/grub/themes/artan/unicode.pf2
fi

# 3. Graphical Output & Resolution
set gfxmode=1920x1080,1366x768,1024x768,800x600,auto
set gfxpayload=keep
terminal_output gfxterm

# 4. Artan OS Frosted Acrylic Glass Theme
set theme=/boot/grub/themes/artan/theme.txt
export theme

# 5. Dynamic Live Kernel & Initrd Detection (Supports versioned filenames)
for k in /live/vmlinuz* /live/vmlinuz; do
    if [ -f "$k" ]; then
        set live_kernel="$k"
        break
    fi
done

for i in /live/initrd* /live/initrd.img*; do
    if [ -f "$i" ]; then
        set live_initrd="$i"
        break
    fi
done

if [ -z "$live_kernel" ]; then
    set live_kernel="/live/vmlinuz"
fi
if [ -z "$live_initrd" ]; then
    set live_initrd="/live/initrd.img"
fi
export live_kernel
export live_initrd

# 6. Boot Menu Entries
menuentry "Install ArtanOS" --class artan --class gnu-linux --class os {
    linux $live_kernel boot=live components quiet splash plymouth.ignore-serial-consoles plymouth.theme=artan username=artan hostname=artan artan.mode=install
    initrd $live_initrd
}

menuentry "Start ArtanOS Live" --class live --class gnu-linux --class os {
    linux $live_kernel boot=live components quiet splash plymouth.ignore-serial-consoles plymouth.theme=artan username=artan hostname=artan
    initrd $live_initrd
}

submenu "Advanced / Troubleshooting" --class recovery --class os {
    menuentry "Install ArtanOS (Safe Graphics)" --class artan --class recovery --class gnu-linux --class os {
        linux $live_kernel boot=live components memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal username=artan hostname=artan artan.mode=install
        initrd $live_initrd
    }

    menuentry "Start ArtanOS Live (Safe Graphics)" --class live --class recovery --class gnu-linux --class os {
        linux $live_kernel boot=live components memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal username=artan hostname=artan
        initrd $live_initrd
    }

    if [ "${grub_platform}" = "efi" ] -a [ -f /live/memtest.efi ]; then
        menuentry "Memory Test (Memtest86+ EFI)" --class uefi --class os {
            chainloader /live/memtest.efi
        }
    elif [ -f /live/memtest.bin ]; then
        menuentry "Memory Test (Memtest86+)" --class uefi --class os {
            linux16 /live/memtest.bin
        }
    elif [ -f /live/memtest ]; then
        menuentry "Memory Test (Memtest86+)" --class uefi --class os {
            linux16 /live/memtest
        }
    fi
}
"""
    for target in ["grub-efi", "grub-pc"]:
        g_dir = bootloaders_dir / target
        g_dir.mkdir(parents=True, exist_ok=True)
        (g_dir / "grub.cfg").write_text(grub_live_cfg, encoding="utf-8")
        (g_dir / "config.cfg").write_text(grub_live_cfg, encoding="utf-8")
        (g_dir / "live.cfg").write_text(grub_live_cfg, encoding="utf-8")
        (g_dir / "live.cfg.in").write_text(grub_live_cfg, encoding="utf-8")
        (g_dir / "menu.cfg").write_text(grub_live_cfg, encoding="utf-8")

    # Clean legacy isolinux and syslinux directories if present
    for legacy in ["isolinux", "syslinux"]:
        leg_dir = bootloaders_dir / legacy
        if leg_dir.exists():
            shutil.rmtree(leg_dir, ignore_errors=True)

    print("[OK] Unified GRUB-EFI and GRUB-PC live bootloader configs generated")

    # 10. Generate System Identification Files (/etc/os-release, /etc/issue, etc.)
    system_dir = PROJECT_ROOT / "config" / "system"
    system_dir.mkdir(parents=True, exist_ok=True)

    os_release = """NAME="ArtanOS"
PRETTY_NAME="ArtanOS 1.0.0.202612 (Vitre DE)"
ID=artan
ID_LIKE=debian
VERSION_ID="1.0.0.202612"
VERSION="1.0.0.202612"
VERSION_CODENAME="rolling"
HOME_URL="https://github.com/onurkolofficial/ArtanOS-Vitre"
SUPPORT_URL="https://github.com/onurkolofficial/ArtanOS-Vitre"
BUG_REPORT_URL="https://github.com/onurkolofficial/ArtanOS-Vitre/issues"
LOGO="artan"
"""
    (system_dir / "os-release").write_text(os_release, encoding="utf-8")

    lsb_release = """DISTRIB_ID=ArtanOS
DISTRIB_RELEASE=1.0.0.202612
DISTRIB_CODENAME=rolling
DISTRIB_DESCRIPTION="ArtanOS 1.0 (Vitre Edition)"
"""
    (system_dir / "lsb-release").write_text(lsb_release, encoding="utf-8")

    issue = "ArtanOS 1.0.0.202612 (Vitre DE) \\n \\l\n\n"
    (system_dir / "issue").write_text(issue, encoding="utf-8")
    (system_dir / "issue.net").write_text(issue, encoding="utf-8")
    (system_dir / "hostname").write_text("artan\n", encoding="utf-8")
    print("[OK] System identification files (os-release, lsb-release, issue, hostname) generated")

    # 11. Generate updated mockup screenshot in Artan Screenshots
    menu_overlay = theme_dir / "menu_overlay.png"
    screenshot_path = PROJECT_ROOT / "Artan Screenshots" / "Grub Menu.png"
    generate_grub_screenshot(dest_wp_png, screenshot_path, menu_overlay)

    print("============================================================")
    print("  [OK] Artan OS GRUB2 Theme, Bootloaders, and System IDs Generated Successfully!")
    print("============================================================")


if __name__ == "__main__":
    build_grub_theme()
