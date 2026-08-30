"""
LinOS Settings - Interactive Visual Keyboard Diagram Widget
Renders keyboard layouts (Türkçe Q, Türkçe F, English US, German) and animates keys in real-time.
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from src.linos_settings.theme_helper import get_theme_tokens


KEYBOARDS = {
    "tr-q": [
        ["\"", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "*", "-", "Sil"],
        ["Sekme", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "Ğ", "Ü", ","],
        ["Büyük", "A", "S", "D", "F", "G", "H", "J", "K", "L", "Ş", "İ", "Giriş"],
        ["Shift", "<", "Z", "X", "C", "V", "B", "N", "M", "Ö", "Ç", ".", "Shift"],
        ["Ctrl", "Super", "Alt", "Boşluk", "AltGr", "FN", "Ctrl"]
    ],
    "tr-f": [
        ["+", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "/", "-", "Sil"],
        ["Sekme", "F", "G", "Ğ", "I", "O", "D", "R", "N", "H", "P", "Q", "W", ","],
        ["Büyük", "U", "İ", "E", "A", "Ü", "T", "K", "M", "L", "Y", "Ş", "Giriş"],
        ["Shift", "<", "J", "Ö", "V", "C", "Ç", "Z", "S", "B", "X", ".", "Shift"],
        ["Ctrl", "Super", "Alt", "Boşluk", "AltGr", "FN", "Ctrl"]
    ],
    "en-us": [
        ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace"],
        ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "\\"],
        ["Caps", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "Enter"],
        ["Shift", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "Shift"],
        ["Ctrl", "Super", "Alt", "Space", "Alt", "Win", "Ctrl"]
    ],
    "de-de": [
        ["^", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "ß", "´", "Rück"],
        ["Tab", "Q", "W", "E", "R", "T", "Z", "U", "I", "O", "P", "Ü", "+", "#"],
        ["Fest", "A", "S", "D", "F", "G", "H", "J", "K", "L", "Ö", "Ä", "Eingabe"],
        ["Shift", "<", "Y", "X", "C", "V", "B", "N", "M", ",", ".", "-", "Shift"],
        ["Strg", "Super", "Alt", "Leertaste", "AltGr", "Win", "Strg"]
    ]
}


class VisualKeyboardWidget(QWidget):
    """
    Renders keyboard layouts and dynamically flashes keys when typed.
    """
    def __init__(self, layout_id: str = "tr-q", parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.layout_id = layout_id
        self._highlighted_keys = set()
        self.setFixedHeight(170)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.update()

    def set_layout(self, layout_id: str):
        self.layout_id = layout_id if layout_id in KEYBOARDS else "tr-q"
        self.update()

    def highlight_char(self, char: str):
        c = char.upper()
        self._highlighted_keys.add(c)
        self.update()
        QTimer.singleShot(180, lambda: self._remove_highlight(c))

    def _remove_highlight(self, char: str):
        self._highlighted_keys.discard(char)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        w = float(self.width())
        h = float(self.height())
        rows = KEYBOARDS.get(self.layout_id, KEYBOARDS["tr-q"])

        # Container box
        bg_container = QColor(241, 245, 249, 255) if is_light else QColor(15, 23, 42, 160)
        border_container = QColor(0, 0, 0, 30) if is_light else QColor(255, 255, 255, 20)
        painter.setPen(QPen(border_container, 1))
        painter.setBrush(bg_container)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        row_count = len(rows)
        pad_x = 8.0
        pad_y = 8.0
        row_spacing = 4.0
        key_spacing = 4.0

        avail_h = h - pad_y * 2.0 - (row_count - 1) * row_spacing
        key_h = avail_h / float(row_count)

        font = QFont(self.font().family(), 9, QFont.DemiBold)
        painter.setFont(font)

        for r_idx, row in enumerate(rows):
            y = pad_y + r_idx * (key_h + row_spacing)

            weights = []
            for key in row:
                if key in ("Sil", "Backspace", "Rück", "Büyük", "Caps", "Fest"):
                    weights.append(1.6)
                elif key in ("Sekme", "Tab"):
                    weights.append(1.4)
                elif key in ("Giriş", "Enter", "Eingabe"):
                    weights.append(1.8)
                elif key in ("Shift",):
                    weights.append(2.1)
                elif key in ("Boşluk", "Space", "Leertaste"):
                    weights.append(5.0)
                elif key in ("Ctrl", "Super", "Alt", "AltGr", "FN", "Win", "Strg"):
                    weights.append(1.2)
                else:
                    weights.append(1.0)

            total_weight = sum(weights)
            avail_w = w - pad_x * 2.0 - (len(row) - 1) * key_spacing
            unit_w = avail_w / total_weight

            curr_x = pad_x
            for k_idx, key in enumerate(row):
                kw = weights[k_idx] * unit_w
                key_rect = QRectF(curr_x, y, kw, key_h)

                is_lit = (key.upper() in self._highlighted_keys)

                if is_lit:
                    painter.setPen(QPen(QColor("#ffffff"), 1.5))
                    painter.setBrush(QColor(tokens["accent"]))
                else:
                    if is_light:
                        painter.setPen(QPen(QColor(0, 0, 0, 30), 1))
                        painter.setBrush(QColor(255, 255, 255, 230))
                    else:
                        painter.setPen(QPen(QColor(255, 255, 255, 25), 1))
                        painter.setBrush(QColor(30, 41, 59, 210))

                painter.drawRoundedRect(key_rect, 4, 4)

                if is_lit:
                    painter.setPen(QColor("#ffffff"))
                else:
                    painter.setPen(QColor(15, 23, 42) if is_light else QColor("#f8fafc"))

                painter.drawText(key_rect, Qt.AlignCenter, key)

                curr_x += kw + key_spacing
