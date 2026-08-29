"""
LinOS Store - Discover View (Home Showcase)
Hero banner, trending applications, editor's choice, and popular categories.
"""

from typing import List, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
    QGridLayout
)
from PySide6.QtCore import Qt, Signal

from src.linos_shell.i18n import _
from src.linos_store.models import AppItem, StoreCatalog
from src.linos_store.views.cards import AppGridCard, HeroBannerCard


class DiscoverView(QScrollArea):
    """
    Main store showcase view with featured carousel, trending apps, and editor picks.
    """
    app_selected = Signal(object)      # (AppItem)
    action_requested = Signal(object)  # (AppItem)

    def __init__(self, catalog: StoreCatalog, theme=None, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.theme = theme
        self.setObjectName("discoverView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)

        self._cards: List[AppGridCard] = []
        self._hero_banner: Optional[HeroBannerCard] = None

        self._init_ui()

    def _init_ui(self):
        self.container = QWidget(self)
        self.container.setObjectName("discoverContainer")
        self.container.setStyleSheet("QWidget#discoverContainer { background: transparent; }")

        layout = QVBoxLayout(self.container)
        layout.setContentsMargins(18, 16, 18, 20)
        layout.setSpacing(18)

        # 1. Hero Banner (First featured app)
        featured = self.catalog.get_featured_apps()
        if featured:
            self._hero_banner = HeroBannerCard(featured[0], theme=self.theme, parent=self.container)
            self._hero_banner.banner_clicked.connect(self.app_selected.emit)
            layout.addWidget(self._hero_banner)

        # 2. Trending Apps Section
        layout.addWidget(self._create_section_title(_("Trending Applications"), "🔥"))
        trending_grid = QGridLayout()
        trending_grid.setSpacing(12)
        trending = self.catalog.get_trending_apps()[:6]
        for i, app in enumerate(trending):
            card = AppGridCard(app, theme=self.theme, parent=self.container)
            card.card_clicked.connect(self.app_selected.emit)
            card.action_clicked.connect(self.action_requested.emit)
            trending_grid.addWidget(card, i // 3, i % 3)
            self._cards.append(card)
        layout.addLayout(trending_grid)

        # 3. Editor's Choice Section
        layout.addWidget(self._create_section_title(_("Editor's Choice"), "⭐"))
        editors_grid = QGridLayout()
        editors_grid.setSpacing(12)
        editors = self.catalog.get_editors_choice()[:6]
        for i, app in enumerate(editors):
            card = AppGridCard(app, theme=self.theme, parent=self.container)
            card.card_clicked.connect(self.app_selected.emit)
            card.action_clicked.connect(self.action_requested.emit)
            editors_grid.addWidget(card, i // 3, i % 3)
            self._cards.append(card)
        layout.addLayout(editors_grid)

        self.setWidget(self.container)

    def _create_section_title(self, title: str, emoji: str) -> QLabel:
        lbl = QLabel(f"{emoji}  {title}", self.container)
        lbl.setObjectName("storeSectionTitle")
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        col = "#0f172a" if mode == "light" else "#ffffff"
        lbl.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {col}; padding: 4px 0px;")
        return lbl

    def refresh_ui(self):
        for card in self._cards:
            # Update button label based on installed state
            btn_text = _("Open") if card.app.is_installed else _("Install")
            card.action_btn.setText(btn_text)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        if self._hero_banner:
            self._hero_banner.update_theme(self.theme)
        for card in self._cards:
            card.update_theme(self.theme)
