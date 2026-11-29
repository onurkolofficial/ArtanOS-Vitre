"""
Vitre Desktop Environment - VitreSelectBox (Modern Theme-Reactive SelectBox / ComboBox)
Features:
  - Frosted translucent acrylic / glassmorphism popup container (dark/light theme aware)
  - Popup menu positioned precisely directly below or above the SelectBox
  - Wide, comfortable item spacing with modern rounded hover highlights
  - Active item checkmark (✓) and bold accent indicator
  - Custom pixel-crisp vector dropdown chevron with zero native drop-down box artifacts
  - Full theme reactivity: automatically updates on theme_changed event or manual update_theme()
"""

import sys
import re
from typing import Union, Optional, List, Dict, Any, Tuple
from PySide6.QtWidgets import (
    QComboBox, QListView, QStyledItemDelegate, QStyle, QApplication, QWidget, QFrame
)
from PySide6.QtCore import Qt, QPoint, QRect, QRectF, QSize, Signal
from PySide6.QtGui import QPainter, QColor, QFont, QFontMetrics, QPen, QBrush, QPixmap, QCursor, QIcon
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.font_helper import apply_unicode_font_families, ensure_unicode_font_support


EMOJI_TO_SVG_MAP = {
    "🎤": "mic",
    "🎙️": "mic",
    "🎙": "mic",
    "🔊": "volume_high",
    "🔈": "volume_low",
    "🔉": "volume_medium",
    "🔇": "volume_mute",
    "🎧": "headphones",
    "🖥️": "display",
    "🖥": "display",
    "💻": "display",
    "📺": "display",
    "⚙️": "settings",
    "⚙": "settings",
    "📁": "folder",
    "📂": "folder",
    "🔒": "lock",
    "🔓": "lock",
    "👤": "user",
    "👥": "user",
    "🌐": "globe",
    "🌙": "moon",
    "☀️": "sun",
    "🔋": "battery",
    "📶": "wifi",
    "📡": "wifi",
}

EMOJI_LEADING_PATTERN = re.compile(
    r"^[\s\u200b]*"
    r"([\U00010000-\U0010ffff]|\u2600-\u27bf|[\u2300-\u23ff]|[\u2b50-\u2b55]|[\ufe00-\ufe0f]|[\u200d])+"
    r"[\s\u200b]*",
    re.UNICODE
)


def _sanitize_item_args(args):
    """
    Sanitizes addItem / insertItem arguments to eliminate tofu box characters (emojis),
    extracting them into high-res vector SVG QIcons if no icon was explicitly supplied.
    """
    if not args:
        return args

    first = args[0]
    has_icon = isinstance(first, (QIcon, QPixmap))

    if has_icon:
        icon = first
        text = str(args[1]) if len(args) > 1 else ""
        userData = args[2] if len(args) > 2 else None

        # Clean any leading emoji from text
        match = EMOJI_LEADING_PATTERN.match(text)
        if match:
            text = text[match.end():]

        if len(args) > 2:
            return (icon, text, userData)
        return (icon, text)
    else:
        text = str(first)
        userData = args[1] if len(args) > 1 else None

        # Check if text starts with an emoji
        match = EMOJI_LEADING_PATTERN.match(text)
        found_icon_name = None
        if match:
            emoji_str = match.group(0).strip()
            for em, icon_name in EMOJI_TO_SVG_MAP.items():
                if em in emoji_str:
                    found_icon_name = icon_name
                    break
            text = text[match.end():]

        if found_icon_name:
            try:
                from src.vitre_ui.core.svgicons import SvgIconHelper
                icon = SvgIconHelper.icon(found_icon_name, "#38bdf8", 16)
                if len(args) > 1:
                    return (icon, text, userData)
                return (icon, text)
            except Exception:
                pass

        if len(args) > 1:
            return (text, userData)
        return (text,)


def _parse_rgba(s: str) -> QColor:
    if not isinstance(s, str):
        return QColor("#ffffff")
    s = s.strip()
    if s.startswith("rgba"):
        try:
            parts = s.replace("rgba(", "").replace(")", "").split(",")
            r = int(parts[0].strip())
            g = int(parts[1].strip())
            b = int(parts[2].strip())
            a_raw = float(parts[3].strip())
            a = int(a_raw * 255 if a_raw <= 1.0 else a_raw)
            return QColor(r, g, b, a)
        except Exception:
            return QColor("#ffffff")
    return QColor(s)


