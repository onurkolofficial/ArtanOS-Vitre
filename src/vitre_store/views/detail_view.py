"""
Vitre Store - Application Detail View
Comprehensive app overview, screenshot showcase, ratings, and animated install/remove controls.
"""

from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QFrame, QGridLayout, QProgressBar, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize, QUrl
from PySide6.QtGui import QColor, QCursor, QDesktopServices

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_store.core.models import AppItem


class AppDetailView(QScrollArea):
    """
    Rich application details page.
    """
    install_requested = Signal(object)    # (AppItem)
    uninstall_requested = Signal(object)  # (AppItem)
    launch_requested = Signal(object)     # (AppItem)

    def __init__(self, app: Optional[AppItem] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("appDetailView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QScrollArea#appDetailView { background: transparent; border: none; }")
        self.viewport().setAutoFillBackground(False)
        self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.viewport().setStyleSheet("background: transparent;")

        self._app: Optional[AppItem] = None

        self._init_ui()
        if app is not None:
            self.set_app(app)

    def _init_ui(self):
        self.container = QWidget(self)
        self.container.setObjectName("detailContainer")
        self.container.setStyleSheet("QWidget#detailContainer { background: transparent; }")

        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(24, 20, 24, 24)
        self.layout.setSpacing(18)
        self.layout.setAlignment(Qt.AlignTop)

        self.setWidget(self.container)

    def set_app(self, app: AppItem):
        self._app = app
        self._build_content()
        self.update_theme(self.theme)

    def _build_content(self):
        if not self._app:
            return

        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        app = self._app

        # 1. Header Card (Icon, Title, Dev, Category, Actions)
        header_card = QFrame(self.container)
        header_card.setObjectName("detailHeaderCard")
        header_layout = QHBoxLayout(header_card)
        header_layout.setContentsMargins(18, 18, 18, 18)
        header_layout.setSpacing(18)

        # Big Icon
        self.icon_lbl = QLabel(header_card)
        self.icon_lbl.setFixedSize(72, 72)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(self.icon_lbl)

        # Title & Meta
        title_col = QVBoxLayout()
        title_col.setSpacing(4)

        self.title_lbl = QLabel(app.name, header_card)
        self.title_lbl.setObjectName("detailTitle")
        title_col.addWidget(self.title_lbl)

        self.dev_lbl = QLabel(f"{app.developer} • {app.category.title}", header_card)
        self.dev_lbl.setObjectName("detailDev")
        title_col.addWidget(self.dev_lbl)

        # Version Pill
        ver_lbl = QLabel(f"v{app.version}  •  {app.size_str}", header_card)
        ver_lbl.setObjectName("detailVersion")
        title_col.addWidget(ver_lbl)

        header_layout.addLayout(title_col, 1)

        # Action Buttons Box
        action_box = QVBoxLayout()
        action_box.setSpacing(6)
        action_box.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.btn_main_action = QPushButton(header_card)
        self.btn_main_action.setObjectName("btnMainAction")
        self.btn_main_action.setFixedSize(110, 36)
        self.btn_main_action.setCursor(Qt.PointingHandCursor)

        if app.is_installed:
            self.btn_main_action.setText(_("Open"))
            self.btn_main_action.clicked.connect(lambda: self.launch_requested.emit(self._app))
            action_box.addWidget(self.btn_main_action)

            # Secondary Uninstall button
            self.btn_uninstall = QPushButton(_("Uninstall"), header_card)
            self.btn_uninstall.setObjectName("btnUninstall")
            self.btn_uninstall.setFixedSize(110, 30)
            self.btn_uninstall.setCursor(Qt.PointingHandCursor)
            self.btn_uninstall.clicked.connect(lambda: self.uninstall_requested.emit(self._app))
            action_box.addWidget(self.btn_uninstall)
        else:
            self.btn_main_action.setText(_("Install"))
            self.btn_main_action.clicked.connect(lambda: self.install_requested.emit(self._app))
            action_box.addWidget(self.btn_main_action)

        header_layout.addLayout(action_box)
        self.layout.addWidget(header_card)

        # Progress bar (Hidden by default)
        self.progress_bar = QProgressBar(self.container)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.hide()
        self.layout.addWidget(self.progress_bar)

        self.progress_status_lbl = QLabel(self.container)
        self.progress_status_lbl.setObjectName("progressStatusLbl")
        self.progress_status_lbl.hide()
        self.layout.addWidget(self.progress_status_lbl)

        # 2. Metric Pills Row (Rating, Downloads, Size, License)
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        def add_metric(title: str, val: str, icon_name: str = ""):
            card = QFrame(self.container)
            card.setObjectName("metricCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 10, 14, 10)
            cl.setSpacing(4)
            cl.setAlignment(Qt.AlignCenter)

            val_row = QHBoxLayout()
            val_row.setContentsMargins(0, 0, 0, 0)
            val_row.setSpacing(6)
            val_row.setAlignment(Qt.AlignCenter)

            if icon_name:
                ic_lbl = QLabel(card)
                ic_lbl.setFixedSize(16, 16)
                ic_lbl.setAlignment(Qt.AlignCenter)
                ic_col = "#f59e0b" if icon_name == "star" else ("#0284c7" if is_light else "#38bdf8")
                ic_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, ic_col, 15))
                val_row.addWidget(ic_lbl)

            vl = QLabel(val, card)
            vl.setObjectName("metricVal")
            val_row.addWidget(vl)
            cl.addLayout(val_row)

            tl = QLabel(title, card)
            tl.setObjectName("metricTitle")
            tl.setAlignment(Qt.AlignCenter)
            cl.addWidget(tl)
            metrics_row.addWidget(card)

        add_metric(_("Rating"), f"{app.rating:.1f} ({app.reviews_count:,})", "star")
        add_metric(_("Downloads"), app.downloads, "download")
        add_metric(_("Download Size"), app.size_str, "package")
        add_metric(_("License"), app.license, "shield")
        self.layout.addLayout(metrics_row)

        # 3. Screenshot Preview Carousel / Gallery
        self.layout.addWidget(self._create_subheading(_("Screenshots & Previews")))
        screenshots_box = QHBoxLayout()
        screenshots_box.setSpacing(12)

        for i in range(2):
            ss_card = QFrame(self.container)
            ss_card.setObjectName("screenshotCard")
            ss_card.setFixedHeight(180)
            sl = QVBoxLayout(ss_card)
            sl.setAlignment(Qt.AlignCenter)
            
            icon_prev = QLabel(ss_card)
            icon_prev.setPixmap(SvgIconHelper.pixmap(app.icon, "#38bdf8", 48))
            icon_prev.setAlignment(Qt.AlignCenter)
            sl.addWidget(icon_prev)

            prev_lbl = QLabel(f"{app.name} - {_('Preview')} #{i+1}", ss_card)
            prev_lbl.setStyleSheet("color: rgba(255,255,255,0.6); font-size: 11.5px; font-weight: 500;")
            prev_lbl.setAlignment(Qt.AlignCenter)
            sl.addWidget(prev_lbl)

            screenshots_box.addWidget(ss_card)

        self.layout.addLayout(screenshots_box)

        # 4. Description & Overview
        self.layout.addWidget(self._create_subheading(_("About this app")))
        desc_lbl = QLabel(f"{app.summary}\n\n{app.description}", self.container)
        desc_lbl.setObjectName("detailDesc")
        desc_lbl.setWordWrap(True)
        self.layout.addWidget(desc_lbl)

        # 5. Technical Specifications Grid
        self.layout.addWidget(self._create_subheading(_("Information")))
        info_grid = QGridLayout()
        info_grid.setSpacing(10)
        info_grid.setColumnStretch(1, 1)

        row = 0
        def add_info_row(k: str, v: str):
            nonlocal row
            kl = QLabel(k)
            kl.setObjectName("infoKey")
            vl = QLabel(v)
            vl.setObjectName("infoVal")
            info_grid.addWidget(kl, row, 0)
            info_grid.addWidget(vl, row, 1)
            row += 1

        add_info_row(_("Developer:"), app.developer)
        add_info_row(_("Category:"), app.category.title)
        add_info_row(_("Version:"), app.version)
        add_info_row(_("Package:"), app.package_name or app.id)
        source_val = _("Debian APT (.deb)") if getattr(app, "source", "") == "Debian APT (.deb)" else getattr(app, "source", "Debian APT (.deb)")
        add_info_row(_("Source:"), source_val)
        add_info_row(_("Website:"), app.website)

        self.layout.addLayout(info_grid)
        self.layout.addStretch(1)

    def _create_subheading(self, text: str) -> QLabel:
        lbl = QLabel(text, self.container)
        lbl.setObjectName("detailSubheading")
        return lbl

    def set_progress(self, percent: int, status_text: str):
        if hasattr(self, "progress_bar"):
            self.progress_bar.show()
            self.progress_bar.setValue(percent)
        if hasattr(self, "progress_status_lbl"):
            self.progress_status_lbl.show()
            self.progress_status_lbl.setText(status_text)
        if percent >= 100:
            self.progress_bar.hide()
            self.progress_status_lbl.hide()
            self._build_content()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        if not self._app:
            return

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        card_bg = "rgba(0, 0, 0, 0.03)" if is_light else "rgba(255, 255, 255, 0.04)"
        card_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        text_col = "#0f172a" if is_light else "#ffffff"
        sub_col = "#64748b" if is_light else "#94a3b8"
        icon_col = "#0284c7" if is_light else "#38bdf8"

        self.setStyleSheet(f"""
            QFrame#detailHeaderCard, QFrame#metricCard, QFrame#screenshotCard {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 10px;
            }}
            QLabel#detailTitle {{
                font-size: 18px;
                font-weight: 800;
                color: {text_col};
            }}
            QLabel#detailDev, QLabel#detailVersion {{
                font-size: 12px;
                color: {sub_col};
            }}
            QLabel#detailSubheading {{
                font-size: 14.5px;
                font-weight: 700;
                color: {text_col};
                margin-top: 6px;
            }}
            QLabel#detailDesc {{
                font-size: 13px;
                line-height: 1.5;
                color: {text_col};
            }}
            QLabel#metricVal {{
                font-size: 13px;
                font-weight: 700;
                color: {text_col};
            }}
            QLabel#metricTitle {{
                font-size: 11px;
                color: {sub_col};
            }}
            QLabel#infoKey {{
                font-size: 12.5px;
                font-weight: 600;
                color: {sub_col};
            }}
            QLabel#infoVal {{
                font-size: 12.5px;
                color: {text_col};
            }}
            QPushButton#btnMainAction {{
                background: #0284c7 if {str(is_light).lower()} else #38bdf8;
                color: #ffffff;
                border: none;
                border-radius: 7px;
                font-size: 12.5px;
                font-weight: 700;
            }}
            QPushButton#btnMainAction:hover {{
                background: #0369a1 if {str(is_light).lower()} else #7dd3fc;
            }}
            QPushButton#btnUninstall {{
                background: rgba(239, 68, 68, 0.15);
                border: 1px solid rgba(239, 68, 68, 0.35);
                color: #ef4444;
                border-radius: 6px;
                font-size: 11.5px;
                font-weight: 600;
            }}
            QPushButton#btnUninstall:hover {{
                background: rgba(239, 68, 68, 0.30);
            }}
            QProgressBar {{
                background: rgba(255, 255, 255, 0.10);
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: #38bdf8;
                border-radius: 3px;
            }}
            QLabel#progressStatusLbl {{
                color: #38bdf8;
                font-size: 11.5px;
                font-weight: 600;
            }}
        """)

        if hasattr(self, "icon_lbl") and self.icon_lbl:
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self._app.icon, icon_col, 64))
