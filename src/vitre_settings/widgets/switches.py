"""
Vitre Settings - Native Switch & Segmented Button Controls
Theme-reactive modern switch and segmented button group.
"""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton
from PySide6.QtCore import Qt, Signal, Property, QPropertyAnimation, QEasingCurve, QRectF
from PySide6.QtGui import QPainter, QColor, QBrush, QPen
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text


class ToggleSwitch(QWidget):
    """
    Modern animated toggle switch with smooth sliding thumb and hover feedback.
    """
    toggled = Signal(bool)

    def __init__(self, checked: bool = False, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._checked = checked
        self._thumb_position = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"thumb_position", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)

        self.setFixedSize(44, 24)
        self.setCursor(Qt.PointingHandCursor)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.update()

    @Property(float)
    def thumb_position(self) -> float:
        return self._thumb_position

    @thumb_position.setter
    def thumb_position(self, pos: float):
        self._thumb_position = pos
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, animate: bool = True):
        if self._checked == checked:
            return
        self._checked = checked
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self._thumb_position)
            self._anim.setEndValue(1.0 if checked else 0.0)
            self._anim.start()
        else:
            self._thumb_position = 1.0 if checked else 0.0
            self.update()
        self.toggled.emit(self._checked)

    def toggle(self):
        self.setChecked(not self._checked)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            try:
                event.accept()
            except Exception:
                pass
            self.toggle()
        else:
            try:
                from shiboken6 import isValid
                if isValid(self):
                    super().mousePressEvent(event)
            except Exception:
                pass

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # Track background
        w = self.width()
        h = self.height()
        radius = h / 2.0

        if self._checked:
            track_color = QColor(tokens["accent"])
            border_color = QColor(tokens["accent_light"])
        else:
            if is_light:
                track_color = QColor(0, 0, 0, 25)
                border_color = QColor(0, 0, 0, 45)
            else:
                track_color = QColor(255, 255, 255, 38)
                border_color = QColor(255, 255, 255, 25)

        painter.setPen(QPen(border_color, 1))
        painter.setBrush(QBrush(track_color))
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), radius, radius)

        # Thumb
        thumb_radius = (h - 6) / 2.0
        thumb_d = thumb_radius * 2.0
        min_x = 3.0
        max_x = w - 3.0 - thumb_d
        thumb_x = min_x + (max_x - min_x) * self._thumb_position
        thumb_y = 3.0

        # Thumb shadow / glow
        if self._checked:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(0, 0, 0, 40))
            painter.drawEllipse(QRectF(thumb_x, thumb_y + 1, thumb_d, thumb_d))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(thumb_x, thumb_y, thumb_d, thumb_d))


class SegmentedButtonGroup(QWidget):
    """
    Segmented multi-option button group (e.g. Tam Genişlik / İçerik, 1 / 2 / 3, Sol / Orta / Sağ).
    """
    selection_changed = Signal(str)

    def __init__(self, options: list, default_value: str = "", parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._options = options  # List of tuples: [(id, label), ...]
        self._current_id = default_value or (options[0][0] if options else "")
        self._buttons = {}

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(3, 3, 3, 3)
        self._layout.setSpacing(4)

        for opt_id, label in self._options:
            btn = QPushButton(format_btn_text(label))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("selected", opt_id == self._current_id)
            btn.clicked.connect(lambda checked=False, i=opt_id: self.set_selected(i))
            self._buttons[opt_id] = btn
            self._layout.addWidget(btn)

        self.update_theme(theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(0, 0, 0, 0.25)"
        border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        fg = tokens["text_secondary"]
        hover_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"
        hover_fg = tokens["text_main"]

        self.setStyleSheet(f"""
            QWidget {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 500;
                color: {fg};
                min-height: 20px;
            }}
            QPushButton:hover {{
                color: {hover_fg};
                background: {hover_bg};
            }}
            QPushButton[selected="true"] {{
                background: {tokens['accent']};
                color: #ffffff;
                font-weight: 600;
            }}
            QPushButton:disabled {{
                opacity: 0.4;
                color: {tokens['text_muted']};
            }}
        """)

    def selected_id(self) -> str:
        return self._current_id

    def set_selected(self, opt_id: str):
        if opt_id not in self._buttons:
            return
        self._current_id = opt_id
        for i, btn in self._buttons.items():
            btn.setProperty("selected", i == opt_id)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.selection_changed.emit(self._current_id)

    def set_option_label(self, opt_id: str, new_label: str):
        """Updates display text of an option button in-place without rebuilding."""
        if opt_id in self._buttons:
            self._buttons[opt_id].setText(format_btn_text(new_label))
