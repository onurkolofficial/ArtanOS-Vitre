# -*- coding: utf-8 -*-
"""
Vitre UI - Desktop & Application Theme Transition Animations
Provides hardware-accelerated circular reveal ripples, luminous wavefront pulses,
and crossfade overlays for seamless dark/light theme switching.
Ultra-fast GPU-clear compositing (zero polygon math) and Wayland-safe fallback.
"""

import math
from typing import Optional, Callable
from PySide6.QtCore import (
    Qt, QRect, QRectF, QPoint, QPointF, Property,
    QPropertyAnimation, QEasingCurve, QTimer
)
from PySide6.QtGui import (
    QPainter, QPixmap, QGuiApplication, QCursor, QColor, QPen, QBrush
)
from PySide6.QtWidgets import QWidget, QApplication


class ThemeTransitionOverlay(QWidget):
    """
    Topmost theme transition overlay with expanding circular reveal ripple.
    Mounts as an in-process child widget over Desktop / Window when parent is provided,
    guaranteeing zero Wayland surface churn, zero focus interruption, and instant 60 FPS transitions.
    """
    def __init__(
        self,
        parent: Optional[QWidget] = None,
        old_pixmap: Optional[QPixmap] = None,
        center_global: Optional[QPoint] = None,
        parent_rect: Optional[QRect] = None,
        is_fullscreen: bool = True,
        screen_geo: Optional[QRect] = None,
        target_is_light: bool = True
    ):
        # Backwards compatibility check
        if isinstance(parent, QPixmap) and old_pixmap is None:
            self._pixmap = parent
            actual_parent = None
        else:
            self._pixmap = old_pixmap
            actual_parent = parent

        super().__init__(actual_parent)
        self.setObjectName("vitre-theme-overlay")
        self.setWindowTitle("vitre-theme-overlay")

        self._target_is_light = target_is_light
        self._parent_widget = actual_parent

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        if self._parent_widget is not None:
            # In-process child widget: stays inside parent's surface without compositor overhead
            self.setWindowFlags(Qt.WindowType.Widget)
            geo = self._parent_widget.rect()
            self.setGeometry(geo)
            if center_global is not None:
                self._center = self._parent_widget.mapFromGlobal(center_global)
            else:
                self._center = geo.center()
        else:
            # Standalone fallback window when no parent exists
            flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.ToolTip | Qt.WindowType.WindowStaysOnTopHint
            if hasattr(Qt.WindowType, "BypassWindowManagerHint"):
                flags |= Qt.WindowType.BypassWindowManagerHint
            self.setWindowFlags(flags)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

            cursor_pos = center_global or QCursor.pos()
            screen = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
            geo = screen_geo or parent_rect or (screen.geometry() if screen else QRect(0, 0, 1920, 1080))
            self.setGeometry(geo)
            if center_global is not None:
                self._center = center_global - geo.topLeft()
            else:
                self._center = QPoint(geo.width() // 2, geo.height() // 2)

        corners = [
            QPoint(0, 0),
            QPoint(geo.width(), 0),
            QPoint(0, geo.height()),
            QPoint(geo.width(), geo.height()),
        ]
        self._max_radius = max(math.hypot(self._center.x() - c.x(), self._center.y() - c.y()) for c in corners) * 1.05
        self._radius = 0.0

        self._raised_overlay = False
        if self._parent_widget is not None and hasattr(self._parent_widget, "push_shell_overlay"):
            try:
                from src.vitre_shell.services.external_windows import OVERLAY_PEEK
                self._parent_widget.push_shell_overlay("theme_transition", OVERLAY_PEEK)
                self._raised_overlay = True
            except Exception:
                self._raised_overlay = False

        self.show()
        self.raise_()

    def get_radius(self) -> float:
        return self._radius

    def set_radius(self, r: float):
        self._radius = float(r)
        self.update()

    radius = Property(float, get_radius, set_radius)

    def _cleanup_overlay(self):
        if getattr(self, "_raised_overlay", False):
            self._raised_overlay = False
            if self._parent_widget and hasattr(self._parent_widget, "release_shell_overlay"):
                try:
                    self._parent_widget.release_shell_overlay("theme_transition")
                except Exception:
                    pass

    def hideEvent(self, event):
        self._cleanup_overlay()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._cleanup_overlay()
        super().closeEvent(event)

    def play(self, duration: int = 320, on_finished: Optional[Callable[[], None]] = None):
        """Animates the circular reveal from 0 to max radius and smoothly disposes."""
        anim = QPropertyAnimation(self, b"radius", self)
        anim.setDuration(duration)
        anim.setStartValue(0.0)
        anim.setEndValue(self._max_radius)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _on_done():
            self._cleanup_overlay()
            if on_finished and callable(on_finished):
                try:
                    on_finished()
                except Exception:
                    pass
            self.hide()
            self.deleteLater()

        anim.finished.connect(_on_done)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self._anim = anim

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        has_pixmap = (self._pixmap is not None and not self._pixmap.isNull())

        if has_pixmap:
            # 1. Render snapshot of old desktop theme (1:1 blit, zero resampling overhead)
            painter.drawPixmap(0, 0, self._pixmap)

            # 2. Punch an expanding transparent hole via GPU CompositionMode_Clear
            if self._radius > 0:
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                painter.setBrush(Qt.BrushStyle.SolidPattern)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QPointF(self._center), self._radius, self._radius)

                # 3. Draw luminous wavefront ring along the boundary
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
                progress = min(1.0, self._radius / max(1.0, self._max_radius))
                alpha = int(240 * (1.0 - progress))
                if alpha > 0:
                    accent_col = QColor(56, 189, 248, alpha)
                    painter.setPen(QPen(accent_col, 3.0))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(QPointF(self._center), self._radius, self._radius)
        else:
            # Fallback for Wayland root window restriction:
            # Render a sleek expanding luminous ripple wavefront across the display
            if self._radius > 0:
                progress = min(1.0, self._radius / max(1.0, self._max_radius))
                ring_alpha = int(220 * (1.0 - progress))
                disc_alpha = int(60 * (1.0 - progress))
                if ring_alpha > 0:
                    accent_col = QColor(56, 189, 248, ring_alpha)
                    painter.setPen(QPen(accent_col, 3.5))
                    fill_tone = 255 if self._target_is_light else 15
                    painter.setBrush(QBrush(QColor(fill_tone, fill_tone, fill_tone, disc_alpha)))
                    painter.drawEllipse(QPointF(self._center), self._radius, self._radius)

        painter.end()


