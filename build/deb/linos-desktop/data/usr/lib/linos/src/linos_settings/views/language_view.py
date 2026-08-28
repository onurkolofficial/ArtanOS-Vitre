"""
LinOS Settings - Language & Keyboard View (Dil ve Giriş)
Provides dynamic language switching, regional standard previews, and interactive visual keyboard.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QLineEdit, QSlider, QGridLayout
)
from PySide6.QtCore import Qt, Signal
from src.linos_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.linos_settings.widgets.switches import ToggleSwitch
from src.linos_settings.widgets.visual_keyboard import VisualKeyboardWidget
from src.linos_shell.core.config import config
from src.linos_shell.i18n import _, set_language, get_current_language
from src.linos_shell.services.apps_manager import apps_manager
from src.linos_shell.qlinos.svgicons import SvgIconHelper


class LanguageView(QWidget):
    """
    Language, Regional formats, and Keyboard layout settings with live interactive keyboard diagram.
    """
    language_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active_kb_id = "tr-q"
        self.regional_format = "tr_TR"
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        curr_lang = get_current_language()

        # Flag and display names map
        lang_meta = {
            "tr": ("🇹🇷", "Türkçe (Türkiye)", "tr_TR.UTF-8"),
            "en": ("🇺🇸", "English (United States)", "en_US.UTF-8"),
            "de": ("🇩🇪", "Deutsch (Deutschland)", "de_DE.UTF-8"),
            "fr": ("🇫🇷", "Français (France)", "fr_FR.UTF-8"),
            "es": ("🇪🇸", "Español (España)", "es_ES.UTF-8"),
            "az": ("🇦🇿", "Azərbaycan dili (Azərbaycan)", "az_AZ.UTF-8"),
        }

        flag, lang_title, lang_loc = lang_meta.get(curr_lang, ("🌐", curr_lang.upper(), f"{curr_lang}.UTF-8"))

        # 1. Status Banner
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 rgba(59, 130, 246, 0.18), stop:1 rgba(16, 185, 129, 0.08));
                border: 1px solid rgba(59, 130, 246, 0.35);
                border-radius: 8px;
                padding: 12px 16px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(12, 12, 12, 12)
        b_layout.setSpacing(12)

        flag_lbl = QLabel(flag)
        flag_lbl.setStyleSheet("font-size: 28px;")
        b_layout.addWidget(flag_lbl)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        title_row = QHBoxLayout()
        title_lbl = QLabel(lang_title)
        title_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #ffffff;")
        badge = StatusBadge(_("Primary"), "success")
        title_row.addWidget(title_lbl)
        title_row.addWidget(badge)
        title_row.addStretch(1)
        info_layout.addLayout(title_row)

        kb_name = "Türkçe Q (Standart)" if self.active_kb_id == "tr-q" else ("Türkçe F (F Klavye)" if self.active_kb_id == "tr-f" else "English (US)")
        sub_lbl = QLabel(f"{_('Keyboard Layout')}: <b>{kb_name}</b> • {_('Regional Formats')}: <b>{lang_loc}</b>")
        sub_lbl.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        info_layout.addWidget(sub_lbl)
        b_layout.addLayout(info_layout, 1)

        btn_sync = QPushButton("✓ " + _("Apply"))
        btn_sync.setStyleSheet("background: #3b82f6; border: 1px solid #2563eb; color: #ffffff; padding: 5px 12px; border-radius: 4px; font-size: 11px; font-weight: 600;")
        btn_sync.setCursor(Qt.PointingHandCursor)
        btn_sync.clicked.connect(lambda: self._switch_language(curr_lang))
        b_layout.addWidget(btn_sync)
        layout.addWidget(banner)

        # 2. System Language Section
        sec_lang = QLabel(_("Primary Display Language"))
        sec_lang.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_lang)

        card_lang = SettingCard()
        combo_lang = QComboBox()
        combo_lang.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 4px 8px; color: #ffffff; font-size: 12px; min-width: 220px;")
        combo_lang.addItem("🇹🇷 Türkçe (Türkiye) (tr_TR.UTF-8)", "tr")
        combo_lang.addItem("🇺🇸 English (United States) (en_US.UTF-8)", "en")
        combo_lang.addItem("🇩🇪 Deutsch (Deutschland) (de_DE.UTF-8)", "de")
        combo_lang.addItem("🇫🇷 Français (France) (fr_FR.UTF-8)", "fr")
        combo_lang.addItem("🇪🇸 Español (España) (es_ES.UTF-8)", "es")
        combo_lang.addItem("🇦🇿 Azərbaycan dili (az_AZ.UTF-8)", "az")

        # Set combo to current language
        for i in range(combo_lang.count()):
            if combo_lang.itemData(i) == curr_lang:
                combo_lang.setCurrentIndex(i)
                break

        combo_lang.currentIndexChanged.connect(lambda idx: self._switch_language(combo_lang.currentData()))
        row_lang = SettingRow(_("Primary Display Language"), _("LinOS Settings"), combo_lang)
        card_lang.add_widget(row_lang)
        card_lang.add_separator()

        # Installed language packages list
        lbl_pkgs = QLabel(_("Regional Formats").upper())
        lbl_pkgs.setStyleSheet("font-size: 10.5px; font-weight: 700; color: #71717a; letter-spacing: 0.5px;")
        card_lang.add_widget(lbl_pkgs)

        langs = [
            ("🇹🇷", "Türkçe (Türkiye)", "tr", "tr_TR.UTF-8"),
            ("🇺🇸", "English (United States)", "en", "en_US.UTF-8"),
            ("🇩🇪", "Deutsch (Deutschland)", "de", "de_DE.UTF-8"),
            ("🇫🇷", "Français (France)", "fr", "fr_FR.UTF-8"),
            ("🇦🇿", "Azərbaycan dili", "az", "az_AZ.UTF-8"),
        ]
        for l_flag, l_name, l_code, l_info in langs:
            is_def = (curr_lang == l_code)
            l_frame = QFrame()
            bg_col = "rgba(59, 130, 246, 0.1)" if is_def else "rgba(255, 255, 255, 0.02)"
            brd_col = "rgba(59, 130, 246, 0.35)" if is_def else "rgba(255, 255, 255, 0.08)"
            l_frame.setStyleSheet(f"background: {bg_col}; border: 1px solid {brd_col}; border-radius: 6px; padding: 6px 10px;")
            lf_l = QHBoxLayout(l_frame)
            lf_l.setContentsMargins(6, 4, 6, 4)
            lf_l.addWidget(QLabel(l_flag))

            li = QVBoxLayout()
            li.setSpacing(1)
            t_row = QHBoxLayout()
            t_l = QLabel(l_name)
            t_l.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #ffffff;")
            t_row.addWidget(t_l)
            if is_def:
                t_row.addWidget(StatusBadge(_("Default"), "success"))
            t_row.addStretch(1)
            li.addLayout(t_row)

            s_l = QLabel(f"Locale: {l_info}")
            s_l.setStyleSheet("font-size: 11px; color: #94a3b8;")
            li.addWidget(s_l)
            lf_l.addLayout(li, 1)

            if not is_def:
                btn_def = QPushButton(_("Set as Default"))
                btn_def.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 3px 8px; border-radius: 4px; font-size: 11px;")
                btn_def.setCursor(Qt.PointingHandCursor)
                btn_def.clicked.connect(lambda checked=False, c=l_code: self._switch_language(c))
                lf_l.addWidget(btn_def)
            else:
                lbl_pr = QLabel("✓ " + _("Primary"))
                lbl_pr.setStyleSheet("font-size: 11px; color: #3b82f6; font-weight: 700; padding: 4px 8px;")
                lf_l.addWidget(lbl_pr)

            card_lang.add_widget(l_frame)

        layout.addWidget(card_lang)

        # 3. Regional Formats
        sec_reg = QLabel(_("Regional Formats"))
        sec_reg.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_reg)

        card_reg = SettingCard()
        combo_reg = QComboBox()
        combo_reg.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 4px 8px; color: #ffffff; font-size: 12px; min-width: 240px;")
        combo_reg.addItem("🇹🇷 Türkiye (tr_TR) - ₺ TRY, 24 Saat, GG.AA.YYYY", "tr_TR")
        combo_reg.addItem("🇺🇸 Amerika (en_US) - $ USD, 12 Saat, MM/DD/YYYY", "en_US")
        combo_reg.addItem("🇩🇪 Deutschland (de_DE) - € EUR, 24 Saat, TT.MM.JJJJ", "de_DE")
        combo_reg.addItem("🇬🇧 United Kingdom (en_GB) - £ GBP, 24 Saat, DD/MM/YYYY", "en_GB")
        combo_reg.currentIndexChanged.connect(lambda idx: (setattr(self, 'regional_format', combo_reg.currentData()), self._init_ui()))
        row_reg = SettingRow(_("Regional Formats"), _("Date & Time"), combo_reg)
        card_reg.add_widget(row_reg)
        card_reg.add_separator()

        # 4 Format Preview Boxes
        grid_fmt = QGridLayout()
        grid_fmt.setSpacing(8)

        is_us = (self.regional_format == "en_US")
        is_de = (self.regional_format == "de_DE")

        fmts = [
            ("DATE", "08/28/2026" if is_us else "28.08.2026", "Fri" if is_us else "Cuma"),
            ("TIME", "03:30:00 PM" if is_us else "15:30:00", "12-Hour" if is_us else "24-Hour"),
            ("NUMBERS", "1,234,567.89" if is_us else "1.234.567,89", "Separator"),
            ("CURRENCY", "$ 1,250.00" if is_us else ("1.250,00 €" if is_de else "1.250,00 ₺"), "USD ($)" if is_us else ("EUR (€)" if is_de else "TRY (₺)")),
        ]
        for col_idx, (f_title, f_val, f_sub) in enumerate(fmts):
            box = QFrame()
            box.setStyleSheet("background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 6px;")
            b_l = QVBoxLayout(box)
            b_l.setContentsMargins(6, 6, 6, 6)
            b_l.setSpacing(1)
            b_l.addWidget(QLabel(f_title), 0, Qt.AlignCenter)
            v_l = QLabel(f_val)
            v_l.setStyleSheet("font-size: 12px; font-weight: 700; color: #ffffff;")
            b_l.addWidget(v_l, 0, Qt.AlignCenter)
            s_l = QLabel(f_sub)
            s_l.setStyleSheet("font-size: 10px; color: #94a3b8;")
            b_l.addWidget(s_l, 0, Qt.AlignCenter)
            grid_fmt.addWidget(box, 0, col_idx)

        card_reg.add_widget(self._wrap_layout(grid_fmt))
        layout.addWidget(card_reg)

        # 4. Keyboard Layout & Interactive Diagram
        sec_kb = QLabel(_("Keyboard Layout"))
        sec_kb.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_kb)

        card_kb = SettingCard()
        combo_kb = QComboBox()
        combo_kb.setStyleSheet("background: rgba(0, 0, 0, 0.35); border: 1px solid rgba(255, 255, 255, 0.15); border-radius: 4px; padding: 4px 8px; color: #ffffff; font-size: 12px; min-width: 220px;")
        combo_kb.addItem("⌨️ Türkçe Q (Standart) (TR)", "tr-q")
        combo_kb.addItem("⌨️ Türkçe F (F Klavye) (TR-F)", "tr-f")
        combo_kb.addItem("⌨️ English (US) (EN)", "en-us")
        combo_kb.addItem("⌨️ Deutsch (QWERTZ) (DE)", "de-de")
        combo_kb.setCurrentIndex(0 if self.active_kb_id == "tr-q" else (1 if self.active_kb_id == "tr-f" else (2 if self.active_kb_id == "en-us" else 3)))
        combo_kb.currentIndexChanged.connect(lambda idx: (setattr(self, 'active_kb_id', combo_kb.currentData()), self.vkb.set_layout(self.active_kb_id)))
        row_kb = SettingRow(_("Keyboard Layout"), _("Language & Input"), combo_kb)
        card_kb.add_widget(row_kb)
        card_kb.add_separator()

        # Visual Keyboard Diagram
        lbl_vkb = QLabel(f"{_('Test')} ({'Türkçe Q' if self.active_kb_id == 'tr-q' else ('Türkçe F' if self.active_kb_id == 'tr-f' else 'English US')})")
        lbl_vkb.setStyleSheet("font-size: 11.5px; font-weight: 600; color: #60a5fa;")
        card_kb.add_widget(lbl_vkb)

        self.vkb = VisualKeyboardWidget(self.active_kb_id)
        card_kb.add_widget(self.vkb)

        # Live Test Input Box
        test_row = QHBoxLayout()
        self.input_test = QLineEdit()
        self.input_test.setPlaceholderText("⌨️ " + _("Test") + "...")
        self.input_test.setStyleSheet("""
            QLineEdit {
                background: rgba(15, 23, 42, 0.6);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 8px 12px;
                color: #ffffff;
                font-size: 12.5px;
            }
            QLineEdit:focus {
                border-color: #3b82f6;
            }
        """)
        self.input_test.textChanged.connect(self._on_test_input_changed)
        test_row.addWidget(self.input_test, 1)

        btn_clear = QPushButton(" " + _("Clear"))
        btn_clear.setIcon(SvgIconHelper.icon("trash", "#94a3b8", 14))
        btn_clear.setStyleSheet("background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.12); color: #ffffff; padding: 6px 14px; border-radius: 6px; font-size: 11.5px;")
        btn_clear.setCursor(Qt.PointingHandCursor)
        btn_clear.clicked.connect(lambda: (self.input_test.clear(), self.input_test.setFocus()))
        test_row.addWidget(btn_clear)
        card_kb.add_widget(self._wrap_layout(test_row))

        layout.addWidget(card_kb)
        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _switch_language(self, lang_code: str):
        set_language(lang_code)
        config.set("locale", lang_code)
        apps_manager.rescan()
        self._init_ui()
        self.language_changed.emit(lang_code)

    def _on_test_input_changed(self, text: str):
        if text:
            last_char = text[-1]
            self.vkb.highlight_char(last_char)
