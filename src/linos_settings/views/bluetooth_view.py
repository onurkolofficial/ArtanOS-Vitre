"""
LinOS Settings - Bluetooth View (Bluetooth)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QGridLayout
)
from PySide6.QtCore import Qt, QTimer
from src.linos_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_shell.services.bluetooth import bluetooth_service
from src.linos_shell.i18n import _


class BluetoothView(QWidget):
    """
    Bluetooth management view: Hardware state, scanning, paired devices, and BlueZ properties.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.bt_scanning = False
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        is_bt_on = bluetooth_service.is_enabled

        # 1. Hardware Status Banner
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(37, 99, 235, 0.18), stop:1 rgba(99, 102, 241, 0.08));
                border: 1px solid rgba(59, 130, 246, 0.35);
                border-radius: 8px;
                padding: 12px 16px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(12, 12, 12, 12)
        b_layout.setSpacing(12)

        icon_lbl = QLabel("🔷")
        icon_lbl.setStyleSheet("font-size: 26px;")
        b_layout.addWidget(icon_lbl)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        title = QLabel("Intel Wireless Bluetooth 5.3")
        title.setStyleSheet("font-size: 14px; font-weight: 700; color: #ffffff;")
        sub = QLabel("Cihaz Adı: <b>Onur-PC</b> • Donanım Algılandı & Aktif")
        sub.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        info_layout.addWidget(title)
        info_layout.addWidget(sub)
        b_layout.addLayout(info_layout, 1)

        badge = StatusBadge("Donanım Hazır", "success")
        b_layout.addWidget(badge, 0, Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(banner)

        # 2. Bluetooth State Section
        sec_bt = QLabel("Bluetooth Durumu")
        sec_bt.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_bt)

        card_bt = SettingCard()
        self.sw_bt = ToggleSwitch(is_bt_on)
        self.sw_bt.toggled.connect(self._on_toggle_bt)
        row_bt = SettingRow(
            "Bluetooth",
            "Açık • Diğer cihazlar tarafından bulunabilir" if is_bt_on else "Kapalı",
            self.sw_bt
        )
        card_bt.add_widget(row_bt)
        layout.addWidget(card_bt)

        if is_bt_on:
            # 3. Paired Devices Header & Scan Button
            paired_header = QHBoxLayout()
            lbl_paired = QLabel("Eşleşmiş Cihazlar")
            lbl_paired.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
            paired_header.addWidget(lbl_paired)
            paired_header.addStretch(1)

            self.btn_scan = QPushButton("🔍 Cihazlar Aranıyor..." if self.bt_scanning else "🔍 Yeni Cihaz Ara")
            self.btn_scan.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.06);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    color: #ffffff;
                    padding: 4px 10px;
                    border-radius: 4px;
                    font-size: 11px;
                    font-weight: 600;
                }
                QPushButton:hover {
                    background: #3b82f6;
                    border-color: #3b82f6;
                }
            """)
            self.btn_scan.setCursor(Qt.PointingHandCursor)
            self.btn_scan.clicked.connect(self._on_scan_bt)
            paired_header.addWidget(self.btn_scan)
            layout.addLayout(paired_header)

            # Paired Devices List Card
            card_paired = SettingCard()
            devices = [
                ("🎧", "Sony WH-1000XM5", "Ses Çıkışı / Mikrofon • Pil: %85 • LDAC Yüksek Kalite", "Bağlantıyı Kes", "Bağlı", True),
                ("🖱️", "Logitech MX Master 3S", "Giriş Aygıtı • Pil: %90 • BLE Bağlantısı", "Bağlan", "Eşleşti", False),
                ("⌨️", "Keychron K2 Wireless", "Mekanik Klavye • Hazır", "Bağlan", "Eşleşti", False),
            ]
            for icon, name, subtext, action_txt, badge_txt, is_active in devices:
                dev_widget = self._create_bt_device_item(icon, name, subtext, action_txt, badge_txt, is_active)
                card_paired.add_widget(dev_widget)
            layout.addWidget(card_paired)

            # 4. Discovered Nearby Devices (if scanning)
            if self.bt_scanning:
                sec_nearby = QLabel("Yakındaki Bulunan Cihazlar")
                sec_nearby.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
                layout.addWidget(sec_nearby)

                card_nearby = SettingCard()
                nearby_list = [
                    ("📱", "Galaxy S24 Ultra", "Akıllı Telefon"),
                    ("🎮", "Xbox Wireless Controller", "Oyun Kolu"),
                    ("🔊", "JBL Flip 6", "Bluetooth Hoparlör"),
                ]
                for icon, name, subtext in nearby_list:
                    dev_widget = self._create_bt_device_item(icon, name, subtext, "Eşleştir", "", False)
                    card_nearby.add_widget(dev_widget)
                layout.addWidget(card_nearby)

            # 5. Advanced Hardware Info
            sec_props = QLabel("Bluetooth Özellikleri & Protokol")
            sec_props.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
            layout.addWidget(sec_props)

            card_props = SettingCard()
            grid = QGridLayout()
            grid.setSpacing(8)
            props_data = [
                ("Adaptör MAC:", "04:7B:CB:88:99:AA"),
                ("Bluetooth Sürümü:", "5.3 (LMP 12)"),
                ("Desteklenen Profiller:", "A2DP, AVRCP, HFP, HID, OBEX"),
                ("Linux Subsystem:", "BlueZ 5.66 (Debian Linux)"),
            ]
            for idx, (label, val) in enumerate(props_data):
                row = idx // 2
                col = (idx % 2) * 2
                lbl = QLabel(f"<b>{label}</b>")
                lbl.setStyleSheet("font-size: 12px; color: #a1a1aa;")
                v = QLabel(val)
                v.setStyleSheet("font-size: 12px; color: #ffffff;")
                grid.addWidget(lbl, row, col)
                grid.addWidget(v, row, col + 1)
            card_props.add_widget(self._wrap_layout(grid))
            layout.addWidget(card_props)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _create_bt_device_item(self, icon: str, title: str, sub: str, action_txt: str, badge_txt: str, is_active: bool) -> QWidget:
        item = QFrame()
        bg_style = "background: rgba(59, 130, 246, 0.1); border-color: rgba(59, 130, 246, 0.35);" if is_active else "background: rgba(255, 255, 255, 0.02); border-color: rgba(255, 255, 255, 0.08);"
        item.setStyleSheet(f"""
            QFrame {{
                {bg_style}
                border-width: 1px;
                border-style: solid;
                border-radius: 6px;
                padding: 8px 10px;
            }}
            QFrame:hover {{
                background: rgba(255, 255, 255, 0.05);
                border-color: rgba(255, 255, 255, 0.16);
            }}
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
        s_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        info.addWidget(s_lbl)
        layout.addLayout(info, 1)

        btn = QPushButton(action_txt)
        btn_danger = (action_txt == "Bağlantıyı Kes")
        bg_col = "rgba(239, 68, 68, 0.15)" if btn_danger else "rgba(255, 255, 255, 0.06)"
        brd_col = "rgba(239, 68, 68, 0.35)" if btn_danger else "rgba(255, 255, 255, 0.12)"
        txt_col = "#f87171" if btn_danger else "#ffffff"
        hov_bg = "#ef4444" if btn_danger else "#3b82f6"

        btn.setStyleSheet(f"""
            QPushButton {{
                background: {bg_col};
                border: 1px solid {brd_col};
                color: {txt_col};
                padding: 4px 10px;
                border-radius: 4px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {hov_bg};
                border-color: {hov_bg};
                color: #ffffff;
            }}
        """)
        btn.setCursor(Qt.PointingHandCursor)
        layout.addWidget(btn)

        return item

    def _on_toggle_bt(self, checked: bool):
        bluetooth_service.toggle()
        self._init_ui()

    def _on_scan_bt(self):
        self.bt_scanning = True
        self._init_ui()
        QTimer.singleShot(1500, self._finish_bt_scan)

    def _finish_bt_scan(self):
        self.bt_scanning = False
        self._init_ui()
