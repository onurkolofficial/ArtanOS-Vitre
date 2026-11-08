# -*- coding: utf-8 -*-
"""
Vitre Store - Card Components Layout
Contains AppGridCard, AppListRow, HeroBannerCard, and FixedSearchHeader
derived from Vitre UI surfaces and layouts.
"""

from typing import Optional, List
from PySide6.QtWidgets import QWidget, QSizePolicy, QLineEdit
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreText,
    VitreLabel,
    VitreBadge,
    VitreButton,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_store.core.models import AppItem


class AppGridCard(VitreCard):
    """
    Card widget for grid presentations in Store (Discover & Categories).
    """
    card_clicked = Signal(object)      # (AppItem)
    action_clicked = Signal(object)    # (AppItem)

    def __init__(self, app: AppItem, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.app = app
        self.theme = theme
        self.setObjectName("appGridCard")
        self.setFixedHeight(204)
        self.setMinimumWidth(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

        self._init_ui()

    def _init_ui(self):
        layout = VitreLayout.vertical(parent=self, spacing=6, margins=(12, 14, 12, 12))
        layout.setAlignment(Qt.AlignTop)

        # 1. App Icon Badge
        self.icon_badge = VitreCard(parent=self)
        self.icon_badge.setFixedSize(54, 54)
        self.icon_badge.setStyleSheet("background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 12px;")
        b_lay = VitreLayout.vertical(parent=self.icon_badge, spacing=0, margins=0)
        b_lay.setAlignment(Qt.AlignCenter)

        self.icon_lbl = VitreLabel(parent=self.icon_badge)
        self.icon_lbl.setFixedSize(34, 34)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.app.icon, "#38bdf8", 32))
        b_lay.addWidget(self.icon_lbl)
        layout.addWidget(self.icon_badge, 0, Qt.AlignCenter)

        # 2. App Name
        self.name_lbl = VitreText(self.app.name, parent=self)
        self.name_lbl.setAlignment(Qt.AlignCenter)
        self.name_lbl.setWordWrap(True)
        self.name_lbl.setMaximumHeight(36)
        self.name_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #f8fafc; background: transparent;")
        layout.addWidget(self.name_lbl)

        # 3. Developer / Category
        self.dev_lbl = VitreText(self.app.developer, parent=self)
        self.dev_lbl.setAlignment(Qt.AlignCenter)
        self.dev_lbl.setStyleSheet("font-size: 11px; color: #94a3b8; background: transparent;")
        layout.addWidget(self.dev_lbl)

        # 4. Rating and Downloads Row
        meta_row = VitreLayout.horizontal(spacing=4)
        meta_row.setAlignment(Qt.AlignCenter)

        star_lbl = VitreText("★", parent=self)
        star_lbl.setStyleSheet("color: #f59e0b; font-size: 11px; background: transparent;")
        meta_row.addWidget(star_lbl)

        rating_val = VitreText(f"{self.app.rating:.1f}", parent=self)
        rating_val.setStyleSheet("font-size: 11px; font-weight: 600; color: #e2e8f0; background: transparent;")
        meta_row.addWidget(rating_val)

        dot = VitreText("•", parent=self)
        dot.setStyleSheet("color: rgba(255,255,255,0.3); font-size: 9px; background: transparent;")
        meta_row.addWidget(dot)

        dl_val = VitreText(self.app.downloads, parent=self)
        dl_val.setStyleSheet("font-size: 10.5px; color: #94a3b8; background: transparent;")
        meta_row.addWidget(dl_val)

        layout.addLayout(meta_row)
        layout.addStretch(1)

        # 5. Action Button
        btn_text = _("Open") if self.app.is_installed else _("Install")
        self.action_btn = VitreButton(text=btn_text, variant="accent" if not self.app.is_installed else "ghost", parent=self)
        self.action_btn.setFixedHeight(26)
        self.action_btn.clicked.connect(lambda: self.action_clicked.emit(self.app))
        layout.addWidget(self.action_btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.card_clicked.emit(self.app)
            event.accept()
            return
        super().mousePressEvent(event)


class AppListRow(VitreCard):
    """
    Horizontal list row widget for apps (Installed, Updates, or Category list).
    """
    row_clicked = Signal(object)
    action_clicked = Signal(object)

    def __init__(self, app: AppItem, action_label: Optional[str] = None, is_danger: bool = False, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.app = app
        self.action_label = action_label or (_("Open") if app.is_installed else _("Install"))
        self.is_danger = is_danger
        self.theme = theme
        self.setObjectName("appListRow")
        self.setFixedHeight(64)
        self.setCursor(Qt.PointingHandCursor)

        self._init_ui()

    def _init_ui(self):
        layout = VitreLayout.horizontal(parent=self, spacing=14, margins=(14, 8, 14, 8))

        # 1. Icon
        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(40, 40)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.app.icon, "#38bdf8", 36))
        layout.addWidget(self.icon_lbl)

        # 2. Text Column (Name + Summary)
        text_col = VitreLayout.vertical(spacing=2)
        text_col.setAlignment(Qt.AlignVCenter)

        self.name_lbl = VitreText(self.app.name, parent=self)
        self.name_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #f8fafc; background: transparent;")
        text_col.addWidget(self.name_lbl)

        self.summary_lbl = VitreText(self.app.summary, parent=self)
        self.summary_lbl.setStyleSheet("font-size: 11px; color: #94a3b8; background: transparent;")
        text_col.addWidget(self.summary_lbl)
        layout.addLayout(text_col, 1)

        # 3. Category & Size
        meta_col = VitreLayout.vertical(spacing=2)
        meta_col.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        cat_lbl = VitreText(self.app.category.title, parent=self)
        cat_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #cbd5e1; background: transparent;")
        meta_col.addWidget(cat_lbl, 0, Qt.AlignRight)

        size_lbl = VitreText(self.app.size_str, parent=self)
        size_lbl.setStyleSheet("font-size: 10.5px; color: #94a3b8; background: transparent;")
        meta_col.addWidget(size_lbl, 0, Qt.AlignRight)
        layout.addLayout(meta_col)

        # 4. Action Button
        variant = "danger" if self.is_danger else ("accent" if not self.app.is_installed else "ghost")
        self.action_btn = VitreButton(text=self.action_label, variant=variant, parent=self)
        self.action_btn.setFixedSize(84, 30)
        self.action_btn.clicked.connect(lambda: self.action_clicked.emit(self.app))
        layout.addWidget(self.action_btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.row_clicked.emit(self.app)
            event.accept()
            return
        super().mousePressEvent(event)


class HeroBannerCard(VitreCard):
    """
    Large banner highlighting a featured application on Discover tab.
    """
    banner_clicked = Signal(object)

    def __init__(self, app: AppItem, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.app = app
        self.theme = theme
        self.setObjectName("heroBannerCard")
        self.setFixedHeight(170)
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("""
            QFrame#heroBannerCard {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(56, 189, 248, 0.22), stop:1 rgba(147, 51, 234, 0.18));
                border: 1px solid rgba(56, 189, 248, 0.40);
                border-radius: 12px;
            }
        """)

        self._init_ui()

    def _init_ui(self):
        layout = VitreLayout.horizontal(parent=self, spacing=20, margins=(24, 20, 24, 20))

        # Left Column: Badge, Title, Summary
        text_col = VitreLayout.vertical(spacing=6)

        self.feat_badge = VitreBadge(text=_("FEATURED APPLICATION"), variant="accent", parent=self)
        text_col.addWidget(self.feat_badge)

        self.title_lbl = VitreText(self.app.name, parent=self)
        self.title_lbl.setStyleSheet("font-size: 20px; font-weight: 800; color: #ffffff; background: transparent;")
        text_col.addWidget(self.title_lbl)

        self.sum_lbl = VitreText(self.app.summary, parent=self)
        self.sum_lbl.setStyleSheet("font-size: 12.5px; color: #cbd5e1; background: transparent;")
        self.sum_lbl.setWordWrap(True)
        self.sum_lbl.setMaximumWidth(420)
        text_col.addWidget(self.sum_lbl)

        text_col.addStretch(1)
        layout.addLayout(text_col, 1)

        # Right Column: Big Icon
        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(96, 96)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.app.icon, "#38bdf8", 84))
        layout.addWidget(self.icon_lbl)

    def retranslate_ui(self):
        self.feat_badge.setText(_("FEATURED APPLICATION"))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.banner_clicked.emit(self.app)
            event.accept()
            return
        super().mousePressEvent(event)


