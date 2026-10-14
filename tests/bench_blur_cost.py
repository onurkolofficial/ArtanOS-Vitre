"""Measures the real cost of the current cached-backdrop blur.

Numbers matter for the decision between
  (1) reusing the shared cached blurred wallpaper  -> paint-only cost
  (3) true live backdrop blur                      -> needs a per-frame
      compositor-side framebuffer read + blur
so we can extrapolate what (3) would cost on this hardware class.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication          # noqa: E402
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen  # noqa: E402
from PySide6.QtCore import QPoint                    # noqa: E402

app = QApplication(sys.argv)

from src.vitre_shell.core.blur import SharedBlurProvider          # noqa: E402
from src.vitre_shell.core.blur_engine import blur_engine          # noqa: E402
from src.vitre_shell.core.config import config, USER_CONFIG_DIR  # noqa: E402


def seed_cache(wall_w=1920, wall_h=1080):
    USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    pm = QPixmap(wall_w, wall_h)
    p = QPainter(pm)
    for y in range(0, wall_h, 6):
        p.setPen(QPen(QColor(20 + (y // 6) % 230, 90, 170, 255)))
        p.drawLine(0, y, wall_w, y)
    p.end()
    wp = USER_CONFIG_DIR / "_bench_wall.jpg"
    pm.save(str(wp))
    SharedBlurProvider.update_cache(pm, wallpaper_path=str(wp), intensity=40)


print("blur_engine backend:", blur_engine.active_backend)
seed_cache()


def timeit(fn, n):
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    return (time.perf_counter() - t0) / n * 1000.0


from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QImage    # noqa: E402

print()
print("--- Mevcut yol: paylasilan onbellekten dilim (uygulama basina) ---")
for (w, h) in ((1020, 640), (1180, 740), (1920, 1080)):
    geo = QRect(0, 0, w, h)
    ms = timeit(lambda: SharedBlurProvider.get_slice(geo), 200)
    print(f"  get_slice {w}x{h:<5} : {ms:7.3f} ms")

print()
print("--- Bir pencerenin tam boyanma maliyeti (dilim + blur cizimi) ---")


def paint_once(w, h):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    SharedBlurProvider.paint_frosted_glass(
        painter=p, rect=img.rect(), global_pos=QPoint(0, 0),
        tint_color=QColor(15, 20, 30, 160),
        border_color=QColor(255, 255, 255, 30),
        corner_radius=14, blur_enabled=True, border_width=1.0)
    p.end()


for (w, h) in ((1020, 640), (1180, 740)):
    ms = timeit(lambda w=w, h=h: paint_once(w, h), 100)
    print(f"  paint {w}x{h:<5}      : {ms:7.3f} ms  "
          f"({1000.0 / ms:6.1f} fps siniri)")

print()
print("--- Canli arka plan bulanikligi icin gereken maliyet ---")
print("(onceki iki satiri UYGULAMA yapar; asagidakiKompozitor yapardi)")
wall = QPixmap(1920, 1080)
p = QPainter(wall)
p.fillRect(0, 0, 1920, 1080, QColor(40, 60, 90))
p.end()

ms = timeit(lambda: blur_engine.blur(wall, intensity="high"), 5)
print(f"  1920x1080 duvar kagidi bulaniklastirma : {ms:8.1f} ms "
      f"(bloklar, kare basina yapilamaz)")

ms_small = timeit(lambda: blur_engine.blur(wall.scaled(480, 270), intensity="high"), 20)
print(f"  480x270 kucultulmus (canli icin olcek)  : {ms_small:8.1f} ms/frame")
print(f"  -> 60 fps butcesi icin gereken         : {1000.0 / 60:.1f} ms/frame")
print(f"  -> yalnizca okuma+bulaniklastirma ile  : {1000.0 / 60 / ms_small:.1f}x kare butcesi eksik")