from typing import Optional, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QProgressBar, QSizePolicy, QLineEdit
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QPainter, QColor, QCursor, QFont, QLinearGradient

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_store.models import AppItem


class AppGridCard(QFrame):
    """
    Medium/Large card widget for grid presentations in Store.
    Supports responsive width adjustment while maintaining fixed height.
    """
    card_clicked = Signal(object)      # (AppItem)
    action_clicked = Signal(object)    # (AppItem)

    def __init__(self, app: AppItem, theme=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("appGridCard")
        self.setFixedHeight(204)
        self.setMinimumWidth(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignTop)

        # 1. App Icon Badge (squircle tile)
        self.icon_badge = QFrame(self)
        self.icon_badge.setObjectName("cardIconBadge")
        self.icon_badge.setFixedSize(54, 54)
        badge_layout = QVBoxLayout(self.icon_badge)
        badge_layout.setContentsMargins(0, 0, 0, 0)
        badge_layout.setAlignment(Qt.AlignCenter)

        self.icon_lbl = QLabel(self.icon_badge)
        self.icon_lbl.setFixedSize(34, 34)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        badge_layout.addWidget(self.icon_lbl)

        layout.addWidget(self.icon_badge, 0, Qt.AlignCenter)

        # 2. App Name
        self.name_lbl = QLabel(self.app.name, self)
        self.name_lbl.setObjectName("cardAppName")
        self.name_lbl.setAlignment(Qt.AlignCenter)
        self.name_lbl.setWordWrap(True)
        self.name_lbl.setMaximumHeight(36)
        layout.addWidget(self.name_lbl)

        # 3. Developer / Category
        self.dev_lbl = QLabel(self.app.developer, self)
        self.dev_lbl.setObjectName("cardAppDev")
        self.dev_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.dev_lbl)

        # 4. Rating and Downloads Row
        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(4)
        meta_row.setAlignment(Qt.AlignCenter)

        star_lbl = QLabel("★", self)
        star_lbl.setStyleSheet("color: #f59e0b; font-size: 11px;")
        meta_row.addWidget(star_lbl)

        rating_val = QLabel(f"{self.app.rating:.1f}", self)
        rating_val.setObjectName("cardAppRating")
        meta_row.addWidget(rating_val)

        dot = QLabel("•", self)
        dot.setStyleSheet("color: rgba(255,255,255,0.3); font-size: 9px;")
        meta_row.addWidget(dot)

        dl_val = QLabel(self.app.downloads, self)
        dl_val.setObjectName("cardAppDl")
        meta_row.addWidget(dl_val)

        layout.addLayout(meta_row)
        layout.addStretch(1)

        # 5. Action Button
        btn_text = _("Open") if self.app.is_installed else _("Install")
        self.action_btn = QPushButton(btn_text, self)
        self.action_btn.setObjectName("cardActionBtn")
        self.action_btn.setFixedHeight(26)
        self.action_btn.setCursor(Qt.PointingHandCursor)
        self.action_btn.clicked.connect(lambda: self.action_clicked.emit(self.app))
        layout.addWidget(self.action_btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.card_clicked.emit(self.app)
            event.accept()
            return
        super().mousePressEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        card_bg = "rgba(0, 0, 0, 0.03)" if is_light else "rgba(255, 255, 255, 0.04)"
        card_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        card_hover_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"
        card_hover_border = "rgba(0, 0, 0, 0.16)" if is_light else "rgba(56, 189, 248, 0.40)"
        badge_bg = "rgba(2, 132, 199, 0.10)" if is_light else "rgba(56, 189, 248, 0.12)"
        badge_border = "rgba(2, 132, 199, 0.22)" if is_light else "rgba(56, 189, 248, 0.25)"
        name_col = "#0f172a" if is_light else "#ffffff"
        sub_col = "#64748b" if is_light else "#94a3b8"
        icon_col = "#0284c7" if is_light else "#38bdf8"

        btn_bg = "rgba(2, 132, 199, 0.15)" if is_light else "rgba(56, 189, 248, 0.15)"
        btn_border = "rgba(2, 132, 199, 0.35)" if is_light else "rgba(56, 189, 248, 0.35)"
        btn_text = "#0284c7" if is_light else "#38bdf8"

        self.setStyleSheet(f"""
            QFrame#appGridCard {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 12px;
            }}
            QFrame#appGridCard:hover {{
                background: {card_hover_bg};
                border: 1px solid {card_hover_border};
            }}
            QFrame#cardIconBadge {{
                background: {badge_bg};
                border: 1px solid {badge_border};
                border-radius: 14px;
            }}
            QLabel#cardAppName {{
                font-size: 12.5px;
                font-weight: 700;
                color: {name_col};
            }}
            QLabel#cardAppDev {{
                font-size: 10.5px;
                color: {sub_col};
            }}
            QLabel#cardAppRating, QLabel#cardAppDl {{
                font-size: 11px;
                color: {sub_col};
                font-weight: 600;
            }}
            QPushButton#cardActionBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                color: {btn_text};
                font-size: 11.5px;
                font-weight: 700;
            }}
            QPushButton#cardActionBtn:hover {{
                background: rgba(56, 189, 248, 0.35);
                border-color: #38bdf8;
            }}
        """)

        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.app.icon, icon_col, 34))


