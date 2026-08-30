"""
LinOS Settings - Main Application Window (LinOS Ayarlar)
Features:
 - Frosted glass translucent backdrop with native blur support
 - Active window focus indicator with sleek blue glass border
 - Full 8-direction edge & corner window resizing with interactive cursor indicators
 - Smart maximize that respects desktop work area & panels (dual & single panel modes)
 - Monochrome black & white theme styling
 - Custom drag-enabled title bar with window controls
 - Touch-friendly navigation buttons & crisp vector SVG icons
 - Comprehensive i18n support
"""

import sys
import ctypes
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
    QScrollArea, QLineEdit, QPushButton, QLabel, QFrame, QSizePolicy,
    QApplication, QGraphicsScene, QGraphicsPixmapItem, QGraphicsBlurEffect
)
from PySide6.QtCore import Qt, QPoint, QSize, Signal, QRect, QRectF, QEvent, QObject
from PySide6.QtGui import (
    QIcon, QFont, QPalette, QColor, QGuiApplication, QPainter,
    QPainterPath, QPen, QBrush, QCursor, QPixmap
)

from src.linos_settings.views import (
    HomeView, NetworkView, BluetoothView, AppearanceView,
    DesktopView, PanelsView, DisplayView, PowerView,
    SoundView, LanguageView, DatetimeView, UsersView, AboutView
)
from src.linos_shell.core.config import config
from src.linos_shell.core.event_bus import bus
from src.linos_shell.theme import Theme
from src.linos_shell.i18n import _, set_language, get_current_language
from src.linos_shell.qlinos.svgicons import SvgIconHelper
from src.linos_shell.services.wallpaper_service import wallpaper_service
from src.linos_shell.core.blur import SharedBlurProvider, enable_window_blur, disable_window_blur

RESIZE_MARGIN = 8


