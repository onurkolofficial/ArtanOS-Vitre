"""
Vitre Store - Discover View (Home Showcase)
Hero banner, trending applications, editor's choice, and pinned top search bar.
Fully transparent and responsive grid with fixed spacing.
"""

from typing import List, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
    QGridLayout
)
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_store.core.models import AppItem, StoreCatalog
from src.vitre_store.layouts.cards import AppGridCard, HeroBannerCard, FixedSearchHeader


class DiscoverView(QWidget):
    """
    Main store showcase view with pinned full-width top search bar,
    featured banner, and responsive cards grid with fixed spacing.
    """
    app_selected = Signal(object)      # (AppItem)
    action_requested = Signal(object)  # (AppItem)
    search_changed = Signal(str)       # (str)

    def __init__(self, catalog: StoreCatalog, theme=None, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.theme = theme
        self.setObjectName("discoverView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QWidget#discoverView { background: transparent; }")

        self._trending_cards: List[AppGridCard] = []
        self._editors_cards: List[AppGridCard] = []
        self._hero_banner: Optional[HeroBannerCard] = None
        self._section_titles: List[QWidget] = []

        self._init_ui()

    @property
    def _cards(self) -> List[AppGridCard]:
        return self._trending_cards + self._editors_cards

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
        self.scroll_area.setObjectName("discoverScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.setStyleSheet("QScrollArea#discoverScrollArea { background: transparent; border: none; }")
        self.scroll_area.viewport().setAutoFillBackground(False)
        self.scroll_area.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.viewport().setStyleSheet("background: transparent;")

        self.container = QWidget(self.scroll_area)
        self.container.setObjectName("discoverContainer")
        self.container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.container.setStyleSheet("QWidget#discoverContainer { background: transparent; }")

        self.content_layout = QVBoxLayout(self.container)
        self.content_layout.setContentsMargins(18, 16, 18, 24)
        self.content_layout.setSpacing(18)

        # 2a. Hero Banner (First featured app)
        featured = self.catalog.get_featured_apps()
        if featured:
            self._hero_banner = HeroBannerCard(featured[0], theme=self.theme, parent=self.container)
            self._hero_banner.banner_clicked.connect(self.app_selected.emit)
            self.content_layout.addWidget(self._hero_banner)

        # 2b. Trending Apps Section
        t_title = self._create_section_title(_("Trending Applications"), "flame", "#f59e0b")
        self._t_title_container = t_title
        self._section_titles.append(t_title)
        self.content_layout.addWidget(t_title)

        self._trending_grid = QGridLayout()
        self._trending_grid.setSpacing(14)
        self._trending_grid.setContentsMargins(0, 0, 0, 0)
        self._trending_grid.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        trending = self.catalog.get_trending_apps()[:10]
        for app in trending:
            card = AppGridCard(app, theme=self.theme, parent=self.container)
            card.card_clicked.connect(self.app_selected.emit)
            card.action_clicked.connect(self.action_requested.emit)
            self._trending_cards.append(card)
        self.content_layout.addLayout(self._trending_grid)

        # 2c. Editor's Choice Section
        e_title = self._create_section_title(_("Editor's Choice"), "star", "#38bdf8")
        self._e_title_container = e_title
        self._section_titles.append(e_title)
        self.content_layout.addWidget(e_title)

        self._editors_grid = QGridLayout()
        self._editors_grid.setSpacing(14)
        self._editors_grid.setContentsMargins(0, 0, 0, 0)
        self._editors_grid.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        editors = self.catalog.get_editors_choice()[:10]
        for app in editors:
            card = AppGridCard(app, theme=self.theme, parent=self.container)
            card.card_clicked.connect(self.app_selected.emit)
            card.action_clicked.connect(self.action_requested.emit)
            self._editors_cards.append(card)
        self.content_layout.addLayout(self._editors_grid)

        self.scroll_area.setWidget(self.container)
        root_layout.addWidget(self.scroll_area, 1)

        self._relayout_grids()

    def _create_section_title(self, title: str, icon_name: str, icon_color: str) -> QWidget:
        container = QWidget(self.container)
        container.setObjectName("storeSectionTitleContainer")
        container.setAttribute(Qt.WA_TranslucentBackground, True)
        h_layout = QHBoxLayout(container)
        h_layout.setContentsMargins(0, 4, 0, 4)
        h_layout.setSpacing(8)
        h_layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        icon_lbl = QLabel(container)
        icon_lbl.setObjectName("sectionIcon")
        icon_lbl.setFixedSize(18, 18)
        icon_lbl.setPixmap(SvgIconHelper.fixed_pixmap(icon_name, icon_color, 18))
        h_layout.addWidget(icon_lbl)

        title_lbl = QLabel(title, container)
        title_lbl.setObjectName("sectionTitleText")
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        col = "#0f172a" if mode == "light" else "#ffffff"
        title_lbl.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {col}; background: transparent;")
        h_layout.addWidget(title_lbl)

        container.setProperty("icon_name", icon_name)
        container.setProperty("icon_color", icon_color)
        return container

    def _relayout_grids(self):
        """
        Responsive grid layout with strictly fixed spacing (14px) between cards.
        Computes dynamic column count and card width based on available viewport width.
        Aligns strictly to the left to prevent gap expansion on wide screens.
        """
        viewport_w = self.scroll_area.viewport().width()
        available_w = max(300, viewport_w - 36)  # margins 18 left + 18 right
        spacing = 14
        ideal_card_w = 180

        cols = max(2, (available_w + spacing) // (ideal_card_w + spacing))
        card_w = (available_w - (cols - 1) * spacing) // cols
        card_w = max(160, min(215, card_w))

        for cards, grid in (
            (self._trending_cards, self._trending_grid),
            (self._editors_cards, self._editors_grid)
        ):
            while grid.count():
                grid.takeAt(0)
            for i, card in enumerate(cards):
                card.setFixedWidth(card_w)
                grid.addWidget(card, i // cols, i % cols)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_grids()

    def showEvent(self, event):
        super().showEvent(event)
        self._relayout_grids()

    def refresh_ui(self):
        all_cards = self._trending_cards + self._editors_cards
        for card in all_cards:
            btn_text = _("Open") if card.app.is_installed else _("Install")
            card.action_btn.setText(btn_text)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.search_header.update_theme(self.theme)
        if self._hero_banner:
            self._hero_banner.update_theme(self.theme)
        all_cards = self._trending_cards + self._editors_cards
        for card in all_cards:
            card.update_theme(self.theme)

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        col = "#0f172a" if mode == "light" else "#ffffff"
        for title_widget in self._section_titles:
            lbl = title_widget.findChild(QLabel, "sectionTitleText")
            if lbl:
                lbl.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {col}; background: transparent;")
            ic_lbl = title_widget.findChild(QLabel, "sectionIcon")
            if ic_lbl:
                ic_name = title_widget.property("icon_name")
                ic_col = title_widget.property("icon_color")
                ic_lbl.setPixmap(SvgIconHelper.fixed_pixmap(ic_name, ic_col, 18))

    def retranslate_ui(self):
        """Retranslates discover view search placeholder, hero banner, and section titles."""
        if hasattr(self, "search_header") and self.search_header:
            self.search_header.retranslate_ui()
        if getattr(self, "_hero_banner", None) and hasattr(self._hero_banner, "retranslate_ui"):
            self._hero_banner.retranslate_ui()
        if hasattr(self, "_t_title_container") and self._t_title_container:
            lbl = self._t_title_container.findChild(QLabel, "sectionTitleText")
            if lbl:
                lbl.setText(_("Trending Applications"))
        if hasattr(self, "_e_title_container") and self._e_title_container:
            lbl = self._e_title_container.findChild(QLabel, "sectionTitleText")
            if lbl:
                lbl.setText(_("Editor's Choice"))
        self.refresh_ui()


