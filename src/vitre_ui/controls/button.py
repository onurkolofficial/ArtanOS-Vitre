"""
Vitre Desktop Environment - VitreButton (Modern Frosted Glass Button)
Features:
  - Multiple visual variants: 'primary', 'secondary' (default frosted), 'ghost', 'danger', 'success'
  - Standard sizes: 'sm' (28px), 'md' (36px), 'lg' (44px), 'icon' (square)
  - Frosted translucent glassmorphism styling matching Windows 11 Acrylic / macOS materials
  - Built-in SVG vector icon support via SvgIconHelper
  - Corner badge / pill counter support
  - Loading spinner state with smooth animation
  - 100% drop-in subclass of QPushButton
"""

import math
from typing import Optional, Union
from PySide6.QtWidgets import QPushButton, QWidget, QApplication
from PySide6.QtCore import Qt, QRectF, QPointF, QSize, QTimer, Signal
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics, QIcon, QCursor
)

from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin


def _parse_rgba(val: Union[str, QColor], fallback: str = "rgba(255,255,255,0.1)") -> QColor:
    """Parses color using centralized Colors engine."""
    if not val:
        return Colors.to_qcolor(fallback)
    return Colors.to_qcolor(val)


class VitreButton(QPushButton, VitreElementMixin):
    """
    Native frosted glass button for Vitre OS applications.
    Supports unique ID registration and querying via VitreButton.getId("element_id").
    """

    def __init__(self, *args, variant: str = "secondary", size: str = "md", theme=None, id: Optional[str] = None, align: str = "center", **kwargs):
        if "id" in kwargs:
            id = kwargs.pop("id")
        # Support QPushButton signatures:
        # QPushButton(parent)
        # QPushButton(text, parent)
        # QPushButton(icon, text, parent)
        icon_arg = None
        text_arg = ""
        parent_arg = None

        if len(args) == 1:
            if isinstance(args[0], QWidget):
                parent_arg = args[0]
            elif isinstance(args[0], (str, bytes)):
                text_arg = str(args[0])
            elif isinstance(args[0], QIcon):
                icon_arg = args[0]
        elif len(args) == 2:
            if isinstance(args[0], QIcon):
                icon_arg = args[0]
                text_arg = str(args[1])
            elif isinstance(args[1], QWidget):
                text_arg = str(args[0])
                parent_arg = args[1]
        elif len(args) >= 3:
            icon_arg = args[0]
            text_arg = str(args[1])
            parent_arg = args[2]

        if "text" in kwargs:
            text_arg = str(kwargs.pop("text"))

        if "parent" in kwargs:
            parent_arg = kwargs.pop("parent")

        super().__init__(text_arg, parent_arg)
        self.init_element(id)
        self.theme = theme
        self._variant = variant.lower()
        self._size_variant = size.lower()
        if "align" in kwargs:
            align = kwargs.pop("align")
        h_pad = kwargs.pop("horizontal_padding", kwargs.pop("padding", None))
        self._align: str = str(align).lower()
        if h_pad is not None:
            self._horizontal_padding = float(h_pad)
        self._radius: Optional[float] = float(kwargs.pop("radius")) if "radius" in kwargs and kwargs.get("radius") is not None else None
        self._badge: Optional[str] = None
        self._is_loading: bool = False
        self._spinner_angle: float = 0.0
        self._spinner_timer: Optional[QTimer] = None

        if icon_arg:
            self.setIcon(icon_arg)

        icon_kw = kwargs.pop("icon", None)
        if icon_kw is None and "icon_name" in kwargs:
            icon_kw = kwargs.pop("icon_name")
        if icon_kw:
            if isinstance(icon_kw, str):
                self.set_icon_name(icon_kw)
            elif isinstance(icon_kw, QIcon):
                self.setIcon(icon_kw)
        self._hovered: bool = False
        self._pressed: bool = False
        self._icon_name: Optional[str] = None
        self._icon_size_val: int = 16

        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.toggled.connect(self._on_toggled_refresh)

        self._apply_geometry_metrics()
        self._refresh_style()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _on_toggled_refresh(self, *args):
        self._refresh_icon_color()
        self.update()

    def _refresh_icon_color(self):
        if self._icon_name:
            sz = getattr(self, "_icon_size_val", 16)
            color = self._get_text_color().name()
            try:
                icon = SvgIconHelper.icon(self._icon_name, color, sz)
                if icon:
                    self.setIcon(icon)
            except Exception:
                pass

    def apply_palette(self, palette: VitrePalette):
        """Applies theme colors to button and updates vector icons if present."""
        self._palette = palette
        self._refresh_icon_color()
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    # --- Properties ---

    @property
    def variant(self) -> str:
        return self._variant

    @variant.setter
    def variant(self, val: str):
        self._variant = str(val).lower()
        self._refresh_style()
        self._refresh_icon_color()
        self.update()

    @property
    def size_variant(self) -> str:
        return self._size_variant

    @size_variant.setter
    def size_variant(self, val: str):
        self._size_variant = str(val).lower()
        self._apply_geometry_metrics()
        self.update()

    def set_radius(self, val: Optional[float]):
        self._radius = float(val) if val is not None else None
        self.update()


    @property
    def align(self) -> str:
        return getattr(self, "_align", "center")

    @align.setter
    def align(self, val: str):
        self._align = str(val).lower()
        self.update()

    def set_align(self, val: str):
        self.align = val

    def set_icon_name(self, name: str, size: int = 16):
        """Sets icon from SvgIconHelper vector engine."""
        self._icon_name = name
        self._icon_size_val = size
        color = self._get_text_color().name()
        try:
            icon = SvgIconHelper.icon(name, color, size)
        except Exception:
            icon = None
        if icon:
            self.setIcon(icon)
            self.setIconSize(QSize(size, size))

    set_icon = set_icon_name

    def set_variant(self, val: str):
        self.variant = val

    def set_badge(self, text_or_num: Optional[Union[str, int]]):
        """Sets or clears a notification badge pill on the top right corner."""
        self._badge = str(text_or_num) if text_or_num is not None and str(text_or_num) != "" else None
        self.update()

    def set_loading(self, loading: bool):
        """Toggles loading spinner animation state."""
        if self._is_loading == loading:
            return
        self._is_loading = loading
        if loading:
            self.setEnabled(False)
            if not self._spinner_timer:
                self._spinner_timer = QTimer(self)
                self._spinner_timer.setInterval(25)
                self._spinner_timer.timeout.connect(self._on_spinner_tick)
            self._spinner_timer.start()
        else:
            self.setEnabled(True)
            if self._spinner_timer:
                self._spinner_timer.stop()
        self.update()

    def _on_spinner_tick(self):
        self._spinner_angle = (self._spinner_angle + 12) % 360
        self.update()

    # --- Geometry & Metrics ---

    def _apply_geometry_metrics(self):
        sz = self._size_variant
        if sz in ("expand", "fill", "none", "auto"):
            self.setMinimumHeight(30)
            f_size = 13
            font = self.font()
            font.setPointSize(f_size)
            font.setWeight(QFont.Weight.Medium)
            self.setFont(font)
            return
        elif sz == "sm":
            h = 28
            f_size = 11
        elif sz == "lg":
            h = 44
            f_size = 14
        elif sz == "icon":
            h = 34
            self.setFixedSize(h, h)
            return
        else:  # 'md' default
            h = 36
            f_size = 12

        self.setFixedHeight(h)
        font = self.font()
        font.setPointSize(f_size)
        font.setWeight(QFont.Weight.Medium)
        self.setFont(font)

    def sizeHint(self) -> QSize:
        if self._size_variant == "icon":
            h = self.height() if self.height() > 0 else 34
            return QSize(h, h)
        fm = QFontMetrics(self.font())
        tw = fm.horizontalAdvance(self.text()) if self.text() else 0
        has_icon = not self.icon().isNull()
        iw = self.iconSize().width() if has_icon else 0
        spacing = 8 if (has_icon and self.text()) else 0
        padding = 24 if self._size_variant in ("md", "expand", "fill", "none", "auto") else (18 if self._size_variant == "sm" else 30)
        h = self.height() if self.height() > 0 else 36
        return QSize(max(36, tw + iw + spacing + padding), h)

    def _is_dark(self) -> bool:
        pal = getattr(self, "_palette", VitreTheme.current())
        mode = getattr(pal, "mode", "dark")
        val = mode.value if hasattr(mode, "value") else str(mode)
        return val == "dark"

    def _get_accent(self) -> str:
        pal = getattr(self, "_palette", VitreTheme.current())
        return pal.accent

    def _get_text_color(self) -> QColor:
        pal = getattr(self, "_palette", VitreTheme.current())
        is_dark = self._is_dark()
        if self._variant in ("primary", "danger_solid"):
            return QColor("#ffffff")
        if self.isCheckable() and self.isChecked():
            return _parse_rgba(pal.accent, "#38bdf8")
        if self._variant == "accent":
            return _parse_rgba(pal.accent if not is_dark else pal.accent_hover, "#38bdf8")
        if self._variant == "danger":
            return QColor(pal.danger)
        if self._variant == "success":
            return QColor(pal.success)
        return QColor(pal.text_primary)

    def _refresh_style(self):
        # We handle paintEvent directly for buttery smooth frosted glass rendering
        self.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                outline: none;
            }
        """)

    # --- Event Handlers ---

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (event.Type.EnabledChange, event.Type.FontChange):
            self.update()

    # --- Frosted Glass Rendering ---

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        if self._radius is not None:
            radius = float(self._radius)
        else:
            radius = min(8.0, h / 2.0) if self._size_variant != "icon" else h / 2.0

        palette = getattr(self, "_palette", VitreTheme.current())
        is_dark = palette.is_dark
        accent = self._get_accent()
        is_enabled = self.isEnabled()
        is_checked = (self.isCheckable() and self.isChecked()) or (self.property("active") is True)
        accent_q = Colors.to_qcolor(accent)

        # 1. Background Fill and Border Color Resolution
        var = self._variant
        if not is_enabled:
            bg_color = QColor(255, 255, 255, 8) if is_dark else QColor(0, 0, 0, 8)
            border_color = QColor(255, 255, 255, 12) if is_dark else QColor(0, 0, 0, 12)
        elif var == "primary":
            if self._pressed:
                bg_color = accent_q.darker(120)
            elif self._hovered:
                bg_color = accent_q.lighter(115)
            else:
                bg_color = accent_q
            border_color = QColor(255, 255, 255, 45)
        elif is_checked:
            if self._pressed:
                bg_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 75 if is_dark else 60)
            elif self._hovered:
                bg_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 60 if is_dark else 45)
            else:
                bg_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 45 if is_dark else 35)
            border_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 120 if is_dark else 90)
        elif var == "accent":
            if self._pressed:
                bg_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 55 if is_dark else 45)
                border_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 95 if is_dark else 75)
            elif self._hovered:
                bg_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 40 if is_dark else 30)
                border_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 75 if is_dark else 55)
            else:
                bg_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 26 if is_dark else 18)
                border_color = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 50 if is_dark else 38)
        elif var == "ghost":
            if self._pressed:
                bg_color = QColor(255, 255, 255, 40) if is_dark else QColor(0, 0, 0, 35)
                border_color = QColor(255, 255, 255, 50) if is_dark else QColor(0, 0, 0, 35)
            elif self._hovered:
                bg_color = QColor(255, 255, 255, 35) if is_dark else QColor(0, 0, 0, 30)
                border_color = QColor(255, 255, 255, 45) if is_dark else QColor(0, 0, 0, 30)
            else:
                bg_color = QColor(0, 0, 0, 0)
                border_color = QColor(0, 0, 0, 0)
        elif var == "danger_solid":
            dang_color = palette.danger
            dang_q = Colors.to_qcolor(dang_color)
            if self._pressed:
                bg_color = dang_q.darker(118)
            elif self._hovered:
                bg_color = dang_q.lighter(112)
            else:
                bg_color = dang_q
            border_color = QColor(255, 255, 255, 50) if is_dark else QColor(0, 0, 0, 25)
        elif var == "danger":
            dang_color = palette.danger
            if self._pressed:
                bg_color = Colors.to_qcolor(dang_color, 0.28 if not is_dark else 0.25)
            elif self._hovered:
                bg_color = Colors.to_qcolor(dang_color, 0.20 if not is_dark else 0.18)
            else:
                bg_color = Colors.to_qcolor(dang_color, 0.14 if not is_dark else 0.10)
            border_color = Colors.to_qcolor(dang_color, 0.38 if self._hovered else (0.28 if not is_dark else 0.20))
        elif var == "success":
            succ_color = palette.success
            if self._pressed:
                bg_color = Colors.to_qcolor(succ_color, 0.25)
            elif self._hovered:
                bg_color = Colors.to_qcolor(succ_color, 0.18)
            else:
                bg_color = Colors.to_qcolor(succ_color, 0.10)
            border_color = Colors.to_qcolor(succ_color, 0.35 if self._hovered else 0.20)
        else:  # "secondary" frosted glass (default)
            if self._pressed:
                bg_color = QColor(255, 255, 255, 38) if is_dark else QColor(0, 0, 0, 32)
                border_color = QColor(255, 255, 255, 55) if is_dark else QColor(0, 0, 0, 40)
            elif self._hovered:
                bg_color = QColor(255, 255, 255, 28) if is_dark else QColor(0, 0, 0, 20)
                border_color = QColor(255, 255, 255, 45) if is_dark else QColor(0, 0, 0, 30)
            else:
                bg_color = QColor(255, 255, 255, 16) if is_dark else QColor(0, 0, 0, 10)
                border_color = QColor(255, 255, 255, 24) if is_dark else QColor(0, 0, 0, 18)

        # 2. Draw Rounded Glass Pill Background
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.fillPath(path, QBrush(bg_color))

        # Focus ring or normal border
        if self.hasFocus() and is_enabled:
            focus_pen = QPen(_parse_rgba(accent, "#3b82f6"), 1.8)
            painter.setPen(focus_pen)
            painter.drawPath(path)
        elif border_color.alpha() > 0:
            painter.setPen(QPen(border_color, 1.0))
            painter.drawPath(path)

        # 3. Draw Loading Spinner if active
        if self._is_loading:
            spin_size = min(18.0, h - 12.0)
            cx = w / 2.0
            cy = h / 2.0
            spin_rect = QRectF(cx - spin_size / 2.0, cy - spin_size / 2.0, spin_size, spin_size)

            painter.save()
            painter.translate(cx, cy)
            painter.rotate(self._spinner_angle)
            pen = QPen(self._get_text_color(), 2.2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawArc(QRectF(-spin_size / 2.0, -spin_size / 2.0, spin_size, spin_size), 0, int(270 * 16))
            painter.restore()
            return

        # 4. Draw Icon and Text
        painter.save()
        painter.setClipRect(rect)

        text = self.text()
        icon = self.icon()
        icon_size = self.iconSize() if not self.iconSize().isEmpty() else QSize(16, 16)

        text_color = self._get_text_color()
        if not is_enabled:
            text_color = QColor(255, 255, 255, 65) if is_dark else QColor(0, 0, 0, 65)

        painter.setFont(self.font())
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(text) if text else 0
        text_h = fm.height()

        has_icon = not icon.isNull()
        has_text = bool(text)
        spacing = 8 if (has_icon and has_text) else 0

        icon_w = icon_size.width() if has_icon else 0
        pad = max(4.0, float(getattr(self, "_horizontal_padding", 6)))
        avail_content_w = max(0.0, w - 2.0 * pad)

        content_w = icon_w + spacing + (text_w if has_text else 0)
        if content_w <= avail_content_w:
            btn_align = getattr(self, "_align", None) or self.property("align") or self.property("text_align") or "center"
            if isinstance(btn_align, str):
                btn_align = btn_align.lower()

            if btn_align in ("left", "start"):
                start_x = pad
            elif btn_align in ("right", "end"):
                start_x = max(pad, w - content_w - pad)
            else:
                start_x = (w - content_w) / 2.0
        else:
            start_x = pad

        if has_icon:
            icon_y = (h - icon_size.height()) / 2.0
            icon_rect = QRectF(start_x, icon_y, icon_size.width(), icon_size.height())
            mode = QIcon.Mode.Normal if is_enabled else QIcon.Mode.Disabled
            icon.paint(painter, icon_rect.toRect(), Qt.AlignmentFlag.AlignCenter, mode)
            start_x += icon_size.width() + spacing

        if has_text:
            avail_text_w = max(0.0, w - start_x - pad)
            if text_w > avail_text_w:
                display_text = fm.elidedText(text, Qt.TextElideMode.ElideRight, int(avail_text_w))
            else:
                display_text = text

            text_y = (h - text_h) / 2.0
            text_rect = QRectF(start_x, text_y, avail_text_w + 2, text_h)
            painter.setPen(text_color)
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, display_text)

        painter.restore()

        # 5. Draw Notification Badge if present
        if self._badge:
            badge_font = QFont(self.font().family(), 9, QFont.Weight.Bold)
            painter.setFont(badge_font)
            bfm = QFontMetrics(badge_font)
            bw = max(18.0, float(bfm.horizontalAdvance(self._badge) + 8))
            bh = 16.0
            bx = w - bw - 2.0
            by = 2.0

            badge_path = QPainterPath()
            badge_path.addRoundedRect(QRectF(bx, by, bw, bh), bh / 2.0, bh / 2.0)
            painter.fillPath(badge_path, QBrush(_parse_rgba(accent, "#3b82f6")))
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRectF(bx, by, bw, bh), Qt.AlignmentFlag.AlignCenter, self._badge)


__all__ = ["VitreButton"]
