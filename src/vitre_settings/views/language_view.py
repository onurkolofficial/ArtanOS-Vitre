"""
Vitre Settings - Language & Keyboard View (Dil ve Giriş)
Provides dynamic language switching, regional standard previews, and interactive visual keyboard.
Zero-crash in-place updates without layout destruction.
"""

from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame, QLineEdit, QSlider,
    QScrollArea
)
from PySide6.QtCore import Qt, Signal, QSize, QTimer
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid, VitreButton, VitreText, VitreDropDown, VitreScrollBar
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.layouts.switches import ToggleSwitch
from src.vitre_settings.layouts.visual_keyboard import VisualKeyboardWidget
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.core.i18n import _, set_language, get_current_language
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.font_helper import ensure_unicode_font_support
from src.vitre_ui.dialogs.alert import VitreAlert


REGIONAL_FORMATS = {
    "tr_TR": {
        "label": "Türkiye (tr_TR) - TRY (₺), 24 Saat, GG.AA.YYYY",
        "date": "28.08.2026", "date_sub": "Cuma",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1.234.567,89", "numbers_sub": "1.234,56",
        "currency": "1.250,00 ₺", "currency_sub": "TRY (₺)"
    },
    "en_US": {
        "label": "United States (en_US) - USD ($), 12 Hour, MM/DD/YYYY",
        "date": "08/28/2026", "date_sub": "Friday",
        "time": "03:30:00 PM", "time_sub": "12-Hour",
        "numbers": "1,234,567.89", "numbers_sub": "1,234.56",
        "currency": "$ 1,250.00", "currency_sub": "USD ($)"
    },
    "en_GB": {
        "label": "United Kingdom (en_GB) - GBP (£), 24 Hour, DD/MM/YYYY",
        "date": "28/08/2026", "date_sub": "Friday",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1,234,567.89", "numbers_sub": "1,234.56",
        "currency": "£ 1,250.00", "currency_sub": "GBP (£)"
    },
    "de_DE": {
        "label": "Deutschland (de_DE) - EUR (€), 24 Stunden, TT.MM.JJJJ",
        "date": "28.08.2026", "date_sub": "Freitag",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1.234.567,89", "numbers_sub": "1.234,56",
        "currency": "1.250,00 €", "currency_sub": "EUR (€)"
    },
    "fr_FR": {
        "label": "France (fr_FR) - EUR (€), 24 Heures, JJ/MM/AAAA",
        "date": "28/08/2026", "date_sub": "Vendredi",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1 234 567,89", "numbers_sub": "1 234,56",
        "currency": "1 250,00 €", "currency_sub": "EUR (€)"
    },
    "fa_IR": {
        "label": "ایران (fa_IR) - IRR (ریال), ۲۴ ساعته, YYYY/MM/DD",
        "date": "۱۴۰۵/۰۶/۰۶", "date_sub": "جمعه",
        "time": "۱۵:۳۰:۰۰", "time_sub": "24-Hour",
        "numbers": "۱٬۲۳۴٬۵۶۷٫۸۹", "numbers_sub": "۱٬۲۳۴٫۵۶",
        "currency": "۱٬۲۵۰٬۰۰۰ ریال", "currency_sub": "IRR (ریال)"
    },
    "ar_SA": {
        "label": "المملكة العربية السعودية (ar_SA) - SAR (ر.س), ٢٤ ساعة, YYYY/MM/DD",
        "date": "٢٠٢٦/٠٨/٢٨", "date_sub": "الجمعة",
        "time": "١٥:٣٠:٠٠", "time_sub": "24-Hour",
        "numbers": "١٬٢٣۴٬٥٦٧٫٨٩", "numbers_sub": "١٬٢٣٤٫٥٦",
        "currency": "١٬٢٥٠٫٠٠ ر.س", "currency_sub": "SAR (ر.س)"
    },
    "ru_RU": {
        "label": "Россия (ru_RU) - RUB (₽), 24 Часа, ДД.ММ.ГГГГ",
        "date": "28.08.2026", "date_sub": "Пятница",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1 234 567,89", "numbers_sub": "1 234,56",
        "currency": "1 250,00 ₽", "currency_sub": "RUB (₽)"
    },
    "zh_CN": {
        "label": "中国 (zh_CN) - CNY (¥), 24 小时, YYYY年MM月DD日",
        "date": "2026年08月28日", "date_sub": "星期五",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1,234,567.89", "numbers_sub": "1,234.56",
        "currency": "¥ 1,250.00", "currency_sub": "CNY (¥)"
    },
    "ja_JP": {
        "label": "日本 (ja_JP) - JPY (¥), 24 時間, YYYY/MM/DD",
        "date": "2026/08/28", "date_sub": "金曜日",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1,234,567.89", "numbers_sub": "1,234.56",
        "currency": "¥ 1,250", "currency_sub": "JPY (¥)"
    },
    "ko_KR": {
        "label": "대한민국 (ko_KR) - KRW (₩), 24 시간, YYYY. MM. DD.",
        "date": "2026. 08. 28.", "date_sub": "금요일",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1,234,567.89", "numbers_sub": "1,234.56",
        "currency": "₩ 1,250", "currency_sub": "KRW (₩)"
    },
    "es_ES": {
        "label": "España (es_ES) - EUR (€), 24 Horas, DD/MM/YYYY",
        "date": "28/08/2026", "date_sub": "Viernes",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1.234.567,89", "numbers_sub": "1.234,56",
        "currency": "1.250,00 €", "currency_sub": "EUR (€)"
    },
    "pt_BR": {
        "label": "Brasil (pt_BR) - BRL (R$), 24 Horas, DD/MM/YYYY",
        "date": "28/08/2026", "date_sub": "Sexta-feira",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1.234.567,89", "numbers_sub": "1.234,56",
        "currency": "R$ 1.250,00", "currency_sub": "BRL (R$)"
    },
    "az_AZ": {
        "label": "Azərbaycan (az_AZ) - AZN (₼), 24 Saat, GG.AA.YYYY",
        "date": "28.08.2026", "date_sub": "Cümə",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1 234 567,89", "numbers_sub": "1 234,56",
        "currency": "1 250,00 ₼", "currency_sub": "AZN (₼)"
    },
    "hi_IN": {
        "label": "भारत (hi_IN) - INR (₹), 24 घंटे, DD/MM/YYYY",
        "date": "28/08/2026", "date_sub": "शुक्रवार",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "12,34,567.89", "numbers_sub": "1,234.56",
        "currency": "₹ 1,250.00", "currency_sub": "INR (₹)"
    },
    "th_TH": {
        "label": "ประเทศไทย (th_TH) - THB (฿), 24 ชั่วโมง, วว/ดด/ปปปป",
        "date": "28/08/2569", "date_sub": "วันศุกร์",
        "time": "15:30:00", "time_sub": "24-Hour",
        "numbers": "1,234,567.89", "numbers_sub": "1,234.56",
        "currency": "฿ 1,250.00", "currency_sub": "THB (฿)"
    },
}