class VitreComboDelegate(QStyledItemDelegate):
    """
    Renders wide, modern dropdown options with comfortable padding,
    rounded hover highlights, crisp typography, and active item check indicators.
    """
    def __init__(self, combo, parent=None):
        super().__init__(parent)
        self.combo = combo

    def sizeHint(self, option, index):
        font = option.font
        font.setPointSize(10)
        apply_unicode_font_families(font)
        bold_font = QFont(font)
        bold_font.setBold(True)
        apply_unicode_font_families(bold_font)
        fm = QFontMetrics(bold_font)
        text = str(index.data(Qt.DisplayRole) or "")
        text_w = fm.horizontalAdvance(text)
        icon_w = 26 if index.data(Qt.DecorationRole) else 0
        min_item_w = 12 + icon_w + text_w + 36 + 16
        combo_w = self.combo.width() if self.combo else 260
        return QSize(max(min_item_w, combo_w, 260), 36)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        theme = getattr(self.combo, "theme", None)
        try:
            from src.vitre_settings.core.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(theme)
        except Exception:
            is_dark = (getattr(theme, "mode", "dark") == "dark") if theme else True
            tokens = {
                "is_light": not is_dark,
                "text_main": "#0f172a" if not is_dark else "#ffffff",
                "text_secondary": "#475569" if not is_dark else "#94a3b8",
                "text_muted": "#64748b",
                "accent": "#2563eb" if not is_dark else "#3b82f6",
            }

        is_light = tokens.get("is_light", False)
        is_selected = bool(option.state & QStyle.State_Selected)
        is_hover = bool(option.state & QStyle.State_MouseOver)
        is_current = (index.row() == self.combo.currentIndex())
        is_enabled = bool(option.state & QStyle.State_Enabled)

        rect = option.rect.adjusted(6, 2, -6, -2)

        # 1. Background highlight
        if is_selected or is_hover:
            if is_light:
                bg = QColor(59, 130, 246, 32)
                border = QColor(59, 130, 246, 90)
            else:
                bg = QColor(59, 130, 246, 50)
                border = QColor(59, 130, 246, 120)
            painter.setPen(QPen(border, 1))
            painter.setBrush(QBrush(bg))
            painter.drawRoundedRect(rect, 8, 8)
        elif is_current:
            if is_light:
                bg = QColor(0, 0, 0, 10)
            else:
                bg = QColor(255, 255, 255, 12)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(bg))
            painter.drawRoundedRect(rect, 8, 8)

        # 2. Icon (if provided)
        icon_w = 0
        icon = index.data(Qt.DecorationRole)
        if icon:
            icon_rect = QRect(rect.left() + 10, rect.top() + (rect.height() - 18) // 2, 18, 18)
            if isinstance(icon, QIcon) and not icon.isNull():
                icon.paint(painter, icon_rect, Qt.AlignCenter)
                icon_w = 26
            elif isinstance(icon, QPixmap) and not icon.isNull():
                painter.drawPixmap(icon_rect, icon)
                icon_w = 26
            elif hasattr(icon, "pixmap"):
                pm = icon.pixmap(18, 18)
                if not pm.isNull():
                    painter.drawPixmap(icon_rect, pm)
                    icon_w = 26

        # 3. Text
        text = str(index.data(Qt.DisplayRole) or "")
        if not is_enabled:
            text_color = QColor(tokens["text_muted"])
        elif is_current:
            text_color = _parse_rgba(tokens["accent"])
        elif is_selected or is_hover:
            text_color = _parse_rgba(tokens["text_main"])
        else:
            text_color = _parse_rgba(tokens["text_secondary"])

        painter.setPen(text_color)
        font = option.font
        font.setPointSize(10)
        if is_current:
            font.setBold(True)
        apply_unicode_font_families(font)
        painter.setFont(font)

        text_rect = rect.adjusted(12 + icon_w, 0, -32, 0)
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, text)

        # 4. Active Checkmark
        if is_current:
            check_color = _parse_rgba(tokens["accent"])
            check_rect = QRect(rect.right() - 24, rect.top() + (rect.height() - 16) // 2, 16, 16)
            painter.setPen(check_color)
            painter.drawText(check_rect, Qt.AlignCenter, "✓")

        painter.restore()


class VitreDropDownView(QListView):
    """
    Frosted translucent acrylic glass container view for the dropdown options.
    """
    def __init__(self, combo, parent=None):
        super().__init__(parent)
        self.combo = combo
        self.setObjectName("vitreDropDownView")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.NoFrame)
        self.setLineWidth(0)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setUniformItemSizes(True)
        self.setSpacing(1)

    def paintEvent(self, event):
        # Draw rounded frosted acrylic background card on viewport
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.Antialiasing, True)

        theme = getattr(self.combo, "theme", None)
        try:
            from src.vitre_settings.core.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(theme)
            is_light = tokens.get("is_light", False)
        except Exception:
            is_light = False

        bg_color = QColor(255, 255, 255, 245) if is_light else QColor(18, 22, 32, 242)
        border_color = QColor(0, 0, 0, 32) if is_light else QColor(255, 255, 255, 38)

        card_rect = self.viewport().rect().adjusted(1, 1, -1, -1)
        painter.setPen(QPen(border_color, 1.2))
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(card_rect, 12, 12)
        painter.end()

        # Paint items on top
        super().paintEvent(event)


