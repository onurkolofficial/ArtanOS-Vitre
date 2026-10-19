"""
Artan Linux QArtan Linux* Kit — Animation Engine
Provides fluid, physics-inspired easing curves and animation helpers for menus,
flyouts, launcher, backdrop blur, notifications, and modal popups.
"""

import os
from typing import Optional, Any, Callable, Dict, List, Tuple

from PySide6.QtCore import (
    QObject, QPropertyAnimation, QParallelAnimationGroup, QEasingCurve,
    QPoint, Property, Signal, Qt,
)
from PySide6.QtWidgets import QWidget, QGraphicsOpacityEffect


_low_end_mode_cache = None


def low_end_mode() -> bool:
    """True ise opacity efektinden kaçın (VM yazılım-render'da pahalı).

    vitre-session VM'de QT_QUICK_BACKEND=software / LIBGL_ALWAYS_SOFTWARE=1 /
    WLR_RENDERER=pixman verir; QGraphicsOpacityEffect + opacity animasyonu
    yazılım-render'da tüm alt ağacı her karede offscreen'dan geçirir.
    Bare-metal'de False döner, görünüm/davranış birebir aynı kalır.
    VITRE_ANIMATIONS=full|minimal ile elle geçersiz kılınabilir.
    """
    global _low_end_mode_cache
    if _low_end_mode_cache is not None:
        return _low_end_mode_cache
    override = (os.environ.get("VITRE_ANIMATIONS", "") or "").strip().lower()
    if override in ("full", "1", "rich"):
        _low_end_mode_cache = False
    elif override in ("minimal", "0", "low", "off"):
        _low_end_mode_cache = True
    else:
        _low_end_mode_cache = (
            (os.environ.get("QT_QUICK_BACKEND", "") or "").strip().lower() == "software"
            or (os.environ.get("LIBGL_ALWAYS_SOFTWARE", "") or "").strip() == "1"
            or (os.environ.get("WLR_RENDERER", "") or "").strip().lower() == "pixman"
        )
    return _low_end_mode_cache


