"""
Artan Linux Boot Splash Animation Generator
Generates the official Artan Linux Plymouth boot theme using the logo from config/grub/themes/artan.
Creates smooth multi-frame cyan glow spinner, progress indicator, and Plymouth script.
"""

import sys
import math
import shutil
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import (
    QImage, QPainter, QColor, QFont, QPen, QBrush, QConicalGradient,
    QRadialGradient, QPainterPath
)
from PySide6.QtCore import Qt, QRectF, QPointF

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.qvitre.svgicons import SvgIconHelper


def generate_boot_logo(output_path: Path):
    """
    Generates high-definition centered Artan Linux branding logo with glow.
    """
    width = 334
    height = 100
    img = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)

    # 1. Glow behind Diamond Icon
    icon_x = 24
    icon_y = 20
    icon_size = 56

    glow = QRadialGradient(icon_x + icon_size / 2, icon_y + icon_size / 2, 45)
    glow.setColorAt(0.0, QColor(56, 189, 248, 110))
    glow.setColorAt(0.6, QColor(56, 189, 248, 30))
    glow.setColorAt(1.0, QColor(56, 189, 248, 0))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(glow))
    painter.drawEllipse(icon_x - 15, icon_y - 15, icon_size + 30, icon_size + 30)

    # 2. Cyan Diamond Logo Icon
    icon_pix = SvgIconHelper.pixmap("artan", "#38bdf8", icon_size)
    painter.drawPixmap(icon_x, icon_y, icon_pix)

    # 3. Text "Artan Linux" in bold white
    font_main = QFont("Inter", 36, QFont.Bold)
    font_main.setStyleStrategy(QFont.PreferAntialias)
    painter.setFont(font_main)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(96, 62, "Artan")

    # 4. Text "Linux" in light cyan
    font_sub = QFont("Inter", 36, QFont.Light)
    font_sub.setStyleStrategy(QFont.PreferAntialias)
    painter.setFont(font_sub)
    painter.setPen(QColor("#38bdf8"))
    painter.drawText(250, 62, "OS")

    painter.end()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path))
    # Also save as watermark.png and header-image.png for two-step/spinner compatibility
    img.save(str(output_path.parent / "watermark.png"))
    img.save(str(output_path.parent / "header-image.png"))
    print(f"[OK] Boot splash logo generated -> {output_path.name}")


