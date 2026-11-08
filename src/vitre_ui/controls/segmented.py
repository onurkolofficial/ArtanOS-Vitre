"""
Vitre Desktop Environment - VitreSegmentedControl (Frosted Segmented Pill Switcher)
Features:
  - Horizontal pill-style segmented control container
  - Exclusive segment selection with instant visual feedback
  - Built on VitreButton with theme-aware active accent glow
  - Signals: current_changed(str), index_changed(int)
"""

from typing import Optional, List, Tuple, Dict, Any
from PySide6.QtWidgets import QFrame, QWidget, QButtonGroup, QSizePolicy
from PySide6.QtCore import Qt, Signal, QRectF, QSize
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QFontMetrics

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import VitreRow
from src.vitre_ui.controls.button import VitreButton


class VitreSegmentedControl(QFrame, VitreElementMixin):
    """
    Frosted acrylic segmented control for switching views, modes, or filters.
    Supports unique ID registration and querying via VitreSegmentedControl.getId("element_id").
    """

    current_changed = Signal(str)    # Emits key of newly active segment
    index_changed = Signal(int)      # Emits index of newly active segment

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        segments: Optional[List[Tuple[str, str]]] = None,
        default_key: Optional[str] = None,
        theme=None,
        radius: float = 8.0,
        font_size: int = 10,
        item_padding: int = 16,
        min_item_width: int = 80,
        equal_widths: bool = True,
        height: int = 36,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        if not self._id:
            self.setObjectName("vitreSegmentedControl")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._radius = float(radius)
        self._font_size = int(font_size)
        self._item_padding = int(item_padding)
        self._min_item_width = int(min_item_width)
        self._equal_widths = bool(equal_widths)
        self._control_height = int(height) if height is not None else 36
        if self._control_height > 0:
            self.setFixedHeight(self._control_height)

        self._keys: List[str] = []
        self._buttons: Dict[str, VitreButton] = {}
        self._current_key: str = ""

        # Symmetrical 4px padding ensures buttons nest cleanly without overflowing
        self._layout = VitreRow(self)
        self._layout.setContentsMargins(4, 4, 4, 4)
        self._layout.setSpacing(4)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        if segments:
            for item in segments:
                if len(item) == 2:
                    self.add_segment(item[0], item[1])
                elif len(item) >= 3:
                    self.add_segment(item[0], item[1], item[2])

        if default_key and default_key in self._buttons:
            self.set_current(default_key)
        elif self._keys:
            self.set_current(self._keys[0])

    def sizeHint(self) -> QSize:
        h = self._control_height if self._control_height > 0 else 36
        if self._equal_widths:
            w = max(180, len(self._keys) * (self._min_item_width or 90) + 8)
        else:
            w = sum(btn.sizeHint().width() for btn in self._buttons.values()) + (len(self._keys) * 4) + 8
        return QSize(w, h)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()


    def add_item(self, key: str, text: str, icon: Optional[str] = None):
        """Convenience alias for add_segment."""
        return self.add_segment(key, text, icon_name=icon)

    def add_segment(self, key: str, text: str, icon_name: Optional[str] = None) -> VitreButton:
        """Adds a new segment option to the control."""
        if key in self._buttons:
            return self._buttons[key]

        btn = VitreButton(text, self, variant="ghost", size="sm")
        btn.setCheckable(True)
        btn.setChecked(False)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.set_radius(max(3.0, self._radius - 3.0))

        if self._control_height > 0:
            btn_h = max(24, self._control_height - 8)
            btn.setFixedHeight(btn_h)

        font = btn.font()
        font.setPointSize(self._font_size)
        font.setWeight(QFont.Weight.DemiBold)
        btn.setFont(font)

        btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        btn.setToolTip(text)

        if self._min_item_width > 0:
            if not self._equal_widths:
                fm = QFontMetrics(font)
                tw = fm.horizontalAdvance(text) if text else 0
                btn_w = max(self._min_item_width, tw + (self._item_padding * 2))
                btn.setMinimumWidth(btn_w)
            else:
                btn.setMinimumWidth(self._min_item_width)
        else:
            btn.setMinimumWidth(0)

        if icon_name:
            btn.set_icon_name(icon_name)

        btn.clicked.connect(lambda: self._on_button_clicked(key))

        self._keys.append(key)
        self._buttons[key] = btn
        self._layout.addWidget(btn, 1 if self._equal_widths else 0)

        if len(self._keys) == 1 and not self._current_key:
            self.set_current(key)

        return btn

    def _on_button_clicked(self, key: str):
        if key != self._current_key:
            self.set_current(key)

    def set_current(self, key: str):
        """Activates the segment matching key and notifies subscribers."""
        if key not in self._buttons:
            return

        self._current_key = key
        for k, btn in self._buttons.items():
            is_active = (k == key)
            btn.blockSignals(True)
            btn.setChecked(is_active)
            btn.variant = "secondary" if is_active else "ghost"
            btn.blockSignals(False)

        idx = self._keys.index(key) if key in self._keys else -1
        self.current_changed.emit(key)
        if idx >= 0:
            self.index_changed.emit(idx)

    def current(self) -> str:
        """Returns the currently active segment key."""
        return self._current_key

    def current_key(self) -> str:
        """Returns the currently active segment key."""
        return self._current_key

    set_current_key = set_current

    def set_segment_text(self, key: str, text: str):
        """Updates the display text and tooltip of a segment."""
        if key in self._buttons:
            self._buttons[key].setText(text)
            self._buttons[key].setToolTip(text)

    def set_option_label(self, key: str, text: str):
        """Compatibility alias for set_segment_text."""
        self.set_segment_text(key, text)

    def current_id(self) -> str:
        """Alias for current()."""
        return self.current()

    def set_selected(self, key: str):
        """Alias for set_current(key)."""
        self.set_current(key)

    def current_index(self) -> int:
        """Returns index of the currently active segment."""
        return self._keys.index(self._current_key) if self._current_key in self._keys else -1

    def set_current_index(self, index: int):
        """Activates segment by integer index."""
        if 0 <= index < len(self._keys):
            self.set_current(self._keys[index])

    def clear(self):
        """Removes all segments."""
        for btn in self._buttons.values():
            self._layout.removeWidget(btn)
            btn.deleteLater()
        self._keys.clear()
        self._buttons.clear()
        self._current_key = ""

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        radius = float(self._radius)

        pal = getattr(self, "_palette", VitreTheme.current())
        is_dark = (pal.mode.value == "dark")

        # Container frosted glass background
        bg_color = Colors.to_qcolor(pal.border_muted)
        border_color = Colors.to_qcolor(pal.border)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.fillPath(path, QBrush(bg_color))
        painter.setPen(QPen(border_color, 1.0))
        painter.drawPath(path)


__all__ = ["VitreSegmentedControl"]
