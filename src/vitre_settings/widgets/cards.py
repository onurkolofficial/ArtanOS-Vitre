"""
Vitre Settings - Cards, Rows, Status Badges and Navigation Components
Theme-reactive modern frosted glass styling consistent with Artan Linux design system.
"""

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QWidget, QPushButton, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QPixmap
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text


class SettingCard(QFrame):
    """
    Rounded frosted glassmorphism card container for grouping related settings.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.setObjectName("settingCard")
        self.theme = theme
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(14, 14, 14, 14)
        self._layout.setSpacing(10)
        self._separators = []
        self.update_theme(theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.setStyleSheet(f"""
            QFrame#settingCard {{
                background: {tokens['card_bg']};
                border: 1px solid {tokens['card_border']};
                border-radius: 10px;
            }}
            QFrame#settingCard > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        for sep in self._separators:
            try:
                sep.setStyleSheet(f"background: {tokens['separator']}; max-height: 1px; margin: 4px 0px; border: none;")
            except Exception:
                pass

        # Update children if they have update_theme
        for child in self.findChildren(QWidget):
            if child is not self and hasattr(child, "update_theme") and callable(child.update_theme):
                try:
                    child.update_theme(self.theme)
                except Exception:
                    pass

    @property
    def widget_count(self) -> int:
        return self._layout.count()

    def add_widget(self, widget: QWidget):
        self._layout.addWidget(widget)

    def add_separator(self):
        tokens = get_theme_tokens(self.theme)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"background: {tokens['separator']}; max-height: 1px; margin: 4px 0px; border: none;")
        self._separators.append(line)
        self._layout.addWidget(line)
        return line


