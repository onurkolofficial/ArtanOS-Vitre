"""Cost of the backdrop repaints a moving window triggers.

During a drag every poll uses a new window geometry, so the slice cache never
hits. This measures that worst case to sanity-check DRAG_POLL_INTERVAL_MS.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication              # noqa: E402
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QImage  # noqa: E402
from PySide6.QtCore import QPoint, QRect                # noqa: E402

app = QApplication(sys.argv)

from src.vitre_shell.core.blur import SharedBlurProvider              # noqa: E402
from src.vitre_shell.core.config import USER_CONFIG_DIR              # noqa: E402


def seed(w=1920, h=1080):
    USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    pm = QPixmap(w * 2, h * 2)          # HiDPI-sized cache, like the real one
    p = QPainter(pm)
    for y in range(0, h * 2, 6):
        p.setPen(QPen(QColor(20 + (y // 6) % 230, 90, 170, 255)))
        p.drawLine(0, y, w * 2, y)
    p.end()
    path = USER_CONFIG_DIR / "_drag_bench.jpg"
    pm.save(str(path))
    SharedBlurProvider.update_cache(pm, wallpaper_path=str(path), intensity=40)


seed()
print("cache boyutu:", end=" ")
g = SharedBlurProvider.get_blurred_pixmap()
print(f"{g.width()}x{g.height()}")


def paint_moving(x, y, w, h):
    geo = QRect(x, y, w, h)
    sl = SharedBlurProvider.get_slice(geo)
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    SharedBlurProvider.paint_frosted_glass(
        painter=p, rect=img.rect(), global_pos=QPoint(x, y),
        tint_color=QColor(15, 20, 30, 160),
        border_color=QColor(255, 255, 255, 30),
        corner_radius=14, blur_enabled=True, border_width=1.0)
    p.end()


N = 60
t0 = time.perf_counter()
for i in range(N):
    paint_moving(100 + i * 3, 80 + i * 2, 1020, 640)
ms = (time.perf_counter() - t0) / N * 1000

print(f"\nhareketli pencerede kare basina: {ms:.2f} ms  ({1000.0 / ms:.1f} fps kapasitesi)")

for interval in (16, 33, 50):
    per_s = 1000.0 / interval
    load = per_s * ms / 100.0
    print(f"  yoklama araligi {interval:>3} ms -> {per_s:5.1f} boyama/s, "
          f"1 cekirdek yuku %{load:5.1f}")

print()
print("Not: degerler CPU/software yolunu olcer; GPU'lu makinede daha hizli olur.")
print("Siddirici azaltma: arvit kaynak buyutmesini 2x yerine ekran cozunurlugune")
print("indirmek dilim kopyalamasini ~4x ucuzlatir (bulaniklik zaten yumuşak).")