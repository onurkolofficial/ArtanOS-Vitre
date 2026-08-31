"""
Vitre Settings - Network & Internet View (Ağ ve İnternet)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QGridLayout, QInputDialog, QLineEdit
)
from PySide6.QtCore import Qt, QTimer, QSize
from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.network import network_service
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


class NetworkView(QWidget):
    """
    Network management view: Wi-Fi, Ethernet, VPN, Hotspot, and Hardware properties.
    Clean typography, theme-reactive, without clunky nested card boxes around text.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.wifi_scanning = False
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)
        is_wifi_on = network_service.wifi_enabled
        is_connected = network_service.is_connected
        active_ssid = network_service.ssid
        hw_info = network_service.get_detailed_info()

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("networkBanner")
        self.banner.setStyleSheet(f"""
            QFrame#networkBanner {{
                background: {tokens['banner_bg']};
                border: 1px solid {tokens['banner_border']};
                border-radius: 12px;
            }}
        """)
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setStyleSheet(f"""
            QLabel {{
                background: {tokens['banner_icon_bg']};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("wifi", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        self.title_lbl = QLabel(_("Network & Internet"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        b_layout.addWidget(self.title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Wi-Fi Section
        self.sec_wifi = QLabel("Kablosuz Ağ (Wi-Fi)")
        self.sec_wifi.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_wifi)

        card_wifi = SettingCard(theme=self.theme)
        self.sw_wifi = ToggleSwitch(is_wifi_on)
        self.sw_wifi.toggled.connect(self._on_toggle_wifi)
        row_wifi = SettingRow("Wi-Fi", "Kablosuz ağları ara ve otomatik bağlan", self.sw_wifi, theme=self.theme)
        card_wifi.add_widget(row_wifi)

        if is_wifi_on:
            card_wifi.add_separator()

            # Connected Network Item (if connected)
            if is_connected and active_ssid not in ("Bağlı Değil", "Bağlantı Yok", "Kapalı"):
                lbl_connected = QLabel("BAĞLI AĞ")
                lbl_connected.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {tokens['text_muted']}; letter-spacing: 0.5px; background: transparent; border: none;")
                card_wifi.add_widget(lbl_connected)

                conn_frame = QFrame()
                conn_frame.setObjectName("connFrame")
                conn_frame.setStyleSheet(f"""
                    QFrame#connFrame {{
                        background: {tokens['highlight_bg']};
                        border: 1px solid {tokens['highlight_border']};
                        border-radius: 8px;
                    }}
                    QFrame#connFrame > QLabel {{
                        background: transparent;
                        border: none;
                    }}
                """)
                cf_layout = QHBoxLayout(conn_frame)
                cf_layout.setContentsMargins(12, 10, 12, 10)
                cf_layout.setSpacing(12)

                c_icon = QLabel()
                c_icon.setFixedSize(28, 28)
                c_icon.setAlignment(Qt.AlignCenter)
                c_icon.setPixmap(SvgIconHelper.pixmap("wifi", tokens['accent'], 20))
                c_icon.setStyleSheet("background: transparent; border: none;")
                cf_layout.addWidget(c_icon)

                c_info = QVBoxLayout()
                c_info.setSpacing(3)
                c_title_row = QHBoxLayout()
                c_title = QLabel(active_ssid)
                c_title.setStyleSheet(f"font-size: 13.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
                c_badge = StatusBadge("Bağlı", "success", theme=self.theme)
                c_title_row.addWidget(c_title)
                c_title_row.addWidget(c_badge)
                c_title_row.addStretch(1)
                c_info.addLayout(c_title_row)

                sig_str = f"Sinyal: %{network_service.signal_strength} • IP: {hw_info['ipv4']} • Ağ Geçidi: {hw_info['gateway']}"
                c_sub = QLabel(sig_str)
                c_sub.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
                c_info.addWidget(c_sub)
                cf_layout.addLayout(c_info, 1)

                btn_disc = QPushButton("  Bağlantıyı Kes")
                btn_disc.setStyleSheet(f"""
                    QPushButton {{
                        background: {tokens['danger_bg']};
                        border: 1px solid {tokens['danger_border']};
                        color: {tokens['danger']};
                        min-height: 30px;
                        padding: 4px 14px;
                        border-radius: 6px;
                        font-size: 12px;
                        font-weight: 600;
                    }}
                    QPushButton:hover {{
                        background: {tokens['danger']};
                        color: #ffffff;
                    }}
                """)
                btn_disc.setCursor(Qt.PointingHandCursor)
                btn_disc.setIcon(SvgIconHelper.icon("close", tokens['danger'], 12))
                btn_disc.setIconSize(QSize(12, 12))
                btn_disc.clicked.connect(self._on_disconnect_wifi)
                cf_layout.addWidget(btn_disc)
                card_wifi.add_widget(conn_frame)

            # Available networks header
            avail_header = QHBoxLayout()
            lbl_avail = QLabel("KULLANILABİLİR AĞLAR")
            lbl_avail.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {tokens['text_muted']}; letter-spacing: 0.5px; background: transparent; border: none;")
            avail_header.addWidget(lbl_avail)
            avail_header.addStretch(1)

            self.btn_refresh = QPushButton("Yenile" if not self.wifi_scanning else "Taranıyor...")
            self.btn_refresh.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    border: 1px solid {tokens['btn_border']};
                    color: {tokens['btn_text']};
                    min-height: 28px;
                    padding: 4px 12px;
                    border-radius: 6px;
                    font-size: 12px;
                }}
                QPushButton:hover {{
                    background: {tokens['btn_hover_bg']};
                    border-color: {tokens['btn_hover_border']};
                    color: {tokens['btn_hover_text']};
                }}
            """)
            self.btn_refresh.setCursor(Qt.PointingHandCursor)
            self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", tokens['btn_text'], 13))
            self.btn_refresh.setIconSize(QSize(13, 13))
            self.btn_refresh.clicked.connect(self._on_refresh_wifi)
            avail_header.addWidget(self.btn_refresh)
            card_wifi.add_widget(self._wrap_layout(avail_header))

            # Available networks list from service
            nets = network_service.available_networks or [
                {"ssid": "Ofis-Guest-5G", "signal": 80, "security": "WPA2", "connected": False},
                {"ssid": "Fiber_Net_Home", "signal": 65, "security": "WPA3", "connected": False},
                {"ssid": "TurkTelekom_WiFi_Free", "signal": 45, "security": "Açık", "connected": False},
            ]
            for n in nets:
                if is_connected and n.get("ssid") == active_ssid:
                    continue
                net_name = n.get("ssid", "Bilinmeyen Ağ")
                sec = n.get("security", "WPA2")
                sig = n.get("signal", 50)
                sub_txt = f"%{sig} | {sec}"
                icon = "wifi"
                net_row = self._create_network_item(net_name, sub_txt, icon, sec, tokens)
                card_wifi.add_widget(net_row)

        layout.addWidget(card_wifi)

        # 3. Ethernet Section
        self.sec_eth = QLabel("Kablolu Ağ (Ethernet)")
        self.sec_eth.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_eth)

        card_eth = SettingCard(theme=self.theme)
        eth_badge = "Bağlı" if "UP" in hw_info.get("ethernet_status", "") else "Bağlı Değil"
        eth_sub = f"Durum: {hw_info.get('ethernet_status', 'eth0')} | MAC: {hw_info.get('mac', '')} | Sürücü: {hw_info.get('driver', '')}"
        eth_item = self._create_device_item("network", "Ethernet Arayüzü", eth_sub, "Özellikler", eth_badge, tokens)
        card_eth.add_widget(eth_item)
        layout.addWidget(card_eth)

        # 4. VPN Section
        self.sec_vpn = QLabel("Sanal Özel Ağ (VPN)")
        self.sec_vpn.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_vpn)

        card_vpn = SettingCard(theme=self.theme)
        self.sw_vpn = ToggleSwitch(False)
        row_vpn = SettingRow("VPN Bağlantısı", "Güvenli şifreli ağ tüneli (WireGuard / OpenVPN)", self.sw_vpn, theme=self.theme)
        card_vpn.add_widget(row_vpn)
        layout.addWidget(card_vpn)

        # 5. Mobile Hotspot & Airplane Mode
        self.sec_hotspot = QLabel("Mobil Etkin Nokta ve Uçak Modu")
        self.sec_hotspot.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_hotspot)

        card_modes = SettingCard(theme=self.theme)
        self.sw_hotspot = ToggleSwitch(network_service.hotspot_enabled)
        self.sw_hotspot.toggled.connect(self._on_toggle_hotspot)
        row_hotspot = SettingRow("İnternet Paylaşımı (Hotspot)", "Ağ Adı: Artan Linux-Hotspot • Wi-Fi Paylaşımı", self.sw_hotspot, theme=self.theme)
        card_modes.add_widget(row_hotspot)
        card_modes.add_separator()

        self.sw_airplane = ToggleSwitch(network_service.airplane_mode)
        self.sw_airplane.toggled.connect(self._on_toggle_airplane)
        row_airplane = SettingRow("Uçak Modu", "Wi-Fi, Bluetooth ve tüm kablosuz iletişimi anında kapatır", self.sw_airplane, theme=self.theme)
        card_modes.add_widget(row_airplane)
        layout.addWidget(card_modes)

        # 6. Advanced Hardware & Network Info Card
        self.sec_adv = QLabel("Gelişmiş Ağ ve Donanım Bilgileri")
        self.sec_adv.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_adv)

        card_adv = SettingCard(theme=self.theme)
        adv_grid = QGridLayout()
        adv_grid.setSpacing(8)

        adv_data = [
            ("IPv4 Adresi:", hw_info.get("ipv4", "192.168.1.105")),
            ("Alt Ağ Maskesi:", hw_info.get("subnet", "255.255.255.0")),
            ("Ağ Geçidi (Gateway):", hw_info.get("gateway", "192.168.1.1")),
            ("DNS Sunucuları:", hw_info.get("dns", "1.1.1.1, 8.8.8.8")),
            ("Fiziksel MAC:", hw_info.get("mac", "00:E0:4C:68:01:23")),
            ("Donanım Adaptörü:", hw_info.get("adapter", "Intel Wi-Fi 6 AX201 160MHz")),
            ("Kernel Sürücüsü:", hw_info.get("driver", "iwlwifi (Debian Linux)")),
            ("Bağlantı Türü:", network_service.connection_type.upper()),
        ]

        for idx, (label, val) in enumerate(adv_data):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            adv_grid.addWidget(lbl, row, col)
            adv_grid.addWidget(v, row, col + 1)

        card_adv.add_widget(self._wrap_layout(adv_grid))
        layout.addWidget(card_adv)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _create_network_item(self, name: str, sub: str, icon: str, security: str, tokens: dict) -> QWidget:
        item = QFrame()
        item.setObjectName("netRow")
        item.setStyleSheet(f"""
            QFrame#netRow {{
                background: {tokens['row_bg']};
                border: 1px solid {tokens['row_border']};
                border-radius: 8px;
            }}
            QFrame#netRow:hover {{
                background: {tokens['row_hover_bg']};
            }}
            QFrame#netRow > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        i_lbl = QLabel()
        i_lbl.setStyleSheet("background: transparent; border: none;")
        i_lbl.setPixmap(SvgIconHelper.pixmap(icon if icon else "wifi", tokens['accent'], 18))
        layout.addWidget(i_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        t_lbl = QLabel(name)
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        s_lbl = QLabel(f"Sinyal: {sub}")
        s_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        info.addWidget(t_lbl)
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        btn = QPushButton("  Bağlan")
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                min-height: 28px;
                padding: 4px 12px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setIcon(SvgIconHelper.icon("link", tokens['btn_text'], 12))
        btn.setIconSize(QSize(12, 12))
        btn.clicked.connect(lambda: self._on_connect_network(name, security))
        layout.addWidget(btn)

        return item

    def _create_device_item(self, icon: str, title: str, sub: str, action_txt: str, badge_txt: str, tokens: dict) -> QWidget:
        item = QFrame()
        item.setObjectName("devRow")
        item.setStyleSheet(f"""
            QFrame#devRow {{
                background: {tokens['row_bg']};
                border: 1px solid {tokens['row_border']};
                border-radius: 8px;
            }}
            QFrame#devRow > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        i_lbl = QLabel()
        i_lbl.setStyleSheet("background: transparent; border: none;")
        i_lbl.setPixmap(SvgIconHelper.pixmap(icon if icon else "network", tokens['accent'], 20))
        layout.addWidget(i_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        title_row = QHBoxLayout()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        title_row.addWidget(t_lbl)
        if badge_txt:
            b = StatusBadge(badge_txt, "success" if badge_txt == "Bağlı" else "info", theme=self.theme)
            title_row.addWidget(b)
        title_row.addStretch(1)
        info.addLayout(title_row)

        s_lbl = QLabel(sub)
        s_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        if action_txt:
            btn = QPushButton(f"  {action_txt}")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    border: 1px solid {tokens['btn_border']};
                    color: {tokens['btn_text']};
                    min-height: 28px;
                    padding: 4px 12px;
                    border-radius: 6px;
                    font-size: 12px;
                }}
                QPushButton:hover {{
                    background: {tokens['btn_hover_bg']};
                    border-color: {tokens['btn_hover_border']};
                    color: {tokens['btn_hover_text']};
                }}
            """)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setIcon(SvgIconHelper.icon("sliders", tokens['btn_text'], 12))
            btn.setIconSize(QSize(12, 12))
            layout.addWidget(btn)

        return item

        self.sec_vpn = QLabel("Sanal Özel Ağ (VPN)")
        self.sec_vpn.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_vpn)

        card_vpn = SettingCard(theme=self.theme)
        self.sw_vpn = ToggleSwitch(False)
        row_vpn = SettingRow("VPN Bağlantısı", "Güvenli şifreli ağ tüneli (WireGuard / OpenVPN)", self.sw_vpn, theme=self.theme)
        card_vpn.add_widget(row_vpn)
        layout.addWidget(card_vpn)

        # 5. Mobile Hotspot & Airplane Mode
        self.sec_hotspot = QLabel("Mobil Etkin Nokta ve Uçak Modu")
        self.sec_hotspot.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_hotspot)

        card_modes = SettingCard(theme=self.theme)
        self.sw_hotspot = ToggleSwitch(network_service.hotspot_enabled)
        self.sw_hotspot.toggled.connect(self._on_toggle_hotspot)
        row_hotspot = SettingRow("İnternet Paylaşımı (Hotspot)", "Ağ Adı: Artan Linux-Hotspot • Wi-Fi Paylaşımı", self.sw_hotspot, theme=self.theme)
        card_modes.add_widget(row_hotspot)
        card_modes.add_separator()

        self.sw_airplane = ToggleSwitch(network_service.airplane_mode)
        self.sw_airplane.toggled.connect(self._on_toggle_airplane)
        row_airplane = SettingRow("Uçak Modu", "Wi-Fi, Bluetooth ve tüm kablosuz iletişimi anında kapatır", self.sw_airplane, theme=self.theme)
        card_modes.add_widget(row_airplane)
        layout.addWidget(card_modes)

        # 6. Advanced Hardware & Network Info Card
        self.sec_adv = QLabel("Gelişmiş Ağ ve Donanım Bilgileri")
        self.sec_adv.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_adv)

        card_adv = SettingCard(theme=self.theme)
        adv_grid = QGridLayout()
        adv_grid.setSpacing(8)

        adv_data = [
            ("IPv4 Adresi:", hw_info.get("ipv4", "192.168.1.105")),
            ("Alt Ağ Maskesi:", hw_info.get("subnet", "255.255.255.0")),
            ("Ağ Geçidi (Gateway):", hw_info.get("gateway", "192.168.1.1")),
            ("DNS Sunucuları:", hw_info.get("dns", "1.1.1.1, 8.8.8.8")),
            ("Fiziksel MAC:", hw_info.get("mac", "00:E0:4C:68:01:23")),
            ("Donanım Adaptörü:", hw_info.get("adapter", "Intel Wi-Fi 6 AX201 160MHz")),
            ("Kernel Sürücüsü:", hw_info.get("driver", "iwlwifi (Debian Linux)")),
            ("Bağlantı Türü:", network_service.connection_type.upper()),
        ]

        for idx, (label, val) in enumerate(adv_data):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            adv_grid.addWidget(lbl, row, col)
            adv_grid.addWidget(v, row, col + 1)

        card_adv.add_widget(self._wrap_layout(adv_grid))
        layout.addWidget(card_adv)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _create_network_item(self, name: str, sub: str, icon: str, security: str, tokens: dict) -> QWidget:
        item = QFrame()
        item.setObjectName("netRow")
        item.setStyleSheet(f"""
            QFrame#netRow {{
                background: {tokens['row_bg']};
                border: 1px solid {tokens['row_border']};
                border-radius: 8px;
            }}
            QFrame#netRow:hover {{
                background: {tokens['row_hover_bg']};
            }}
            QFrame#netRow > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        i_lbl = QLabel()
        i_lbl.setStyleSheet("background: transparent; border: none;")
        i_lbl.setPixmap(SvgIconHelper.pixmap(icon if icon else "wifi", tokens['accent'], 18))
        layout.addWidget(i_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        t_lbl = QLabel(name)
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        s_lbl = QLabel(f"Sinyal: {sub}")
        s_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        info.addWidget(t_lbl)
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        btn = QPushButton("  Bağlan")
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                min-height: 28px;
                padding: 4px 12px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setIcon(SvgIconHelper.icon("link", tokens['btn_text'], 12))
        btn.setIconSize(QSize(12, 12))
        btn.clicked.connect(lambda: self._on_connect_network(name, security))
        layout.addWidget(btn)

        return item

    def _create_device_item(self, icon: str, title: str, sub: str, action_txt: str, badge_txt: str, tokens: dict) -> QWidget:
        item = QFrame()
        item.setObjectName("devRow")
        item.setStyleSheet(f"""
            QFrame#devRow {{
                background: {tokens['row_bg']};
                border: 1px solid {tokens['row_border']};
                border-radius: 8px;
            }}
            QFrame#devRow > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        i_lbl = QLabel()
        i_lbl.setStyleSheet("background: transparent; border: none;")
        i_lbl.setPixmap(SvgIconHelper.pixmap(icon if icon else "network", tokens['accent'], 20))
        layout.addWidget(i_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        title_row = QHBoxLayout()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        title_row.addWidget(t_lbl)
        if badge_txt:
            b = StatusBadge(badge_txt, "success" if badge_txt == "Bağlı" else "info", theme=self.theme)
            title_row.addWidget(b)
        title_row.addStretch(1)
        info.addLayout(title_row)

        s_lbl = QLabel(sub)
        s_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        if action_txt:
            btn = QPushButton(f"  {action_txt}")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    border: 1px solid {tokens['btn_border']};
                    color: {tokens['btn_text']};
                    min-height: 28px;
                    padding: 4px 12px;
                    border-radius: 6px;
                    font-size: 12px;
                }}
                QPushButton:hover {{
                    background: {tokens['btn_hover_bg']};
                    border-color: {tokens['btn_hover_border']};
                    color: {tokens['btn_hover_text']};
                }}
            """)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setIcon(SvgIconHelper.icon("sliders", tokens['btn_text'], 12))
            btn.setIconSize(QSize(12, 12))
            layout.addWidget(btn)

        return item

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_toggle_vpn(self, vpn_name: str, enable: bool):
        network_service.connect_vpn(vpn_name)
        self._init_ui()

    def _on_toggle_wifi(self, checked: bool):
        network_service.toggle_wifi()
        self._init_ui()

    def _on_disconnect_wifi(self):
        network_service.disconnect_wifi()
        self._init_ui()

    def _on_toggle_hotspot(self, checked: bool):
        network_service.toggle_hotspot(checked)
        self._init_ui()

    def _on_toggle_airplane(self, checked: bool):
        network_service.toggle_airplane_mode(checked)
        self._init_ui()

    def _on_connect_network(self, ssid: str, security: str):
        pwd = ""
        if security.lower() not in ("open", "açık"):
            from PySide6.QtWidgets import QInputDialog, QLineEdit
            pwd, ok = QInputDialog.getText(self, "Ağa Bağlan", f"'{ssid}' ağı için Wi-Fi şifresi girin:", QLineEdit.Password)
            if not ok:
                return
        network_service.connect_wifi(ssid, pwd)
        self._init_ui()

    def _on_refresh_wifi(self):
        self.wifi_scanning = True
        self.btn_refresh.setText("Taranıyor...")
        QTimer.singleShot(100, self._do_wifi_scan)

    def _do_wifi_scan(self):
        network_service.scan_wifi()
        self.wifi_scanning = False
        self._init_ui()
