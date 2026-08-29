"""
LinOS Settings - Date & Time View (Tarih & Saat)
"""

import shutil
import subprocess
import logging
from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QDateEdit, QTimeEdit
)
from PySide6.QtCore import Qt, QTimer, QDate, QTime, QSize
from src.linos_settings.widgets.cards import SettingCard, SettingRow
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_shell.core.config import config
from src.linos_shell.qlinos.svgicons import SvgIconHelper
from src.linos_shell.i18n import _

logger = logging.getLogger("LinOS.DateTime")


class DatetimeView(QWidget):
    """
    Date, time, NTP synchronization, timezones, and regional date/time formats.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.auto_datetime = True
        self._has_timedatectl = shutil.which("timedatectl") is not None
        self._init_ui()

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 1. Header Banner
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
        icon_lbl.setPixmap(SvgIconHelper.pixmap("clock", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("Date & Time"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

        # 2. Date & Time Automatic vs Manual
        sec_time = QLabel("Tarih ve Saat Ayarları")
        sec_time.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_time)

        card_time = SettingCard()
        self.sw_auto = ToggleSwitch(self.auto_datetime)
        self.sw_auto.toggled.connect(self._on_toggle_auto)
        row_auto = SettingRow("Otomatik tarih ve saat (NTP)", "Ağ üzerinden (pool.ntp.org) otomatik eşzamanlama yap", self.sw_auto)
        card_time.add_widget(row_auto)

        if not self.auto_datetime:
            card_time.add_separator()
            manual_box = QHBoxLayout()

            d_box = QVBoxLayout()
            d_lbl = QLabel("TARİH")
            d_lbl.setStyleSheet("font-size: 12px; font-weight: bold; color: #71717a;")
            self.date_edit = QDateEdit(QDate.currentDate())
            self.date_edit.setCalendarPopup(True)
            self.date_edit.setStyleSheet("""
                QDateEdit {
                    background: rgba(255, 255, 255, 0.06);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 8px;
                    padding: 8px 12px;
                    color: #ffffff;
                    font-size: 12.5px;
                }
            """)
            d_box.addWidget(d_lbl)
            d_box.addWidget(self.date_edit)
            manual_box.addLayout(d_box, 1)

            t_box = QVBoxLayout()
            t_lbl = QLabel("SAAT")
            t_lbl.setStyleSheet("font-size: 12px; font-weight: bold; color: #71717a;")
            self.time_edit = QTimeEdit(QTime.currentTime())
            self.time_edit.setStyleSheet("""
                QTimeEdit {
                    background: rgba(255, 255, 255, 0.06);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 8px;
                    padding: 8px 12px;
                    color: #ffffff;
                    font-size: 12.5px;
                }
            """)
            t_box.addWidget(t_lbl)
            t_box.addWidget(self.time_edit)
            manual_box.addLayout(t_box, 1)

            btn_apply_manual = QPushButton("Uygula")
            btn_apply_manual.setStyleSheet("background: #3b82f6; border: 1px solid #2563eb; color: #ffffff; padding: 9px 16px; border-radius: 4px; font-size: 12.5px; font-weight: 600;")
            btn_apply_manual.setCursor(Qt.PointingHandCursor)
            btn_apply_manual.setIcon(SvgIconHelper.icon("check", "#ffffff", 14))
            btn_apply_manual.setIconSize(QSize(14, 14))
            btn_apply_manual.clicked.connect(self._on_apply_manual_time)
            manual_box.addWidget(btn_apply_manual, 0, Qt.AlignBottom)

            card_time.add_widget(self._wrap_layout(manual_box))

        layout.addWidget(card_time)

        # 3. Regional Timezone & Formats
        sec_fmt = QLabel("Saat Dilimi ve Gösterim Biçimleri")
        sec_fmt.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_fmt)

        card_fmt = SettingCard()

        # Timezone
        combo_tz = QComboBox()
        combo_tz.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 9px 14px;
                color: #ffffff;
                font-size: 12.5px;
                min-height: 22px;
                min-width: 240px;
            }
            QComboBox:hover {
                border-color: rgba(59, 130, 246, 0.40);
                background: rgba(255, 255, 255, 0.08);
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background: rgba(24, 24, 28, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: #3b82f6;
                selection-color: #ffffff;
                color: #e2e8f0;
                padding: 4px;
                border-radius: 6px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 28px;
                padding: 8px 14px;
                border-radius: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background: #3b82f6;
                color: #ffffff;
            }
        """)
        combo_tz.addItem("🇹🇷 İstanbul (GMT+3) - Türkiye Saati", "Europe/Istanbul")
        combo_tz.addItem("🇬🇧 Londra (GMT+0 / BST) - İngiltere Saati", "Europe/London")
        combo_tz.addItem("🇩🇪 Berlin / Frankfurt (GMT+1 / CEST) - Orta Avrupa", "Europe/Berlin")
        combo_tz.addItem("🇺🇸 New York (GMT-5 / EDT) - Doğu Saati", "America/New_York")
        combo_tz.addItem("🇯🇵 Tokyo (GMT+9) - Japonya Saati", "Asia/Tokyo")
        combo_tz.currentIndexChanged.connect(lambda idx: self._on_change_timezone(combo_tz.itemData(idx)))
        row_tz = SettingRow("Saat Dilimi", "Coğrafi konumunuza göre geçerli yerel saat dilimi", combo_tz)
        card_fmt.add_widget(row_tz)
        card_fmt.add_separator()

        # 24-Hour toggle
        is_24h = (config.get("panel.clockFormat", "24h") == "24h")
        sw_24h = ToggleSwitch(is_24h)
        sw_24h.toggled.connect(lambda c: config.set("panel.clockFormat", "24h" if c else "12h"))
        row_24h = SettingRow("24 Saat Biçimini Kullan", "Kapalı iken 12 Saatlik (ÖÖ / ÖS - AM/PM) gösterim kullanılır", sw_24h)
        card_fmt.add_widget(row_24h)
        card_fmt.add_separator()

        # Show seconds toggle
        is_sec = bool(config.get("panel.showSeconds", False))
        sw_sec = ToggleSwitch(is_sec)
        sw_sec.toggled.connect(lambda c: config.set("panel.showSeconds", c))
        row_sec = SettingRow("Saniyeyi Göster", "Masaüstü saatinde saniyeleri canlı olarak görüntüler", sw_sec)
        card_fmt.add_widget(row_sec)
        card_fmt.add_separator()

        # Date format
        combo_df = QComboBox()
        combo_df.setStyleSheet("""
            QComboBox {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 9px 14px;
                color: #ffffff;
                font-size: 12.5px;
                min-height: 22px;
                min-width: 200px;
            }
            QComboBox:hover {
                border-color: rgba(59, 130, 246, 0.40);
                background: rgba(255, 255, 255, 0.08);
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background: rgba(24, 24, 28, 0.96);
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: #3b82f6;
                selection-color: #ffffff;
                color: #e2e8f0;
                padding: 4px;
                border-radius: 6px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 28px;
                padding: 8px 14px;
                border-radius: 4px;
            }
            QComboBox QAbstractItemView::item:selected {
                background: #3b82f6;
                color: #ffffff;
            }
        """)
        combo_df.addItem("GG.AA.YYYY (28.08.2026)", "dd.MM.yyyy")
        combo_df.addItem("YYYY-MM-DD (2026-08-28)", "yyyy-MM-dd")
        combo_df.addItem("MM/GG/YYYY (08/28/2026)", "MM/dd/yyyy")
        combo_df.addItem("GG Ay YYYY (28 Ağustos 2026)", "dd MMMM yyyy")
        combo_df.currentIndexChanged.connect(lambda idx: config.set("panel.dateFormat", combo_df.itemData(idx)))
        row_df = SettingRow("Tarih Gösterim Biçimi", "Masaüstü paneli ve dosya yöneticisinde tarih şablonu", combo_df)
        card_fmt.add_widget(row_df)

        layout.addWidget(card_fmt)
        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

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

    def _update_clock(self):
        pass

