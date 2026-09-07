"""
Vitre Settings - Home View (Giriş)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame
)
from PySide6.QtCore import Qt, Signal
from src.vitre_settings.widgets.cards import NavCard
from src.vitre_settings.theme_helper import get_theme_tokens
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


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

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        self._cards.clear()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # 1. System Banner Card
        self.banner = QFrame()
        self.banner.setObjectName("homeBanner")
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)

        self.logo_lbl = QLabel()
        self.logo_lbl.setFixedSize(48, 48)
        self.logo_lbl.setAlignment(Qt.AlignCenter)
        b_layout.addWidget(self.logo_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(f"Artan Linux {_('Control Center')}")
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel("Sistem ayarları, kişiselleştirme ve cihaz yönetim merkezi")
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)

        b_layout.addStretch(1)

        layout.addWidget(self.banner)

        # 2. Section Title
        self.sec_title = QLabel(_("Settings"))
        layout.addWidget(self.sec_title)

        # 3. Grid of Category Cards (2 columns)
        grid = QGridLayout()
        grid.setSpacing(10)

        cards_data = [
            ("network", "wifi", _("Network & Internet"), "Wi-Fi, Ethernet, VPN, Hotspot"),
            ("bluetooth", "bluetooth", _("Bluetooth"), "BlueZ, Devices, Audio"),
            ("appearance", "palette", _("Appearance & Theme"), "Dark/Light, Wallpaper, Glass, Blur"),
            ("icons", "app", _("Icons"), "Vitre Modern, Neon, Pastel simge temaları"),
            ("desktop", "layout", _("Desktop & Panel"), "Single/Dual panel, Dock sizing"),
            ("panels", "sliders", _("Quick Settings & Notifications"), "Fullscreen, Columns"),
            ("display", "display", _("Display & Resolution"), "Monitors, Resolution, Hz, Scale, Night Light"),
            ("mouse", "mouse", _("Mouse & Touchpad"), "Fare hassasiyeti, Dokunmatik alan, USB işaretçiler"),
            ("shortcuts", "keyboard", _("Shortcuts"), _("Keyboard shortcuts & hotkeys")),
            ("power", "battery", _("Power Settings"), "Battery, Power Saver, Balanced, Performance"),
            ("sound", "volume_high", _("Sound & PipeWire"), "Output, Microphone, VU-Meter, PipeWire"),
            ("language", "language", _("Language & Input"), "Language, Keyboard layouts, Locale"),
            ("datetime", "clock", _("Date & Time"), "NTP, Timezone, 24-Hour"),
            ("users", "user", _("User Accounts"), "Kullanıcılar, Şifre Değiştirme, Yetkiler"),
            ("about", "info", _("About Artan Linux"), "Kernel, Hardware, Developer"),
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
