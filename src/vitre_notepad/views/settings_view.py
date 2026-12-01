# -*- coding: utf-8 -*-
"""
Vitre Notepad - Inline Settings View (NotepadSettingsView)
Provides an in-window, non-modal settings and 'About' experience:
- Independent application theme preference: System / Dark / Light
- Editor options: Default Word Wrap, Default Font Size
- 'About' card: Vector icon, app name, version, description, developer, and license
- Responsive back navigation returning directly to document view
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QScrollArea, QFrame
)
from src.vitre_ui import (
    VitreLayout, VitreLabel, VitreText
)
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreSegmentedControl, VitreTheme, VitrePalette,
    SvgIconHelper, Colors, AppSettings, VitreApplication, apply_vitre_scrollbar_style
)


class NotepadSettingsView(QWidget):
    """
    Inline settings and about screen for Vitre Notepad.
    Embedded directly within the Notepad window scaffold.
    """

    back_requested = Signal()
    theme_override_changed = Signal(str)  # "system", "dark", "light"
    word_wrap_changed = Signal(bool)
    font_size_changed = Signal(int)

    APP_ID = "vitre-notepad"
    APP_VERSION = "1.0.0.202612"

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("notepadSettingsView")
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
            "editor.word_wrap": True,
            "editor.font_size": 12,
            "editor.font_family": "Monospace",
        }, parent=self)

    def _on_system_theme_update(self, palette: VitrePalette):
        pref = self._settings.get("appearance.theme_override", "system")
        if pref == "system":
            self.apply_palette(palette)

    def _init_ui(self):
        root_layout = VitreLayout.vertical(parent=self, spacing=10, margins=(16, 12, 16, 16))

        # ---------------------------------------------------------------------
        # 1. Top Navigation Bar (Back Button + Title)
        # ---------------------------------------------------------------------
        self.header_bar = QWidget(self)
        header_layout = VitreLayout.horizontal(parent=self.header_bar, spacing=12, margins=0)

        self.btn_back = VitreButton(self.header_bar, variant="secondary", size="sm")
        self.btn_back.setText(_("Belgeye Dön"))
        self.btn_back.set_icon_name("arrow_left", 14)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setToolTip(_("Belge düzenleyiciye dön (Esc)"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.btn_back)

        self.lbl_header_title = VitreText(_("Not Defteri Ayarları"), size=14, weight="semibold", parent=self.header_bar)
        self.lbl_header_title.setFont(QFont("Inter", 14, QFont.Weight.DemiBold))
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
        content_layout = VitreLayout.vertical(parent=self.scroll_content, spacing=12, margins=(0, 4, 0, 8))

        # ---------------------------------------------------------------------
        # Card 1: Appearance & Theme
        # ---------------------------------------------------------------------
        self.card_theme = VitreCard(self.scroll_content, radius=12.0)
        theme_card_lay = VitreCard.card_layout(self.card_theme, margin=14, spacing=10)

        self.lbl_theme_title = VitreText(_("Görünüm ve Tema"), size=11, weight="bold", parent=self.card_theme)
        self.lbl_theme_title.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        theme_card_lay.addWidget(self.lbl_theme_title)

        self.lbl_theme_desc = VitreLabel(
            _("Uygulama temasını sistem ayarlarından bağımsız olarak belirleyin."),
            parent=self.card_theme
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
            item_padding=12,
            min_item_width=0,
            equal_widths=True,
        )
        self.theme_switcher.current_changed.connect(self._on_theme_selection_changed)
        theme_card_lay.addWidget(self.theme_switcher)

        content_layout.addWidget(self.card_theme)

        # ---------------------------------------------------------------------
        # Card 2: Editor Preferences
        # ---------------------------------------------------------------------
        self.card_editor = VitreCard(self.scroll_content, radius=12.0)
        editor_card_lay = VitreCard.card_layout(self.card_editor, margin=14, spacing=10)

        self.lbl_editor_title = VitreText(_("Düzenleyici Tercihleri"), size=11, weight="bold", parent=self.card_editor)
        self.lbl_editor_title.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        editor_card_lay.addWidget(self.lbl_editor_title)

        # Word wrap row
        self.lbl_wrap_sub = VitreLabel(_("Varsayılan Sözcük Kaydırma (Word Wrap):"), parent=self.card_editor)
        editor_card_lay.addWidget(self.lbl_wrap_sub)

        cur_wrap = "on" if self._settings.get("editor.word_wrap", True) else "off"
        self.wrap_switcher = VitreSegmentedControl(
            parent=self.card_editor,
            segments=[
                ("on", _("Açık (Sözcükleri Kaydır)")),
                ("off", _("Kapalı (Yatay Kaydırma)")),
            ],
            default_key=cur_wrap,
            radius=8.0,
            font_size=10,
            item_padding=12,
            min_item_width=0,
            equal_widths=True,
        )
        self.wrap_switcher.current_changed.connect(self._on_wrap_pref_changed)
        editor_card_lay.addWidget(self.wrap_switcher)

        # Font size row
        self.lbl_size_sub = VitreLabel(_("Varsayılan Yazı Boyutu:"), parent=self.card_editor)
        editor_card_lay.addWidget(self.lbl_size_sub)

        cur_size = str(self._settings.get("editor.font_size", 12))
        self.size_switcher = VitreSegmentedControl(
            parent=self.card_editor,
            segments=[
                ("10", "10 pt"),
                ("11", "11 pt"),
                ("12", "12 pt"),
                ("14", "14 pt"),
                ("16", "16 pt"),
            ],
            default_key=cur_size if cur_size in ("10", "11", "12", "14", "16") else "12",
            radius=8.0,
            font_size=10,
            item_padding=8,
            min_item_width=0,
            equal_widths=True,
        )
        self.size_switcher.current_changed.connect(self._on_size_pref_changed)
        editor_card_lay.addWidget(self.size_switcher)

        content_layout.addWidget(self.card_editor)

        # ---------------------------------------------------------------------
        # Card 3: About Application ("Hakkında")
        # ---------------------------------------------------------------------
        self.card_about = VitreCard(self.scroll_content, radius=12.0)
        about_card_lay = VitreCard.card_layout(self.card_about, margin=16, spacing=10)

        # Header with App Icon and Title
        app_header_row = VitreLayout.horizontal(spacing=14, margins=0)

        self.lbl_app_icon = VitreLabel(parent=self.card_about)
        self.lbl_app_icon.setFixedSize(48, 48)
        self.lbl_app_icon.setAlignment(Qt.AlignCenter)
        app_header_row.addWidget(self.lbl_app_icon)

        app_title_col = VitreLayout.vertical(spacing=2, margins=0)
        self.lbl_app_name = VitreText(_("Not Defteri"), size=14, weight="bold", parent=self.card_about)
        app_title_col.addWidget(self.lbl_app_name)

        self.lbl_app_version = VitreText(f"v{self.APP_VERSION} · Vitre Edition", size=9, color="#94a3b8", parent=self.card_about)
        app_title_col.addWidget(self.lbl_app_version)
        app_header_row.addLayout(app_title_col)
        app_header_row.addStretch(1)

        about_card_lay.addLayout(app_header_row)

        self.lbl_about_desc = VitreLabel(
            _("ArtanOS Vitre için zengin metin düzenleme, Markdown canlı önizleme, "
              "çoklu sekme yönetimi ve PDF/HTML dışa aktarma yeteneklerine sahip yerel not defteri."),
            parent=self.card_about
        )
        self.lbl_about_desc.setWordWrap(True)
        about_card_lay.addWidget(self.lbl_about_desc)

        # Meta rows
        self.lbl_about_dev = VitreLabel("Geliştirici: ArtanOS Team", parent=self.card_about)
        about_card_lay.addWidget(self.lbl_about_dev)

        self.lbl_about_license = VitreLabel("Lisans: GNU General Public License v3.0 (GPL-3.0)", parent=self.card_about)
        about_card_lay.addWidget(self.lbl_about_license)

        content_layout.addWidget(self.card_about)
        content_layout.addStretch(1)

        self.scroll_area.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll_area, 1)

    def _on_theme_selection_changed(self, mode_key: str):
        self._settings.set("appearance.theme_override", mode_key)
        self.theme_override_changed.emit(mode_key)

    def _on_wrap_pref_changed(self, val: str):
        enabled = (val == "on")
        self._settings.set("editor.word_wrap", enabled)
        self.word_wrap_changed.emit(enabled)

    def _on_size_pref_changed(self, val: str):
        try:
            sz = int(val)
            self._settings.set("editor.font_size", sz)
            self.font_size_changed.emit(sz)
        except ValueError:
            pass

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
        for lbl in (self.lbl_theme_title, self.lbl_editor_title, self.lbl_app_name):
            lbl.setStyleSheet(f"color: {text_pri}; background: transparent;")

        for lbl in (
            self.lbl_theme_desc, self.lbl_wrap_sub, self.lbl_size_sub,
            self.lbl_app_version, self.lbl_about_desc, self.lbl_about_dev, self.lbl_about_license
        ):
            lbl.setStyleSheet(f"color: {text_sec}; background: transparent; font-size: 11px;")

        # App Icon Pixmap
        icon_col = accent if is_dark else Colors.darken(accent, 0.15)
        self.lbl_app_icon.setPixmap(SvgIconHelper.pixmap("notepad", icon_col, 40))

        # Refresh scrollbar & cards
        apply_vitre_scrollbar_style(self.scroll_area, palette=palette)
        self.card_theme.apply_palette(palette)
        self.card_editor.apply_palette(palette)
        self.card_about.apply_palette(palette)
        self.btn_back.apply_palette(palette)
        self.theme_switcher.apply_palette(palette)
        self.wrap_switcher.apply_palette(palette)
        self.size_switcher.apply_palette(palette)


__all__ = ["NotepadSettingsView"]