# --------------------------------------------------------------------------- #
# Wallpaper Frosted Glass Blur Cache & Provider
# --------------------------------------------------------------------------- #
class WallpaperBlurCache:
    """
    Caches and generates Gaussian-blurred frosted glass backdrop pixmaps
    matching the active desktop wallpaper and display dimensions.
    """
    _instance = None

    def __init__(self):
        self._cached_path = None
        self._cached_screen_size = None
        self._cached_pixmap = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = WallpaperBlurCache()
        return cls._instance

    def invalidate(self):
        self._cached_path = None
        self._cached_screen_size = None
        self._cached_pixmap = None

    def _resolve_wsl_wallpaper_path(self, path: str) -> str:
        """WSL'de C:\\ yolunu /mnt/c/ yoluna çevir — yoksa orijinali döndür."""
        if not path:
            return path
        p = Path(path)
        if p.exists():
            return str(p)
        try:
            import re
            m = re.match(r"^([A-Za-z]):[\\/](.*)", path)
            if m:
                drive = m.group(1).lower()
                rest = m.group(2).replace("\\", "/")
                wsl_path = f"/mnt/{drive}/{rest}"
                if Path(wsl_path).exists():
                    return wsl_path
            alt = path.replace("\\", "/")
            if Path(alt).exists():
                return alt
            # wallpaper_service listesinden isimle eşleştir
            for w in wallpaper_service.wallpapers:
                if w["name"] == Path(path).name and Path(w["path"]).exists():
                    return w["path"]
        except Exception:
            pass
        return path

    def get_blurred_wallpaper(self, screen_size: QSize, blur_radius: int = 64) -> QPixmap:
        """
        Deepin tarzı güçlü Gaussian bulanıklık — canlı, doygun ve pürüzsüz.
        Önceki 32px radius yerine 64px ve 8x downscale ile daha yumuşak ve net
        frosted-glass efekti üretir; tüm altyapı (panel/menü/pencere) buna geçebilir.
        WSL'de yol dönüşümü de yapılır.
        """
        current_path = self._resolve_wsl_wallpaper_path(wallpaper_service.current_wallpaper)
        if not current_path or not Path(current_path).exists():
            # Son çare: wallpaper_service listesinden ilk geçerli dosya
            for w in wallpaper_service.wallpapers:
                if Path(w["path"]).exists():
                    current_path = w["path"]
                    break
            else:
                return None
        if not Path(current_path).exists():
            return None

        if (
            self._cached_pixmap is not None
            and not self._cached_pixmap.isNull()
            and self._cached_path == current_path
            and self._cached_screen_size == screen_size
        ):
            return self._cached_pixmap

        pm = QPixmap(current_path)
        if pm.isNull():
            return None

        w = max(screen_size.width(), 320)
        h = max(screen_size.height(), 240)

        scaled = pm.scaled(QSize(w, h), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        crop_x = max(0, (scaled.width() - w) // 2)
        crop_y = max(0, (scaled.height() - h) // 2)
        cropped = scaled.copy(crop_x, crop_y, w, h)

        # Deepin tarzı: 8x downscale + güçlü blur + doygunluk artışı
        sw = max(1, w // 8)
        sh = max(1, h // 8)
        small = cropped.scaled(QSize(sw, sh), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

        try:
            scene = QGraphicsScene()
            item = QGraphicsPixmapItem(small)
            blur = QGraphicsBlurEffect()
            blur.setBlurRadius(blur_radius)
            blur.setBlurHints(QGraphicsBlurEffect.PerformanceHint)
            item.setGraphicsEffect(blur)
            scene.addItem(item)

            small_blurred = QPixmap(sw, sh)
            small_blurred.fill(Qt.transparent)
            painter = QPainter(small_blurred)
            scene.render(painter, QRectF(0, 0, sw, sh), QRectF(0, 0, sw, sh))
            painter.end()
            blurred_small = small_blurred
        except Exception:
            s1 = small.scaled(QSize(max(1, sw // 4), max(1, sh // 4)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            s2 = s1.scaled(QSize(max(1, sw // 2), max(1, sh // 2)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            blurred_small = s2.scaled(QSize(sw, sh), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

        # Upscale ve doygunluk/kontrast için hafif overlay (Deepin vibrancy)
        upscaled = blurred_small.scaled(QSize(w, h), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        # Hafif doygunluk artışı için yarı saydam vibrancy katmanı
        try:
            overlay = QPixmap(w, h)
            overlay.fill(QColor(255, 255, 255, 6))
            painter2 = QPainter(upscaled)
            painter2.setCompositionMode(QPainter.CompositionMode_Overlay)
            painter2.drawPixmap(0, 0, overlay)
            painter2.end()
        except Exception:
            pass

        self._cached_pixmap = upscaled
        self._cached_path = current_path
        self._cached_screen_size = screen_size
        return self._cached_pixmap


# --------------------------------------------------------------------------- #
# Multi-tiered Native Backdrop Blur Engine (Windows Acrylic/Mica & Wayland)
# --------------------------------------------------------------------------- #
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


def _is_wsl() -> bool:
    """WSLg altında çalışıp çalışmadığını tespit et — WSL'de native blur yok."""
    try:
        import os
        if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
            return True
        # /proc/version içinde 'microsoft' veya 'wsl' geçer
        p = Path("/proc/version")
        if p.exists():
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore").lower()
                if "microsoft" in txt or "wsl" in txt:
                    return True
            except Exception:
                pass
    except Exception:
        pass
    return False


def _enable_linux_compositor_blur(window: QWidget) -> bool:
    """
    Linux compositor blur (KWin / Mutter) — Deepin tarzı canlı bulanıklık.
    WSLg (weston) ve desteklenmeyen compositor'larda False döner ve wallpaper
    fallback'ı kullanılır, böylece bulanıklık her ortamda görünür.
    Gerçek LinOS Wayland compositor'ında True döner ve canlı blur aktif olur.
    """
    # WSL'de native blur desteklenmez — wallpaper fallback'ı kullan
    if _is_wsl():
        return False

    try:
        from PySide6.QtGui import QGuiApplication
        platform = ""
        try:
            platform = QGuiApplication.platformName().lower()
        except Exception:
            platform = ""

        # Sadece bilinen blur destekleyen ortamları True kabul et
        # LinOS gerçek donanımda KWin/Mutter üzerinde çalışır
        desktop = ""
        try:
            import os
            desktop = (os.environ.get("XDG_CURRENT_DESKTOP", "") + " " +
                       os.environ.get("XDG_SESSION_TYPE", "")).lower()
        except Exception:
            pass

        supports_blur = (
            "kde" in desktop or "kwin" in desktop or
            "gnome" in desktop or "mutter" in desktop
        )

        # Wayland + KWin/Mutter: native blur dene
        if "wayland" in platform and supports_blur:
            wh = window.windowHandle()
            if wh:
                try:
                    wh.setProperty("kwin_blur", True)
                except Exception:
                    pass
            window.setProperty("deepin_blur", True)
            return True

        # X11 + KWin: _KDE_NET_WM_BLUR_BEHIND_REGION
        if ("xcb" in platform or "x11" in platform) and supports_blur:
            try:
                wh = window.windowHandle()
                if wh:
                    wh.setProperty("_KDE_NET_WM_BLUR_BEHIND_REGION", True)
                window.setProperty("_KDE_NET_WM_BLUR_BEHIND_REGION", True)
                window.setProperty("blurBehindWindowEnabled", True)
            except Exception:
                pass
            return True

        # Desteklenmeyen compositor (weston/WSLg, wlroots minimal) → fallback
        return False
    except Exception:
        pass
    return False


def enable_native_window_blur(window: QWidget) -> bool:
    """
    Enables native OS-level backdrop blur (Windows Acrylic/Mica veya Linux compositor blur).
    Başarılı olursa True döner — bu durumda GlassCentralWidget duvar kağıdı crop'u
    yerine compositor'un canlı blur'unu kullanır (hareket ederken sabit kalmaz).
    Deepin tarzı için tüm altyapı bu canlı blur'a çevrilebilir.
    """
    if sys.platform == "win32":
        try:
            hwnd = int(window.winId())
            dwmapi = ctypes.windll.dwmapi
            user32 = ctypes.windll.user32

            # 1. Extend frame into full client area for DWM composition
            margins = MARGINS(-1, -1, -1, -1)
            dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))

            # 2. DWM Dark mode (DWMWA_USE_IMMERSIVE_DARK_MODE = 20)
            dark_mode = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(dark_mode), ctypes.sizeof(dark_mode)
            )

            # 3. Windows 11 DWMWA_SYSTEMBACKDROP_TYPE = 38 (DWMSBT_TRANSIENTWINDOW = 3 for Acrylic)
            backdrop_type = ctypes.c_int(3)
            dwmapi.DwmSetWindowAttribute(
                hwnd, 38, ctypes.byref(backdrop_type), ctypes.sizeof(backdrop_type)
            )

            # 4. Windows 10 & 11 SetWindowCompositionAttribute Acrylic / BlurBehind
            accent = ACCENT_POLICY()
            accent.AccentState = 4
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
    else:
        # Linux / Wayland
        ok = _enable_linux_compositor_blur(window)
        try:
            window.setProperty("_native_blur_active", bool(ok))
        except Exception:
            pass
        return bool(ok)


def disable_native_window_blur(window: QWidget):
    """
    Disables native blur and restores solid dark rendering.
    """
    try:
        window.setProperty("_native_blur_active", False)
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            hwnd = int(window.winId())
            dwmapi = ctypes.windll.dwmapi
            user32 = ctypes.windll.user32

            backdrop_type = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(
                hwnd, 38, ctypes.byref(backdrop_type), ctypes.sizeof(backdrop_type)
            )

            accent = ACCENT_POLICY()
            accent.AccentState = 0
            accent.AccentFlags = 0
            accent.GradientColor = 0
            accent.AnimationId = 0

            data = WINDOWCOMPOSITIONATTRIBDATA()
            data.Attribute = 19
            data.Data = ctypes.cast(ctypes.byref(accent), ctypes.c_void_p)
            data.SizeOfData = ctypes.sizeof(accent)

            if hasattr(user32, "SetWindowCompositionAttribute"):
                user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))
        except Exception:
            pass
    else:
        # Linux: clear blur hints
        try:
            wh = window.windowHandle()
            if wh:
                try:
                    wh.setProperty("_KDE_NET_WM_BLUR_BEHIND_REGION", False)
                except Exception:
                    pass
            window.setProperty("blurBehindWindowEnabled", False)
            window.setProperty("deepin_blur", False)
        except Exception:
            pass


class GlassTitleBar(QFrame):
    """
    Frosted glass window title bar with app icon + title on far left,
    window controls on far right, and drag-to-move functionality.
    """
    def __init__(self, window: QMainWindow, parent=None):
        super().__init__(parent)
        self.window = window
        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._window_start_pos = QPoint()

        self.setObjectName("glassTitleBar")
        self.setFixedHeight(48)
        self._apply_style(maximized=False)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 10, 0)
        layout.setSpacing(10)

        # 1. Left: App Icon + App Title
        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("settings", "#ffffff", 18))
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        self.title_lbl = QLabel(_("LinOS Settings"))
        self.title_lbl.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; letter-spacing: 0.3px;")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl)

        # Badge pill (Monochrome glass)
        self.badge_lbl = QLabel(_("Control Center"))
        self.badge_lbl.setStyleSheet("""
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.16);
            border-radius: 4px;
            padding: 2px 8px;
            font-size: 12px;
            font-weight: 600;
            color: #e2e8f0;
        """)
        self.badge_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.badge_lbl)

        layout.addStretch(1)

        # 2. Right: Window Control Buttons (Minimize, Maximize, Close)
        btn_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                min-height: 32px;
                    padding: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
            }
        """

        self.btn_min = QPushButton()
        self.btn_min.setFixedSize(30, 30)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#e2e8f0", 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(Qt.PointingHandCursor)
        self.btn_min.setStyleSheet(btn_style)
        self.btn_min.clicked.connect(self.window.showMinimized)
        layout.addWidget(self.btn_min)

        self.btn_max = QPushButton()
        self.btn_max.setFixedSize(30, 30)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(Qt.PointingHandCursor)
        self.btn_max.setStyleSheet(btn_style)
        self.btn_max.clicked.connect(self.window.toggle_maximize)
        layout.addWidget(self.btn_max)

        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(30, 30)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#e2e8f0", 12))
        self.btn_close.setToolTip(_("Close"))
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                min-height: 32px;
                    padding: 4px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.90);
            }
        """)
        self.btn_close.clicked.connect(self.window.close)
        layout.addWidget(self.btn_close)

    def _apply_style(self, maximized: bool = False, blur_enabled: bool = True):
        tl_radius = "0px" if maximized else "14px"
        tr_radius = "0px" if maximized else "14px"
        self.setStyleSheet(f"""
            QFrame#glassTitleBar {{
                background: rgba(255, 255, 255, 0.02);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: {tl_radius};
                border-top-right-radius: {tr_radius};
            }}
        """)

    def retranslate_ui(self):
        self.title_lbl.setText(_("LinOS Settings"))
        self.badge_lbl.setText(_("Control Center"))
        self.btn_min.setToolTip(_("Minimize"))
        is_max = getattr(self.window, "_is_custom_maximized", False)
        self.btn_max.setToolTip(_("Restore") if is_max else _("Maximize"))
        self.btn_close.setToolTip(_("Close"))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            wh = self.window.windowHandle()
            if not getattr(self.window, "_is_custom_maximized", False):
                if wh and hasattr(wh, "startSystemMove") and wh.startSystemMove():
                    event.accept()
                    return
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.window.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.LeftButton):
            curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()

            if getattr(self.window, "_is_custom_maximized", False):
                # Smoothly unmaximize when dragging a maximized window while tracking cursor ratio
                max_w = max(1, self.window.width())
                cursor_ratio = max(0.1, min(0.9, (curr_pos.x() - self.window.x()) / max_w))

                self.window.toggle_maximize()

                restored_w = self.window.width()
                new_x = int(curr_pos.x() - (restored_w * cursor_ratio))
                new_y = curr_pos.y() - 15
                self.window.move(new_x, new_y)
                self._window_start_pos = QPoint(new_x, new_y)
                self._drag_start_pos = curr_pos

            delta = curr_pos - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            self.window.move(new_pos)
            wh = self.window.windowHandle()
            if wh:
                wh.setPosition(new_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.window.toggle_maximize()
            event.accept()


class GlassCentralWidget(QWidget):
    """
    Frosted glass container with real-time Gaussian wallpaper blur backdrop,
    smooth rounded corners, dark glass tint, active blue focus border, and launcher scrollbars.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glassCentralWidget")
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setMouseTracking(True)
        self._is_active = True
        self._is_maximized = False
        self._blur_enabled = True
        self._apply_style(active=True, maximized=False, blur_enabled=True)

    def _apply_style(self, active: bool = True, maximized: bool = False, blur_enabled: bool = True):
        self._is_active = active
        self._is_maximized = maximized
        self._blur_enabled = blur_enabled

        self.setStyleSheet("""
            QWidget#glassCentralWidget {
                background: transparent;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            /* Modern Slim Pill Scrollbar */
            QScrollBar:vertical {
                background: transparent;
                width: 8px;
                margin: 4px 2px 4px 0px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 4px;
                min-height: 32px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(56, 189, 248, 0.55);
                border: 1px solid rgba(56, 189, 248, 0.80);
            }
            QScrollBar::handle:vertical:pressed {
                background: rgba(56, 189, 248, 0.85);
                border: 1px solid #38bdf8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                background: transparent;
                border: none;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
            }
            QScrollBar:horizontal {
                background: transparent;
                height: 8px;
                margin: 0px 4px 2px 4px;
                border-radius: 4px;
            }
            QScrollBar::handle:horizontal {
                background: rgba(255, 255, 255, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 4px;
                min-width: 32px;
            }
            QScrollBar::handle:horizontal:hover {
                background: rgba(56, 189, 248, 0.55);
                border: 1px solid rgba(56, 189, 248, 0.80);
            }
            QScrollBar::handle:horizontal:pressed {
                background: rgba(56, 189, 248, 0.85);
                border: 1px solid #38bdf8;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
                background: transparent;
                border: none;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: transparent;
            }
        """)
    def set_blur_enabled(self, enabled: bool):
        self._blur_enabled = enabled
        self.update()

    def set_maximized(self, maximized: bool):
        self._is_maximized = maximized
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        radius = 0 if self._is_maximized else 14
        border_col = QColor(56, 189, 248, 90) if (not self._is_maximized and self._is_active) else QColor(255, 255, 255, 25)
        if self._is_maximized:
            border_col = QColor(0, 0, 0, 0)

        tint = QColor(16, 20, 32, 215) if self._blur_enabled else QColor(16, 18, 24, 252)

        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border_col,
            corner_radius=radius,
            blur_enabled=self._blur_enabled
        )


class SettingsWindow(QMainWindow):
    """
    Main LinOS Settings Window with Frosted Glass Aesthetics, Focus Highlights & Edge Resizing
    """
    def __init__(self, start_tab: str = "home", parent=None):
        super().__init__(parent)

        # Frameless translucent glass window
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setObjectName("settingsWindow")

        # Window state
        self._is_active = True
        self._is_resizing = False
        self._resize_dir = None
        self._resize_start_pos = QPoint()
        self._resize_start_geo = QRect()
        self._is_custom_maximized = False
        self._normal_geometry = QRect(100, 100, 1000, 680)

        # Theme & Config
        self.theme = Theme(config)
        self.current_tab = start_tab

        # Dynamic blur configuration
        self._blur_enabled = True
        try:
            self._blur_enabled = bool(config.get("theme", "blur", default=True))
        except Exception:
            self._blur_enabled = True

        self._nav_buttons = {}
        self._init_ui()
        self._select_tab(start_tab)
        self.resize(1000, 680)

        # Window state
        self._resizing = False
        self._resize_edge = 0
        self._drag_pos = None

    def toggle_maximize(self):
        """Toggles Settings window maximize / restore state using native window manager states."""
        if self.isMaximized() or self._is_custom_maximized:
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            is_max = self.isMaximized() or bool(self.windowState() & Qt.WindowState.WindowMaximized)
            self._is_custom_maximized = is_max
            if is_max:
                self.title_bar.btn_max.setIcon(SvgIconHelper.icon("window_restore", "#e2e8f0", 12))
                self.title_bar.btn_max.setToolTip(_("Restore"))
                self.title_bar._apply_style(maximized=True)
                self.central_widget._apply_style(active=self._is_active, maximized=True, blur_enabled=self._blur_enabled)
            else:
                self.title_bar.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
                self.title_bar.btn_max.setToolTip(_("Maximize"))
                self.title_bar._apply_style(maximized=False)
                self.central_widget._apply_style(active=self._is_active, maximized=False, blur_enabled=self._blur_enabled)
            self.update()

    def apply_blur_setting(self, enabled: bool):
        """Called dynamically from Appearance tab to toggle blur on/off."""
        self._blur_enabled = enabled
        if enabled:
            enable_window_blur(self, "linos-settings")
        else:
            disable_window_blur(self)
        if hasattr(self, "central_widget"):
            self.central_widget.set_blur_enabled(enabled)

    def showEvent(self, event):
        super().showEvent(event)
        if self._blur_enabled:
            enable_window_blur(self, "linos-settings")

    def moveEvent(self, event):
        super().moveEvent(event)
        if hasattr(self, "central_widget") and self._blur_enabled:
            self.central_widget.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "central_widget") and self._blur_enabled:
            self.central_widget.update()

class SettingsContentWidget(QWidget):
    """
    LinOS Settings Main Content Area (Sidebar + Search Bar + View Stack).
    Can be hosted inside LinOSWindowContainer or inside a standalone QMainWindow.
    """
    def __init__(self, start_tab: str = "home", parent=None):
        super().__init__(parent)
        self.setObjectName("settingsContentWidget")
        self.setStyleSheet("QWidget#settingsContentWidget { background: transparent; }")
        self.current_tab = start_tab
        self._nav_buttons = {}
        self._init_ui()
        self._select_tab(start_tab)

    def _init_ui(self):
        body_layout = QHBoxLayout(self)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # Left Sidebar Navigation (Monochrome frosted glass)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("settingsSidebar")
        self.sidebar.setFixedWidth(255)
        self.sidebar.setStyleSheet("""
            QFrame#settingsSidebar {
                background: rgba(0, 0, 0, 0.22);
                border-right: 1px solid rgba(255, 255, 255, 0.08);
                border-bottom-left-radius: 12px;
            }
        """)

        sb_layout = QVBoxLayout(self.sidebar)
        sb_layout.setContentsMargins(10, 14, 10, 14)
        sb_layout.setSpacing(6)

        nav_items = [
            ("home", "home", _("Home")),
            ("network", "wifi", _("Network & Internet")),
            ("bluetooth", "bluetooth", _("Bluetooth")),
            ("appearance", "palette", _("Appearance & Theme")),
            ("desktop", "layout", _("Desktop & Panel")),
            ("panels", "sliders", _("Quick Settings & Notifications")),
            ("display", "display", _("Display & Resolution")),
            ("power", "battery", _("Power Settings")),
            ("sound", "volume_high", _("Sound & PipeWire")),
            ("language", "language", _("Language & Input")),
            ("datetime", "clock", _("Date & Time")),
            ("users", "user", _("User Accounts")),
            ("about", "info", _("About LinOS")),
        ]

        self._nav_items_data = nav_items
        for tab_id, icon_name, label in nav_items:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("navBtn")
            btn.setIcon(SvgIconHelper.icon(icon_name, "#cbd5e1", 16))
            btn.setIconSize(QSize(16, 16))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton#navBtn {
                    text-align: left;
                    min-height: 40px;
                    padding: 0px 14px;
                    border-radius: 8px;
                    border: 1px solid transparent;
                    font-size: 13px;
                    font-weight: 500;
                    color: rgba(255, 255, 255, 0.72);
                    background: transparent;
                }
                QPushButton#navBtn:hover {
                    color: #ffffff;
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                }
                QPushButton#navBtn[active="true"] {
                    color: #ffffff;
                    font-weight: 600;
                    background: rgba(255, 255, 255, 0.14);
                    border: 1px solid rgba(255, 255, 255, 0.24);
                }
            """)
            btn.clicked.connect(lambda checked=False, tid=tab_id: self._select_tab(tid))
            self._nav_buttons[tab_id] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch(1)
        body_layout.addWidget(self.sidebar)

        # Right Content Area (Search Bar + Stacked Pages)
        content_wrap = QWidget()
        content_wrap.setObjectName("settingsContentWrap")
        content_wrap.setStyleSheet("QWidget#settingsContentWrap { background: transparent; }")

        cw_layout = QVBoxLayout(content_wrap)
        cw_layout.setContentsMargins(24, 16, 6, 16)
        cw_layout.setSpacing(14)

        # Top Search Bar (Monochrome frosted glass)
        search_box = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(_("Search settings…"))
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 10px 14px 10px 38px;
                font-size: 13px;
                color: #ffffff;
            }
            QLineEdit:focus {
                border-color: rgba(255, 255, 255, 0.32);
                background: rgba(255, 255, 255, 0.08);
            }
        """)
        search_action = self.search_input.addAction(SvgIconHelper.icon("search", "#94a3b8", 14), QLineEdit.LeadingPosition)
        search_action.setVisible(True)
        self.search_input.textChanged.connect(self._on_search_query_changed)
        search_box.addWidget(self.search_input)
        cw_layout.addLayout(search_box)

        # Stacked Pages
        self.stack = QStackedWidget()

        self.view_home = HomeView()
        self.view_home.navigate_to_tab.connect(self._select_tab)
        self.view_network = NetworkView()
        self.view_bluetooth = BluetoothView()
        self.view_appearance = AppearanceView()
        self.view_desktop = DesktopView()
        self.view_panels = PanelsView()
        self.view_display = DisplayView()
        self.view_power = PowerView()
        self.view_sound = SoundView()
        self.view_language = LanguageView()
        self.view_language.language_changed.connect(self.retranslate_ui)
        self.view_datetime = DatetimeView()
        self.view_users = UsersView()
        self.view_about = AboutView()

        self._tabs_map = {
            "home": (0, self.view_home),
            "network": (1, self.view_network),
            "bluetooth": (2, self.view_bluetooth),
            "appearance": (3, self.view_appearance),
            "desktop": (4, self.view_desktop),
            "panels": (5, self.view_panels),
            "display": (6, self.view_display),
            "power": (7, self.view_power),
            "sound": (8, self.view_sound),
            "language": (9, self.view_language),
            "datetime": (10, self.view_datetime),
            "users": (11, self.view_users),
            "about": (12, self.view_about),
        }

        for tab_id, (idx, view_widget) in self._tabs_map.items():
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setStyleSheet("background: transparent; border: none;")
            scroll.setWidget(view_widget)
            self.stack.addWidget(scroll)

        # Search Results Page (Index 12)
        self.search_results_view = QWidget()
        self.search_results_layout = QVBoxLayout(self.search_results_view)
        self.search_results_layout.setContentsMargins(0, 0, 0, 0)
        self.search_results_layout.setSpacing(8)

        scroll_search = QScrollArea()
        scroll_search.setWidgetResizable(True)
        scroll_search.setFrameShape(QFrame.NoFrame)
        scroll_search.setStyleSheet("background: transparent; border: none;")
        scroll_search.setWidget(self.search_results_view)
        self.stack.addWidget(scroll_search)

        cw_layout.addWidget(self.stack, 1)
        body_layout.addWidget(content_wrap, 1)

    def update_theme(self, theme=None):
        """Live synchronization of light/dark theme styles across settings."""
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if hasattr(self, "theme") and self.theme else "dark"
        is_light = (mode == "light")

        # Sidebar styling
        sb_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(0, 0, 0, 0.22)"
        sb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        self.sidebar.setStyleSheet(f"""
            QFrame#settingsSidebar {{
                background: {sb_bg};
                border-right: 1px solid {sb_border};
                border-bottom-left-radius: 12px;
            }}
        """)

        # Nav buttons styling
        btn_col = "rgba(15, 23, 42, 0.75)" if is_light else "rgba(255, 255, 255, 0.72)"
        btn_hover_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"
        btn_hover_border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_active_bg = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.14)"
        btn_active_border = "rgba(0, 0, 0, 0.18)" if is_light else "rgba(255, 255, 255, 0.24)"
        btn_active_col = "#0f172a" if is_light else "#ffffff"

        nav_style = f"""
            QPushButton#navBtn {{
                text-align: left;
                min-height: 40px;
                padding: 0px 14px;
                border-radius: 8px;
                border: 1px solid transparent;
                font-size: 13px;
                font-weight: 500;
                color: {btn_col};
                background: transparent;
            }}
            QPushButton#navBtn:hover {{
                color: {btn_active_col};
                background: {btn_hover_bg};
                border: 1px solid {btn_hover_border};
            }}
            QPushButton#navBtn[active="true"] {{
                color: {btn_active_col};
                font-weight: 600;
                background: {btn_active_bg};
                border: 1px solid {btn_active_border};
            }}
        """
        for tid, btn in self._nav_buttons.items():
            btn.setStyleSheet(nav_style)
            is_active = (tid == self.current_tab)
            icon_col = (btn_active_col if is_active else ("#475569" if is_light else "#cbd5e1"))
            icon_name = "home"
            for t_id, i_name, _lbl in self._nav_items_data:
                if t_id == tid:
                    icon_name = i_name
                    break
            btn.setIcon(SvgIconHelper.icon(icon_name, icon_col, 16))

        # Search input styling
        input_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        input_border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        input_col = "#0f172a" if is_light else "#ffffff"
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background: {input_bg};
                border: 1px solid {input_border};
                border-radius: 8px;
                padding: 10px 14px 10px 38px;
                font-size: 13px;
                color: {input_col};
            }}
            QLineEdit:focus {{
                border-color: rgba(56, 189, 248, 0.65);
                background: {input_bg};
            }}
        """)

    def retranslate_ui(self, lang_code: str = None):
        self.search_input.setPlaceholderText(_("Search settings…"))
        for tab_id, icon_name, label_text in self._nav_items_data:
            if tab_id in self._nav_buttons:
                self._nav_buttons[tab_id].setText(f"  {_(label_text)}")
                is_active = (tab_id == self.current_tab)
                icon_color = "#ffffff" if is_active else "#cbd5e1"
                self._nav_buttons[tab_id].setIcon(SvgIconHelper.icon(icon_name, icon_color, 16))
        if hasattr(self.view_home, "_init_ui"):
            self.view_home._init_ui()

    def _select_tab(self, tab_id: str):
        if tab_id not in self._tabs_map:
            tab_id = "home"
        self.current_tab = tab_id
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)

        idx, _ = self._tabs_map[tab_id]
        self.stack.setCurrentIndex(idx)

        for tid, btn in self._nav_buttons.items():
            is_act = (tid == tab_id)
            btn.setProperty("active", is_act)
            icon_color = "#ffffff" if is_act else "#cbd5e1"
            icon_name = "home"
            for t_id, i_name, _lbl in self._nav_items_data:
                if t_id == tid:
                    icon_name = i_name
                    break
            btn.setIcon(SvgIconHelper.icon(icon_name, icon_color, 16))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_search_query_changed(self, query: str):
        q = query.strip().lower()
        if not q:
            self._select_tab(self.current_tab)
            return

        for btn in self._nav_buttons.values():
            btn.setProperty("active", False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        while self.search_results_layout.count():
            item = self.search_results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        header_lbl = QLabel(_("Results for '{query}':", query=query))
        header_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #ffffff; margin-bottom: 6px;")
        self.search_results_layout.addWidget(header_lbl)

        search_index = [
            ("network", _("Network & Internet"), "Wi-Fi, Ethernet, IP, DNS, VPN, Hotspot", "wifi"),
            ("bluetooth", _("Bluetooth"), "Bluetooth, Pairing, BlueZ", "bluetooth"),
            ("appearance", _("Appearance & Theme"), "Dark Theme, Light Theme, Wallpaper, Blur", "palette"),
            ("desktop", _("Desktop & Panel"), "Single Panel, Dual Panel, Dock, Taskbar", "layout"),
            ("panels", _("Quick Settings & Notifications"), "Fullscreen, Columns, Quick Settings", "sliders"),
            ("display", _("Display & Resolution"), "Monitor, Resolution, Hz, Scale, Night Light, HDR", "display"),
            ("power", _("Power Settings"), "Battery, Power Saver, Balanced, Performance", "battery"),
            ("sound", _("Sound & PipeWire"), "Volume, Speakers, Microphone, VU-Meter, PipeWire", "volume_high"),
            ("language", _("Language & Input"), "Language, Keyboard, Locale, TR-Q, TR-F", "language"),
            ("datetime", _("Date & Time"), "Clock, NTP, Timezone, 24-Hour", "clock"),
            ("users", _("User Accounts"), "Kullanıcılar, Şifre Değiştirme, Yeni Kullanıcı, Parola, Yetkiler, Users, Password, Accounts", "user"),
            ("about", _("About LinOS"), "LinOS, Kernel, CPU, RAM, Specs, Onur Kol", "info"),
        ]

        matches = 0
        for tab_id, title, keywords, icon_name in search_index:
            if q in title.lower() or q in keywords.lower() or q in tab_id.lower():
                matches += 1
                res_card = self._create_search_result_item(tab_id, title, keywords, icon_name)
                self.search_results_layout.addWidget(res_card)

        if matches == 0:
            no_res = QLabel(_("No matching settings found."))
            no_res.setStyleSheet("font-size: 13px; color: #94a3b8; padding: 20px 0;")
            self.search_results_layout.addWidget(no_res)

        self.search_results_layout.addStretch(1)
        self.stack.setCurrentIndex(12)

    def _create_search_result_item(self, tab_id: str, title: str, keywords: str, icon_name: str) -> QWidget:
        card = QFrame()
        card.setCursor(Qt.PointingHandCursor)
        card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 10px;
                padding: 12px 16px;
            }
            QFrame:hover {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.28);
            }
        """)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(38, 38)
        icon_lbl.setStyleSheet("""
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 8px;
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, "#ffffff", 20))
        layout.addWidget(icon_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #ffffff;")
        k_lbl = QLabel(keywords)
        k_lbl.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
        info.addWidget(t_lbl)
        info.addWidget(k_lbl)
        layout.addLayout(info, 1)

        btn_go = QPushButton(_("Open →"))
        btn_go.setStyleSheet("background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.16); color: #ffffff; padding: 9px 16px; border-radius: 6px; font-size: 12.5px;")
        btn_go.setCursor(Qt.PointingHandCursor)
        btn_go.clicked.connect(lambda: self._select_tab(tab_id))
        layout.addWidget(btn_go)

        card.mousePressEvent = lambda event: self._select_tab(tab_id) if event.button() == Qt.LeftButton else None
        return card


def create_settings_widget(start_tab: str = "home") -> QWidget:
    return SettingsContentWidget(start_tab=start_tab)


class SettingsWindow(QMainWindow):
    """
    Standalone LinOS Settings Window Wrapper with Frosted Glass Aesthetics.
    """
    def __init__(self, start_tab: str = "home", parent=None):
        super().__init__(parent)

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setObjectName("settingsWindow")

        self._is_active = True
        self._resizing = False
        self._resize_edge = 0
        self._drag_pos = None
        self._is_custom_maximized = False

        self.theme = Theme(config)
        self.current_tab = start_tab

        self._blur_enabled = True
        try:
            self._blur_enabled = bool(config.get("theme", "blur", default=True))
        except Exception:
            self._blur_enabled = True

        self._init_ui()
        self.resize(1000, 680)

    def _init_ui(self):
        self.setWindowTitle(f"{_('LinOS Settings')} - {_('Control Center')}")

        self.central_widget = GlassCentralWidget(self)
        self.setCentralWidget(self.central_widget)

        root_layout = QVBoxLayout(self.central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.title_bar = GlassTitleBar(self)
        root_layout.addWidget(self.title_bar)

        self.content_widget = SettingsContentWidget(start_tab=self.current_tab, parent=self.central_widget)
        root_layout.addWidget(self.content_widget, 1)

    def toggle_maximize(self):
        if self.isMaximized() or self._is_custom_maximized:
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            is_max = self.isMaximized() or bool(self.windowState() & Qt.WindowState.WindowMaximized)
            self._is_custom_maximized = is_max
            if is_max:
                self.title_bar.btn_max.setIcon(SvgIconHelper.icon("window_restore", "#e2e8f0", 12))
                self.title_bar.btn_max.setToolTip(_("Restore"))
                self.title_bar._apply_style(maximized=True)
                self.central_widget._apply_style(active=self._is_active, maximized=True, blur_enabled=self._blur_enabled)
            else:
                self.title_bar.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
                self.title_bar.btn_max.setToolTip(_("Maximize"))
                self.title_bar._apply_style(maximized=False)
                self.central_widget._apply_style(active=self._is_active, maximized=False, blur_enabled=self._blur_enabled)
            self.update()

    def apply_blur_setting(self, enabled: bool):
        self._blur_enabled = enabled
        if enabled:
            enable_window_blur(self, "linos-settings")
        else:
            disable_window_blur(self)
        if hasattr(self, "central_widget"):
            self.central_widget.set_blur_enabled(enabled)

    def showEvent(self, event):
        super().showEvent(event)
        if self._blur_enabled:
            enable_window_blur(self, "linos-settings")

    def moveEvent(self, event):
        super().moveEvent(event)
        if hasattr(self, "central_widget") and self._blur_enabled:
            self.central_widget.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "central_widget") and self._blur_enabled:
            self.central_widget.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.pos()
            edge = self._get_resize_edge(pos)
            if edge != 0 and not self.isMaximized():
                self._resizing = True
                self._resize_edge = edge
                self._drag_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.pos()
        if self._resizing and (event.buttons() & Qt.LeftButton):
            curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._perform_resize(curr_pos)
            event.accept()
        else:
            edge = self._get_resize_edge(pos)
            self._update_cursor_for_edge(edge)
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._resizing = False
        self._drag_pos = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseReleaseEvent(event)

    def _get_resize_edge(self, pos: QPoint) -> int:
        if self.isMaximized() or self._is_custom_maximized:
            return 0
        edge = 0
        w, h = self.width(), self.height()
        if pos.x() <= RESIZE_MARGIN:
            edge |= 1  # Left
        elif pos.x() >= w - RESIZE_MARGIN:
            edge |= 2  # Right
        if pos.y() <= RESIZE_MARGIN:
            edge |= 4  # Top
        elif pos.y() >= h - RESIZE_MARGIN:
            edge |= 8  # Bottom
        return edge

    def _update_cursor_for_edge(self, edge: int):
        if edge in (1, 2):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edge in (4, 8):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif edge in (1 | 4, 2 | 8):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edge in (2 | 4, 1 | 8):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def _perform_resize(self, global_pos: QPoint):
        if not self._drag_pos:
            return
        dx = global_pos.x() - self._drag_pos.x()
        dy = global_pos.y() - self._drag_pos.y()
        self._drag_pos = global_pos

        geo = self.geometry()
        min_w, min_h = self.minimumWidth(), self.minimumHeight()

        if self._resize_edge & 1:  # Left
            new_w = max(min_w, geo.width() - dx)
            geo.setLeft(geo.right() - new_w)
        elif self._resize_edge & 2:  # Right
            geo.setWidth(max(min_w, geo.width() + dx))

        if self._resize_edge & 4:  # Top
            new_h = max(min_h, geo.height() - dy)
            geo.setTop(geo.bottom() - new_h)
        elif self._resize_edge & 8:  # Bottom
            geo.setHeight(max(min_h, geo.height() + dy))

        self.setGeometry(geo)
