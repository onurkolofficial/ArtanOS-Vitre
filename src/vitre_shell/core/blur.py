"""
ArtanOS Unified Compositor & Frosted Glass Blur Engine
Provides hardware-accelerated frosted glass blur for Picom (X11), Wayfire (Wayland),
Windows Acrylic/Mica, and a high-performance Universal Shared Wallpaper Backdrop Cache
that works in standalone processes and all VM/software-rendering environments.

The frosted glass effect uses a multi-layer approach inspired by Windows 11 Acrylic:
  1. Strong multi-pass Gaussian blur (software-rendered)
  2. Subtle monochrome noise grain overlay to obscure remaining detail
  3. Translucent color tint
  4. 1px specular highlight border
"""

import os
import sys
import ctypes
import time
import random
import tempfile
from collections import OrderedDict
from pathlib import Path
from typing import Optional, Union, List

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRect, QPoint, QSize
from PySide6.QtGui import (
    QGuiApplication, QPainter, QPixmap, QImage, QColor, QPainterPath,
    QPen, QBrush, QLinearGradient, QRadialGradient
)

SHARED_BLUR_CACHE_PATH = Path("/tmp/artan_blurred_wallpaper.jpg")
FALLBACK_CACHE_PATH = Path.home() / ".cache" / "artan" / "blurred_wallpaper.jpg"

BLUR_INTENSITY_CONFIG = {
    "low":      {"passes": 4,  "scale_factor": 8,  "desc": "Hafif bulaniklik"},
    "medium":   {"passes": 6,  "scale_factor": 6,  "desc": "Orta bulaniklik"},
    "high":     {"passes": 9,  "scale_factor": 4,  "desc": "Guclu bulaniklik"},
    "very_high":{"passes": 13, "scale_factor": 4,  "desc": "Cok guclu bulaniklik"},
    "ultra":    {"passes": 18, "scale_factor": 4,  "desc": "Maksimum bulaniklik"},
}

# Faz 0: blur geçişlerini tam çözünürlükte değil, kapaklı çalışma
# çözünürlüğünde yap (görünüm aynı — blur zaten detayı yok eder —
# maliyet ~ (W*H / cap^2) oranında düşer).
BLUR_WORKING_MAX_DIM = 960


# Windows DWM structures for Acrylic / Mica
if sys.platform == "win32":
    class ACCENT_POLICY(ctypes.Structure):
        _fields_ = [
            ("AccentState", ctypes.c_int),
            ("AccentFlags", ctypes.c_int),
            ("GradientColor", ctypes.c_int),
            ("AnimationId", ctypes.c_int),
        ]

    class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
        _fields_ = [
            ("Attribute", ctypes.c_int),
            ("Data", ctypes.c_void_p),
            ("SizeOfData", ctypes.c_size_t),
        ]

    class MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]


_noise_cache: Optional[QPixmap] = None
_NOISE_CACHE_SIZE = (256, 256)

def _generate_noise_pixmap(size: tuple = (256, 256)) -> QPixmap:
    """Generate a tiled monochrome noise grain texture for frosted glass overlay."""
    global _noise_cache
    if _noise_cache is not None and not _noise_cache.isNull():
        return _noise_cache
    w, h = size
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(Qt.transparent)
    rng = random.Random(42)
    for y in range(h):
        for x in range(w):
            v = rng.randint(0, 255)
            img.setPixelColor(x, y, QColor(v, v, v, 6))
    pm = QPixmap.fromImage(img)
    _noise_cache = pm
    return pm


# Faz 0: döşenmiş noise önbelleği. Her boyamada nx*ny adet drawPixmap
# yerine boyuta göre bir kez döşenmiş tek pixmap çizilir — pikseller aynı.
_tiled_noise_cache: dict = {}


