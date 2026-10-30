# -*- coding: utf-8 -*-
"""
Vitre System Manager - Inline Settings View (SysmanSettingsView)
Provides an in-window, non-modal settings and 'About' experience conforming to
Section 4 of the Vitre Application Architecture standard (docs/development/ARCHITECTURE.tr.md):
- Independent application theme preference: System / Dark / Light (appearance.theme_override)
- Telemetry interval configuration (1s, 3s, 5s, 10s)
- 'About' card: Vector icon, app name, version, description, developer, and platform info
- Responsive back navigation returning directly to previous System Manager view
"""

import os
import platform
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame
)
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreSegmentedControl, VitreTheme, VitrePalette,
    SvgIconHelper, AppSettings, VitreApplication, apply_vitre_scrollbar_style
)
from src.vitre_sysman.core.constants import (
    APP_ID, APP_VERSION, VALID_INTERVALS, DEFAULT_INTERVAL
)


class SysmanSettingsView(QWidget):
    """
    Inline settings and about screen for Vitre System Manager.
    Embedded directly within the view stack for seamless, modal-free navigation.
    """

    back_requested = Signal()
    interval_changed = Signal(float)
    theme_override_changed = Signal(str)  # "system", "dark", "light"

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("sysmanSettingsView")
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
        return AppSettings(APP_ID, default_values={
            "appearance.theme_override": "system",
            "interval_sec": DEFAULT_INTERVAL,
        }, parent=self)

    def _on_system_theme_update(self, palette: VitrePalette):
        pref = self._settings.get("appearance.theme_override", "system")
        if pref == "system":
            self.apply_palette(palette)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(18, 16, 18, 16)
        root_layout.setSpacing(12)

        # ---------------------------------------------------------------------
        # 1. Top Navigation Bar (Back Button + Title)
        # ---------------------------------------------------------------------
        self.header_bar = QWidget(self)
        header_layout = QHBoxLayout(self.header_bar)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        self.btn_back = VitreButton(self.header_bar, variant="secondary", size="sm")
        self.btn_back.setText(_("Back"))
        self.btn_back.set_icon_name("arrow_left", 14)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setToolTip(_("Return to system view (Esc)"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.btn_back)

        self.lbl_header_title = QLabel(_("Settings & About"), self.header_bar)
        self.lbl_header_title.setFont(QFont("Inter", 13, QFont.Bold))
        header_layout.addWidget(self.lbl_header_title)
        header_layout.addStretch(1)

        root_layout.addWidget(self.header_bar)

        # ---------------------------------------------------------------------
        # 2. Scroll Area for Settings Sections
        # ---------------------------------------------------------------------
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("sysmanSettingsScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.setStyleSheet("QScrollArea#sysmanSettingsScrollArea { background: transparent; border: none; }")
        self.scroll_area.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.viewport().setStyleSheet("background: transparent;")
        apply_vitre_scrollbar_style(self.scroll_area)

        scroll_content = QWidget(self.scroll_area)
        scroll_content.setAttribute(Qt.WA_TranslucentBackground, True)
        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(0, 0, 8, 0)
        content_layout.setSpacing(14)

        # Card 1: Appearance & Theme
        self.theme_card = self._build_theme_card(scroll_content)
        content_layout.addWidget(self.theme_card)

        # Card 2: Metrics Update Interval
        self.interval_card = self._build_interval_card(scroll_content)
        content_layout.addWidget(self.interval_card)

        # Card 3: About & Architecture
        self.about_card = self._build_about_card(scroll_content)
        content_layout.addWidget(self.about_card)

        content_layout.addStretch(1)
        self.scroll_area.setWidget(scroll_content)
        root_layout.addWidget(self.scroll_area, 1)

    def _build_theme_card(self, parent: QWidget) -> VitreCard:
        card = VitreCard(parent=parent, radius=12.0)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        # Title Row
        row = QHBoxLayout()
        row.setSpacing(10)
        ic = QLabel(card)
        ic.setPixmap(SvgIconHelper.pixmap("palette", "#38bdf8", 18))
        row.addWidget(ic)

        title = QLabel(_("Appearance"), card)
        title.setFont(QFont("Inter", 12, QFont.Bold))
        row.addWidget(title)
        row.addStretch(1)
        layout.addLayout(row)

        desc = QLabel(_("Choose how System Manager looks on your desktop."), card)
        desc.setStyleSheet("color: rgba(148, 163, 184, 0.9); font-size: 11.5px;")
        layout.addWidget(desc)

        # Segmented Control: System / Dark / Light
        saved_theme = self._settings.get("appearance.theme_override", "system")
        self.theme_segmented = VitreSegmentedControl(
            parent=card,
            segments=[
                ("system", _("System")),
                ("dark", _("Dark")),
                ("light", _("Light")),
            ],
            default_key=saved_theme,
        )
        self.theme_segmented.current_changed.connect(self._on_theme_override_selected)
        layout.addWidget(self.theme_segmented)

        return card

    def _build_interval_card(self, parent: QWidget) -> VitreCard:
        card = VitreCard(parent=parent, radius=12.0)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        row = QHBoxLayout()
        row.setSpacing(10)
        ic = QLabel(card)
        ic.setPixmap(SvgIconHelper.pixmap("clock", "#10b981", 18))
        row.addWidget(ic)

        title = QLabel(_("Metrics Update Rate"), card)
        title.setFont(QFont("Inter", 12, QFont.Bold))
        row.addWidget(title)
        row.addStretch(1)
        layout.addLayout(row)

        desc = QLabel(_("Frequency of CPU, RAM, GPU, and process telemetry sampling."), card)
        desc.setStyleSheet("color: rgba(148, 163, 184, 0.9); font-size: 11.5px;")
        layout.addWidget(desc)

        # Segmented Control: 1s / 3s / 5s / 10s
        saved_interval = str(float(self._settings.get("interval_sec", DEFAULT_INTERVAL)))
        self.interval_segmented = VitreSegmentedControl(
            parent=card,
            segments=[
                ("1.0", _("1 second")),
                ("3.0", _("3 seconds")),
                ("5.0", _("5 seconds")),
                ("10.0", _("10 seconds")),
            ],
            default_key=saved_interval,
        )
        self.interval_segmented.current_changed.connect(self._on_interval_selected)
        layout.addWidget(self.interval_segmented)

        return card

    def _build_about_card(self, parent: QWidget) -> VitreCard:
        card = VitreCard(parent=parent, radius=12.0)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Header with Logo
        head_row = QHBoxLayout()
        head_row.setSpacing(14)

        logo = QLabel(card)
        logo.setFixedSize(48, 48)
        logo.setPixmap(SvgIconHelper.pixmap("sysman", "#38bdf8", 42))
        head_row.addWidget(logo)

        info_box = QVBoxLayout()
        info_box.setSpacing(2)
        app_name = QLabel(_("System Manager"), card)
        app_name.setFont(QFont("Inter", 13, QFont.Bold))
        info_box.addWidget(app_name)

        ver_lbl = QLabel(f"v{APP_VERSION} · Vitre Edition", card)
        ver_lbl.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: 600;")
        info_box.addWidget(ver_lbl)

        head_row.addLayout(info_box, 1)
        layout.addLayout(head_row)

        # Description
        desc = QLabel(
            _("Hardware resources, active processes, and background service monitor for Artan Linux."),
            card
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: rgba(255, 255, 255, 0.80); font-size: 12px;")
        layout.addWidget(desc)

        # System info snippet
        sys_info = QFrame(card)
        sys_info.setStyleSheet("background: rgba(0, 0, 0, 0.15); border-radius: 8px; padding: 6px;")
        s_layout = QVBoxLayout(sys_info)
        s_layout.setContentsMargins(8, 8, 8, 8)
        s_layout.setSpacing(4)

        def _row(k, v):
            r = QHBoxLayout()
            kl = QLabel(k, sys_info)
            kl.setStyleSheet("color: rgba(148, 163, 184, 0.85); font-size: 11px;")
            vl = QLabel(v, sys_info)
            vl.setStyleSheet("color: #ffffff; font-size: 11px; font-weight: 600;")
            r.addWidget(kl)
            r.addStretch(1)
            r.addWidget(vl)
            s_layout.addLayout(r)

        _row(_("Compositor:"), "Arvit Wayland Compositor (wlroots 0.18)")
        _row(_("OS Architecture:"), platform.machine())
        _row(_("Python / PySide6:"), platform.python_version())

        layout.addWidget(sys_info)
        return card

    def _on_theme_override_selected(self, key: str):
        self._settings.set("appearance.theme_override", key, auto_save=True)
        self.theme_override_changed.emit(key)

    def _on_interval_selected(self, key: str):
        try:
            val = float(key)
            self._settings.set("interval_sec", val, auto_save=True)
            self.interval_changed.emit(val)
        except (ValueError, TypeError):
            pass

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def retranslate_ui(self):
        self.lbl_header_title.setText(_("Settings & About"))
        self.btn_back.setText(_("Back"))


__all__ = ["SysmanSettingsView"]
