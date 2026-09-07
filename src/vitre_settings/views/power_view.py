"""
Vitre Settings - Power & Battery View (Güç Ayarları)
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
from src.vitre_shell.i18n import _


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

        self.sub_lbl = QLabel(_("Enerji profilleri, pil sağlığı, uyku zaman aşımları ve güç düğmesi eylemleri"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        battery_pct = battery_service.percentage
        is_charging = battery_service.is_charging
        current_profile = battery_service.power_profile

        # 1. Battery Header Card
        self.sec_bat = QLabel("Batarya Kullanımı")
        self.sec_bat.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_bat)

        card_bat = SettingCard(theme=self.theme)

        bat_header = QHBoxLayout()
        bat_icon_box = QLabel()
        bat_icon_box.setPixmap(SvgIconHelper.pixmap("battery", tokens['success'], 24))
        bat_icon_box.setStyleSheet(f"""
            background: {tokens['success_bg']};
            border: 1px solid {tokens['success_border']};
            border-radius: 8px;
            padding: 8px 12px;
        """)
        bat_header.addWidget(bat_icon_box)

        bat_info = QVBoxLayout()
        bat_info.setSpacing(2)
        pct_row = QHBoxLayout()
        pct_lbl = QLabel(f"%{battery_pct}")
        pct_lbl.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {tokens['text_main']}; background: transparent; border: none;")
        status_lbl = QLabel("Şarj Oluyor" if is_charging else "Pilde")
        status_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {tokens['success']}; background: transparent; border: none;" if is_charging else f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        pct_row.addWidget(pct_lbl)
        pct_row.addWidget(status_lbl)
        pct_row.addStretch(1)
        bat_info.addLayout(pct_row)

        sub_info = QLabel(f"{'Güç Tasarrufu aktif' if current_profile == 'power-saver' else ('Performans modu' if current_profile == 'performance' else 'Dengeli mod')} | Sağlık: %{battery_service.health_percent} | Döngü: {battery_service.cycle_count}")
        sub_info.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        bat_info.addWidget(sub_info)
        bat_header.addLayout(bat_info, 1)

        time_box = QVBoxLayout()
        time_box.setSpacing(1)
        lbl_rem = QLabel("Tahmini Kalan")
        lbl_rem.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_muted']}; background: transparent; border: none;")
        lbl_rem.setAlignment(Qt.AlignRight)
        lbl_time = QLabel("1s 12dk" if is_charging else "6s 24dk")
        lbl_time.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        lbl_time.setAlignment(Qt.AlignRight)
        time_box.addWidget(lbl_rem)
        time_box.addWidget(lbl_time)
        bat_header.addLayout(time_box)

        card_bat.add_widget(self._wrap_layout(bat_header))
        card_bat.add_separator()

        # 24-Hour Graph
        self.graph = BatteryHistoryGraph([88, 85, 82, 80, 75, 70, 65, 58, 52, 48, 42, 80, 92, 90, 85, 80, 78, 72, 68, 62, 58, 85, 90, battery_pct], theme=self.theme)
        card_bat.add_widget(self.graph)

        # Time labels under graph
        time_lbls = QHBoxLayout()
        lbl_24h = QLabel("24s önce")
        lbl_24h.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
        lbl_12h = QLabel("12s")
        lbl_12h.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
        lbl_now = QLabel("Şimdi")
        lbl_now.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
        time_lbls.addWidget(lbl_24h)
        time_lbls.addStretch(1)
        time_lbls.addWidget(lbl_12h)
        time_lbls.addStretch(1)
        time_lbls.addWidget(lbl_now)
        card_bat.add_widget(self._wrap_layout(time_lbls))
        card_bat.add_separator()

        # 3 Stat Boxes
        stats_grid = QGridLayout()
        stats_grid.setSpacing(8)

        stats_data = [
            ("Günlük Tüketim", "1.2 kWh", "↓ %8 dün", tokens['success']),
            ("Ekran Süresi", "4s 18dk", "bugün", tokens['text_secondary']),
            ("En Yoğun Uygulama", "Tarayıcı %24", "/ Firefox", tokens['text_secondary']),
        ]
        for col_idx, (st_title, st_val, st_sub, st_color) in enumerate(stats_data):
            box = QFrame()
            box.setObjectName("powerStatBox")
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
            b_l = QVBoxLayout(box)
            b_l.setContentsMargins(6, 6, 6, 6)
            b_l.setSpacing(1)
            t_l = QLabel(st_title)
            t_l.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            b_l.addWidget(t_l, 0, Qt.AlignCenter)
            v_l = QLabel(st_val)
            v_l.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
            b_l.addWidget(v_l, 0, Qt.AlignCenter)
            s_l = QLabel(st_sub)
            s_l.setStyleSheet(f"font-size: 10px; color: {st_color}; background: transparent; border: none;")
            b_l.addWidget(s_l, 0, Qt.AlignCenter)
            stats_grid.addWidget(box, 0, col_idx)

        card_bat.add_widget(self._wrap_layout(stats_grid))
        layout.addWidget(card_bat)

        # 2. Power Profiles Section
        self.sec_prof = QLabel("Güç Modu")
        self.sec_prof.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_prof)

        prof_grid = QGridLayout()
        prof_grid.setSpacing(8)

        self.card_saver = PowerModeCard(
            "power-saver",
            "Güç Tasarrufu",
            "Maksimum pil ömrü. CPU/GPU kısılır, arka plan kısıtlanır, şeffaflık ve gölgeler kapalı.",
            current_profile == "power-saver",
            theme=self.theme
        )
        self.card_saver.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_saver, 0, 0)

        self.card_balanced = PowerModeCard(
            "balanced",
            "Dengeli",
            "Günlük kullanım için önerilen. Performans ve pil dengesi.",
            current_profile == "balanced",
            theme=self.theme
        )
        self.card_balanced.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_balanced, 0, 1)

        self.card_perf = PowerModeCard(
            "performance",
            "Performans",
            "Maksimum hız. Oyun ve render için, pil daha hızlı tükenir.",
            current_profile == "performance",
            theme=self.theme
        )
        self.card_perf.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_perf, 0, 2)

        layout.addLayout(prof_grid)

        # Auto Power Saver Toggle
        card_auto = SettingCard(theme=self.theme)
        auto_saver = bool(config.get("power.autoSaver", True))
        self.sw_auto = ToggleSwitch(auto_saver, theme=self.theme)
        self.sw_auto.toggled.connect(lambda c: config.set("power.autoSaver", c))
        row_auto = SettingRow("Otomatik Güç Tasarrufu", "Pil %20 altına düşünce otomatik olarak Güç Tasarrufu moduna geçer", self.sw_auto, theme=self.theme)
        card_auto.add_widget(row_auto)
        layout.addWidget(card_auto)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_select_profile(self, profile: str):
        battery_service.set_profile(profile)
        if hasattr(self, "card_saver") and hasattr(self, "card_balanced") and hasattr(self, "card_perf"):
            self.card_saver.set_selected(profile == "power-saver")
            self.card_balanced.set_selected(profile == "balanced")
            self.card_perf.set_selected(profile == "performance")
