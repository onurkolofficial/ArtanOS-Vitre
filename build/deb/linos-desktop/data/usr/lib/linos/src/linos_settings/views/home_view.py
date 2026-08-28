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

        # 1. System Banner Card
        stats = system_info_service.get_stats()
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 10px;
                padding: 16px 18px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(16, 16, 16, 16)
        b_layout.setSpacing(16)

        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        logo_lbl = QLabel()
        logo_lbl.setPixmap(SvgIconHelper.pixmap("linos", "#ffffff", 36))
        logo_lbl.setAlignment(Qt.AlignCenter)
        b_layout.addWidget(logo_lbl, 0, Qt.AlignVCenter)

        info_left = QVBoxLayout()
        info_left.setSpacing(3)
        title_lbl = QLabel(f"LinOS {_('Control Center')}")
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff;")
        sub_lbl = QLabel("Debian 12 - PySide6 Wayland Native Shell")
        sub_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        info_left.addWidget(title_lbl)
        info_left.addWidget(sub_lbl)
        b_layout.addLayout(info_left, 1)

        info_right = QVBoxLayout()
        info_right.setSpacing(2)
        host_lbl = QLabel(stats.get("hostname", "Onur-PC"))
        host_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #ffffff;")
        host_lbl.setAlignment(Qt.AlignRight)
        kernel_lbl = QLabel(f"Kernel {stats.get('kernel', '6.18.33-linos')}")
        kernel_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        kernel_lbl.setAlignment(Qt.AlignRight)
        info_right.addWidget(host_lbl)
        info_right.addWidget(kernel_lbl)
        b_layout.addLayout(info_right, 0)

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
