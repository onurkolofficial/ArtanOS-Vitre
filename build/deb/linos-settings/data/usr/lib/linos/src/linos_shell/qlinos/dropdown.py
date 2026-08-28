"""
QLinOSDropDown — QComboBox tabanlı dropdown, popup'ı QLinOSMenu/Popup ile uyumlu.
"""

from PySide6.QtWidgets import QComboBox, QListView
from PySide6.QtCore import Qt


class QLinOSDropDown(QComboBox):
    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("linosDropDown")
        # Native popup view'i QLinOS stilinde
        view = QListView(self)
        view.setObjectName("linosDropDownView")
        self.setView(view)

    def showPopup(self):
        super().showPopup()
        # Popup konumu/animasyonu istenirse burada customize edilebilir
