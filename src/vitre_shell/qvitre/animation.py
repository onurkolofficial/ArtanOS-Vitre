"""
Artan Linux QArtan Linux* Kit — Animation Engine
Provides fluid, physics-inspired easing curves and animation helpers for menus,
flyouts, launcher, backdrop blur, notifications, and modal popups.
"""

from PySide6.QtCore import (
    QObject, QPropertyAnimation, QParallelAnimationGroup, QEasingCurve,
    QPoint, Property, Signal, Qt,
)
from PySide6.QtWidgets import QWidget, QGraphicsOpacityEffect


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

        # Attach or retrieve QGraphicsOpacityEffect
        self.opacity_effect = widget.graphicsEffect()
        if not isinstance(self.opacity_effect, QGraphicsOpacityEffect):
            self.opacity_effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(1.0)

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
            self._group.stop()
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
        self.opacity_effect.setOpacity(start_opacity)
        self.widget.show()
        self.widget.raise_()

        self._group = QParallelAnimationGroup(self)

        # 1. Opacity Animation
        self._opacity_anim = QPropertyAnimation(self.opacity_effect, b"opacity", self._group)
        self._opacity_anim.setDuration(duration)
        self._opacity_anim.setStartValue(start_opacity)
        self._opacity_anim.setEndValue(end_opacity)
        self._opacity_anim.setEasingCurve(easing)
        self._group.addAnimation(self._opacity_anim)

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
            self.opacity_effect.setOpacity(end_opacity)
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

        current_opacity = self.opacity_effect.opacity()
        current_pos = self.widget.pos()
        if end_pos is None:
            end_pos = current_pos

        self.stop()
        self._is_closing = True
        self._is_opening = False

        self._group = QParallelAnimationGroup(self)

        # 1. Opacity Animation
        self._opacity_anim = QPropertyAnimation(self.opacity_effect, b"opacity", self._group)
        self._opacity_anim.setDuration(duration)
        self._opacity_anim.setStartValue(current_opacity)
        self._opacity_anim.setEndValue(end_opacity)
        self._opacity_anim.setEasingCurve(easing)
        self._group.addAnimation(self._opacity_anim)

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
            self.opacity_effect.setOpacity(1.0)
            if callback:
                callback()
            self.animation_finished.emit()

        self._group.finished.connect(_on_finished)
        self._group.start()
