# -*- coding: utf-8 -*-
"""
Vitre Store - Sidebar Navigation Layout
Provides unified navigation between Discover, App Categories, Installed Apps, and Updates.
"""

from typing import Dict, Optional, List
from PySide6.QtWidgets import QWidget, QFrame, QScrollArea
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreLayout,
    VitreButton,
    VitreText,
    VitreBadge,
    VitreTheme,
    VitrePalette,
    apply_vitre_scrollbar_style,
)
from src.vitre_store.core.models import StoreCategory, StoreCatalog


class StoreSidebar(QFrame):
    """
    Store navigation sidebar built with Vitre UI components.
    """
    category_selected = Signal(object)  # (StoreCategory)

    def __init__(self, catalog: Optional[StoreCatalog] = None, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.catalog = catalog or StoreCatalog()
        self.theme = theme
        self.setObjectName("storeSidebar")
        self.setFixedWidth(230)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._nav_buttons: Dict[StoreCategory, VitreButton] = {}
        self._current_category: StoreCategory = StoreCategory.DISCOVER
        self._badge_labels: Dict[StoreCategory, VitreBadge] = {}

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        try:
            VitreTheme.subscribe(self.apply_palette)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
        super().closeEvent(event)

    def apply_palette(self, palette: Optional[VitrePalette] = None):
        if palette is None:
            palette = VitreTheme.current()
        is_light = (getattr(palette, "mode", "dark") == "light") or (hasattr(palette, "is_light") and palette.is_light)
        bg_sb = "rgba(248, 250, 252, 0.60)" if is_light else "rgba(15, 23, 42, 0.45)"
        border_sb = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = getattr(palette, "text_muted", "#64748b")

        self.setStyleSheet(f"""
            QFrame#storeSidebar {{
                background: {bg_sb};
                border-right: 1px solid {border_sb};
            }}
            QLabel#storeSidebarHeader {{
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 0.5px;
                color: {hdr_col};
                padding-left: 6px;
                background: transparent;
                border: none;
            }}
        """)

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=0, margins=0)

        # Scrollable container for sidebar
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        scroll.setStyleSheet("background: transparent; border: none;")
        apply_vitre_scrollbar_style(scroll)

        content = QWidget(scroll)
        content.setAttribute(Qt.WA_TranslucentBackground, True)
        content.setStyleSheet("background: transparent; border: none;")
        c_layout = VitreLayout.vertical(parent=content, spacing=4, margins=(12, 14, 12, 14))

        # 1. Discover (Home)
        btn_discover = self._create_nav_btn(StoreCategory.DISCOVER, content)
        c_layout.addWidget(btn_discover)

        # Section: Categories
        c_layout.addSpacing(10)
        self.lbl_categories = VitreText(_("CATEGORIES").upper(), parent=content)
        self.lbl_categories.setObjectName("storeSidebarHeader")
        self.lbl_categories.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 0.5px; opacity: 0.65; padding-left: 6px; background: transparent; border: none;")
        c_layout.addWidget(self.lbl_categories)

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
            btn = self._create_nav_btn(cat, content)
            c_layout.addWidget(btn)

        # Section: Manage
        c_layout.addSpacing(10)
        self.lbl_manage = VitreText(_("MANAGE").upper(), parent=content)
        self.lbl_manage.setObjectName("storeSidebarHeader")
        self.lbl_manage.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 0.5px; opacity: 0.65; padding-left: 6px; background: transparent; border: none;")
        c_layout.addWidget(self.lbl_manage)

        for cat in (StoreCategory.INSTALLED, StoreCategory.UPDATES):
            btn = self._create_nav_btn(cat, content)
            c_layout.addWidget(btn)

        c_layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        self.update_badges()
        self.select_category(StoreCategory.DISCOVER, emit_signal=False)

    def _create_nav_btn(self, category: StoreCategory, parent: QWidget) -> VitreButton:
        btn = VitreButton(
            text=category.title,
            icon=category.icon_name,
            variant="ghost",
            align="left",
            horizontal_padding=12,
            parent=parent,
        )
        btn.setFixedHeight(36)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(lambda: self.select_category(category))
        self._nav_buttons[category] = btn
        return btn

    def select_category(self, category: StoreCategory, emit_signal: bool = True):
        self._current_category = category
        for cat, btn in self._nav_buttons.items():
            if cat == category:
                btn.set_variant("accent")
            else:
                btn.set_variant("ghost")

        if emit_signal:
            self.category_selected.emit(category)

    def update_badges(self):
        """Updates badge counts for installed and pending updates."""
        try:
            installed_cnt = len(self.catalog.get_installed_apps())
            updates_cnt = len(self.catalog.get_updates_available())

            btn_inst = self._nav_buttons.get(StoreCategory.INSTALLED)
            if btn_inst:
                btn_inst.setText(f"{StoreCategory.INSTALLED.title} ({installed_cnt})")

            btn_upd = self._nav_buttons.get(StoreCategory.UPDATES)
            if btn_upd:
                btn_upd.setText(f"{StoreCategory.UPDATES.title} ({updates_cnt})" if updates_cnt > 0 else StoreCategory.UPDATES.title)
        except Exception:
            pass

    def retranslate_ui(self):
        self.lbl_categories.setText(_("CATEGORIES").upper())
        self.lbl_manage.setText(_("MANAGE").upper())
        for cat, btn in self._nav_buttons.items():
            btn.setText(cat.title)
        self.update_badges()

