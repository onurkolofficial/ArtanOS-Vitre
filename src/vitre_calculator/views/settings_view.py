# -*- coding: utf-8 -*-
"""
Vitre Calculator - Inline Settings View (CalculatorSettingsView)
Provides an in-window, non-modal settings and 'About' experience:
- Independent application theme preference: System / Dark / Light
- Calculation defaults: Default Mode (Standard / Scientific), Angle Unit (DEG / RAD)
- 'About' card: Vector icon, app name, version, description, developer, and license
- Responsive back navigation returning directly to calculator view
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QScrollArea, QSizePolicy
)
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreSegmentedControl, VitreTheme, VitrePalette,
    SvgIconHelper, Colors, AppSettings, VitreApplication, apply_vitre_scrollbar_style,
    VitreLayout, VitreText
)
from ..core.constants import CalcMode, AngleMode


class CalculatorSettingsView(QWidget):
    """
    Inline settings and about screen for Vitre Calculator.
    Replaces modal settings dialogs with a modern within-window frosted workflow.
    """

    back_requested = Signal()
    theme_override_changed = Signal(str)  # "system", "dark", "light"
    mode_changed = Signal(str)            # CalcMode.NORMAL or CalcMode.ADVANCED
    angle_mode_changed = Signal(str)      # AngleMode.DEG or AngleMode.RAD

    APP_ID = "vitre-calculator"
    APP_VERSION = "1.0.0.202612"

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("calculatorSettingsView")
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
            "mode": CalcMode.NORMAL,
            "angle_mode": AngleMode.DEG,
        }, parent=self)

    def _on_system_theme_update(self, palette: VitrePalette):
        pref = self._settings.get("appearance.theme_override", "system")
        if pref == "system":
            self.apply_palette(palette)

    def _init_ui(self):
        root_layout = VitreLayout.vertical(self, spacing=8, margins=(10, 8, 10, 10))

        # ---------------------------------------------------------------------
        # 1. Top Navigation Bar (Back Button + Title)
        # ---------------------------------------------------------------------
        self.header_bar = QWidget(self)
        header_layout = VitreLayout.horizontal(self.header_bar, spacing=10, margins=(2, 2, 2, 2))

        self.btn_back = VitreButton(self.header_bar, variant="secondary", size="sm")
        self.btn_back.setText(_("Geri"))
        self.btn_back.set_icon_name("arrow_left", 14)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setToolTip(_("Hesap makinesine dön (Esc)"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.btn_back)

        self.lbl_header_title = VitreText(_("Hesap Makinesi Ayarları"), parent=self.header_bar, size="subtitle", weight="semibold")
        header_layout.addWidget(self.lbl_header_title)
        header_layout.addStretch(1)

        root_layout.addWidget(self.header_bar)

        # ---------------------------------------------------------------------
        # 2. Scroll Area for Settings Cards
        # ---------------------------------------------------------------------
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(self.scroll_area.Shape.NoFrame)
        self.scroll_area.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        apply_vitre_scrollbar_style(self.scroll_area, palette=self._palette)

        self.scroll_content = QWidget()
        self.scroll_content.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_content.setStyleSheet("background: transparent;")
        content_layout = VitreLayout.vertical(self.scroll_content, spacing=10, margins=(2, 2, 2, 6))

        # ---------------------------------------------------------------------
        # Card 1: Appearance & Theme
        # ---------------------------------------------------------------------
        self.card_theme = VitreCard(self.scroll_content, radius=12.0)
        theme_card_lay = VitreCard.card_layout(self.card_theme, margin=12, spacing=8)

        self.lbl_theme_title = VitreText(_("Görünüm ve Tema"), parent=self.card_theme, size="body", weight="bold")
        theme_card_lay.addWidget(self.lbl_theme_title)

        self.lbl_theme_desc = VitreText(
            _("Uygulama temasını sistem ayarlarından bağımsız olarak belirleyin."),
            parent=self.card_theme,
            variant="secondary",
            size="caption",
            wrap=True,
        )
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
        # Card 2: Calculation Preferences
        # ---------------------------------------------------------------------
        self.card_calc = VitreCard(self.scroll_content, radius=12.0)
        calc_card_lay = VitreCard.card_layout(self.card_calc, margin=12, spacing=8)

        self.lbl_calc_title = VitreText(_("Hesaplama Seçenekleri"), parent=self.card_calc, size="body", weight="bold")
        calc_card_lay.addWidget(self.lbl_calc_title)

        # Mode row
        self.lbl_mode_sub = VitreText(_("Varsayılan Başlangıç Modu:"), parent=self.card_calc, variant="secondary", size="caption")
        calc_card_lay.addWidget(self.lbl_mode_sub)

        cur_mode = self._settings.get("mode", CalcMode.NORMAL)
        self.mode_switcher = VitreSegmentedControl(
            parent=self.card_calc,
            segments=[
                (CalcMode.NORMAL, _("Standart")),
                (CalcMode.ADVANCED, _("Bilimsel")),
            ],
            default_key=cur_mode,
            radius=8.0,
            font_size=10,
            item_padding=8,
            min_item_width=0,
            equal_widths=True,
        )
        self.mode_switcher.current_changed.connect(self._on_mode_pref_changed)
        calc_card_lay.addWidget(self.mode_switcher)

        # Angle mode row
        self.lbl_angle_sub = VitreText(_("Varsayılan Açı Birimi:"), parent=self.card_calc, variant="secondary", size="caption")
        calc_card_lay.addWidget(self.lbl_angle_sub)

        cur_angle = self._settings.get("angle_mode", AngleMode.DEG)
        self.angle_switcher = VitreSegmentedControl(
            parent=self.card_calc,
            segments=[
                (AngleMode.DEG, _("Derece (DEG)")),
                (AngleMode.RAD, _("Radyan (RAD)")),
            ],
            default_key=cur_angle,
            radius=8.0,
            font_size=10,
            item_padding=8,
            min_item_width=0,
            equal_widths=True,
        )
        self.angle_switcher.current_changed.connect(self._on_angle_pref_changed)
        calc_card_lay.addWidget(self.angle_switcher)

        content_layout.addWidget(self.card_calc)

        # ---------------------------------------------------------------------
        # Card 3: About Application ("Hakkında")
        # ---------------------------------------------------------------------
        self.card_about = VitreCard(self.scroll_content, radius=12.0)
        about_card_lay = VitreCard.card_layout(self.card_about, margin=14, spacing=10)

        # Header with App Icon and Title
        app_header_row = VitreLayout.horizontal(spacing=12)

        self.lbl_app_icon = VitreText(parent=self.card_about)
        self.lbl_app_icon.setFixedSize(44, 44)
        self.lbl_app_icon.setAlignment(Qt.AlignCenter)
        app_header_row.addWidget(self.lbl_app_icon)

        app_title_col = VitreLayout.vertical(spacing=2)
        self.lbl_app_name = VitreText(_("Hesap Makinesi"), parent=self.card_about, size="subtitle", weight="bold")
        app_title_col.addWidget(self.lbl_app_name)

        self.lbl_app_version = VitreText(f"v{self.APP_VERSION} · Vitre Edition", parent=self.card_about, variant="muted", size="small")
        app_title_col.addWidget(self.lbl_app_version)
        app_header_row.addLayout(app_title_col)
        app_header_row.addStretch(1)

        about_card_lay.addLayout(app_header_row)

        self.lbl_about_desc = VitreText(
            _("ArtanOS Vitre için yerel, modern ve akıcı hesap makinesi uygulaması. "
              "Temel aritmetik, trigonometrik ve bilimsel fonksiyonlar ile işlem geçmişi desteği sunar."),
            parent=self.card_about,
            variant="secondary",
            size="caption",
            wrap=True,
        )
        about_card_lay.addWidget(self.lbl_about_desc)

        # Meta rows
        self.lbl_about_dev = VitreText("Geliştirici: ArtanOS Team", parent=self.card_about, variant="secondary", size="caption")
        about_card_lay.addWidget(self.lbl_about_dev)

        self.lbl_about_license = VitreText("Lisans: GNU GPL-3.0", parent=self.card_about, variant="secondary", size="caption")
        about_card_lay.addWidget(self.lbl_about_license)

        content_layout.addWidget(self.card_about)
        content_layout.addStretch(1)

        self.scroll_area.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll_area, 1)

    def _on_theme_selection_changed(self, mode_key: str):
        self._settings.set("appearance.theme_override", mode_key)
        self.theme_override_changed.emit(mode_key)

    def _on_mode_pref_changed(self, mode_key: str):
        self._settings.set("mode", mode_key)
        self.mode_changed.emit(mode_key)

    def _on_angle_pref_changed(self, angle_key: str):
        self._settings.set("angle_mode", angle_key)
        self.angle_mode_changed.emit(angle_key)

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
        for lbl in (self.lbl_theme_title, self.lbl_calc_title, self.lbl_app_name):
            lbl.setStyleSheet(f"color: {text_pri}; background: transparent;")

        for lbl in (
            self.lbl_theme_desc, self.lbl_mode_sub, self.lbl_angle_sub,
            self.lbl_app_version, self.lbl_about_desc, self.lbl_about_dev, self.lbl_about_license
        ):
            lbl.setStyleSheet(f"color: {text_sec}; background: transparent; font-size: 11px;")

        # App Icon Pixmap
        icon_col = accent if is_dark else Colors.darken(accent, 0.15)
        self.lbl_app_icon.setPixmap(SvgIconHelper.pixmap("calculator", icon_col, 36))

        # Refresh scrollbar & cards & controls
        apply_vitre_scrollbar_style(self.scroll_area, palette=palette)
        self.card_theme.apply_palette(palette)
        self.card_calc.apply_palette(palette)
        self.card_about.apply_palette(palette)
        self.btn_back.apply_palette(palette)
        self.theme_switcher.apply_palette(palette)
        self.mode_switcher.apply_palette(palette)
        self.angle_switcher.apply_palette(palette)


__all__ = ["CalculatorSettingsView"]
