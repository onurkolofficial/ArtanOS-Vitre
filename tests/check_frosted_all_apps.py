"""Verifies every migrated app renders the frosted backdrop.

Extends check_frosted_backdrop.py to the whole app set, so a migration that
silently leaves an opaque background behind is caught immediately.
"""
import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication                      # noqa: E402
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QImage  # noqa: E402
from PySide6.QtCore import QPoint                                # noqa: E402

app_qt = QApplication(sys.argv)

from src.vitre_shell.core.blur import SharedBlurProvider        # noqa: E402
from src.vitre_shell.core.config import config, USER_CONFIG_DIR  # noqa: E402

MIGRATED = [
    ("calculator", "VitreCalculatorWindow", "calculator"),
    ("files", "VitreFilesWindow", "files"),
    ("terminal", "TerminalWindow", "terminal"),
    ("archive", "VitreArchiveWindow", "archive"),
    ("camera", "VitreCameraWindow", "camera"),
    ("clock", "VitreClockWindow", "clock"),
    ("debinstaller", "VitreDebInstallerWindow", "debinstaller"),
    ("photos", "VitrePhotosWindow", "photos"),
    ("diskman", "VitreDiskmanWindow", "diskman"),
    ("drivers", "VitreDriversWindow", "drivers"),
    ("mail", "VitreMailWindow", "mail"),
    ("notepad", "VitreNotepadWindow", "notepad"),
    ("quickstart", "VitreQuickstartWindow", "quickstart"),
    ("settings", "SettingsWindow", "settings"),
    ("store", "VitreStoreWindow", "store"),
    ("sysman", "VitreSysmanWindow", "sysman"),
]


def seed():
    USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    pm = QPixmap(1920, 1080)
    p = QPainter(pm)
    for y in range(0, 1080, 6):
        p.setPen(QPen(QColor(20 + (y // 6) % 230, 90, 170, 255)))
        p.drawLine(0, y, 1920, y)
    p.end()
    wp = USER_CONFIG_DIR / "_all_frosted.jpg"
    pm.save(str(wp))
    SharedBlurProvider.update_cache(pm, wallpaper_path=str(wp), intensity=40)


def render(widget):
    img = QImage(widget.size(), QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    widget.render(p, QPoint(0, 0))
    p.end()
    return img


def check(name, cls_name, module):
    try:
        mod = __import__(f"src.vitre_{module}.window", fromlist=[cls_name])
        cls = getattr(mod, cls_name)
    except Exception as e:
        print(f"  {name:<14} IÇE AKTARMA HATASI: {e}")
        return False

    owner = cls.paintEvent.__qualname__
    if "FrostedGlassMixin" not in owner:
        print(f"  {name:<14} paintEvent mixinde degil ({owner})")
        return False

    try:
        w = cls()
    except Exception as e:
        print(f"  {name:<14} PENCERE OLUSTURULAMADI: {type(e).__name__}: {e}")
        return False

    w.show()
    app_qt.processEvents()
    baseline = render(w)

    original = SharedBlurProvider.get_slice.__func__
    try:
        SharedBlurProvider.get_slice = classmethod(lambda cls_, geo: None)
        app_qt.processEvents()
        without = render(w)
    finally:
        SharedBlurProvider.get_slice = classmethod(original)
    app_qt.processEvents()

    diff = total = 0
    for y in range(0, baseline.height(), 4):
        for x in range(0, baseline.width(), 4):
            a, b = baseline.pixelColor(x, y), without.pixelColor(x, y)
            total += 1
            if abs(a.red() - b.red()) + abs(a.green() - b.green()) + \
               abs(a.blue() - b.blue()) > 10:
                diff += 1
    pct = 100.0 * diff / total if total else 0.0
    ok = pct > 2.0
    print(f"  {name:<14} {pct:5.1f}%  {'OK' if ok else 'BULANIK YOK'}")
    try:
        w.close()
    except Exception:
        pass
    return ok


def main():
    seed()
    try:
        config.set("theme.blurEnabled", True, auto_save=False)
    except Exception:
        pass
    results = {}
    for name, cls, mod in MIGRATED:
        results[name] = check(name, cls, mod)
    print()
    bad = [k for k, v in results.items() if not v]
    if bad:
        print("SONUC: BASARISIZ ->", ", ".join(bad))
    else:
        print("SONUC: TUMU GECTI")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())