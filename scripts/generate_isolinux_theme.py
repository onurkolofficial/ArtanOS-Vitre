#!/usr/bin/env python3
"""
LinOS ISOLINUX / SYSLINUX Live Bootloader Theme & OS-Release Generator
Generates customized Syslinux/Isolinux bootloader theme with wallpaper_3, LinOS branding,
and system identification files (/etc/os-release, /etc/issue, etc.).
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QRect, QRectF
from PySide6.QtGui import (
    QImage, QPainter, QColor, QFont, QLinearGradient
)

from src.linos_shell.qlinos.svgicons import SvgIconHelper


def generate_isolinux_splash(output_dir: Path):
    """Generates 640x480 and 800x600 splash.png for isolinux vesamenu."""
    app = QApplication.instance() or QApplication(sys.argv)
    output_dir.mkdir(parents=True, exist_ok=True)

    src_wp = PROJECT_ROOT / "wallpapers" / "wallpaper_3.jpg"
    
    for (w, h, fname) in [(640, 480, "splash.png"), (800, 600, "splash_800.png")]:
        img = QImage(w, h, QImage.Format_RGB32)
        img.fill(QColor("#0f172a"))

        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.TextAntialiasing)

        # 1. Draw wallpaper background scaled to crop
        if src_wp.exists():
            wp_img = QImage(str(src_wp))
            if not wp_img.isNull():
                scaled_wp = wp_img.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                sx = (scaled_wp.width() - w) // 2
                sy = (scaled_wp.height() - h) // 2
                painter.drawImage(0, 0, scaled_wp, sx, sy, w, h)

        # 2. Draw Centered Frosted Acrylic Glass Card (Deepin Style)
        # In 640x480, row 7 is 112px, row 20 is 320px; col 10 is 80px, col 70 is 560px
        card_x = int(w * 0.12)
        card_w = int(w * 0.76)
        card_y = int(h * 0.23)
        card_h = int(h * 0.50)
        corner_r = 16 if w >= 800 else 14

        from PySide6.QtGui import QPainterPath, QBrush, QPen
        path = QPainterPath()
        path.addRoundedRect(QRectF(card_x, card_y, card_w, card_h), corner_r, corner_r)

        # Glass fill
        painter.fillPath(path, QBrush(QColor(15, 23, 42, 130)))
        # Glass border
        painter.strokePath(path, QPen(QColor(255, 255, 255, 45), 1.5))

        # 3. Bottom Action Hint (Green/Cyan matching screenshot)
        font_hint = QFont("Inter", 9 if w == 640 else 10, QFont.Normal)
        painter.setFont(font_hint)
        painter.setPen(QColor("#86efac"))
        painter.drawText(QRectF(0, h - 36, w, 24), Qt.AlignCenter, "Use \u2191 and \u2193 keys to change selection, Enter to confirm")

        painter.end()
        out_file = output_dir / fname
        img.save(str(out_file), "PNG")
        print(f"[OK] Syslinux splash image generated: {out_file.name} ({w}x{h})")


def generate_isolinux_configs(bootloaders_dir: Path):
    """Generates isolinux/syslinux configuration files with LinOS branding."""
    iso_dir = bootloaders_dir / "isolinux"
    iso_dir.mkdir(parents=True, exist_ok=True)

    # 1. isolinux.cfg
    isolinux_cfg = """# LinOS Linux ISOLINUX Master Config
default vesamenu.c32
prompt 0
timeout 50

include menu.cfg
"""
    (iso_dir / "isolinux.cfg").write_text(isolinux_cfg, encoding="utf-8")

    # 2. stdmenu.cfg (Clean colors: no hotkey highlight, soft translucent selection bar)
    stdmenu_cfg = """# LinOS ISOLINUX Standard Menu Colors (Deepin Frosted Style)
menu background splash.png
menu color title        1;37;44   #00000000 #00000000 none
menu color sel          7;37;40   #ffffff   #334155   std
menu color hotsel       7;37;40   #ffffff   #334155   std
menu color unsel        37;40     #cbd5e1   #00000000 std
menu color hotkey       37;40     #cbd5e1   #00000000 std
menu color border       30;44     #00000000 #00000000 none
menu color tabmsg       31;40     #64748b   #00000000 none
menu color cmdmark      1;36;40   #38bdf8   #00000000 none
menu color cmdline      37;40     #ffffff   #00000000 none
menu color timeout_msg  37;40     #94a3b8   #00000000 none
menu color timeout      1;37;40   #38bdf8   #00000000 none
menu color help         37;40     #94a3b8   #00000000 none
menu color msg07        37;40     #94a3b8   #00000000 none
"""
    (iso_dir / "stdmenu.cfg").write_text(stdmenu_cfg, encoding="utf-8")

    # 3. menu.cfg (Menu geometry centered strictly inside the card box)
    menu_cfg = """# LinOS ISOLINUX Menu Layout
include stdmenu.cfg

menu hshift 14
menu width 52
menu margin 9
menu rows 4
menu tabmsgrow 23
menu cmdlinerow 23
menu endrow 26
menu passwordrow 11
menu timeoutrow 24
menu helpmsgrow 26
menu helpmsgendrow 28
menu hiddenrow 0