class AppListRow(QFrame):
    """
    Horizontal list row widget for apps (Installed, Updates, or Category list).
    """
    row_clicked = Signal(object)
    action_clicked = Signal(object)

    def __init__(self, app: AppItem, action_label: Optional[str] = None, is_danger: bool = False, theme=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.action_label = action_label or (_("Open") if app.is_installed else _("Install"))
        self.is_danger = is_danger
        self.theme = theme
        self.setObjectName("appListRow")
        self.setFixedHeight(64)
        self.setCursor(Qt.PointingHandCursor)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(14)

        # 1. Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(40, 40)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.icon_lbl)

        # 2. Text Column (Name + Summary)
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        text_col.setAlignment(Qt.AlignVCenter)

        self.name_lbl = QLabel(self.app.name, self)
        self.name_lbl.setObjectName("rowAppName")
        text_col.addWidget(self.name_lbl)

        self.summary_lbl = QLabel(self.app.summary, self)
        self.summary_lbl.setObjectName("rowAppSummary")
        text_col.addWidget(self.summary_lbl)
        layout.addLayout(text_col, 1)

        # 3. Category & Size Pill
        meta_col = QVBoxLayout()
        meta_col.setSpacing(2)
        meta_col.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        cat_lbl = QLabel(self.app.category.title, self)
        cat_lbl.setObjectName("rowCategory")
        meta_col.addWidget(cat_lbl, 0, Qt.AlignRight)

        size_lbl = QLabel(self.app.size_str, self)
        size_lbl.setObjectName("rowSize")
        meta_col.addWidget(size_lbl, 0, Qt.AlignRight)
        layout.addLayout(meta_col)

        # 4. Action Button
        self.action_btn = QPushButton(self.action_label, self)
        self.action_btn.setObjectName("rowActionBtn")
        self.action_btn.setFixedSize(84, 30)
        self.action_btn.setCursor(Qt.PointingHandCursor)
        self.action_btn.clicked.connect(lambda: self.action_clicked.emit(self.app))
        layout.addWidget(self.action_btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.row_clicked.emit(self.app)
            event.accept()
            return
        super().mousePressEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        row_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.03)"
        row_border = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.06)"
        row_hover_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.07)"
        name_col = "#0f172a" if is_light else "#ffffff"
        sum_col = "#64748b" if is_light else "#94a3b8"
        icon_col = "#0284c7" if is_light else "#38bdf8"

        if self.is_danger:
            btn_bg = "rgba(239, 68, 68, 0.15)"
            btn_border = "rgba(239, 68, 68, 0.35)"
            btn_col = "#ef4444"
        else:
            btn_bg = "rgba(2, 132, 199, 0.15)" if is_light else "rgba(56, 189, 248, 0.15)"
            btn_border = "rgba(2, 132, 199, 0.35)" if is_light else "rgba(56, 189, 248, 0.35)"
            btn_col = "#0284c7" if is_light else "#38bdf8"

        self.setStyleSheet(f"""
            QFrame#appListRow {{
                background: {row_bg};
                border: 1px solid {row_border};
                border-radius: 8px;
            }}
            QFrame#appListRow:hover {{
                background: {row_hover_bg};
                border-color: rgba(56, 189, 248, 0.30);
            }}
            QLabel#rowAppName {{
                font-size: 13px;
                font-weight: 700;
                color: {name_col};
            }}
            QLabel#rowAppSummary {{
                font-size: 11px;
                color: {sum_col};
            }}
            QLabel#rowCategory {{
                font-size: 11px;
                font-weight: 600;
                color: {name_col};
            }}
            QLabel#rowSize {{
                font-size: 10.5px;
                color: {sum_col};
            }}
            QPushButton#rowActionBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                color: {btn_col};
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton#rowActionBtn:hover {{
                background: rgba(56, 189, 248, 0.30);
                border-color: #38bdf8;
            }}
        """)

        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.app.icon, icon_col, 36))


