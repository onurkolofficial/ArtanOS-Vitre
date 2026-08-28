"""
QLinOSAlert — Modal alert / confirm dialog.
QLinOSWindow tabanlı, ortada konumlanır, frosted.
"""

from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame
from PySide6.QtCore import Qt, Signal, QPoint
from .base import QLinOSWindow
from .animation import WidgetAnimator


class QLinOSAlert(QLinOSWindow):
    accepted = Signal()
    rejected = Signal()

    def __init__(self, theme, title: str = "", message: str = "", parent=None):
        super().__init__(theme=theme, parent=parent)
        self.setObjectName("linosAlert")
        self.setFixedSize(380, 160)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet(f"font-weight:700; font-size:14px; color:{theme.text if theme else '#fff'};")
        root.addWidget(self.lbl_title)

        self.lbl_msg = QLabel(message)
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.setStyleSheet(f"color:{theme.text_secondary if theme else '#aaa'}; font-size:12px;")
        root.addWidget(self.lbl_msg)

        root.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.btn_cancel = QPushButton("Vazgeç")
        self.btn_cancel.clicked.connect(self._on_reject)
        btn_row.addWidget(self.btn_cancel)
        self.btn_ok = QPushButton("Tamam")
        self.btn_ok.setObjectName("alertOkBtn")
        self.btn_ok.clicked.connect(self._on_accept)
        btn_row.addWidget(self.btn_ok)
        root.addLayout(btn_row)

    def _on_accept(self):
        self.animator.animate_hide(duration=140, callback=lambda: self.accepted.emit())

    def _on_reject(self):
        self.animator.animate_hide(duration=140, callback=lambda: self.rejected.emit())

    def show_centered(self, animated: bool = True):
        desktop = self.window()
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

