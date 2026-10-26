# -*- coding: utf-8 -*-
"""
Vitre Terminal - Inline Settings View (TerminalSettingsView)
Provides an in-window, non-modal settings and 'About' experience:
- Appearance & Color Themes: Presets, Opacity slider, Acrylic blur, Cursor shape and blink
- Typography: Font family, Font size, Line height
- Shell & Environment: Shell command, Working directory mode, Scrollback buffer
- Interaction & Audio: Bell mode, Copy on select, Paste on right click
- Keyboard Shortcuts reference
- 'About' card: Vector icon, app name, version, description, developer, and license
- Responsive back navigation returning directly to terminal view
"""

import os
from typing import Optional, Dict, Any, List
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
    QGridLayout, QSizePolicy
)
from PySide6.QtGui import QFont, QKeySequence, QShortcut

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreSettingCard, VitreSettingRow, VitreButton, VitreSwitch,
    VitreSlider, VitreSegmentedControl, VitreDropDown, VitreInput, VitreBadge,
    VitreTheme, VitrePalette, SvgIconHelper, Colors, apply_vitre_scrollbar_style
)
from src.vitre_terminal.core.constants import (
    APP_ID, APP_VERSION, CursorShape, BellMode, WorkingDirMode, SHORTCUTS_MAP
)
from src.vitre_terminal.core.themes import BUILTIN_THEMES
from src.vitre_terminal.data.storage.terminal_storage import terminal_storage, TerminalStorage