class VitreSelectBox(QComboBox, VitreElementMixin):
    """
    Theme-reactive, frosted glassmorphic SelectBox / Dropdown.
    The popup menu opens cleanly directly below the SelectBox with wide options.
    Supports unique ID registration and querying via VitreSelectBox.getId("element_id").
    """
    def __init__(self, theme=None, parent=None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        if not self._id:
            self.setObjectName("vitreDropDown")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setMaxVisibleItems(12)

        # Ensure universal unicode font support across dropdown and popups
        f = self.font()
        ensure_unicode_font_support(f)
        self.setFont(f)

        # Setup modern QListView for popup
        self._list_view = VitreDropDownView(self, self)
        self._delegate = VitreComboDelegate(self, self._list_view)
        self._list_view.setItemDelegate(self._delegate)
        self.setView(self._list_view)

        # Pre-configure popup window container
        popup = self._list_view.window()
        if popup:
            popup.setAttribute(Qt.WA_TranslucentBackground, True)
            popup.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
            popup.setStyleSheet("QFrame { background: transparent; border: none; }")
            if isinstance(popup, QFrame):
                popup.setFrameShape(QFrame.NoFrame)
                popup.setLineWidth(0)
                popup.setContentsMargins(0, 0, 0, 0)

        self.update_theme(theme)

        # Auto subscribe to theme_changed event bus if available
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("theme_changed", self._on_bus_theme_changed)
        except Exception:
            pass

    def _on_bus_theme_changed(self, mode):
        self.update_theme(mode)

    def addItem(self, *args):
        sanitized = _sanitize_item_args(args)
        super().addItem(*sanitized)

    def insertItem(self, index: int, *args):
        sanitized = _sanitize_item_args(args)
        super().insertItem(index, *sanitized)

    def paintEvent(self, event):
        # Fully custom paintEvent: zero native box artifacts, crisp antialiased vector chevron
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        try:
            from src.vitre_settings.core.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            is_dark = (getattr(self.theme, "mode", "dark") == "dark") if self.theme else True
            tokens = {
                "is_light": not is_dark,
                "text_main": "#0f172a" if not is_dark else "#ffffff",
                "text_secondary": "#475569" if not is_dark else "#94a3b8",
                "input_bg": "rgba(0, 0, 0, 0.04)" if not is_dark else "rgba(255, 255, 255, 0.05)",
                "input_border": "rgba(0, 0, 0, 0.12)" if not is_dark else "rgba(255, 255, 255, 0.14)",
                "card_hover_bg": "rgba(0, 0, 0, 0.06)" if not is_dark else "rgba(255, 255, 255, 0.08)",
                "accent": "#2563eb" if not is_dark else "#3b82f6",
            }

        is_hover = self.underMouse()
        is_focus = self.hasFocus()

        # 1. Background & Border
        bg_str = tokens["card_hover_bg"] if is_hover else tokens["input_bg"]
        border_str = tokens["accent"] if (is_hover or is_focus) else tokens["input_border"]
        bg_color = _parse_rgba(bg_str)
        border_color = _parse_rgba(border_str)

        rect = self.rect().adjusted(1, 1, -1, -1)
        painter.setPen(QPen(border_color, 1))
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(rect, 8, 8)

        # 2. Selected Text & Icon
        text_color = _parse_rgba(tokens["text_main"])
        painter.setPen(text_color)
        font = self.font()
        font.setPointSize(10)
        font.setWeight(QFont.Weight.Medium)
        apply_unicode_font_families(font)
        painter.setFont(font)

        icon_w = 0
        cur_idx = self.currentIndex()
        if cur_idx >= 0:
            icon = self.itemIcon(cur_idx)
            if icon and not icon.isNull():
                icon_rect = QRect(12, (self.height() - 18) // 2, 18, 18)
                if isinstance(icon, QIcon):
                    icon.paint(painter, icon_rect, Qt.AlignCenter)
                    icon_w = 26
                elif isinstance(icon, QPixmap):
                    painter.drawPixmap(icon_rect, icon)
                    icon_w = 26
                elif hasattr(icon, "pixmap"):
                    pm = icon.pixmap(18, 18)
                    if not pm.isNull():
                        painter.drawPixmap(icon_rect, pm)
                        icon_w = 26

        text_rect = self.rect().adjusted(12 + icon_w, 0, -34, 0)
        cur_text = self.currentText()
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, cur_text)

        # 3. Crisp Vector Chevron Arrow
        arrow_str = tokens["accent"] if (is_hover or is_focus) else tokens["text_secondary"]
        arrow_color = _parse_rgba(arrow_str)
        painter.setPen(QPen(arrow_color, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))

        cx = self.width() - 18
        cy = self.height() // 2

        # Draw chevron down (v)
        painter.drawLine(cx - 4, cy - 2, cx, cy + 2)
        painter.drawLine(cx, cy + 2, cx + 4, cy - 2)

    def get_optimal_popup_width(self) -> int:
        """
        Calculates the exact pixel width needed so that the longest option item
        is fully visible without truncation or clipping (minimum width = combobox width and 260px).
        """
        font = self.font()
        font.setPointSize(10)
        apply_unicode_font_families(font)
        bold_font = QFont(font)
        bold_font.setBold(True)
        apply_unicode_font_families(bold_font)
        bold_fm = QFontMetrics(bold_font)

        max_content_w = 0
        has_scroll = self.count() > (self.maxVisibleItems() or 10)
        scroll_margin = 16 if has_scroll else 0

        for i in range(self.count()):
            text = self.itemText(i)
            text_w = bold_fm.horizontalAdvance(text)
            icon = self.itemIcon(i)
            icon_w = 26 if (icon and not icon.isNull()) else 0
            # 12 left pad + icon_w + text_w + 36 checkmark area + 16 card margins + scroll_margin
            item_w = 12 + icon_w + text_w + 36 + 16 + scroll_margin
            if item_w > max_content_w:
                max_content_w = item_w

        return max(self.width(), max_content_w, 260)

    def _calculate_popup_geometry(self, screen_geo: QRect) -> QRect:
        """
        Computes a popup rectangle that always fits inside ``screen_geo``.

        The list view is allowed to scroll when all options do not fit; the popup
        itself must never extend past the top or bottom screen edge, otherwise
        the clipped options become unreachable.
        """
        edge_margin = 10
        gap = 4
        row_height = 38
        frame_padding = 14

        global_top_left = self.mapToGlobal(QPoint(0, 0))
        global_bottom_left = self.mapToGlobal(QPoint(0, self.height() + gap))

        popup_w = self.get_optimal_popup_width()
        popup_w = max(1, min(popup_w, screen_geo.width() - edge_margin * 2))

        count = max(1, self.count())
        content_h = count * row_height + frame_padding
        max_h = max(1, screen_geo.height() - edge_margin * 2)
        desired_h = min(content_h, max_h)

        top_bound = screen_geo.top() + edge_margin
        bottom_bound = screen_geo.bottom() - edge_margin

        space_below = max(0, bottom_bound - global_bottom_left.y() + 1)
        space_above = max(0, global_top_left.y() - gap - top_bound)

        # Prefer opening downwards. If the popup does not fit there, open above
        # when that side has more room; otherwise use the larger available side.
        if space_below >= desired_h or space_below >= space_above:
            popup_h = max(1, min(desired_h, space_below))
            pos_y = global_bottom_left.y()
        else:
            popup_h = max(1, min(desired_h, space_above))
            pos_y = global_top_left.y() - gap - popup_h

        max_y = bottom_bound - popup_h + 1
        pos_y = max(top_bound, min(pos_y, max_y))

        max_x = screen_geo.right() - edge_margin - popup_w + 1
        pos_x = max(screen_geo.left() + edge_margin,
                    min(global_bottom_left.x(), max_x))

        return QRect(pos_x, pos_y, popup_w, popup_h)

    def showPopup(self):
        popup = self.view().window()
        if popup and not getattr(popup, "_vitre_configured", False):
            popup.setAttribute(Qt.WA_TranslucentBackground, True)
            popup.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
            popup.setStyleSheet("QFrame { background: transparent; border: none; }")
            if isinstance(popup, QFrame):
                popup.setFrameShape(QFrame.NoFrame)
                popup.setLineWidth(0)
                popup.setContentsMargins(0, 0, 0, 0)
            popup._vitre_configured = True

        super().showPopup()

        if not popup:
            return

        screen = self.screen() or QApplication.primaryScreen()
        screen_geo = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        rect = self._calculate_popup_geometry(screen_geo)
        popup.setGeometry(rect)
        self.view().setGeometry(0, 0, rect.width(), rect.height())

        # Keep the active option visible after the popup was resized to fit.
        current = self.view().currentIndex()
        if current.isValid():
            self.view().scrollTo(current)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        try:
            from src.vitre_settings.core.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            is_dark = (getattr(self.theme, "mode", "dark") == "dark") if self.theme else True
            tokens = {
                "is_light": not is_dark,
                "text_main": "#0f172a" if not is_dark else "#ffffff",
                "text_secondary": "#475569" if not is_dark else "#94a3b8",
                "input_bg": "rgba(0, 0, 0, 0.04)" if not is_dark else "rgba(255, 255, 255, 0.05)",
                "input_border": "rgba(0, 0, 0, 0.12)" if not is_dark else "rgba(255, 255, 255, 0.14)",
                "card_hover_bg": "rgba(0, 0, 0, 0.06)" if not is_dark else "rgba(255, 255, 255, 0.08)",
                "accent": "#2563eb" if not is_dark else "#3b82f6",
            }

        is_light = tokens.get("is_light", False)
        scroll_thumb = "rgba(0, 0, 0, 0.20)" if is_light else "rgba(255, 255, 255, 0.25)"

        self.setStyleSheet(f"""
            QComboBox#vitreDropDown {{
                background: transparent;
                border: none;
                padding: 6px 32px 6px 14px;
                color: {tokens['text_main']};
                font-size: 13px;
                font-weight: 500;
                min-height: 24px;
            }}
            QComboBox#vitreDropDown::drop-down {{
                border: none;
                background: transparent;
                width: 0px;
            }}
            QComboBox#vitreDropDown::down-arrow {{
                image: none;
                width: 0px;
                height: 0px;
            }}
            QListView#vitreDropDownView {{
                background: transparent;
                border: none;
                outline: none;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 6px;
                margin: 8px 3px 8px 0px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {scroll_thumb};
                min-height: 20px;
                border-radius: 3px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)
        self.update()


# Aliases for drop-in compatibility across the entire workspace
VitreDropDown = VitreSelectBox
VitreComboBox = VitreSelectBox

__all__ = [
    "VitreSelectBox",
    "VitreDropDown",
    "VitreComboBox",
    "VitreDropDownView",
    "VitreComboDelegate",
]
