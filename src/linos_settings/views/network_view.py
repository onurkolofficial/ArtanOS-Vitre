"""
LinOS Settings - Network & Internet View (Ağ ve İnternet)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QGridLayout, QInputDialog, QLineEdit
)
from PySide6.QtCore import Qt, QTimer, QSize
from src.linos_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_shell.services.network import network_service
from src.linos_shell.qlinos.svgicons import SvgIconHelper
from src.linos_shell.i18n import _


class NetworkView(QWidget):
    """
    Network management view: Wi-Fi, Ethernet, VPN, Hotspot, and Hardware properties.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.wifi_scanning = False
        self._init_ui()

    def _init_ui(self):
        # Clear existing layout
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        is_wifi_on = network_service.wifi_enabled
        is_connected = network_service.is_connected
        active_ssid = network_service.ssid
        hw_info = network_service.get_detailed_info()

        # 1. Header Banner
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
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setStyleSheet("""
            QLabel {
                background: rgba(255, 255, 255, 0.10);
                border: none;
                border-radius: 10px;
            }
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("wifi", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("Network & Internet"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

        # 2. Wi-Fi Section
        sec_wifi = QLabel("Kablosuz Ağ (Wi-Fi)")
        sec_wifi.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_wifi)

        card_wifi = SettingCard()
        self.sw_wifi = ToggleSwitch(is_wifi_on)
        self.sw_wifi.toggled.connect(self._on_toggle_wifi)
        row_wifi = SettingRow("Wi-Fi", "Kablosuz ağları ara ve otomatik bağlan", self.sw_wifi)
        card_wifi.add_widget(row_wifi)

        if is_wifi_on:
            card_wifi.add_separator()

            # Connected Network Item (if connected)
            if is_connected and active_ssid not in ("Bağlı Değil", "Bağlantı Yok", "Kapalı"):
                lbl_connected = QLabel("BAĞLI AĞ")
                lbl_connected.setStyleSheet("font-size: 12px; font-weight: 700; color: #71717a; letter-spacing: 0.5px;")
                card_wifi.add_widget(lbl_connected)

                conn_frame = QFrame()
                conn_frame.setStyleSheet("""
                    QFrame {
                        background: rgba(59, 130, 246, 0.12);
                        border: 1px solid rgba(59, 130, 246, 0.35);
                        border-radius: 6px;
                        padding: 8px 12px;
                    }
                """)
                cf_layout = QHBoxLayout(conn_frame)
                cf_layout.setContentsMargins(10, 8, 10, 8)
                cf_layout.setSpacing(10)

                c_icon = QLabel("📶")
                c_icon.setStyleSheet("font-size: 18px; color: #3b82f6;")
                cf_layout.addWidget(c_icon)

                c_info = QVBoxLayout()
                c_info.setSpacing(2)
                c_title_row = QHBoxLayout()
                c_title = QLabel(active_ssid)
                c_title.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
                c_badge = StatusBadge("Bağlı", "success")
                c_title_row.addWidget(c_title)
                c_title_row.addWidget(c_badge)
                c_title_row.addStretch(1)
                c_info.addLayout(c_title_row)

                sig_str = f"Sinyal: %{network_service.signal_strength} • IP: {hw_info['ipv4']} • Ağ Geçidi: {hw_info['gateway']}"
                c_sub = QLabel(sig_str)
                c_sub.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
                c_info.addWidget(c_sub)
                cf_layout.addLayout(c_info, 1)

                btn_disc = QPushButton("Bağlantıyı Kes")
                btn_disc.setStyleSheet("""
                    QPushButton {
                        background: rgba(239, 68, 68, 0.15);
                        border: 1px solid rgba(239, 68, 68, 0.35);
                        color: #f87171;
                        min-height: 28px;
                        padding: 6px 12px;
                        border-radius: 6px;
                        font-size: 12px;
                        font-weight: 600;
                    }
                    QPushButton:hover {
                        background: #ef4444;
                        color: #ffffff;
                    }
                """)
                btn_disc.setCursor(Qt.PointingHandCursor)
                btn_disc.setIcon(SvgIconHelper.icon("close", "#f87171", 14))
                btn_disc.setIconSize(QSize(14, 14))
                btn_disc.clicked.connect(self._on_disconnect_wifi)
                cf_layout.addWidget(btn_disc)
                card_wifi.add_widget(conn_frame)

            # Available networks header
            avail_header = QHBoxLayout()
            lbl_avail = QLabel("KULLANILABİLİR AĞLAR")
            lbl_avail.setStyleSheet("font-size: 12px; font-weight: 700; color: #71717a; letter-spacing: 0.5px;")
            avail_header.addWidget(lbl_avail)
            avail_header.addStretch(1)

            self.btn_refresh = QPushButton("🔄 Yenile" if not self.wifi_scanning else "🔄 Taranıyor...")
            self.btn_refresh.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.06);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    color: #ffffff;
                    min-height: 28px;
                    padding: 6px 12px;
                    border-radius: 6px;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background: #3b82f6;
                    border-color: #3b82f6;
                }
            """)
            self.btn_refresh.setCursor(Qt.PointingHandCursor)
            self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", "#ffffff", 14))
            self.btn_refresh.setIconSize(QSize(14, 14))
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
                sub_txt = f"%{sig} • {sec}"
                icon = "🌐" if sec.lower() in ("open", "açık") else "📶"
                net_row = self._create_network_item(net_name, sub_txt, icon, sec)
                card_wifi.add_widget(net_row)

        layout.addWidget(card_wifi)

        # 3. Ethernet Section
        sec_eth = QLabel("Kablolu Ağ (Ethernet)")
        sec_eth.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_eth)

        card_eth = SettingCard()
        eth_badge = "Bağlı" if "UP" in hw_info.get("ethernet_status", "") else "Bağlı Değil"
        eth_sub = f"Durum: {hw_info.get('ethernet_status', 'eth0')} • MAC: {hw_info.get('mac', '')} • Sürücü: {hw_info.get('driver', '')}"
        eth_item = self._create_device_item("🔌", "Ethernet Arayüzü", eth_sub, "Özellikler", eth_badge)
        card_eth.add_widget(eth_item)
        layout.addWidget(card_eth)

        # 4. VPN Section
        sec_vpn = QLabel("Sanal Özel Ağ (VPN)")
        sec_vpn.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_vpn)

        card_vpn = SettingCard()
        self.sw_vpn = ToggleSwitch(False)
        row_vpn = SettingRow("VPN Bağlantısı", "Güvenli şifreli ağ tüneli (WireGuard / OpenVPN)", self.sw_vpn)
        card_vpn.add_widget(row_vpn)
        layout.addWidget(card_vpn)

        # 5. Mobile Hotspot & Airplane Mode
        sec_hotspot = QLabel("Mobil Etkin Nokta ve Uçak Modu")
        sec_hotspot.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_hotspot)

        card_modes = SettingCard()
        self.sw_hotspot = ToggleSwitch(network_service.hotspot_enabled)
        self.sw_hotspot.toggled.connect(self._on_toggle_hotspot)
        row_hotspot = SettingRow("İnternet Paylaşımı (Hotspot)", "Ağ Adı: LinOS-Hotspot • Wi-Fi Paylaşımı", self.sw_hotspot)
        card_modes.add_widget(row_hotspot)
        card_modes.add_separator()

        self.sw_airplane = ToggleSwitch(network_service.airplane_mode)
        self.sw_airplane.toggled.connect(self._on_toggle_airplane)
        row_airplane = SettingRow("Uçak Modu", "Wi-Fi, Bluetooth ve tüm kablosuz iletişimi anında kapatır", self.sw_airplane)
        card_modes.add_widget(row_airplane)
        layout.addWidget(card_modes)

        # 6. Advanced Hardware & Network Info Card
        sec_adv = QLabel("Gelişmiş Ağ ve Donanım Bilgileri")
        sec_adv.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_adv)

        card_adv = SettingCard()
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
            lbl.setStyleSheet("font-size: 12px; color: #a1a1aa;")
            v = QLabel(val)
            v.setStyleSheet("font-size: 12px; color: #ffffff;")
            adv_grid.addWidget(lbl, row, col)
            adv_grid.addWidget(v, row, col + 1)

        card_adv.add_widget(self._wrap_layout(adv_grid))
        layout.addWidget(card_adv)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _create_network_item(self, name: str, sub: str, icon: str, security: str) -> QWidget:
        item = QFrame()
        item.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.02);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                padding: 8px 14px;
            }
            QFrame:hover {
                background: rgba(255, 255, 255, 0.05);
                border-color: rgba(255, 255, 255, 0.16);
            }
        """)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        i_lbl = QLabel(icon)
        i_lbl.setStyleSheet("font-size: 16px;")
        layout.addWidget(i_lbl)

        info = QVBoxLayout()
        info.setSpacing(1)
        t_lbl = QLabel(name)
        t_lbl.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #ffffff;")
        s_lbl = QLabel(f"Sinyal: {sub}")
        s_lbl.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
        info.addWidget(t_lbl)
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        btn = QPushButton("Bağlan")
        btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                color: #ffffff;
                min-height: 28px;
                padding: 6px 12px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #3b82f6;
                border-color: #3b82f6;
            }
        """)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setIcon(SvgIconHelper.icon("link", "#ffffff", 12))
        btn.setIconSize(QSize(12, 12))
        btn.clicked.connect(lambda: self._on_connect_network(name, security))
        layout.addWidget(btn)

        return item

    def _create_device_item(self, icon: str, title: str, sub: str, action_txt: str, badge_txt: str = "") -> QWidget:
        item = QFrame()
        item.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.02);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                padding: 8px 10px;
            }
        """)
        layout = QHBoxLayout(item)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(10)

        i_lbl = QLabel(icon)
        i_lbl.setStyleSheet("font-size: 20px;")
        layout.addWidget(i_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        title_row = QHBoxLayout()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #ffffff;")
        title_row.addWidget(t_lbl)
        if badge_txt:
            b = StatusBadge(badge_txt, "success" if badge_txt == "Bağlı" else "info")
            title_row.addWidget(b)
        title_row.addStretch(1)
        info.addLayout(title_row)

        s_lbl = QLabel(sub)
        s_lbl.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        return item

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
            pwd, ok = QInputDialog.getText(self, "Ağa Bağlan", f"'{ssid}' ağı için Wi-Fi şifresi girin:", QLineEdit.Password)
            if not ok:
                return
        network_service.connect_wifi(ssid, pwd)
        self._init_ui()

    def _on_refresh_wifi(self):
        self.wifi_scanning = True
        self.btn_refresh.setText("🔄 Taranıyor...")
        QTimer.singleShot(100, self._do_wifi_scan)

    def _do_wifi_scan(self):
        network_service.scan_wifi()
        self.wifi_scanning = False
        self._init_ui()