class TerminalSettingsView(QWidget):
    """
    Inline settings and about screen for Vitre Terminal.
    Embedded directly within the VitreTerminalWindow content stack.
    """
    back_requested = Signal()

    def __init__(self, storage: Optional[TerminalStorage] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("terminalSettingsView")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.ArrowCursor)

        self._storage = storage or terminal_storage
        self._palette = VitreTheme.current()

        self._init_ui()
        self.apply_palette(self._palette)
        VitreTheme.subscribe(self._on_system_theme_update)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self._on_system_theme_update)
        super().closeEvent(event)

    def _on_system_theme_update(self, palette: VitrePalette):
        self.apply_palette(palette)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 12, 16, 16)
        root_layout.setSpacing(10)

        # ---------------------------------------------------------------------
        # 1. Top Navigation Bar (Back Button + Title + Reset Button)
        # ---------------------------------------------------------------------
        self.header_bar = QWidget(self)
        header_layout = QHBoxLayout(self.header_bar)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        self.btn_back = VitreButton(self.header_bar, variant="secondary", size="sm")
        self.btn_back.setText(_("Terminal'e Dön"))
        self.btn_back.set_icon_name("arrow_left", 14)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setToolTip(_("Terminal çalışma alanına dön (Esc)"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.btn_back)

        self.lbl_header_title = QLabel(_("Terminal Ayarları"), self.header_bar)
        self.lbl_header_title.setFont(QFont("Inter", 14, QFont.Weight.DemiBold))
        header_layout.addWidget(self.lbl_header_title)
        header_layout.addStretch(1)

        self.btn_reset = VitreButton(self.header_bar, variant="secondary", size="sm")
        self.btn_reset.setText(_("Varsayılana Sıfırla"))
        self.btn_reset.set_icon_name("refresh", 13)
        self.btn_reset.setCursor(Qt.PointingHandCursor)
        self.btn_reset.setToolTip(_("Tüm terminal ayarlarını fabrika varsayılanlarına döndür"))
        self.btn_reset.clicked.connect(self._on_reset_clicked)
        header_layout.addWidget(self.btn_reset)

        root_layout.addWidget(self.header_bar)

        # ---------------------------------------------------------------------
        # 2. Scroll Area for Settings Sections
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
        content_layout.setContentsMargins(0, 4, 0, 8)
        content_layout.setSpacing(14)

        # ---------------------------------------------------------------------
        # Card 1: Appearance & Color Themes
        # ---------------------------------------------------------------------
        self.card_theme = VitreSettingCard(
            title=_("Görünüm ve Renk Teması"),
            description=_("Terminal arka plan rengi, saydamlık ve imleç tercihlerini özelleştirin."),
            parent=self.scroll_content,
            radius=12.0
        )

        # Theme selector dropdown
        self.theme_dropdown = VitreDropDown(self.card_theme)
        self.theme_dropdown.setFixedWidth(200)
        for t_id, t_data in BUILTIN_THEMES.items():
            self.theme_dropdown.addItem(t_data.get("name", t_id), t_id)
        cur_theme = self._storage.theme_name
        idx = self.theme_dropdown.findData(cur_theme)
        if idx >= 0:
            self.theme_dropdown.setCurrentIndex(idx)
        self.theme_dropdown.currentIndexChanged.connect(self._on_theme_changed)

        self.card_theme.add_setting(
            title=_("Renk Paleti ve Tema"),
            description=_("Metin ve terminal arka planı için önceden tanımlı renk düzeni."),
            icon_name="palette",
            action_widget=self.theme_dropdown
        )

        # Opacity slider
        self.opacity_container = QWidget(self.card_theme)
        op_layout = QHBoxLayout(self.opacity_container)
        op_layout.setContentsMargins(0, 0, 0, 0)
        op_layout.setSpacing(8)

        self.opacity_slider = VitreSlider(Qt.Horizontal, parent=self.opacity_container)
        self.opacity_slider.setRange(20, 100)
        cur_opacity = int(self._storage.opacity * 100)
        self.opacity_slider.setValue(cur_opacity)
        self.opacity_slider.setFixedWidth(140)

        self.lbl_opacity_val = QLabel(f"%{cur_opacity}", self.opacity_container)
        self.lbl_opacity_val.setFont(QFont("JetBrains Mono", 10))
        self.lbl_opacity_val.setFixedWidth(40)
        self.lbl_opacity_val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)
        op_layout.addWidget(self.opacity_slider)
        op_layout.addWidget(self.lbl_opacity_val)

        self.card_theme.add_setting(
            title=_("Pencere Saydamlığı"),
            description=_("Buzlu cam yüzeyinin arkasındaki masaüstünün görünürlük derecesi."),
            icon_name="display",
            action_widget=self.opacity_container
        )

        # Cursor Shape
        cur_shape = self._storage.cursor_shape
        self.cursor_shape_control = VitreSegmentedControl(
            parent=self.card_theme,
            segments=[
                ("beam", _("Dikey Çizgi (I-Beam)")),
                ("block", _("Dolu Blok")),
                ("underline", _("Alt Çizgi")),
            ],
            default_key=cur_shape if cur_shape in ("beam", "block", "underline") else "beam",
            radius=8.0,
            font_size=10,
            item_padding=10,
            equal_widths=True,
        )
        self.cursor_shape_control.current_changed.connect(lambda s: self._storage.set("cursor_shape", s))
        self.card_theme.add_setting(
            title=_("İmleç Şekli"),
            description=_("Terminal giriş imlecinin görsel stili."),
            icon_name="edit",
            action_widget=self.cursor_shape_control
        )

        # Cursor Blink
        self.switch_cursor_blink = VitreSwitch(checked=self._storage.cursor_blink, parent=self.card_theme)
        self.switch_cursor_blink.toggled.connect(lambda b: self._storage.set("cursor_blink", b))
        self.card_theme.add_setting(
            title=_("İmleç Yanıp Sönme"),
            description=_("İmlecin odaklanıldığında periyodik olarak yanıp sönmesini sağla."),
            icon_name="zap",
            action_widget=self.switch_cursor_blink
        )

        content_layout.addWidget(self.card_theme)

        # ---------------------------------------------------------------------
        # Card 2: Typography & Text Layout
        # ---------------------------------------------------------------------
        self.card_typo = VitreSettingCard(
            title=_("Yazı Tipi ve Boyut"),
            description=_("Terminal karakterlerinin okunabilirliğini ve aralığını ayarlayın."),
            parent=self.scroll_content,
            radius=12.0
        )

        # Font Family
        self.font_dropdown = VitreDropDown(self.card_typo)
        self.font_dropdown.setFixedWidth(200)
        common_fonts = [
            ("JetBrains Mono", "JetBrains Mono, monospace"),
            ("Fira Code", "Fira Code, monospace"),
            ("DejaVu Sans Mono", "DejaVu Sans Mono, monospace"),
            ("Cascadia Code", "Cascadia Code, monospace"),
            ("Consolas", "Consolas, monospace"),
            ("Sistem Monospace", "monospace"),
        ]
        for f_label, f_family in common_fonts:
            self.font_dropdown.addItem(f_label, f_family)
        cur_font = self._storage.font_family
        matched_idx = 0
        for i in range(self.font_dropdown.count()):
            if self.font_dropdown.itemData(i) in cur_font or cur_font in self.font_dropdown.itemData(i):
                matched_idx = i
                break
        self.font_dropdown.setCurrentIndex(matched_idx)
        self.font_dropdown.currentIndexChanged.connect(self._on_font_family_changed)

        self.card_typo.add_setting(
            title=_("Yazı Tipi Ailesi"),
            description=_("Monospace terminal yazı tipi tercihi."),
            icon_name="font",
            action_widget=self.font_dropdown
        )

        # Font Size Segmented
        cur_size = str(self._storage.font_size)
        self.font_size_control = VitreSegmentedControl(
            parent=self.card_typo,
            segments=[
                ("10", "10 pt"),
                ("11", "11 pt"),
                ("12", "12 pt"),
                ("13", "13 pt"),
                ("14", "14 pt"),
                ("16", "16 pt"),
                ("18", "18 pt"),
            ],
            default_key=cur_size if cur_size in ("10", "11", "12", "13", "14", "16", "18") else "13",
            radius=8.0,
            font_size=10,
            item_padding=8,
            equal_widths=True,
        )
        self.font_size_control.current_changed.connect(self._on_font_size_changed)
        self.card_typo.add_setting(
            title=_("Yazı Boyutu"),
            description=_("Karakter punto büyüklüğü (Ctrl++ / Ctrl+- ile de değiştirilebilir)."),
            icon_name="sliders",
            action_widget=self.font_size_control
        )

        # Line Height Segmented
        cur_lh = str(self._storage.line_height)
        self.line_height_control = VitreSegmentedControl(
            parent=self.card_typo,
            segments=[
                ("1.0", "1.0×"),
                ("1.1", "1.1×"),
                ("1.2", "1.2×"),
                ("1.3", "1.3×"),
                ("1.5", "1.5×"),
            ],
            default_key=cur_lh if cur_lh in ("1.0", "1.1", "1.2", "1.3", "1.5") else "1.2",
            radius=8.0,
            font_size=10,
            item_padding=8,
            equal_widths=True,
        )
        self.line_height_control.current_changed.connect(lambda lh: self._storage.set("line_height", float(lh)))
        self.card_typo.add_setting(
            title=_("Satır Yüksekliği Çarpanı"),
            description=_("Satırlar arasındaki dikey boşluk oranı."),
            icon_name="layout",
            action_widget=self.line_height_control
        )

        content_layout.addWidget(self.card_typo)

        # ---------------------------------------------------------------------
        # Card 3: Shell & Environment
        # ---------------------------------------------------------------------
        self.card_shell = VitreSettingCard(
            title=_("Kabuk ve Başlangıç"),
            description=_("Başlatılan kabuk programı, varsayılan çalışma dizini ve tampon boyutu."),
            parent=self.scroll_content,
            radius=12.0
        )

        # Shell Path
        self.input_shell = VitreInput(parent=self.card_shell)
        self.input_shell.setPlaceholderText(_("Otomatik algıla (örn: /bin/bash veya powershell.exe)"))
        self.input_shell.setText(self._storage.shell)
        self.input_shell.setFixedWidth(240)
        self.input_shell.textChanged.connect(lambda txt: self._storage.set("shell", txt.strip()))
        self.card_shell.add_setting(
            title=_("Özel Kabuk Yolu (Shell)"),
            description=_("Boş bırakılırsa sistem varsayılan kabuğu kullanılır."),
            icon_name="terminal",
            action_widget=self.input_shell
        )

        # Working Directory Mode
        cur_dir_mode = self._storage.working_dir_mode
        self.dir_mode_control = VitreSegmentedControl(
            parent=self.card_shell,
            segments=[
                ("home", _("Kullanıcı Ev Dizini")),
                ("last", _("Son Sekmenin Dizini")),
                ("custom", _("Özel Dizin")),
            ],
            default_key=cur_dir_mode if cur_dir_mode in ("home", "last", "custom") else "home",
            radius=8.0,
            font_size=10,
            item_padding=10,
            equal_widths=True,
        )
        self.dir_mode_control.current_changed.connect(self._on_working_dir_mode_changed)
        self.card_shell.add_setting(
            title=_("Yeni Sekme Başlangıç Dizini"),
            description=_("Yeni sekme açıldığında başlangıç konumu."),
            icon_name="folder",
            action_widget=self.dir_mode_control
        )

        # Custom Working Dir Input (visible when custom mode selected)
        self.input_custom_dir = VitreInput(parent=self.card_shell)
        self.input_custom_dir.setPlaceholderText(_("Örn: /home/kullanici/projeler veya C:\\Users"))
        self.input_custom_dir.setText(self._storage.custom_working_dir)
        self.input_custom_dir.setFixedWidth(240)
        self.input_custom_dir.textChanged.connect(lambda txt: self._storage.set("custom_working_dir", txt.strip()))
        self.row_custom_dir = self.card_shell.add_setting(
            title=_("Özel Dizin Yolu"),
            description=_("Yeni sekmelerin başlayacağı mutlak dizin konumu."),
            icon_name="folder",
            action_widget=self.input_custom_dir
        )
        self.row_custom_dir.setVisible(cur_dir_mode == "custom")

        # Scrollback Lines DropDown
        self.scrollback_dropdown = VitreDropDown(self.card_shell)
        self.scrollback_dropdown.setFixedWidth(160)
        for num in (1000, 5000, 10000, 50000):
            self.scrollback_dropdown.addItem(f"{num:,} {_('satır')}", num)
        cur_sb = self._storage.scrollback_lines
        sb_idx = self.scrollback_dropdown.findData(cur_sb)
        if sb_idx >= 0:
            self.scrollback_dropdown.setCurrentIndex(sb_idx)
        self.scrollback_dropdown.currentIndexChanged.connect(
            lambda: self._storage.set("scrollback_lines", int(self.scrollback_dropdown.currentData() or 10000))
        )
        self.card_shell.add_setting(
            title=_("Geriye Kaydırma Belleği (Scrollback)"),
            description=_("Terminalde saklanacak maksimum geçmiş satır sayısı."),
            icon_name="list",
            action_widget=self.scrollback_dropdown
        )

        content_layout.addWidget(self.card_shell)

        # ---------------------------------------------------------------------
        # Card 4: Interaction & Audio
        # ---------------------------------------------------------------------
        self.card_interact = VitreSettingCard(
            title=_("Etkileşim ve Ses"),
            description=_("Zil sesi, fare kopyalama/yapıştırma ve sekme sonlanma davranışları."),
            parent=self.scroll_content,
            radius=12.0
        )

        # Bell Mode
        cur_bell = self._storage.bell_mode
        self.bell_mode_control = VitreSegmentedControl(
            parent=self.card_interact,
            segments=[
                ("visual", _("Görsel Flaş")),
                ("sound", _("Sistem Bip Sesi")),
                ("none", _("Kapalı")),
            ],
            default_key=cur_bell if cur_bell in ("visual", "sound", "none") else "visual",
            radius=8.0,
            font_size=10,
            item_padding=10,
            equal_widths=True,
        )
        self.bell_mode_control.current_changed.connect(lambda bm: self._storage.set("bell_mode", bm))
        self.card_interact.add_setting(
            title=_("Zil Bildirim Modu (Bell)"),
            description=_("Terminal zil uyarısı (\\a) aldığında verilecek tepki."),
            icon_name="bell",
            action_widget=self.bell_mode_control
        )

        # Copy on select
        self.switch_copy_on_select = VitreSwitch(checked=self._storage.copy_on_select, parent=self.card_interact)
        self.switch_copy_on_select.toggled.connect(lambda b: self._storage.set("copy_on_select", b))
        self.card_interact.add_setting(
            title=_("Metin Seçildiğinde Kopyala"),
            description=_("Fare ile metin seçimi tamamlandığında doğrudan panoya aktar."),
            icon_name="copy",
            action_widget=self.switch_copy_on_select
        )

        # Paste on right click
        self.switch_paste_right_click = VitreSwitch(checked=self._storage.paste_on_right_click, parent=self.card_interact)
        self.switch_paste_right_click.toggled.connect(lambda b: self._storage.set("paste_on_right_click", b))
        self.card_interact.add_setting(
            title=_("Sağ Tıkla Panoyu Yapıştır"),
            description=_("Terminal alanına sağ tıklandığında menü yerine panodaki metni yapıştır."),
            icon_name="paste",
            action_widget=self.switch_paste_right_click
        )

        # Close tab on process exit
        self.switch_close_on_exit = VitreSwitch(checked=self._storage.close_tab_on_exit, parent=self.card_interact)
        self.switch_close_on_exit.toggled.connect(lambda b: self._storage.set("close_tab_on_exit", b))
        self.card_interact.add_setting(
            title=_("Kabuk Çıkışında Sekmeyi Kapat"),
            description=_("Kabuk oturumu sonlandığında (exit / Ctrl+D) sekmeyi otomatik kapat."),
            icon_name="window_close",
            action_widget=self.switch_close_on_exit
        )

        content_layout.addWidget(self.card_interact)

        # ---------------------------------------------------------------------
        # Card 5: Keyboard Shortcuts Guide
        # ---------------------------------------------------------------------
        self.card_shortcuts = VitreSettingCard(
            title=_("Klavye Kısayolları"),
            description=_("Hızlı terminal yönetimi için önceden tanımlanmış tuş kombinasyonları."),
            parent=self.scroll_content,
            radius=12.0
        )

        for desc, keys in SHORTCUTS_MAP[:10]:
            badge = VitreBadge(keys, variant="neutral", size="sm", parent=self.card_shortcuts)
            self.card_shortcuts.add_setting(
                title=desc,
                action_widget=badge
            )

        content_layout.addWidget(self.card_shortcuts)

        # ---------------------------------------------------------------------
        # Card 6: About Application ("Hakkında")
        # ---------------------------------------------------------------------
        self.card_about = VitreCard(self.scroll_content, radius=12.0)
        about_card_lay = VitreCard.card_layout(self.card_about, margin=16, spacing=10)

        app_header_row = QHBoxLayout()
        app_header_row.setSpacing(14)

        self.lbl_app_icon = QLabel(self.card_about)
        self.lbl_app_icon.setFixedSize(48, 48)
        self.lbl_app_icon.setAlignment(Qt.AlignCenter)
        app_header_row.addWidget(self.lbl_app_icon)

        app_title_col = QVBoxLayout()
        app_title_col.setSpacing(2)
        self.lbl_app_name = QLabel(_("Terminal"), self.card_about)
        self.lbl_app_name.setFont(QFont("Inter", 14, QFont.Weight.Bold))
        app_title_col.addWidget(self.lbl_app_name)

        self.lbl_app_version = QLabel(f"v{APP_VERSION} · Vitre Native Terminal", self.card_about)
        self.lbl_app_version.setFont(QFont("Inter", 9))
        app_title_col.addWidget(self.lbl_app_version)
        app_header_row.addLayout(app_title_col)
        app_header_row.addStretch(1)

        about_card_lay.addLayout(app_header_row)

        self.lbl_about_desc = QLabel(
            _("Artan Linux Vitre için donanım ivmeli, VT100/ANSI tam uyumlu, çoklu sekme "
              "ve zengin tema desteğine sahip modern akrilik komut satırı terminali."),
            self.card_about
        )
        self.lbl_about_desc.setWordWrap(True)
        about_card_lay.addWidget(self.lbl_about_desc)

        self.lbl_about_dev = QLabel("Geliştirici: ArtanOS Team", self.card_about)
        about_card_lay.addWidget(self.lbl_about_dev)

        self.lbl_about_license = QLabel("Lisans: GNU General Public License v3.0 (GPL-3.0)", self.card_about)
        about_card_lay.addWidget(self.lbl_about_license)

        content_layout.addWidget(self.card_about)
        content_layout.addStretch(1)

        self.scroll_area.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll_area, 1)

    # -------------------------------------------------------------------------
    # Event Handlers & Sync
    # -------------------------------------------------------------------------
    def _on_theme_changed(self):
        theme_id = str(self.theme_dropdown.currentData() or "vitre-dark")
        self._storage.set("theme", theme_id)

    def _on_opacity_changed(self, val: int):
        self.lbl_opacity_val.setText(f"%{val}")
        self._storage.set("opacity", round(val / 100.0, 2))

    def _on_font_family_changed(self):
        fam = str(self.font_dropdown.currentData() or "JetBrains Mono, monospace")
        self._storage.set("font_family", fam)

    def _on_font_size_changed(self, sz_str: str):
        try:
            sz = int(sz_str)
            self._storage.set("font_size", sz)
        except ValueError:
            pass

    def _on_working_dir_mode_changed(self, mode: str):
        self._storage.set("working_dir_mode", mode)
        self.row_custom_dir.setVisible(mode == "custom")

    def _on_reset_clicked(self):
        """Resets all settings to default values and refreshes controls."""
        self._storage.reset_to_defaults()
        self.sync_from_storage()

    def sync_from_storage(self):
        """Refreshes all controls to reflect current storage state."""
        # Theme
        cur_t = self._storage.theme_name
        idx = self.theme_dropdown.findData(cur_t)
        if idx >= 0:
            self.theme_dropdown.setCurrentIndex(idx)

        # Opacity
        cur_op = int(self._storage.opacity * 100)
        self.opacity_slider.setValue(cur_op)
        self.lbl_opacity_val.setText(f"%{cur_op}")

        # Cursor
        self.cursor_shape_control.set_current_key(self._storage.cursor_shape)
        self.switch_cursor_blink.setChecked(self._storage.cursor_blink)

        # Font
        cur_font = self._storage.font_family
        for i in range(self.font_dropdown.count()):
            if self.font_dropdown.itemData(i) in cur_font or cur_font in self.font_dropdown.itemData(i):
                self.font_dropdown.setCurrentIndex(i)
                break
        self.font_size_control.set_current_key(str(self._storage.font_size))
        self.line_height_control.set_current_key(str(self._storage.line_height))

        # Shell
        self.input_shell.setText(self._storage.shell)
        cur_dir_mode = self._storage.working_dir_mode
        self.dir_mode_control.set_current_key(cur_dir_mode)
        self.input_custom_dir.setText(self._storage.custom_working_dir)
        self.row_custom_dir.setVisible(cur_dir_mode == "custom")

        # Scrollback
        sb_idx = self.scrollback_dropdown.findData(self._storage.scrollback_lines)
        if sb_idx >= 0:
            self.scrollback_dropdown.setCurrentIndex(sb_idx)

        # Interactions
        self.bell_mode_control.set_current_key(self._storage.bell_mode)
        self.switch_copy_on_select.setChecked(self._storage.copy_on_select)
        self.switch_paste_right_click.setChecked(self._storage.paste_on_right_click)
        self.switch_close_on_exit.setChecked(self._storage.close_tab_on_exit)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.back_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)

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
        self.lbl_opacity_val.setStyleSheet(f"color: {text_pri}; background: transparent;")

        # About labels
        self.lbl_app_name.setStyleSheet(f"color: {text_pri}; background: transparent;")
        for lbl in (self.lbl_app_version, self.lbl_about_desc, self.lbl_about_dev, self.lbl_about_license):
            lbl.setStyleSheet(f"color: {text_sec}; background: transparent; font-size: 11px;")

        # App Icon Pixmap
        icon_col = accent if is_dark else Colors.darken(accent, 0.15)
        self.lbl_app_icon.setPixmap(SvgIconHelper.pixmap("terminal", icon_col, 40))

        # Refresh scrollbar & cards
        apply_vitre_scrollbar_style(self.scroll_area, palette=palette)
        self.btn_back.apply_palette(palette)
        self.btn_reset.apply_palette(palette)
        self.card_theme.apply_palette(palette)
        self.card_typo.apply_palette(palette)
        self.card_shell.apply_palette(palette)
        self.card_interact.apply_palette(palette)
        self.card_shortcuts.apply_palette(palette)
        self.card_about.apply_palette(palette)
        self.cursor_shape_control.apply_palette(palette)
        self.font_size_control.apply_palette(palette)
        self.line_height_control.apply_palette(palette)
        self.dir_mode_control.apply_palette(palette)
        self.bell_mode_control.apply_palette(palette)


__all__ = ["TerminalSettingsView"]