class HeroBannerCard(QFrame):
    """
    Large banner highlighting a featured application on Discover tab.
    """
    banner_clicked = Signal(object)

    def __init__(self, app: AppItem, theme=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("heroBannerCard")
        self.setFixedHeight(170)
        self.setCursor(Qt.PointingHandCursor)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(20)

        # Left Column: Badge, Title, Summary, Action
        text_col = QVBoxLayout()
        text_col.setSpacing(6)

        feat_badge = QLabel(_("FEATURED APPLICATION"), self)
        feat_badge.setObjectName("heroBadge")
        self.feat_badge = feat_badge
        text_col.addWidget(feat_badge)

        title_lbl = QLabel(self.app.name, self)
        title_lbl.setObjectName("heroTitle")
        text_col.addWidget(title_lbl)

        sum_lbl = QLabel(self.app.summary, self)
        sum_lbl.setObjectName("heroSummary")
        sum_lbl.setWordWrap(True)
        sum_lbl.setMaximumWidth(420)
        text_col.addWidget(sum_lbl)

        text_col.addStretch(1)
        layout.addLayout(text_col, 1)

        # Right Column: Big Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(96, 96)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.icon_lbl)

    def retranslate_ui(self):
        if hasattr(self, "feat_badge") and self.feat_badge:
            self.feat_badge.setText(_("FEATURED APPLICATION"))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.banner_clicked.emit(self.app)
            event.accept()
            return
        super().mousePressEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(2, 132, 199, 0.18), stop:1 rgba(99, 102, 241, 0.12))" if is_light else "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(56, 189, 248, 0.22), stop:1 rgba(147, 51, 234, 0.18))"
        border = "rgba(56, 189, 248, 0.40)"
        title_col = "#0f172a" if is_light else "#ffffff"
        sum_col = "#334155" if is_light else "#cbd5e1"
        badge_col = "#0284c7" if is_light else "#38bdf8"

        self.setStyleSheet(f"""
            QFrame#heroBannerCard {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 12px;
            }}
            QLabel#heroBadge {{
                font-size: 10px;
                font-weight: 800;
                letter-spacing: 1px;
                color: {badge_col};
            }}
            QLabel#heroTitle {{
                font-size: 20px;
                font-weight: 800;
                color: {title_col};
            }}
            QLabel#heroSummary {{
                font-size: 12.5px;
                color: {sum_col};
            }}
        """)

        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.app.icon, badge_col, 84))


class FixedSearchHeader(QFrame):
    """
    Pinned, full-width top search bar header for Store views (Discover and Category).
    Remains stationary at the top while content scrolls underneath.
    """
    search_changed = Signal(str)
    search_submitted = Signal(str)

    def __init__(self, placeholder: str = "", theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("fixedSearchHeader")
        self.setFixedHeight(54)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 8, 18, 8)
        layout.setSpacing(10)

        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("topFixedSearchInput")
        self.search_input.setPlaceholderText(placeholder or _("Search apps, games, tools..."))
        self.search_input.setFixedHeight(36)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search_input.textChanged.connect(self.search_changed.emit)
        self.search_input.returnPressed.connect(lambda: self.search_submitted.emit(self.search_input.text()))
        
        # Add search icon action
        self.search_action = self.search_input.addAction(
            SvgIconHelper.fixed_icon("search", "#94a3b8", 14),
            QLineEdit.LeadingPosition
        )

        layout.addWidget(self.search_input)
        self.update_theme(self.theme)

    def text(self) -> str:
        return self.search_input.text()

    def setText(self, text: str):
        self.search_input.setText(text)

    def clear(self):
        self.search_input.clear()

    def retranslate_ui(self, placeholder: Optional[str] = None):
        self.search_input.setPlaceholderText(placeholder or _("Search apps, games, tools..."))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        hdr_bg = "rgba(0, 0, 0, 0.02)" if is_light else "rgba(255, 255, 255, 0.02)"
        hdr_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        input_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.05)"
        input_border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
        text_col = "#0f172a" if is_light else "#ffffff"
        focus_border = "#0284c7" if is_light else "#38bdf8"
        focus_bg = "rgba(2, 132, 199, 0.06)" if is_light else "rgba(56, 189, 248, 0.08)"

        placeholder_col = "#475569" if is_light else "rgba(255, 255, 255, 0.45)"
        icon_col = "#475569" if is_light else "#94a3b8"
        if hasattr(self, "search_action") and self.search_action:
            self.search_action.setIcon(SvgIconHelper.fixed_icon("search", icon_col, 14))

        self.setStyleSheet(f"""
            QFrame#fixedSearchHeader {{
                background: {hdr_bg};
                border-bottom: 1px solid {hdr_border};
            }}
            QLineEdit#topFixedSearchInput {{
                background: {input_bg};
                border: 1px solid {input_border};
                border-radius: 8px;
                padding: 2px 12px 2px 8px;
                color: {text_col};
                font-size: 13px;
                font-weight: 500;
                placeholder-text-color: {placeholder_col};
            }}
            QLineEdit#topFixedSearchInput:hover {{
                border-color: rgba(56, 189, 248, 0.35);
            }}
            QLineEdit#topFixedSearchInput:focus {{
                border: 1px solid {focus_border};
                background: {focus_bg};
            }}
        """)
