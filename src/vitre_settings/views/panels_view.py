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
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class PanelsView(QWidget):
    """
    Control Center & Notifications panel behavior (fullscreen toggles, tile column counts).
    Supports dynamic in-place retranslation and theme updating without layout recreation.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()
        try:
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui(lang_code)

    def _init_ui(self):
        if self.layout() is not None:
            self.retranslate_ui()
            return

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

        self.sub_lbl = QLabel(_("Quick access toggles, control center layout and notification panel settings"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        notif_full = bool(config.get("notifications.fullscreen", False))
        qs_full = bool(config.get("quickSettings.fullscreen", False))
        qs_cols = str(config.get("quickSettings.columns", 2))

        # 1. Notifications Section
        self.sec_notif = QLabel(_("Notification Center"))
        self.sec_notif.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_notif)

        self.card_notif = SettingCard(theme=self.theme)
        self.sw_notif_full = ToggleSwitch(notif_full, theme=self.theme)
        self.sw_notif_full.toggled.connect(self._on_toggle_notif_full)
        self.row_nf = SettingRow(
            _("Fullscreen Panel"),
            _("Makes notification center height fullscreen, fits content when off"),
            self.sw_notif_full,
            theme=self.theme
        )
        self.card_notif.add_widget(self.row_nf)
        self.card_notif.add_separator()

        all_events = bool(config.get("notifications.allEvents", False))
        self.sw_all_events = ToggleSwitch(all_events, theme=self.theme)
        self.sw_all_events.toggled.connect(self._on_toggle_all_events)
        self.row_ae = SettingRow(
            _("Enable all event notifications"),
            _("Shows notifications on desktop, file operations, theme, panel, wallpaper, network and system setting changes"),
            self.sw_all_events,
            theme=self.theme
        )
        self.card_notif.add_widget(self.row_ae)
        layout.addWidget(self.card_notif)

        # 2. Quick Settings Section
        self.sec_qs = QLabel(_("Quick Settings Panel"))
        self.sec_qs.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_qs)

        self.card_qs = SettingCard(theme=self.theme)
        self.sw_qs_full = ToggleSwitch(qs_full, theme=self.theme)
        self.sw_qs_full.toggled.connect(self._on_toggle_qs_full)
        self.row_qf = SettingRow(
            _("Fullscreen Panel"),
            _("Makes quick settings panel height fullscreen, fits content when off"),
            self.sw_qs_full,
            theme=self.theme
        )
        self.card_qs.add_widget(self.row_qf)
        self.card_qs.add_separator()

        self.btn_cols = SegmentedButtonGroup([("1", "1"), ("2", "2"), ("3", "3")], qs_cols, theme=self.theme)
        self.btn_cols.selection_changed.connect(self._on_cols_changed)
        self.row_cols = SettingRow(
            _("Button Column Count"),
            _("Number of buttons displayed per row in quick settings grid"),
            self.btn_cols,
            theme=self.theme
        )
        self.card_qs.add_widget(self.row_cols)

        layout.addWidget(self.card_qs)
        layout.addStretch(1)

    def retranslate_ui(self, lang_code: str = None):
        """Retranslates all labels and descriptions in-place."""
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Quick Settings & Notifications"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Quick access toggles, control center layout and notification panel settings"))

        # 1. Notifications Section
        if hasattr(self, "sec_notif"):
            self.sec_notif.setText(_("Notification Center"))
        if hasattr(self, "row_nf"):
            self.row_nf.retranslate_ui(
                _("Fullscreen Panel"),
                _("Makes notification center height fullscreen, fits content when off")
            )
        if hasattr(self, "row_ae"):
            self.row_ae.retranslate_ui(
                _("Enable all event notifications"),
                _("Shows notifications on desktop, file operations, theme, panel, wallpaper, network and system setting changes")
            )

        # 2. Quick Settings Section
        if hasattr(self, "sec_qs"):
            self.sec_qs.setText(_("Quick Settings Panel"))
        if hasattr(self, "row_qf"):
            self.row_qf.retranslate_ui(
                _("Fullscreen Panel"),
                _("Makes quick settings panel height fullscreen, fits content when off")
            )
        if hasattr(self, "row_cols"):
            self.row_cols.retranslate_ui(
                _("Button Column Count"),
                _("Number of buttons displayed per row in quick settings grid")
            )

    def update_theme(self, theme=None):
        """Live theme update without destroying the widget layout."""
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#panelsBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("sliders", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "sec_notif"):
            self.sec_notif.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        if hasattr(self, "sec_qs"):
            self.sec_qs.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")

        if hasattr(self, "card_notif"):
            self.card_notif.update_theme(self.theme)
        if hasattr(self, "card_qs"):
            self.card_qs.update_theme(self.theme)
        if hasattr(self, "sw_notif_full"):
            self.sw_notif_full.update_theme(self.theme)
        if hasattr(self, "sw_all_events"):
            self.sw_all_events.update_theme(self.theme)
        if hasattr(self, "sw_qs_full"):
            self.sw_qs_full.update_theme(self.theme)
        if hasattr(self, "btn_cols"):
            self.btn_cols.update_theme(self.theme)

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
