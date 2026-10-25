# -*- coding: utf-8 -*-
"""
Vitre Clock - Inline Settings View (ClockSettingsView)
Provides an in-window, non-modal settings and 'About' experience:
- Independent application theme preference: System / Dark / Light
- Clock options: Time Format (24-Hour / 12-Hour), Default Clock View Mode (Both / Analog / Digital)
- 'About' card: Vector icon, app name, version, description, developer, and license
- Responsive back navigation returning directly to clock tabs
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame
)
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreSegmentedControl, VitreTheme, VitrePalette,
    SvgIconHelper, Colors, AppSettings, VitreApplication, apply_vitre_scrollbar_style
)


class ClockSettingsView(QWidget):
    """
    Inline settings and about screen for Vitre Clock.
    Embedded directly within the clock pages stack.
    """

    back_requested = Signal()
    theme_override_changed = Signal(str)  # "system", "dark", "light"
    time_format_changed = Signal(str)     # "24h" or "12h"
    clock_view_mode_changed = Signal(str) # "both", "analog", "digital"

    APP_ID = "vitre-clock"
    APP_VERSION = "1.1.0"

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("clockSettingsView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._settings = self._resolve_settings()
        self._palette = VitreTheme.current()

        self._init_ui()
        self.apply_palette(self._palette)
        VitreTheme.subscribe(self._on_system_theme_update)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self._on_system_theme_update)
        super().closeEvent(event)

    def _resolve_settings(self) -> AppSettings:
        app = VitreApplication.instance()
        if app and hasattr(app, "settings") and app.settings:
            return app.settings
        return AppSettings(self.APP_ID, default_values={
            "appearance.theme_override": "system",
            "time_format": "24h",
            "clock_view_mode": "both",
        }, parent=self)

    def _on_system_theme_update(self, palette: VitrePalette):
        pref = self._settings.get("appearance.theme_override", "system")
        if pref == "system":
            self.apply_palette(palette)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(10, 8, 10, 10)
        root_layout.setSpacing(8)

        # ---------------------------------------------------------------------
        # 1. Top Navigation Bar (Back Button + Title)
        # ---------------------------------------------------------------------
        self.header_bar = QWidget(self)
        header_layout = QHBoxLayout(self.header_bar)
        header_layout.setContentsMargins(2, 2, 2, 2)
        header_layout.setSpacing(10)

        self.btn_back = VitreButton(self.header_bar, variant="secondary", size="sm")
        self.btn_back.setText(_("Geri"))
        self.btn_back.set_icon_name("arrow_left", 14)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setToolTip(_("Saat ekranına dön (Esc)"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.btn_back)

        self.lbl_header_title = QLabel(_("Saat Ayarları"), self.header_bar)
        self.lbl_header_title.setFont(QFont("Inter", 13, QFont.Weight.DemiBold))
        header_layout.addWidget(self.lbl_header_title)
        header_layout.addStretch(1)

        root_layout.addWidget(self.header_bar)

        # ---------------------------------------------------------------------
        # 2. Scroll Area for Settings Cards
        # ---------------------------------------------------------------------
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        apply_vitre_scrollbar_style(self.scroll_area, palette=self._palette)

        self.scroll_content = QWidget()
        self.scroll_content.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_content.setStyleSheet("background: transparent;")
        content_layout = QVBoxLayout(self.scroll_content)
        content_layout.setContentsMargins(2, 2, 2, 6)
        content_layout.setSpacing(10)

        # ---------------------------------------------------------------------
        # Card 1: Appearance & Theme
        # ---------------------------------------------------------------------
        self.card_theme = VitreCard(self.scroll_content, radius=12.0)
        theme_card_lay = VitreCard.card_layout(self.card_theme, margin=12, spacing=8)

        self.lbl_theme_title = QLabel(_("Görünüm ve Tema"), self.card_theme)
        self.lbl_theme_title.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        theme_card_lay.addWidget(self.lbl_theme_title)

        self.lbl_theme_desc = QLabel(
            _("Uygulama temasını sistem ayarlarından bağımsız olarak belirleyin."),
            self.card_theme
        )
        self.lbl_theme_desc.setWordWrap(True)
        theme_card_lay.addWidget(self.lbl_theme_desc)

        cur_theme_pref = self._settings.get("appearance.theme_override", "system")
        self.theme_switcher = VitreSegmentedControl(
            parent=self.card_theme,
            segments=[
                ("system", _("Sistem"), "display"),
                ("dark", _("Koyu"), "moon"),
                ("light", _("Aydınlık"), "sun"),
            ],
            default_key=cur_theme_pref,
            radius=8.0,
            font_size=10,
            item_padding=8,
            min_item_width=0,
            equal_widths=True,
        )
        self.theme_switcher.current_changed.connect(self._on_theme_selection_changed)
        theme_card_lay.addWidget(self.theme_switcher)

        content_layout.addWidget(self.card_theme)

        # ---------------------------------------------------------------------
        # Card 2: Clock Preferences
        # ---------------------------------------------------------------------
        self.card_clock = VitreCard(self.scroll_content, radius=12.0)
        clock_card_lay = VitreCard.card_layout(self.card_clock, margin=12, spacing=8)

        self.lbl_clock_title = QLabel(_("Saat Seçenekleri"), self.card_clock)
        self.lbl_clock_title.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        clock_card_lay.addWidget(self.lbl_clock_title)

        # Time Format Row
        self.lbl_format_sub = QLabel(_("Saat Biçimi:"), self.card_clock)
        clock_card_lay.addWidget(self.lbl_format_sub)

        cur_format = self._settings.get("time_format", "24h")
        self.format_switcher = VitreSegmentedControl(
            parent=self.card_clock,
            segments=[
                ("24h", _("24-Saat (14:30)")),
                ("12h", _("12-Saat (02:30 PM)")),
            ],
            default_key=cur_format,
            radius=8.0,
            font_size=10,
            item_padding=8,
            min_item_width=0,
            equal_widths=True,
        )
        self.format_switcher.current_changed.connect(self._on_format_pref_changed)
        clock_card_lay.addWidget(self.format_switcher)

        # Clock View Mode Row
        self.lbl_mode_sub = QLabel(_("Varsayılan Kadran Görünümü:"), self.card_clock)
        clock_card_lay.addWidget(self.lbl_mode_sub)

        cur_mode = self._settings.get("clock_view_mode", "both")
        self.mode_switcher = VitreSegmentedControl(
            parent=self.card_clock,
            segments=[
                ("both", _("Her İkisi")),
                ("analog", _("Analog")),
                ("digital", _("Dijital")),
            ],
            default_key=cur_mode,
            radius=8.0,
            font_size=10,
            item_padding=8,
            min_item_width=0,
            equal_widths=True,
        )
        self.mode_switcher.current_changed.connect(self._on_mode_pref_changed)
        clock_card_lay.addWidget(self.mode_switcher)

        content_layout.addWidget(self.card_clock)

        # ---------------------------------------------------------------------
        # Card 3: About Application ("Hakkında")
        # ---------------------------------------------------------------------
        self.card_about = VitreCard(self.scroll_content, radius=12.0)
        about_card_lay = VitreCard.card_layout(self.card_about, margin=14, spacing=10)

        # Header with App Icon and Title
        app_header_row = QHBoxLayout()
        app_header_row.setSpacing(12)

        self.lbl_app_icon = QLabel(self.card_about)
        self.lbl_app_icon.setFixedSize(44, 44)
        self.lbl_app_icon.setAlignment(Qt.AlignCenter)
        app_header_row.addWidget(self.lbl_app_icon)

        app_title_col = QVBoxLayout()
        app_title_col.setSpacing(2)
        self.lbl_app_name = QLabel(_("Saat"), self.card_about)
        self.lbl_app_name.setFont(QFont("Inter", 13, QFont.Weight.Bold))
        app_title_col.addWidget(self.lbl_app_name)

        self.lbl_app_version = QLabel(f"v{self.APP_VERSION} · Vitre Edition", self.card_about)
        self.lbl_app_version.setFont(QFont("Inter", 9))
        app_title_col.addWidget(self.lbl_app_version)
        app_header_row.addLayout(app_title_col)
        app_header_row.addStretch(1)

        about_card_lay.addLayout(app_header_row)

        self.lbl_about_desc = QLabel(
            _("ArtanOS Vitre için hassas dünya saatleri, alarmlar, "
              "tur zamanlayıcılı kronometre ve geri sayım sayacı sunan modern saat uygulaması."),
            self.card_about
        )
        self.lbl_about_desc.setWordWrap(True)
        about_card_lay.addWidget(self.lbl_about_desc)

        # Meta rows
        self.lbl_about_dev = QLabel("Geliştirici: ArtanOS Team", self.card_about)
        about_card_lay.addWidget(self.lbl_about_dev)

        self.lbl_about_license = QLabel("Lisans: GNU GPL-3.0", self.card_about)
        about_card_lay.addWidget(self.lbl_about_license)

        content_layout.addWidget(self.card_about)
        content_layout.addStretch(1)

        self.scroll_area.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll_area, 1)

    def _on_theme_selection_changed(self, mode_key: str):
        self._settings.set("appearance.theme_override", mode_key)
        self.theme_override_changed.emit(mode_key)

    def _on_format_pref_changed(self, format_key: str):
        self._settings.set("time_format", format_key)
        self.time_format_changed.emit(format_key)

    def _on_mode_pref_changed(self, mode_key: str):
        self._settings.set("clock_view_mode", mode_key)
        self.clock_view_mode_changed.emit(mode_key)

    def get_theme_override(self) -> str:
        """Returns the current theme override setting ('system', 'dark', 'light')."""
        return self._settings.get("appearance.theme_override", "system")

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        is_dark = getattr(palette, "is_dark", True)
        if callable(is_dark):
            is_dark = is_dark()

        text_pri = palette.text_primary
        text_sec = palette.text_secondary
        accent = palette.accent

        # Header Title
        self.lbl_header_title.setStyleSheet(f"color: {text_pri}; background: transparent;")

        # Card Titles & Descriptions
        for lbl in (self.lbl_theme_title, self.lbl_clock_title, self.lbl_app_name):
            lbl.setStyleSheet(f"color: {text_pri}; background: transparent;")

        for lbl in (
            self.lbl_theme_desc, self.lbl_format_sub, self.lbl_mode_sub,
            self.lbl_app_version, self.lbl_about_desc, self.lbl_about_dev, self.lbl_about_license
        ):
            lbl.setStyleSheet(f"color: {text_sec}; background: transparent; font-size: 11px;")

        # App Icon Pixmap
        icon_col = accent if is_dark else Colors.darken(accent, 0.15)
        self.lbl_app_icon.setPixmap(SvgIconHelper.pixmap("clock", icon_col, 36))

        # Refresh scrollbar & cards & controls
        apply_vitre_scrollbar_style(self.scroll_area, palette=palette)
        self.card_theme.apply_palette(palette)
        self.card_clock.apply_palette(palette)
        self.card_about.apply_palette(palette)
        self.btn_back.apply_palette(palette)
        self.theme_switcher.apply_palette(palette)
        self.format_switcher.apply_palette(palette)
        self.mode_switcher.apply_palette(palette)


__all__ = ["ClockSettingsView"]
