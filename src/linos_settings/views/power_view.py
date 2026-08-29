"""
LinOS Settings - Power & Battery View (Güç Ayarları)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout
)
from PySide6.QtCore import Qt, Signal
from src.linos_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_settings.widgets.battery_graph import BatteryHistoryGraph
from src.linos_shell.services.battery import battery_service
from src.linos_shell.core.config import config
from src.linos_shell.i18n import _


class PowerModeCard(QFrame):
    """
    Selectable option card for Power Saver / Balanced / Performance profiles.
    """
    selected = Signal(str)

    def __init__(self, mode_id: str, title: str, description: str, is_selected: bool = False, parent=None):
        super().__init__(parent)
        self.mode_id = mode_id
        self.is_selected = is_selected
        self.setCursor(Qt.PointingHandCursor)
        self._init_ui(title, description)

    def _init_ui(self, title: str, description: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)

        title_row = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        self.check_lbl = QLabel("✓" if self.is_selected else "")
        self.check_lbl.setStyleSheet("font-size: 13px; font-weight: bold; color: #34d399;")
        title_row.addWidget(self.title_lbl)
        title_row.addStretch(1)
        title_row.addWidget(self.check_lbl)
        layout.addLayout(title_row)

        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet("font-size: 12.5px; color: #a1a1aa;")
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)

        self.set_selected(self.is_selected)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.check_lbl.setText("✓" if selected else "")
        if selected:
            self.setStyleSheet("""
                QFrame {
                    background: rgba(16, 185, 129, 0.12);
                    border: 1.5px solid #10b981;
                    border-radius: 6px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame {
                    background: rgba(255, 255, 255, 0.02);
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    border-radius: 6px;
                }
                QFrame:hover {
                    border: 1px solid #10b981;
                    background: rgba(255, 255, 255, 0.04);
                }
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.mode_id)
        super().mousePressEvent(event)


