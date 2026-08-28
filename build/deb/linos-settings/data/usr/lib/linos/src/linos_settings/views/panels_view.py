"""
LinOS Settings - Quick Settings & Notifications View (Hızlı Ayarlar & Bildirimler)
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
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
