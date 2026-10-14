"""Renders the three migrated top-level windows offscreen and reports whether
the frosted backdrop actually samples the blurred wallpaper.

Usage:  python tests/check_frosted_backdrop.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication          # noqa: E402
from PySide6.QtGui import QImage, QPainter, QPixmap, QColor, QPen  # noqa: E402
from PySide6.QtCore import QPoint                    # noqa: E402

app = QApplication(sys.argv)

from src.vitre_shell.core.blur import SharedBlurProvider  # noqa: E402
from src.vitre_shell.core.config import config, USER_CONFIG_DIR  # noqa: E402


def seed_blur_cache():
    """Publishes a striped blurred wallpaper the way the shell would."""
    USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    pm = QPixmap(1920, 1080)
    p = QPainter(pm)
    for y in range(0, 1080, 6):
        p.setPen(QPen(QColor(20 + (y // 6) % 230, 90, 170, 255)))
        p.drawLine(0, y, 1920, y)
    p.end()
    wp = USER_CONFIG_DIR / "_frosted_check.jpg"
    pm.save(str(wp))
    SharedBlurProvider.update_cache(pm, wallpaper_path=str(wp), intensity=40)


def render(widget):
    img = QImage(widget.size(), QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    widget.render(p, QPoint(0, 0))
    p.end()
    return img


def variation(img):
    """Colour spread across the frame — a flat tint has almost none."""
    seen = set()
    for y in range(0, img.height(), 5):
        for x in range(0, img.width(), 5):
            c = img.pixelColor(x, y)
            seen.add((c.red() // 12, c.green() // 12, c.blue() // 12))
    return len(seen)


def compare(window, label):
    """Confirms the window actually paints the blurred-wallpaper slice.

    The switch differs per app (files hardcodes blur on, terminal reads its
    own blur_enabled, the calculator mixin reads theme.blurEnabled), so
    toggling one config key proves nothing. Instead the backdrop sampler is
    replaced with a stub: if pixels change, the window was painting it.

    theme.blurEnabled is forced on because the calculator honours it and a
    user who disabled blur must still see the app render correctly.
    """
    try:
        config.set("theme.blurEnabled", True, auto_save=False)
    except Exception:
        pass

    w = window
    w.show()
    app.processEvents()

    baseline = render(w)

    original = SharedBlurProvider.get_slice.__func__
    try:
        SharedBlurProvider.get_slice = classmethod(lambda cls, geo: None)
        app.processEvents()
        without = render(w)
    finally:
        SharedBlurProvider.get_slice = classmethod(original)
    app.processEvents()

    diff = total = 0
    for y in range(0, baseline.height(), 4):
        for x in range(0, baseline.width(), 4):
            a, b = baseline.pixelColor(x, y), without.pixelColor(x, y)
            total += 1
            if abs(a.red() - b.red()) + abs(a.green() - b.green()) + \
               abs(a.blue() - b.blue()) > 10:
                diff += 1
    pct = 100.0 * diff / total if total else 0.0

    out = Path(os.environ.get("TEMP", "/tmp")) / f"frosted_{label}.png"
    baseline.save(str(out))
    status = "OK" if pct > 2.0 else "YOK"
    print(f"{label:<12} duvar_kagidi_ornekleme={pct:5.1f}%  -> {status}   ({out})")
    return pct > 2.0


def main():
    seed_blur_cache()
    results = {}

    from src.vitre_calculator.window import VitreCalculatorWindow
    results["calculator"] = compare(VitreCalculatorWindow(), "calculator")

    from src.vitre_files.window import VitreFilesWindow
    results["files"] = compare(VitreFilesWindow(), "files")

    from src.vitre_terminal.window import TerminalWindow
    results["terminal"] = compare(TerminalWindow(), "terminal")

    print()
    for k, v in results.items():
        print(f"  {k:<12} {'OK' if v else 'BULANIK YOK'}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())