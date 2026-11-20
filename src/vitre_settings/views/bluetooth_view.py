"""
Vitre Settings - Bluetooth View (Bluetooth)
"""

from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame
)
from PySide6.QtCore import Qt, QTimer, QSize
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid, VitreButton, VitreText
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.layouts.switches import ToggleSwitch
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.bluetooth import bluetooth_service
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _


class BluetoothView(QWidget):
    """
    Bluetooth management view: Hardware state, scanning, paired devices, and BlueZ properties.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.bt_scanning = False
        self._init_ui()
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("bluetooth_changed", self._on_external_bt_changed)
        except Exception:
            pass

    def _on_external_bt_changed(self, data=None):
        if not isinstance(data, dict):
            return
        if hasattr(self, "sw_bt") and self.sw_bt:
            bt_on = bool(data.get("enabled", bluetooth_service.is_enabled))
            if self.sw_bt.isChecked() != bt_on:
                self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = VitreLayout.vertical(self, spacing=12, margins=(0, 0, 0, 0))

        tokens = get_theme_tokens(self.theme)
        is_bt_on = bluetooth_service.is_enabled
        adapter_info = bluetooth_service.get_adapter_info()

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("btBanner")
        self.banner.setStyleSheet(f"""
            QFrame#btBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("bluetooth", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = VitreLayout.vertical(spacing=2)
        self.title_lbl = QLabel(_("Bluetooth"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Wireless device pairing, Bluetooth adapter and peripherals"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Bluetooth State Section
        self.sec_bt = QLabel(_("Bluetooth Status"))
        self.sec_bt.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_bt)

        card_bt = SettingCard(theme=self.theme)
        self.sw_bt = ToggleSwitch(is_bt_on)
        self.sw_bt.toggled.connect(self._on_toggle_bt)
        row_bt = SettingRow(
            _("Bluetooth"),
            _("On • Discoverable by other devices") if is_bt_on else _("Off"),
            self.sw_bt,
            theme=self.theme
        )
        card_bt.add_widget(row_bt)
        layout.addWidget(card_bt)

        if is_bt_on:
            # 3. Paired Devices Header & Scan Button
            paired_header = VitreLayout.horizontal()
            self.lbl_paired = QLabel(_("Paired Devices"))
            self.lbl_paired.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
            paired_header.addWidget(self.lbl_paired)
            paired_header.addStretch(1)

            scan_btn_text = f"  {_('Searching for devices…')}" if self.bt_scanning else f"  {_('Search for Devices')}"
            self.btn_scan = QPushButton(scan_btn_text)
            self.btn_scan.setIcon(SvgIconHelper.fixed_icon("search", tokens['btn_text'], 13))
            self.btn_scan.setIconSize(QSize(13, 13))
            self.btn_scan.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    border: 1px solid {tokens['btn_border']};
                    color: {tokens['btn_text']};
                    padding: 6px 14px;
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
            self.btn_scan.setCursor(Qt.PointingHandCursor)
            self.btn_scan.clicked.connect(self._on_scan_bt)
            paired_header.addWidget(self.btn_scan)
            layout.addLayout(paired_header)

            # Paired Devices List Card
            card_paired = SettingCard(theme=self.theme)
            paired_devices = bluetooth_service.devices
            if not paired_devices:
                no_dev = QLabel(_("No paired or saved Bluetooth devices found."))
                no_dev.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; padding: 12px; background: transparent; border: none;")
                card_paired.add_widget(no_dev)
            else:
                for dev in paired_devices:
                    icon = "bluetooth"
                    name = dev.get("name") or _("Unknown Device")
                    mac = dev.get("mac", "")
                    is_active = dev.get("connected", False)
                    bat = dev.get("battery")
                    subtext = f"MAC: {mac}"
                    if bat is not None:
                        subtext += f" | {_('Battery: {pct}%', pct=bat)}"
                    if is_active:
                        subtext += f" | {_('Active Connection')}"

                    action_txt = _("Disconnect") if is_active else _("Connect")
                    action_type = "disconnect" if is_active else "connect"
                    badge_txt = _("Connected") if is_active else _("Paired")
                    dev_widget = self._create_bt_device_item(
                        icon, name, subtext, action_txt, badge_txt, is_active,
                        mac=mac, is_paired=True, tokens=tokens, action_type=action_type
                    )
                    card_paired.add_widget(dev_widget)

            layout.addWidget(card_paired)

            # 4. Discovered Nearby Devices (if scanning or available)
            if self.bt_scanning or bluetooth_service.nearby_devices:
                self.sec_nearby = QLabel(_("Discovered Nearby Devices"))
                self.sec_nearby.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
                layout.addWidget(self.sec_nearby)

                card_nearby = SettingCard(theme=self.theme)
                nearby_list = bluetooth_service.nearby_devices
                if not nearby_list:
                    lbl_search = QLabel(_("Scanning for nearby devices…"))
                    lbl_search.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; padding: 10px; background: transparent; border: none;")
                    card_nearby.add_widget(lbl_search)
                else:
                    for dev in nearby_list:
                        icon = "bluetooth"
                        name = dev.get("name") or _("Unknown Device")
                        mac = dev.get("mac", "")
                        dev_widget = self._create_bt_device_item(
                            icon, name, f"MAC: {mac}", _("Pair"), "", False,
                            mac=mac, is_paired=False, tokens=tokens, action_type="pair"
                        )
                        card_nearby.add_widget(dev_widget)
                layout.addWidget(card_nearby)

            # 5. Advanced Hardware Info
            self.sec_props = QLabel(_("Bluetooth Properties & Protocol"))
            self.sec_props.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
            layout.addWidget(self.sec_props)

            card_props = SettingCard(theme=self.theme)
            grid = VitreLayout.grid(spacing=8)
            unavailable = _("Not available")
            props_data = [
                (_("Adapter MAC:"), adapter_info.get("mac") or unavailable),
                (_("Device Name:"), adapter_info.get("name") or unavailable),
                (_("Version:"), adapter_info.get("version") or unavailable),
                (_("Protocol:"), adapter_info.get("subsystem") or unavailable),
            ]
            for idx, (label, val) in enumerate(props_data):
                row = idx // 2
                col = (idx % 2) * 2
                lbl = QLabel(f"<b>{label}</b>")
                lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
                v = QLabel(val)
                v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
                grid.addWidget(lbl, row, col)
                grid.addWidget(v, row, col + 1)
            card_props.add_widget(self._wrap_layout(grid))
            layout.addWidget(card_props)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _create_bt_device_item(
        self, icon: str, title: str, sub: str, action_txt: str,
        badge_txt: str, is_active: bool, mac: str = "",
        is_paired: bool = True, tokens: dict = None, action_type: str = "connect"
    ) -> QWidget:
        tokens = tokens or get_theme_tokens(self.theme)
        item = QFrame()
        item.setObjectName("btDevItem")
        bg_style = tokens['highlight_bg'] if is_active else tokens['row_bg']
        bdr_style = tokens['highlight_border'] if is_active else tokens['row_border']
        item.setStyleSheet(f"""
            QFrame#btDevItem {{
                background: {bg_style};
                border: 1px solid {bdr_style};
                border-radius: 8px;
            }}
            QFrame#btDevItem:hover {{
                background: {tokens['row_hover_bg']};
            }}
            QFrame#btDevItem > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        layout = VitreLayout.horizontal(item, spacing=12, margins=(10, 8, 10, 8))

        i_lbl = QLabel()
        i_lbl.setPixmap(SvgIconHelper.pixmap("bluetooth", tokens['accent'] if is_active else tokens['text_secondary'], 20))
        i_lbl.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(i_lbl)

        info = VitreLayout.vertical(spacing=2)
        title_row = VitreLayout.horizontal()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        title_row.addWidget(t_lbl)
        if badge_txt:
            badge_kind = "success" if is_active else "info"
            b = StatusBadge(badge_txt, badge_kind, theme=self.theme)
            title_row.addWidget(b)
        title_row.addStretch(1)
        info.addLayout(title_row)

        s_lbl = QLabel(sub)
        s_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        btn = QPushButton(action_txt)
        btn_danger = (action_type == "disconnect")
        bg_col = tokens['danger_bg'] if btn_danger else tokens['btn_bg']
        brd_col = tokens['danger_border'] if btn_danger else tokens['btn_border']
        txt_col = tokens['danger'] if btn_danger else tokens['btn_text']
        hov_bg = tokens['danger'] if btn_danger else tokens['btn_hover_bg']

        btn.setStyleSheet(f"""
            QPushButton {{
                background: {bg_col};
                border: 1px solid {brd_col};
                color: {txt_col};
                padding: 4px 12px;
                min-height: 28px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {hov_bg};
                border-color: {hov_bg};
                color: #ffffff;
            }}
        """)
        btn.setCursor(Qt.PointingHandCursor)

        if action_type == "disconnect":
            btn.clicked.connect(lambda: self._on_disconnect_device(mac))
        elif action_type == "connect":
            btn.clicked.connect(lambda: self._on_connect_device(mac))
        elif action_type == "pair":
            btn.clicked.connect(lambda: self._on_pair_device(mac))

        layout.addWidget(btn)
        return item

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def retranslate_ui(self):
        """Retranslate entire view on dynamic locale change."""
        self._init_ui()

    def _on_toggle_bt(self, checked: bool):
        bluetooth_service.set_enabled(checked)
        self._init_ui()

    def _on_scan_bt(self):
        self.bt_scanning = True
        self._init_ui()
        QTimer.singleShot(50, self._do_bt_scan)

    def _do_bt_scan(self):
        if hasattr(bluetooth_service, "scan_devices_async"):
            def _done(_res):
                self.bt_scanning = False
                QTimer.singleShot(0, self._init_ui)
            bluetooth_service.scan_devices_async(on_done=_done)
        else:
            bluetooth_service.scan_devices()
            self.bt_scanning = False
            self._init_ui()

    def _on_connect_device(self, mac: str):
        bluetooth_service.connect_device(mac)
        self._init_ui()

    def _on_disconnect_device(self, mac: str):
        bluetooth_service.disconnect_device(mac)
        self._init_ui()

    def _on_pair_device(self, mac: str):
        bluetooth_service.pair_device(mac)
        self._init_ui()
