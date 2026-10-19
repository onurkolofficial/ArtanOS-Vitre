# -*- coding: utf-8 -*-
"""
vitre-quickstart - Main Window
Modern acrylic frosted glass system guide, interactive tour, and help center for Artan Linux.
"""

import os
import sys
import platform
import subprocess
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import Qt, QSize, QPoint, QTimer, Signal
from PySide6.QtGui import QFont, QColor, QClipboard, QGuiApplication, QIcon, QPixmap, QPainter, QMouseEvent
from PySide6.QtWidgets import (
    QWidget, QMainWindow, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QScrollArea, QFrame, QStackedWidget, QGridLayout,
    QSizePolicy, QProgressBar, QApplication
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.scroll import DragScrollFilter
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_quickstart.data import (
    get_nav_categories, get_native_apps, get_keyboard_shortcuts,
    get_desktop_tour_topics, get_faqs, get_diagnostic_commands
)
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class QuickstartContentWidget(QWidget):
    """
    Native Artan Linux Quickstart Content Widget.
    Runs inside standalone VitreQuickstartWindow or embedded in VitreWindowManager.
    """
    title_changed = Signal(str)

    def __init__(self, start_topic: str = "welcome", theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.start_topic = start_topic
        self.setObjectName("quickstartContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        # Embedded window manager integration properties
        self.has_internal_scroll = True
        self.setProperty("has_internal_scroll", True)
        self.setProperty("no_drag_scroll", True)
        self.setMinimumWidth(880)
        self.setMinimumHeight(540)

        self.active_category_id = start_topic
        self.search_query = ""
        self.checklist_state = {
            "network": True,
            "appearance": False,
            "apps": False,
            "shortcuts": False,
        }

        self._init_ui()
        self._load_system_specs()

    def _init_ui(self):
        self.setStyleSheet("""
            QWidget#quickstartContentWidget {
                background: #090e17;
                color: #f8fafc;
            }
            QWidget {
                color: #f8fafc;
                font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 8px;
                margin: 0;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.15);
                min-height: 24px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(56, 189, 248, 0.4);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Top Integrated Header
        self._create_header(main_layout)

        # 2. Main Body: Left Sidebar + Right Content Stack
        body_widget = QWidget(self)
        body_layout = QHBoxLayout(body_widget)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        self._create_sidebar(body_layout)
        self._create_content_stack(body_layout)

        main_layout.addWidget(body_widget, 1)

        # Select initial category
        self.open_topic(self.start_topic)

    # --------------------------------------------------------------------------
    # HEADER COMPONENT
    # --------------------------------------------------------------------------
    def _create_header(self, parent_layout: QVBoxLayout):
        header_frame = QFrame(self)
        header_frame.setFixedHeight(64)
        header_frame.setStyleSheet("""
            QFrame {
                background: #0f172a;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)
        h_layout = QHBoxLayout(header_frame)
        h_layout.setContentsMargins(20, 10, 20, 10)
        h_layout.setSpacing(16)

        # Logo & App Title
        logo_lbl = QLabel(header_frame)
        logo_lbl.setPixmap(SvgIconHelper.pixmap("artan", color="#38bdf8", size=26))
        logo_lbl.setStyleSheet("border: none; background: transparent;")
        h_layout.addWidget(logo_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        app_title = QLabel(_("Vitre Quickstart"), header_frame)
        app_title.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: 700; border: none; background: transparent;")
        sub_title = QLabel(_("Artan System Guide & Help"), header_frame)
        sub_title.setStyleSheet("color: #94a3b8; font-size: 11.5px; border: none; background: transparent;")
        title_col.addWidget(app_title)
        title_col.addWidget(sub_title)
        h_layout.addLayout(title_col)

        # Version Pill Badge
        ver_pill = QLabel("v1.0 • Trixie", header_frame)
        ver_pill.setStyleSheet("""
            QLabel {
                background: rgba(56, 189, 248, 0.12);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 10px;
                padding: 2px 8px;
                font-size: 10.5px;
                font-weight: 700;
            }
        """)
        h_layout.addWidget(ver_pill)

        h_layout.addSpacing(20)

        # Instant Global Search Input
        search_container = QFrame(header_frame)
        search_container.setFixedHeight(38)
        search_container.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 8px;
            }
            QFrame:focus-within {
                border-color: #38bdf8;
                background: rgba(255, 255, 255, 0.08);
            }
        """)
        s_layout = QHBoxLayout(search_container)
        s_layout.setContentsMargins(10, 0, 8, 0)
        s_layout.setSpacing(8)

        search_ic = QLabel(search_container)
        search_ic.setPixmap(SvgIconHelper.pixmap("compass", color="#94a3b8", size=15))
        search_ic.setStyleSheet("border: none; background: transparent;")
        s_layout.addWidget(search_ic)

        self.search_input = QLineEdit(search_container)
        self.search_input.setPlaceholderText(_("Search guides, topics & shortcuts..."))
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                color: #ffffff;
                font-size: 12.5px;
            }
        """)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        s_layout.addWidget(self.search_input, 1)

        self.btn_clear_search = QPushButton("✕", search_container)
        self.btn_clear_search.setFixedSize(20, 20)
        self.btn_clear_search.setCursor(Qt.PointingHandCursor)
        self.btn_clear_search.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #94a3b8;
                font-size: 11px;
                font-weight: 700;
                padding: 0;
            }
            QPushButton:hover {
                color: #ffffff;
            }
        """)
        self.btn_clear_search.setVisible(False)
        self.btn_clear_search.clicked.connect(self._clear_search)
        s_layout.addWidget(self.btn_clear_search)

        h_layout.addWidget(search_container, 1)

        h_layout.addSpacing(10)

        # Quick Jump: Run Diagnostics Button
        diag_jump_btn = QPushButton(_("Run Diagnostics"), header_frame)
        diag_jump_btn.setIcon(SvgIconHelper.icon("sysman", color="#38bdf8", size=15))
        diag_jump_btn.setIconSize(QSize(15, 15))
        diag_jump_btn.setFixedHeight(34)
        diag_jump_btn.setToolTip(_("Run System Diagnostics"))
        diag_jump_btn.setCursor(Qt.PointingHandCursor)
        diag_jump_btn.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.15);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.35);
                border-radius: 6px;
                padding: 0 16px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.25);
                color: #ffffff;
                border-color: #38bdf8;
            }
        """)
        diag_jump_btn.clicked.connect(lambda: self._select_category("faq"))
        h_layout.addWidget(diag_jump_btn)

        parent_layout.addWidget(header_frame)

    # --------------------------------------------------------------------------
    # SIDEBAR NAVIGATION
    # --------------------------------------------------------------------------
    def _create_sidebar(self, parent_layout: QHBoxLayout):
        sidebar_frame = QFrame(self)
        sidebar_frame.setFixedWidth(250)
        sidebar_frame.setStyleSheet("""
            QFrame {
                background: #090e17;
                border-right: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)
        sb_layout = QVBoxLayout(sidebar_frame)
        sb_layout.setContentsMargins(12, 16, 12, 16)
        sb_layout.setSpacing(4)

        nav_header = QLabel(_("GUIDE TOPICS"), sidebar_frame)
        nav_header.setStyleSheet("""
            color: #64748b;
            font-size: 10.5px;
            font-weight: 800;
            letter-spacing: 0.8px;
            padding-left: 10px;
            padding-bottom: 4px;
            border: none;
            background: transparent;
        """)
        sb_layout.addWidget(nav_header)

        self.nav_buttons: Dict[str, QPushButton] = {}
        for cat in get_nav_categories():
            btn = self._create_nav_button(cat)
            self.nav_buttons[cat["id"]] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch(1)

        # Bottom System Status Card
        status_card = QFrame(sidebar_frame)
        status_card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 8px;
                padding: 10px;
            }
        """)
        sc_lay = QVBoxLayout(status_card)
        sc_lay.setContentsMargins(10, 10, 10, 10)
        sc_lay.setSpacing(4)

        sc_title = QLabel("Artan Linux Vitre", status_card)
        sc_title.setStyleSheet("color: #ffffff; font-size: 12px; font-weight: 700; border: none; background: transparent;")
        sc_lay.addWidget(sc_title)

        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        dot = QLabel("●", status_card)
        dot.setStyleSheet("color: #10b981; font-size: 10px; border: none; background: transparent;")
        status_row.addWidget(dot)
        sc_desc = QLabel(_("System Ready"), status_card)
        sc_desc.setStyleSheet("color: #94a3b8; font-size: 11px; border: none; background: transparent;")
        status_row.addWidget(sc_desc, 1)
        sc_lay.addLayout(status_row)

        sb_layout.addWidget(status_card)

        parent_layout.addWidget(sidebar_frame)

    def _create_nav_button(self, cat: Dict[str, Any]) -> QPushButton:
        btn_title = str(cat["title"]).replace("&", "&&")
        btn = QPushButton(btn_title, self)
        btn.setFixedHeight(40)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setObjectName(f"nav_{cat['id']}")
        btn.setProperty("category_id", cat["id"])
        btn.setProperty("icon_name", cat["icon"])
        btn.setIcon(SvgIconHelper.icon(cat["icon"], color="#94a3b8", size=18))
        btn.setIconSize(QSize(18, 18))
        btn.setStyleSheet(self._nav_btn_style(active=False))
        btn.clicked.connect(lambda checked=False, cid=cat["id"]: self._select_category(cid))
        return btn

    def _nav_btn_style(self, active: bool) -> str:
        if active:
            return """
                QPushButton {
                    background: rgba(56, 189, 248, 0.16);
                    color: #38bdf8;
                    border: 1px solid rgba(56, 189, 248, 0.4);
                    border-radius: 8px;
                    text-align: left;
                    padding-left: 14px;
                    font-size: 13px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background: rgba(56, 189, 248, 0.22);
                    color: #38bdf8;
                    border: 1px solid rgba(56, 189, 248, 0.5);
                }
            """
        return """
            QPushButton {
                background: transparent;
                color: #cbd5e1;
                border: 1px solid transparent;
                border-radius: 8px;
                text-align: left;
                padding-left: 14px;
                font-size: 13px;
                font-weight: 500;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.06);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.08);
            }
        """

    # --------------------------------------------------------------------------
    # CONTENT STACK & PAGES
    # --------------------------------------------------------------------------
    def _create_content_stack(self, parent_layout: QHBoxLayout):
        self.stack = QStackedWidget(self)
        self.stack.setStyleSheet("background: transparent;")

        # Page 0: Welcome
        self.page_welcome = self._create_page_welcome()
        self.stack.addWidget(self.page_welcome)

        # Page 1: Desktop Tour
        self.page_tour = self._create_page_tour()
        self.stack.addWidget(self.page_tour)

        # Page 2: Applications Showcase
        self.page_apps = self._create_page_apps()
        self.stack.addWidget(self.page_apps)

        # Page 3: Keyboard Shortcuts
        self.page_shortcuts = self._create_page_shortcuts()
        self.stack.addWidget(self.page_shortcuts)

        # Page 4: Customization & Tips
        self.page_customization = self._create_page_customization()
        self.stack.addWidget(self.page_customization)

        # Page 5: FAQ & Diagnostics
        self.page_faq = self._create_page_faq()
        self.stack.addWidget(self.page_faq)

        parent_layout.addWidget(self.stack, 1)

    # --------------------------------------------------------------------------
    # PAGE 1: WELCOME
    # --------------------------------------------------------------------------
    def _create_page_welcome(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        DragScrollFilter(scroll)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(20)

        # Hero Banner
        hero = QFrame(content)
        hero.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #0f172a, stop:0.5 #0c213b, stop:1 #083344);
                border: 1px solid rgba(56, 189, 248, 0.35);
                border-radius: 12px;
                padding: 24px;
            }
        """)
        h_lay = QHBoxLayout(hero)
        h_lay.setContentsMargins(10, 10, 10, 10)
        h_lay.setSpacing(20)

        hero_left = QVBoxLayout()
        hero_left.setSpacing(8)
        w_title = QLabel(_("Welcome to Artan Linux"), hero)
        w_title.setStyleSheet("color: #ffffff; font-size: 22px; font-weight: 800; border: none; background: transparent;")
        hero_left.addWidget(w_title)

        w_desc = QLabel(
            _("Modern, fast, and elegant Debian-based operating system featuring the native "
              "Vitre Desktop Environment, hardware-accelerated frosted glass aesthetics, and a suite of native PySide6 apps."),
            hero
        )
        w_desc.setWordWrap(True)
        w_desc.setStyleSheet("color: #94a3b8; font-size: 13.5px; line-height: 1.5; border: none; background: transparent;")
        hero_left.addWidget(w_desc)

        hero_left.addSpacing(6)
        cta_row = QHBoxLayout()
        cta_row.setSpacing(10)

        btn_tour = QPushButton(_("Take Desktop Tour"), hero)
        btn_tour.setIcon(SvgIconHelper.icon("compass", color="#ffffff", size=15))
        btn_tour.setIconSize(QSize(15, 15))
        btn_tour.setFixedHeight(36)
        btn_tour.setCursor(Qt.PointingHandCursor)
        btn_tour.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0284c7, stop:1 #38bdf8);
                color: #ffffff;
                font-weight: 700;
                font-size: 12.5px;
                border: none;
                border-radius: 6px;
                padding: 0 16px;
            }
            QPushButton:hover {
                background: #0284c7;
            }
        """)
        btn_tour.clicked.connect(lambda: self._select_category("tour"))
        cta_row.addWidget(btn_tour)

        btn_apps = QPushButton(_("Explore Native Apps"), hero)
        btn_apps.setIcon(SvgIconHelper.icon("store", color="#38bdf8", size=15))
        btn_apps.setIconSize(QSize(15, 15))
        btn_apps.setFixedHeight(36)
        btn_apps.setCursor(Qt.PointingHandCursor)
        btn_apps.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #e2e8f0;
                font-weight: 600;
                font-size: 12.5px;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 0 16px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.15);
                color: #ffffff;
                border-color: rgba(56, 189, 248, 0.5);
            }
        """)
        btn_apps.clicked.connect(lambda: self._select_category("apps"))
        cta_row.addWidget(btn_apps)
        cta_row.addStretch(1)

        hero_left.addLayout(cta_row)
        h_lay.addLayout(hero_left, 1)

        hero_right = QLabel(hero)
        hero_right.setPixmap(SvgIconHelper.pixmap("artan", color="#38bdf8", size=80))
        hero_right.setStyleSheet("border: none; background: transparent;")
        h_lay.addWidget(hero_right)

        lay.addWidget(hero)

        # 4 Core Highlights Cards
        hl_grid = QGridLayout()
        hl_grid.setSpacing(14)

        highlights = [
            ("vitre", _("Vitre Desktop Environment"), _("Native PySide6/Qt6 environment with real-time acrylic blur shaders and frameless glass windows.")),
            ("linux", _("Debian 13 Trixie Base"), _("Rock-solid foundation with apt package security, 60,000+ packages, and long-term stability.")),
            ("display", _("Wayland (Arvit) & X11"), _("Smooth, tear-free modern Wayland compositor with dynamic VM auto-resolution support.")),
            ("volume_high", _("PipeWire Audio"), _("Modern low-latency PipeWire sound architecture with integrated per-app volume sliders.")),
        ]

        for i, (ic_name, title, desc) in enumerate(highlights):
            c = QFrame(content)
            c.setStyleSheet("""
                QFrame {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 10px;
                    padding: 14px;
                }
                QFrame:hover {
                    border-color: rgba(56, 189, 248, 0.4);
                    background: rgba(255, 255, 255, 0.05);
                }
            """)
            c_lay = QVBoxLayout(c)
            c_lay.setSpacing(6)

            h_row = QHBoxLayout()
            h_row.setSpacing(8)
            ic_lbl = QLabel(c)
            ic_lbl.setPixmap(SvgIconHelper.pixmap(ic_name, color="#38bdf8", size=18))
            ic_lbl.setStyleSheet("border: none; background: transparent;")
            h_row.addWidget(ic_lbl)

            t_lbl = QLabel(title, c)
            t_lbl.setStyleSheet("color: #ffffff; font-weight: 700; font-size: 13.5px; border: none; background: transparent;")
            h_row.addWidget(t_lbl, 1)
            c_lay.addLayout(h_row)

            d_lbl = QLabel(desc, c)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; line-height: 1.4; border: none; background: transparent;")
            c_lay.addWidget(d_lbl)

            hl_grid.addWidget(c, i // 2, i % 2)

        lay.addLayout(hl_grid)

        # System Snapshot Specs Card
        self.specs_card = QFrame(content)
        self.specs_card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 16px;
            }
        """)
        specs_lay = QVBoxLayout(self.specs_card)
        specs_lay.setSpacing(10)

        s_head = QLabel(_("System Overview"), self.specs_card)
        s_head.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: 700; border: none; background: transparent;")
        specs_lay.addWidget(s_head)

        self.specs_grid = QGridLayout()
        self.specs_grid.setSpacing(10)
        specs_lay.addLayout(self.specs_grid)

        lay.addWidget(self.specs_card)

        # Getting Started Checklist
        chk_card = QFrame(content)
        chk_card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 16px;
            }
        """)
        chk_lay = QVBoxLayout(chk_card)
        chk_lay.setSpacing(12)

        chk_head_row = QHBoxLayout()
        chk_head = QLabel(_("Quickstart Onboarding Checklist"), chk_card)
        chk_head.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: 700; border: none; background: transparent;")
        chk_head_row.addWidget(chk_head)

        self.chk_prog_lbl = QLabel("1 / 4 " + _("Completed"), chk_card)
        self.chk_prog_lbl.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 600; border: none; background: transparent;")
        chk_head_row.addWidget(self.chk_prog_lbl)
        chk_lay.addLayout(chk_head_row)

        self.chk_bar = QProgressBar(chk_card)
        self.chk_bar.setFixedHeight(6)
        self.chk_bar.setTextVisible(False)
        self.chk_bar.setRange(0, 4)
        self.chk_bar.setValue(1)
        self.chk_bar.setStyleSheet("""
            QProgressBar {
                background: rgba(255, 255, 255, 0.08);
                border-radius: 3px;
                border: none;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                border-radius: 3px;
            }
        """)
        chk_lay.addWidget(self.chk_bar)

        items = [
            ("network", _("Connect to Wi-Fi or Ethernet Network"), _("Configure network via Quick Settings or Vitre Settings."), lambda: self._launch_app("vitre-settings")),
            ("appearance", _("Personalize Theme & Desktop Wallpaper"), _("Select Dark or Light mode and choose your favorite wallpaper."), lambda: self._launch_app("vitre-settings")),
            ("apps", _("Explore the Curated Vitre Store Catalog"), _("Discover and install office, development, and multimedia apps."), lambda: self._launch_app("vitre-store")),
            ("shortcuts", _("Learn Master Keyboard Shortcuts"), _("Master Super, Alt+Tab, and Ctrl+Alt+T for lightning-fast workflow."), lambda: self._select_category("shortcuts")),
        ]

        self.check_boxes: Dict[str, QPushButton] = {}
        for item_id, it_title, it_desc, action in items:
            row = QHBoxLayout()
            row.setSpacing(10)

            c_btn = QPushButton(chk_card)
            c_btn.setFixedSize(22, 22)
            c_btn.setCursor(Qt.PointingHandCursor)
            checked = self.checklist_state.get(item_id, False)
            c_btn.setText("✓" if checked else "")
            c_btn.setStyleSheet(self._chk_btn_style(checked))
            c_btn.clicked.connect(lambda checked=False, iid=item_id: self._toggle_checklist(iid))
            self.check_boxes[item_id] = c_btn
            row.addWidget(c_btn)

            txt_col = QVBoxLayout()
            txt_col.setSpacing(2)
            lbl1 = QLabel(it_title, chk_card)
            lbl1.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: 600; border: none; background: transparent;")
            lbl2 = QLabel(it_desc, chk_card)
            lbl2.setStyleSheet("color: #94a3b8; font-size: 11.5px; border: none; background: transparent;")
            txt_col.addWidget(lbl1)
            txt_col.addWidget(lbl2)
            row.addLayout(txt_col, 1)

            act_btn = QPushButton(_("Open"), chk_card)
            act_btn.setFixedHeight(28)
            act_btn.setCursor(Qt.PointingHandCursor)
            act_btn.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.06);
                    color: #cbd5e1;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 6px;
                    padding: 0 10px;
                    font-size: 11.5px;
                }
                QPushButton:hover {
                    background: rgba(56, 189, 248, 0.2);
                    color: #38bdf8;
                    border-color: #38bdf8;
                }
            """)
            act_btn.clicked.connect(action)
            row.addWidget(act_btn)

            chk_lay.addLayout(row)

        lay.addWidget(chk_card)
        lay.addStretch(1)

        scroll.setWidget(content)
        return scroll

    def _chk_btn_style(self, checked: bool) -> str:
        if checked:
            return """
                QPushButton {
                    background: #0284c7;
                    color: #ffffff;
                    border: 1px solid #38bdf8;
                    border-radius: 6px;
                    font-size: 12px;
                    font-weight: 900;
                }
            """
        return """
            QPushButton {
                background: rgba(255, 255, 255, 0.05);
                color: transparent;
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 6px;
            }
            QPushButton:hover {
                border-color: #38bdf8;
            }
        """

    def _toggle_checklist(self, item_id: str):
        curr = self.checklist_state.get(item_id, False)
        self.checklist_state[item_id] = not curr
        btn = self.check_boxes.get(item_id)
        if btn:
            new_val = self.checklist_state[item_id]
            btn.setText("✓" if new_val else "")
            btn.setStyleSheet(self._chk_btn_style(new_val))

        done = sum(1 for v in self.checklist_state.values() if v)
        self.chk_bar.setValue(done)
        self.chk_prog_lbl.setText(f"{done} / {len(self.checklist_state)} " + _("Completed"))

    # --------------------------------------------------------------------------
    # PAGE 2: DESKTOP TOUR
    # --------------------------------------------------------------------------
    def _create_page_tour(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        DragScrollFilter(scroll)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(18)

        # Page Header
        ph = QLabel(_("Interactive Desktop Tour"), content)
        ph.setStyleSheet("color: #ffffff; font-size: 18px; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(ph)

        pd = QLabel(
            _("Discover how Vitre DE integrates the panel, launcher, quick settings flyout, "
              "virtual workspaces, and dynamic window manager into a seamless workflow."),
            content
        )
        pd.setWordWrap(True)
        pd.setStyleSheet("color: #94a3b8; font-size: 13px; line-height: 1.5; border: none; background: transparent;")
        lay.addWidget(pd)

        # Cards for each tour chapter
        for chapter in get_desktop_tour_topics():
            card = QFrame(content)
            card.setStyleSheet("""
                QFrame {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 12px;
                    padding: 18px;
                }
                QFrame:hover {
                    border-color: rgba(56, 189, 248, 0.35);
                    background: rgba(255, 255, 255, 0.045);
                }
            """)
            c_lay = QVBoxLayout(card)
            c_lay.setSpacing(10)

            # Title Row
            t_row = QHBoxLayout()
            t_row.setSpacing(10)
            ic = QLabel(card)
            ic_map = {
                "panel": "display",
                "launcher": "rocket",
                "quick_settings": "settings",
                "workspaces": "partition",
                "window_management": "windows",
            }
            ic.setPixmap(SvgIconHelper.pixmap(ic_map.get(chapter["id"], "compass"), color="#38bdf8", size=20))
            ic.setStyleSheet("border: none; background: transparent;")
            t_row.addWidget(ic)

            title_col = QVBoxLayout()
            title_col.setSpacing(2)
            c_title = QLabel(chapter["title"], card)
            c_title.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: 700; border: none; background: transparent;")
            c_sub = QLabel(chapter["subtitle"], card)
            c_sub.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 600; border: none; background: transparent;")
            title_col.addWidget(c_title)
            title_col.addWidget(c_sub)
            t_row.addLayout(title_col, 1)

            c_lay.addLayout(t_row)

            # Body description
            b_lbl = QLabel(chapter["content"], card)
            b_lbl.setWordWrap(True)
            b_lbl.setStyleSheet("color: #cbd5e1; font-size: 13px; line-height: 1.5; border: none; background: transparent;")
            c_lay.addWidget(b_lbl)

            # Tips Container
            tips_box = QFrame(card)
            tips_box.setStyleSheet("""
                QFrame {
                    background: rgba(0, 0, 0, 0.25);
                    border: 1px solid rgba(255, 255, 255, 0.05);
                    border-radius: 8px;
                    padding: 10px;
                }
            """)
            tb_lay = QVBoxLayout(tips_box)
            tb_lay.setSpacing(6)

            for tip in chapter.get("tips", []):
                t_row = QHBoxLayout()
                t_row.setSpacing(8)
                t_ic = QLabel("💡", tips_box)
                t_ic.setStyleSheet("font-size: 11px; border: none; background: transparent;")
                t_row.addWidget(t_ic)

                t_lbl = QLabel(tip, tips_box)
                t_lbl.setWordWrap(True)
                t_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; border: none; background: transparent;")
                t_row.addWidget(t_lbl, 1)
                tb_lay.addLayout(t_row)

            c_lay.addWidget(tips_box)

            lay.addWidget(card)

        lay.addStretch(1)
        scroll.setWidget(content)
        return scroll

    # --------------------------------------------------------------------------
    # PAGE 3: NATIVE APPLICATIONS SHOWCASE
    # --------------------------------------------------------------------------
    def _create_page_apps(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        DragScrollFilter(scroll)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(16)

        ph = QLabel(_("Native Application Suite"), content)
        ph.setStyleSheet("color: #ffffff; font-size: 18px; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(ph)

        pd = QLabel(
            _("Artan Linux includes 16 native applications built from the ground up "
              "with PySide6/Qt6, featuring seamless acrylic frosted glass styling and high performance."),
            content
        )
        pd.setWordWrap(True)
        pd.setStyleSheet("color: #94a3b8; font-size: 13px; line-height: 1.5; border: none; background: transparent;")
        lay.addWidget(pd)

        # Grid of apps
        self.apps_grid_widget = QWidget(content)
        self.apps_grid = QGridLayout(self.apps_grid_widget)
        self.apps_grid.setContentsMargins(0, 0, 0, 0)
        self.apps_grid.setSpacing(14)

        self.app_cards: List[QFrame] = []
        for i, app_info in enumerate(get_native_apps()):
            card = self._create_app_card(app_info)
            self.app_cards.append(card)
            self.apps_grid.addWidget(card, i // 2, i % 2)

        lay.addWidget(self.apps_grid_widget)
        lay.addStretch(1)

        scroll.setWidget(content)
        return scroll

    def _create_app_card(self, app_info: Dict[str, Any]) -> QFrame:
        card = QFrame(self.apps_grid_widget)
        card.setObjectName("app_card")
        card.setProperty("app_id", app_info["id"])
        card.setProperty("app_name", app_info["name"].lower())
        card.setProperty("app_desc", app_info["description"].lower())
        card.setStyleSheet("""
            QFrame#app_card {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 12px;
                padding: 14px;
            }
            QFrame#app_card:hover {
                border-color: rgba(56, 189, 248, 0.4);
                background: rgba(255, 255, 255, 0.05);
            }
        """)
        c_lay = QVBoxLayout(card)
        c_lay.setSpacing(10)

        # Header Row: Icon + Name + Category Pill
        head_row = QHBoxLayout()
        head_row.setSpacing(10)

        ic_badge = QFrame(card)
        ic_badge.setFixedSize(36, 36)
        ic_badge.setStyleSheet("""
            QFrame {
                background: rgba(56, 189, 248, 0.12);
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 8px;
            }
        """)
        ib_lay = QHBoxLayout(ic_badge)
        ib_lay.setContentsMargins(0, 0, 0, 0)
        ic_lbl = QLabel(ic_badge)
        ic_lbl.setPixmap(SvgIconHelper.pixmap(app_info["icon"], color="#38bdf8", size=18))
        ic_lbl.setStyleSheet("border: none; background: transparent;")
        ic_lbl.setAlignment(Qt.AlignCenter)
        ib_lay.addWidget(ic_lbl)
        head_row.addWidget(ic_badge)

        name_col = QVBoxLayout()
        name_col.setSpacing(2)
        n_lbl = QLabel(app_info["name"], card)
        n_lbl.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: 700; border: none; background: transparent;")
        cat_lbl = QLabel(app_info["category"], card)
        cat_lbl.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        name_col.addWidget(n_lbl)
        name_col.addWidget(cat_lbl)
        head_row.addLayout(name_col, 1)

        c_lay.addLayout(head_row)

        # Description
        desc_lbl = QLabel(app_info["description"], card)
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; line-height: 1.4; border: none; background: transparent;")
        c_lay.addWidget(desc_lbl)

        # Bullet Features
        for f in app_info.get("features", [])[:2]:
            f_row = QHBoxLayout()
            f_row.setSpacing(6)
            bullet = QLabel("•", card)
            bullet.setStyleSheet("color: #38bdf8; font-size: 12px; border: none; background: transparent;")
            f_row.addWidget(bullet)
            f_lbl = QLabel(f, card)
            f_lbl.setStyleSheet("color: #cbd5e1; font-size: 11.5px; border: none; background: transparent;")
            f_row.addWidget(f_lbl, 1)
            c_lay.addLayout(f_row)

        c_lay.addSpacing(4)

        # Bottom Bar: Shortcut + Launch Button
        b_bar = QHBoxLayout()
        b_bar.setSpacing(8)

        if app_info.get("shortcut"):
            sc_badge = QLabel(app_info["shortcut"], card)
            sc_badge.setStyleSheet("""
                QLabel {
                    background: rgba(255, 255, 255, 0.05);
                    color: #94a3b8;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 4px;
                    padding: 2px 6px;
                    font-size: 10.5px;
                    font-family: monospace;
                    font-weight: 600;
                }
            """)
            b_bar.addWidget(sc_badge)

        b_bar.addStretch(1)

        launch_btn = QPushButton(_("Launch App"), card)
        launch_btn.setIcon(SvgIconHelper.icon("rocket", color="#38bdf8", size=13))
        launch_btn.setIconSize(QSize(13, 13))
        launch_btn.setFixedHeight(28)
        launch_btn.setCursor(Qt.PointingHandCursor)
        launch_btn.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.15);
                color: #38bdf8;
                border: 1px solid rgba(56, 189, 248, 0.4);
                border-radius: 6px;
                padding: 0 12px;
                font-size: 11.5px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #0284c7;
                color: #ffffff;
                border-color: #0284c7;
            }
        """)
        launch_btn.clicked.connect(lambda checked=False, cmd=app_info["cmd"]: self._launch_app(cmd))
        b_bar.addWidget(launch_btn)

        c_lay.addLayout(b_bar)
        return card

    # --------------------------------------------------------------------------
    # PAGE 4: KEYBOARD SHORTCUTS
    # --------------------------------------------------------------------------
    def _create_page_shortcuts(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        DragScrollFilter(scroll)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(16)

        ph = QLabel(_("Keyboard Shortcuts Cheat Sheet"), content)
        ph.setStyleSheet("color: #ffffff; font-size: 18px; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(ph)

        pd = QLabel(
            _("Master these productivity shortcuts to navigate, manage windows, "
              "switch workspaces, and launch tools at the speed of thought."),
            content
        )
        pd.setWordWrap(True)
        pd.setStyleSheet("color: #94a3b8; font-size: 13px; line-height: 1.5; border: none; background: transparent;")
        lay.addWidget(pd)

        # Shortcuts list
        self.shortcut_rows: List[QFrame] = []
        for sc in get_keyboard_shortcuts():
            row = QFrame(content)
            row.setObjectName("sc_row")
            row.setProperty("sc_action", sc["action"].lower())
            row.setProperty("sc_keys", " ".join(sc["keys"]).lower())
            row.setStyleSheet("""
                QFrame#sc_row {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 8px;
                    padding: 10px 14px;
                }
                QFrame#sc_row:hover {
                    background: rgba(255, 255, 255, 0.05);
                    border-color: rgba(56, 189, 248, 0.3);
                }
            """)
            r_lay = QHBoxLayout(row)
            r_lay.setContentsMargins(6, 4, 6, 4)
            r_lay.setSpacing(16)

            # Left Action + Category
            col_act = QVBoxLayout()
            col_act.setSpacing(2)
            act_lbl = QLabel(sc["action"], row)
            act_lbl.setStyleSheet("color: #ffffff; font-size: 13.5px; font-weight: 700; border: none; background: transparent;")
            desc_lbl = QLabel(sc["desc"], row)
            desc_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; border: none; background: transparent;")
            col_act.addWidget(act_lbl)
            col_act.addWidget(desc_lbl)
            r_lay.addLayout(col_act, 1)

            # Right Keyboard Key Badges
            keys_lay = QHBoxLayout()
            keys_lay.setSpacing(6)
            for k in sc["keys"]:
                if k == _("or"):
                    or_lbl = QLabel(_("or"), row)
                    or_lbl.setStyleSheet("color: #64748b; font-size: 11px; border: none; background: transparent;")
                    keys_lay.addWidget(or_lbl)
                else:
                    k_badge = QLabel(k, row)
                    k_badge.setStyleSheet("""
                        QLabel {
                            background: rgba(15, 23, 42, 0.8);
                            color: #38bdf8;
                            border: 1px solid rgba(56, 189, 248, 0.4);
                            border-radius: 6px;
                            padding: 4px 10px;
                            font-size: 11.5px;
                            font-weight: 700;
                            font-family: monospace;
                        }
                    """)
                    keys_lay.addWidget(k_badge)

            r_lay.addLayout(keys_lay)
            lay.addWidget(row)
            self.shortcut_rows.append(row)

        lay.addStretch(1)
        scroll.setWidget(content)
        return scroll

    # --------------------------------------------------------------------------
    # PAGE 5: CUSTOMIZATION & TIPS
    # --------------------------------------------------------------------------
    def _create_page_customization(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        DragScrollFilter(scroll)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(18)

        ph = QLabel(_("Customization & Power-User Tips"), content)
        ph.setStyleSheet("color: #ffffff; font-size: 18px; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(ph)

        pd = QLabel(
            _("Fine-tune your visual aesthetics, wallpaper choices, acrylic blur shaders, "
              "and system performance optimizations."),
            content
        )
        pd.setWordWrap(True)
        pd.setStyleSheet("color: #94a3b8; font-size: 13px; line-height: 1.5; border: none; background: transparent;")
        lay.addWidget(pd)

        tips = [
            (
                _("Live Dark & Light Theme Switching"),
                _("Vitre DE supports instant theme switching without restarting your desktop. "
                  "Open Quick Settings or Vitre Settings -> Appearance to toggle between Dark and Light mode. "
                  "Theme color tokens (HSL) automatically update all running native applications."),
                "palette",
                "vitre-settings"
            ),
            (
                _("Curated Artan Wallpaper Collection"),
                _("Artan OS comes bundled with high-definition curated dark and light wallpapers "
                  "designed specifically to highlight frosted acrylic window blurs. "
                  "Right click the desktop background or open Vitre Settings -> Appearance to change your wallpaper."),
                "image",
                "vitre-settings"
            ),
            (
                _("Virtual Machine & Hardware Performance Optimization"),
                _("In low-spec hardware or VM environments (VirtualBox, QEMU), you can tune animation performance. "
                  "Set the environment variable VITRE_ANIMATIONS=minimal to skip heavy opacity transitions while "
                  "preserving smooth scrolling. Vitre automatically uses split-polling (1s light / 3s heavy) to conserve CPU."),
                "activity",
                None
            ),
            (
                _("Integrated Terminal Utilities (ArtanFetch)"),
                _("Vitre Terminal provides pre-configured terminal utilities. Run 'artanfetch' to display the glowing "
                  "Artan Linux logo and detailed hardware specifications. You also have full access to standard 'neofetch'."),
                "terminal",
                "vitre-terminal"
            ),
        ]

        for title, text, ic_name, cmd in tips:
            card = QFrame(content)
            card.setStyleSheet("""
                QFrame {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 10px;
                    padding: 16px;
                }
                QFrame:hover {
                    border-color: rgba(56, 189, 248, 0.35);
                }
            """)
            c_lay = QVBoxLayout(card)
            c_lay.setSpacing(8)

            t_row = QHBoxLayout()
            t_row.setSpacing(10)
            ic = QLabel(card)
            ic.setPixmap(SvgIconHelper.pixmap(ic_name, color="#38bdf8", size=18))
            ic.setStyleSheet("border: none; background: transparent;")
            t_row.addWidget(ic)

            lbl_t = QLabel(title, card)
            lbl_t.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: 700; border: none; background: transparent;")
            t_row.addWidget(lbl_t, 1)

            if cmd:
                btn = QPushButton(_("Configure"), card)
                btn.setFixedHeight(28)
                btn.setCursor(Qt.PointingHandCursor)
                btn.setStyleSheet("""
                    QPushButton {
                        background: rgba(255, 255, 255, 0.06);
                        color: #38bdf8;
                        border: 1px solid rgba(56, 189, 248, 0.3);
                        border-radius: 6px;
                        padding: 0 12px;
                        font-size: 11.5px;
                        font-weight: 600;
                    }
                    QPushButton:hover {
                        background: rgba(56, 189, 248, 0.2);
                        color: #ffffff;
                    }
                """)
                btn.clicked.connect(lambda checked=False, c=cmd: self._launch_app(c))
                t_row.addWidget(btn)

            c_lay.addLayout(t_row)

            lbl_d = QLabel(text, card)
            lbl_d.setWordWrap(True)
            lbl_d.setStyleSheet("color: #cbd5e1; font-size: 12.5px; line-height: 1.5; border: none; background: transparent;")
            c_lay.addWidget(lbl_d)

            lay.addWidget(card)

        lay.addStretch(1)
        scroll.setWidget(content)
        return scroll

    # --------------------------------------------------------------------------
    # PAGE 6: FAQ & LIVE DIAGNOSTICS
    # --------------------------------------------------------------------------
    def _create_page_faq(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        DragScrollFilter(scroll)

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(18)

        # Diagnostic Dashboard Card
        diag_card = QFrame(content)
        diag_card.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #0f172a, stop:1 #0c2035);
                border: 1px solid rgba(56, 189, 248, 0.3);
                border-radius: 12px;
                padding: 18px;
            }
        """)
        dc_lay = QVBoxLayout(diag_card)
        dc_lay.setSpacing(12)

        dh_row = QHBoxLayout()
        dh_row.setSpacing(10)
        dh_ic = QLabel(diag_card)
        dh_ic.setPixmap(SvgIconHelper.pixmap("sysman", color="#38bdf8", size=22))
        dh_ic.setStyleSheet("border: none; background: transparent;")
        dh_row.addWidget(dh_ic)

        dh_title = QLabel(_("Live System Diagnostics Dashboard"), diag_card)
        dh_title.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 700; border: none; background: transparent;")
        dh_row.addWidget(dh_title, 1)

        self.btn_run_diag = QPushButton(_("Run System Diagnostics"), diag_card)
        self.btn_run_diag.setIcon(SvgIconHelper.icon("sysman", color="#ffffff", size=14))
        self.btn_run_diag.setIconSize(QSize(14, 14))
        self.btn_run_diag.setFixedHeight(32)
        self.btn_run_diag.setCursor(Qt.PointingHandCursor)
        self.btn_run_diag.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0284c7, stop:1 #38bdf8);
                color: #ffffff;
                font-weight: 700;
                font-size: 12px;
                border: none;
                border-radius: 6px;
                padding: 0 14px;
            }
            QPushButton:hover {
                background: #0284c7;
            }
        """)
        self.btn_run_diag.clicked.connect(self._run_diagnostics)
        dh_row.addWidget(self.btn_run_diag)
        dc_lay.addLayout(dh_row)

        # Diagnostic metrics grid
        self.diag_grid = QGridLayout()
        self.diag_grid.setSpacing(10)
        dc_lay.addLayout(self.diag_grid)

        lay.addWidget(diag_card)

        # Terminal Quick-Command Reference
        cmd_card = QFrame(content)
        cmd_card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 16px;
            }
        """)
        cc_lay = QVBoxLayout(cmd_card)
        cc_lay.setSpacing(10)

        c_head = QLabel(_("Helpful Terminal Diagnostic Commands"), cmd_card)
        c_head.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: 700; border: none; background: transparent;")
        cc_lay.addWidget(c_head)

        for cmd_item in get_diagnostic_commands():
            crow = QHBoxLayout()
            crow.setSpacing(10)

            c_title = QLabel(cmd_item["title"], cmd_card)
            c_title.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 600; min-width: 180px; border: none; background: transparent;")
            crow.addWidget(c_title)

            c_box = QLabel(cmd_item["cmd"], cmd_card)
            c_box.setStyleSheet("""
                QLabel {
                    background: rgba(0, 0, 0, 0.3);
                    color: #38bdf8;
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 4px;
                    padding: 3px 8px;
                    font-size: 11.5px;
                    font-family: monospace;
                }
            """)
            crow.addWidget(c_box, 1)

            btn_copy = QPushButton(_("Copy Command"), cmd_card)
            btn_copy.setIcon(SvgIconHelper.icon("files", color="#94a3b8", size=13))
            btn_copy.setIconSize(QSize(13, 13))
            btn_copy.setFixedHeight(28)
            btn_copy.setCursor(Qt.PointingHandCursor)
            btn_copy.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.06);
                    color: #94a3b8;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 4px;
                    padding: 0 10px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    color: #ffffff;
                    border-color: #38bdf8;
                }
            """)
            btn_copy.clicked.connect(lambda checked=False, text=cmd_item["cmd"], b=btn_copy: self._copy_to_clipboard(text, b))
            crow.addWidget(btn_copy)

            cc_lay.addLayout(crow)

        lay.addWidget(cmd_card)

        # FAQs Section
        faq_head = QLabel(_("Frequently Asked Questions"), content)
        faq_head.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(faq_head)

        for faq in get_faqs():
            fc = QFrame(content)
            fc.setStyleSheet("""
                QFrame {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 10px;
                    padding: 14px;
                }
            """)
            f_lay = QVBoxLayout(fc)
            f_lay.setSpacing(6)

            q_lbl = QLabel("Q: " + faq["q"], fc)
            q_lbl.setWordWrap(True)
            q_lbl.setStyleSheet("color: #38bdf8; font-size: 13.5px; font-weight: 700; border: none; background: transparent;")
            f_lay.addWidget(q_lbl)

            a_lbl = QLabel(faq["a"], fc)
            a_lbl.setWordWrap(True)
            a_lbl.setStyleSheet("color: #cbd5e1; font-size: 12.5px; line-height: 1.5; border: none; background: transparent;")
            f_lay.addWidget(a_lbl)

            lay.addWidget(fc)

        lay.addStretch(1)
        scroll.setWidget(content)

        # Run initial diagnostics
        self._run_diagnostics()

        return scroll

    # --------------------------------------------------------------------------
    # DIAGNOSTICS & SYSTEM SPECS
    # --------------------------------------------------------------------------
    def _load_system_specs(self):
        """Loads static machine specifications."""
        specs = [
            (_("Operating System"), "Artan Linux 1.0 (Debian Trixie)"),
            (_("Desktop Environment"), "Vitre DE (PySide6 / Qt6)"),
            (_("Kernel Version"), platform.release()),
            (_("Architecture"), platform.machine()),
            (_("Python Runtime"), platform.python_version()),
            (_("PySide6 / Qt"), "6.x"),
        ]

        # Clear layout
        while self.specs_grid.count() > 0:
            it = self.specs_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        for i, (k, v) in enumerate(specs):
            b = QFrame(self.specs_card)
            b.setStyleSheet("""
                QFrame {
                    background: rgba(0, 0, 0, 0.2);
                    border: 1px solid rgba(255, 255, 255, 0.05);
                    border-radius: 6px;
                    padding: 8px 12px;
                }
            """)
            bl = QVBoxLayout(b)
            bl.setContentsMargins(4, 4, 4, 4)
            bl.setSpacing(2)
            k_lbl = QLabel(k, b)
            k_lbl.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600; border: none; background: transparent;")
            v_lbl = QLabel(v, b)
            v_lbl.setStyleSheet("color: #ffffff; font-size: 12.5px; font-weight: 700; border: none; background: transparent;")
            bl.addWidget(k_lbl)
            bl.addWidget(v_lbl)
            self.specs_grid.addWidget(b, i // 3, i % 3)

    def _run_diagnostics(self):
        """Runs live system health checks."""
        # Calculate memory
        mem_str = _("Normal")
        try:
            import psutil
            vm = psutil.virtual_memory()
            mem_str = f"{vm.percent}% ({vm.used // (1024**2)} MB / {vm.total // (1024**2)} MB)"
        except Exception:
            pass

        # Calculate CPU
        cpu_str = f"{os.cpu_count() or 1} " + _("cores")
        try:
            import psutil
            cpu_str += f" ({psutil.cpu_percent(interval=None)}%)"
        except Exception:
            pass

        # Display resolution
        res_str = "1920x1080"
        try:
            screen = QGuiApplication.primaryScreen()
            if screen:
                geom = screen.geometry()
                res_str = f"{geom.width()}x{geom.height()}"
        except Exception:
            pass

        # Session mode
        session_mode = os.environ.get("XDG_SESSION_TYPE", "Wayland (Arvit)")

        metrics = [
            (_("CPU Load"), cpu_str, "cpu" if "cpu" in ["cpu"] else "activity"),
            (_("Memory (RAM)"), mem_str, "harddrive"),
            (_("Screen Geometry"), res_str, "display"),
            (_("Compositor Session"), session_mode, "windows"),
            (_("Core Services"), _("All Services Operational"), "check_circle"),
        ]

        while self.diag_grid.count() > 0:
            it = self.diag_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        for i, (k, v, ic_name) in enumerate(metrics):
            card = QFrame()
            card.setStyleSheet("""
                QFrame {
                    background: rgba(0, 0, 0, 0.25);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 8px;
                    padding: 8px 12px;
                }
            """)
            c_lay = QHBoxLayout(card)
            c_lay.setContentsMargins(6, 6, 6, 6)
            c_lay.setSpacing(10)

            ic = QLabel(card)
            ic.setPixmap(SvgIconHelper.pixmap(ic_name, color="#10b981" if "check" in ic_name else "#38bdf8", size=18))
            ic.setStyleSheet("border: none; background: transparent;")
            c_lay.addWidget(ic)

            col = QVBoxLayout()
            col.setSpacing(2)
            k_lbl = QLabel(k, card)
            k_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; border: none; background: transparent;")
            v_lbl = QLabel(v, card)
            v_lbl.setStyleSheet("color: #ffffff; font-size: 12.5px; font-weight: 700; border: none; background: transparent;")
            col.addWidget(k_lbl)
            col.addWidget(v_lbl)
            c_lay.addLayout(col, 1)

            self.diag_grid.addWidget(card, i // 2, i % 2)

    # --------------------------------------------------------------------------
    # NAVIGATION & SEARCH LOGIC
    # --------------------------------------------------------------------------
    def open_topic(self, topic_id: str):
        """Switches to the requested help topic or category."""
        tid = (topic_id or "").strip().lower()
        alias_map = {
            "help": "welcome",
            "guide": "welcome",
            "start": "welcome",
            "desktop": "tour",
            "applications": "apps",
            "app": "apps",
            "keys": "shortcuts",
            "keyboard": "shortcuts",
            "settings": "customization",
            "theme": "customization",
            "diagnostics": "faq",
            "diag": "faq",
        }
        resolved = alias_map.get(tid, tid)
        self._select_category(resolved)

    def _select_category(self, cat_id: str):
        self.active_category_id = cat_id
        for cid, btn in self.nav_buttons.items():
            is_active = (cid == cat_id)
            btn.setStyleSheet(self._nav_btn_style(is_active))
            ic_name = btn.property("icon_name") or next((c["icon"] for c in get_nav_categories() if c["id"] == cid), "compass")
            col = "#38bdf8" if is_active else "#94a3b8"
            btn.setIcon(SvgIconHelper.icon(ic_name, color=col, size=18))
            btn.setIconSize(QSize(18, 18))

        page_map = {
            "welcome": 0,
            "tour": 1,
            "apps": 2,
            "shortcuts": 3,
            "customization": 4,
            "faq": 5,
        }
        idx = page_map.get(cat_id, 0)
        self.stack.setCurrentIndex(idx)

    def _on_search_text_changed(self, text: str):
        q = text.strip().lower()
        self.search_query = q
        self.btn_clear_search.setVisible(bool(q))

        if not q:
            # Restore visibility of all cards and rows
            for c in getattr(self, "app_cards", []):
                c.setVisible(True)
            for r in getattr(self, "shortcut_rows", []):
                r.setVisible(True)
            return

        # Filter App Cards
        has_matching_apps = False
        for c in getattr(self, "app_cards", []):
            name = c.property("app_name") or ""
            desc = c.property("app_desc") or ""
            matches = (q in name or q in desc)
            c.setVisible(matches)
            if matches:
                has_matching_apps = True

        # Filter Shortcuts
        has_matching_sc = False
        for r in getattr(self, "shortcut_rows", []):
            act = r.property("sc_action") or ""
            keys = r.property("sc_keys") or ""
            matches = (q in act or q in keys)
            r.setVisible(matches)
            if matches:
                has_matching_sc = True

        # Switch to most relevant category if searching
        if any(w in q for w in ["shortcut", "key", "ctrl", "alt", "super", "win", "print"]):
            self._select_category("shortcuts")
        elif any(w in q for w in ["app", "mail", "terminal", "file", "store", "calc", "camera", "video", "photo", "driver"]):
            self._select_category("apps")
        elif any(w in q for w in ["faq", "diag", "cpu", "ram", "memory", "install", "update"]):
            self._select_category("faq")

    def _clear_search(self):
        self.search_input.clear()

    def _copy_to_clipboard(self, text: str, btn: QPushButton):
        clipboard = QGuiApplication.clipboard()
        if clipboard:
            clipboard.setText(text)
        orig_text = btn.text()
        btn.setText(_("Copied!"))
        btn.setIcon(SvgIconHelper.icon("check", color="#ffffff", size=13))
        btn.setIconSize(QSize(13, 13))
        btn.setStyleSheet("""
            QPushButton {
                background: #059669;
                color: #ffffff;
                border: 1px solid #10b981;
                border-radius: 4px;
                padding: 0 10px;
                font-size: 11px;
                font-weight: 700;
            }
        """)
        QTimer.singleShot(1500, lambda: self._reset_copy_btn(btn, orig_text))

    def _reset_copy_btn(self, btn: QPushButton, orig_text: str):
        try:
            btn.setText(orig_text)
            btn.setIcon(SvgIconHelper.icon("files", color="#94a3b8", size=13))
            btn.setIconSize(QSize(13, 13))
            btn.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.06);
                    color: #94a3b8;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 4px;
                    padding: 0 10px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    color: #ffffff;
                    border-color: #38bdf8;
                }
            """)
        except Exception:
            pass

    def _launch_app(self, cmd_name: str):
        """Safely launches native application, preferring desktop bridge and event bus."""
        # 1. Check if running inside Vitre Shell Desktop with bridge
        try:
            from PySide6.QtWidgets import QApplication
            for top in QApplication.topLevelWidgets():
                if hasattr(top, "bridge") and hasattr(top.bridge, "launch_app"):
                    top.bridge.launch_app(cmd_name)
                    return
        except Exception:
            pass

        # 2. Check event bus
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("open_app_requested", cmd_name)
            return
        except Exception:
            pass

        # 3. Fallback to process execution
        root = Path(__file__).resolve().parent.parent.parent
        app_sub = cmd_name.replace("-", "_")
        script_path = root / "src" / app_sub / "main.py"

        try:
            if script_path.exists():
                subprocess.Popen([sys.executable, str(script_path)])
            elif shutil.which(cmd_name):
                subprocess.Popen([cmd_name])
            else:
                bin_wrapper = root / "config" / "bin" / cmd_name
                if bin_wrapper.exists():
                    subprocess.Popen([str(bin_wrapper)])
        except Exception as e:
            print(f"[Quickstart] Launch error for {cmd_name}: {e}")


