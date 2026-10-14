"""
Vitre Settings - Main Application Window (Vitre Ayarlar)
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
from typing import Optional, List, Dict, Any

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

from src.vitre_settings.views import (
    HomeView, NetworkView, BluetoothView, AppearanceView, AppsView, IconsView,
    DesktopView, PanelsView, DisplayView, MouseView, ShortcutsView,
    PowerView, SoundView, LanguageView, DatetimeView, UsersView, AboutView,
    AppNotificationsView, AppPermissionsView, StorageView
)
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.theme import Theme
from src.vitre_shell.i18n import _, set_language, get_current_language, subscribe, unsubscribe
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.scroll import enable_drag_scroll, enable_window_drag_scroll
from src.vitre_shell.services.wallpaper_service import wallpaper_service
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur, disable_window_blur
from src.vitre_shell.qvitre.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag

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
        # Fast path: Use pre-rendered SharedBlurProvider blurred wallpaper if available
        try:
            shared_pm = SharedBlurProvider.get_blurred_pixmap()
            if shared_pm and not shared_pm.isNull():
                if (
                    self._cached_pixmap is not None
                    and not self._cached_pixmap.isNull()
                    and self._cached_screen_size == screen_size
                ):
                    return self._cached_pixmap
                w = max(screen_size.width(), 320)
                h = max(screen_size.height(), 240)
                scaled = shared_pm.scaled(QSize(w, h), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                crop_x = max(0, (scaled.width() - w) // 2)
                crop_y = max(0, (scaled.height() - h) // 2)
                self._cached_pixmap = scaled.copy(crop_x, crop_y, w, h)
                self._cached_path = "shared_blur_cache"
                self._cached_screen_size = screen_size
                return self._cached_pixmap
        except Exception:
            pass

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
    Gerçek Artan Linux Wayland compositor'ında True döner ve canlı blur aktif olur.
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
        # Artan Linux gerçek donanımda KWin/Mutter üzerinde çalışır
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
    def __init__(self, window: QMainWindow, parent=None, theme=None):
        super().__init__(parent)
        self.window = window
        self.theme = theme
        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._window_start_pos = QPoint()

        self.setObjectName("glassTitleBar")
        self.setFixedHeight(48)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 10, 0)
        layout.setSpacing(10)

        # 1. Left: App Icon + App Title
        self.icon_lbl = QLabel()
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        self.title_lbl = QLabel(_("Vitre Settings"))
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl)

        # Badge pill
        self.badge_lbl = QLabel(_("Control Center"))
        self.badge_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.badge_lbl)

        layout.addStretch(1)

        # 2. Right: Window Control Buttons (Minimize, Maximize, Close)
        self.btn_min = QPushButton()
        self.btn_min.setFixedSize(30, 30)
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(Qt.PointingHandCursor)
        self.btn_min.clicked.connect(self.window.showMinimized)
        layout.addWidget(self.btn_min)

        self.btn_max = QPushButton()
        self.btn_max.setFixedSize(30, 30)
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(Qt.PointingHandCursor)
        self.btn_max.clicked.connect(self.window.toggle_maximize)
        layout.addWidget(self.btn_max)

        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(30, 30)
        self.btn_close.setToolTip(_("Close"))
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.clicked.connect(self.window.close)
        layout.addWidget(self.btn_close)

        self.update_theme(self.theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_max = getattr(self.window, "_is_custom_maximized", False)
        self._apply_style(maximized=is_max)

        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("settings", tokens['banner_icon_fg'] if tokens['is_light'] else "#ffffff", 18))
        self.title_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; letter-spacing: 0.3px; background: transparent; border: none;")
        self.badge_lbl.setStyleSheet(f"""
            background: {tokens['row_bg']};
            border: 1px solid {tokens['row_border']};
            border-radius: 4px;
            padding: 2px 8px;
            font-size: 11.5px;
            font-weight: 600;
            color: {tokens['text_secondary']};
        """)

        btn_style = f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
                min-height: 28px;
                padding: 4px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
            }}
        """
        self.btn_min.setStyleSheet(btn_style)
        self.btn_min.setIcon(SvgIconHelper.fixed_icon("window_minimize", tokens['text_secondary'], 12))

        self.btn_max.setStyleSheet(btn_style)
        max_icon = "window_restore" if is_max else "window_maximize"
        self.btn_max.setIcon(SvgIconHelper.fixed_icon(max_icon, tokens['text_secondary'], 12))

        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                min-height: 28px;
                padding: 4px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.90);
            }
        """)
        self.btn_close.setIcon(SvgIconHelper.fixed_icon("window_close", tokens['text_secondary'], 12))

    def _apply_style(self, maximized: bool = False, blur_enabled: bool = True):
        tokens = get_theme_tokens(self.theme)
        tl_radius = "0px" if maximized else "14px"
        tr_radius = "0px" if maximized else "14px"
        self.setStyleSheet(f"""
            QFrame#glassTitleBar {{
                background: {tokens['titlebar_bg']};
                border-bottom: 1px solid {tokens['card_border']};
                border-top-left-radius: {tl_radius};
                border-top-right-radius: {tr_radius};
            }}
        """)

    def retranslate_ui(self):
        self.title_lbl.setText(_("Vitre Settings"))
        self.badge_lbl.setText(_("Control Center"))
        self.btn_min.setToolTip(_("Minimize"))
        is_max = getattr(self.window, "_is_custom_maximized", False)
        self.btn_max.setToolTip(_("Restore") if is_max else _("Maximize"))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")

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
    smooth rounded corners, dark/light glass tint, active blue focus border, and launcher scrollbars.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("glassCentralWidget")
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setMouseTracking(True)
        self._is_active = True
        self._is_maximized = False
        self._blur_enabled = True
        self._apply_style(active=True, maximized=False, blur_enabled=True)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._apply_style(active=self._is_active, maximized=self._is_maximized, blur_enabled=self._blur_enabled)
        self.update()

    def _apply_style(self, active: bool = True, maximized: bool = False, blur_enabled: bool = True):
        self._is_active = active
        self._is_maximized = maximized
        self._blur_enabled = blur_enabled

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        handle_bg = "rgba(0, 0, 0, 0.20)" if is_light else "rgba(255, 255, 255, 0.20)"
        handle_hover = "rgba(56, 189, 248, 0.65)"

        self.setStyleSheet(f"""
            QWidget#glassCentralWidget {{
                background: transparent;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollArea#settingsSidebarScroll QScrollBar:vertical,
            QScrollArea#settingsSidebarScroll QScrollBar:horizontal {{
                width: 0px;
                height: 0px;
                margin: 0px;
                border: none;
                background: transparent;
            }}
            QScrollArea#settingsSidebarScroll QScrollBar::handle:vertical,
            QScrollArea#settingsSidebarScroll QScrollBar::handle:horizontal {{
                background: transparent;
                border: none;
            }}
            /* Modern Slim Pill Scrollbar */
            QScrollBar:vertical {{
                background: transparent;
                width: 8px;
                margin: 4px 2px 4px 0px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {handle_bg};
                border-radius: 4px;
                min-height: 32px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {handle_hover};
            }}
            QScrollBar::handle:vertical:pressed {{
                background: #38bdf8;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                background: transparent;
                border: none;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
            QScrollBar:horizontal {{
                background: transparent;
                height: 8px;
                margin: 0px 4px 2px 4px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: {handle_bg};
                border-radius: 4px;
                min-width: 32px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {handle_hover};
            }}
            QScrollBar::handle:horizontal:pressed {{
                background: #38bdf8;
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
                background: transparent;
                border: none;
            }}
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
                background: transparent;
            }}
        """)

    def set_blur_enabled(self, enabled: bool):
        self._blur_enabled = enabled
        self.update()

    def set_maximized(self, maximized: bool):
        self._is_maximized = maximized
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        radius = 0 if self._is_maximized else 14

        if is_light:
            border_col = QColor(0, 0, 0, 0) if self._is_maximized else (QColor(56, 189, 248, 120) if self._is_active else QColor(0, 0, 0, 30))
            tint = QColor(248, 250, 252, 220) if self._blur_enabled else QColor(241, 245, 249, 250)
        else:
            border_col = QColor(0, 0, 0, 0) if self._is_maximized else (QColor(56, 189, 248, 90) if self._is_active else QColor(255, 255, 255, 25))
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

    def contextMenuEvent(self, event):
        """Prevent context menu from bubbling up to parent desktop."""
        event.accept()


class SettingsContentWidget(QWidget):
    """
    Vitre Settings Main Content Area (Sidebar + Search Bar + View Stack).
    Loads views lazily on demand for instant startup.
    """
    _TAB_INDEX = {
        "home": 0,
        "network": 1,
        "bluetooth": 2,
        "display": 3,
        "sound": 4,
        "mouse": 5,
        "power": 6,
        "storage": 7,
        "appearance": 8,
        "desktop": 9,
        "panels": 10,
        "icons": 11,
        "apps": 12,
        "app_notifications": 13,
        "app_permissions": 14,
        "shortcuts": 15,
        "users": 16,
        "language": 17,
        "datetime": 18,
        "about": 19,
    }

    def __init__(self, start_tab: str = "home", app_id: Optional[str] = None, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("settingsContentWidget")
        self.setStyleSheet("QWidget#settingsContentWidget { background: transparent; }")
        self._initial_app_id = app_id
        if app_id:
            self.current_tab = "apps"
        else:
            self.current_tab = start_tab if start_tab in self._TAB_INDEX else "home"
        self._nav_buttons = {}
        self._category_labels = {}
        self._nav_separators = []
        self._loaded_views = {}
        self._scroll_containers = {}
        self._init_ui()
        if self._initial_app_id:
            self.open_app_detail(self._initial_app_id)
        else:
            self._select_tab(self.current_tab)
        bus.subscribe("theme_changed", self.update_theme)
        bus.subscribe("open_settings_app", self.open_app_detail)
        bus.subscribe("open_settings_permissions", self.open_app_permissions)
        bus.subscribe("open_settings_notifications", self.open_app_notifications)
        subscribe(self.retranslate_ui)
        try:
            self.destroyed.connect(lambda: unsubscribe(self.retranslate_ui))
            self.destroyed.connect(lambda: bus.unsubscribe("open_settings_app", self.open_app_detail))
            self.destroyed.connect(lambda: bus.unsubscribe("open_settings_permissions", self.open_app_permissions))
            self.destroyed.connect(lambda: bus.unsubscribe("open_settings_notifications", self.open_app_notifications))
        except Exception:
            pass
        cursor_service.cursor_changed.connect(lambda *_: self.setCursor(cursor_service.cursor("arrow")))

    def open_app_detail(self, target_id: str) -> bool:
        """Switches to the Applications tab and opens the specific application's detail page."""
        self._select_tab("apps")
        apps_view = self._get_or_create_view("apps")
        if hasattr(apps_view, "open_app_by_id"):
            return apps_view.open_app_by_id(target_id)
        return False

    def open_app_notifications(self, target_id: str = "") -> bool:
        """Switches to the Notifications tab and highlights or filters the target application."""
        self._select_tab("app_notifications")
        notif_view = self._get_or_create_view("app_notifications")
        if target_id and hasattr(notif_view, "highlight_or_filter_app"):
            notif_view.highlight_or_filter_app(target_id)
        return True

    def open_app_permissions(self, target_id: str = "") -> bool:
        """Switches to the Permissions tab and opens the specific application's permission management."""
        self._select_tab("app_permissions")
        perm_view = self._get_or_create_view("app_permissions")
        if target_id and hasattr(perm_view, "open_app_by_id"):
            return perm_view.open_app_by_id(target_id)
        return True

    def contextMenuEvent(self, event):
        """Prevent unhandled context menu events from bubbling up to desktop."""
        event.accept()

    def _get_or_create_view(self, tab_id: str) -> QWidget:
        if tab_id in self._loaded_views:
            return self._loaded_views[tab_id]

        view = None
        if tab_id == "home":
            view = HomeView(theme=self.theme)
            view.navigate_to_tab.connect(self._select_tab)
        elif tab_id == "network":
            view = NetworkView(theme=self.theme)
        elif tab_id == "bluetooth":
            view = BluetoothView(theme=self.theme)
        elif tab_id == "appearance":
            view = AppearanceView(theme=self.theme)
            view.theme_changed.connect(self.update_theme)
        elif tab_id == "apps":
            view = AppsView(theme=self.theme)
            view.navigate_to_notifications.connect(self.open_app_notifications)
            view.navigate_to_permissions.connect(self.open_app_permissions)
        elif tab_id == "app_notifications":
            view = AppNotificationsView(theme=self.theme)
        elif tab_id == "app_permissions":
            view = AppPermissionsView(theme=self.theme)
        elif tab_id == "icons":
            view = IconsView(theme=self.theme)
        elif tab_id == "desktop":
            view = DesktopView(theme=self.theme)
        elif tab_id == "panels":
            view = PanelsView(theme=self.theme)
        elif tab_id == "display":
            view = DisplayView(theme=self.theme)
        elif tab_id == "mouse":
            view = MouseView(theme=self.theme)
        elif tab_id == "shortcuts":
            view = ShortcutsView(theme=self.theme)
        elif tab_id == "power":
            view = PowerView(theme=self.theme)
        elif tab_id == "storage":
            view = StorageView(theme=self.theme)
            view.navigate_to_apps.connect(lambda: self._select_tab("apps"))
            view.navigate_to_app.connect(self.open_app_detail)
        elif tab_id == "sound":
            view = SoundView(theme=self.theme)
        elif tab_id == "language":
            view = LanguageView(theme=self.theme)
            view.language_changed.connect(self._on_language_changed)
        elif tab_id == "datetime":
            view = DatetimeView(theme=self.theme)
        elif tab_id == "users":
            view = UsersView(theme=self.theme)
        elif tab_id == "about":
            view = AboutView(theme=self.theme)

        if view is not None:
            self._loaded_views[tab_id] = view
            if tab_id in self._scroll_containers:
                page_container = QWidget()
                page_container.setObjectName(f"pageWrap_{tab_id}")
                page_container.setStyleSheet(f"QWidget#pageWrap_{tab_id} {{ background: transparent; }}")
                page_layout = QVBoxLayout(page_container)
                page_layout.setContentsMargins(0, 0, 16, 16)
                page_layout.setSpacing(0)
                page_layout.addWidget(view)
                self._scroll_containers[tab_id].setWidget(page_container)
                enable_drag_scroll(self._scroll_containers[tab_id])
        return view

    @property
    def view_home(self):
        return self._get_or_create_view("home")

    @property
    def view_network(self):
        return self._get_or_create_view("network")

    @property
    def view_bluetooth(self):
        return self._get_or_create_view("bluetooth")

    @property
    def view_appearance(self):
        return self._get_or_create_view("appearance")

    @property
    def view_apps(self):
        return self._get_or_create_view("apps")

    @property
    def view_app_notifications(self):
        return self._get_or_create_view("app_notifications")

    @property
    def view_app_permissions(self):
        return self._get_or_create_view("app_permissions")

    @property
    def view_icons(self):
        return self._get_or_create_view("icons")

    @property
    def view_desktop(self):
        return self._get_or_create_view("desktop")

    @property
    def view_panels(self):
        return self._get_or_create_view("panels")

    @property
    def view_display(self):
        return self._get_or_create_view("display")

    @property
    def view_mouse(self):
        return self._get_or_create_view("mouse")

    @property
    def view_shortcuts(self):
        return self._get_or_create_view("shortcuts")

    @property
    def view_power(self):
        return self._get_or_create_view("power")

    @property
    def view_storage(self):
        return self._get_or_create_view("storage")

    @property
    def view_sound(self):
        return self._get_or_create_view("sound")

    @property
    def view_language(self):
        return self._get_or_create_view("language")

    @property
    def view_datetime(self):
        return self._get_or_create_view("datetime")

    @property
    def view_users(self):
        return self._get_or_create_view("users")

    @property
    def view_about(self):
        return self._get_or_create_view("about")

    @property
    def _tabs_map(self):
        return {
            tab_id: (idx, self._get_or_create_view(tab_id))
            for tab_id, idx in self._TAB_INDEX.items()
        }

    def _init_ui(self):
        body_layout = QHBoxLayout(self)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # Left Sidebar Navigation (Independent scroll without visible scrollbars)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("settingsSidebar")
        self.sidebar.setFixedWidth(265)

        sb_outer_layout = QVBoxLayout(self.sidebar)
        sb_outer_layout.setContentsMargins(0, 0, 0, 0)
        sb_outer_layout.setSpacing(0)

        self.sidebar_scroll = QScrollArea()
        self.sidebar_scroll.setObjectName("settingsSidebarScroll")
        self.sidebar_scroll.setWidgetResizable(True)
        self.sidebar_scroll.setFrameShape(QFrame.NoFrame)
        self.sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidebar_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidebar_scroll.horizontalScrollBar().setEnabled(False)
        self.sidebar_scroll.horizontalScrollBar().valueChanged.connect(
            lambda v: self.sidebar_scroll.horizontalScrollBar().setValue(0) if v != 0 else None
        )
        self.sidebar_scroll.setStyleSheet("""
            QScrollArea#settingsSidebarScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#settingsSidebarScroll QScrollBar:vertical,
            QScrollArea#settingsSidebarScroll QScrollBar:horizontal {
                width: 0px;
                height: 0px;
                background: transparent;
            }
        """)

        self.sidebar_content = QWidget()
        self.sidebar_content.setObjectName("settingsSidebarContent")
        self.sidebar_content.setMaximumWidth(265)
        self.sidebar_content.setStyleSheet("QWidget#settingsSidebarContent { background: transparent; }")

        sb_layout = QVBoxLayout(self.sidebar_content)
        sb_layout.setContentsMargins(8, 12, 8, 12)
        sb_layout.setSpacing(4)

        nav_structure = [
            # 1: Ana Sayfa
            ("item", "home", "home", "Home Page"),

            # Kategori: Bağlantılar
            ("category", "connections", "Connections"),
            ("item", "network", "wifi", "Network & Internet"),
            ("item", "bluetooth", "bluetooth", "Bluetooth"),

            # Kategori: Cihazlar
            ("category", "devices", "Devices"),
            ("item", "display", "display", "Display"),
            ("item", "sound", "volume_high", "Sound & PipeWire"),
            ("item", "mouse", "mouse", "Mouse & Touchpad"),
            ("item", "power", "battery", "Power Settings"),
            ("item", "storage", "harddrive", "Storage"),

            # Kategori: Kişiselleştirme
            ("category", "personalization", "Personalization"),
            ("item", "appearance", "palette", "Appearance & Theme"),
            ("item", "desktop", "layout", "Desktop & Panel"),
            ("item", "panels", "sliders", "Quick Settings & Notifications"),
            ("item", "icons", "app", "Icons"),

            # Kategori: Uygulamalar
            ("category", "applications", "Applications"),
            ("item", "apps", "grid", "Applications"),
            ("item", "app_notifications", "bell", "Notifications"),
            ("item", "app_permissions", "shield", "Permissions"),
            ("item", "shortcuts", "keyboard", "Shortcuts"),

            # Kategori: Hesap
            ("category", "account", "Account"),
            ("item", "users", "user", "User Accounts"),

            # Kategori: Yerelleştirme
            ("category", "localization", "Localization"),
            ("item", "language", "language", "Language & Input"),
            ("item", "datetime", "clock", "Date & Time"),

            # (en son) Artan Linux Hakkında
            ("separator", None, None),
            ("item", "about", "info", "About Artan Linux"),
        ]

        self._nav_structure = nav_structure
        self._nav_items_data = [(elem[1], elem[2], elem[3]) for elem in nav_structure if elem[0] == "item"]

        for elem in nav_structure:
            kind = elem[0]
            if kind == "category":
                cat_id, cat_msgid = elem[1], elem[2]
                lbl = QLabel(_(cat_msgid))
                lbl.setObjectName(f"navCategory_{cat_id}")
                lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                self._category_labels[cat_id] = (lbl, cat_msgid)
                sb_layout.addWidget(lbl)
            elif kind == "separator":
                sep = QFrame()
                sep.setObjectName("navCategorySeparator")
                sep.setFrameShape(QFrame.HLine)
                sep.setFrameShadow(QFrame.Plain)
                sep.setFixedHeight(1)
                self._nav_separators.append(sep)
                sb_layout.addWidget(sep)
            elif kind == "item":
                tab_id, icon_name, msgid = elem[1], elem[2], elem[3]
                escaped_label = format_btn_text(_(msgid))
                btn = QPushButton(f"  {escaped_label}")
                btn.setObjectName("navBtn")
                btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                btn.setToolTip(_(msgid))
                btn.setIcon(SvgIconHelper.fixed_icon(icon_name, "#cbd5e1", 16))
                btn.setIconSize(QSize(16, 16))
                btn.setCursor(Qt.PointingHandCursor)
                btn.clicked.connect(lambda checked=False, tid=tab_id: self._select_tab(tid))
                self._nav_buttons[tab_id] = btn
                sb_layout.addWidget(btn)

        sb_layout.addStretch(1)
        self.sidebar_scroll.setWidget(self.sidebar_content)
        enable_drag_scroll(self.sidebar_scroll)
        sb_outer_layout.addWidget(self.sidebar_scroll)
        body_layout.addWidget(self.sidebar)

        # Right Content Area (Fixed Top Search Bar + Stacked Pages)
        content_wrap = QWidget()
        content_wrap.setObjectName("settingsContentWrap")
        content_wrap.setStyleSheet("QWidget#settingsContentWrap { background: transparent; }")

        cw_layout = QVBoxLayout(content_wrap)
        cw_layout.setContentsMargins(24, 16, 12, 16)
        cw_layout.setSpacing(14)

        # Top Search Bar (Fixed at the top, aligned with cards)
        search_box = QHBoxLayout()
        search_box.setContentsMargins(0, 0, 16, 0)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(_("Search settings…"))
        self.search_action = self.search_input.addAction(SvgIconHelper.fixed_icon("search", "#94a3b8", 14), QLineEdit.LeadingPosition)
        self.search_action.setVisible(True)
        self.search_input.textChanged.connect(self._on_search_query_changed)
        search_box.addWidget(self.search_input)
        cw_layout.addLayout(search_box)

        # Stacked Pages
        self.stack = QStackedWidget()

        for tab_id in self._TAB_INDEX.keys():
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            scroll.setStyleSheet("background: transparent; border: none;")
            scroll.setFocusPolicy(Qt.NoFocus)
            try:
                scroll.viewport().setFocusPolicy(Qt.NoFocus)
                scroll.viewport().setAutoFillBackground(False)
            except Exception:
                pass
            enable_drag_scroll(scroll)
            self._scroll_containers[tab_id] = scroll
            self.stack.addWidget(scroll)

        # Search Results Page (Index 16)
        self.search_results_view = QWidget()
        self.search_results_layout = QVBoxLayout(self.search_results_view)
        self.search_results_layout.setContentsMargins(0, 0, 16, 16)
        self.search_results_layout.setSpacing(8)

        scroll_search = QScrollArea()
        scroll_search.setWidgetResizable(True)
        scroll_search.setFrameShape(QFrame.NoFrame)
        scroll_search.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_search.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_search.setStyleSheet("background: transparent; border: none;")
        scroll_search.setFocusPolicy(Qt.NoFocus)
        try:
            scroll_search.viewport().setFocusPolicy(Qt.NoFocus)
            scroll_search.viewport().setAutoFillBackground(False)
        except Exception:
            pass
        scroll_search.setWidget(self.search_results_view)
        enable_drag_scroll(scroll_search)
        self.stack.addWidget(scroll_search)

        cw_layout.addWidget(self.stack, 1)
        body_layout.addWidget(content_wrap, 1)

        self._apply_static_theme()

    def _apply_static_theme(self):
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # Sidebar styling
        sb_bg = tokens["sidebar_bg"]
        sb_border = tokens["card_border"]
        self.sidebar.setStyleSheet(f"""
            QFrame#settingsSidebar {{
                background: {sb_bg};
                border-right: 1px solid {sb_border};
                border-bottom-left-radius: 12px;
            }}
        """)

        # Nav buttons styling
        btn_col = tokens["sidebar_btn_fg"]
        btn_hover_bg = tokens["sidebar_btn_hover"]
        btn_active_bg = tokens["sidebar_btn_active_bg"]
        btn_active_border = tokens["sidebar_btn_active_border"]
        btn_active_col = tokens["sidebar_btn_active_fg"]

        is_rtl = QApplication.isRightToLeft()
        align = "right" if is_rtl else "left"

        nav_style = f"""
            QPushButton#navBtn {{
                text-align: {align};
                min-height: 38px;
                padding: 0px 10px;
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
            icon_col = (btn_active_col if is_active else tokens["sidebar_btn_fg"])
            icon_name = "home"
            for t_id, i_name, _lbl in self._nav_items_data:
                if t_id == tid:
                    icon_name = i_name
                    break
            btn.setIcon(SvgIconHelper.fixed_icon(icon_name, icon_col, 16))

        # Category headers and separators styling
        cat_col = tokens.get("text_muted", "#94a3b8")
        cat_style = f"""
            QLabel {{
                color: {cat_col};
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.5px;
                background: transparent;
                border: none;
                margin-top: 10px;
                margin-bottom: 2px;
                padding-left: 10px;
                padding-right: 10px;
                text-align: {align};
            }}
        """
        for lbl, _cat_msgid in getattr(self, "_category_labels", {}).values():
            lbl.setStyleSheet(cat_style)

        sep_col = tokens.get("card_border", "rgba(255, 255, 255, 0.08)")
        for sep in getattr(self, "_nav_separators", []):
            sep.setStyleSheet(f"background-color: {sep_col}; margin: 8px 10px 6px 10px; border: none;")

        # Search input styling
        input_bg = tokens["input_bg"]
        input_border = tokens["input_border"]
        input_col = tokens["text_main"]
        is_light = (getattr(self.theme, "mode", "dark") == "light")
        placeholder_col = "#475569" if is_light else "rgba(255, 255, 255, 0.40)"
        icon_col = "#475569" if is_light else "#94a3b8"
        if hasattr(self, "search_action") and self.search_action:
            self.search_action.setIcon(SvgIconHelper.fixed_icon("search", icon_col, 14))
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background: {input_bg};
                border: 1px solid {input_border};
                border-radius: 8px;
                padding: 9px 14px 9px 6px;
                font-size: 13px;
                color: {input_col};
                placeholder-text-color: {placeholder_col};
            }}
            QLineEdit:focus {{
                border-color: {tokens['accent']};
                background: {input_bg};
            }}
        """)

    def update_theme(self, theme=None):
        """Live synchronization of light/dark theme styles across settings."""
        # Normalize string mode to Theme object for consistent handling
        if theme is not None:
            if isinstance(theme, str):
                try:
                    from src.vitre_shell.theme import Theme
                    theme_obj = Theme(config)
                    # Ensure mode matches string
                    if getattr(theme_obj, "mode", "").lower() != theme.lower():
                        theme_obj.mode = theme.lower()
                    self.theme = theme_obj
                    # Apply globally to QApplication palette/stylesheet (prevents blue highlight overlay)
                    try:
                        from PySide6.QtWidgets import QApplication
                        app = QApplication.instance()
                        if app and hasattr(theme_obj, "apply"):
                            theme_obj.apply(app)
                    except Exception:
                        pass
                except Exception:
                    self.theme = theme
            else:
                self.theme = theme
                # Also apply if Theme object
                try:
                    from PySide6.QtWidgets import QApplication
                    app = QApplication.instance()
                    if app and hasattr(theme, "apply"):
                        theme.apply(app)
                except Exception:
                    pass
        self._apply_static_theme()

        # Propagate theme only to already loaded views
        for view_widget in self._loaded_views.values():
            if hasattr(view_widget, "update_theme"):
                view_widget.update_theme(self.theme)

    def get_window_title(self) -> str:
        return f"{_('Settings')} - {_('Control Center')}"

    def _on_language_changed(self, lang_code: str = None):
        win = self.window()
        if win and hasattr(win, "retranslate_ui") and win != self:
            win.retranslate_ui(lang_code)
        else:
            self.retranslate_ui(lang_code)

    def retranslate_ui(self, lang_code: str = None):
        # Keep sidebar strictly aligned without horizontal offset
        if hasattr(self, "sidebar_scroll") and self.sidebar_scroll:
            try:
                self.sidebar_scroll.horizontalScrollBar().setValue(0)
            except Exception:
                pass

        # Update host container / window title
        new_title = self.get_window_title()
        p = self.parent()
        while p:
            if hasattr(p, "set_title") and callable(p.set_title):
                try:
                    p.set_title(new_title)
                except Exception:
                    pass
                break
            if isinstance(p, QMainWindow) or (hasattr(p, "isWindow") and p.isWindow()):
                try:
                    p.setWindowTitle(new_title)
                except Exception:
                    pass
                break
            p = p.parent()

        self.search_input.setPlaceholderText(_("Search settings…"))
        tokens = get_theme_tokens(self.theme)
        is_rtl = QApplication.isRightToLeft()
        align = "right" if is_rtl else "left"
        btn_col = tokens["sidebar_btn_fg"]
        btn_hover_bg = tokens["sidebar_btn_hover"]
        btn_active_bg = tokens["sidebar_btn_active_bg"]
        btn_active_border = tokens["sidebar_btn_active_border"]
        btn_active_col = tokens["sidebar_btn_active_fg"]

        nav_style = f"""
            QPushButton#navBtn {{
                text-align: {align};
                min-height: 38px;
                padding: 0px 10px;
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
            }}
            QPushButton#navBtn[active="true"] {{
                color: {btn_active_col};
                font-weight: 600;
                background: {btn_active_bg};
                border: 1px solid {btn_active_border};
            }}
        """

        for tab_id, icon_name, msgid in self._nav_items_data:
            if tab_id in self._nav_buttons:
                escaped_text = format_btn_text(_(msgid))
                self._nav_buttons[tab_id].setText(f"  {escaped_text}")
                self._nav_buttons[tab_id].setToolTip(_(msgid))
                self._nav_buttons[tab_id].setStyleSheet(nav_style)
                is_active = (tab_id == self.current_tab)
                icon_color = tokens["sidebar_btn_active_fg"] if is_active else tokens["sidebar_btn_fg"]
                self._nav_buttons[tab_id].setIcon(SvgIconHelper.fixed_icon(icon_name, icon_color, 16))

        # Retranslate category headers
        cat_col = tokens.get("text_muted", "#94a3b8")
        cat_style = f"""
            QLabel {{
                color: {cat_col};
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.5px;
                background: transparent;
                border: none;
                margin-top: 10px;
                margin-bottom: 2px;
                padding-left: 10px;
                padding-right: 10px;
                text-align: {align};
            }}
        """
        for cat_id, (lbl, cat_msgid) in getattr(self, "_category_labels", {}).items():
            lbl.setText(_(cat_msgid))
            lbl.setStyleSheet(cat_style)

        sep_col = tokens.get("card_border", "rgba(255, 255, 255, 0.08)")
        for sep in getattr(self, "_nav_separators", []):
            sep.setStyleSheet(f"background-color: {sep_col}; margin: 8px 10px 6px 10px; border: none;")

        for tab_id, view_widget in list(self._loaded_views.items()):
            if hasattr(view_widget, "retranslate_ui"):
                try:
                    view_widget.retranslate_ui()
                except Exception as e:
                    logger.debug("Error in retranslate_ui for %s: %s", tab_id, e)
            elif tab_id == self.current_tab:
                if hasattr(view_widget, "_init_ui"):
                    try:
                        view_widget._init_ui()
                    except Exception as e:
                        logger.debug("Error in _init_ui for %s: %s", tab_id, e)
            else:
                setattr(view_widget, "_needs_refresh", True)

    def _select_tab(self, tab_id: str):
        if tab_id not in self._TAB_INDEX:
            tab_id = "home"
        self.current_tab = tab_id
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)

        # Load view on demand
        view = self._get_or_create_view(tab_id)
        if getattr(view, "_needs_refresh", False):
            setattr(view, "_needs_refresh", False)
            if hasattr(view, "retranslate_ui"):
                view.retranslate_ui()
            elif hasattr(view, "_init_ui"):
                view._init_ui()

        idx = self._TAB_INDEX[tab_id]
        self.stack.setCurrentIndex(idx)

        tokens = get_theme_tokens(self.theme)
        for tid, btn in self._nav_buttons.items():
            is_act = (tid == tab_id)
            btn.setProperty("active", is_act)
            icon_color = tokens["sidebar_btn_active_fg"] if is_act else tokens["sidebar_btn_fg"]
            icon_name = "home"
            for t_id, i_name, _lbl in self._nav_items_data:
                if t_id == tid:
                    icon_name = i_name
                    break
            btn.setIcon(SvgIconHelper.fixed_icon(icon_name, icon_color, 16))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        active_btn = self._nav_buttons.get(tab_id)
        if active_btn and hasattr(self, "sidebar_scroll"):
            self.sidebar_scroll.ensureWidgetVisible(active_btn, 0, 20)
            self.sidebar_scroll.horizontalScrollBar().setValue(0)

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

        tokens = get_theme_tokens(self.theme)
        header_lbl = QLabel(_("Results for '{query}':", query=query))
        header_lbl.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-bottom: 6px; background: transparent; border: none;")
        self.search_results_layout.addWidget(header_lbl)

        search_index = [
            ("home", _("Home Page"), "Ana Sayfa, Home, Overview, Başlangıç, Genel Bakış", "home"),
            ("network", _("Network & Internet"), "Wi-Fi, Ethernet, IP, DNS, VPN, Hotspot, Bağlantılar, Ağ", "wifi"),
            ("bluetooth", _("Bluetooth"), "Bluetooth, Pairing, BlueZ, Bağlantılar", "bluetooth"),
            ("display", _("Display"), "Ekran, Monitor, Resolution, Hz, Scale, Night Light, HDR, Cihazlar, Çözünürlük", "display"),
            ("sound", _("Sound & PipeWire"), "Volume, Speakers, Microphone, VU-Meter, PipeWire, Ses, Cihazlar", "volume_high"),
            ("mouse", _("Mouse & Touchpad"), "Fare, Dokunmatik Alan, Touchpad, Mouse, Trackpad, Hassasiyet, Sensitivity, Pointer, USB Fare, Sol El, Sağ El, Çift Tıklama, Tap to Click, Natural Scrolling, Cihazlar", "mouse"),
            ("power", _("Power Settings"), "Battery, Power Saver, Balanced, Performance, Güç, Pil, Cihazlar", "battery"),
            ("storage", _("Storage"), "Depolama, Disk, Sabit Disk, Alan, Dosya Boyutları, Hafıza, Storage, Hard Drive, Free Space, Cache, Temizle, Cihazlar, SSD, HDD", "harddrive"),
            ("appearance", _("Appearance & Theme"), "Dark Theme, Light Theme, Wallpaper, Blur, Görünüm, Tema, Kişiselleştirme", "palette"),
            ("desktop", _("Desktop & Panel"), "Single Panel, Dual Panel, Dock, Taskbar, Masaüstü, Panel, Kişiselleştirme", "layout"),
            ("panels", _("Quick Settings & Notifications"), "Fullscreen, Columns, Quick Settings, Notifications, Hızlı Ayarlar, Bildirimler, Denetim Merkezi, Buton Sütun Sayısı, Tam Ekran Panel, Kişiselleştirme", "sliders"),
            ("icons", _("Icons"), "Simgeler, Simge Teması, Icon Themes, Vitre Modern, Vitre Neon, Vitre Pastel, Klasör Simgeleri, Folder Icons, Desktop Icons, Kişiselleştirme", "app"),
            ("apps", _("Applications"), "Applications, Apps, Uygulamalar, Installed Apps, Clear Data, Force Stop, Cache", "grid"),
            ("app_notifications", _("Notifications"), "Bildirimler, Uygulama Bildirimleri, Notifications, App Notifications, Masaüstü Bildirimleri, Uyarılar, Popups, Desktop Alerts", "bell"),
            ("app_permissions", _("Permissions"), "İzinler, Uygulama İzinleri, Permissions, Privacy, App Permissions, Kamera, Mikrofon, Konum, Dosyalar, Depolama, Ağ, Ses, Camera, Microphone, Location, Files, Storage, Gizlilik", "shield"),
            ("shortcuts", _("Shortcuts"), "Kısayollar, Klavye Kısayolları, Tuşlar, Shortcuts, Hotkeys, Keybindings, Super, Alt+Tab, Alt+F4, Ctrl+Alt+T, Workspaces, Pencereler, Tuş Kombinasyonları, Uygulamalar", "keyboard"),
            ("users", _("User Accounts"), "Kullanıcılar, Şifre Değiştirme, Yeni Kullanıcı, Parola, Yetkiler, Users, Password, Accounts, Hesap", "user"),
            ("language", _("Language & Input"), "Language, Keyboard, Locale, TR-Q, TR-F, Dil, Giriş, Klavye, Yerelleştirme", "language"),
            ("datetime", _("Date & Time"), "Clock, NTP, Timezone, 24-Hour, Tarih, Saat, Saat Dilimi, Yerelleştirme", "clock"),
            ("about", _("About Artan Linux"), "Artan Linux, Kernel, CPU, RAM, Specs, Onur Kol, Sistem Bilgisi, Hakkında", "info"),
        ]

        matches = 0
        for tab_id, title, keywords, icon_name in search_index:
            if q in title.lower() or q in keywords.lower() or q in tab_id.lower():
                matches += 1
                res_card = self._create_search_result_item(tab_id, title, keywords, icon_name)
                self.search_results_layout.addWidget(res_card)

        if matches == 0:
            no_res = QLabel(_("No matching settings found."))
            no_res.setStyleSheet(f"font-size: 13px; color: {tokens['text_muted']}; padding: 20px 0; background: transparent; border: none;")
            self.search_results_layout.addWidget(no_res)

        self.search_results_layout.addStretch(1)
        self.stack.setCurrentIndex(self.stack.count() - 1)

    def _create_search_result_item(self, tab_id: str, title: str, keywords: str, icon_name: str) -> QWidget:
        tokens = get_theme_tokens(self.theme)
        card = QFrame()
        card.setObjectName("searchCard")
        card.setCursor(Qt.PointingHandCursor)
        card.setStyleSheet(f"""
            QFrame#searchCard {{
                background: {tokens['card_bg']};
                border: 1px solid {tokens['card_border']};
                border-radius: 10px;
            }}
            QFrame#searchCard:hover {{
                background: {tokens['card_hover_bg']};
                border-color: {tokens['accent']};
            }}
            QFrame#searchCard > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(38, 38)
        icon_lbl.setStyleSheet(f"""
            background: {tokens['banner_icon_bg']};
            border: 1px solid {tokens['row_border']};
            border-radius: 8px;
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, tokens['banner_icon_fg'] if tokens['is_light'] else "#ffffff", 20))
        layout.addWidget(icon_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        t_lbl = QLabel(format_btn_text(title))
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        k_lbl = QLabel(keywords)
        k_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        info.addWidget(t_lbl)
        info.addWidget(k_lbl)
        layout.addLayout(info, 1)

        btn_go = QPushButton(_("Open →"))
        btn_go.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        btn_go.setCursor(Qt.PointingHandCursor)
        btn_go.clicked.connect(lambda: self._select_tab(tab_id))
        layout.addWidget(btn_go)

        card.mousePressEvent = lambda event: self._select_tab(tab_id) if event.button() == Qt.LeftButton else None
        return card


def create_settings_widget(start_tab: str = "home", app_id: Optional[str] = None, theme=None) -> QWidget:
    return SettingsContentWidget(start_tab=start_tab, app_id=app_id, theme=theme)


class SettingsWindow(FrostedGlassMixin, QMainWindow):
    """
    Standalone Vitre Settings Window Wrapper with Frosted Glass Aesthetics.
    """
    def __init__(self, start_tab: str = "home", app_id: Optional[str] = None, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme or Theme(config)
        self.current_tab = "apps" if app_id else start_tab
        self._initial_app_id = app_id

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setObjectName("settingsWindow")

        self._is_active = True
        self._resizing = False
        self._resize_edge = 0
        self._drag_pos = None
        self._is_custom_maximized = False

        self._blur_enabled = True
        try:
            self._blur_enabled = bool(config.get("theme.blurEnabled", True))
        except Exception:
            self._blur_enabled = True

        self._init_ui()
        bus.subscribe("theme_changed", self.update_theme)
        config.subscribe(self._on_config_changed)
        subscribe(self.retranslate_ui)
        cursor_service.cursor_changed.connect(lambda *_: self.setCursor(cursor_service.cursor("arrow")))
        self.setMinimumSize(400, 300)
        self.resize(1240, 720)
        # Deterministic initial placement — center on primary screen (Wayland move is ignored, so use timer)
        try:
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._center_on_screen)
        except Exception:
            pass
        # Shared QVitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "title_bar", None))

    def open_app_detail(self, app_id: str) -> bool:
        """Navigates to the app detail page in Settings."""
        if hasattr(self, "content_widget") and hasattr(self.content_widget, "open_app_detail"):
            return self.content_widget.open_app_detail(app_id)
        return False

    def open_app_notifications(self, app_id: str = "") -> bool:
        """Navigates to the app notifications page in Settings."""
        if hasattr(self, "content_widget") and hasattr(self.content_widget, "open_app_notifications"):
            return self.content_widget.open_app_notifications(app_id)
        return False

    def open_app_permissions(self, app_id: str = "") -> bool:
        """Navigates to the app permissions page in Settings."""
        if hasattr(self, "content_widget") and hasattr(self.content_widget, "open_app_permissions"):
            return self.content_widget.open_app_permissions(app_id)
        return False

    def contextMenuEvent(self, event):
        """Prevent context menu from bubbling up to parent desktop."""
        event.accept()

    def _init_ui(self):
        self.setWindowTitle(f"{_('Settings')} - {_('Control Center')}")

        self.central_widget = GlassCentralWidget(self, theme=self.theme)
        self.setCentralWidget(self.central_widget)

        root_layout = QVBoxLayout(self.central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.title_bar = GlassTitleBar(self, theme=self.theme)
        root_layout.addWidget(self.title_bar)

        self.content_widget = SettingsContentWidget(
            start_tab=self.current_tab,
            app_id=self._initial_app_id,
            parent=self.central_widget,
            theme=self.theme
        )
        root_layout.addWidget(self.content_widget, 1)

    def update_theme(self, theme=None):
        # Normalize string mode to Theme object and apply globally
        if theme is not None:
            if isinstance(theme, str):
                try:
                    from src.vitre_shell.theme import Theme
                    theme_obj = Theme(config)
                    if getattr(theme_obj, "mode", "").lower() != theme.lower():
                        theme_obj.mode = theme.lower()
                    self.theme = theme_obj
                    try:
                        from PySide6.QtWidgets import QApplication
                        app = QApplication.instance()
                        if app and hasattr(theme_obj, "apply"):
                            theme_obj.apply(app)
                    except Exception:
                        pass
                except Exception:
                    self.theme = theme
            else:
                self.theme = theme
                try:
                    from PySide6.QtWidgets import QApplication
                    app = QApplication.instance()
                    if app and hasattr(theme, "apply"):
                        theme.apply(app)
                except Exception:
                    pass
        self.title_bar.update_theme(self.theme)
        self.central_widget.update_theme(self.theme)
        self.content_widget.update_theme(self.theme)

    def retranslate_ui(self, lang_code: str = None):
        self.setWindowTitle(f"{_('Settings')} - {_('Control Center')}")
        if hasattr(self, "title_bar") and hasattr(self.title_bar, "retranslate_ui"):
            self.title_bar.retranslate_ui()
        if hasattr(self, "content_widget") and hasattr(self.content_widget, "retranslate_ui"):
            self.content_widget.retranslate_ui(lang_code)

    def _on_config_changed(self, key_path: str, value):
        if key_path == "theme.blurEnabled":
            self._blur_enabled = bool(value)
            self.apply_blur_setting(self._blur_enabled)
            self.update()

    @property
    def stack(self):
        return self.content_widget.stack

    @property
    def search_input(self):
        return self.content_widget.search_input

    @property
    def search_results_layout(self):
        return self.content_widget.search_results_layout

    @property
    def view_display(self):
        return self.content_widget.view_display

    @property
    def view_apps(self):
        return self.content_widget.view_apps

    @property
    def _tabs_map(self):
        return self.content_widget._tabs_map

    def _select_tab(self, tab_id: str):
        self.content_widget._select_tab(tab_id)
        self.current_tab = self.content_widget.current_tab

    def _calculate_maximized_geometry(self) -> QRect:
        mode = config.get("panel.mode", default="dual")
        scr = QGuiApplication.primaryScreen()
        screen_geo = scr.geometry() if scr else QRect(0, 0, 1920, 1080)
        top_inset = 50 if mode in ("dual", "top") else 6
        bottom_inset = 70 if config.get("dock.enabled", default=True) else 10
        if mode in ("single", "bottom"):
            bottom_inset = 60
        return QRect(
            screen_geo.x() + 6,
            screen_geo.y() + top_inset,
            screen_geo.width() - 12,
            screen_geo.height() - top_inset - bottom_inset
        )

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
                self.title_bar.btn_max.setIcon(SvgIconHelper.fixed_icon("window_restore", "#e2e8f0", 12))
                self.title_bar.btn_max.setToolTip(_("Restore"))
                self.title_bar._apply_style(maximized=True)
                self.central_widget._apply_style(active=self._is_active, maximized=True, blur_enabled=self._blur_enabled)
            else:
                self.title_bar.btn_max.setIcon(SvgIconHelper.fixed_icon("window_maximize", "#e2e8f0", 12))
                self.title_bar.btn_max.setToolTip(_("Maximize"))
                self.title_bar._apply_style(maximized=False)
                self.central_widget._apply_style(active=self._is_active, maximized=False, blur_enabled=self._blur_enabled)
            self.update()

    def apply_blur_setting(self, enabled: bool):
        self._blur_enabled = enabled
        if enabled:
            enable_window_blur(self, "vitre-settings")
        else:
            disable_window_blur(self)
        if hasattr(self, "central_widget"):
            self.central_widget.set_blur_enabled(enabled)

    def _center_on_screen(self):
        """Centers window on primary screen's available geometry — deterministic placement."""
        try:
            screen = QGuiApplication.primaryScreen()
            if not screen:
                screens = QGuiApplication.screens()
                screen = screens[0] if screens else None
            if screen:
                geo = screen.availableGeometry() if hasattr(screen, "availableGeometry") else screen.geometry()
                if geo.width() > 0 and geo.height() > 0:
                    x = geo.x() + (geo.width() - self.width()) // 2
                    y = geo.y() + (geo.height() - self.height()) // 2
                    self.move(x, y)
                    if self.windowHandle():
                        self.windowHandle().setPosition(QPoint(x, y))
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        # Ensure centered on every show (covers re-open after close)
        try:
            self._center_on_screen()
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._center_on_screen)
            QTimer.singleShot(50, self._center_on_screen)
        except Exception:
            pass
        if self._blur_enabled:
            enable_window_blur(self, "vitre-settings")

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
        self._update_cursor_for_edge(0)
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        if not self._resizing:
            self._update_cursor_for_edge(0)
        super().leaveEvent(event)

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
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeHorCursor))
        elif edge in (4, 8):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeVerCursor))
        elif edge in (1 | 4, 2 | 8):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeFDiagCursor))
        elif edge in (2 | 4, 1 | 8):
            self.setCursor(cursor_service.cursor(Qt.CursorShape.SizeBDiagCursor))
        else:
            self.setCursor(cursor_service.cursor(Qt.CursorShape.ArrowCursor))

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