def _get_tiled_noise_pixmap(w: int, h: int) -> QPixmap:
    """Returns a pre-tiled noise pixmap of (w, h), cached per size bucket."""
    base = _generate_noise_pixmap()
    if base.isNull() or w <= 0 or h <= 0:
        return base
    # 64px kova: yakın boyutlar aynı önbelleği paylaşır (bellek sınırlı)
    bw = max(64, ((int(w) + 63) // 64) * 64)
    bh = max(64, ((int(h) + 63) // 64) * 64)
    key = (bw, bh)
    cached = _tiled_noise_cache.get(key)
    if cached is not None and not cached.isNull():
        # Önbellek isabeti: sözlük sırasını tazele (basit LRU)
        try:
            del _tiled_noise_cache[key]
        except KeyError:
            pass
        _tiled_noise_cache[key] = cached
        return cached
    tiled = QPixmap(bw, bh)
    tiled.fill(Qt.transparent)
    p = QPainter(tiled)
    try:
        nw, nh = base.width(), base.height()
        for y in range(0, bh, nh):
            for x in range(0, bw, nw):
                p.drawPixmap(x, y, base)
    finally:
        p.end()
    _tiled_noise_cache[key] = tiled
    while len(_tiled_noise_cache) > 8:
        try:
            _tiled_noise_cache.pop(next(iter(_tiled_noise_cache)))
        except Exception:
            break
    return tiled


class SharedBlurProvider:
    """
    Provides real-time Gaussian-blurred frosted glass backdrop slices to any
    standalone ArtanOS application (Terminal, Settings, File Manager, Shell)
    by reading a shared high-resolution wallpaper blur cache.
    """
    _cached_pixmap: Optional[QPixmap] = None
    _cached_wallpaper_path: str = ""
    _cached_intensity: str = ""
    _last_mtime: float = 0.0
    _last_check_time: float = 0.0

    # Bumped whenever the source blurred pixmap changes, so cached slices
    # from a previous wallpaper/intensity are discarded.
    _generation: int = 0

    # LRU of already-sliced backdrops. Slicing the shared cache costs
    # ~15 ms because it copies out of a multi-megapixel pixmap; a window
    # repaints far more often than it moves.
    _slice_cache: "OrderedDict[tuple, QPixmap]" = OrderedDict()
    _slice_cache_max: int = 24

    @classmethod
    def _store_slice(cls, key, pixmap: QPixmap) -> None:
        cls._slice_cache[key] = pixmap
        cls._slice_cache.move_to_end(key)
        while len(cls._slice_cache) > cls._slice_cache_max:
            try:
                cls._slice_cache.popitem(last=False)
            except Exception:
                break

    @classmethod
    def invalidate_slices(cls) -> None:
        """Drops cached slices after a wallpaper/intensity change."""
        cls._slice_cache.clear()

    @classmethod
    def notify_cache_updated(cls) -> None:
        """Forces the next ``get_blurred_pixmap`` to re-read the shared cache.

        The fast path re-stats the cache file at most twice a second.  A window
        that noticed the republish itself must not miss that reload (and then
        rebuild its slices from the previous pixmap), so reset the throttle.
        """
        cls._last_check_time = 0.0
        cls.invalidate_slices()

    @classmethod
    def get_cache_file(cls) -> Path:
        if sys.platform != "win32":
            return SHARED_BLUR_CACHE_PATH
        return FALLBACK_CACHE_PATH

    @classmethod
    def get_meta_file(cls) -> Path:
        cache_path = cls.get_cache_file()
        return cache_path.parent / (cache_path.stem + ".meta")

    # ------------------------------------------------------------------
    # Cache files are shared by every process, so they must be published
    # atomically.  Writing the JPEG in place let a window repaint between
    # the truncate and the final byte; the partial decode showed up as a
    # black, broken band across the frosted background until the next
    # intensity change rewrote the cache.
    # ------------------------------------------------------------------
    @staticmethod
    def _replace_atomic(tmp_path, final_path) -> None:
        last_error = None
        for attempt in range(6):
            try:
                os.replace(str(tmp_path), str(final_path))
                return
            except OSError as exc:
                last_error = exc
                time.sleep(0.02 * (attempt + 1))
        if last_error is not None:
            raise last_error

    @classmethod
    def _save_pixmap_atomic(cls, pixmap: QPixmap, path: Path) -> bool:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=path.stem + ".", suffix=".tmp", dir=str(path.parent)
        )
        os.close(fd)
        try:
            if not pixmap.save(tmp_name, "JPG", 92):
                return False
            try:
                with open(tmp_name, "rb") as f:
                    os.fsync(f.fileno())
            except Exception:
                pass
            cls._replace_atomic(tmp_name, path)
            return True
        finally:
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except Exception:
                pass

    @classmethod
    def _write_text_atomic(cls, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except Exception:
                    pass
            cls._replace_atomic(tmp_name, path)
        finally:
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except Exception:
                pass

    @staticmethod
    def _is_complete_jpeg(path: Path) -> bool:
        """A JPEG must end with the EOI marker; a truncated file is unusable."""
        try:
            if path.stat().st_size < 4:
                return False
            with open(path, "rb") as f:
                f.seek(-2, os.SEEK_END)
                return f.read(2) == b"\xff\xd9"
        except Exception:
            return False

    @classmethod
    def _get_wallpaper_dirs(cls) -> List[Path]:
        return [
            Path(__file__).resolve().parent.parent.parent.parent / "wallpapers",
            Path(__file__).resolve().parents[2] / "wallpapers" if len(Path(__file__).resolve().parents) > 2 else Path("/usr/share/backgrounds/artan"),
            Path("/usr/share/backgrounds/artan"),
            Path("/usr/share/wallpapers"),
            Path.home() / ".config" / "vitre" / "wallpapers",
            Path.home() / "Pictures" / "Wallpapers",
            Path.home() / ".local/share/wallpapers",
        ]

    @classmethod
    def get_current_wallpaper_path(cls) -> Optional[Path]:
        """Resolves the currently active wallpaper image path from service, config or known folders."""
        env_wp = os.environ.get("VITRE_INSTALLER_WALLPAPER", "").strip()
        if env_wp:
            p = Path(env_wp)
            if p.exists() and p.is_file():
                return p

        try:
            from src.vitre_shell.services.wallpaper_service import wallpaper_service
            wallpaper_service.reload_from_config()
            if wallpaper_service.current_wallpaper:
                p = Path(wallpaper_service.current_wallpaper)
                if p.exists() and p.is_file():
                    return p
        except Exception:
            pass

        try:
            from .config import config
            cur = config.get("wallpaper.current", "")
            if cur:
                p = Path(cur)
                if p.exists() and p.is_file():
                    return p
                # Check candidate directories if cur is a filename
                for d in cls._get_wallpaper_dirs():
                    cand = d / cur
                    if cand.exists() and cand.is_file():
                        return cand
        except Exception:
            pass

        for d in cls._get_wallpaper_dirs():
            if d.exists() and d.is_dir():
                wp3 = d / "wallpaper_3.jpg"
                if wp3.exists() and wp3.is_file():
                    return wp3
                for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
                    matches = sorted(d.glob(ext))
                    if matches:
                        return matches[0]
        return None

    @classmethod
    def ensure_wallpaper_blur_cache(cls, wallpaper_path: Optional[str] = None, intensity: str = "high") -> Optional[QPixmap]:
        """
        Ensures the blurred wallpaper cache is generated and ready in memory and disk.
        Used when launching standalone frosted windows (e.g. vitre-installer in install mode)
        without vitre-shell running.
        """
        wp_path = Path(wallpaper_path) if wallpaper_path else cls.get_current_wallpaper_path()
        if wp_path and wp_path.exists() and wp_path.is_file():
            src_pm = QPixmap(str(wp_path))
            if not src_pm.isNull():
                cls.save_blurred_wallpaper(src_pm, intensity=intensity, wallpaper_path=str(wp_path))
                return cls._cached_pixmap
        return cls.get_blurred_pixmap()

    @classmethod
    def update_cache(cls, pixmap: QPixmap, wallpaper_path: str = "", intensity: str = "high"):
        """
        Directly sets the pre-rendered blurred pixmap in-memory and syncs to shared disk cache.
        Used by Desktop shell to avoid redundant blur passes across child/embedded windows.
        """
        if pixmap.isNull():
            return
        resolved_wp = str(Path(wallpaper_path).resolve()) if wallpaper_path else ""
        cls._cached_pixmap = pixmap
        cls._cached_wallpaper_path = resolved_wp
        cls._cached_intensity = intensity
        cls._last_check_time = time.time()
        # New source pixels: every cached slice is stale.
        cls._generation += 1
        cls.invalidate_slices()

        try:
            cache_path = cls.get_cache_file()
            if cls._save_pixmap_atomic(pixmap, cache_path):
                cls._last_mtime = cache_path.stat().st_mtime
                meta_file = cls.get_meta_file()
                cls._write_text_atomic(meta_file, f"{resolved_wp}|{intensity}")
        except Exception:
            pass

    @classmethod
    def save_blurred_wallpaper(cls, source_pixmap: QPixmap, intensity: str = "high", wallpaper_path: str = ""):
        """
        Creates a strong, smooth frosted glass blurred wallpaper.
        Delegates to the central BlurEngine which selects GPU or CPU backend
        based on hardware availability and user preference (theme.blurBackend).
        """
        if source_pixmap.isNull():
            return

        try:
            from src.vitre_shell.core.blur_engine import blur_engine
            blurred = blur_engine.blur(source_pixmap, intensity=intensity)
            if blurred is not None and not blurred.isNull():
                cls.update_cache(blurred, wallpaper_path=wallpaper_path, intensity=intensity)
        except Exception:
            pass

    @classmethod
    def current_intensity(cls) -> str:
        """The blur strength the user picked.

        One definition on purpose: the shell publishes the shared cache and
        every app process re-checks it against this value. Two different
        fallbacks used to make them disagree and regenerate the wallpaper
        over each other, which is what made the intensity control look dead.
        """
        try:
            from .config import config
            return str(config.get("wallpaper.blurIntensity", "high"))
        except Exception:
            return "high"

    @classmethod
    def get_blurred_pixmap(cls) -> Optional[QPixmap]:
        """Loads and returns the shared blurred wallpaper pixmap, validated against the active wallpaper and blur intensity."""
        active_wp = cls.get_current_wallpaper_path()
        active_wp_str = str(active_wp.resolve()) if active_wp else ""

        current_intensity = cls.current_intensity()

        # Fast path: in-memory cached pixmap matches the active wallpaper and
        # intensity.  Even then, re-check the shared cache file once in a while
        # so a republish by another process (same wallpaper + intensity, e.g.
        # after a design change) is picked up instead of pinned forever.
        if cls._cached_pixmap and not cls._cached_pixmap.isNull():
            matches = (not active_wp_str or cls._cached_wallpaper_path == active_wp_str) and (
                not cls._cached_intensity or cls._cached_intensity == current_intensity
            )
            if matches:
                now = time.time()
                still_fresh = True
                if now - cls._last_check_time >= 0.5:
                    cls._last_check_time = now
                    try:
                        still_fresh = (
                            cls.get_cache_file().stat().st_mtime <= cls._last_mtime
                        )
                    except Exception:
                        still_fresh = True
                if still_fresh:
                    return cls._cached_pixmap

        cache_path = cls.get_cache_file()
        meta_file = cls.get_meta_file()

        # Check if disk cache matches active wallpaper and intensity
        disk_valid = False
        if cache_path.exists() and meta_file.exists():
            try:
                meta_content = meta_file.read_text(encoding="utf-8").strip()
                parts = meta_content.split("|")
                cached_wp = parts[0] if parts else ""
                cached_int = parts[1] if len(parts) > 1 else ""
                if cached_wp == active_wp_str and (not current_intensity or cached_int == current_intensity):
                    disk_valid = cls._is_complete_jpeg(cache_path)
            except Exception:
                disk_valid = False

        if not disk_valid and active_wp and active_wp.exists():
            # Disk cache is stale or missing; regenerate for active wallpaper with current intensity
            try:
                pm = QPixmap(str(active_wp))
                if not pm.isNull():
                    cls.save_blurred_wallpaper(pm, intensity=current_intensity, wallpaper_path=active_wp_str)
                    return cls._cached_pixmap
            except Exception:
                pass

        if cache_path.exists() and cls._is_complete_jpeg(cache_path):
            try:
                mtime = cache_path.stat().st_mtime
                if cls._cached_pixmap is None or mtime > cls._last_mtime or cls._cached_wallpaper_path != active_wp_str or cls._cached_intensity != current_intensity:
                    # QPixmap.load() keeps a file-name keyed cache, so a cache
                    # rewritten under the same path can decode to the old
                    # pixels.  QImage always reads the current bytes.
                    img = QImage(str(cache_path))
                    pm = QPixmap.fromImage(img) if not img.isNull() else QPixmap()
                    if not pm.isNull():
                        cls._cached_pixmap = pm
                        cls._cached_wallpaper_path = active_wp_str
                        cls._cached_intensity = current_intensity
                        cls._last_mtime = mtime
                        cls._last_check_time = time.time()
                        # Another process (the shell) republished the cache.
                        cls._generation += 1
                        cls.invalidate_slices()
            except Exception:
                pass

        return cls._cached_pixmap

    @classmethod
    def _get_screen_cover(cls, pm: QPixmap, sw: int, sh: int, gen: int) -> QPixmap:
        """Returns a cached (sw, sh) aspect-covered + center-cropped blurred wallpaper."""
        if pm.width() == sw and pm.height() == sh:
            return pm
        cache = getattr(cls, "_screen_cover_cache", None)
        if cache is None:
            cache = {}
            cls._screen_cover_cache = cache
        ck = (sw, sh, gen, pm.cacheKey())
        cached = cache.get(ck)
        if cached is not None and not cached.isNull():
            return cached
        scaled = pm.scaled(
            QSize(sw, sh),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        cx = max(0, (scaled.width() - sw) // 2)
        cy = max(0, (scaled.height() - sh) // 2)
        cover = scaled.copy(cx, cy, sw, sh)
        if len(cache) >= 4:
            cache.clear()
        cache[ck] = cover
        return cover

    @classmethod
    def get_slice(cls, global_geo: QRect, screen_size: Optional[QSize] = None) -> Optional[QPixmap]:
        """
        Extracts the precise crop slice of the blurred wallpaper matching the window's
        global screen position and geometry.

        The on-screen wallpaper is rendered with KeepAspectRatioByExpanding
        (aspect-cover) + center-crop (see WallpaperLayer / Desktop
       ._update_blurred_backdrop). The shared blur cache keeps the source
        aspect, so a naive linear stretch mapping misaligns everywhere
        except the screen center (left shift, right-edge squeeze). This
        method replicates the exact cover mapping so every window samples
        the same pixels the compositor shows behind it.
        """
        pm = cls.get_blurred_pixmap()
        if pm is None or pm.isNull():
            return None
        if global_geo.width() <= 0 or global_geo.height() <= 0:
            return None

        # Determine the screen containing the window (multi-monitor aware).
        # An explicit screen_size (tests / callers with known geometry)
        # overrides the detected screen size but keeps its origin.
        scr = None
        screen_geo = None
        try:
            scr = QGuiApplication.screenAt(global_geo.center())
            if scr is None:
                scr = QGuiApplication.primaryScreen()
            if scr is not None:
                screen_geo = scr.geometry()
        except Exception:
            scr = None
        if screen_size is not None and screen_size.width() > 0 and screen_size.height() > 0:
            ox = screen_geo.x() if screen_geo is not None else 0
            oy = screen_geo.y() if screen_geo is not None else 0
            screen_geo = QRect(ox, oy, screen_size.width(), screen_size.height())
        elif screen_geo is None:
            scr2 = None
            try:
                scr2 = QGuiApplication.primaryScreen()
            except Exception:
                scr2 = None
            if scr2 is not None:
                screen_geo = scr2.geometry()
            else:
                screen_geo = QRect(0, 0, pm.width(), pm.height())
        screen_size = screen_geo.size()

        sw = max(1, screen_size.width())
        sh = max(1, screen_size.height())
        pw = max(1, pm.width())
        ph = max(1, pm.height())

        # Screen-local coordinates (virtual-desktop -> screen-local).
        lx = global_geo.x() - screen_geo.x()
        ly = global_geo.y() - screen_geo.y()
        gw = global_geo.width()
        gh = global_geo.height()

        # Aspect-cover mapping: wallpaper scaled by
        #   scale_cover = max(sw/pw, sh/ph), then center-cropped.
        scale_cover = max(sw / float(pw), sh / float(ph))
        if scale_cover <= 0:
            return None
        scaled_w = pw * scale_cover
        scaled_h = ph * scale_cover
        crop_x = (scaled_w - sw) / 2.0
        crop_y = (scaled_h - sh) / 2.0

        # Window rect -> blurred-pixmap coordinates (float, then rounded).
        src_x_f = (lx + crop_x) / scale_cover
        src_y_f = (ly + crop_y) / scale_cover
        src_w_f = gw / scale_cover
        src_h_f = gh / scale_cover

        sx = int(round(src_x_f))
        sy = int(round(src_y_f))
        sw_pm = int(round(src_x_f + src_w_f)) - sx
        sh_pm = int(round(src_y_f + src_h_f)) - sy
        sw_pm = max(1, sw_pm)
        sh_pm = max(1, sh_pm)

        # Intersection with pixmap bounds. Fully on-screen windows always
        # hit the fast path below; off-screen parts are padded instead of
        # squeezed (squeezing caused the right-edge "wave" distortion).
        ix0 = max(0, sx)
        iy0 = max(0, sy)
        ix1 = min(pw, sx + sw_pm)
        iy1 = min(ph, sy + sh_pm)
        if ix1 <= ix0 or iy1 <= iy0:
            return None

        # Slicing a 3K-wide pixmap costs ~15 ms (copy + smooth scale), which
        # caps a window's repaint rate at ~50 fps. Windows repaint often at an
        # unchanged geometry (hover, focus, cursor changes), so cache the
        # slice. The key includes the source generation so a wallpaper or
        # intensity change invalidates it.
        gen = cls._generation
        key = (lx, ly, gw, gh, screen_geo.x(), screen_geo.y(), sw, sh, gen, pm.cacheKey())
        cached = cls._slice_cache.get(key)
        if cached is not None and not cached.isNull():
            # Refresh LRU position.
            del cls._slice_cache[key]
            cls._slice_cache[key] = cached
            return cached

        # Fast path for fully on-screen rects: slice directly 1:1 from the
        # cached screen-covered blurred wallpaper (avoids 15 ms smooth scale
        # on every frame of a slide animation).
        if 0 <= lx and 0 <= ly and (lx + gw) <= sw and (ly + gh) <= sh:
            screen_pm = cls._get_screen_cover(pm, sw, sh, gen)
            if not screen_pm.isNull():
                crop = screen_pm.copy(lx, ly, gw, gh)
                if not crop.isNull():
                    cls._store_slice(key, crop)
                    return crop

        crop = pm.copy(ix0, iy0, ix1 - ix0, iy1 - iy0)
        if crop.isNull():
            return None

        # Fast path: fully visible — single smooth scale back to window size
        # (≈1:1, only rounding residue).
        if ix0 == sx and iy0 == sy and (ix1 - ix0) == sw_pm and (iy1 - iy0) == sh_pm:
            if crop.size() != global_geo.size():
                crop = crop.scaled(global_geo.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            cls._store_slice(key, crop)
            return crop

        # Partial visibility (window straddles screen edge): compose an
        # exactly-sized target, draw the visible part at its correct offset.
        try:
            target = QPixmap(gw, gh)
            target.fill(Qt.transparent)
            p = QPainter(target)
            try:
                # Source offset within requested slice -> dest offset (screen px).
                vis_dx_f = (ix0 - sx) * scale_cover
                vis_dy_f = (iy0 - sy) * scale_cover
                vis_dw_f = (ix1 - ix0) * scale_cover
                vis_dh_f = (iy1 - iy0) * scale_cover
                dest_rect = QRect(int(round(vis_dx_f)), int(round(vis_dy_f)),
                                  max(1, int(round(vis_dx_f + vis_dw_f)) - int(round(vis_dx_f))),
                                  max(1, int(round(vis_dy_f + vis_dh_f)) - int(round(vis_dy_f))))
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                p.drawPixmap(dest_rect, crop)
            finally:
                p.end()
            cls._store_slice(key, target)
            return target
        except Exception:
            # Last resort: return visible part scaled (better than nothing).
            try:
                return crop.scaled(global_geo.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            except Exception:
                return crop

    @classmethod
    def paint_frosted_glass(
        cls,
        painter: QPainter,
        rect: QRect,
        global_pos: QPoint,
        tint_color: QColor = QColor(15, 23, 42, 210),
        border_color: QColor = QColor(255, 255, 255, 36),
        corner_radius: int = 10,
        blur_enabled: bool = True,
        intensity: str = "high",
        border_width: Union[int, float] = 1,
        compositor_blur: bool = False,
    ):
        """
        Paints a multi-layer Windows 11-style frosted glass acrylic backdrop:
          1. Strong blurred wallpaper crop slice (or hardware compositor blur pass)
          2. Monochrome noise grain overlay (obscures remaining detail)
          3. Translucent color tint
          4. Crisp specular highlight border (thickness customizable for active window focus)
        """
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        path = QPainterPath()
        adj_rect = rect.adjusted(0, 0, -1, -1)
        r = float(corner_radius)
        path.addRoundedRect(adj_rect, r, r)
        painter.setClipPath(path)

        # 1. Paint Blurred Backdrop Slice (skipped when compositor hardware blur is active)
        if blur_enabled:
            drew_precomposited_noise = False
            if not compositor_blur:
                eff_intensity = intensity
                if eff_intensity == "high":
                    eff_intensity = cls.current_intensity()
                global_geo = QRect(global_pos, rect.size())
                slice_pm = cls.get_slice(global_geo)
                if slice_pm and not slice_pm.isNull():
                    noisy_cache = getattr(cls, "_noisy_slice_cache", None)
                    if noisy_cache is None:
                        noisy_cache = OrderedDict()
                        cls._noisy_slice_cache = noisy_cache
                    n_key = (slice_pm.cacheKey(), rect.width(), rect.height())
                    noisy_pm = noisy_cache.get(n_key)
                    if noisy_pm is None or noisy_pm.isNull():
                        noise_pm = _get_tiled_noise_pixmap(rect.width(), rect.height())
                        if not noise_pm.isNull():
                            noisy_pm = QPixmap(slice_pm.size())
                            np = QPainter(noisy_pm)
                            np.drawPixmap(0, 0, slice_pm)
                            np.setCompositionMode(QPainter.CompositionMode_Overlay)
                            np.drawPixmap(QRect(0, 0, noisy_pm.width(), noisy_pm.height()), noise_pm)
                            np.end()
                            if len(noisy_cache) >= 64:
                                noisy_cache.popitem(last=False)
                            noisy_cache[n_key] = noisy_pm
                    if noisy_pm is not None and not noisy_pm.isNull():
                        painter.drawPixmap(rect, noisy_pm)
                        drew_precomposited_noise = True
                    else:
                        painter.drawPixmap(rect, slice_pm)
                else:
                    tint_alphas = {"low": 180, "medium": 200, "high": 220, "very_high": 235, "ultra": 245}
                    tint_alpha = tint_alphas.get(eff_intensity, 220)
                    grad = QLinearGradient(0, 0, 0, rect.height())
                    grad.setColorAt(0.0, QColor(24, 32, 47, tint_alpha))
                    grad.setColorAt(1.0, QColor(11, 15, 25, min(250, tint_alpha + 10)))
                    painter.fillRect(rect, grad)

            # 2. Paint noise grain overlay (Windows Acrylic style)
            if not drew_precomposited_noise:
                noise_pm = _get_tiled_noise_pixmap(rect.width(), rect.height())
                if not noise_pm.isNull():
                    old_op = painter.compositionMode()
                    painter.setCompositionMode(QPainter.CompositionMode_Overlay)
                    painter.drawPixmap(rect, noise_pm)
                    painter.setCompositionMode(old_op)

        # 3. Paint Translucent Tint Overlay
        if not blur_enabled:
            tint_color = QColor(tint_color)
            tint_color.setAlpha(255)
        painter.fillRect(rect, tint_color)

        # 4. Paint Crisp Specular Glass Outline Border (Dynamic width on focus)
        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        bw = float(border_width)
        painter.setPen(QPen(border_color, bw))
        if bw > 1.0:
            bw_offset = int(bw / 2)
            border_rect = rect.adjusted(bw_offset, bw_offset, -bw_offset - 1, -bw_offset - 1)
        else:
            border_rect = adj_rect
        painter.drawRoundedRect(border_rect, r, r)

        painter.restore()


# ------------------------------------------------------------------------------
# Native OS Compositor Blur Activation
# ------------------------------------------------------------------------------
def is_wsl() -> bool:
    try:
        if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
            return True
        p = Path("/proc/version")
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="ignore").lower()
            if "microsoft" in txt or "wsl" in txt:
                return True
    except Exception:
        pass
    return False


def is_picom_running() -> bool:
    if sys.platform == "win32" or is_wsl():
        return False
    try:
        import subprocess
        res = subprocess.run(["pgrep", "-x", "picom"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return res.returncode == 0
    except Exception:
        return False


def enable_linux_blur_atoms(window: QWidget, app_class: str = "vitre-app") -> bool:
    if is_wsl():
        return False

    platform = ""
    try:
        platform = QGuiApplication.platformName().lower()
    except Exception:
        platform = ""

    window.setProperty("WM_CLASS", app_class)
    window.setProperty("class_g", app_class)

    # 1. Wayland Compositor Blur (Wayfire, KWin Wayland)
    if "wayland" in platform:
        wh = window.windowHandle()
        if wh:
            try:
                wh.setProperty("kwin_blur", True)
                wh.setProperty("deepin_blur", True)
                wh.setProperty("wayfire_blur", True)
            except Exception:
                pass
        window.setProperty("deepin_blur", True)
        window.setProperty("wayfire_blur", True)
        return True

    # 2. X11 Compositor Blur (Picom / KWin X11)
    if "xcb" in platform or "x11" in platform or sys.platform.startswith("linux"):
        wh = window.windowHandle()
        if wh:
            try:
                wh.setProperty("_KDE_NET_WM_BLUR_BEHIND_REGION", True)
                wh.setProperty("blurBehindWindowEnabled", True)
            except Exception:
                pass
        window.setProperty("_KDE_NET_WM_BLUR_BEHIND_REGION", True)
        window.setProperty("blurBehindWindowEnabled", True)
        return True

    return False


def enable_window_blur(window: QWidget, app_class: str = "vitre-app") -> bool:
    """Universal entry point to enable hardware-accelerated frosted glass blur."""
    if sys.platform == "win32":
        try:
            hwnd = int(window.winId())
            dwmapi = ctypes.windll.dwmapi
            user32 = ctypes.windll.user32

            margins = MARGINS(-1, -1, -1, -1)
            dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))

            dark_mode = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_mode), ctypes.sizeof(dark_mode))

            accent = ACCENT_POLICY()
            accent.AccentState = 4  # ACCENT_ENABLE_BLURBEHIND / ACRYLIC
            accent.AccentFlags = 0x20 | 0x40
            accent.GradientColor = 0x99101010
            accent.AnimationId = 0

            data = WINDOWCOMPOSITIONATTRIBDATA()
            data.Attribute = 19  # WCA_ACCENT_POLICY
            data.Data = ctypes.cast(ctypes.byref(accent), ctypes.c_void_p)
            data.SizeOfData = ctypes.sizeof(accent)

            if hasattr(user32, "SetWindowCompositionAttribute"):
                user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))

            window.setProperty("_native_blur_active", True)
            return True
        except Exception:
            return False

    ok = enable_linux_blur_atoms(window, app_class)
    try:
        window.setProperty("_native_blur_active", bool(ok))
    except Exception:
        pass
    return bool(ok)


def disable_window_blur(window: QWidget):
    try:
        window.setProperty("_native_blur_active", False)
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            hwnd = int(window.winId())
            user32 = ctypes.windll.user32
            accent = ACCENT_POLICY()
            accent.AccentState = 0
            data = WINDOWCOMPOSITIONATTRIBDATA()
            data.Attribute = 19
            data.Data = ctypes.cast(ctypes.byref(accent), ctypes.c_void_p)
            data.SizeOfData = ctypes.sizeof(accent)
            if hasattr(user32, "SetWindowCompositionAttribute"):
                user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))
        except Exception:
            pass


__all__ = [
    "SharedBlurProvider",
    "enable_window_blur",
    "disable_window_blur",
    "is_picom_running",
    "is_wsl",
    "BLUR_INTENSITY_CONFIG"
]
