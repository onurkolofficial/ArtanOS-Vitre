"""
Vitre Settings - Quick Settings & Notifications View (Hızlı Ayarlar & Bildirimler)
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PySide6.QtCore import Qt
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch, SegmentedButtonGroup
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


class PanelsView(QWidget):
    """
    Control Center & Notifications panel behavior (fullscreen toggles, tile column counts).
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("panelsBanner")
        self.banner.setStyleSheet(f"""
            QFrame#panelsBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("sliders", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Quick Settings & Notifications"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Hızlı erişim anahtarları, denetim merkezi düzeni ve bildirim paneli ayarları"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        notif_full = bool(config.get("notifications.fullscreen", False))
        qs_full = bool(config.get("quickSettings.fullscreen", False))
        qs_cols = str(config.get("quickSettings.columns", 2))

        # 1. Notifications Section
        self.sec_notif = QLabel("Bildirim Merkezi")
        self.sec_notif.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_notif)

        card_notif = SettingCard(theme=self.theme)
        self.sw_notif_full = ToggleSwitch(notif_full, theme=self.theme)
        self.sw_notif_full.toggled.connect(self._on_toggle_notif_full)
        row_nf = SettingRow("Tam ekran panel", "Bildirim merkezi yüksekliğini tam ekran yapar, kapalı iken içerik kadar olur", self.sw_notif_full, theme=self.theme)
        card_notif.add_widget(row_nf)
        card_notif.add_separator()

        all_events = bool(config.get("notifications.allEvents", False))
        self.sw_all_events = ToggleSwitch(all_events, theme=self.theme)
        self.sw_all_events.toggled.connect(self._on_toggle_all_events)
        row_ae = SettingRow(
            _("Bütün olay bildirimlerini etkinleştir"),
            _("Masaüstü, dosya işlemleri, tema, panel, duvar kağıdı, ağ ve sistem ayar değişikliklerinde bildirim gösterir"),
            self.sw_all_events,
            theme=self.theme
        )
        card_notif.add_widget(row_ae)
        layout.addWidget(card_notif)

        # 2. Quick Settings Section
        self.sec_qs = QLabel("Hızlı Ayarlar Paneli")
        self.sec_qs.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_qs)

        card_qs = SettingCard(theme=self.theme)
        self.sw_qs_full = ToggleSwitch(qs_full, theme=self.theme)
        self.sw_qs_full.toggled.connect(self._on_toggle_qs_full)
        row_qf = SettingRow("Tam ekran panel", "Hızlı ayarlar panel yüksekliğini tam ekran yapar, kapalı iken içerik kadar olur", self.sw_qs_full, theme=self.theme)
        card_qs.add_widget(row_qf)
        card_qs.add_separator()

        self.btn_cols = SegmentedButtonGroup([("1", "1"), ("2", "2"), ("3", "3")], qs_cols, theme=self.theme)
        self.btn_cols.selection_changed.connect(self._on_cols_changed)
        row_cols = SettingRow("Buton sütun sayısı", "Hızlı ayarlar ızgarasında bir satırda kaç buton gösterileceği", self.btn_cols, theme=self.theme)
        card_qs.add_widget(row_cols)

        layout.addWidget(card_qs)
        layout.addStretch(1)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_toggle_notif_full(self, checked: bool):
        config.set("notifications.fullscreen", checked)
        from src.vitre_shell.core.event_bus import bus
        bus.emit("notification_fullscreen_changed", checked)

    def _on_toggle_all_events(self, checked: bool):
        config.set("notifications.allEvents", checked)
        from src.vitre_shell.core.event_bus import bus
        bus.emit("all_events_notification_changed", checked)

    def _on_toggle_qs_full(self, checked: bool):
        config.set("quickSettings.fullscreen", checked)
        from src.vitre_shell.core.event_bus import bus
        bus.emit("quick_settings_fullscreen_changed", checked)

    def _on_cols_changed(self, val: str):
        c = int(val)
        config.set("quickSettings.columns", c)
        from src.vitre_shell.core.event_bus import bus
        bus.emit("quick_settings_columns_changed", c)
