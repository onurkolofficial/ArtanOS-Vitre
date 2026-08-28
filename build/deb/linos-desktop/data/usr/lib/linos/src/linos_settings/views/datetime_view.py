"""
LinOS Settings - Date & Time View (Tarih & Saat)
"""

from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QDateEdit, QTimeEdit
)
from PySide6.QtCore import Qt, QTimer, QDate, QTime
from src.linos_settings.widgets.cards import SettingCard, SettingRow
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_shell.core.config import config
from src.linos_shell.i18n import _


class DatetimeView(QWidget):
    """
    Date, time, NTP synchronization, timezones, and regional date/time formats.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.auto_datetime = True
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

        now = datetime.now()
        months_tr = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        month_name = months_tr[now.month - 1]
        date_str = f"{now.day} {month_name} {now.year}"
        time_str = now.strftime("%H:%M:%S")

        # 1. Live Preview Banner
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(59, 130, 246, 0.18), stop:1 rgba(16, 185, 129, 0.08));
                border: 1px solid rgba(59, 130, 246, 0.35);
                border-radius: 8px;
                padding: 14px 18px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(12, 12, 12, 12)
        b_layout.setSpacing(14)

        icon_lbl = QLabel("🕒")
        icon_lbl.setStyleSheet("font-size: 32px;")
        b_layout.addWidget(icon_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        self.lbl_live_time = QLabel(time_str)
        self.lbl_live_time.setStyleSheet("font-size: 20px; font-weight: 800; color: #ffffff;")
        self.lbl_live_date = QLabel(f"{date_str} • Europe/Istanbul (GMT+3)")
        self.lbl_live_date.setStyleSheet("font-size: 12px; color: #cbd5e1;")
        info.addWidget(self.lbl_live_time)
        info.addWidget(self.lbl_live_date)
        b_layout.addLayout(info, 1)

        sync_lbl = QLabel("Otomatik (NTP) • Eşzamanlı" if self.auto_datetime else "Elle ayarlı")
        sync_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        b_layout.addWidget(sync_lbl, 0, Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(banner)

        # 2. Date & Time Automatic vs Manual
        sec_time = QLabel("Tarih ve Saat Ayarları")
        sec_time.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_time)

        card_time = SettingCard()
        self.sw_auto = ToggleSwitch(self.auto_datetime)
        self.sw_auto.toggled.connect(self._on_toggle_auto)
        row_auto = SettingRow("Otomatik tarih ve saat", "Ağ üzerinden (pool.ntp.org) otomatik eşzamanlama yap", self.sw_auto)
        card_time.add_widget(row_auto)

        if not self.auto_datetime:
            card_time.add_separator()
            manual_box = QHBoxLayout()

            d_box = QVBoxLayout()
            d_lbl = QLabel("TARİH")
            d_lbl.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #71717a;")
            self.date_edit = QDateEdit(QDate.currentDate())
            self.date_edit.setCalendarPopup(True)
            self.date_edit.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 6px 10px; color: #ffffff; font-size: 12px;")
            d_box.addWidget(d_lbl)
            d_box.addWidget(self.date_edit)
            manual_box.addLayout(d_box, 1)

            t_box = QVBoxLayout()
            t_lbl = QLabel("SAAT")
            t_lbl.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #71717a;")
            self.time_edit = QTimeEdit(QTime.currentTime())
            self.time_edit.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 6px 10px; color: #ffffff; font-size: 12px;")
            t_box.addWidget(t_lbl)
            t_box.addWidget(self.time_edit)
            manual_box.addLayout(t_box, 1)

            btn_apply_manual = QPushButton("Uygula")
            btn_apply_manual.setStyleSheet("background: #3b82f6; border: 1px solid #2563eb; color: #ffffff; padding: 6px 14px; border-radius: 4px; font-size: 11.5px; font-weight: 600;")
            btn_apply_manual.setCursor(Qt.PointingHandCursor)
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
        combo_tz.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 4px 8px; color: #ffffff; font-size: 12px; min-width: 240px;")
        combo_tz.addItem("🇹🇷 İstanbul (GMT+3) - Türkiye Saati", "Europe/Istanbul")
        combo_tz.addItem("🇬🇧 Londra (GMT+0 / BST) - İngiltere Saati", "Europe/London")
        combo_tz.addItem("🇩🇪 Berlin / Frankfurt (GMT+1 / CEST) - Orta Avrupa", "Europe/Berlin")
        combo_tz.addItem("🇺🇸 New York (GMT-5 / EDT) - Doğu Saati", "America/New_York")
        combo_tz.addItem("🇯🇵 Tokyo (GMT+9) - Japonya Saati", "Asia/Tokyo")
        row_tz = SettingRow("Saat Dilimi", "Coğrafi konumunuza göre geçerli yerel saat dilimi", combo_tz)
        card_fmt.add_widget(row_tz)
        card_fmt.add_separator()

        # 24-Hour toggle
        sw_24h = ToggleSwitch(True)
        row_24h = SettingRow("24 Saat Biçimini Kullan", "Kapalı iken 12 Saatlik (ÖÖ / ÖS - AM/PM) gösterim kullanılır", sw_24h)
        card_fmt.add_widget(row_24h)
        card_fmt.add_separator()

        # Date format
        combo_df = QComboBox()
        combo_df.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 4px 8px; color: #ffffff; font-size: 12px; min-width: 200px;")
        combo_df.addItem("GG.AA.YYYY (28.08.2026)", "DD.MM.YYYY")
        combo_df.addItem("YYYY-MM-DD (2026-08-28)", "YYYY-MM-DD")
        combo_df.addItem("MM/DD/YYYY (08/28/2026)", "MM/DD/YYYY")
        combo_df.addItem("GG Ay YYYY (28 Ağustos 2026)", "DD Month YYYY")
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
        self._init_ui()

    def _update_clock(self):
        now = datetime.now()
        if hasattr(self, "lbl_live_time"):
            self.lbl_live_time.setText(now.strftime("%H:%M:%S"))