def generate_spinner_frames(output_dir: Path, frame_count: int = 36, size: int = 48):
    """
    Generates smooth rotating cyan glowing spinner frames for Plymouth script theme.
    Only spinner-XX.png (02d, single naming) is produced to avoid duplicate clones.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Cleanup legacy duplicate naming (throbber-*, animation-*, 4-digit variants)
    for legacy in list(output_dir.glob("throbber-*.png")) + list(output_dir.glob("animation-*.png")) + list(output_dir.glob("spinner-*.png")):
        try:
            # Keep only spinner-XX.png (02d) canonical form; remove all legacy clones and 4-digit variants
            # The regeneration below will recreate spinner-00..35, so clean everything first to avoid stale clones
            legacy.unlink()
        except Exception:
            pass

    for i in range(frame_count):
        angle = (360.0 / frame_count) * i
        img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)

        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        center = QPointF(size / 2.0, size / 2.0)
        radius = (size - 8) / 2.0

        # Draw smooth conical spinning gradient arc
        painter.save()
        painter.translate(center)
        painter.rotate(angle)

        gradient = QConicalGradient(0, 0, 0)
        gradient.setColorAt(0.0, QColor(56, 189, 248, 255))
        gradient.setColorAt(0.25, QColor(56, 189, 248, 180))
        gradient.setColorAt(0.65, QColor(56, 189, 248, 40))
        gradient.setColorAt(0.85, QColor(56, 189, 248, 0))
        gradient.setColorAt(1.0, QColor(56, 189, 248, 0))

        pen = QPen(QBrush(gradient), 3.5)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)

        rect = QRectF(-radius, -radius, radius * 2, radius * 2)
        painter.drawArc(rect, 0, 270 * 16)
        painter.restore()

        # Center glowing core dot
        core_glow = QRadialGradient(center.x(), center.y(), 10)
        core_glow.setColorAt(0.0, QColor(56, 189, 248, 60))
        core_glow.setColorAt(1.0, QColor(56, 189, 248, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(core_glow))
        painter.drawEllipse(center, 8, 8)

        painter.end()
        # Save only canonical spinner-XX.png (single naming, 2-digit) to avoid duplicate clones
        img.save(str(output_dir / f"spinner-{i:02d}.png"))

    print(f"[OK] Generated {frame_count} spinner frames (spinner-00..{frame_count-1:02d}.png) in {output_dir.name}/")


def generate_progress_bar_assets(output_dir: Path):
    """
    Generates progress bar background box, progress bar fill, and solid black background image.
    """
    # 0. Solid Pure Black 1920x1080 Background
    img_bg = QImage(1920, 1080, QImage.Format_RGB32)
    img_bg.fill(QColor(0, 0, 0))
    img_bg.save(str(output_dir / "background.png"))
    img_bg.save(str(output_dir / "background.jpg"), "JPG", 95)

    # 1. Progress Box (Background pill)
    w, h = 260, 6
    img_box = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img_box.fill(Qt.transparent)
    p = QPainter(img_box)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QBrush(QColor(255, 255, 255, 30)))
    p.setPen(QPen(QColor(255, 255, 255, 50), 1))
    p.drawRoundedRect(0.5, 0.5, w - 1, h - 1, 3, 3)
    p.end()
    img_box.save(str(output_dir / "progress_box.png"))
    img_box.save(str(output_dir / "box.png"))

    # 2. Progress Bar (Cyan fill)
    img_bar = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img_bar.fill(Qt.transparent)
    p = QPainter(img_bar)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QBrush(QColor(56, 189, 248, 230)))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, w, h, 3, 3)
    p.end()
    img_bar.save(str(output_dir / "progress_bar.png"))

    # 3. Password Box & Lock icon
    img_entry = QImage(240, 36, QImage.Format_ARGB32_Premultiplied)
    img_entry.fill(Qt.transparent)
    p = QPainter(img_entry)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QBrush(QColor(15, 23, 42, 220)))
    p.setPen(QPen(QColor(255, 255, 255, 60), 1))
    p.drawRoundedRect(0.5, 0.5, 239, 35, 6, 6)
    p.end()
    img_entry.save(str(output_dir / "entry.png"))

    # 4. Bullet for password characters
    img_bullet = QImage(12, 12, QImage.Format_ARGB32_Premultiplied)
    img_bullet.fill(Qt.transparent)
    p = QPainter(img_bullet)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QBrush(QColor(56, 189, 248, 255)))
    p.setPen(Qt.NoPen)
    p.drawEllipse(1, 1, 10, 10)
    p.end()
    img_bullet.save(str(output_dir / "bullet.png"))

    # 5. Lock Icon
    img_lock = SvgIconHelper.pixmap("lock", "#38bdf8", 22).toImage()
    img_lock.save(str(output_dir / "lock.png"))

    print("[OK] Generated progress bar and interactive prompt assets")


def generate_plymouth_config_and_script(output_dir: Path):
    """
    Generates artan.plymouth theme descriptor, daemon configuration, and artan.script engine code.
    """
    plymouth_file = output_dir / "artan.plymouth"
    plymouth_content = """[Plymouth Theme]
Name=Artan Linux Boot Splash
Description=Artan Linux Modern Glowing Boot Animation
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/artan
ScriptFile=/usr/share/plymouth/themes/artan/artan.script
"""
    # Enforce LF (Plymouth initramfs parser fails with CRLF from Windows checkout)
    plymouth_content = plymouth_content.replace("\r\n", "\n").replace("\r", "\n")
    plymouth_file.write_text(plymouth_content, encoding="utf-8", newline="\n")

    # Generate plymouthd.conf (ShowDelay=0 is critical to eliminate default 5s delay and 3-dots fallback)
    plymouthd_dir = PROJECT_ROOT / "config" / "plymouth"
    plymouthd_dir.mkdir(parents=True, exist_ok=True)
    plymouthd_conf = plymouthd_dir / "plymouthd.conf"
    _plymouthd_text = "[Daemon]\nTheme=artan\nShowDelay=0\nDeviceTimeout=8\n"
    plymouthd_conf.write_text(_plymouthd_text, encoding="utf-8", newline="\n")

    script_file = output_dir / "artan.script"
    script_content = r"""# ===========================================================================
# Artan Linux Modern Glowing Boot Splash Animation Script (Plymouth)
# ===========================================================================

# Screen Dimensions
screen_width = Window.GetWidth();
screen_height = Window.GetHeight();

# 1. Pure Solid Black Background (#000000)
Window.SetBackgroundTopColor(0.0, 0.0, 0.0);
Window.SetBackgroundBottomColor(0.0, 0.0, 0.0);

# 2. Centered Branding Logo
logo.image = Image("logo.png");
logo.sprite = Sprite(logo.image);
logo.x = (screen_width / 2) - (logo.image.GetWidth() / 2);
logo.y = (screen_height / 2) - (logo.image.GetHeight() / 2) - 40;
logo.sprite.SetPosition(logo.x, logo.y, 10);
logo.sprite.SetOpacity(1.0);

# 3. Rotating Cyan Glow Spinner (36 frames) - single naming spinner-XX.png
spinner_count = 36;
for (i = 0; i < spinner_count; i++) {
    index_str = i;
    if (i < 10) index_str = "0" + i;
    spinner_images[i] = Image("spinner-" + index_str + ".png");
}

