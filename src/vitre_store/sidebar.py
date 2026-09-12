"""
Vitre Store - Sidebar Navigation
Navigation sidebar supporting Discover, Categories, Installed, and Updates tabs.
"""

from typing import Dict, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QFrame, QScrollArea, QHBoxLayout
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QCursor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_store.models import StoreCategory, StoreCatalog


class StoreSidebar(QFrame):
    """
    Store navigation sidebar.
    """
    category_selected = Signal(object)  # (StoreCategory)

    def __init__(self, catalog: StoreCatalog, theme=None, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.theme = theme
        self.setObjectName("storeSidebar")
        self.setFixedWidth(210)

        self._nav_buttons: Dict[StoreCategory, QPushButton] = {}
        self._current_category: StoreCategory = StoreCategory.DISCOVER
        self._badge_labels: Dict[StoreCategory, QLabel] = {}
        self._text_labels: Dict[StoreCategory, QLabel] = {}
        self.lbl_categories: Optional[QLabel] = None
        self.lbl_manage: Optional[QLabel] = None

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 14, 10, 14)
        root.setSpacing(4)

        # 1. Discover (Home)
        btn_discover = self._create_nav_btn(StoreCategory.DISCOVER)
        root.addWidget(btn_discover)

        root.addSpacing(10)
        self.lbl_categories = self._add_section_header(_("Categories"))

        # 2. Categories
        categories = [
            StoreCategory.DEVELOPMENT,
            StoreCategory.GRAPHICS,
            StoreCategory.PRODUCTIVITY,
            StoreCategory.INTERNET,
            StoreCategory.GAMING,
            StoreCategory.AUDIO_VIDEO,
            StoreCategory.UTILITIES,
        ]
        for cat in categories:
            btn = self._create_nav_btn(cat)
            root.addWidget(btn)

        root.addSpacing(10)
        self.lbl_manage = self._add_section_header(_("Manage"))

        # 3. Installed & Updates
        for cat in (StoreCategory.INSTALLED, StoreCategory.UPDATES):
            btn = self._create_nav_btn(cat)
            root.addWidget(btn)

        root.addStretch(1)
        self.update_badges()

    def _add_section_header(self, text: str) -> QLabel:
        lbl = QLabel(text.upper())
        lbl.setObjectName("storeSidebarHeader")
        self.layout().addWidget(lbl)
        return lbl

    def _create_nav_btn(self, category: StoreCategory) -> QPushButton:
        btn = QPushButton(self)
        btn.setObjectName("storeNavBtn")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setProperty("category_val", category.value)

        btn_layout = QHBoxLayout(btn)
        btn_layout.setContentsMargins(8, 0, 8, 0)
        btn_layout.setSpacing(8)

        icon_lbl = QLabel(btn)
        icon_lbl.setObjectName("btnIcon")
        icon_lbl.setFixedSize(16, 16)
        btn_layout.addWidget(icon_lbl)

        txt_lbl = QLabel(category.title, btn)
        txt_lbl.setObjectName("btnText")
        btn_layout.addWidget(txt_lbl, 1)

        badge_lbl = QLabel(btn)
        badge_lbl.setObjectName("btnBadge")
        badge_lbl.hide()
        btn_layout.addWidget(badge_lbl)

        self._badge_labels[category] = badge_lbl
        self._text_labels[category] = txt_lbl
        btn.clicked.connect(lambda: self._on_nav_clicked(category))
        self._nav_buttons[category] = btn
        return btn

    def retranslate_ui(self):
        """Dynamically retranslates section headers and category titles."""
        if hasattr(self, "lbl_categories") and self.lbl_categories:
            self.lbl_categories.setText(_("Categories").upper())
        if hasattr(self, "lbl_manage") and self.lbl_manage:
            self.lbl_manage.setText(_("Manage").upper())
        if hasattr(self, "_text_labels"):
            for cat, lbl in self._text_labels.items():
                lbl.setText(cat.title)

    def _on_nav_clicked(self, category: StoreCategory):
        self.set_active_category(category)
        self.category_selected.emit(category)

    def set_active_category(self, category: StoreCategory):
        self._current_category = category

        for cat, btn in self._nav_buttons.items():
            is_active = (cat == category)
            btn.setProperty("active", is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()
        self._update_icon_colors()

    def update_badges(self):
        # Installed count
        installed_count = len(self.catalog.get_by_category(StoreCategory.INSTALLED))
        lbl_inst = self._badge_labels.get(StoreCategory.INSTALLED)
        if lbl_inst:
            lbl_inst.setText(str(installed_count))
            lbl_inst.setVisible(installed_count > 0)

        # Updates count
        updates_count = len(self.catalog.get_by_category(StoreCategory.UPDATES))
        lbl_upd = self._badge_labels.get(StoreCategory.UPDATES)
        if lbl_upd:
            lbl_upd.setText(str(updates_count))
            lbl_upd.setVisible(updates_count > 0)

    def _update_icon_colors(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        for cat, btn in self._nav_buttons.items():
            is_active = (cat == self._current_category)
            col = "#0284c7" if (is_light and is_active) else ("#38bdf8" if is_active else ("#475569" if is_light else "#94a3b8"))
            icon_lbl = btn.findChild(QLabel, "btnIcon")
            if icon_lbl:
                icon_lbl.setPixmap(SvgIconHelper.fixed_pixmap(cat.icon_name, col, 16))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        sb_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(0, 0, 0, 0.22)"
        sb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = "rgba(15, 23, 42, 0.50)" if is_light else "rgba(255, 255, 255, 0.40)"
        btn_col = "rgba(15, 23, 42, 0.75)" if is_light else "rgba(255, 255, 255, 0.75)"
        btn_hover_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"
        btn_hover_border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_active_bg = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.14)"
        btn_active_border = "rgba(0, 0, 0, 0.18)" if is_light else "rgba(255, 255, 255, 0.24)"
        btn_active_col = "#0f172a" if is_light else "#ffffff"
        badge_bg = "#0284c7" if is_light else "#38bdf8"

        self.setStyleSheet(f"""
            QFrame#storeSidebar {{
                background: {sb_bg};
                border-right: 1px solid {sb_border};
                border-bottom-left-radius: 12px;
            }}
            QLabel#storeSidebarHeader {{
                font-size: 10.5px;
                font-weight: 800;
                letter-spacing: 0.8px;
                color: {hdr_col};
                padding: 6px 8px 2px 8px;
                background: transparent;
            }}
            QPushButton#storeNavBtn {{
                min-height: 34px;
                border-radius: 7px;
                border: 1px solid transparent;
                background: transparent;
            }}
            QPushButton#storeNavBtn:hover {{
                background: {btn_hover_bg};
                border: 1px solid {btn_hover_border};
            }}
            QPushButton#storeNavBtn[active="true"] {{
                background: {btn_active_bg};
                border: 1px solid {btn_active_border};
            }}
            QLabel#btnText {{
                font-size: 12.5px;
                font-weight: 500;
                color: {btn_col};
                background: transparent;
            }}
            QPushButton#storeNavBtn:hover QLabel#btnText,
            QPushButton#storeNavBtn[active="true"] QLabel#btnText {{
                color: {btn_active_col};
                font-weight: 600;
            }}
            QLabel#btnBadge {{
                background: {badge_bg};
                color: #ffffff;
                font-size: 10.5px;
                font-weight: 700;
                padding: 1px 6px;
                border-radius: 8px;
            }}
        """)

        self._update_icon_colors()