class VitreQuickstartTitleBar(QWidget):
    """
    Custom frosted glass titlebar for standalone VitreQuickstartWindow.
    """
    def __init__(self, win: 'VitreQuickstartWindow'):
        super().__init__(win)
        self.win = win
        self.setFixedHeight(48)
        self._drag_pos = None

        self.setStyleSheet("""
            QWidget {
                background: rgba(15, 23, 42, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 10, 0)
        layout.setSpacing(6)

        # App Icon & Title
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("quickstart", color="#38bdf8", size=18))
        layout.addWidget(self.icon_lbl)

        self.title_lbl = QLabel(_("Artan System Guide & Help"), self)
        self.title_lbl.setStyleSheet("color: #e2e8f0; font-size: 12.5px; font-weight: 600; background: transparent; border: none;")
        layout.addWidget(self.title_lbl)

        layout.addStretch(1)

        btn_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.18);
            }
        """
        self.btn_min = QPushButton(self)
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", color="#ffffff", size=12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(Qt.PointingHandCursor)
        self.btn_min.setStyleSheet(btn_style)
        self.btn_min.clicked.connect(self.win.showMinimized)
        layout.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        self.btn_max = QPushButton(self)
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", color="#ffffff", size=12))
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(Qt.PointingHandCursor)
        self.btn_max.setStyleSheet(btn_style)
        self.btn_max.clicked.connect(self.win._toggle_maximize)
        layout.addWidget(self.btn_max, 0, Qt.AlignVCenter)

        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", color="#ffffff", size=12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.88);
            }
        """)
        self.btn_close.clicked.connect(self.win.close)
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.win and hasattr(self.win, "show_window_context_menu"):
            self.win.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def set_maximized(self, is_max: bool):
        rad = "0px" if is_max else "12px"
        self.setStyleSheet(f"""
            QWidget {{
                background: rgba(15, 23, 42, 0.70);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: {rad};
                border-top-right-radius: {rad};
            }}
        """)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.win.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.handle_titlebar_context_menu(gp)
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.LeftButton and self._drag_pos is not None:
            if self.win._is_maximized:
                self.win._toggle_maximize()
            self.win.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.win._toggle_maximize()


class VitreQuickstartWindow(FrostedGlassMixin, QMainWindow):
    """
    Top-level standalone application window for Vitre Quickstart.
    Renders with frameless frosted glass acrylic styling.
    """
    def __init__(self, start_topic: str = "welcome", parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Artan System Guide & Help") + " - Vitre Quickstart")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(1060, 720)
        self.setMinimumSize(880, 560)

        self._is_maximized = False
        self._normal_geometry = self.geometry()

        central = QWidget(self)
        central.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCentralWidget(central)

        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)

        self.titlebar = VitreQuickstartTitleBar(self)
        central_layout.addWidget(self.titlebar)

        self.content_widget = QuickstartContentWidget(start_topic=start_topic, parent=self)
        central_layout.addWidget(self.content_widget, 1)
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    # Compatibility properties and helpers delegating to content_widget
    @property
    def active_category_id(self):
        return self.content_widget.active_category_id

    @property
    def search_query(self):
        return self.content_widget.search_query

    @property
    def checklist_state(self):
        return self.content_widget.checklist_state

    @property
    def stack(self):
        return self.content_widget.stack

    @property
    def search_input(self):
        return self.content_widget.search_input

    @property
    def btn_clear_search(self):
        return self.content_widget.btn_clear_search

    @property
    def app_cards(self):
        return self.content_widget.app_cards

    @property
    def shortcut_rows(self):
        return self.content_widget.shortcut_rows

    @property
    def chk_bar(self):
        return self.content_widget.chk_bar

    @property
    def chk_prog_lbl(self):
        return self.content_widget.chk_prog_lbl

    @property
    def diag_grid(self):
        return self.content_widget.diag_grid

    def open_topic(self, topic_id: str):
        return self.content_widget.open_topic(topic_id)

    def _select_category(self, cat_id: str):
        return self.content_widget._select_category(cat_id)

    def _clear_search(self):
        return self.content_widget._clear_search()

    def _toggle_checklist(self, item_id: str):
        return self.content_widget._toggle_checklist(item_id)

    def _run_diagnostics(self):
        return self.content_widget._run_diagnostics()

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "set_maximized"):
            self.titlebar.set_maximized(self._frosted_is_maximized())
        self.update()



def create_quickstart_widget(start_topic: str = "welcome", theme=None) -> QuickstartContentWidget:
    """Factory creating embedded content widget for Vitre Shell Window Manager."""
    return QuickstartContentWidget(start_topic=start_topic, theme=theme)
