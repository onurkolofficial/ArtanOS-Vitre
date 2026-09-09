"""
Artan Linux Unified Compositor & Frosted Glass Blur Engine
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
from pathlib import Path
from typing import Optional, Union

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


class SharedBlurProvider:
    """
    Provides real-time Gaussian-blurred frosted glass backdrop slices to any
    standalone Artan Linux application (Terminal, Settings, File Manager, Shell)
    by reading a shared high-resolution wallpaper blur cache.
    """
    _cached_pixmap: Optional[QPixmap] = None
    _last_mtime: float = 0.0
    _last_check_time: float = 0.0

    @classmethod
    def get_cache_file(cls) -> Path:
        if sys.platform != "win32":
            return SHARED_BLUR_CACHE_PATH
        return FALLBACK_CACHE_PATH

    @classmethod
    def save_blurred_wallpaper(cls, source_pixmap: QPixmap, intensity: str = "high"):
        """
        Creates a strong, smooth Gaussian-like frosted glass blurred wallpaper using
        iterative box-blur approximation (multiple downscale/upscale passes).

        Each pass downscales to 1/N then upscales back, applying ~sigma=2 Gaussian blur
        per iteration. More passes and lower scale factors give stronger blur.

        Args:
            source_pixmap: The original wallpaper pixmap to blur.
            intensity: Blur intensity level - "low", "medium", "high", "very_high", "ultra".
        """
        if source_pixmap.isNull():
            return

        try:
            cfg = BLUR_INTENSITY_CONFIG.get(intensity, BLUR_INTENSITY_CONFIG["high"])
            passes = cfg["passes"]
            scale_factor = cfg["scale_factor"]

            w = max(320, source_pixmap.width())
            h = max(320, source_pixmap.height())
            current = source_pixmap

            for _ in range(passes):
                small = current.scaled(
                    QSize(max(1, w // scale_factor), max(1, h // scale_factor)),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                current = small.scaled(
                    source_pixmap.size(),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )

            cache_path = cls.get_cache_file()
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            current.save(str(cache_path), "JPG", 92)

            cls._cached_pixmap = current
            cls._last_mtime = time.time()
        except Exception:
            pass

    @classmethod
    def _find_default_wallpaper(cls) -> Optional[Path]:
        """Searches for an available wallpaper image to pre-generate blur cache if missing."""
        try:
            from .config import config
            cur = config.get("wallpaper.current", "")
            if cur:
                p = Path(cur)
                if p.exists() and p.is_file():
                    return p
        except Exception:
            pass

        candidate_dirs = [
            Path(__file__).resolve().parent.parent.parent.parent / "wallpapers",
            Path("/usr/share/backgrounds/linos"),
            Path("/usr/share/wallpapers"),
            Path.home() / ".config" / "vitre" / "wallpapers",
        ]
        for d in candidate_dirs:
            if d.exists() and d.is_dir():
                for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
                    matches = sorted(d.glob(ext))
                    if matches:
                        return matches[0]
        return None

    @classmethod
    def get_blurred_pixmap(cls) -> Optional[QPixmap]:
        """Loads and returns the shared blurred wallpaper pixmap with timestamp cache checking."""
        now = time.time()
        if cls._cached_pixmap and (now - cls._last_check_time) < 1.0:
            return cls._cached_pixmap

        cls._last_check_time = now
        cache_path = cls.get_cache_file()
        if not cache_path.exists():
            # Try fallback path
            cache_path = FALLBACK_CACHE_PATH
            if not cache_path.exists():
                wp = cls._find_default_wallpaper()
                if wp and wp.exists():
                    try:
                        pm = QPixmap(str(wp))
                        if not pm.isNull():
                            cls.save_blurred_wallpaper(pm, intensity="high")
                    except Exception:
                        pass
                if not cache_path.exists():
                    return cls._cached_pixmap

        try:
            mtime = cache_path.stat().st_mtime
            if cls._cached_pixmap is None or mtime > cls._last_mtime:
                pm = QPixmap(str(cache_path))
                if not pm.isNull():
                    cls._cached_pixmap = pm
                    cls._last_mtime = mtime
        except Exception:
            pass

        return cls._cached_pixmap

    @classmethod
    def get_slice(cls, global_geo: QRect, screen_size: Optional[QSize] = None) -> Optional[QPixmap]:
        """
        Extracts the precise crop slice of the blurred wallpaper matching the window's
        global screen position and geometry.
        """
        pm = cls.get_blurred_pixmap()
        if pm is None or pm.isNull():
            return None

        # Determine reference screen size
        if screen_size is None or screen_size.width() <= 0:
            scr = QGuiApplication.primaryScreen()
            screen_size = scr.size() if scr else pm.size()

        # If pixmap dimensions differ from screen, scale coordinates proportionally
        scale_x = pm.width() / max(1, screen_size.width())
        scale_y = pm.height() / max(1, screen_size.height())

        sx = int(global_geo.x() * scale_x)
        sy = int(global_geo.y() * scale_y)
        sw = int(global_geo.width() * scale_x)
        sh = int(global_geo.height() * scale_y)

        # Clamp bounds
        sx = max(0, min(sx, pm.width() - 1))
        sy = max(0, min(sy, pm.height() - 1))
        sw = max(1, min(sw, pm.width() - sx))
        sh = max(1, min(sh, pm.height() - sy))

        crop = pm.copy(sx, sy, sw, sh)
        if crop.size() != global_geo.size():
            crop = crop.scaled(global_geo.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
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
        border_width: Union[int, float] = 1
    ):
        """
        Paints a multi-layer Windows 11-style frosted glass acrylic backdrop:
          1. Strong blurred wallpaper crop slice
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

        # 1. Paint Blurred Backdrop Slice
        if blur_enabled:
            global_geo = QRect(global_pos, rect.size())
            slice_pm = cls.get_slice(global_geo)
            if slice_pm and not slice_pm.isNull():
                painter.drawPixmap(rect, slice_pm)
            else:
                tint_alphas = {"low": 180, "medium": 200, "high": 220, "very_high": 235, "ultra": 245}
                tint_alpha = tint_alphas.get(intensity, 220)
                grad = QLinearGradient(0, 0, 0, rect.height())
                grad.setColorAt(0.0, QColor(24, 32, 47, tint_alpha))
                grad.setColorAt(1.0, QColor(11, 15, 25, min(250, tint_alpha + 10)))
                painter.fillRect(rect, grad)

            # 2. Paint noise grain overlay (Windows Acrylic style)
            noise_pm = _generate_noise_pixmap()
            if not noise_pm.isNull():
                old_op = painter.compositionMode()
                painter.setCompositionMode(QPainter.CompositionMode_Overlay)
                # Tile the noise across the entire rect
                noise_w, noise_h = noise_pm.width(), noise_pm.height()
                for y in range(0, rect.height(), noise_h):
                    for x in range(0, rect.width(), noise_w):
                        painter.drawPixmap(rect.x() + x, rect.y() + y, noise_pm)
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


def enable_linux_blur_atoms(window: QWidget, app_class: str = "linos-app") -> bool:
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


def enable_window_blur(window: QWidget, app_class: str = "linos-app") -> bool:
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
