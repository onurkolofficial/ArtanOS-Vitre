"""
Vitre Settings - Language & Keyboard View (Dil ve Giriş)
Provides dynamic language switching, regional standard previews, and interactive visual keyboard.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QLineEdit, QSlider, QGridLayout
)
from PySide6.QtCore import Qt, Signal, QSize
from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets.visual_keyboard import VisualKeyboardWidget
from src.vitre_settings.widgets.dropdown import QVitreDropDown
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.i18n import _, set_language, get_current_language
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


class LanguageView(QWidget):
    """
    Language, Regional formats, and Keyboard layout settings with live interactive keyboard diagram.
    """
    language_changed = Signal(str)

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.active_kb_id = "tr-q"
        self.regional_format = "tr_TR"
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]
        curr_lang = get_current_language()

        # Flag and display names map
        lang_meta = {
            "tr": ("Türkçe (Türkiye)", "tr_TR.UTF-8"),
            "en": ("English (United States)", "en_US.UTF-8"),
            "de": ("Deutsch (Deutschland)", "de_DE.UTF-8"),
            "fr": ("Français (France)", "fr_FR.UTF-8"),
            "es": ("Español (España)", "es_ES.UTF-8"),
            "az": ("Azərbaycan dili (Azərbaycan)", "az_AZ.UTF-8"),
        }

        lang_title, lang_loc = lang_meta.get(curr_lang, (curr_lang.upper(), f"{curr_lang}.UTF-8"))

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("langBanner")
        self.banner.setStyleSheet(f"""
            QFrame#langBanner {{
                background: {tokens['banner_bg']};
                border: 1px solid {tokens['banner_border']};
                border-radius: 12px;
            }}
        """)
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setStyleSheet(f"""
            QLabel {{
                background: {tokens['banner_icon_bg']};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("language", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Language & Input"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Sistem dili, bölgesel biçimler ve klavye giriş düzenlerini yapılandırın"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        card_lang = SettingCard(theme=self.theme)
        combo_lang = QVitreDropDown(theme=self.theme)
        combo_lang.addItem("Türkçe (Türkiye) (tr_TR.UTF-8)", "tr")
        combo_lang.addItem("English (United States) (en_US.UTF-8)", "en")
        combo_lang.addItem("Deutsch (Deutschland) (de_DE.UTF-8)", "de")
        combo_lang.addItem("Français (France) (fr_FR.UTF-8)", "fr")
        combo_lang.addItem("Español (España) (es_ES.UTF-8)", "es")
        combo_lang.addItem("Azərbaycan dili (az_AZ.UTF-8)", "az")

        # Set combo to current language
        for i in range(combo_lang.count()):
            if combo_lang.itemData(i) == curr_lang:
                combo_lang.setCurrentIndex(i)
                break

        combo_lang.currentIndexChanged.connect(lambda idx: self._switch_language(combo_lang.currentData()))
        row_lang = SettingRow(_("Primary Display Language"), _("Vitre Settings"), combo_lang, theme=self.theme)
        card_lang.add_widget(row_lang)
        card_lang.add_separator()

        # Installed language packages list
        lbl_pkgs = QLabel(_("Regional Formats").upper())
        lbl_pkgs.setStyleSheet(f"font-size: 11.5px; font-weight: 700; color: {tokens['text_muted']}; letter-spacing: 0.5px; background: transparent; border: none;")
        card_lang.add_widget(lbl_pkgs)

        langs = [
            ("Türkçe (Türkiye)", "tr", "tr_TR.UTF-8"),
            ("English (United States)", "en", "en_US.UTF-8"),
            ("Deutsch (Deutschland)", "de", "de_DE.UTF-8"),
            ("Français (France)", "fr", "fr_FR.UTF-8"),
            ("Azərbaycan dili", "az", "az_AZ.UTF-8"),
        ]
        for l_name, l_code, l_info in langs:
            is_def = (curr_lang == l_code)
            l_frame = QFrame()
            l_frame.setObjectName("langRow")
            bg_col = tokens['highlight_bg'] if is_def else tokens['row_bg']
            brd_col = tokens['highlight_border'] if is_def else tokens['row_border']
            l_frame.setStyleSheet(f"""
                QFrame#langRow {{
                    background: {bg_col};
                    border: 1px solid {brd_col};
                    border-radius: 8px;
                    padding: 8px 12px;
                }}
                QFrame#langRow > QLabel {{
                    background: transparent;
                    border: none;
                }}
            """)
            lf_l = QHBoxLayout(l_frame)
            lf_l.setContentsMargins(10, 6, 10, 6)

            txt_col = QVBoxLayout()
            txt_col.setSpacing(2)
            lbl_n = QLabel(l_name)
            lbl_n.setStyleSheet(f"font-size: 13px; font-weight: {'700' if is_def else '500'}; color: {tokens['text_main']}; background: transparent; border: none;")
            lbl_i = QLabel(l_info)
            lbl_i.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            txt_col.addWidget(lbl_n)
            txt_col.addWidget(lbl_i)
            lf_l.addLayout(txt_col, 1)

            if not is_def:
                btn_def = QPushButton(_("Switch"))
                btn_def.setStyleSheet(f"""
                    QPushButton {{
                        background: {tokens['btn_bg']};
                        border: 1px solid {tokens['btn_border']};
                        color: {tokens['btn_text']};
                        padding: 5px 12px;
                        border-radius: 6px;
                        font-size: 12px;
                        min-height: 20px;
                    }}
                    QPushButton:hover {{
                        background: {tokens['btn_hover_bg']};
                        border-color: {tokens['btn_hover_border']};
                        color: {tokens['btn_hover_text']};
                    }}
                """)
                btn_def.setCursor(Qt.PointingHandCursor)
                btn_def.setIcon(SvgIconHelper.fixed_icon("check", tokens['btn_text'], 13))
                btn_def.setIconSize(QSize(13, 13))
                btn_def.clicked.connect(lambda checked=False, c=l_code: self._switch_language(c))
                lf_l.addWidget(btn_def)
            else:
                lbl_pr = QLabel(_("Primary"))
                lbl_pr.setStyleSheet(f"font-size: 12px; color: {tokens['accent']}; font-weight: 700; padding: 4px 10px; background: transparent; border: none;")
                lf_l.addWidget(lbl_pr)

            card_lang.add_widget(l_frame)

        layout.addWidget(card_lang)

        # 3. Regional Formats
        self.sec_reg = QLabel(_("Regional Formats"))
        self.sec_reg.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_reg)

        card_reg = SettingCard(theme=self.theme)
        combo_reg = QVitreDropDown(theme=self.theme)
        combo_reg.addItem("Türkiye (tr_TR) - TRY, 24 Saat, GG.AA.YYYY", "tr_TR")
        combo_reg.addItem("United States (en_US) - USD, 12 Saat, MM/DD/YYYY", "en_US")
        combo_reg.addItem("Deutschland (de_DE) - EUR, 24 Saat, TT.MM.JJJJ", "de_DE")
        combo_reg.addItem("United Kingdom (en_GB) - GBP, 24 Saat, DD/MM/YYYY", "en_GB")
        combo_reg.currentIndexChanged.connect(lambda idx: (setattr(self, 'regional_format', combo_reg.currentData()), self._init_ui()))
        row_reg = SettingRow(_("Regional Formats"), _("Date & Time"), combo_reg, theme=self.theme)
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
            box.setObjectName("fmtBox")
            box.setStyleSheet(f"""
                QFrame#fmtBox {{
                    background: {tokens['row_bg']};
                    border: 1px solid {tokens['row_border']};
                    border-radius: 8px;
                    padding: 6px;
                }}
                QFrame#fmtBox > QLabel {{
                    background: transparent;
                    border: none;
                }}
            """)
            b_l = QVBoxLayout(box)
            b_l.setContentsMargins(6, 6, 6, 6)
            b_l.setSpacing(1)
            t_l = QLabel(f_title)
            t_l.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            b_l.addWidget(t_l, 0, Qt.AlignCenter)
            v_l = QLabel(f_val)
            v_l.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
            b_l.addWidget(v_l, 0, Qt.AlignCenter)
            s_l = QLabel(f_sub)
            s_l.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
            b_l.addWidget(s_l, 0, Qt.AlignCenter)
            grid_fmt.addWidget(box, 0, col_idx)

        card_reg.add_widget(self._wrap_layout(grid_fmt))
        layout.addWidget(card_reg)

        # 4. Keyboard Layout & Interactive Diagram
        self.sec_kb = QLabel(_("Keyboard Layout"))
        self.sec_kb.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_kb)

        card_kb = SettingCard(theme=self.theme)
        combo_kb = QVitreDropDown(theme=self.theme)
        combo_kb.addItem("Türkçe Q (Standart) (TR)", "tr-q")
        combo_kb.addItem("Türkçe F (F Klavye) (TR-F)", "tr-f")
        combo_kb.addItem("English (US) (EN)", "en-us")
        combo_kb.addItem("Deutsch (QWERTZ) (DE)", "de-de")
        combo_kb.setCurrentIndex(0 if self.active_kb_id == "tr-q" else (1 if self.active_kb_id == "tr-f" else (2 if self.active_kb_id == "en-us" else 3)))
        combo_kb.currentIndexChanged.connect(lambda idx: (setattr(self, 'active_kb_id', combo_kb.currentData()), self.vkb.set_layout(self.active_kb_id)))
        row_kb = SettingRow(_("Keyboard Layout"), _("Language & Input"), combo_kb, theme=self.theme)
        card_kb.add_widget(row_kb)
        card_kb.add_separator()

        # Visual Keyboard Diagram
        lbl_vkb = QLabel(f"{_('Test')} ({'Türkçe Q' if self.active_kb_id == 'tr-q' else ('Türkçe F' if self.active_kb_id == 'tr-f' else 'English US')})")
        lbl_vkb.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {tokens['accent']}; background: transparent; border: none;")
        card_kb.add_widget(lbl_vkb)

        self.vkb = VisualKeyboardWidget(self.active_kb_id, theme=self.theme)
        card_kb.add_widget(self.vkb)

        # Live Test Input Box
        test_row = QHBoxLayout()
        self.input_test = QLineEdit()
        self.input_test.setPlaceholderText(_("Test") + "...")
        self.input_test.setStyleSheet(f"""
            QLineEdit {{
                background: {tokens['input_bg']};
                border: 1px solid {tokens['input_border']};
                border-radius: 6px;
                padding: 6px 12px;
                color: {tokens['text_main']};
                font-size: 12.5px;
            }}
            QLineEdit:focus {{
                border-color: {tokens['accent']};
            }}
        """)
        self.input_test.textChanged.connect(self._on_test_input_changed)
        test_row.addWidget(self.input_test, 1)

        btn_clear = QPushButton(" " + _("Clear"))
        btn_clear.setIcon(SvgIconHelper.fixed_icon("trash", tokens['btn_text'], 13))
        btn_clear.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 4px 12px;
                border-radius: 6px;
                font-size: 12px;
                min-height: 20px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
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

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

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
