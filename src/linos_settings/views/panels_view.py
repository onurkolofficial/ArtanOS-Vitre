"""
LinOS Settings - Quick Settings & Notifications View (Hızlı Ayarlar & Bildirimler)
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PySide6.QtCore import Qt
from src.linos_settings.widgets.cards import SettingCard, SettingRow
from src.linos_settings.widgets.switches import ToggleSwitch, SegmentedButtonGroup
from src.linos_shell.core.config import config
from src.linos_shell.i18n import _


class PanelsView(QWidget):
    """
    Control Center & Notifications panel behavior (fullscreen toggles, tile column counts).
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 1. Blue Header Banner — temiz, ek kartlar olmadan
        # 1. Blue Header Banner — temiz, ek kartlar olmadan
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
        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        icon_lbl.setPixmap(SvgIconHelper.pixmap("sliders", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("Quick Settings & Notifications"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

        notif_full = bool(config.get("notifications.fullscreen", False))
        qs_full = bool(config.get("quickSettings.fullscreen", False))
        qs_cols = str(config.get("quickSettings.columns", 2))

        # 1. Notifications Section
        sec_notif = QLabel("Bildirim Merkezi")
        sec_notif.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        layout.addWidget(sec_notif)

        card_notif = SettingCard()
        self.sw_notif_full = ToggleSwitch(notif_full)
        self.sw_notif_full.toggled.connect(self._on_toggle_notif_full)
        row_nf = SettingRow("Tam ekran panel", "Bildirim merkezi yüksekliğini tam ekran yapar, kapalı iken içerik kadar olur", self.sw_notif_full)
        card_notif.add_widget(row_nf)
        layout.addWidget(card_notif)

        # 2. Quick Settings Section
        sec_qs = QLabel("Hızlı Ayarlar Paneli")
        sec_qs.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_qs)

        card_qs = SettingCard()
        self.sw_qs_full = ToggleSwitch(qs_full)
        self.sw_qs_full.toggled.connect(self._on_toggle_qs_full)
        row_qf = SettingRow("Tam ekran panel", "Hızlı ayarlar panel yüksekliğini tam ekran yapar, kapalı iken içerik kadar olur", self.sw_qs_full)
        card_qs.add_widget(row_qf)
        card_qs.add_separator()

        self.btn_cols = SegmentedButtonGroup([("1", "1"), ("2", "2"), ("3", "3")], qs_cols)
        self.btn_cols.selection_changed.connect(self._on_cols_changed)
        row_cols = SettingRow("Buton sütun sayısı", "Hızlı ayarlar ızgarasında bir satırda kaç buton gösterileceği", self.btn_cols)
        card_qs.add_widget(row_cols)

        layout.addWidget(card_qs)
        layout.addStretch(1)

    def _on_toggle_notif_full(self, checked: bool):
        config.set("notifications.fullscreen", checked)

    def _on_toggle_qs_full(self, checked: bool):
        config.set("quickSettings.fullscreen", checked)

    def _on_cols_changed(self, val: str):
        config.set("quickSettings.columns", int(val))
