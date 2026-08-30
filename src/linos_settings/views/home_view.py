"""
LinOS Settings - Home View (Giriş)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame
)
from PySide6.QtCore import Qt, Signal
from src.linos_settings.widgets.cards import NavCard
from src.linos_shell.services.system_info import system_info_service
from src.linos_shell.i18n import _


class HomeView(QWidget):
    """
    Main overview page with system summary banner and quick category navigation cards.
    """
    navigate_to_tab = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # 1. System Banner Card — Mavi, temiz karşılama kartı (ek kartlar kaldırıldı)
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: rgba(37, 99, 235, 0.20);
                border: 1px solid rgba(59, 130, 246, 0.32);
                border-radius: 12px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)

        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        logo_lbl = QLabel()
        logo_lbl.setFixedSize(48, 48)
        logo_lbl.setStyleSheet("""
            QLabel {
                background: rgba(255, 255, 255, 0.10);
                border: none;
                border-radius: 10px;
            }
        """)
        logo_lbl.setAlignment(Qt.AlignCenter)
        logo_lbl.setPixmap(SvgIconHelper.pixmap("linos", "#ffffff", 26))
        b_layout.addWidget(logo_lbl, 0, Qt.AlignVCenter)

        title_lbl = QLabel(f"LinOS {_('Control Center')}")
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)

        layout.addWidget(banner)

        # 2. Section Title
        sec_title = QLabel(_("Settings"))
        sec_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_title)

        # 3. Grid of Category Cards (2 columns)
        grid = QGridLayout()
        grid.setSpacing(10)

        cards_data = [
            ("network", "wifi", _("Network & Internet"), "Wi-Fi, Ethernet, VPN, Hotspot"),
            ("bluetooth", "bluetooth", _("Bluetooth"), "BlueZ, Devices, Audio"),
            ("appearance", "palette", _("Appearance & Theme"), "Dark/Light, Wallpaper, Glass, Blur"),
            ("desktop", "layout", _("Desktop & Panel"), "Single/Dual panel, Dock sizing"),
            ("panels", "sliders", _("Quick Settings & Notifications"), "Fullscreen, Columns"),
            ("display", "display", _("Display & Resolution"), "Monitors, Resolution, Hz, Scale, Night Light"),
            ("power", "battery", _("Power Settings"), "Battery, Power Saver, Balanced, Performance"),
            ("sound", "volume_high", _("Sound & PipeWire"), "Output, Microphone, VU-Meter, PipeWire"),
            ("language", "language", _("Language & Input"), "Language, Keyboard layouts, Locale"),
            ("datetime", "clock", _("Date & Time"), "NTP, Timezone, 24-Hour"),
            ("users", "user", _("User Accounts"), "Kullanıcılar, Şifre Değiştirme, Yetkiler"),
            ("about", "info", _("About LinOS"), "Kernel, Hardware, Developer"),
        ]

        for idx, (tab_id, icon_str, c_title, c_desc) in enumerate(cards_data):
            card = NavCard(tab_id, icon_str, c_title, c_desc)
            card.clicked.connect(self.navigate_to_tab.emit)
            row = idx // 2
            col = idx % 2
            grid.addWidget(card, row, col)

        layout.addLayout(grid)
        layout.addStretch(1)
