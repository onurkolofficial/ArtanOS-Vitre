"""
Vitre Settings - Network & Internet View (Ağ ve İnternet)
"""

from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame, QInputDialog, QLineEdit, QSizePolicy
)
from PySide6.QtCore import Qt, QTimer, QSize
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid, VitreButton, VitreText, VitreInput
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.layouts.switches import ToggleSwitch
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.network import network_service
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _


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
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("network_changed", self._on_external_network_changed)
        except Exception:
            pass

    def _on_external_network_changed(self, data=None):
        if not isinstance(data, dict):
            return
        if hasattr(self, "sw_wifi") and self.sw_wifi:
            w_on = bool(data.get("wifi_enabled", network_service.wifi_enabled))
            if self.sw_wifi.isChecked() != w_on:
                self.sw_wifi.blockSignals(True)
                self.sw_wifi.setChecked(w_on)
                self.sw_wifi.blockSignals(False)
        if hasattr(self, "sw_hotspot") and self.sw_hotspot:
            hs_on = bool(data.get("hotspot_enabled", network_service.hotspot_enabled))
            if self.sw_hotspot.isChecked() != hs_on:
                self.sw_hotspot.blockSignals(True)
                self.sw_hotspot.setChecked(hs_on)
                self.sw_hotspot.blockSignals(False)
        if hasattr(self, "sw_airplane") and self.sw_airplane:
            ap_on = bool(data.get("airplane_mode", network_service.airplane_mode))
            if self.sw_airplane.isChecked() != ap_on:
                self.sw_airplane.blockSignals(True)
                self.sw_airplane.setChecked(ap_on)
                self.sw_airplane.blockSignals(False)

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = VitreLayout.vertical(self, spacing=12, margins=(0, 0, 0, 0))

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
        b_layout = VitreLayout.horizontal(self.banner, spacing=16, margins=(18, 18, 18, 18))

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

        info_col = VitreLayout.vertical(spacing=2)
        self.title_lbl = QLabel(_("Network & Internet"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Wi-Fi networks, Ethernet connections, IP configuration and internet access"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Wi-Fi Section
        self.sec_wifi = QLabel(_("Wireless Network (Wi-Fi)"))
        self.sec_wifi.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_wifi)

        card_wifi = SettingCard(theme=self.theme)
        self.sw_wifi = ToggleSwitch(is_wifi_on)
        self.sw_wifi.toggled.connect(self._on_toggle_wifi)
        row_wifi = SettingRow(_("Wi-Fi"), _("Search for wireless networks and connect automatically"), self.sw_wifi, theme=self.theme)
        card_wifi.add_widget(row_wifi)

        if is_wifi_on:
            card_wifi.add_separator()

            # Connected Network Item (if connected)
            if is_connected and active_ssid not in ("Bağlı Değil", "Bağlantı Yok", "Kapalı", "Disconnected", "No Connection", "Off"):
                lbl_connected = QLabel(_("CONNECTED NETWORK"))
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
                cf_layout = VitreLayout.horizontal(conn_frame, spacing=12, margins=(12, 10, 12, 10))

                c_icon = QLabel()
                c_icon.setFixedSize(28, 28)
                c_icon.setAlignment(Qt.AlignCenter)
                c_icon.setPixmap(SvgIconHelper.pixmap("wifi", tokens['accent'], 20))
                c_icon.setStyleSheet("background: transparent; border: none;")
                cf_layout.addWidget(c_icon)

                c_info = VitreLayout.vertical(spacing=3)
                c_title_row = VitreLayout.horizontal()
                c_title = QLabel(active_ssid)
                c_title.setStyleSheet(f"font-size: 13.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
                c_badge = StatusBadge(_("Connected"), "success", theme=self.theme)
                c_title_row.addWidget(c_title)
                c_title_row.addWidget(c_badge)
                c_title_row.addStretch(1)
                c_info.addLayout(c_title_row)

                unavailable = _("Not available")
                sig_str = _("Signal: {signal}% • IP: {ip} • Gateway: {gateway}").format(
                    signal=network_service.signal_strength,
                    ip=hw_info.get("ipv4") or unavailable,
                    gateway=hw_info.get("gateway") or unavailable,
                )
                c_sub = QLabel(sig_str)
                c_sub.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
                c_sub.setWordWrap(True)
                c_sub.setMinimumWidth(0)
                c_sub.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                c_info.addWidget(c_sub)
                cf_layout.addLayout(c_info, 1)

                btn_disc = QPushButton(format_btn_text(_("Disconnect")))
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
                btn_disc.setIcon(SvgIconHelper.fixed_icon("close", tokens['danger'], 12))
                btn_disc.setIconSize(QSize(12, 12))
                btn_disc.clicked.connect(self._on_disconnect_wifi)
                cf_layout.addWidget(btn_disc)
                card_wifi.add_widget(conn_frame)

            # Available networks header
            avail_header = VitreLayout.horizontal()
            lbl_avail = QLabel(_("AVAILABLE NETWORKS"))
            lbl_avail.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {tokens['text_muted']}; letter-spacing: 0.5px; background: transparent; border: none;")
            avail_header.addWidget(lbl_avail)
            avail_header.addStretch(1)

            refresh_txt = _("Refresh") if not self.wifi_scanning else _("Scanning...")
            self.btn_refresh = QPushButton(format_btn_text(refresh_txt))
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
            self.btn_refresh.setIcon(SvgIconHelper.fixed_icon("refresh", tokens['btn_text'], 13))
            self.btn_refresh.setIconSize(QSize(13, 13))
            self.btn_refresh.clicked.connect(self._on_refresh_wifi)
            avail_header.addWidget(self.btn_refresh)
            card_wifi.add_widget(self._wrap_layout(avail_header))

            # Available networks list from the real nmcli-backed service.
            # Never fall back to demo SSIDs: an empty list must stay empty.
            nets = network_service.available_networks or []
            if not nets:
                empty_lbl = QLabel(_("No Wi-Fi networks found. Try refreshing the scan."))
                empty_lbl.setStyleSheet(
                    f"font-size: 12px; color: {tokens['text_muted']}; "
                    "background: transparent; border: none; padding: 8px 0;"
                )
                empty_lbl.setWordWrap(True)
                card_wifi.add_widget(empty_lbl)
            for n in nets:
                if is_connected and n.get("ssid") == active_ssid:
                    continue
                net_name = n.get("ssid", _("Unknown Network"))
                sec = n.get("security", "WPA2")
                sec_disp = _("Open") if str(sec).strip().lower() in ("açık", "open") else sec
                sig = n.get("signal", 50)
                sub_txt = f"{sig}% • {sec_disp}"
                icon = "wifi"
                net_row = self._create_network_item(net_name, sub_txt, icon, sec, tokens)
                card_wifi.add_widget(net_row)

        layout.addWidget(card_wifi)

        # 3. Ethernet Section
        self.sec_eth = QLabel(_("Wired Network (Ethernet)"))
        self.sec_eth.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_eth)

        card_eth = SettingCard(theme=self.theme)
        is_eth_up = "UP" in hw_info.get("ethernet_status", "")
        eth_badge_str = _("Connected") if is_eth_up else _("Disconnected")
        eth_sub = _("Status: {status} • MAC: {mac} • Driver: {driver}").format(
            status=hw_info.get("ethernet_status", "eth0"),
            mac=hw_info.get("mac", ""),
            driver=hw_info.get("driver", ""),
        )
        eth_item = self._create_device_item("network", _("Ethernet Interface"), eth_sub, _("Properties"), eth_badge_str, tokens)
        card_eth.add_widget(eth_item)
        layout.addWidget(card_eth)

        # 4. VPN Section
        self.sec_vpn = QLabel(_("Virtual Private Network (VPN)"))
        self.sec_vpn.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_vpn)

        card_vpn = SettingCard(theme=self.theme)
        self.sw_vpn = ToggleSwitch(False)
        row_vpn = SettingRow(_("VPN Connection"), _("Secure encrypted network tunnel (WireGuard / OpenVPN)"), self.sw_vpn, theme=self.theme)
        card_vpn.add_widget(row_vpn)
        layout.addWidget(card_vpn)

        # 5. Mobile Hotspot & Airplane Mode
        self.sec_hotspot = QLabel(_("Mobile Hotspot and Airplane Mode"))
        self.sec_hotspot.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_hotspot)

        card_modes = SettingCard(theme=self.theme)
        self.sw_hotspot = ToggleSwitch(network_service.hotspot_enabled)
        self.sw_hotspot.toggled.connect(self._on_toggle_hotspot)
        hotspot_sub = _("Network Name: {name} • Wi-Fi Sharing").format(name=network_service.hotspot_ssid)
        row_hotspot = SettingRow(_("Mobile Hotspot"), hotspot_sub, self.sw_hotspot, theme=self.theme)
        card_modes.add_widget(row_hotspot)
        card_modes.add_separator()

        # Hotspot SSID configuration row
        self.txt_hotspot_ssid = QLineEdit(network_service.hotspot_ssid)
        self.txt_hotspot_ssid.setFixedWidth(160)
        self.txt_hotspot_ssid.setStyleSheet(f"""
            QLineEdit {{
                background: {tokens['input_bg']};
                color: {tokens['text_main']};
                border: 1px solid {tokens['card_border']};
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border-color: {tokens['accent']};
            }}
        """)
        row_ssid = SettingRow(_("Hotspot Name (SSID)"), _("Name broadcasted to other devices"), self.txt_hotspot_ssid, theme=self.theme)
        card_modes.add_widget(row_ssid)
        card_modes.add_separator()

        # Hotspot Password configuration row
        pwd_box_widget = QWidget()
        pwd_layout = VitreLayout.horizontal(pwd_box_widget, spacing=6, margins=(0, 0, 0, 0))

        self.txt_hotspot_pwd = QLineEdit(network_service.hotspot_password)
        self.txt_hotspot_pwd.setFixedWidth(120)
        self.txt_hotspot_pwd.setStyleSheet(f"""
            QLineEdit {{
                background: {tokens['input_bg']};
                color: {tokens['text_main']};
                border: 1px solid {tokens['card_border']};
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border-color: {tokens['accent']};
            }}
        """)

        self.btn_save_hotspot = QPushButton(format_btn_text(_("Save")))
        self.btn_save_hotspot.setCursor(Qt.PointingHandCursor)
        self.btn_save_hotspot.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['accent']};
                color: #ffffff;
                font-weight: 600;
                font-size: 11px;
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
            }}
            QPushButton:hover {{
                opacity: 0.9;
            }}
        """)
        self.btn_save_hotspot.clicked.connect(self._on_save_hotspot_config)

        pwd_layout.addWidget(self.txt_hotspot_pwd)
        pwd_layout.addWidget(self.btn_save_hotspot)

        row_pwd = SettingRow(_("Hotspot Password"), _("WPA2 Personal key (minimum 8 characters)"), pwd_box_widget, theme=self.theme)
        card_modes.add_widget(row_pwd)
        card_modes.add_separator()

        self.sw_airplane = ToggleSwitch(network_service.airplane_mode)
        self.sw_airplane.toggled.connect(self._on_toggle_airplane)
        row_airplane = SettingRow(_("Airplane Mode"), _("Disables Wi-Fi, Bluetooth and all wireless communication"), self.sw_airplane, theme=self.theme)
        card_modes.add_widget(row_airplane)
        layout.addWidget(card_modes)

        # 6. Advanced Hardware & Network Info Card
        self.sec_adv = QLabel(_("Advanced Network & Hardware Details"))
        self.sec_adv.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_adv)

        card_adv = SettingCard(theme=self.theme)
        adv_grid = VitreLayout.grid(spacing=8)
        adv_grid.setColumnStretch(0, 0)
        adv_grid.setColumnStretch(1, 1)
        adv_grid.setColumnStretch(2, 0)
        adv_grid.setColumnStretch(3, 1)

        unavailable = _("Not available")
        adv_data = [
            (_("IPv4 Address:"), hw_info.get("ipv4") or unavailable),
            (_("Subnet Mask:"), hw_info.get("subnet") or unavailable),
            (_("Gateway:"), hw_info.get("gateway") or unavailable),
            (_("DNS Servers:"), hw_info.get("dns") or unavailable),
            (_("Physical MAC:"), hw_info.get("mac") or unavailable),
            (_("Hardware Adapter:"), hw_info.get("adapter") or unavailable),
            (_("Kernel Driver:"), hw_info.get("driver") or unavailable),
            (_("Connection Type:"), (network_service.connection_type or unavailable).upper()),
        ]

        for idx, (label, val) in enumerate(adv_data):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{label}</b>")
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            v.setWordWrap(True)
            v.setMinimumWidth(0)
            v.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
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
        layout = VitreLayout.horizontal(item, spacing=12, margins=(10, 8, 10, 8))

        i_lbl = QLabel()
        i_lbl.setStyleSheet("background: transparent; border: none;")
        i_lbl.setPixmap(SvgIconHelper.pixmap(icon if icon else "wifi", tokens['accent'], 18))
        layout.addWidget(i_lbl)

        info = VitreLayout.vertical(spacing=2)
        t_lbl = QLabel(name)
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        s_lbl = QLabel(_("Signal: {sub}").format(sub=sub))
        s_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        info.addWidget(t_lbl)
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        btn = QPushButton(format_btn_text(_("Connect")))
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
        btn.setIcon(SvgIconHelper.fixed_icon("link", tokens['btn_text'], 12))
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
        layout = VitreLayout.horizontal(item, spacing=12, margins=(10, 8, 10, 8))

        i_lbl = QLabel()
        i_lbl.setStyleSheet("background: transparent; border: none;")
        i_lbl.setPixmap(SvgIconHelper.pixmap(icon if icon else "network", tokens['accent'], 20))
        layout.addWidget(i_lbl)

        info = VitreLayout.vertical(spacing=2)
        title_row = VitreLayout.horizontal()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        title_row.addWidget(t_lbl)
        if badge_txt:
            is_connected_badge = badge_txt in (_("Connected"), "Bağlı", "Connected")
            b = StatusBadge(badge_txt, "success" if is_connected_badge else "info", theme=self.theme)
            title_row.addWidget(b)
        title_row.addStretch(1)
        info.addLayout(title_row)

        s_lbl = QLabel(sub)
        s_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        s_lbl.setWordWrap(True)
        s_lbl.setMinimumWidth(0)
        s_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        if action_txt:
            btn = QPushButton(format_btn_text(action_txt))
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
            btn.setIcon(SvgIconHelper.fixed_icon("sliders", tokens['btn_text'], 12))
            btn.setIconSize(QSize(12, 12))
            layout.addWidget(btn)

        return item

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def retranslate_ui(self):
        """Retranslate entire view on dynamic locale change."""
        self._init_ui()

    def _on_toggle_vpn(self, vpn_name: str, enable: bool):
        network_service.connect_vpn(vpn_name)
        self._init_ui()

    def _on_toggle_wifi(self, checked: bool):
        network_service.toggle_wifi(checked)
        self._init_ui()

    def _on_disconnect_wifi(self):
        network_service.disconnect_wifi()
        self._init_ui()

    def _on_toggle_hotspot(self, checked: bool):
        network_service.toggle_hotspot(checked)
        self._init_ui()

    def _on_save_hotspot_config(self):
        new_ssid = self.txt_hotspot_ssid.text().strip()
        new_pwd = self.txt_hotspot_pwd.text().strip()
        if len(new_pwd) < 8:
            self.txt_hotspot_pwd.setStyleSheet(f"border: 1px solid #ef4444; border-radius: 6px; padding: 4px 8px; font-size: 12px; color: {self.txt_hotspot_pwd.palette().text().color().name()};")
            return
        network_service.set_hotspot_config(new_ssid, new_pwd)
        self.btn_save_hotspot.setText(format_btn_text(_("Saved!")))
        QTimer.singleShot(1200, lambda: self._init_ui())

    def _on_toggle_airplane(self, checked: bool):
        network_service.toggle_airplane_mode(checked)
        self._init_ui()

    def _on_connect_network(self, ssid: str, security: str):
        pwd = ""
        if security.lower() not in ("open", "açık"):
            from src.vitre_ui import VitreInputDialog
            from PySide6.QtWidgets import QLineEdit
            pwd, ok = VitreInputDialog.getText(
                parent=self.window() or self,
                title=_("Connect to Network"),
                label=_("Enter Wi-Fi password for '{ssid}':").format(ssid=ssid),
                echo=QLineEdit.EchoMode.Password,
            )
            if not ok:
                return
        network_service.connect_wifi(ssid, pwd)
        self._init_ui()

    def _on_refresh_wifi(self):
        self.wifi_scanning = True
        self.btn_refresh.setText(format_btn_text(_("Scanning...")))
        QTimer.singleShot(100, self._do_wifi_scan)

    def _do_wifi_scan(self):
        if hasattr(network_service, "scan_wifi_async"):
            def _done(_res):
                self.wifi_scanning = False
                QTimer.singleShot(0, self._init_ui)
            network_service.scan_wifi_async(on_done=_done)
        else:
            network_service.scan_wifi()
            self.wifi_scanning = False
            self._init_ui()
