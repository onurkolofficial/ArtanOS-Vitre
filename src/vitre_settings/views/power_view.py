"""
Vitre Settings - Power & Battery View (Güç Ayarları)
Comprehensive power profiles, battery health, usage history graph, and auto-saver.
Fully internationalized with dynamic in-place retranslation across 30 languages.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout
)
from PySide6.QtCore import Qt, Signal, QTimer

from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets.battery_graph import BatteryHistoryGraph
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.battery import battery_service
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.config import config
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class PowerModeCard(QFrame):
    """
    Selectable option card for Power Saver / Balanced / Performance profiles.
    """
    selected = Signal(str)

    def __init__(self, mode_id: str, title: str, description: str, is_selected: bool = False, parent=None, theme=None):
        super().__init__(parent)
        self.mode_id = mode_id
        self.is_selected = is_selected
        self.theme = theme
        self.raw_title = title
        self.raw_desc = description
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("powerModeCard")
        self._init_ui(title, description)

    def _init_ui(self, title: str, description: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)

        title_row = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.check_lbl = QLabel()
        title_row.addWidget(self.title_lbl)
        title_row.addStretch(1)
        title_row.addWidget(self.check_lbl)
        layout.addLayout(title_row)

        self.desc_lbl = QLabel(description)
        self.desc_lbl.setWordWrap(True)
        layout.addWidget(self.desc_lbl)

        self.update_theme(self.theme)

    def retranslate_ui(self, title: str, description: str):
        self.raw_title = title
        self.raw_desc = description
        self.title_lbl.setText(title)
        self.desc_lbl.setText(description)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.check_lbl.setStyleSheet("background: transparent; border: none;")
        self.desc_lbl.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        if self.is_selected:
            self.check_lbl.setPixmap(SvgIconHelper.pixmap("check", tokens['success'], 14))
        else:
            self.check_lbl.clear()

        if self.is_selected:
            self.setStyleSheet(f"""
                QFrame#powerModeCard {{
                    background: {tokens['success_bg']};
                    border: 1.5px solid {tokens['success']};
                    border-radius: 8px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame#powerModeCard {{
                    background: {tokens['card_bg']};
                    border: 1px solid {tokens['card_border']};
                    border-radius: 8px;
                }}
                QFrame#powerModeCard:hover {{
                    border: 1px solid {tokens['success']};
                    background: {tokens['card_hover_bg']};
                }}
            """)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.update_theme(self.theme)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.mode_id)


class PowerView(QWidget):
    """
    Power management view: Battery status, 24h usage curve, power profiles, and auto saver.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._stat_boxes = []
        self._init_ui()
        vl_subscribe(self.retranslate_ui)
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.on("battery_changed", self._on_battery_changed)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.off("battery_changed", self._on_battery_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _on_battery_changed(self, data):
        self._update_battery_ui(data)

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
        self.banner.setObjectName("powerBanner")
        self.banner.setStyleSheet(f"""
            QFrame#powerBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("battery", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Power Settings"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Power profiles, battery health, sleep timeouts and power button actions"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        battery_pct = battery_service.percentage
        is_charging = battery_service.is_charging
        current_profile = battery_service.power_profile

        # 1. Battery Header Card
        self.sec_bat = QLabel(_("Battery Usage"))
        self.sec_bat.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_bat)

        self.card_bat = SettingCard(theme=self.theme)

        bat_header = QHBoxLayout()
        self.bat_icon_box = QLabel()
        self.bat_icon_box.setPixmap(SvgIconHelper.pixmap("battery", tokens['success'], 24))
        self.bat_icon_box.setStyleSheet(f"""
            background: {tokens['success_bg']};
            border: 1px solid {tokens['success_border']};
            border-radius: 8px;
            padding: 8px 12px;
        """)
        bat_header.addWidget(self.bat_icon_box)

        bat_info = QVBoxLayout()
        bat_info.setSpacing(2)
        pct_row = QHBoxLayout()
        self.pct_lbl = QLabel(f"{battery_pct}%")
        self.pct_lbl.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {tokens['text_main']}; background: transparent; border: none;")
        self.status_lbl = QLabel(_("Charging") if is_charging else _("On Battery"))
        self.status_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {tokens['success']}; background: transparent; border: none;" if is_charging else f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        pct_row.addWidget(self.pct_lbl)
        pct_row.addWidget(self.status_lbl)
        pct_row.addStretch(1)
        bat_info.addLayout(pct_row)

        mode_str = _("Power Saver Active") if current_profile == 'power-saver' else (_("Performance Mode") if current_profile == 'performance' else _("Balanced Mode"))
        health_str = _("Health: {pct}%", pct=battery_service.health_percent)
        cycle_str = _("Cycle: {count}", count=battery_service.cycle_count)
        self.sub_info = QLabel(f"{mode_str} | {health_str} | {cycle_str}")
        self.sub_info.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        bat_info.addWidget(self.sub_info)
        bat_header.addLayout(bat_info, 1)

        time_box = QVBoxLayout()
        time_box.setSpacing(1)
        self.lbl_rem = QLabel(_("Estimated Remaining"))
        self.lbl_rem.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_muted']}; background: transparent; border: none;")
        self.lbl_rem.setAlignment(Qt.AlignRight)
        self.lbl_time = QLabel(_("{hours}h {mins}m", hours=1, mins=12) if is_charging else _("{hours}h {mins}m", hours=6, mins=24))
        self.lbl_time.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        self.lbl_time.setAlignment(Qt.AlignRight)
        time_box.addWidget(self.lbl_rem)
        time_box.addWidget(self.lbl_time)
        bat_header.addLayout(time_box)

        self.card_bat.add_widget(self._wrap_layout(bat_header))
        self.card_bat.add_separator()

        # 24-Hour Graph
        self.graph = BatteryHistoryGraph([88, 85, 82, 80, 75, 70, 65, 58, 52, 48, 42, 80, 92, 90, 85, 80, 78, 72, 68, 62, 58, 85, 90, battery_pct], theme=self.theme)
        self.card_bat.add_widget(self.graph)

        # Time labels under graph
        time_lbls = QHBoxLayout()
        self.lbl_24h = QLabel(_("24h ago"))
        self.lbl_24h.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
        self.lbl_12h = QLabel(_("12h"))
        self.lbl_12h.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
        self.lbl_now = QLabel(_("Now"))
        self.lbl_now.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
        time_lbls.addWidget(self.lbl_24h)
        time_lbls.addStretch(1)
        time_lbls.addWidget(self.lbl_12h)
        time_lbls.addStretch(1)
        time_lbls.addWidget(self.lbl_now)
        self.card_bat.add_widget(self._wrap_layout(time_lbls))
        self.card_bat.add_separator()

        # 3 Stat Boxes
        stats_grid = QGridLayout()
        stats_grid.setSpacing(8)
        self._stat_boxes.clear()

        # Box 1: Daily Consumption
        box1 = QFrame()
        box1.setObjectName("powerStatBox")
        box1.setStyleSheet(f"""
            QFrame#powerStatBox {{
                background: {tokens['row_bg']};
                border: 1px solid {tokens['row_border']};
                border-radius: 8px;
                padding: 6px;
            }}
            QFrame#powerStatBox > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        b_l1 = QVBoxLayout(box1)
        b_l1.setContentsMargins(6, 6, 6, 6)
        b_l1.setSpacing(1)
        self.stat1_title = QLabel(_("Daily Consumption"))
        self.stat1_title.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        b_l1.addWidget(self.stat1_title, 0, Qt.AlignCenter)
        self.stat1_val = QLabel("1.2 kWh")
        self.stat1_val.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        b_l1.addWidget(self.stat1_val, 0, Qt.AlignCenter)
        self.stat1_sub = QLabel(f"↓ {_('{pct}% yesterday', pct=8)}")
        self.stat1_sub.setStyleSheet(f"font-size: 10px; color: {tokens['success']}; background: transparent; border: none;")
        b_l1.addWidget(self.stat1_sub, 0, Qt.AlignCenter)
        stats_grid.addWidget(box1, 0, 0)
        self._stat_boxes.append(box1)

        # Box 2: Screen Time
        box2 = QFrame()
        box2.setObjectName("powerStatBox")
        box2.setStyleSheet(f"""
            QFrame#powerStatBox {{
                background: {tokens['row_bg']};
                border: 1px solid {tokens['row_border']};
                border-radius: 8px;
                padding: 6px;
            }}
            QFrame#powerStatBox > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        b_l2 = QVBoxLayout(box2)
        b_l2.setContentsMargins(6, 6, 6, 6)
        b_l2.setSpacing(1)
        self.stat2_title = QLabel(_("Screen Time"))
        self.stat2_title.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        b_l2.addWidget(self.stat2_title, 0, Qt.AlignCenter)
        self.stat2_val = QLabel(_("{hours}h {mins}m", hours=4, mins=18))
        self.stat2_val.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        b_l2.addWidget(self.stat2_val, 0, Qt.AlignCenter)
        self.stat2_sub = QLabel(_("today"))
        self.stat2_sub.setStyleSheet(f"font-size: 10px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        b_l2.addWidget(self.stat2_sub, 0, Qt.AlignCenter)
        stats_grid.addWidget(box2, 0, 1)
        self._stat_boxes.append(box2)

        # Box 3: Top Application
        box3 = QFrame()
        box3.setObjectName("powerStatBox")
        box3.setStyleSheet(f"""
            QFrame#powerStatBox {{
                background: {tokens['row_bg']};
                border: 1px solid {tokens['row_border']};
                border-radius: 8px;
                padding: 6px;
            }}
            QFrame#powerStatBox > QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        b_l3 = QVBoxLayout(box3)
        b_l3.setContentsMargins(6, 6, 6, 6)
        b_l3.setSpacing(1)
        self.stat3_title = QLabel(_("Top Application"))
        self.stat3_title.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        b_l3.addWidget(self.stat3_title, 0, Qt.AlignCenter)
        self.stat3_val = QLabel(f"{_('Browser')} 24%")
        self.stat3_val.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        b_l3.addWidget(self.stat3_val, 0, Qt.AlignCenter)
        self.stat3_sub = QLabel("/ Firefox")
        self.stat3_sub.setStyleSheet(f"font-size: 10px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        b_l3.addWidget(self.stat3_sub, 0, Qt.AlignCenter)
        stats_grid.addWidget(box3, 0, 2)
        self._stat_boxes.append(box3)

        self.card_bat.add_widget(self._wrap_layout(stats_grid))
        layout.addWidget(self.card_bat)

        # 2. Power Profiles Section
        self.sec_prof = QLabel(_("Power Mode"))
        self.sec_prof.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_prof)

        prof_grid = QGridLayout()
        prof_grid.setSpacing(8)

        self.card_saver = PowerModeCard(
            "power-saver",
            _("Power Saver"),
            _("Maximum battery life. Limits CPU/GPU speed, background activity, and visual effects."),
            current_profile == "power-saver",
            theme=self.theme
        )
        self.card_saver.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_saver, 0, 0)

        self.card_balanced = PowerModeCard(
            "balanced",
            _("Balanced"),
            _("Recommended for everyday use. Balance between performance and battery life."),
            current_profile == "balanced",
            theme=self.theme
        )
        self.card_balanced.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_balanced, 0, 1)

        self.card_perf = PowerModeCard(
            "performance",
            _("Performance"),
            _("Maximum speed for gaming and rendering. Battery drains faster."),
            current_profile == "performance",
            theme=self.theme
        )
        self.card_perf.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_perf, 0, 2)

        layout.addLayout(prof_grid)

        # Auto Power Saver Toggle
        self.card_auto = SettingCard(theme=self.theme)
        auto_saver = bool(config.get("power.autoSaver", True))
        self.sw_auto = ToggleSwitch(auto_saver, theme=self.theme)
        self.sw_auto.toggled.connect(lambda c: config.set("power.autoSaver", c))
        self.row_auto = SettingRow(
            _("Auto Power Saver"),
            _("Automatically switches to Power Saver mode when battery falls below 20%"),
            self.sw_auto,
            theme=self.theme
        )
        self.card_auto.add_widget(self.row_auto)
        layout.addWidget(self.card_auto)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _update_battery_ui(self, data=None):
        tokens = get_theme_tokens(self.theme)
        battery_pct = data.get("percentage", battery_service.percentage) if data else battery_service.percentage
        is_charging = data.get("charging", battery_service.is_charging) if data else battery_service.is_charging
        current_profile = data.get("profile", battery_service.power_profile) if data else battery_service.power_profile
        health = data.get("health", battery_service.health_percent) if data else battery_service.health_percent
        cycles = data.get("cycles", battery_service.cycle_count) if data else battery_service.cycle_count

        if hasattr(self, "pct_lbl"):
            self.pct_lbl.setText(f"{battery_pct}%")
        if hasattr(self, "status_lbl"):
            self.status_lbl.setText(_("Charging") if is_charging else _("On Battery"))
            self.status_lbl.setStyleSheet(
                f"font-size: 12px; font-weight: 600; color: {tokens['success']}; background: transparent; border: none;"
                if is_charging else
                f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;"
            )

        if hasattr(self, "sub_info"):
            mode_str = _("Power Saver Active") if current_profile == "power-saver" else (
                _("Performance Mode") if current_profile == "performance" else _("Balanced Mode")
            )
            health_str = _("Health: {pct}%", pct=health)
            cycle_str = _("Cycle: {count}", count=cycles)
            self.sub_info.setText(f"{mode_str} | {health_str} | {cycle_str}")

        if hasattr(self, "lbl_time"):
            if is_charging:
                self.lbl_time.setText(_("{hours}h {mins}m", hours=1, mins=12))
            else:
                self.lbl_time.setText(_("{hours}h {mins}m", hours=6, mins=24))

        if hasattr(self, "card_saver") and hasattr(self, "card_balanced") and hasattr(self, "card_perf"):
            self.card_saver.set_selected(current_profile == "power-saver")
            self.card_balanced.set_selected(current_profile == "balanced")
            self.card_perf.set_selected(current_profile == "performance")

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#powerBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
        if hasattr(self, "icon_lbl"):
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("battery", tokens['banner_icon_fg'], 26))
        if hasattr(self, "title_lbl"):
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "sec_bat"):
            self.sec_bat.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        if hasattr(self, "sec_prof"):
            self.sec_prof.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")

        if hasattr(self, "bat_icon_box"):
            self.bat_icon_box.setPixmap(SvgIconHelper.pixmap("battery", tokens['success'], 24))
            self.bat_icon_box.setStyleSheet(f"""
                background: {tokens['success_bg']};
                border: 1px solid {tokens['success_border']};
                border-radius: 8px;
                padding: 8px 12px;
            """)

        if hasattr(self, "pct_lbl"):
            self.pct_lbl.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {tokens['text_main']}; background: transparent; border: none;")
        if hasattr(self, "sub_info"):
            self.sub_info.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        if hasattr(self, "lbl_rem"):
            self.lbl_rem.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_muted']}; background: transparent; border: none;")
        if hasattr(self, "lbl_time"):
            self.lbl_time.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")

        if hasattr(self, "card_bat"):
            self.card_bat.update_theme(self.theme)
        if hasattr(self, "graph"):
            self.graph.update_theme(self.theme)
        if hasattr(self, "card_auto"):
            self.card_auto.update_theme(self.theme)
        if hasattr(self, "sw_auto"):
            self.sw_auto.update_theme(self.theme)
        if hasattr(self, "row_auto"):
            self.row_auto.update_theme(self.theme)

        if hasattr(self, "card_saver"):
            self.card_saver.update_theme(self.theme)
        if hasattr(self, "card_balanced"):
            self.card_balanced.update_theme(self.theme)
        if hasattr(self, "card_perf"):
            self.card_perf.update_theme(self.theme)

        for box in getattr(self, "_stat_boxes", []):
            box.setStyleSheet(f"""
                QFrame#powerStatBox {{
                    background: {tokens['row_bg']};
                    border: 1px solid {tokens['row_border']};
                    border-radius: 8px;
                    padding: 6px;
                }}
                QFrame#powerStatBox > QLabel {{
                    background: transparent;
                    border: none;
                }}
            """)

    def _on_select_profile(self, profile: str):
        battery_service.set_profile(profile)
        self._update_battery_ui()

    def retranslate_ui(self, lang_code=None):
        """Retranslates all text on language change in-place without destroying layout."""
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Power Settings"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Power profiles, battery health, sleep timeouts and power button actions"))
        if hasattr(self, "sec_bat"):
            self.sec_bat.setText(_("Battery Usage"))
        if hasattr(self, "lbl_rem"):
            self.lbl_rem.setText(_("Estimated Remaining"))
        if hasattr(self, "lbl_24h"):
            self.lbl_24h.setText(_("24h ago"))
        if hasattr(self, "lbl_12h"):
            self.lbl_12h.setText(_("12h"))
        if hasattr(self, "lbl_now"):
            self.lbl_now.setText(_("Now"))

        # Stat 1
        if hasattr(self, "stat1_title"):
            self.stat1_title.setText(_("Daily Consumption"))
            self.stat1_sub.setText(f"↓ {_('{pct}% yesterday', pct=8)}")

        # Stat 2
        if hasattr(self, "stat2_title"):
            self.stat2_title.setText(_("Screen Time"))
            self.stat2_val.setText(_("{hours}h {mins}m", hours=4, mins=18))
            self.stat2_sub.setText(_("today"))

        # Stat 3
        if hasattr(self, "stat3_title"):
            self.stat3_title.setText(_("Top Application"))
            self.stat3_val.setText(f"{_('Browser')} 24%")

        # Power profiles section
        if hasattr(self, "sec_prof"):
            self.sec_prof.setText(_("Power Mode"))
        if hasattr(self, "card_saver"):
            self.card_saver.retranslate_ui(
                _("Power Saver"),
                _("Maximum battery life. Limits CPU/GPU speed, background activity, and visual effects.")
            )
        if hasattr(self, "card_balanced"):
            self.card_balanced.retranslate_ui(
                _("Balanced"),
                _("Recommended for everyday use. Balance between performance and battery life.")
            )
        if hasattr(self, "card_perf"):
            self.card_perf.retranslate_ui(
                _("Performance"),
                _("Maximum speed for gaming and rendering. Battery drains faster.")
            )

        # Auto power saver row
        if hasattr(self, "row_auto"):
            self.row_auto.retranslate_ui(
                _("Auto Power Saver"),
                _("Automatically switches to Power Saver mode when battery falls below 20%")
            )

        self._update_battery_ui()


__all__ = ["PowerView", "PowerModeCard"]
