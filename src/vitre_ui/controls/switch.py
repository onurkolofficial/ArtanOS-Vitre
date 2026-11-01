"""
Vitre Desktop Environment - VitreSwitch (Modern Animated Frosted Toggle Switch)
Features:
  - Pill-shaped frosted glass track with smooth animated sliding thumb
  - Smooth QPropertyAnimation on toggle
  - Label text support with clickable hit testing
  - Full theme reactivity (accent fill when active, frosted when inactive)
  - 100% compatible drop-in subclass of QAbstractButton
"""

from typing import Optional, Union
from PySide6.QtWidgets import QAbstractButton, QWidget
from PySide6.QtCore import (
    Qt, QRectF, QPointF, QSize, Property, QPropertyAnimation, QEasingCurve, Signal
)
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics, QCursor
)

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin


def _parse_rgba(val: Union[str, QColor], fallback: str = "rgba(255,255,255,0.1)") -> QColor:
    """Parses color using centralized Colors engine."""
    if not val:
        return Colors.to_qcolor(fallback)
    return Colors.to_qcolor(val)


class VitreSwitch(QAbstractButton, VitreElementMixin):
    """
    Modern iOS/Windows 11-style animated toggle switch.
    Supports unique ID registration and querying via VitreSwitch.getId("element_id").
    """

    def __init__(
        self,
        text_or_parent: Union[str, QWidget] = "",
        checked: bool = False,
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        if isinstance(text_or_parent, QWidget):
            parent = text_or_parent
            text = ""
        else:
            text = str(text_or_parent) if text_or_parent is not None else ""
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.setText(text)
        self.theme = theme
        self.setCheckable(True)

        self._track_w = 42.0
        self._track_h = 24.0
        self._thumb_size = 18.0
        self._padding = 3.0

        # Thumb position property for smooth animation
        self._thumb_pos = (self._track_w - self._thumb_size - self._padding) if checked else self._padding
        self.setChecked(checked)

        self._animation = QPropertyAnimation(self, b"thumb_position", self)
        self._animation.setDuration(160)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.toggled.connect(self._on_toggled)

        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        font = self.font()
        font.setPointSize(12)
        self.setFont(font)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def update_theme(self, theme=None):
        if theme is not None and hasattr(theme, "palette"):
            self.apply_palette(theme.palette)
        else:
            self.apply_palette(VitreTheme.current())

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    # --- Property Animation ---

    def get_thumb_pos(self) -> float:
        return self._thumb_pos

    def set_thumb_pos(self, val: float):
        self._thumb_pos = float(val)
        self.update()

    thumb_position = Property(float, get_thumb_pos, set_thumb_pos)

    def _on_toggled(self, checked: bool):
        start = self._thumb_pos
        end = (self._track_w - self._thumb_size - self._padding) if checked else self._padding
        self._animation.stop()
        self._animation.setStartValue(start)
        self._animation.setEndValue(end)
        self._animation.start()

    def setChecked(self, checked: bool, animate: bool = True):
        super().setChecked(checked)
        target = (self._track_w - self._thumb_size - self._padding) if checked else self._padding
        if not animate and hasattr(self, "_animation"):
            self._animation.stop()
        self._thumb_pos = target
        self.update()

    def _is_dark(self) -> bool:
        pal = getattr(self, "_palette", VitreTheme.current())
        return pal.mode.value == "dark"

    def _get_accent(self) -> str:
        pal = getattr(self, "_palette", VitreTheme.current())
        return pal.accent

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        w = int(self._track_w + (10 + text_w if self.text() else 0))
        h = max(26, fm.height() + 4)
        return QSize(w, h)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        h = float(self.height())
        is_dark = self._is_dark()
        accent = self._get_accent()
        is_enabled = self.isEnabled()
        checked = self.isChecked()

        palette = getattr(self, "_palette", None) or VitreTheme.current()

        # 1. Track Geometry
        track_y = (h - self._track_h) / 2.0
        track_rect = QRectF(1.0, track_y, self._track_w, self._track_h)
        track_radius = self._track_h / 2.0

        accent_q = _parse_rgba(accent, "#3b82f6")

        # 2. Colors
        if not is_enabled:
            track_bg = QColor(255, 255, 255, 12) if is_dark else QColor(0, 0, 0, 12)
            track_border = QColor(255, 255, 255, 18) if is_dark else QColor(0, 0, 0, 18)
            thumb_color = QColor(255, 255, 255, 80) if is_dark else QColor(0, 0, 0, 80)
            text_color = Colors.to_qcolor(palette.text_muted)
        elif checked:
            track_bg = accent_q
            track_border = Colors.to_qcolor(palette.border_bright)
            thumb_color = QColor("#ffffff")
            text_color = Colors.to_qcolor(palette.text_primary)
        else:
            track_bg = QColor(255, 255, 255, 22) if is_dark else QColor(0, 0, 0, 18)
            track_border = Colors.to_qcolor(palette.border)
            thumb_color = QColor("#ffffff")
            text_color = Colors.to_qcolor(palette.text_primary)

        # 3. Draw Track
        track_path = QPainterPath()
        track_path.addRoundedRect(track_rect, track_radius, track_radius)
        painter.fillPath(track_path, QBrush(track_bg))

        # Focus ring or track border
        if self.hasFocus() and is_enabled:
            painter.setPen(QPen(accent_q, 1.8))
            painter.drawPath(track_path)
        else:
            painter.setPen(QPen(track_border, 1.0))
            painter.drawPath(track_path)

        # 4. Draw Thumb Circle with subtle drop shadow
        thumb_y = track_y + (self._track_h - self._thumb_size) / 2.0
        thumb_x = track_rect.x() + self._thumb_pos
        thumb_rect = QRectF(thumb_x, thumb_y, self._thumb_size, self._thumb_size)

        # Shadow
        shadow_rect = QRectF(thumb_x, thumb_y + 1.0, self._thumb_size, self._thumb_size)
        painter.setBrush(QBrush(QColor(0, 0, 0, 45)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(shadow_rect)

        # Thumb
        painter.setBrush(QBrush(thumb_color))
        painter.drawEllipse(thumb_rect)

        # 5. Draw Label Text
        if self.text():
            painter.setFont(self.font())
            painter.setPen(text_color)
            fm = QFontMetrics(self.font())
            text_x = self._track_w + 10.0
            text_y = (h - fm.height()) / 2.0
            text_rect = QRectF(text_x, text_y, float(self.width()) - text_x, float(fm.height()))
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())


# Aliases
VitreToggle = VitreSwitch

__all__ = ["VitreSwitch", "VitreToggle"]