KEYBOARD_CHOICES = [
    ("Türkçe Q (Standart) (TR)", "tr-q"),
    ("Türkçe F (F Klavye) (TR-F)", "tr-f"),
    ("English (US) (EN)", "en-us"),
    ("한국어 (Korean 2-Set) (KO)", "ko"),
    ("हिन्दी (Hindi InScript) (HI)", "hi"),
    ("ไทย (Thai Kedmanee) (TH)", "th"),
    ("简体中文 (Chinese Pinyin) (ZH)", "zh"),
    ("日本語 (Japanese Romaji) (JA)", "ja"),
    ("فارسی (Persian) (FA)", "fa"),
    ("العربية (Arabic) (AR)", "ar"),
    ("Русский (Russian) (RU)", "ru"),
    ("Deutsch (QWERTZ) (DE)", "de-de"),
    ("Français (AZERTY) (FR)", "fr"),
    ("Español (España) (ES)", "es"),
]

LANG_META = {
    "tr": ("Türkçe (Türkiye)", "tr_TR.UTF-8"),
    "en": ("English (United States)", "en_US.UTF-8"),
    "ar": ("العربية (Arabic)", "ar_SA.UTF-8"),
    "fa": ("فارسی (Persian)", "fa_IR.UTF-8"),
    "ru": ("Русский (Russian)", "ru_RU.UTF-8"),
    "zh": ("简体中文 (Chinese)", "zh_CN.UTF-8"),
    "ja": ("日本語 (Japanese)", "ja_JP.UTF-8"),
    "ko": ("한국어 (Korean)", "ko_KR.UTF-8"),
    "de": ("Deutsch (Deutschland)", "de_DE.UTF-8"),
    "fr": ("Français (France)", "fr_FR.UTF-8"),
    "es": ("Español (España)", "es_ES.UTF-8"),
    "pt": ("Português (Portugal)", "pt_PT.UTF-8"),
    "nl": ("Nederlands (Nederland)", "nl_NL.UTF-8"),
    "pl": ("Polski (Polska)", "pl_PL.UTF-8"),
    "sv": ("Svenska (Sverige)", "sv_SE.UTF-8"),
    "no": ("Norsk Bokmål (Norge)", "nb_NO.UTF-8"),
    "cs": ("Čeština (Česko)", "cs_CZ.UTF-8"),
    "sk": ("Slovenčina (Slovensko)", "sk_SK.UTF-8"),
    "hr": ("Hrvatski (Hrvatska)", "hr_HR.UTF-8"),
    "sr": ("Српски (Србија)", "sr_RS.UTF-8"),
    "bs": ("Bosanski (Bosna i Hercegovina)", "bs_BA.UTF-8"),
    "sl": ("Slovenščina (Slovenija)", "sl_SI.UTF-8"),
    "ro": ("Română (România)", "ro_RO.UTF-8"),
    "sq": ("Shqip (Shqipëri)", "sq_AL.UTF-8"),
    "az": ("Azərbaycan dili (Azərbaycan)", "az_AZ.UTF-8"),
    "uz": ("Oʻzbekcha (Oʻzbekiston)", "uz_UZ.UTF-8"),
    "ky": ("Кыргызча (Кыргызстан)", "ky_KG.UTF-8"),
    "id": ("Bahasa Indonesia (Indonesia)", "id_ID.UTF-8"),
    "th": ("ไทย (Thai)", "th_TH.UTF-8"),
    "hi": ("हिन्दी (Hindi)", "hi_IN.UTF-8"),
    "el": ("Ελληνικά (Ελλάδα)", "el_GR.UTF-8"),
    "da": ("Dansk (Danmark)", "da_DK.UTF-8"),
    "fil": ("Wikang Filipino (Pilipinas)", "fil_PH.UTF-8"),
    "hu": ("Magyar (Magyarország)", "hu_HU.UTF-8"),
    "ur": ("اردو (پاکستان)", "ur_PK.UTF-8"),
    "la": ("Latina (Latinitas)", "la_VA.UTF-8"),
}


