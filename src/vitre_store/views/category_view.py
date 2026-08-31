"""
Vitre Store - Category & Search Results View
Displays grid of applications matching active category or search query.
"""

from typing import List, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGridLayout, QLabel, QScrollArea, QFrame
)
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.i18n import _
from src.vitre_store.models import AppItem, StoreCategory
from src.vitre_store.views.cards import AppGridCard


class CategoryView(QScrollArea):
    """
    Grid view of applications belonging to a category or matching search.
    """
    app_selected = Signal(object)      # (AppItem)
    action_requested = Signal(object)  # (AppItem)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("categoryView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)

        self._apps: List[AppItem] = []
        self._cards: List[AppGridCard] = []

        self._init_ui()

    def _init_ui(self):
        self.container = QWidget(self)
        self.container.setObjectName("catContainer")
        self.container.setStyleSheet("QWidget#catContainer { background: transparent; }")

        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(18, 16, 18, 20)
        self.grid.setSpacing(12)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.setWidget(self.container)

    def set_apps(self, apps: List[AppItem]):
        self._apps = apps

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards.clear()

        cols = max(1, (self.width() - 40) // 180)
        for i, app in enumerate(apps):
            card = AppGridCard(app, theme=self.theme, parent=self.container)
            card.card_clicked.connect(self.app_selected.emit)
            card.action_clicked.connect(self.action_requested.emit)
            self.grid.addWidget(card, i // cols, i % cols)
            self._cards.append(card)

        if not apps:
            empty = QLabel(_("No applications found matching your criteria."), self.container)
            empty.setStyleSheet("color: rgba(255, 255, 255, 0.40); font-size: 13.5px; padding: 40px;")
            empty.setAlignment(Qt.AlignCenter)
            self.grid.addWidget(empty, 0, 0, 1, max(1, cols))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._apps:
            cols = max(1, (self.width() - 40) // 180)
            for i, card in enumerate(self._cards):
                self.grid.removeWidget(card)
                self.grid.addWidget(card, i // cols, i % cols)

    def refresh_ui(self):
        for card in self._cards:
            btn_text = _("Open") if card.app.is_installed else _("Install")
            card.action_btn.setText(btn_text)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        for card in self._cards:
            card.update_theme(self.theme)
