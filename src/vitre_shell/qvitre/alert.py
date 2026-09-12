"""
QVitreAlert — Modal alert / confirm dialog.
QVitreWindow tabanlı, ortada konumlanır, frosted.
"""

from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame
from PySide6.QtCore import Qt, Signal, QPoint
from PySide6.QtGui import QCursor
from .base import QVitreWindow
from .animation import WidgetAnimator
from src.vitre_shell.i18n import _


class QVitreAlert(QVitreWindow):
    accepted = Signal()
    rejected = Signal()

    def __init__(self, theme=None, title: str = "", message: str = "", parent=None):
        super().__init__(theme=theme, parent=parent)
        self.setObjectName("linosAlert")
        self.setFixedSize(380, 160)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        title_col = theme.text if theme and hasattr(theme, "text") else "#ffffff"
        msg_col = theme.text_secondary if theme and hasattr(theme, "text_secondary") else "#94a3b8"

        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet(f"font-weight:700; font-size:14px; color:{title_col}; background: transparent;")
        root.addWidget(self.lbl_title)

        self.lbl_msg = QLabel(message)
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.setStyleSheet(f"color:{msg_col}; font-size:12px; background: transparent;")
        root.addWidget(self.lbl_msg)

        root.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        card_bg = getattr(theme, "card_bg", "rgba(255, 255, 255, 0.08)") if theme else "rgba(255, 255, 255, 0.08)"
        card_border = getattr(theme, "card_border", "rgba(255, 255, 255, 0.15)") if theme else "rgba(255, 255, 255, 0.15)"
        hover_bg = getattr(theme, "hover_bg", "rgba(255, 255, 255, 0.14)") if theme else "rgba(255, 255, 255, 0.14)"
        accent_col = getattr(theme, "accent", "#38bdf8") if theme else "#38bdf8"

        self.btn_cancel = QPushButton(_("Cancel"))
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.setFixedHeight(30)
        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {card_bg};
                color: {title_col};
                border: 1px solid {card_border};
                border-radius: 6px;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {hover_bg};
            }}
        """)
        self.btn_cancel.clicked.connect(self._on_reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_ok = QPushButton(_("OK"))
        self.btn_ok.setObjectName("alertOkBtn")
        self.btn_ok.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_ok.setFixedHeight(30)
        self.btn_ok.setStyleSheet(f"""
            QPushButton {{
                background: {accent_col};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 0 16px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                filter: brightness(1.1);
            }}
        """)
        self.btn_ok.clicked.connect(self._on_accept)
        btn_row.addWidget(self.btn_ok)
        root.addLayout(btn_row)

    @classmethod
    def warning(cls, parent=None, title: str = "", message: str = "", theme=None):
        desktop = parent.window() if parent else None
        inst = cls(theme=theme, title=title, message=message, parent=desktop or parent)
        inst.btn_cancel.hide()
        inst.btn_ok.setText(_("OK"))
        inst.show_centered()
        return inst

    @classmethod
    def information(cls, parent=None, title: str = "", message: str = "", theme=None):
        desktop = parent.window() if parent else None
        inst = cls(theme=theme, title=title, message=message, parent=desktop or parent)
        inst.btn_cancel.hide()
        inst.btn_ok.setText(_("OK"))
        inst.show_centered()
        return inst

    @classmethod
    def question(cls, parent=None, title: str = "", message: str = "", theme=None):
        desktop = parent.window() if parent else None
        inst = cls(theme=theme, title=title, message=message, parent=desktop or parent)
        inst.btn_cancel.setText(_("Cancel"))
        inst.btn_ok.setText(_("OK"))
        inst.show_centered()
        return inst

    def _on_accept(self):
        self.animator.animate_hide(duration=140, callback=lambda: (self.accepted.emit(), self.deleteLater()))

    def _on_reject(self):
        self.animator.animate_hide(duration=140, callback=lambda: (self.rejected.emit(), self.deleteLater()))

    def show_centered(self, animated: bool = True):
        desktop = self.parentWidget() or self.window()
        x, y = 100, 100
        if desktop:
            x = (desktop.width() - self.width()) // 2
            y = (desktop.height() - self.height()) // 2
        if animated:
            start_pos = QPoint(x, y - 14)
            end_pos = QPoint(x, y)
            self.animator.animate_show(start_pos, end_pos, duration=200)
        else:
            self.move(x, y)
            self.raise_()
            self.show()