DEFAULT_LANG_PROFILES = {
    "tr": ("tr_TR", "tr-q"),
    "en": ("en_US", "en-us"),
    "ko": ("ko_KR", "ko"),
    "hi": ("hi_IN", "hi"),
    "th": ("th_TH", "th"),
    "zh": ("zh_CN", "zh"),
    "ja": ("ja_JP", "ja"),
    "fa": ("fa_IR", "fa"),
    "ar": ("ar_SA", "ar"),
    "ru": ("ru_RU", "ru"),
    "de": ("de_DE", "de-de"),
    "fr": ("fr_FR", "fr"),
    "es": ("es_ES", "es"),
    "pt": ("pt_BR", "en-us"),
    "az": ("az_AZ", "tr-q"),
    "el": ("en_US", "en-us"),
    "da": ("en_US", "en-us"),
    "fil": ("en_US", "en-us"),
    "hu": ("en_US", "en-us"),
    "ur": ("en_US", "ar"),
    "la": ("en_US", "en-us"),
}


def _apply_system_keyboard(layout_id: str) -> None:
    """
    Applies the keyboard layout at the OS level (Linux xkb / setxkbmap or arvit compositor socket).
    """
    import subprocess
    import shutil
    import socket
    import os
    from pathlib import Path

    xkb_map = {
        "tr-q": ("tr", ""),
        "tr-f": ("tr", "f"),
        "en-us": ("us", ""),
        "de-de": ("de", ""),
        "fa": ("ir", ""),
        "ar": ("ara", ""),
        "ru": ("ru", ""),
        "fr": ("fr", ""),
        "es": ("es", ""),
        "ko": ("kr", "kr104"),
        "hi": ("in", "bolnagri"),
        "th": ("th", ""),
        "zh": ("cn", ""),
        "ja": ("jp", ""),
    }
    info = xkb_map.get(layout_id, ("us", ""))
    xkb_layout = info[0]
    xkb_variant = info[1]

    # 1. Try setxkbmap (X11 / Xwayland)
    if shutil.which("setxkbmap"):
        cmd = ["setxkbmap", xkb_layout]
        if xkb_variant:
            cmd += ["-variant", xkb_variant]
        try:
            subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        except Exception:
            pass

    # 2. Try arvit compositor socket (Wayland / arvit)
    arvit_sock = None
    for cand in [os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "arvit.sock"), "/tmp/arvit.sock"]:
        if Path(cand).exists():
            arvit_sock = cand
            break
    if arvit_sock:
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(0.5)
            s.connect(arvit_sock)
            keymap_cmd = f"KEYMAP:{xkb_layout}"
            if xkb_variant:
                keymap_cmd += f":{xkb_variant}"
            s.sendall((keymap_cmd + "\n").encode("utf-8"))
            buf = b""
            while True:
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
                if b"\n" in chunk:
                    break
            s.close()
        except Exception:
            pass


