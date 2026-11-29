"""
Vitre Store - Category & Search Results View
Displays grid of applications matching active category or search query.
Features a pinned full-width top search bar and fixed-spacing responsive grid.
"""

from typing import List, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGridLayout, QLabel, QScrollArea, QFrame
)
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_store.core.models import AppItem, StoreCategory
from src.vitre_store.layouts.cards import AppGridCard, FixedSearchHeader


class CategoryView(QWidget):
    """
    Grid view of applications belonging to a category or matching search.
    Pinned full-width search header stays stationary at the top while cards scroll.
    """
    app_selected = Signal(object)      # (AppItem)
    action_requested = Signal(object)  # (AppItem)
    search_changed = Signal(str)       # (str)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("categoryView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QWidget#categoryView { background: transparent; }")

        self._apps: List[AppItem] = []
        self._cards: List[AppGridCard] = []
        self._empty_lbl: Optional[QLabel] = None

        self._init_ui()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Pinned Top Full-Width Search Bar Header
        self.search_header = FixedSearchHeader(
            placeholder=_("Search apps, games, tools..."),
            theme=self.theme,
            parent=self
        )
        self.search_header.search_changed.connect(self.search_changed.emit)
        root_layout.addWidget(self.search_header)

        # 2. Scrollable Content Area (Completely transparent)
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("categoryScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.setStyleSheet("QScrollArea#categoryScrollArea { background: transparent; border: none; }")
        self.scroll_area.viewport().setAutoFillBackground(False)
        self.scroll_area.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.viewport().setStyleSheet("background: transparent;")

        self.container = QWidget(self.scroll_area)
        self.container.setObjectName("catContainer")
        self.container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.container.setStyleSheet("QWidget#catContainer { background: transparent; }")

        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(18, 16, 18, 24)
        self.grid.setSpacing(14)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.scroll_area.setWidget(self.container)
        root_layout.addWidget(self.scroll_area, 1)

    def set_category(self, category: StoreCategory, apps: List[AppItem]):
        self._category = category
        self.set_apps(apps)

    def set_apps(self, apps: List[AppItem]):
        self._apps = apps

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards.clear()
        self._empty_lbl = None

        if not apps:
            self._empty_lbl = QLabel(_("No applications found matching your criteria."), self.container)
            self._empty_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.45); font-size: 13.5px; padding: 60px; background: transparent;")
            self._empty_lbl.setAlignment(Qt.AlignCenter)

        for app in apps:
            card = AppGridCard(app, theme=self.theme, parent=self.container)
            card.card_clicked.connect(self.app_selected.emit)
            card.action_clicked.connect(self.action_requested.emit)
            self._cards.append(card)

        self._relayout_grid()

    def _relayout_grid(self):
        """
        Responsive grid layout with strictly fixed spacing (14px) between cards.
        Computes dynamic column count and stretches card widths to fill available width.
        """
        viewport_w = self.scroll_area.viewport().width()
        available_w = max(300, viewport_w - 36)  # margins 18 left + 18 right
        spacing = 14
        ideal_card_w = 180

        cols = max(2, (available_w + spacing) // (ideal_card_w + spacing))
        card_w = (available_w - (cols - 1) * spacing) // cols
        card_w = max(160, min(215, card_w))

        while self.grid.count():
            self.grid.takeAt(0)

        if not self._cards:
            if self._empty_lbl:
                self.grid.addWidget(self._empty_lbl, 0, 0, 1, cols)
            return

        for i, card in enumerate(self._cards):
            card.setFixedWidth(card_w)
            self.grid.addWidget(card, i // cols, i % cols)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_grid()

    def showEvent(self, event):
        super().showEvent(event)
        self._relayout_grid()

    def refresh_ui(self):
        for card in self._cards:
            btn_text = _("Open") if card.app.is_installed else _("Install")
            card.action_btn.setText(btn_text)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.search_header.update_theme(self.theme)
        for card in self._cards:
            card.update_theme(self.theme)
            self._empty_lbl.setStyleSheet(f"color: {col}; font-size: 13.5px; padding: 60px; background: transparent;")

    def retranslate_ui(self, category: Optional[StoreCategory] = None):
        """Retranslates category search placeholder and cards."""
        if category:
            self.search_header.search_input.setPlaceholderText(f"{_('Search in')} {category.title}...")
        else:
            self.search_header.retranslate_ui()
        if self._empty_lbl:
            self._empty_lbl.setText(_("No applications found matching your criteria."))
        self.refresh_ui()

