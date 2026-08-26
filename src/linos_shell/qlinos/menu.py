"""
QLinOSMenu — Frosted QMenu.
style.css QMenu token'ları + base frosted mantığı ile uyumlu.
"""

from PySide6.QtWidgets import QMenu
from PySide6.QtGui import QAction
from PySide6.QtCore import Qt


class QLinOSMenu(QMenu):
    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("linosMenu")
        # QMenu zaten translucency'yi desteklemez; solid fallback + border
        # Frosted istenirse QGraphicsEffect yerine stylesheet ile yapılır.

    def add_action(self, text: str, callback=None, icon=None) -> QAction:
        act = self.addAction(text)
        if icon is not None:
            act.setIcon(icon)
        if callback is not None:
            act.triggered.connect(callback)
        return act

    def add_separator_line(self):
        self.addSeparator()