class RippleWaveOverlay(QWidget):
    """
    Expanding radiant pulse wave from trigger point across the display.
    Wayland-safe, zero snapshot needed.
    """
    def __init__(
        self,
        parent: Optional[QWidget] = None,
        center_global: Optional[QPoint] = None,
        target_is_light: bool = True
    ):
        super().__init__(parent)
        self.setObjectName("vitre-theme-overlay")
        self.setWindowTitle("vitre-theme-overlay")

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._parent_widget = parent
        self._target_is_light = target_is_light

        if parent is not None:
            self.setWindowFlags(Qt.WindowType.Widget)
            geo = parent.rect()
            self.setGeometry(geo)
            self._center = parent.mapFromGlobal(center_global) if center_global else geo.center()
        else:
            flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.ToolTip | Qt.WindowType.WindowStaysOnTopHint
            if hasattr(Qt.WindowType, "BypassWindowManagerHint"):
                flags |= Qt.WindowType.BypassWindowManagerHint
            self.setWindowFlags(flags)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            cursor_pos = center_global or QCursor.pos()
            screen = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
            geo = screen.geometry() if screen else QRect(0, 0, 1920, 1080)
            self.setGeometry(geo)
            self._center = (cursor_pos - geo.topLeft())

        corners = [QPoint(0, 0), QPoint(geo.width(), 0), QPoint(0, geo.height()), QPoint(geo.width(), geo.height())]
        self._max_radius = max(math.hypot(self._center.x() - c.x(), self._center.y() - c.y()) for c in corners) * 1.05
        self._radius = 0.0

        self.show()
        self.raise_()

    def get_radius(self) -> float:
        return self._radius

    def set_radius(self, r: float):
        self._radius = float(r)
        self.update()

    radius = Property(float, get_radius, set_radius)

    def play(self, duration: int = 350):
        anim = QPropertyAnimation(self, b"radius", self)
        anim.setDuration(duration)
        anim.setStartValue(0.0)
        anim.setEndValue(self._max_radius)
        anim.setEasingCurve(QEasingCurve.Type.OutQuad)

        def _on_done():
            self.hide()
            self.deleteLater()

        anim.finished.connect(_on_done)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self._anim = anim

    def paintEvent(self, event):
        if self._radius <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        progress = min(1.0, self._radius / max(1.0, self._max_radius))
        ring_alpha = int(220 * (1.0 - progress))
        disc_alpha = int(70 * (1.0 - progress))
        if ring_alpha > 0:
            accent_col = QColor(56, 189, 248, ring_alpha)
            painter.setPen(QPen(accent_col, 4.0))
            fill_tone = 255 if self._target_is_light else 12
            painter.setBrush(QBrush(QColor(fill_tone, fill_tone, fill_tone, disc_alpha)))
            painter.drawEllipse(QPointF(self._center), self._radius, self._radius)
        painter.end()