class LanguageView(QWidget):
    """
    Language, Regional formats, and Keyboard layout settings with live interactive keyboard diagram.
    Uses in-place retranslation to avoid layout destruction and C++ dropdown segfaults.
    """
    language_changed = Signal(str)

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        curr_lang = get_current_language()
        def_fmt, def_kb = DEFAULT_LANG_PROFILES.get(curr_lang, ("tr_TR", "tr-q"))
        self.active_kb_id = def_kb
        self.regional_format = def_fmt
        self.lang_rows = {}
        self._fmt_boxes = []
        self._fmt_title_labels = []
        self._fmt_val_labels = []
        self._fmt_sub_labels = []
        self._init_ui()

    def _init_ui(self):
        # Ensure universal unicode font support (Korean, Hindi, Thai, etc.)
        ensure_unicode_font_support()

        # If UI is already constructed, only update in-place without destroying layout
        if self.layout() is not None:
            self.retranslate_ui()
            return

        layout = VitreLayout.vertical(self, spacing=12, margins=(0, 0, 0, 0))

        tokens = get_theme_tokens(self.theme)
        curr_lang = get_current_language()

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
        b_layout = VitreLayout.horizontal(self.banner, spacing=16, margins=(18, 18, 18, 18))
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

        info_col = VitreLayout.vertical(spacing=2)
        self.title_lbl = QLabel(_("Language & Input"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Configure system display language, regional standards, and keyboard layouts"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Language Card & Dropdown
        self.card_lang = SettingCard(theme=self.theme)
        self.combo_lang = VitreDropDown(theme=self.theme)
        for code, (display_name, deb_locale) in sorted(LANG_META.items(), key=lambda kv: kv[1][0].casefold()):
            self.combo_lang.addItem(f"{display_name} ({deb_locale})", code)

        # Set combo to current language
        for i in range(self.combo_lang.count()):
            if self.combo_lang.itemData(i) == curr_lang:
                self.combo_lang.setCurrentIndex(i)
                break

        # Use activated to avoid firing on programmatic index changes, and defer handling
        self.combo_lang.activated.connect(self._on_lang_combo_activated)

        self.row_lang = SettingRow(_("Primary Display Language"), _("Vitre Settings"), self.combo_lang, theme=self.theme)
        self.card_lang.add_widget(self.row_lang)
        self.card_lang.add_separator()

        # Installed language packages list
        self.lbl_pkgs = QLabel(_("Primary Display Language").upper())
        self.lbl_pkgs.setStyleSheet(f"font-size: 11.5px; font-weight: 700; color: {tokens['text_muted']}; letter-spacing: 0.5px; background: transparent; border: none;")
        self.card_lang.add_widget(self.lbl_pkgs)

        # Kaydırılabilir dil listesi: tüm diller alfabetik (görünen ada göre)
        self.lang_list_scroll = QScrollArea()
        self.lang_list_scroll.setWidgetResizable(True)
        self.lang_list_scroll.setFrameShape(QFrame.NoFrame)
        self.lang_list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lang_list_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.lang_list_scroll.setVerticalScrollBar(VitreScrollBar(Qt.Orientation.Vertical, self.lang_list_scroll))
        self.lang_list_scroll.setMaximumHeight(300)
        self.lang_list_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.lang_list_container = QWidget()
        self.lang_list_container.setStyleSheet("background: transparent; border: none;")
        self.lang_list_layout = VitreLayout.vertical(self.lang_list_container, spacing=8, margins=(0, 0, 0, 0))
        self.lang_list_scroll.setWidget(self.lang_list_container)

        langs = sorted(
            ((display, code, locale) for code, (display, locale) in LANG_META.items()),
            key=lambda t: t[0].casefold(),
        )
        self.lang_rows = {}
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
            lf_l = VitreLayout.horizontal(l_frame, margins=(10, 6, 10, 6))

            txt_col = VitreLayout.vertical(spacing=2)
            lbl_n = QLabel(l_name)
            lbl_n.setStyleSheet(f"font-size: 13px; font-weight: {'700' if is_def else '500'}; color: {tokens['text_main']}; background: transparent; border: none;")
            lbl_i = QLabel(l_info)
            lbl_i.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            txt_col.addWidget(lbl_n)
            txt_col.addWidget(lbl_i)
            lf_l.addLayout(txt_col, 1)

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
            btn_def.setVisible(not is_def)
            lf_l.addWidget(btn_def)

            lbl_pr = QLabel(_("Primary"))
            lbl_pr.setStyleSheet(f"font-size: 12px; color: {tokens['accent']}; font-weight: 700; padding: 4px 10px; background: transparent; border: none;")
            lbl_pr.setVisible(is_def)
            lf_l.addWidget(lbl_pr)

            self.lang_rows[l_code] = {
                "frame": l_frame,
                "lbl_n": lbl_n,
                "lbl_i": lbl_i,
                "btn_def": btn_def,
                "lbl_pr": lbl_pr
            }

            self.lang_list_layout.addWidget(l_frame)

        self.card_lang.add_widget(self.lang_list_scroll)

        layout.addWidget(self.card_lang)

        # 3. Regional Formats
        self.sec_reg = QLabel(_("Regional Formats"))
        self.sec_reg.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_reg)

        self.card_reg = SettingCard(theme=self.theme)
        self.combo_reg = VitreDropDown(theme=self.theme)
        for r_code, r_data in REGIONAL_FORMATS.items():
            self.combo_reg.addItem(r_data["label"], r_code)

        cur_reg_idx = 0
        for i in range(self.combo_reg.count()):
            if self.combo_reg.itemData(i) == self.regional_format:
                cur_reg_idx = i
                break
        self.combo_reg.setCurrentIndex(cur_reg_idx)
        self.combo_reg.activated.connect(self._on_reg_combo_activated)

        self.row_reg = SettingRow(_("Regional Formats"), _("Date & Time"), self.combo_reg, theme=self.theme)
        self.card_reg.add_widget(self.row_reg)
        self.card_reg.add_separator()

        # 4 Format Preview Boxes
        grid_fmt = VitreLayout.grid(spacing=8)

        active_fmt = REGIONAL_FORMATS.get(self.regional_format, REGIONAL_FORMATS["tr_TR"])

        self._fmt_boxes.clear()
        self._fmt_title_labels.clear()
        self._fmt_val_labels.clear()
        self._fmt_sub_labels.clear()

        # Date Box
        self.box_date = self._create_fmt_box(grid_fmt, 0, _("Date").upper(), active_fmt["date"], active_fmt["date_sub"], tokens)
        self.lbl_fmt_date_title = self._fmt_title_labels[-1]
        self.lbl_fmt_date_val = self._fmt_val_labels[-1]
        self.lbl_fmt_date_sub = self._fmt_sub_labels[-1]

        # Time Box
        self.box_time = self._create_fmt_box(grid_fmt, 1, _("Time").upper(), active_fmt["time"], _(active_fmt["time_sub"]), tokens)
        self.lbl_fmt_time_title = self._fmt_title_labels[-1]
        self.lbl_fmt_time_val = self._fmt_val_labels[-1]
        self.lbl_fmt_time_sub = self._fmt_sub_labels[-1]

        # Numbers Box
        self.box_num = self._create_fmt_box(grid_fmt, 2, _("Numbers").upper(), active_fmt["numbers"], active_fmt["numbers_sub"], tokens)
        self.lbl_fmt_num_title = self._fmt_title_labels[-1]
        self.lbl_fmt_num_val = self._fmt_val_labels[-1]
        self.lbl_fmt_num_sub = self._fmt_sub_labels[-1]

        # Currency Box
        self.box_curr = self._create_fmt_box(grid_fmt, 3, _("Currency").upper(), active_fmt["currency"], active_fmt["currency_sub"], tokens)
        self.lbl_fmt_curr_title = self._fmt_title_labels[-1]
        self.lbl_fmt_curr_val = self._fmt_val_labels[-1]
        self.lbl_fmt_curr_sub = self._fmt_sub_labels[-1]

        self.card_reg.add_widget(self._wrap_layout(grid_fmt))
        layout.addWidget(self.card_reg)

        # 4. Keyboard Layout & Interactive Diagram
        self.sec_kb = QLabel(_("Keyboard Layout"))
        self.sec_kb.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_kb)

        self.card_kb = SettingCard(theme=self.theme)
        self.combo_kb = VitreDropDown(theme=self.theme)
        for kb_label, kb_id in KEYBOARD_CHOICES:
            self.combo_kb.addItem(kb_label, kb_id)

        cur_kb_idx = 0
        for i in range(self.combo_kb.count()):
            if self.combo_kb.itemData(i) == self.active_kb_id:
                cur_kb_idx = i
                break
        self.combo_kb.setCurrentIndex(cur_kb_idx)
        self.combo_kb.activated.connect(self._on_kb_combo_activated)

        self.row_kb = SettingRow(_("Keyboard Layout"), _("Language & Input"), self.combo_kb, theme=self.theme)
        self.card_kb.add_widget(self.row_kb)
        self.card_kb.add_separator()

        # Visual Keyboard Diagram
        self.lbl_vkb = QLabel(f"{_('Test')} ({self.combo_kb.currentText()})")
        self.lbl_vkb.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {tokens['accent']}; background: transparent; border: none;")
        self.card_kb.add_widget(self.lbl_vkb)

        self.vkb = VisualKeyboardWidget(self.active_kb_id, theme=self.theme)
        self.card_kb.add_widget(self.vkb)

        # Live Test Input Box
        test_row = VitreLayout.horizontal()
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

        self.btn_clear = QPushButton(" " + _("Clear"))
        self.btn_clear.setIcon(SvgIconHelper.fixed_icon("trash", tokens['btn_text'], 13))
        self.btn_clear.setStyleSheet(f"""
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
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.clicked.connect(lambda: (self.input_test.clear(), self.input_test.setFocus()))
        test_row.addWidget(self.btn_clear)
        self.card_kb.add_widget(self._wrap_layout(test_row))

        layout.addWidget(self.card_kb)
        layout.addStretch(1)

    def _create_fmt_box(self, grid: VitreGrid, col_idx: int, title: str, val: str, sub: str, tokens: dict) -> QFrame:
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
        b_l = VitreLayout.vertical(box, spacing=1, margins=(6, 6, 6, 6))

        t_l = QLabel(title)
        t_l.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        b_l.addWidget(t_l, 0, Qt.AlignCenter)

        v_l = QLabel(val)
        v_l.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        b_l.addWidget(v_l, 0, Qt.AlignCenter)

        s_l = QLabel(sub)
        s_l.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")
        b_l.addWidget(s_l, 0, Qt.AlignCenter)

        grid.addWidget(box, 0, col_idx)

        self._fmt_boxes.append(box)
        self._fmt_title_labels.append(t_l)
        self._fmt_val_labels.append(v_l)
        self._fmt_sub_labels.append(s_l)
        return box

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def _on_lang_combo_activated(self, idx: int):
        """User selected a language from the combobox."""
        lang_code = self.combo_lang.itemData(idx)
        if not lang_code or lang_code == get_current_language():
            return
        try:
            self.combo_lang.hidePopup()
        except Exception:
            pass
        # Defer language switch so Qt finishes closing the combobox popup cleanly
        QTimer.singleShot(20, lambda: self._switch_language(lang_code))

    def _on_reg_combo_activated(self, idx: int):
        """User selected a regional format."""
        reg_code = self.combo_reg.itemData(idx)
        if not reg_code or reg_code == self.regional_format:
            return
        self.regional_format = reg_code
        self._update_format_previews()

    def _on_kb_combo_activated(self, idx: int):
        """User selected a keyboard layout."""
        kb_id = self.combo_kb.itemData(idx)
        if not kb_id or kb_id == self.active_kb_id:
            return
        self.active_kb_id = kb_id
        config.set("keyboard.layout", self.active_kb_id)
        _apply_system_keyboard(self.active_kb_id)
        self.vkb.set_layout(self.active_kb_id)
        self.lbl_vkb.setText(f"{_('Test')} ({self.combo_kb.currentText()})")
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("keyboard_layout_changed", self.active_kb_id)
        except Exception:
            pass

    def _switch_language(self, lang_code: str):
        if not lang_code or lang_code == get_current_language():
            return
        try:
            self.combo_lang.hidePopup()
        except Exception:
            pass
        QTimer.singleShot(20, lambda: self._do_switch_language(lang_code))

    def _do_switch_language(self, lang_code: str):
        if lang_code in DEFAULT_LANG_PROFILES:
            self.regional_format, self.active_kb_id = DEFAULT_LANG_PROFILES[lang_code]
            if hasattr(self, "vkb"):
                self.vkb.set_layout(self.active_kb_id)
            if hasattr(self, "combo_kb"):
                self.combo_kb.blockSignals(True)
                for i in range(self.combo_kb.count()):
                    if self.combo_kb.itemData(i) == self.active_kb_id:
                        self.combo_kb.setCurrentIndex(i)
                        break
                self.combo_kb.blockSignals(False)

        set_language(lang_code)
        config.set("locale", lang_code)
        config.set("keyboard.layout", self.active_kb_id)

        # Apply system keyboard layout on OS level (Linux xkb / setxkbmap)
        _apply_system_keyboard(self.active_kb_id)

        try:
            apps_manager.rescan()
        except Exception:
            pass

        # Publish reactive events across the entire desktop environment
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("language_changed", lang_code)
            bus.emit("locale_changed", lang_code)
            bus.emit("keyboard_layout_changed", self.active_kb_id)
        except Exception:
            pass

        # Notify shell process (desktop shortcuts, panels) via IPC socket
        try:
            import socket
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect("/tmp/vitre-shell.sock")
            sock.sendall(f"LANG:{lang_code}\n".encode("utf-8"))
            sock.close()
        except Exception:
            pass

        # Apply system-wide keyboard layout via localectl (Debian standard)
        # so newly-launched Debian applications pick up the new keymap.
        # Currently running Wayland/X11 apps keep their old keymap until restarted.
        try:
            import subprocess
            import shutil
            if shutil.which("localectl"):
                keymap_map = {
                    "tr-q": "tr", "tr-f": "tr", "en-us": "us", "de-de": "de",
                    "fa": "ir", "ar": "ara", "ru": "ru", "fr": "fr", "es": "es",
                    "ko": "kr", "hi": "in", "th": "th", "zh": "cn", "ja": "jp",
                }
                km = keymap_map.get(self.active_kb_id, "us")
                subprocess.run(
                    ["localectl", "set-keymap", km],
                    check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
        except Exception:
            pass

        # Notify user that some apps may need restart to pick up the new keymap
        try:
            alert = VitreAlert(
                theme=self.theme,
                title=_("Klavye Düzeni"),
                message=_("Klavye düzeni değişti, bazı uygulamalar eski klavye düzenini kullanmaya devam edebilir. Yeniden başlatma önerilir."),
                parent=self,
            )
            alert.show()
        except Exception:
            pass

        self.retranslate_ui()
        self.language_changed.emit(lang_code)

    def _update_format_previews(self):
        active_fmt = REGIONAL_FORMATS.get(self.regional_format, REGIONAL_FORMATS.get("tr_TR", {}))
        if not active_fmt:
            return

        if hasattr(self, "lbl_fmt_date_title"):
            self.lbl_fmt_date_title.setText(_("Date").upper())
            self.lbl_fmt_date_val.setText(active_fmt["date"])
            self.lbl_fmt_date_sub.setText(_(active_fmt["date_sub"]))

            self.lbl_fmt_time_title.setText(_("Time").upper())
            self.lbl_fmt_time_val.setText(active_fmt["time"])
            self.lbl_fmt_time_sub.setText(_(active_fmt["time_sub"]))

            self.lbl_fmt_num_title.setText(_("Numbers").upper())
            self.lbl_fmt_num_val.setText(active_fmt["numbers"])
            self.lbl_fmt_num_sub.setText(active_fmt["numbers_sub"])

            self.lbl_fmt_curr_title.setText(_("Currency").upper())
            self.lbl_fmt_curr_val.setText(active_fmt["currency"])
            self.lbl_fmt_curr_sub.setText(active_fmt["currency_sub"])

    def retranslate_ui(self):
        """Updates all displayed strings in-place without destroying layout or comboboxes."""
        curr_lang = get_current_language()
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Language & Input"))
            self.sub_lbl.setText(_("Configure system display language, regional standards, and keyboard layouts"))

        if hasattr(self, "row_lang"):
            self.row_lang.title_lbl.setText(_("Primary Display Language"))
            self.row_lang.desc_lbl.setText(_("Vitre Settings"))
        if hasattr(self, "lbl_pkgs"):
            self.lbl_pkgs.setText(_("Primary Display Language").upper())

        # Update language combobox
        if hasattr(self, "combo_lang"):
            self.combo_lang.blockSignals(True)
            for i in range(self.combo_lang.count()):
                if self.combo_lang.itemData(i) == curr_lang:
                    self.combo_lang.setCurrentIndex(i)
                    break
            self.combo_lang.blockSignals(False)

        # Update installed language cards
        for code, r_data in getattr(self, "lang_rows", {}).items():
            is_def = (code == curr_lang)
            r_data["lbl_pr"].setText(_("Primary"))
            r_data["btn_def"].setText(_("Switch"))
            r_data["lbl_pr"].setVisible(is_def)
            r_data["btn_def"].setVisible(not is_def)

            bg_col = tokens['highlight_bg'] if is_def else tokens['row_bg']
            brd_col = tokens['highlight_border'] if is_def else tokens['row_border']
            r_data["frame"].setStyleSheet(f"""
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
            r_data["lbl_n"].setStyleSheet(f"font-size: 13px; font-weight: {'700' if is_def else '500'}; color: {tokens['text_main']}; background: transparent; border: none;")

        # Update regional formats
        if hasattr(self, "sec_reg"):
            self.sec_reg.setText(_("Regional Formats"))
        if hasattr(self, "row_reg"):
            self.row_reg.title_lbl.setText(_("Regional Formats"))
            self.row_reg.desc_lbl.setText(_("Date & Time"))

        if hasattr(self, "combo_reg"):
            self.combo_reg.blockSignals(True)
            for i in range(self.combo_reg.count()):
                if self.combo_reg.itemData(i) == self.regional_format:
                    self.combo_reg.setCurrentIndex(i)
                    break
            self.combo_reg.blockSignals(False)

        self._update_format_previews()

        # Update keyboard layout
        if hasattr(self, "sec_kb"):
            self.sec_kb.setText(_("Keyboard Layout"))
        if hasattr(self, "row_kb"):
            self.row_kb.title_lbl.setText(_("Keyboard Layout"))
            self.row_kb.desc_lbl.setText(_("Language & Input"))

        if hasattr(self, "combo_kb"):
            self.combo_kb.blockSignals(True)
            for i in range(self.combo_kb.count()):
                if self.combo_kb.itemData(i) == self.active_kb_id:
                    self.combo_kb.setCurrentIndex(i)
                    break
            self.combo_kb.blockSignals(False)

        if hasattr(self, "lbl_vkb"):
            self.lbl_vkb.setText(f"{_('Test')} ({self.combo_kb.currentText()})")
        if hasattr(self, "input_test"):
            self.input_test.setPlaceholderText(_("Test") + "...")
        if hasattr(self, "btn_clear"):
            self.btn_clear.setText(" " + _("Clear"))
            self.btn_clear.setIcon(SvgIconHelper.fixed_icon("trash", tokens['btn_text'], 13))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#langBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
        if hasattr(self, "icon_lbl"):
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("language", tokens['banner_icon_fg'], 26))
        if hasattr(self, "title_lbl"):
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "card_lang"):
            self.card_lang.update_theme(self.theme)
        if hasattr(self, "card_reg"):
            self.card_reg.update_theme(self.theme)
        if hasattr(self, "card_kb"):
            self.card_kb.update_theme(self.theme)

        if hasattr(self, "combo_lang"):
            self.combo_lang.update_theme(self.theme)
        if hasattr(self, "combo_reg"):
            self.combo_reg.update_theme(self.theme)
        if hasattr(self, "combo_kb"):
            self.combo_kb.update_theme(self.theme)

        if hasattr(self, "row_lang"):
            self.row_lang.update_theme(self.theme)
        if hasattr(self, "row_reg"):
            self.row_reg.update_theme(self.theme)
        if hasattr(self, "row_kb"):
            self.row_kb.update_theme(self.theme)

        if hasattr(self, "lbl_pkgs"):
            self.lbl_pkgs.setStyleSheet(f"font-size: 11.5px; font-weight: 700; color: {tokens['text_muted']}; letter-spacing: 0.5px; background: transparent; border: none;")
        if hasattr(self, "sec_reg"):
            self.sec_reg.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "sec_kb"):
            self.sec_kb.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "lbl_vkb"):
            self.lbl_vkb.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {tokens['accent']}; background: transparent; border: none;")

        fmt_box_style = f"""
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
        """
        for box in self._fmt_boxes:
            box.setStyleSheet(fmt_box_style)
        for lbl in self._fmt_title_labels:
            lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        for lbl in self._fmt_val_labels:
            lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        for lbl in self._fmt_sub_labels:
            lbl.setStyleSheet(f"font-size: 10px; color: {tokens['text_muted']}; background: transparent; border: none;")

        if hasattr(self, "input_test"):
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
        if hasattr(self, "btn_clear"):
            self.btn_clear.setStyleSheet(f"""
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
            self.btn_clear.setIcon(SvgIconHelper.fixed_icon("trash", tokens['btn_text'], 13))

        if hasattr(self, "vkb"):
            self.vkb.update_theme(self.theme)

        # Refresh language rows colors
        curr_lang = get_current_language()
        for code, r_data in getattr(self, "lang_rows", {}).items():
            is_def = (code == curr_lang)
            bg_col = tokens['highlight_bg'] if is_def else tokens['row_bg']
            brd_col = tokens['highlight_border'] if is_def else tokens['row_border']
            r_data["frame"].setStyleSheet(f"""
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
            r_data["lbl_n"].setStyleSheet(f"font-size: 13px; font-weight: {'700' if is_def else '500'}; color: {tokens['text_main']}; background: transparent; border: none;")
            r_data["lbl_i"].setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            r_data["lbl_pr"].setStyleSheet(f"font-size: 12px; color: {tokens['accent']}; font-weight: 700; padding: 4px 10px; background: transparent; border: none;")
            r_data["btn_def"].setStyleSheet(f"""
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
            r_data["btn_def"].setIcon(SvgIconHelper.fixed_icon("check", tokens['btn_text'], 13))

    def _on_test_input_changed(self, text: str):
        if text:
            last_char = text[-1]
            self.vkb.highlight_char(last_char)