class FixedSearchHeader(VitreCard):
    """
    Pinned, full-width top search bar header for Store views.
    """
    search_changed = Signal(str)
    search_submitted = Signal(str)

    def __init__(self, placeholder: str = "", theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.theme = theme
        self.setObjectName("fixedSearchHeader")
        self.setFixedHeight(54)
        self.setStyleSheet("""
            QFrame#fixedSearchHeader {
                background: rgba(15, 23, 42, 0.4);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 0px;
            }
        """)

        layout = VitreLayout.horizontal(parent=self, spacing=10, margins=(18, 8, 18, 8))

        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("topFixedSearchInput")
        self.search_input.setPlaceholderText(placeholder or _("Search apps, games, tools..."))
        self.search_input.setFixedHeight(36)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search_input.setStyleSheet("""
            QLineEdit#topFixedSearchInput {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 2px 12px 2px 8px;
                color: #ffffff;
                font-size: 13px;
                font-weight: 500;
            }
            QLineEdit#topFixedSearchInput:hover {
                border-color: rgba(56, 189, 248, 0.35);
            }
            QLineEdit#topFixedSearchInput:focus {
                border: 1px solid #38bdf8;
                background: rgba(56, 189, 248, 0.08);
            }
        """)
        self.search_input.textChanged.connect(self.search_changed.emit)
        self.search_input.returnPressed.connect(lambda: self.search_submitted.emit(self.search_input.text()))

        self.search_action = self.search_input.addAction(
            SvgIconHelper.fixed_icon("search", "#94a3b8", 14),
            QLineEdit.LeadingPosition
        )

        layout.addWidget(self.search_input)

    def text(self) -> str:
        return self.search_input.text()

    def setText(self, text: str):
        self.search_input.setText(text)

    def clear(self):
        self.search_input.clear()

    def retranslate_ui(self, placeholder: Optional[str] = None):
        self.search_input.setPlaceholderText(placeholder or _("Search apps, games, tools..."))