class CrossfadeOverlay(QWidget):
    """
    Smooth crossfade opacity overlay between old snapshot and active UI.
    """
    def __init__(
        self,
        parent: Optional[QWidget] = None,
        old_pixmap: Optional[QPixmap] = None,
        screen_geo: Optional[QRect] = None
    ):
        super().__init__(parent)
        self.setObjectName("vitre-theme-overlay")
        self.setWindowTitle("vitre-theme-overlay")

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        if parent is not None:
            self.setWindowFlags(Qt.WindowType.Widget)
            self.setGeometry(parent.rect())
        else:
            flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.ToolTip | Qt.WindowType.WindowStaysOnTopHint
            if hasattr(Qt.WindowType, "BypassWindowManagerHint"):
                flags |= Qt.WindowType.BypassWindowManagerHint
            self.setWindowFlags(flags)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            screen = QGuiApplication.primaryScreen()
            geo = screen_geo or (screen.geometry() if screen else QRect(0, 0, 1920, 1080))
            self.setGeometry(geo)

        self._pixmap = old_pixmap
        self._opacity = 1.0

        self.show()
        self.raise_()

    def get_opacity(self) -> float:
        return self._opacity

    def set_opacity(self, op: float):
        self._opacity = max(0.0, min(1.0, float(op)))
        self.update()

    opacity = Property(float, get_opacity, set_opacity)

    def play(self, duration: int = 300):
        anim = QPropertyAnimation(self, b"opacity", self)
        anim.setDuration(duration)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        def _on_done():
            self.hide()
            self.deleteLater()

        anim.finished.connect(_on_done)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self._anim = anim

    def paintEvent(self, event):
        if self._opacity <= 0.0 or not self._pixmap or self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setOpacity(self._opacity)
        painter.drawPixmap(self.rect(), self._pixmap)
        painter.end()


def start_theme_transition(
    trigger_pos: Optional[QPoint] = None,
    source_widget: Optional[QWidget] = None,
    target_is_light: bool = True,
    duration: int = 320,
    style: str = "circular"
) -> Optional[QWidget]:
    """
    Mounts an in-process theme transition overlay (preferring Desktop / Window parent)
    and executes the smooth circular reveal ripple without compositor interruptions.
    """
    try:
        cursor_pos = trigger_pos or QCursor.pos()

        # 1. Resolve host parent widget: prefer source_widget, then Desktop in topLevelWidgets, then activeWindow
        parent_widget = source_widget
        if parent_widget is None:
            app = QApplication.instance()
            if app:
                for w in app.topLevelWidgets():
                    if w.isVisible() and ("Desktop" in w.__class__.__name__ or "Shell" in w.__class__.__name__):
                        parent_widget = w
                        break
                if parent_widget is None:
                    active = app.activeWindow()
                    if active and active.isVisible():
                        parent_widget = active

        # 2. Capture snapshot of parent widget before theme mutation
        pix = None
        if parent_widget is not None and parent_widget.isVisible():
            try:
                pix = parent_widget.grab()
            except Exception:
                pix = None

        if pix is None or pix.isNull():
            screen = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
            if screen:
                try:
                    pix = screen.grabWindow(0)
                except Exception:
                    pix = None

        if style == "ripple" or (pix is None and style == "circular_fallback_ripple"):
            overlay = RippleWaveOverlay(
                parent=parent_widget,
                center_global=cursor_pos,
                target_is_light=target_is_light
            )
            overlay.play(duration=duration)
            return overlay

        if style == "crossfade" and pix and not pix.isNull():
            overlay = CrossfadeOverlay(
                parent=parent_widget,
                old_pixmap=pix
            )
            overlay.play(duration=duration)
            return overlay

        # Default: Circular Reveal with Snapshot (or radiant wavefront fallback)
        overlay = ThemeTransitionOverlay(
            parent=parent_widget,
            old_pixmap=pix,
            center_global=cursor_pos,
            target_is_light=target_is_light
        )
        overlay.play(duration=duration)
        return overlay
    except Exception:
        return None


__all__ = [
    "ThemeTransitionOverlay",
    "RippleWaveOverlay",
    "CrossfadeOverlay",
    "start_theme_transition",
]
