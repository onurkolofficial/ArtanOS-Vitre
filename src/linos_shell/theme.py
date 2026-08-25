"""
LinOS Desktop Environment - Native Qt6 Theme
Reads the shared LinOS configuration and exposes colors / stylesheet
for the PySide6 shell. The same config.json drives both the web shell
and this native shell so theming stays consistent.
"""

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QPalette, QFont
from PySide6.QtCore import Qt


class Theme:
    def __init__(self, config):
        self.config = config
        t = config.get("theme", {})
        self.mode = t.get("mode", "dark")
        self.accent = t.get("accentColor", "#3b82f6")
        self.accent_start = t.get("accentGradientStart", self.accent)
        self.accent_end = t.get("accentGradientEnd", self.accent)
        self.bg = t.get("backgroundColor", "#000000")
        self.surface = t.get("surfaceColor", "rgba(18,18,18,0.72)")
        self.border = t.get("surfaceBorder", "rgba(255,255,255,0.12)")
        self.text = t.get("textColor", "#ffffff")
        self.text_secondary = t.get("textSecondary", "#a1a1aa")
        self.font_family = t.get("fontFamily", "Inter, Ubuntu, sans-serif")
        self.radius = int(t.get("borderRadius", 6))
        self.blur = bool(t.get("blurEnabled", True))

    # ---- helpers ----
    def translucent(self, hex_color: str, alpha: float) -> str:
        c = QColor(hex_color)
        return f"rgba({c.red()},{c.green()},{c.blue()},{alpha})"

    def icon_color(self) -> str:
        return self.text if self.mode == "dark" else "#111111"

    # ---- global stylesheet ----
    def stylesheet(self) -> str:
        return f"""
        QWidget {{
            color: {self.text};
            font-family: {self.font_family};
            font-size: 13px;
        }}
        QPushButton {{
            background: transparent;
            border: none;
            color: {self.text};
            padding: 4px 8px;
            border-radius: {self.radius}px;
        }}
        QPushButton:hover {{
            background: {self.translucent(self.text, 0.10)};
        }}
        QPushButton:pressed {{
            background: {self.translucent(self.accent, 0.30)};
        }}
        QLineEdit {{
            background: {self.translucent(self.text, 0.08)};
            border: 1px solid {self.border};
            border-radius: {self.radius}px;
            padding: 8px 12px;
            color: {self.text};
        }}
        QLineEdit:focus {{
            border: 1px solid {self.accent};
        }}
        """

    def apply(self, app: QApplication) -> None:
        app.setStyleSheet(self.stylesheet())
        palette = QPalette()
        base = QColor(self.bg)
        if self.mode == "light":
            palette.setColor(QPalette.Window, base)
            palette.setColor(QPalette.WindowText, QColor("#111111"))
            palette.setColor(QPalette.Base, QColor(self.surface))
            palette.setColor(QPalette.Text, QColor("#111111"))
            palette.setColor(QPalette.Button, base)
            palette.setColor(QPalette.ButtonText, QColor("#111111"))
        else:
            palette.setColor(QPalette.Window, base)
            palette.setColor(QPalette.WindowText, QColor(self.text))
            palette.setColor(QPalette.Base, QColor(self.surface))
            palette.setColor(QPalette.Text, QColor(self.text))
            palette.setColor(QPalette.Button, base)
            palette.setColor(QPalette.ButtonText, QColor(self.text))
        palette.setColor(QPalette.Highlight, QColor(self.accent))
        palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        app.setPalette(palette)
        font = QFont()
        font.setFamily(self.font_family.split(",")[0].strip())
        font.setPointSize(10)
        app.setFont(font)