class SettingRow(QWidget):
    """
    Interactive row with title, description, and an action control on the right.
    Entire row is clickable.
    """
    clicked = Signal()

    def __init__(self, title: str, description: str = "", control: QWidget = None, parent=None, theme=None, widget: QWidget = None):
        super().__init__(parent)
        self._control = control if control is not None else widget
        self.theme = theme
        self.raw_title = title
        self.raw_desc = description
        self.setCursor(Qt.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(12)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        self.title_lbl = QLabel(title)
        text_layout.addWidget(self.title_lbl)

        if description:
            self.desc_lbl = QLabel(description)
            self.desc_lbl.setWordWrap(True)
            text_layout.addWidget(self.desc_lbl)
        else:
            self.desc_lbl = None

        layout.addLayout(text_layout, 1)

        if self._control:
            layout.addWidget(self._control, 0, Qt.AlignRight | Qt.AlignVCenter)

        self.update_theme(theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        if self.desc_lbl:
            self.desc_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        if self._control and hasattr(self._control, "update_theme") and callable(self._control.update_theme):
            try:
                self._control.update_theme(self.theme)
            except Exception:
                pass

    def retranslate_ui(self, title: str, description: str = ""):
        """Updates row title and description in-place without rebuilding layout."""
        self.raw_title = title
        self.raw_desc = description
        self.title_lbl.setText(title)
        if self.desc_lbl:
            self.desc_lbl.setText(description)

    def set_description(self, description: str):
        """Sets or updates the subtitle/description text."""
        self.raw_desc = description
        if not self.desc_lbl:
            tokens = get_theme_tokens(self.theme)
            self.desc_lbl = QLabel(description)
            self.desc_lbl.setWordWrap(True)
            self.desc_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            text_layout = self.layout().itemAt(0).layout()
            if text_layout:
                text_layout.addWidget(self.desc_lbl)
        else:
            self.desc_lbl.setText(description)

    def set_title(self, title: str):
        """Sets or updates the main title text."""
        self.raw_title = title
        self.title_lbl.setText(title)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            try:
                event.accept()
            except Exception:
                pass

            ctrl = getattr(self, "_control", None)
            if ctrl is not None and hasattr(ctrl, "toggle") and hasattr(ctrl, "isChecked"):
                try:
                    if ctrl.isEnabled():
                        ctrl.toggle()
                except Exception:
                    pass

                # If toggling deleted this widget (e.g. view reload), exit immediately
                try:
                    from shiboken6 import isValid
                    if not isValid(self):
                        return
                except Exception:
                    return

                try:
                    self.clicked.emit()
                except Exception:
                    pass
                return

            try:
                self.clicked.emit()
            except Exception:
                pass

        try:
            from shiboken6 import isValid
            if isValid(self):
                super().mousePressEvent(event)
        except Exception:
            pass


class StatusBadge(QLabel):
    """
    Color-coded status badge pill.
    """
    def __init__(self, text: str, variant: str = "success", parent=None, theme=None):
        super().__init__(text, parent)
        self.variant = variant
        self.theme = theme
        self.setAlignment(Qt.AlignCenter)
        self.update_theme(theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        if self.variant == "success":
            bg = tokens["success_bg"]
            fg = tokens["success"]
            bdr = tokens["success_border"]
        elif self.variant == "warning":
            bg = tokens["warning_bg"]
            fg = tokens["warning"]
            bdr = tokens["warning_border"]
        elif self.variant == "danger":
            bg = tokens["danger_bg"]
            fg = tokens["danger"]
            bdr = tokens["danger_border"]
        elif self.variant == "info":
            bg = "rgba(59, 130, 246, 0.14)" if is_light else "rgba(255, 255, 255, 0.12)"
            fg = "#2563eb" if is_light else "#ffffff"
            bdr = "rgba(59, 130, 246, 0.30)" if is_light else "rgba(255, 255, 255, 0.25)"
        else:
            bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.08)"
            fg = tokens["text_muted"]
            bdr = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.15)"

        self.setStyleSheet(f"""
            QLabel {{
                background: {bg};
                color: {fg};
                border: 1px solid {bdr};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 10.5px;
                font-weight: 700;
                letter-spacing: 0.3px;
            }}
        """)


class NavCard(QFrame):
    """
    Home page navigation tile with monochrome frosted glass styling.
    """
    clicked = Signal(str)

    def __init__(self, tab_id: str, icon_name_or_str: str, title: str, description: str, parent=None, theme=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self.icon_name = icon_name_or_str
        self.title_text = title
        self.desc_text = description
        self.theme = theme
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("navCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(40, 40)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        self.title_lbl = QLabel(title)
        text_layout.addWidget(self.title_lbl)

        self.desc_lbl = QLabel(description)
        self.desc_lbl.setWordWrap(True)
        text_layout.addWidget(self.desc_lbl)

        layout.addLayout(text_layout, 1)

        self.update_theme(theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        self.setStyleSheet(f"""
            QFrame#navCard {{
                background: {tokens['card_bg']};
                border: 1px solid {tokens['card_border']};
                border-radius: 10px;
            }}
            QFrame#navCard:hover {{
                background: {tokens['card_hover_bg']};
                border: 1px solid {tokens['card_hover_border']};
            }}
            QFrame#navCard > QLabel {{
                background: transparent;
                border: none;
            }}
        """)

        icon_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.07)"
        icon_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.15)"
        icon_col = "#2563eb" if is_light else "#ffffff"

        self.icon_lbl.setStyleSheet(f"""
            background: {icon_bg};
            border: 1px solid {icon_border};
            border-radius: 8px;
        """)

        if self.icon_name in SvgIconHelper.SVGS:
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.icon_name, icon_col, 20))
        else:
            self.icon_lbl.setText(self.icon_name)
            self.icon_lbl.setStyleSheet(self.icon_lbl.styleSheet() + f"font-size: 18px; color: {icon_col};")

        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.desc_lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            try:
                event.accept()
                tab = getattr(self, "tab_id", "")
                self.clicked.emit(tab)
            except Exception:
                pass
            return
        try:
            from shiboken6 import isValid
            if isValid(self):
                super().mousePressEvent(event)
        except Exception:
            pass