class WidgetAnimator(QObject):
    """Manages smooth fade and slide animations for flyouts, popups, and widgets."""

    animation_finished = Signal()

    def __init__(self, widget: QWidget):
        super().__init__(widget)
        self.widget = widget
        self._group = None
        self._opacity_anim = None
        self._pos_anim = None
        self._is_closing = False
        self._is_opening = False

        # Attach or retrieve QGraphicsOpacityEffect — düşük-seviye modda
        # efekt takma (tek başına takılı olması bile offscreen maliyeti).
        self._low_end = low_end_mode()
        self.opacity_effect = None
        self._ensure_opacity_effect()

    def _ensure_opacity_effect(self) -> Optional[QGraphicsOpacityEffect]:
        """Safely verifies or attaches a valid QGraphicsOpacityEffect on self.widget."""
        if self._low_end:
            return None
        try:
            eff = self.widget.graphicsEffect()
            if isinstance(eff, QGraphicsOpacityEffect):
                try:
                    _ = eff.opacity()
                    self.opacity_effect = eff
                    return eff
                except (RuntimeError, AttributeError):
                    pass
            eff = QGraphicsOpacityEffect(self.widget)
            self.widget.setGraphicsEffect(eff)
            eff.setOpacity(1.0)
            self.opacity_effect = eff
            return eff
        except Exception:
            self.opacity_effect = None
            return None

    @property
    def is_animating(self) -> bool:
        return self._group is not None and self._group.state() == QParallelAnimationGroup.State.Running

    @property
    def is_closing(self) -> bool:
        return self._is_closing

    @property
    def is_opening(self) -> bool:
        return self._is_opening

    def stop(self):
        if self._group is not None:
            try:
                self._group.stop()
            except Exception:
                pass
            self._group = None
        self._is_closing = False
        self._is_opening = False

    def animate_show(
        self,
        start_pos: QPoint,
        end_pos: QPoint,
        duration: int = 200,
        start_opacity: float = 0.0,
        end_opacity: float = 1.0,
        easing: QEasingCurve.Type = QEasingCurve.Type.OutCubic,
        callback=None,
    ):
        """Smoothly slides from start_pos to end_pos while fading in."""
        self.stop()
        self._is_opening = True
        self._is_closing = False

        self.widget.move(start_pos)
        eff = self._ensure_opacity_effect()
        if eff is not None:
            try:
                eff.setOpacity(start_opacity)
            except Exception:
                pass
        self.widget.show()
        self.widget.raise_()

        self._group = QParallelAnimationGroup(self)

        # 1. Opacity Animation (düşük-seviye modda atlanır — kaydırma korunur)
        if eff is not None:
            try:
                self._opacity_anim = QPropertyAnimation(eff, b"opacity", self._group)
                self._opacity_anim.setDuration(duration)
                self._opacity_anim.setStartValue(start_opacity)
                self._opacity_anim.setEndValue(end_opacity)
                self._opacity_anim.setEasingCurve(easing)
                self._group.addAnimation(self._opacity_anim)
            except Exception:
                self._opacity_anim = None
        else:
            self._opacity_anim = None

        # 2. Position Animation
        if start_pos != end_pos:
            self._pos_anim = QPropertyAnimation(self.widget, b"pos", self._group)
            self._pos_anim.setDuration(duration)
            self._pos_anim.setStartValue(start_pos)
            self._pos_anim.setEndValue(end_pos)
            self._pos_anim.setEasingCurve(easing)
            self._group.addAnimation(self._pos_anim)

        def _on_finished():
            self._is_opening = False
            cur_eff = self._ensure_opacity_effect()
            if cur_eff is not None:
                try:
                    cur_eff.setOpacity(end_opacity)
                except Exception:
                    pass
            self.widget.move(end_pos)
            self.widget.update()
            if callback:
                callback()
            self.animation_finished.emit()

        self._group.finished.connect(_on_finished)
        self._group.start()

    def animate_hide(
        self,
        end_pos: QPoint = None,
        duration: int = 160,
        end_opacity: float = 0.0,
        easing: QEasingCurve.Type = QEasingCurve.Type.InCubic,
        callback=None,
    ):
        """Smoothly fades out and slides towards end_pos, then hides the widget."""
        if not self.widget.isVisible():
            if callback:
                callback()
            return

        eff = self._ensure_opacity_effect()
        current_opacity = 1.0
        if eff is not None:
            try:
                current_opacity = float(eff.opacity())
            except Exception:
                current_opacity = 1.0
        current_pos = self.widget.pos()
        if end_pos is None:
            end_pos = current_pos

        self.stop()
        self._is_closing = True
        self._is_opening = False

        self._group = QParallelAnimationGroup(self)

        # 1. Opacity Animation (düşük-seviye modda atlanır)
        if eff is not None:
            try:
                self._opacity_anim = QPropertyAnimation(eff, b"opacity", self._group)
                self._opacity_anim.setDuration(duration)
                self._opacity_anim.setStartValue(current_opacity)
                self._opacity_anim.setEndValue(end_opacity)
                self._opacity_anim.setEasingCurve(easing)
                self._group.addAnimation(self._opacity_anim)
            except Exception:
                self._opacity_anim = None
        else:
            self._opacity_anim = None

        # 2. Position Animation
        if current_pos != end_pos:
            self._pos_anim = QPropertyAnimation(self.widget, b"pos", self._group)
            self._pos_anim.setDuration(duration)
            self._pos_anim.setStartValue(current_pos)
            self._pos_anim.setEndValue(end_pos)
            self._pos_anim.setEasingCurve(easing)
            self._group.addAnimation(self._pos_anim)

        def _on_finished():
            self._is_closing = False
            self.widget.hide()
            cur_eff = self._ensure_opacity_effect()
            if cur_eff is not None:
                try:
                    cur_eff.setOpacity(1.0)
                except Exception:
                    pass
            if callback:
                callback()
            self.animation_finished.emit()

        self._group.finished.connect(_on_finished)
        self._group.start()
