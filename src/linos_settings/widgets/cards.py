"""
LinOS Settings - Cards, Rows, Status Badges and Navigation Components
Monochrome frosted glass styling consistent with the LinOS design language.
"""

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QWidget, QPushButton, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QPixmap
from src.linos_shell.qlinos.svgicons import SvgIconHelper


class SettingCard(QFrame):
    """
    Rounded frosted glassmorphism card container for grouping related settings.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("settingCard")
        self.setStyleSheet("""
            QFrame#settingCard {
                background: rgba(255, 255, 255, 0.035);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 10px;
                padding: 12px 16px;
            }
        """)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(14, 14, 14, 14)
        self._layout.setSpacing(10)

    def add_widget(self, widget: QWidget):
        self._layout.addWidget(widget)

    def add_separator(self):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background: rgba(255, 255, 255, 0.08); max-height: 1px; margin: 4px 0px;")
        self._layout.addWidget(line)


class SettingRow(QWidget):
    """
    Interactive row with title, description, and an action control on the right.
    Tüm satır tıklanabilir — Switch ise satıra tıklamak toggle yapar.
    """
    clicked = Signal()

    def __init__(self, title: str, description: str = "", control: QWidget = None, parent=None):
        super().__init__(parent)
        self._control = control
        # Satırın tamamı tıklanabilir
        self.setCursor(Qt.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(12)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        text_layout.addWidget(self.title_lbl)

        if description:
            self.desc_lbl = QLabel(description)
            self.desc_lbl.setWordWrap(True)
            self.desc_lbl.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
            text_layout.addWidget(self.desc_lbl)
        else:
            self.desc_lbl = None

        layout.addLayout(text_layout, 1)

        if control:
            # Kontrolün kendisi de tıklanabilir olmalı ama satır da toggle etmeli
            layout.addWidget(control, 0, Qt.AlignRight | Qt.AlignVCenter)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            # Eğer kontrol ToggleSwitch ise satıra tıklamak doğrudan toggle yapar
            if self._control is not None:
                # Dinamik import döngüsünü önlemek için duck typing
                if hasattr(self._control, "toggle") and hasattr(self._control, "isChecked"):
                    try:
                        if self._control.isEnabled():
                            self._control.toggle()
                            event.accept()
                            self.clicked.emit()
                            return
                    except Exception:
                        pass
            self.clicked.emit()
        super().mousePressEvent(event)


class StatusBadge(QLabel):
    """
    Color-coded status badge pill.
    """
    def __init__(self, text: str, variant: str = "success", parent=None):
        super().__init__(text, parent)
        styles = {
            "success": "background: rgba(16, 185, 129, 0.18); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35);",
            "info": "background: rgba(255, 255, 255, 0.12); color: #ffffff; border: 1px solid rgba(255, 255, 255, 0.25);",
            "warning": "background: rgba(245, 158, 11, 0.18); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35);",
            "muted": "background: rgba(255, 255, 255, 0.08); color: #94a3b8; border: 1px solid rgba(255, 255, 255, 0.15);",
        }
        style = styles.get(variant, styles["info"])
        self.setStyleSheet(f"""
            QLabel {{
                {style}
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 10.5px;
                font-weight: 700;
                letter-spacing: 0.3px;
            }}
        """)
        self.setAlignment(Qt.AlignCenter)


class NavCard(QFrame):
    """
    Home page navigation tile with monochrome frosted glass styling.
    """
    clicked = Signal(str)

    def __init__(self, tab_id: str, icon_name_or_str: str, title: str, description: str, parent=None):
        super().__init__(parent)
        self.tab_id = tab_id
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("navCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        self.setStyleSheet("""
            QFrame#navCard {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.09);
                border-radius: 10px;
                padding: 12px 14px;
            }
            QFrame#navCard:hover {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.28);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(40, 40)
        icon_lbl.setStyleSheet("""
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 8px;
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)

        # Vector icon or text fallback
        if icon_name_or_str in SvgIconHelper.SVGS:
            icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name_or_str, "#ffffff", 20))
        else:
            icon_lbl.setText(icon_name_or_str)
            icon_lbl.setStyleSheet(icon_lbl.styleSheet() + "font-size: 18px; color: #ffffff;")

        layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        text_layout.addWidget(title_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        desc_lbl.setWordWrap(True)
        text_layout.addWidget(desc_lbl)

        layout.addLayout(text_layout, 1)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.tab_id)
        super().mousePressEvent(event)
