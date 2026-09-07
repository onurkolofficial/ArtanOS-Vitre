"""
Vitre Settings - Date & Time View (Tarih & Saat)
"""

import shutil
import subprocess
import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QDateEdit, QTimeEdit
)
from PySide6.QtCore import Qt, QTimer, QDate, QTime, QDateTime, QSize
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets.dropdown import QVitreDropDown
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _

logger = logging.getLogger("Artan Linux.DateTime")


class DatetimeView(QWidget):
    """
    Date, time, NTP synchronization, timezones, and regional date/time formats.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.auto_datetime = True
        self._has_timedatectl = shutil.which("timedatectl") is not None
        self._init_ui()

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start()
        self._update_clock()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # 1. Header Banner with Live Clock Display
        self.banner = QFrame()
        self.banner.setObjectName("datetimeBanner")
        self.banner.setStyleSheet(f"""
            QFrame#datetimeBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("clock", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_box = QVBoxLayout()
        info_box.setSpacing(2)
        self.title_lbl = QLabel(_("Date & Time"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_box.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Saat dilimi, otomatik ağ saati eşitleme (NTP) ve saat biçimleri"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_box.addWidget(self.sub_lbl)
        b_layout.addLayout(info_box)

        b_layout.addStretch(1)

        self.lbl_live_time = QLabel()
        self.lbl_live_time.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                font-weight: 600;
                color: {tokens['banner_text']};
                background: {tokens['banner_icon_bg']};
                padding: 6px 14px;
                border-radius: 8px;
                border: none;
            }}
        """)
        b_layout.addWidget(self.lbl_live_time, 0, Qt.AlignVCenter)
        layout.addWidget(self.banner)


        # 2. Date & Time Automatic vs Manual
        self.sec_time = QLabel("Tarih ve Saat Ayarları")
        self.sec_time.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_time)

        card_time = SettingCard(theme=self.theme)
        self.sw_auto = ToggleSwitch(self.auto_datetime, theme=self.theme)
        self.sw_auto.toggled.connect(self._on_toggle_auto)
        row_auto = SettingRow("Otomatik tarih ve saat (NTP)", "Ağ üzerinden (pool.ntp.org) otomatik eşzamanlama yap", self.sw_auto, theme=self.theme)
        card_time.add_widget(row_auto)

        if not self.auto_datetime:
            card_time.add_separator()
            manual_box = QHBoxLayout()

            d_box = QVBoxLayout()
            d_lbl = QLabel("TARİH")
            d_lbl.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {tokens['text_muted']}; background: transparent; border: none;")
            self.date_edit = QDateEdit(QDate.currentDate())
            self.date_edit.setCalendarPopup(True)
            self.date_edit.setStyleSheet(f"""
                QDateEdit {{
                    background: {tokens['input_bg']};
                    border: 1px solid {tokens['input_border']};
                    border-radius: 6px;
                    padding: 6px 12px;
                    color: {tokens['text_main']};
                    font-size: 12.5px;
                }}
            """)
            d_box.addWidget(d_lbl)
            d_box.addWidget(self.date_edit)
            manual_box.addLayout(d_box, 1)

            t_box = QVBoxLayout()
            t_lbl = QLabel("SAAT")
            t_lbl.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {tokens['text_muted']}; background: transparent; border: none;")
            self.time_edit = QTimeEdit(QTime.currentTime())
            self.time_edit.setStyleSheet(f"""
                QTimeEdit {{
                    background: {tokens['input_bg']};
                    border: 1px solid {tokens['input_border']};
                    border-radius: 6px;
                    padding: 6px 12px;
                    color: {tokens['text_main']};
                    font-size: 12.5px;
                }}
            """)
            t_box.addWidget(t_lbl)
            t_box.addWidget(self.time_edit)
            manual_box.addLayout(t_box, 1)

            btn_apply_manual = QPushButton("Uygula")
            btn_apply_manual.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['accent']};
                    border: 1px solid {tokens['accent_light']};
                    color: #ffffff;
                    padding: 6px 16px;
                    border-radius: 6px;
                    font-size: 12px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: #2563eb;
                }}
            """)
            btn_apply_manual.setCursor(Qt.PointingHandCursor)
            btn_apply_manual.setIcon(SvgIconHelper.fixed_icon("check", "#ffffff", 13))
            btn_apply_manual.setIconSize(QSize(13, 13))
            btn_apply_manual.clicked.connect(self._on_apply_manual_time)
            manual_box.addWidget(btn_apply_manual, 0, Qt.AlignBottom)

            card_time.add_widget(self._wrap_layout(manual_box))

        layout.addWidget(card_time)

        # 3. Regional Timezone & Formats
        self.sec_fmt = QLabel("Saat Dilimi ve Gösterim Biçimleri")
        self.sec_fmt.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_fmt)

        card_fmt = SettingCard(theme=self.theme)

        # Timezone
        combo_tz = QVitreDropDown(theme=self.theme)
        combo_tz.addItem("İstanbul (GMT+3) - Türkiye Saati", "Europe/Istanbul")
        combo_tz.addItem("Londra (GMT+0 / BST) - İngiltere Saati", "Europe/London")
        combo_tz.addItem("Berlin / Frankfurt (GMT+1 / CEST) - Orta Avrupa", "Europe/Berlin")
        combo_tz.addItem("New York (GMT-5 / EDT) - Doğu Saati", "America/New_York")
        combo_tz.addItem("Tokyo (GMT+9) - Japonya Saati", "Asia/Tokyo")
        combo_tz.currentIndexChanged.connect(lambda idx: self._on_change_timezone(combo_tz.itemData(idx)))
        row_tz = SettingRow("Saat Dilimi", "Coğrafi konumunuza göre geçerli yerel saat dilimi", combo_tz, theme=self.theme)
        card_fmt.add_widget(row_tz)
        card_fmt.add_separator()

        # 24-Hour toggle
        is_24h = (config.get("panel.clockFormat", "24h") == "24h")
        self.sw_24h = ToggleSwitch(is_24h, theme=self.theme)
        self.sw_24h.toggled.connect(self._on_toggle_24h)
        row_24h = SettingRow("24 Saat Biçimini Kullan", "Kapalı iken 12 Saatlik (ÖÖ / ÖS - AM/PM) gösterim kullanılır", self.sw_24h, theme=self.theme)
        card_fmt.add_widget(row_24h)
        card_fmt.add_separator()

        # Date format
        combo_df = QVitreDropDown(theme=self.theme)
        date_presets = [
            ("GG.AA.YYYY (28.08.2026)", "dd.MM.yyyy"),
            ("YYYY-MM-DD (2026-08-28)", "yyyy-MM-dd"),
            ("MM/GG/YYYY (08/28/2026)", "MM/dd/yyyy"),
            ("GG Ay YYYY (28 Ağustos 2026)", "dd MMMM yyyy"),
        ]
        cur_df = config.get("panel.dateFormat", "dd.MM.yyyy")
        selected_idx = 0
        for i, (label, val) in enumerate(date_presets):
            combo_df.addItem(label, val)
            if val == cur_df:
                selected_idx = i
        combo_df.setCurrentIndex(selected_idx)
        combo_df.currentIndexChanged.connect(lambda idx: self._on_change_date_format(combo_df.itemData(idx)))
        row_df = SettingRow("Tarih Gösterim Biçimi", "Masaüstü paneli ve dosya yöneticisinde tarih şablonu", combo_df, theme=self.theme)
        card_fmt.add_widget(row_df)

        layout.addWidget(card_fmt)
        layout.addStretch(1)

        self._update_clock()

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_toggle_auto(self, checked: bool):
        self.auto_datetime = checked
        if self._has_timedatectl:
            try:
                subprocess.run(["timedatectl", "set-ntp", "true" if checked else "false"], check=False)
            except Exception as e:
                logger.debug(f"timedatectl ntp error: {e}")
        self._init_ui()

    def _on_change_timezone(self, tz: str):
        if tz and self._has_timedatectl:
            try:
                subprocess.run(["timedatectl", "set-timezone", tz], check=False)
            except Exception as e:
                logger.debug(f"timedatectl tz error: {e}")

    def _on_apply_manual_time(self):
        d = self.date_edit.date().toString("yyyy-MM-dd")
        t = self.time_edit.time().toString("HH:mm:ss")
        time_str = f"{d} {t}"
        if self._has_timedatectl:
            try:
                subprocess.run(["timedatectl", "set-ntp", "false"], check=False)
                subprocess.run(["timedatectl", "set-time", time_str], check=False)
            except Exception as e:
                logger.debug(f"timedatectl set-time error: {e}")

    def _on_toggle_24h(self, checked: bool):
        fmt = "24h" if checked else "12h"
        config.set("panel.clockFormat", fmt)
        config.save()
        bus.emit("clock_format_changed", fmt)
        bus.emit("config_changed", "panel.clockFormat", fmt)
        self._update_clock()

    def _on_toggle_seconds(self, checked: bool):
        config.set("panel.showSeconds", checked)
        config.save()
        bus.emit("clock_format_changed", checked)
        bus.emit("config_changed", "panel.showSeconds", checked)
        self._update_clock()

    def _on_change_date_format(self, fmt: str):
        if fmt:
            config.set("panel.dateFormat", fmt)
            config.save()
            bus.emit("clock_format_changed", fmt)
            bus.emit("config_changed", "panel.dateFormat", fmt)
            self._update_clock()

    def _update_clock(self):
        if not hasattr(self, "lbl_live_time") or not self.lbl_live_time:
            return
        now = QDateTime.currentDateTime()
        show_sec = bool(config.get("panel.showSeconds", False))
        clock_fmt = str(config.get("panel.clockFormat", "24h"))
        date_fmt = str(config.get("panel.dateFormat", "dd.MM.yyyy"))

        if clock_fmt == "12h":
            time_format = "hh:mm:ss AP" if show_sec else "hh:mm AP"
        else:
            time_format = "HH:mm:ss" if show_sec else "HH:mm"

        date_str = now.toString(date_fmt)
        time_str = now.toString(time_format)
        self.lbl_live_time.setText(f"{time_str}  •  {date_str}")

