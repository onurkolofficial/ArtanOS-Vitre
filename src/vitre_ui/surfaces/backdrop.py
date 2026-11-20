# -*- coding: utf-8 -*-
"""
Vitre UI - VitreBackdrop & VitreBackdropOverlay
Standardized, centralized desktop background highlighting, dimming, and frosted-glass backdrop management.

Features:
- Unified scrim highlight levels:
    - 'subtle' (Default): Light mode alpha 25, Dark mode alpha 40
    - 'medium': Light mode alpha 50, Dark mode alpha 60
    - 'prominent': Light mode alpha 80, Dark mode alpha 80
    - 'none': Alpha 0 (pure blurred wallpaper + acrylic noise)
- Single-point management across:
    1. Panel menus / flyouts (System Tray, Quick Settings, Calendar, Notification Center)
    2. Launcher opening (Panel mode & Fullscreen mode)
    3. Confirmation & Auth dialogs (Delete shortcuts, Protected folders, Admin auth)
    4. Custom lightbox overlays and app modals
- Seamless blurred wallpaper alignment (aspect-cover + center-crop)
- Acrylic noise grain texture overlay (Windows Acrylic style)
- Smooth fade-in and fade-out animations
- Config reactivity ('theme.backdropHighlight') & EventBus live synchronization
"""

from typing import Optional, Union, Callable
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import (
    Qt, QRect, QRectF, QSize, QPoint, Property, QEasingCurve,
    QPropertyAnimation, Signal, QEvent
)
from PySide6.QtGui import QPainter, QColor, QPixmap, QCursor

from src.vitre_shell.core.blur import SharedBlurProvider, _generate_noise_pixmap, _get_tiled_noise_pixmap
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme


class VitreBackdrop:
    """
    Centralized controller for desktop background highlighting and dimming scrims.
    Standardizes frosted glass backdrop blur, noise grain overlay, and tint scrims.
    """
    LEVEL_SUBTLE = "subtle"          # Görsel 2 seviyesi (Default / Varsayılan)
    LEVEL_MEDIUM = "medium"          # Orta seviye
    LEVEL_PROMINENT = "prominent"    # Görsel 3 seviyesi (Belirgin)
    LEVEL_NONE = "none"              # Vurgusuz (Sadece blur)

    DEFAULT_LEVEL = LEVEL_SUBTLE

    # Light mode tints: Görsel 2 has alpha 25 (default), Görsel 3 has alpha 80
    _SCRIM_LIGHT = {
        LEVEL_SUBTLE: QColor(255, 255, 255, 25),
        LEVEL_MEDIUM: QColor(255, 255, 255, 50),
        LEVEL_PROMINENT: QColor(255, 255, 255, 80),
        LEVEL_NONE: QColor(255, 255, 255, 0),
    }

    # Dark mode tints
    _SCRIM_DARK = {
        LEVEL_SUBTLE: QColor(0, 0, 0, 40),
        LEVEL_MEDIUM: QColor(0, 0, 0, 60),
        LEVEL_PROMINENT: QColor(0, 0, 0, 80),
        LEVEL_NONE: QColor(0, 0, 0, 0),
    }

    # Fallback tints when blur is completely disabled
    _FALLBACK_LIGHT = {
        LEVEL_SUBTLE: QColor(255, 255, 255, 120),
        LEVEL_MEDIUM: QColor(255, 255, 255, 140),
        LEVEL_PROMINENT: QColor(255, 255, 255, 180),
        LEVEL_NONE: QColor(255, 255, 255, 0),
    }

    _FALLBACK_DARK = {
        LEVEL_SUBTLE: QColor(10, 10, 14, 130),
        LEVEL_MEDIUM: QColor(10, 10, 14, 150),
        LEVEL_PROMINENT: QColor(10, 10, 14, 180),
        LEVEL_NONE: QColor(0, 0, 0, 0),
    }

    @classmethod
    def resolve_level(cls, level: Optional[str] = None) -> str:
        """Resolves active backdrop highlight level from parameter or config."""
        if level and str(level).lower() in (cls.LEVEL_SUBTLE, cls.LEVEL_MEDIUM, cls.LEVEL_PROMINENT, cls.LEVEL_NONE):
            return str(level).lower()
        try:
            from src.vitre_shell.core.config import config
            cfg_lvl = str(config.get("theme.backdropHighlight", cls.DEFAULT_LEVEL)).lower()
            if cfg_lvl in (cls.LEVEL_SUBTLE, cls.LEVEL_MEDIUM, cls.LEVEL_PROMINENT, cls.LEVEL_NONE):
                return cfg_lvl
        except Exception:
            pass
        return cls.DEFAULT_LEVEL

    @classmethod
    def is_blur_enabled(cls) -> bool:
        """Checks whether acrylic glass blur is enabled globally."""
        try:
            from src.vitre_shell.core.config import config
            return bool(config.get("theme.blurEnabled", True))
        except Exception:
            return True

    @classmethod
    def get_scrim_color(cls, theme=None, level: Optional[str] = None) -> QColor:
        """Returns the standardized QColor scrim tint for the current theme mode and level."""
        active_level = cls.resolve_level(level)
        is_light = getattr(theme, "mode", "dark") == "light" if theme else False
        table = cls._SCRIM_LIGHT if is_light else cls._SCRIM_DARK
        return QColor(table.get(active_level, table[cls.DEFAULT_LEVEL]))

    @classmethod
    def get_fallback_scrim_color(cls, theme=None, level: Optional[str] = None) -> QColor:
        """Returns fallback tint color when background blur is disabled."""
        active_level = cls.resolve_level(level)
        is_light = getattr(theme, "mode", "dark") == "light" if theme else False
        table = cls._FALLBACK_LIGHT if is_light else cls._FALLBACK_DARK
        return QColor(table.get(active_level, table[cls.DEFAULT_LEVEL]))

    @classmethod
    def get_blurred_pixmap(
        cls,
        target_size: Optional[QSize] = None,
        desktop: Optional[QWidget] = None,
        target_parent: Optional[QWidget] = None
    ) -> Optional[QPixmap]:
        """
        Locates the desktop wallpaper blurred pixmap and returns an aspect-covered + center-cropped copy.
        """
        blurred = None
        # 1. Target parent desktop reference
        if target_parent is not None and hasattr(target_parent, "blurred_wallpaper"):
            bw = getattr(target_parent, "blurred_wallpaper", None)
            if bw and not bw.isNull():
                blurred = bw

        # 2. Desktop reference
        if (blurred is None or blurred.isNull()) and desktop is not None:
            if hasattr(desktop, "blurred_wallpaper"):
                bw = getattr(desktop, "blurred_wallpaper", None)
                if bw and not bw.isNull():
                    blurred = bw

        # 3. Top-level widgets inspection
        if blurred is None or blurred.isNull():
            app = QApplication.instance()
            if app:
                for w in app.topLevelWidgets():
                    if hasattr(w, "blurred_wallpaper"):
                        bw = getattr(w, "blurred_wallpaper", None)
                        if bw and not bw.isNull():
                            blurred = bw
                            break

        # 4. Shared provider cache
        if blurred is None or blurred.isNull():
            try:
                blurred = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if blurred is None or blurred.isNull() or blurred.width() <= 0 or blurred.height() <= 0:
            return None

        # Aspect-cover + center-crop if target size differs (cached by source cacheKey + size)
        if target_size and target_size.isValid() and blurred.size() != target_size:
            w, h = target_size.width(), target_size.height()
            if w > 0 and h > 0:
                cache = getattr(cls, "_scaled_blur_cache", None)
                if cache is None:
                    cache = {}
                    cls._scaled_blur_cache = cache
                ck = (w, h, blurred.cacheKey())
                cached_pm = cache.get(ck)
                if cached_pm is not None and not cached_pm.isNull():
                    return cached_pm
                cover = blurred.scaled(target_size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                cx = max(0, (cover.width() - w) // 2)
                cy = max(0, (cover.height() - h) // 2)
                cropped = cover.copy(cx, cy, w, h)
                res_pm = cropped if not cropped.isNull() else cover
                if len(cache) >= 8:
                    cache.clear()
                cache[ck] = res_pm
                return res_pm

        return blurred

    @classmethod
    def draw_noise(cls, painter: QPainter, rect: QRect):
        """Draws tiled acrylic noise grain overlay over the given rect."""
        try:
            tiled = _get_tiled_noise_pixmap(rect.width(), rect.height())
            if tiled and not tiled.isNull():
                old_comp = painter.compositionMode()
                painter.setCompositionMode(QPainter.CompositionMode_Overlay)
                painter.drawPixmap(rect.topLeft(), tiled)
                painter.setCompositionMode(old_comp)
                return
            noise_pm = _generate_noise_pixmap()
            if noise_pm and not noise_pm.isNull() and noise_pm.width() > 0:
                old_comp = painter.compositionMode()
                painter.setCompositionMode(QPainter.CompositionMode_Overlay)
                nw = noise_pm.width()
                nh = noise_pm.height()
                for x in range(rect.left(), rect.right() + 1, nw):
                    for y in range(rect.top(), rect.bottom() + 1, nh):
                        painter.drawPixmap(x, y, noise_pm)
                painter.setCompositionMode(old_comp)
        except Exception:
            pass

    @classmethod
    def paint_backdrop(
        cls,
        painter: QPainter,
        rect: QRect,
        theme=None,
        level: Optional[str] = None,
        desktop: Optional[QWidget] = None,
        target_parent: Optional[QWidget] = None,
        blurred_pixmap: Optional[QPixmap] = None,
        blur_enabled: Optional[bool] = None,
    ):
        """
        Unified drawing routine for desktop backdrop highlighting.
        Standardizes blur rendering, noise grain, and theme-dependent scrim highlight.
        Pre-composites (blurred wallpaper + noise grain + scrim tint) into a cached
        pixmap so 60 FPS fade-in/out animations do a single fast SourceOver blit.
        """
        active_level = cls.resolve_level(level)
        if active_level == cls.LEVEL_NONE:
            return

        if blur_enabled is None:
            blur_on = cls.is_blur_enabled()
        else:
            blur_on = bool(blur_enabled)

        if blur_on:
            pm = blurred_pixmap or cls.get_blurred_pixmap(rect.size(), desktop=desktop, target_parent=target_parent)
            scrim = cls.get_scrim_color(theme=theme, level=active_level)
            if pm and not pm.isNull() and rect.width() > 0 and rect.height() > 0:
                comp_cache = getattr(cls, "_composite_cache", None)
                if comp_cache is None:
                    comp_cache = {}
                    cls._composite_cache = comp_cache
                comp_key = (rect.width(), rect.height(), pm.cacheKey(), active_level, scrim.rgba())
                comp_pm = comp_cache.get(comp_key)
                if comp_pm is None or comp_pm.isNull():
                    comp_pm = QPixmap(rect.size())
                    comp_pm.fill(Qt.transparent)
                    cp = QPainter(comp_pm)
                    local_rect = QRect(0, 0, rect.width(), rect.height())
                    cp.drawPixmap(local_rect, pm)
                    cls.draw_noise(cp, local_rect)
                    if scrim.alpha() > 0:
                        cp.fillRect(local_rect, scrim)
                    cp.end()
                    if len(comp_cache) >= 8:
                        comp_cache.clear()
                    comp_cache[comp_key] = comp_pm
                painter.drawPixmap(rect, comp_pm)
                return

            # Draw standardized scrim highlight tint when no blurred pixmap is available
            if scrim.alpha() > 0:
                painter.fillRect(rect, scrim)
        else:
            fallback = cls.get_fallback_scrim_color(theme=theme, level=active_level)
            if fallback.alpha() > 0:
                painter.fillRect(rect, fallback)


class VitreBackdropOverlay(QWidget, VitreElementMixin):
    """
    Standardized full-screen or container-level frosted glass backdrop overlay widget.
    Can be used by shell flyouts, full-screen launchers, or lightbox modal dialogs.
    """
    clicked = Signal(QPoint)

    def __init__(
        self,
        theme=None,
        level: Optional[str] = None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        dismiss_on_click: bool = True,
        **kwargs
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._level = level
        self._dismiss_on_click = dismiss_on_click
        self._backdrop_opacity = 0.0
        self._anim = None
        self._active_dialog = None
        self._blurred_cache = None

        self.setObjectName("vitreBackdropOverlay")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.hide()

        # Subscribe to live config / theme updates
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("backdrop_highlight_changed", self._on_highlight_changed)
            bus.subscribe("theme_changed", self._on_theme_changed)
            bus.subscribe("blur_enabled_changed", lambda _: self.update())
        except Exception:
            pass

    def _on_highlight_changed(self, new_level=None):
        if new_level is not None:
            self._level = str(new_level).lower()
        self.update()

    def _on_theme_changed(self, new_theme=None):
        if new_theme:
            self.theme = new_theme
        self.update()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        self.update()

    @property
    def level(self) -> str:
        return VitreBackdrop.resolve_level(self._level)

    @level.setter
    def level(self, val: Optional[str]):
        self._level = str(val).lower() if val is not None else None
        self.update()

    def get_backdrop_opacity(self) -> float:
        return self._backdrop_opacity

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    # Backward compatibility aliases
    get_blur_opacity = get_backdrop_opacity
    set_blur_opacity = set_backdrop_opacity
    blur_opacity = backdrop_opacity

    def set_active_dialog(self, dialog):
        self._active_dialog = dialog

    def sync_geometry(self):
        """Aligns geometry with parent window or active desktop screen."""
        p = self.parentWidget()
        if p and p.width() > 0 and p.height() > 0:
            self.setGeometry(p.rect())
        else:
            screen = (
                (QApplication.screenAt(QCursor.pos()) if QApplication.instance() else None)
                or (QApplication.primaryScreen() if QApplication.instance() else None)
            )
            if screen:
                self.setGeometry(screen.geometry())

    def fade_in(self, duration: int = 200, callback: Optional[Callable] = None):
        """Smoothly fades in the backdrop overlay."""
        self.sync_geometry()
        if self._anim:
            self._anim.stop()
        if not self.isVisible():
            self._backdrop_opacity = 0.0
            self.show()

        self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._backdrop_opacity)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        if callback:
            self._anim.finished.connect(callback)
        self._anim.start()

    def fade_out(self, duration: int = 160, callback: Optional[Callable] = None):
        """Smoothly fades out the backdrop overlay and hides it."""
        if not self.isVisible() and self._backdrop_opacity <= 0.0:
            if callback:
                callback()
            return
        if self._anim:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._backdrop_opacity)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InCubic)

        def _on_finish():
            self.hide()
            self._backdrop_opacity = 0.0
            if callback:
                callback()

        self._anim.finished.connect(_on_finish)
        self._anim.start()

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        self.clicked.emit(pos)

        if not self._dismiss_on_click:
            event.accept()
            return

        # 1. Active dialog dismissal
        if hasattr(self, "_active_dialog") and self._active_dialog:
            try:
                dlg = self._active_dialog
                self._active_dialog = None
                if dlg and hasattr(dlg, "reject"):
                    dlg.reject()
                event.accept()
                return
            except Exception:
                pass

        # 2. Desktop flyouts and launcher dismissal
        desktop = self.window() or self.parentWidget()
        if desktop and hasattr(desktop, "_hide_flyouts_and_launcher"):
            desktop._hide_flyouts_and_launcher()
        elif desktop and hasattr(desktop, "_hide_flyouts"):
            desktop._hide_flyouts()
            if hasattr(desktop, "launcher") and desktop.launcher and desktop.launcher.isVisible():
                desktop.launcher.animate_close()
        event.accept()

    def paintEvent(self, event):
        if self._backdrop_opacity <= 0.001:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setOpacity(self._backdrop_opacity)

        desktop = self.window() or self.parentWidget()
        VitreBackdrop.paint_backdrop(
            painter=painter,
            rect=self.rect(),
            theme=self.theme,
            level=self.level,
            desktop=desktop,
            target_parent=self.parentWidget(),
        )
        painter.end()


__all__ = ["VitreBackdrop", "VitreBackdropOverlay"]