class PowerView(QWidget):
    """
    Power management view: Battery status, 24h usage curve, power profiles, and auto saver.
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
        icon_lbl.setPixmap(SvgIconHelper.pixmap("battery", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("Power Settings"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

        battery_pct = battery_service.percentage
        is_charging = battery_service.is_charging
        current_profile = battery_service.power_profile

        # 1. Battery Header Card
        sec_bat = QLabel("Batarya Kullanımı")
        sec_bat.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        layout.addWidget(sec_bat)

        card_bat = SettingCard()

        bat_header = QHBoxLayout()
        bat_icon_box = QLabel("🔋")
        bat_icon_box.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #10b981, stop:1 #059669);
            border-radius: 8px;
            font-size: 24px;
            padding: 8px 12px;
        """)
        bat_header.addWidget(bat_icon_box)

        bat_info = QVBoxLayout()
        bat_info.setSpacing(2)
        pct_row = QHBoxLayout()
        pct_lbl = QLabel(f"%{battery_pct}")
        pct_lbl.setStyleSheet("font-size: 22px; font-weight: 800; color: #ffffff;")
        status_lbl = QLabel("⚡ Şarj Oluyor" if is_charging else "Pilde")
        status_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #34d399;" if is_charging else "font-size: 12px; color: #94a3b8;")
        pct_row.addWidget(pct_lbl)
        pct_row.addWidget(status_lbl)
        pct_row.addStretch(1)
        bat_info.addLayout(pct_row)

        sub_info = QLabel(f"{'Güç Tasarrufu aktif' if current_profile == 'power-saver' else ('Performans modu' if current_profile == 'performance' else 'Dengeli mod')} • Sağlık: %{battery_service.health_percent} • Döngü: {battery_service.cycle_count}")
        sub_info.setStyleSheet("font-size: 12.5px; color: #94a3b8;")
        bat_info.addWidget(sub_info)
        bat_header.addLayout(bat_info, 1)

        time_box = QVBoxLayout()
        time_box.setSpacing(1)
        lbl_rem = QLabel("Tahmini Kalan")
        lbl_rem.setStyleSheet("font-size: 12.5px; color: #71717a;")
        lbl_rem.setAlignment(Qt.AlignRight)
        lbl_time = QLabel("1s 12dk" if is_charging else "6s 24dk")
        lbl_time.setStyleSheet("font-size: 14px; font-weight: 700; color: #ffffff;")
        lbl_time.setAlignment(Qt.AlignRight)
        time_box.addWidget(lbl_rem)
        time_box.addWidget(lbl_time)
        bat_header.addLayout(time_box)

        card_bat.add_widget(self._wrap_layout(bat_header))
        card_bat.add_separator()

        # 24-Hour Graph
        self.graph = BatteryHistoryGraph([88, 85, 82, 80, 75, 70, 65, 58, 52, 48, 42, 80, 92, 90, 85, 80, 78, 72, 68, 62, 58, 85, 90, battery_pct])
        card_bat.add_widget(self.graph)

        # Time labels under graph
        time_lbls = QHBoxLayout()
        lbl_24h = QLabel("24s önce")
        lbl_24h.setStyleSheet("font-size: 10px; color: #71717a;")
        lbl_12h = QLabel("12s")
        lbl_12h.setStyleSheet("font-size: 10px; color: #71717a;")
        lbl_now = QLabel("Şimdi")
        lbl_now.setStyleSheet("font-size: 10px; color: #71717a;")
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
            ("Günlük Tüketim", "1.2 kWh", "↓ %8 dün", "#34d399"),
            ("Ekran Süresi", "4s 18dk", "bugün", "#94a3b8"),
            ("En Yoğun Uygulama", "🌐 Tarayıcı %24", "/ Firefox", "#94a3b8"),
        ]
        for col_idx, (st_title, st_val, st_sub, st_color) in enumerate(stats_data):
            box = QFrame()
            box.setStyleSheet("background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 6px;")
            b_l = QVBoxLayout(box)
            b_l.setContentsMargins(6, 6, 6, 6)
            b_l.setSpacing(1)
            b_l.addWidget(QLabel(st_title), 0, Qt.AlignCenter)
            v_l = QLabel(st_val)
            v_l.setStyleSheet("font-size: 12px; font-weight: 700; color: #ffffff;")
            b_l.addWidget(v_l, 0, Qt.AlignCenter)
            s_l = QLabel(st_sub)
            s_l.setStyleSheet(f"font-size: 10px; color: {st_color};")
            b_l.addWidget(s_l, 0, Qt.AlignCenter)
            stats_grid.addWidget(box, 0, col_idx)

        card_bat.add_widget(self._wrap_layout(stats_grid))
        layout.addWidget(card_bat)

        # 2. Power Profiles Section
        sec_prof = QLabel("Güç Modu")
        sec_prof.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_prof)

        prof_grid = QGridLayout()
        prof_grid.setSpacing(8)

        self.card_saver = PowerModeCard(
            "power-saver",
            "🌿 Güç Tasarrufu",
            "Maksimum pil ömrü. CPU/GPU kısılır, arka plan kısıtlanır, şeffaflık ve gölgeler kapalı.",
            current_profile == "power-saver"
        )
        self.card_saver.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_saver, 0, 0)

        self.card_balanced = PowerModeCard(
            "balanced",
            "⚖️ Dengeli",
            "Günlük kullanım için önerilen. Performans ve pil dengesi.",
            current_profile == "balanced"
        )
        self.card_balanced.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_balanced, 0, 1)

        self.card_perf = PowerModeCard(
            "performance",
            "🚀 Performans",
            "Maksimum hız. Oyun ve render için, pil daha hızlı tükenir.",
            current_profile == "performance"
        )
        self.card_perf.selected.connect(self._on_select_profile)
        prof_grid.addWidget(self.card_perf, 0, 2)

        layout.addLayout(prof_grid)

        # Auto Power Saver Toggle
        card_auto = SettingCard()
        auto_saver = bool(config.get("power.autoSaver", True))
        self.sw_auto = ToggleSwitch(auto_saver)
        self.sw_auto.toggled.connect(lambda c: config.set("power.autoSaver", c))
        row_auto = SettingRow("Otomatik Güç Tasarrufu", "Pil %20 altına düşünce otomatik olarak Güç Tasarrufu moduna geçer", self.sw_auto)
        card_auto.add_widget(row_auto)
        layout.addWidget(card_auto)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _on_select_profile(self, profile: str):
        battery_service.set_profile(profile)
        self._init_ui()