spinner.sprite = Sprite();
spinner.x = (screen_width / 2) - (spinner_images[0].GetWidth() / 2);
spinner.y = logo.y + logo.image.GetHeight() + 35;
spinner.sprite.SetPosition(spinner.x, spinner.y, 20);
spinner.frame = 0;

# 4. Message / Status Label
message_sprite = Sprite();
message_sprite.SetPosition(screen_width / 2, spinner.y + 60, 30);

# 5. Progress Indicator
progress_box.image = Image("progress_box.png");
progress_box.sprite = Sprite(progress_box.image);
progress_box.x = (screen_width / 2) - (progress_box.image.GetWidth() / 2);
progress_box.y = spinner.y + 250;
progress_box.sprite.SetPosition(progress_box.x, progress_box.y, 15);
progress_box.sprite.SetOpacity(0.0); # hidden by default, shown during updates

progress_bar.image = Image("progress_bar.png");
progress_bar.sprite = Sprite();
progress_bar.sprite.SetPosition(progress_box.x, progress_box.y, 16);

# Animation State
global.time = 0;
global.current_progress = 0.0;
global.target_progress = 0.0;
global.quitting = 0;
global.fade_opacity = 1.0;

# Refresh Callback (Invoked at ~50-60 FPS)
fun refresh_callback() {
    global.time++;

    # Update Spinner frame
    spinner.frame = (spinner.frame + 1) % spinner_count;
    spinner.sprite.SetImage(spinner_images[spinner.frame]);

    # Subtle breathing glow opacity on logo
    pulse = (Math.Sin(global.time * 0.06) * 0.08) + 0.92;
    if (global.quitting == 0) {
        logo.sprite.SetOpacity(pulse);
    }

    # Smooth progress bar interpolation
    if (global.quitting == 1) {
        global.target_progress = 1.0;
        # Fast smooth rush to 100% on shutdown/quit
        global.current_progress = global.current_progress + (1.0 - global.current_progress) * 0.25;
    } else {
        global.current_progress = global.current_progress + (global.target_progress - global.current_progress) * 0.12;
    }

    if (global.current_progress > 0.02) {
        max_w = progress_bar.image.GetWidth();
        new_w = max_w * global.current_progress;
        if (new_w > max_w) new_w = max_w;
        if (new_w > 1) {
            progress_box.sprite.SetOpacity(0.85 * global.fade_opacity);
            cropped = progress_bar.image.Crop(0, 0, new_w, progress_bar.image.GetHeight());
            progress_bar.sprite.SetImage(cropped);
            progress_bar.sprite.SetOpacity(1.0 * global.fade_opacity);
        }
    }

    # If quitting and progress reached 100%, perform smooth fade-out
    if (global.quitting == 1 && global.current_progress >= 0.97) {
        global.fade_opacity = global.fade_opacity - 0.12;
        if (global.fade_opacity < 0.0) global.fade_opacity = 0.0;

        logo.sprite.SetOpacity(global.fade_opacity);
        spinner.sprite.SetOpacity(global.fade_opacity);
        progress_box.sprite.SetOpacity(global.fade_opacity * 0.85);
        progress_bar.sprite.SetOpacity(global.fade_opacity);
    }
}

Plymouth.SetRefreshFunction(refresh_callback);

# Boot Progress Callback
fun progress_callback(duration, progress) {
    if (progress > global.target_progress) {
        global.target_progress = progress;
    }
}

Plymouth.SetBootProgressFunction(progress_callback);

# Status Messages Callback
fun message_callback(text) {
    my_image = Image.Text(text, 0.8, 0.85, 0.9, 1.0, "Inter 11");
    message_sprite.SetImage(my_image);
    message_sprite.SetX((screen_width / 2) - (my_image.GetWidth() / 2));
}

Plymouth.SetMessageFunction(message_callback);

# Smooth Completion & Fade-out on Quit Transition
fun quit_callback() {
    global.quitting = 1;
    global.target_progress = 1.0;
}

Plymouth.SetQuitFunction(quit_callback);
"""
    # Enforce LF for Plymouth script engine (CRLF causes fallback to 3-dots theme)
    script_content = script_content.replace("\r\n", "\n").replace("\r", "\n")
    script_file.write_text(script_content, encoding="utf-8", newline="\n")
    print(f"[OK] Plymouth configuration and script generated -> {script_file.name}")


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    output_dir = PROJECT_ROOT / "config" / "plymouth" / "artan"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"[*] Building Artan Linux Plymouth Boot Splash Theme in {output_dir}...")
    generate_boot_logo(output_dir / "logo.png")
    generate_spinner_frames(output_dir, frame_count=36, size=48)
    generate_progress_bar_assets(output_dir)
    generate_plymouth_config_and_script(output_dir)
    print("[+] Artan Linux Boot Animation generated successfully!")


if __name__ == "__main__":
    main()
