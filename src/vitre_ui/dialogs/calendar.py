# -*- coding: utf-8 -*-
"""
Vitre UI - VitreCalendarFlyout (Desktop Calendar & Agenda Surface)
Hardware-accelerated frosted glass monthly calendar with multi-level views
(days, months, years), full localization, and dynamic theme reactivity.
"""

from datetime import datetime, date
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFrame, QScrollArea, QApplication, QSizePolicy, QStackedWidget,
    QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QDate, QPoint, QEvent
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QColor, QFont
)

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui.core.theme import VitreTheme, VitrePalette, ThemeMode
from src.vitre_ui.core.animation import WidgetAnimator
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.surfaces.base import VitreSurface

try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None

CALENDAR_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]
CALENDAR_DAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
]
CALENDAR_SHORT_WEEKDAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]

VIEW_DAYS = 0
VIEW_MONTHS = 1
VIEW_YEARS = 2


class VitreCalendarFlyout(VitreSurface):
    """
    Modern frosted-glass calendar flyout surface.
    Features:
    - 3-level navigation: Days (7x6), Months (4x3), Years (4x3)
    - Full acrylic blur crop, specular border, and drop shadow
    - Today jumping and interactive day selection
    - Real-time localization with live language updates
    - Full dark/light theme switching with crystal-clear contrast
    """
    date_selected = Signal(QDate)

    def __init__(self, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(theme=theme, radius=14.0, parent=parent, id=id or kwargs.pop("id", None))
        self.setObjectName("calendarPanel")
        self.setFixedSize(320, 336)
        self.animator = WidgetAnimator(self)
        self.hide()

        # Drop shadow effect
        try:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(24)
            shadow.setColor(QColor(0, 0, 0, 110))
            shadow.setOffset(0, 4)
            self.setGraphicsEffect(shadow)
        except Exception:
            pass

        self.current_date = QDate.currentDate()
        self.selected_date = self.current_date
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)
        self.view_mode = VIEW_DAYS

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(6)

        # -------------------------------------------------------------
        # Header Row: < [Month Year / Year / Years] >
        # -------------------------------------------------------------
        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        hdr.setSpacing(4)

        self.btn_prev = QPushButton("‹", self)
        self.btn_prev.setObjectName("calNavBtn")
        self.btn_prev.setFixedSize(28, 28)
        self.btn_prev.setCursor(Qt.PointingHandCursor)
        self.btn_prev.clicked.connect(self._on_prev_clicked)
        hdr.addWidget(self.btn_prev)

        self.btn_header = QPushButton("", self)
        self.btn_header.setObjectName("calHeaderBtn")
        self.btn_header.setCursor(Qt.PointingHandCursor)
        self.btn_header.clicked.connect(self._on_header_clicked)
        hdr.addWidget(self.btn_header, 1)

        self.btn_next = QPushButton("›", self)
        self.btn_next.setObjectName("calNavBtn")
        self.btn_next.setFixedSize(28, 28)
        self.btn_next.setCursor(Qt.PointingHandCursor)
        self.btn_next.clicked.connect(self._on_next_clicked)
        hdr.addWidget(self.btn_next)
        root.addLayout(hdr)

        # Central Stacked Views (0: Days, 1: Months, 2: Years)
        self.stack = QStackedWidget(self)
        root.addWidget(self.stack, 1)

        # -------------------------------------------------------------
        # 1. Days Page
        # -------------------------------------------------------------
        self.page_days = QWidget(self)
        days_vbox = QVBoxLayout(self.page_days)
        days_vbox.setContentsMargins(0, 2, 0, 0)
        days_vbox.setSpacing(2)

        # Weekdays row
        self.wd_widget = QWidget(self.page_days)
        wd_row = QHBoxLayout(self.wd_widget)
        wd_row.setContentsMargins(0, 0, 0, 0)
        wd_row.setSpacing(2)
        self.wd_labels = []
        for w in CALENDAR_SHORT_WEEKDAYS:
            lbl = QLabel(_(w), alignment=Qt.AlignCenter)
            lbl.setFixedHeight(18)
            wd_row.addWidget(lbl)
            self.wd_labels.append(lbl)
        days_vbox.addWidget(self.wd_widget)

        # 7x6 Day Grid
        self.grid_days = QGridLayout()
        self.grid_days.setContentsMargins(0, 0, 0, 0)
        self.grid_days.setSpacing(2)
        days_vbox.addLayout(self.grid_days)
        self.stack.addWidget(self.page_days)

        # -------------------------------------------------------------
        # 2. Months Page (4x3 Grid)
        # -------------------------------------------------------------
        self.page_months = QWidget(self)
        months_vbox = QVBoxLayout(self.page_months)
        months_vbox.setContentsMargins(0, 2, 0, 0)
        months_vbox.setSpacing(0)
        self.grid_months = QGridLayout()
        self.grid_months.setContentsMargins(0, 0, 0, 0)
        self.grid_months.setSpacing(6)
        months_vbox.addLayout(self.grid_months)
        self.stack.addWidget(self.page_months)

        # -------------------------------------------------------------
        # 3. Years Page (4x3 Grid)
        # -------------------------------------------------------------
        self.page_years = QWidget(self)
        years_vbox = QVBoxLayout(self.page_years)
        years_vbox.setContentsMargins(0, 2, 0, 0)
        years_vbox.setSpacing(0)
        self.grid_years = QGridLayout()
        self.grid_years.setContentsMargins(0, 0, 0, 0)
        self.grid_years.setSpacing(6)
        years_vbox.addLayout(self.grid_years)
        self.stack.addWidget(self.page_years)

        # Separator Line above footer
        self.sep = QFrame(self)
        self.sep.setFrameShape(QFrame.HLine)
        self.sep.setFrameShadow(QFrame.Plain)
        self.sep.setFixedHeight(1)
        root.addWidget(self.sep)

        # Footer row with Date string and "Today" button
        ftr = QHBoxLayout()
        ftr.setContentsMargins(0, 2, 0, 0)
        self.lbl_today = QLabel("", self)
        ftr.addWidget(self.lbl_today)
        ftr.addStretch(1)

        self.btn_today = QPushButton(_("Today"), self)
        self.btn_today.setObjectName("calNavBtn")
        self.btn_today.setCursor(Qt.PointingHandCursor)
        self.btn_today.clicked.connect(self._go_today)
        ftr.addWidget(self.btn_today)
        root.addLayout(ftr)

        self._sync_theme_styles()
        self._update_view()

        # Connect to locales and theme changes
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

        try:
            if bus:
                bus.subscribe("theme_changed", self.update_theme)
        except Exception:
            pass

        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_vitre_theme_changed)
        except Exception:
            pass

    def _on_vitre_theme_changed(self, pal):
        self.update_theme()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        self._sync_theme_styles()
        self._update_view()
        try:
            super().update_theme(new_theme)
        except Exception:
            pass
        self.update()

    def _sync_theme_styles(self):
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        is_dark = pal.is_dark if pal else True
        if self.theme and hasattr(self.theme, "mode"):
            is_dark = (str(self.theme.mode).lower() != "light")

        if is_dark:
            text_pri = getattr(self.theme, "text", None) or getattr(pal, "text_primary", "#ffffff")
            text_sec = getattr(self.theme, "text_secondary", None) or getattr(pal, "text_secondary", "#94a3b8")
            text_muted = getattr(self.theme, "text_muted", None) or getattr(pal, "text_muted", "#64748b")
            border = getattr(self.theme, "border", None) or getattr(pal, "border", "rgba(255, 255, 255, 0.12)")
            accent = getattr(self.theme, "accent", None) or getattr(pal, "accent", "#38bdf8")
            sep_bg = "rgba(255, 255, 255, 0.08)"
            nav_bg = "rgba(255, 255, 255, 0.06)"
            nav_hover = "rgba(255, 255, 255, 0.15)"
            day_hover = "rgba(255, 255, 255, 0.12)"
        else:
            raw_text = getattr(self.theme, "text", None)
            if raw_text and str(raw_text).lower() in ("#ffffff", "#fff", "white", "rgb(255,255,255)"):
                text_pri = getattr(pal, "text_primary", "#0f172a")
            else:
                text_pri = raw_text or getattr(pal, "text_primary", "#0f172a")

            raw_sec = getattr(self.theme, "text_secondary", None)
            if raw_sec and str(raw_sec).lower() in ("#94a3b8", "rgba(255, 255, 255, 0.7)"):
                text_sec = getattr(pal, "text_secondary", "#475569")
            else:
                text_sec = raw_sec or getattr(pal, "text_secondary", "#475569")

            text_muted = getattr(self.theme, "text_muted", None) or getattr(pal, "text_muted", "#64748b")
            border = getattr(self.theme, "border", None) or getattr(pal, "border", "rgba(0, 0, 0, 0.10)")
            accent = getattr(self.theme, "accent", None) or getattr(pal, "accent", "#0284c7")
            sep_bg = "rgba(0, 0, 0, 0.08)"
            nav_bg = "rgba(0, 0, 0, 0.05)"
            nav_hover = "rgba(0, 0, 0, 0.10)"
            day_hover = "rgba(0, 0, 0, 0.08)"

        # Weekdays header styling
        for lbl in self.wd_labels:
            lbl.setStyleSheet(f"color: {text_sec}; font-size: 11px; font-weight: 600; background: transparent;")

        # Separator line & today label
        if hasattr(self, "sep") and self.sep:
            self.sep.setStyleSheet(f"background-color: {sep_bg}; border: none;")

        if hasattr(self, "lbl_today") and self.lbl_today:
            self.lbl_today.setStyleSheet(f"color: {text_sec}; font-size: 11px; background: transparent;")

        # Navigation & header button stylesheet
        self.btn_header.setStyleSheet(f"""
            QPushButton#calHeaderBtn {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                color: {text_pri};
                font-size: 13.5px;
                font-weight: 700;
                padding: 4px 8px;
            }}
            QPushButton#calHeaderBtn:hover {{
                background: {nav_hover};
                border-color: {border};
            }}
        """)

        nav_btn_style = f"""
            QPushButton#calNavBtn {{
                background: {nav_bg};
                border: 1px solid {border};
                border-radius: 6px;
                color: {text_pri};
                font-size: 12px;
                font-weight: 600;
                padding: 3px 8px;
            }}
            QPushButton#calNavBtn:hover {{
                background: {nav_hover};
                color: {text_pri};
            }}
            QPushButton#calNavBtn:pressed {{
                background: {accent};
                color: #ffffff;
            }}
        """
        self.btn_prev.setStyleSheet(nav_btn_style)
        self.btn_next.setStyleSheet(nav_btn_style)
        self.btn_today.setStyleSheet(nav_btn_style)

        # Central grid buttons (days, months, years)
        self.stack.setStyleSheet(f"""
            QStackedWidget {{
                background: transparent;
                border: none;
            }}
            QPushButton#calDay {{
                background: transparent;
                border: none;
                border-radius: 6px;
                color: {text_pri};
                font-size: 12.5px;
                font-weight: 500;
            }}
            QPushButton#calDay:hover {{
                background: {day_hover};
            }}
            QPushButton#calDaySelected {{
                background: {day_hover};
                border: 1px solid {border};
                border-radius: 6px;
                color: {text_pri};
                font-size: 12.5px;
                font-weight: 600;
            }}
            QPushButton#calDayOther {{
                background: transparent;
                border: none;
                border-radius: 6px;
                color: {text_muted};
                font-size: 12.5px;
            }}
            QPushButton#calDayActive {{
                background: {accent};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                font-size: 12.5px;
                font-weight: bold;
            }}
            QPushButton#calMonthBtn, QPushButton#calYearBtn {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                color: {text_pri};
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton#calMonthBtn:hover, QPushButton#calYearBtn:hover {{
                background: {day_hover};
                border: 1px solid {border};
            }}
            QPushButton#calMonthBtnActive, QPushButton#calYearBtnActive {{
                background: {accent};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                font-weight: bold;
            }}
        """)

    def retranslate_ui(self, *args):
        try:
            self._update_view()
        except Exception:
            pass

    @property
    def lbl_month_year(self):
        return self.btn_header

    @property
    def grid(self):
        return self.grid_days

    def _prev_month(self):
        self._on_prev_clicked()

    def _next_month(self):
        self._on_next_clicked()

    def _render_grid(self):
        self._update_view()

    def _on_header_clicked(self):
        if self.view_mode == VIEW_DAYS:
            self.view_mode = VIEW_MONTHS
        elif self.view_mode == VIEW_MONTHS:
            self.view_mode = VIEW_YEARS
        elif self.view_mode == VIEW_YEARS:
            self.view_mode = VIEW_MONTHS
        self._update_view()

    def _on_prev_clicked(self):
        if self.view_mode == VIEW_DAYS:
            self.view_date = self.view_date.addMonths(-1)
        elif self.view_mode == VIEW_MONTHS:
            self.view_date = self.view_date.addYears(-1)
        elif self.view_mode == VIEW_YEARS:
            self.view_date = self.view_date.addYears(-12)
        self._update_view()

    def _on_next_clicked(self):
        if self.view_mode == VIEW_DAYS:
            self.view_date = self.view_date.addMonths(1)
        elif self.view_mode == VIEW_MONTHS:
            self.view_date = self.view_date.addYears(1)
        elif self.view_mode == VIEW_YEARS:
            self.view_date = self.view_date.addYears(12)
        self._update_view()

    def _go_today(self):
        self.current_date = QDate.currentDate()
        self.selected_date = self.current_date
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)
        self.view_mode = VIEW_DAYS
        self._update_view()
        self.date_selected.emit(self.current_date)

    def _select_day(self, d: QDate):
        self.selected_date = d
        if d.month() != self.view_date.month() or d.year() != self.view_date.year():
            self.view_date = QDate(d.year(), d.month(), 1)
        self._update_view()
        self.date_selected.emit(d)

    def _select_month(self, m: int):
        self.view_date = QDate(self.view_date.year(), m, 1)
        self.view_mode = VIEW_DAYS
        self._update_view()

    def _select_year(self, y: int):
        self.view_date = QDate(y, self.view_date.month(), 1)
        self.view_mode = VIEW_MONTHS
        self._update_view()

    def _update_view(self):
        cur = self.current_date
        if get_language() == "tr":
            day_name = _(CALENDAR_DAYS[cur.dayOfWeek() - 1])
            self.lbl_today.setText(f"{cur.day():02d}.{cur.month():02d}.{cur.year()} • {day_name}")
        else:
            month_name = _(CALENDAR_MONTHS[cur.month() - 1])
            self.lbl_today.setText(f"{cur.day()} {month_name} {cur.year()}")

        self.btn_today.setText(_("Today"))

        for idx, w in enumerate(CALENDAR_SHORT_WEEKDAYS):
            if idx < len(self.wd_labels):
                self.wd_labels[idx].setText(_(w))

        if self.view_mode == VIEW_DAYS:
            m_str = _(CALENDAR_MONTHS[self.view_date.month() - 1])
            self.btn_header.setText(f"{m_str} {self.view_date.year()}")
            self._render_days()
            self.stack.setCurrentIndex(VIEW_DAYS)
        elif self.view_mode == VIEW_MONTHS:
            self.btn_header.setText(f"{self.view_date.year()}")
            self._render_months()
            self.stack.setCurrentIndex(VIEW_MONTHS)
        elif self.view_mode == VIEW_YEARS:
            start_year = (self.view_date.year() // 12) * 12
            end_year = start_year + 11
            self.btn_header.setText(f"{start_year} - {end_year}")
            self._render_years()
            self.stack.setCurrentIndex(VIEW_YEARS)

    def _render_days(self):
        while self.grid_days.count():
            item = self.grid_days.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        first_day_col = self.view_date.dayOfWeek() - 1
        days_in_month = self.view_date.daysInMonth()
        prev_month = self.view_date.addMonths(-1)
        days_in_prev = prev_month.daysInMonth()

        day_num = 1
        next_day = 1
        for row in range(6):
            for col in range(7):
                btn = QPushButton()
                btn.setFixedSize(38, 28)
                btn.setCursor(Qt.PointingHandCursor)
                if row == 0 and col < first_day_col:
                    p_day = days_in_prev - (first_day_col - col - 1)
                    btn.setText(str(p_day))
                    btn.setObjectName("calDayOther")
                    target_d = QDate(prev_month.year(), prev_month.month(), p_day)
                    btn.clicked.connect(lambda _, d=target_d: self._select_day(d))
                elif day_num <= days_in_month:
                    btn.setText(str(day_num))
                    this_d = QDate(self.view_date.year(), self.view_date.month(), day_num)
                    if (this_d.year() == self.current_date.year() and
                        this_d.month() == self.current_date.month() and
                        this_d.day() == self.current_date.day()):
                        btn.setObjectName("calDayActive")
                    elif (self.selected_date and
                          this_d.year() == self.selected_date.year() and
                          this_d.month() == self.selected_date.month() and
                          this_d.day() == self.selected_date.day()):
                        btn.setObjectName("calDaySelected")
                    else:
                        btn.setObjectName("calDay")
                    btn.clicked.connect(lambda _, d=this_d: self._select_day(d))
                    day_num += 1
                else:
                    btn.setText(str(next_day))
                    btn.setObjectName("calDayOther")
                    next_m = self.view_date.addMonths(1)
                    target_d = QDate(next_m.year(), next_m.month(), next_day)
                    btn.clicked.connect(lambda _, d=target_d: self._select_day(d))
                    next_day += 1
                self.grid_days.addWidget(btn, row, col)

    def _render_months(self):
        while self.grid_months.count():
            item = self.grid_months.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for idx, m_name in enumerate(CALENDAR_MONTHS):
            m_num = idx + 1
            row = idx // 3
            col = idx % 3
            btn = QPushButton(_(m_name))
            btn.setFixedHeight(44)
            btn.setCursor(Qt.PointingHandCursor)
            if m_num == self.view_date.month():
                btn.setObjectName("calMonthBtnActive")
            else:
                btn.setObjectName("calMonthBtn")
            btn.clicked.connect(lambda _, m=m_num: self._select_month(m))
            self.grid_months.addWidget(btn, row, col)

    def _render_years(self):
        while self.grid_years.count():
            item = self.grid_years.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        start_year = (self.view_date.year() // 12) * 12
        for idx in range(12):
            yr = start_year + idx
            row = idx // 3
            col = idx % 3
            btn = QPushButton(str(yr))
            btn.setFixedHeight(44)
            btn.setCursor(Qt.PointingHandCursor)
            if yr == self.view_date.year():
                btn.setObjectName("calYearBtnActive")
            else:
                btn.setObjectName("calYearBtn")
            btn.clicked.connect(lambda _, y=yr: self._select_year(y))
            self.grid_years.addWidget(btn, row, col)

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.current_date = QDate.currentDate()
        self._update_view()
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()


# Legacy aliases
CalendarFlyout = VitreCalendarFlyout

__all__ = [
    "VitreCalendarFlyout",
    "CalendarFlyout",
    "CALENDAR_MONTHS",
    "CALENDAR_DAYS",
    "CALENDAR_SHORT_WEEKDAYS",
    "VIEW_DAYS",
    "VIEW_MONTHS",
    "VIEW_YEARS",
]
