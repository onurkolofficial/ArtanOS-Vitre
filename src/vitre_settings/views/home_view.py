# -*- coding: utf-8 -*-
"""
Vitre Settings - Home View (Giriş)
Overview page with system summary banner and quick category navigation cards.
"""

from PySide6.QtWidgets import QWidget, QLabel, QFrame
from PySide6.QtCore import Qt, Signal

from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid, VitreText, VitreCard
)
from src.vitre_settings.layouts.cards import NavCard
from src.vitre_settings.core.theme_helper import get_theme_tokens
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class HomeView(QWidget):
    """
    Main overview page with system summary banner and quick category navigation cards.
    """
    navigate_to_tab = Signal(str)

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._cards = []
        self._init_ui()

        try:
            vl_subscribe(self._on_language_changed)
            self.destroyed.connect(lambda: vl_unsubscribe(self._on_language_changed))
        except Exception:
            pass

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        self._cards.clear()
        layout = VitreLayout.vertical(self, spacing=14, margins=(0, 0, 0, 0))

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # 1. System Banner Card
        self.banner = QFrame()
        self.banner.setObjectName("homeBanner")
        b_layout = VitreLayout.horizontal(self.banner, spacing=16, margins=(18, 18, 18, 18))

        self.logo_lbl = QLabel()
        self.logo_lbl.setFixedSize(48, 48)
        self.logo_lbl.setAlignment(Qt.AlignCenter)
        b_layout.addWidget(self.logo_lbl, 0, Qt.AlignVCenter)

        info_col = VitreLayout.vertical(spacing=2)
        self.title_lbl = QLabel(_("Artan Linux Control Center"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("System settings, customization and device management center"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)

        b_layout.addStretch(1)

        layout.addWidget(self.banner)

        # 2. Section Title
        self.sec_title = QLabel(_("Settings"))
        layout.addWidget(self.sec_title)

        # 3. Grid of Category Cards (2 columns)
        grid = VitreLayout.grid(spacing=10)

        cards_data = [
            # Connections
            ("network", "wifi", _("Network & Internet"), _("Wi-Fi, Ethernet, VPN, Hotspot")),
            ("bluetooth", "bluetooth", _("Bluetooth"), _("BlueZ, Devices, Audio")),
            # Devices
            ("display", "display", _("Display"), _("Monitors, Resolution, Hz, Scale, Night Light")),
            ("sound", "volume_high", _("Sound & PipeWire"), _("Output, Microphone, VU-Meter, PipeWire")),
            ("mouse", "mouse", _("Mouse & Touchpad"), _("Mouse sensitivity, Touchpad, USB pointers")),
            ("power", "battery", _("Power Settings"), _("Battery, Power Saver, Balanced, Performance")),
            ("storage", "storage", _("Storage"), _("Disk Usage, Clean Cache, Mounts")),
            # Personalization
            ("appearance", "palette", _("Appearance & Theme"), _("Dark/Light, Wallpaper, Glass, Blur")),
            ("desktop", "layout", _("Desktop & Panel"), _("Single/Dual panel, Dock sizing")),
            ("panels", "sliders", _("Quick Settings & Notifications"), _("Fullscreen, Columns")),
            ("icons", "app", _("Icons"), _("Vitre Modern, Neon, Pastel icon themes")),
            # Applications
            ("apps", "grid", _("Applications"), _("Installed apps, storage, force stop & permissions")),
            ("shortcuts", "keyboard", _("Shortcuts"), _("Keyboard shortcuts & hotkeys")),
            # Account
            ("users", "user", _("User Accounts"), _("Users, Password change, Permissions")),
            # Localization
            ("language", "language", _("Language & Input"), _("Language, Keyboard layouts, Locale")),
            ("datetime", "time", _("Date & Time"), _("NTP, Timezone, 24-Hour")),
            # About
            ("about", "info", _("About Artan Linux"), _("Kernel, Hardware, Developer")),
        ]

        for idx, (tab_id, icon_str, c_title, c_desc) in enumerate(cards_data):
            card = NavCard(tab_id, icon_str, c_title, c_desc, theme=self.theme)
            card.clicked.connect(self.navigate_to_tab.emit)
            self._cards.append(card)
            row = idx // 2
            col = idx % 2
            grid.addWidget(card, row, col)

        layout.addLayout(grid)
        layout.addStretch(1)
        self.update_theme(self.theme)

    def retranslate_ui(self):
        """Retranslate entire view on dynamic locale change."""
        self._init_ui()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#homeBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
            self.logo_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.logo_lbl.setPixmap(SvgIconHelper.pixmap("artan", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")

        if hasattr(self, "sec_title"):
            self.sec_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")

        for card in self._cards:
            card.update_theme(self.theme)
