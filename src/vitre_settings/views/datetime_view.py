"""
Vitre Settings - Date & Time View (Tarih & Saat)
Fully localized across 30 languages with in-place reactive dynamic retranslation.
"""

import shutil
import subprocess
import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QDateEdit, QTimeEdit
)
from PySide6.QtCore import Qt, QTimer, QDate, QTime, QDateTime, QSize
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets.dropdown import QVitreDropDown
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe

logger = logging.getLogger("Artan Linux.DateTime")


class DatetimeView(QWidget):
    """
    Date, time, NTP synchronization, timezones, and regional date/time formats.
    Fully localized with in-place reactive dynamic retranslation across all 30 languages.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.auto_datetime = True
        self._has_timedatectl = shutil.which("timedatectl") is not None
        self._tz_presets = [
            ("Europe/Istanbul", "Istanbul (GMT+3) - Turkey Time"),
            ("Europe/London", "London (GMT+0 / BST) - UK Time"),
            ("Europe/Berlin", "Berlin / Frankfurt (GMT+1 / CEST) - Central Europe"),
            ("America/New_York", "New York (GMT-5 / EDT) - Eastern Time"),
            ("Asia/Tokyo", "Tokyo (GMT+9) - Japan Time"),
        ]
        self._init_ui()
        vl_subscribe(self.retranslate_ui)

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start()
        self._update_clock()

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        super().closeEvent(event)

    def _init_ui(self):
        if self.layout() is not None:
            self.retranslate_ui()
            return

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)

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

        self.sub_lbl = QLabel(_("Timezone, automatic network time sync (NTP) and clock formats"))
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
        self.sec_time = QLabel(_("Date & Time Settings"))
        self.sec_time.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_time)

        self.card_time = SettingCard(theme=self.theme)
        self.sw_auto = ToggleSwitch(self.auto_datetime, theme=self.theme)
        self.sw_auto.toggled.connect(self._on_toggle_auto)
        self.row_auto = SettingRow(
            _("Automatic Date & Time"),
            _("Synchronize automatically over network (pool.ntp.org)"),
            self.sw_auto,
            theme=self.theme
        )
        self.card_time.add_widget(self.row_auto)

        self.sep_manual = self.card_time.add_separator()

        # Manual controls container
        self.manual_widget = QWidget()
        manual_box = QHBoxLayout(self.manual_widget)
        manual_box.setContentsMargins(0, 0, 0, 0)
        manual_box.setSpacing(12)

        d_box = QVBoxLayout()
        self.d_lbl = QLabel(_("DATE"))
        self.d_lbl.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {tokens['text_muted']}; background: transparent; border: none;")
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
        d_box.addWidget(self.d_lbl)
        d_box.addWidget(self.date_edit)
        manual_box.addLayout(d_box, 1)

        t_box = QVBoxLayout()
        self.t_lbl = QLabel(_("TIME"))
        self.t_lbl.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {tokens['text_muted']}; background: transparent; border: none;")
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
        t_box.addWidget(self.t_lbl)
        t_box.addWidget(self.time_edit)
        manual_box.addLayout(t_box, 1)

        self.btn_apply_manual = QPushButton("  " + _("Apply"))
        self.btn_apply_manual.setStyleSheet(f"""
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
        self.btn_apply_manual.setCursor(Qt.PointingHandCursor)
        self.btn_apply_manual.setIcon(SvgIconHelper.fixed_icon("check", "#ffffff", 13))
        self.btn_apply_manual.setIconSize(QSize(13, 13))
        self.btn_apply_manual.clicked.connect(self._on_apply_manual_time)
        manual_box.addWidget(self.btn_apply_manual, 0, Qt.AlignBottom)

        self.card_time.add_widget(self.manual_widget)
        self.manual_widget.setVisible(not self.auto_datetime)
        self.sep_manual.setVisible(not self.auto_datetime)

        layout.addWidget(self.card_time)

        # 3. Regional Timezone & Formats
        self.sec_fmt = QLabel(_("Timezone and Display Formats"))
        self.sec_fmt.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_fmt)

        self.card_fmt = SettingCard(theme=self.theme)

        # Timezone Dropdown
        self.combo_tz = QVitreDropDown(theme=self.theme)
        for tz_id, tz_key in self._tz_presets:
            self.combo_tz.addItem(_(tz_key), tz_id)
        self.combo_tz.currentIndexChanged.connect(lambda idx: self._on_change_timezone(self.combo_tz.itemData(idx)))
        self.row_tz = SettingRow(
            _("Time Zone"),
            _("Current local timezone based on your geographic location"),
            self.combo_tz,
            theme=self.theme
        )
        self.card_fmt.add_widget(self.row_tz)
        self.card_fmt.add_separator()

        # 24-Hour toggle
        is_24h = (config.get("panel.clockFormat", "24h") == "24h")
        self.sw_24h = ToggleSwitch(is_24h, theme=self.theme)
        self.sw_24h.toggled.connect(self._on_toggle_24h)
        self.row_24h = SettingRow(
            _("24-Hour Time"),
            _("When disabled, 12-hour format (AM/PM) is used"),
            self.sw_24h,
            theme=self.theme
        )
        self.card_fmt.add_widget(self.row_24h)
        self.card_fmt.add_separator()

        # Date format
        self.combo_df = QVitreDropDown(theme=self.theme)
        now = QDateTime.currentDateTime()
        from src.vitre_locales import format_localized_date
        self._date_presets_templates = [
            "dd.MM.yyyy",
            "yyyy-MM-dd",
            "MM/dd/yyyy",
            "dd MMMM yyyy",
        ]
        cur_df = config.get("panel.dateFormat", "dd.MM.yyyy")
        selected_idx = 0
        for i, fmt_val in enumerate(self._date_presets_templates):
            sample = format_localized_date(now, fmt_val)
            self.combo_df.addItem(f"{fmt_val} ({sample})", fmt_val)
            if fmt_val == cur_df:
                selected_idx = i
        self.combo_df.setCurrentIndex(selected_idx)
        self.combo_df.currentIndexChanged.connect(lambda idx: self._on_change_date_format(self.combo_df.itemData(idx)))
        self.row_df = SettingRow(
            _("Date Format"),
            _("Date format template for panel and file manager"),
            self.combo_df,
            theme=self.theme
        )
        self.card_fmt.add_widget(self.row_df)

        layout.addWidget(self.card_fmt)
        layout.addStretch(1)

        self._update_clock()

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def retranslate_ui(self, lang_code=None):
        """In-place dynamic retranslation across all 30 languages without rebuilding layout."""
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Date & Time"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Timezone, automatic network time sync (NTP) and clock formats"))

        if hasattr(self, "sec_time"):
            self.sec_time.setText(_("Date & Time Settings"))
        if hasattr(self, "row_auto"):
            self.row_auto.retranslate_ui(
                _("Automatic Date & Time"),
                _("Synchronize automatically over network (pool.ntp.org)")
            )

        if hasattr(self, "d_lbl"):
            self.d_lbl.setText(_("DATE"))
        if hasattr(self, "t_lbl"):
            self.t_lbl.setText(_("TIME"))
        if hasattr(self, "btn_apply_manual"):
            self.btn_apply_manual.setText("  " + _("Apply"))

        if hasattr(self, "sec_fmt"):
            self.sec_fmt.setText(_("Timezone and Display Formats"))
        if hasattr(self, "row_tz"):
            self.row_tz.retranslate_ui(
                _("Time Zone"),
                _("Current local timezone based on your geographic location")
            )

        if hasattr(self, "combo_tz"):
            self.combo_tz.blockSignals(True)
            for idx, (tz_id, tz_key) in enumerate(self._tz_presets):
                if idx < self.combo_tz.count():
                    self.combo_tz.setItemText(idx, _(tz_key))
            self.combo_tz.blockSignals(False)

        if hasattr(self, "row_24h"):
            self.row_24h.retranslate_ui(
                _("24-Hour Time"),
                _("When disabled, 12-hour format (AM/PM) is used")
            )
        if hasattr(self, "row_df"):
            self.row_df.retranslate_ui(
                _("Date Format"),
                _("Date format template for panel and file manager")
            )
        if hasattr(self, "combo_df") and hasattr(self, "_date_presets_templates"):
            now = QDateTime.currentDateTime()
            from src.vitre_locales import format_localized_date
            self.combo_df.blockSignals(True)
            for idx, fmt_val in enumerate(self._date_presets_templates):
                if idx < self.combo_df.count():
                    sample = format_localized_date(now, fmt_val)
                    self.combo_df.setItemText(idx, f"{fmt_val} ({sample})")
            self.combo_df.blockSignals(False)

        self._update_clock()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        # Banner
        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#datetimeBanner {{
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
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("clock", tokens['banner_icon_fg'], 26))
        if hasattr(self, "title_lbl"):
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        if hasattr(self, "lbl_live_time"):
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

        # Section headers
        for sec_lbl in [getattr(self, "sec_time", None), getattr(self, "sec_fmt", None)]:
            if sec_lbl:
                sec_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")

        # Cards
        for card in [getattr(self, "card_time", None), getattr(self, "card_fmt", None)]:
            if card:
                card.update_theme(self.theme)

        # Rows
        for row in [getattr(self, "row_auto", None), getattr(self, "row_tz", None), getattr(self, "row_24h", None), getattr(self, "row_df", None)]:
            if row:
                row.update_theme(self.theme)

        # Switches & Dropdowns
        for sw in [getattr(self, "sw_auto", None), getattr(self, "sw_24h", None)]:
            if sw:
                sw.update_theme(self.theme)
        for combo in [getattr(self, "combo_tz", None), getattr(self, "combo_df", None)]:
            if combo:
                combo.update_theme(self.theme)

        # Date & Time edits & labels
        for lbl in [getattr(self, "d_lbl", None), getattr(self, "t_lbl", None)]:
            if lbl:
                lbl.setStyleSheet(f"font-size: 11px; font-weight: bold; color: {tokens['text_muted']}; background: transparent; border: none;")

        for dt_edit in [getattr(self, "date_edit", None), getattr(self, "time_edit", None)]:
            if dt_edit:
                dt_edit.setStyleSheet(f"""
                    background: {tokens['input_bg']};
                    border: 1px solid {tokens['input_border']};
                    border-radius: 6px;
                    padding: 6px 12px;
                    color: {tokens['text_main']};
                    font-size: 12.5px;
                """)

        if hasattr(self, "btn_apply_manual"):
            self.btn_apply_manual.setStyleSheet(f"""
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

    def _on_toggle_auto(self, checked: bool):
        self.auto_datetime = checked
        if self._has_timedatectl:
            try:
                subprocess.run(["timedatectl", "set-ntp", "true" if checked else "false"], check=False)
            except Exception as e:
                logger.debug(f"timedatectl ntp error: {e}")
        if hasattr(self, "manual_widget"):
            self.manual_widget.setVisible(not checked)
        if hasattr(self, "sep_manual"):
            self.sep_manual.setVisible(not checked)

    def _on_change_timezone(self, tz: str):
        if tz and self._has_timedatectl:
            try:
                subprocess.run(["timedatectl", "set-timezone", tz], check=False)
            except Exception as e:
                logger.debug(f"timedatectl tz error: {e}")

    def _on_apply_manual_time(self):
        if not hasattr(self, "date_edit") or not hasattr(self, "time_edit"):
            return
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

        from src.vitre_locales import format_localized_date, format_localized_time
        date_str = format_localized_date(now, date_fmt)
        time_str = format_localized_time(now, time_format)
        self.lbl_live_time.setText(f"{time_str}  •  {date_str}")


__all__ = ["DatetimeView"]
