# -*- coding: utf-8 -*-
"""
Vitre Files - Inline Settings View (FilesSettingsView)
Provides an in-window, non-modal settings and 'About' experience:
- Independent application theme preference: System / Dark / Light
- Default view mode preference: Grid vs List
- Default icon sizing preference: Small, Medium, Large
- Behavior toggles: Show hidden files, Confirm delete
- 'About' card: Vector icon, app name, version, description, developer, and license
- Responsive back navigation returning directly to active file view
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QScrollArea
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreSwitch, VitreSegmentedControl, VitreScrollBar,
    VitreTheme, VitrePalette, SvgIconHelper, AppSettings, VitreApplication,
    apply_vitre_scrollbar_style, VitreLayout, VitreText, VitreSpacer
)
from src.vitre_files.core.constants import APP_ID, APP_VERSION


class FilesSettingsView(QWidget):
    """
    Inline settings and about screen for Vitre Files.
    Embedded directly within the QStackedWidget pages stack of VitreFilesContentWidget.
    """

    back_requested = Signal()
    theme_override_changed = Signal(str)  # "system", "dark", "light"
    default_view_mode_changed = Signal(str)  # "grid" or "list"
    default_icon_size_changed = Signal(str)  # "small", "medium", "large"
    show_hidden_changed = Signal(bool)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("filesSettingsView")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._settings = self._resolve_settings()
        self._palette = VitreTheme.current()

        self._init_ui()
        self.apply_palette(self._palette)

        # Connect to system theme bus for auto-updating when on "system" pref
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
            "files.view_mode": "grid",
            "files.icon_size": "medium",
            "files.show_hidden": False,
            "files.confirm_delete": True,
        }, parent=self)

    def _on_system_theme_update(self, palette: VitrePalette):
        pref = self._settings.get("appearance.theme_override", "system")
        if pref == "system":
            self.apply_palette(palette)

    def _init_ui(self):
        root_layout = VitreLayout.vertical(self, spacing=10, margins=(16, 12, 16, 16))

        # ---------------------------------------------------------------------
        # 1. Top Navigation Bar (Back Button + Title)
        # ---------------------------------------------------------------------
        self.header_bar = QWidget(self)
        header_layout = VitreLayout.horizontal(self.header_bar, spacing=12, margins=0)

        self.btn_back = VitreButton(self.header_bar, variant="secondary", size="sm")
        self.btn_back.setText(_("Dosyalara Dön"))
        self.btn_back.set_icon_name("arrow_left", 14)
        self.btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_back.setToolTip(_("Dosya yöneticisine dön (Esc)"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.btn_back)

        self.lbl_header_title = VitreText(_("Dosya Yöneticisi Ayarları"), parent=self.header_bar, variant="primary", size="subtitle", weight="demibold")
        self.lbl_header_title.setFont(QFont("Inter", 14, QFont.Weight.DemiBold))
        header_layout.addWidget(self.lbl_header_title)
        header_layout.addStretch(1)

        root_layout.addWidget(self.header_bar)

        # ---------------------------------------------------------------------
        # 2. Scroll Area for Settings Cards
        # ---------------------------------------------------------------------
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(self.scroll_area.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBar(VitreScrollBar(Qt.Orientation.Vertical, self.scroll_area))
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        apply_vitre_scrollbar_style(self.scroll_area)

        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("settingsScrollContent")
        self.scroll_layout = VitreLayout.vertical(self.scroll_content, spacing=14, margins=(0, 4, 8, 16))

        # ---------------------------------------------------------------------
        # CARD 1: Appearance & Theme
        # ---------------------------------------------------------------------
        self.card_theme = VitreCard(self.scroll_content, elevation=1)
        theme_card_layout = VitreLayout.vertical(self.card_theme, spacing=12, margins=16)

        lbl_theme_title = VitreText(_("Görünüm ve Tema"), parent=self.card_theme, variant="primary", size="body", weight="demibold")
        lbl_theme_title.setFont(QFont("Inter", 12, QFont.Weight.DemiBold))
        theme_card_layout.addWidget(lbl_theme_title)

        lbl_theme_desc = VitreText(
            _("Uygulamanın genel Artan OS temasını takip etmesini veya kalıcı bir tema kullanmasını seçin."),
            parent=self.card_theme,
            variant="secondary",
            size="caption",
            wrap=True
        )
        theme_card_layout.addWidget(lbl_theme_desc)

        theme_row = VitreLayout.horizontal()
        lbl_theme_row = VitreText(_("Uygulama Teması:"), parent=self.card_theme, variant="primary", size="small", weight="medium")
        lbl_theme_row.setFont(QFont("Inter", 10, QFont.Weight.Medium))
        theme_row.addWidget(lbl_theme_row)
        theme_row.addStretch(1)

        self.theme_switcher = VitreSegmentedControl(self.card_theme)
        self.theme_switcher.add_item("system", _("Sistem"), icon="sliders")
        self.theme_switcher.add_item("dark", _("Koyu"), icon="moon")
        self.theme_switcher.add_item("light", _("Aydınlık"), icon="sun")

        current_theme_pref = self._settings.get("appearance.theme_override", "system")
        self.theme_switcher.set_current(current_theme_pref)
        self.theme_switcher.current_changed.connect(self._on_theme_selection_changed)
        theme_row.addWidget(self.theme_switcher)

        theme_card_layout.addLayout(theme_row)
        self.scroll_layout.addWidget(self.card_theme)

        # ---------------------------------------------------------------------
        # CARD 2: File Browser Preferences
        # ---------------------------------------------------------------------
        self.card_prefs = VitreCard(self.scroll_content, elevation=1)
        prefs_card_layout = VitreLayout.vertical(self.card_prefs, spacing=12, margins=16)

        lbl_prefs_title = VitreText(_("Dosya Tarayıcısı Tercihleri"), parent=self.card_prefs, variant="primary", size="body", weight="demibold")
        lbl_prefs_title.setFont(QFont("Inter", 12, QFont.Weight.DemiBold))
        prefs_card_layout.addWidget(lbl_prefs_title)

        # Row 1: Default View Mode (Grid vs List)
        row_view = VitreLayout.horizontal()
        lbl_view = VitreText(_("Varsayılan Görünüm Düzeni:"), parent=self.card_prefs, variant="primary", size="small", weight="medium")
        lbl_view.setFont(QFont("Inter", 10, QFont.Weight.Medium))
        row_view.addWidget(lbl_view)
        row_view.addStretch(1)

        self.view_switcher = VitreSegmentedControl(self.card_prefs)
        self.view_switcher.add_item("grid", _("Izgara"), icon="layout")
        self.view_switcher.add_item("list", _("Liste"), icon="list")
        self.view_switcher.set_current(self._settings.get("files.view_mode", "grid"))
        self.view_switcher.current_changed.connect(self._on_view_mode_changed)
        row_view.addWidget(self.view_switcher)
        prefs_card_layout.addLayout(row_view)

        # Row 2: Default Icon Size (Small, Medium, Large)
        row_size = VitreLayout.horizontal()
        lbl_size = VitreText(_("Varsayılan Simge Boyutu:"), parent=self.card_prefs, variant="primary", size="small", weight="medium")
        lbl_size.setFont(QFont("Inter", 10, QFont.Weight.Medium))
        row_size.addWidget(lbl_size)
        row_size.addStretch(1)

        self.size_switcher = VitreSegmentedControl(self.card_prefs)
        self.size_switcher.add_item("small", _("Küçük"))
        self.size_switcher.add_item("medium", _("Orta"))
        self.size_switcher.add_item("large", _("Büyük"))
        self.size_switcher.set_current(self._settings.get("files.icon_size", "medium"))
        self.size_switcher.current_changed.connect(self._on_icon_size_changed)
        row_size.addWidget(self.size_switcher)
        prefs_card_layout.addLayout(row_size)

        # Row 3: Show Hidden Files Toggle
        row_hidden = VitreLayout.horizontal()
        lbl_hidden = VitreText(_("Gizli dosya ve klasörleri varsayılan olarak göster"), parent=self.card_prefs, variant="primary", size="small", weight="medium")
        lbl_hidden.setFont(QFont("Inter", 10, QFont.Weight.Medium))
        row_hidden.addWidget(lbl_hidden)
        row_hidden.addStretch(1)

        self.switch_hidden = VitreSwitch(self.card_prefs)
        self.switch_hidden.setChecked(self._settings.get("files.show_hidden", False))
        self.switch_hidden.toggled.connect(self._on_show_hidden_toggled)
        row_hidden.addWidget(self.switch_hidden)
        prefs_card_layout.addLayout(row_hidden)

        # Row 4: Confirm Delete Toggle
        row_confirm = VitreLayout.horizontal()
        lbl_confirm = VitreText(_("Kalıcı silme işlemlerinde onay iste"), parent=self.card_prefs, variant="primary", size="small", weight="medium")
        lbl_confirm.setFont(QFont("Inter", 10, QFont.Weight.Medium))
        row_confirm.addWidget(lbl_confirm)
        row_confirm.addStretch(1)

        self.switch_confirm = VitreSwitch(self.card_prefs)
        self.switch_confirm.setChecked(self._settings.get("files.confirm_delete", True))
        self.switch_confirm.toggled.connect(lambda chk: self._settings.set("files.confirm_delete", chk))
        row_confirm.addWidget(self.switch_confirm)
        prefs_card_layout.addLayout(row_confirm)

        self.scroll_layout.addWidget(self.card_prefs)

        # ---------------------------------------------------------------------
        # CARD 3: About Vitre Files
        # ---------------------------------------------------------------------
        self.card_about = VitreCard(self.scroll_content, elevation=1)
        about_card_layout = VitreLayout.vertical(self.card_about, spacing=10, margins=16)

        about_top = VitreLayout.horizontal(spacing=14)

        icon_lbl = VitreText("", parent=self.card_about)
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("folder", "#38bdf8", 40))
        about_top.addWidget(icon_lbl)

        meta_col = VitreLayout.vertical(spacing=2)

        lbl_app_name = VitreText(_("Vitre Dosyalar (Vitre Files)"), parent=self.card_about, variant="primary", size="subtitle", weight="bold")
        lbl_app_name.setFont(QFont("Inter", 13, QFont.Weight.Bold))
        meta_col.addWidget(lbl_app_name)

        lbl_app_ver = VitreText(f"v{APP_VERSION} · Vitre Native Edition", parent=self.card_about, variant="accent", size="caption", weight="medium")
        meta_col.addWidget(lbl_app_ver)

        about_top.addLayout(meta_col, 1)
        about_card_layout.addLayout(about_top)

        lbl_about_desc = VitreText(
            _("Artan OS için donanım hızlandırmalı, akrilik cam efektli ve çok sekmeli yerel dosya yöneticisi."),
            parent=self.card_about,
            variant="secondary",
            size="caption",
            wrap=True
        )
        about_card_layout.addWidget(lbl_about_desc)

        sep = VitreSpacer(height=1, line=True, parent=self.card_about)
        about_card_layout.addWidget(sep)

        legal_row = VitreLayout.horizontal()
        lbl_author = VitreText(_("Geliştirici: Artan Linux Ekibi"), parent=self.card_about, variant="secondary", size="caption")
        legal_row.addWidget(lbl_author)
        legal_row.addStretch(1)

        lbl_license = VitreText("Lisans: GPL-3.0", parent=self.card_about, variant="secondary", size="caption")
        legal_row.addWidget(lbl_license)
        about_card_layout.addLayout(legal_row)

        self.scroll_layout.addWidget(self.card_about)
        self.scroll_layout.addStretch(1)

        self.scroll_area.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll_area, 1)

    def _on_theme_selection_changed(self, mode_key: str):
        self._settings.set("appearance.theme_override", mode_key)
        self.theme_override_changed.emit(mode_key)

    def _on_view_mode_changed(self, mode_key: str):
        self._settings.set("files.view_mode", mode_key)
        self.default_view_mode_changed.emit(mode_key)

    def _on_icon_size_changed(self, size_key: str):
        self._settings.set("files.icon_size", size_key)
        self.default_icon_size_changed.emit(size_key)

    def _on_show_hidden_toggled(self, checked: bool):
        self._settings.set("files.show_hidden", checked)
        self.show_hidden_changed.emit(checked)

    def get_theme_override(self) -> str:
        return self._settings.get("appearance.theme_override", "system")

    def apply_palette(self, palette: VitrePalette):
        """Re-colors typography and cards according to active VitrePalette."""
        self._palette = palette
        is_dark = palette.is_dark if hasattr(palette, "is_dark") else True

        text_primary = palette.text_primary if palette else ("#ffffff" if is_dark else "#0f172a")

        self.lbl_header_title.setStyleSheet(f"color: {text_primary};")
        self.setStyleSheet(f"""
            QWidget#filesSettingsView {{
                background: transparent;
            }}
            QWidget#settingsScrollContent {{
                background: transparent;
            }}
        """)


__all__ = ["FilesSettingsView"]