label live-amd64
    menu label LinOS 1.0.0.202609 Live (amd64)
    menu default
    linux /live/vmlinuz
    initrd /live/initrd.img
    append boot=live components quiet splash username=linos hostname=linos

label live-amd64-failsafe
    menu label LinOS 1.0.0.202609 Live (amd64 fail-safe mode)
    linux /live/vmlinuz
    initrd /live/initrd.img
    append boot=live components memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal username=linos hostname=linos

label memtest
    menu label Bellek Testi (Memtest86+)
    linux /live/memtest
"""
    (iso_dir / "menu.cfg").write_text(menu_cfg, encoding="utf-8")
    (iso_dir / "live.cfg").write_text(menu_cfg, encoding="utf-8")
    (iso_dir / "live.cfg.in").write_text(menu_cfg, encoding="utf-8")

    # 4. Generate identical configuration for syslinux folder
    sys_dir = bootloaders_dir / "syslinux"
    sys_dir.mkdir(parents=True, exist_ok=True)
    for f in ["isolinux.cfg", "stdmenu.cfg", "menu.cfg", "live.cfg", "live.cfg.in"]:
        (sys_dir / f).write_text((iso_dir / f).read_text(encoding="utf-8"), encoding="utf-8")
    (sys_dir / "syslinux.cfg").write_text(isolinux_cfg, encoding="utf-8")

    # 5. grub-efi bootloader config
    grub_efi_dir = bootloaders_dir / "grub-efi"
    grub_efi_dir.mkdir(parents=True, exist_ok=True)
    grub_cfg = """# LinOS EFI Bootloader Configuration
set default=0
set timeout=5

insmod all_video
insmod png
insmod gfxterm

set theme=/boot/grub/themes/linos/theme.txt
loadfont /boot/grub/themes/linos/dejavu_14.pf2 2>/dev/null || true

menuentry "LinOS Linux 1.0.0.202609 Live (amd64)" --class linos --class gnu-linux --class os {
    linux /live/vmlinuz boot=live components quiet splash username=linos hostname=linos
    initrd /live/initrd.img
}

menuentry "LinOS Linux 1.0.0.202609 Live (fail-safe mode)" --class recovery --class gnu-linux --class os {
    linux /live/vmlinuz boot=live components memtest noapic noapm nodma nomce nolapic nomodeset nosmp nosplash vga=normal username=linos hostname=linos
    initrd /live/initrd.img
}
"""
    (grub_efi_dir / "grub.cfg").write_text(grub_cfg, encoding="utf-8")
    (grub_efi_dir / "live.cfg").write_text(grub_cfg, encoding="utf-8")
    (grub_efi_dir / "live.cfg.in").write_text(grub_cfg, encoding="utf-8")

    print("[OK] Isolinux, Syslinux, and GRUB-EFI bootloader configs generated")


def generate_system_id_files(output_dir: Path):
    """Generates /etc/os-release, /etc/issue, /etc/issue.net, /etc/lsb-release for LinOS."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. os-release
    os_release = """NAME="LinOS"
PRETTY_NAME="LinOS Linux 1.0.0.202609 (amd64)"
ID=linos
ID_LIKE=debian
VERSION_ID="1.0.0.202609"
VERSION="1.0.0.202609"
VERSION_CODENAME="rolling"
HOME_URL="https://github.com/onurkolofficial/LinOS_Linux"
SUPPORT_URL="https://github.com/onurkolofficial/LinOS_Linux"
BUG_REPORT_URL="https://github.com/onurkolofficial/LinOS_Linux/issues"
LOGO="linos"
"""
    (output_dir / "os-release").write_text(os_release, encoding="utf-8")

    # 2. lsb-release
    lsb_release = """DISTRIB_ID=LinOS
DISTRIB_RELEASE=1.0.0.202609
DISTRIB_CODENAME=rolling
DISTRIB_DESCRIPTION="LinOS Linux 1.0.0.202609 (amd64)"
"""
    (output_dir / "lsb-release").write_text(lsb_release, encoding="utf-8")

    # 3. issue & issue.net
    issue = "LinOS Linux 1.0.0.202609 \\n \\l\n\n"
    (output_dir / "issue").write_text(issue, encoding="utf-8")
    (output_dir / "issue.net").write_text(issue, encoding="utf-8")

    # 4. hostname
    (output_dir / "hostname").write_text("linos\n", encoding="utf-8")

    print("[OK] System identification files (os-release, lsb-release, issue, hostname) generated")


def main():
    bootloaders_dir = PROJECT_ROOT / "config" / "bootloaders"
    system_dir = PROJECT_ROOT / "config" / "system"

    generate_isolinux_splash(bootloaders_dir / "isolinux")
    generate_isolinux_splash(bootloaders_dir / "syslinux")
    generate_isolinux_configs(bootloaders_dir)
    generate_system_id_files(system_dir)

    print("============================================================")
    print("  [OK] LinOS Bootloader and System Identification Files Generated Successfully!")
    print("============================================================")


if __name__ == "__main__":
    main()
