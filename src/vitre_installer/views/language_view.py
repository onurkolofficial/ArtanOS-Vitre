# -*- coding: utf-8 -*-
"""
Step 3 View: System Language & Keyboard Layout Selection
Built 100% with Vitre UI components (VitreCard, VitreLayout.horizontal / vertical,
VitreIcon, VitreText, VitreOptionList, VitreInput).
"""

from typing import Optional, Tuple
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _, set_language
from src.vitre_ui import (
    VitreCard,
    VitreLayout,
    VitreIcon,
    VitreText,
    VitreOptionList,
    VitreInput,
)
from src.vitre_installer.core.models import (
    InstallConfig,
    SUPPORTED_LANGUAGES,
    SUPPORTED_KEYBOARDS,
)
from src.vitre_installer.core.engine import InstallerBackend


class LanguageKeyboardStep(QWidget):
    """Step 3: System Language and Keyboard Layout selection."""
    language_changed = Signal(str)
    validity_changed = Signal(bool, str)

    def __init__(self, config: InstallConfig, backend: InstallerBackend, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.cfg = config
        self.backend = backend
        self._updating = False
        self._init_ui()
        self._populate_lists()

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=14, margins=(24, 16, 24, 12))

        # Top Hero Card (VitreCard variant="accent")
        hero = VitreCard(
            parent=self,
            variant="accent",
            orientation="horizontal",
            padding=(16, 12, 16, 12),
            spacing=14,
            id="installer_language_hero",
        )
        logo_ico = VitreIcon(icon="language", size=40, variant="accent", parent=hero)
        hero.add_widget(logo_ico, 0, Qt.AlignVCenter)

        hero_text_col = VitreLayout.vertical(spacing=3, margins=0)
        self.title_lbl = VitreText(
            _("Language & Keyboard"),
            size=16,
            weight="bold",
            variant="primary",
            parent=hero,
        )
        hero_text_col.add_widget(self.title_lbl)

        self.subtitle_lbl = VitreText(
            _("Select your preferred system language and keyboard layout. You can change these settings later."),
            size="caption",
            variant="secondary",
            wrap=True,
            parent=hero,
        )
        hero_text_col.add_widget(self.subtitle_lbl)
        hero.add_layout(hero_text_col, 1)
        root.add_widget(hero, 0)

        # Two-Column Selector Area (Language Left, Keyboard Right)
        cols = VitreLayout.horizontal(spacing=16, margins=0)

        # Left Card: System Language
        lang_card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(14, 12, 14, 12),
            spacing=8,
            id="installer_lang_card",
        )
        lang_hdr = VitreLayout.horizontal(spacing=8)
        lang_hdr.add_widget(VitreIcon(icon="globe", size=18, variant="accent", parent=lang_card))
        self.lang_title_lbl = VitreText(
            _("System Language"),
            size="body",
            weight="semibold",
            variant="primary",
            parent=lang_card,
        )
        lang_hdr.add_widget(self.lang_title_lbl, 1)
        lang_card.add_layout(lang_hdr)

        self.lang_list = VitreOptionList(parent=lang_card, id="installer_lang_list")
        self.lang_list.current_changed.connect(self._on_language_selected)
        lang_card.add_widget(self.lang_list, 1)
        cols.add_widget(lang_card, 1)

        # Right Card: Keyboard Layout & Test Box
        kb_card = VitreCard(
            parent=self,
            orientation="vertical",
            padding=(14, 12, 14, 12),
            spacing=8,
            id="installer_kb_card",
        )
        kb_hdr = VitreLayout.horizontal(spacing=8)
        kb_hdr.add_widget(VitreIcon(icon="keyboard", size=18, variant="accent", parent=kb_card))
        self.kb_title_lbl = VitreText(
            _("Keyboard Layout"),
            size="body",
            weight="semibold",
            variant="primary",
            parent=kb_card,
        )
        kb_hdr.add_widget(self.kb_title_lbl, 1)
        kb_card.add_layout(kb_hdr)

        self.kb_list = VitreOptionList(parent=kb_card, id="installer_kb_list")
        self.kb_list.current_changed.connect(self._on_keyboard_selected)
        kb_card.add_widget(self.kb_list, 1)

        self.kb_test_lbl = VitreText(
            _("Test your keyboard layout:"),
            size="caption",
            weight="medium",
            variant="secondary",
            parent=kb_card,
        )
        kb_card.add_widget(self.kb_test_lbl)

        self.kb_test_input = VitreInput(
            placeholder=_("Type here to test keys (e.g. ğüşıöç @ #)..."),
            parent=kb_card,
            id="installer_kb_test_input",
        )
        self.kb_test_input.setFixedHeight(34)
        kb_card.add_widget(self.kb_test_input)

        cols.add_widget(kb_card, 1)
        root.add_layout(cols, 1)

    def _populate_lists(self):
        self._updating = True
        self.lang_list.clear_options()
        selected_lang_row = 0
        for idx, lang in enumerate(SUPPORTED_LANGUAGES):
            label = f"{lang.name_native}  —  {lang.name_en}" if lang.name_native != lang.name_en else lang.name_native
            self.lang_list.add_option(label, lang.code)
            if lang.code == self.cfg.lang_code:
                selected_lang_row = idx
        self.lang_list.set_current_index(selected_lang_row)

        self.kb_list.clear_options()
        selected_kb_row = 0
        for idx, kb in enumerate(SUPPORTED_KEYBOARDS):
            self.kb_list.add_option(kb.display_name, (kb.layout, kb.variant))
            if kb.layout == self.cfg.kb_layout and kb.variant == self.cfg.kb_variant:
                selected_kb_row = idx
        self.kb_list.set_current_index(selected_kb_row)
        self._updating = False

    def _on_language_selected(self, row: int, _data=None):
        if self._updating or row < 0 or row >= len(SUPPORTED_LANGUAGES):
            return
        lang = SUPPORTED_LANGUAGES[row]
        self.cfg.lang_code = lang.code
        self.cfg.locale = lang.locale

        # Select the language's default keyboard layout without relying on a
        # currentRowChanged signal: if the row is already active Qt would not
        # emit it and the live keymap would stay unchanged.
        for idx, kb in enumerate(SUPPORTED_KEYBOARDS):
            if kb.layout == lang.default_kb and kb.variant == "":
                self.kb_list.set_current_index(idx)
                self.cfg.kb_layout = kb.layout
                self.cfg.kb_variant = kb.variant
                self.cfg.kb_display = kb.display_name
                break

        self.cfg.timezone = lang.default_tz
        if "/" in lang.default_tz:
            self.cfg.region, self.cfg.city = lang.default_tz.split("/", 1)

        try:
            set_language(lang.code)
        except Exception:
            pass
        self.retranslate_ui()
        self.apply_live_keyboard()
        self.language_changed.emit(lang.code)

    def _on_keyboard_selected(self, row: int, _data=None):
        if row < 0 or row >= len(SUPPORTED_KEYBOARDS):
            return
        kb = SUPPORTED_KEYBOARDS[row]
        self.cfg.kb_layout = kb.layout
        self.cfg.kb_variant = kb.variant
        self.cfg.kb_display = kb.display_name
        self.apply_live_keyboard()

    def apply_live_keyboard(self) -> bool:
        """Applies the current keyboard selection to the running live session."""
        return self.backend.apply_live_keyboard_layout(self.cfg.kb_layout, self.cfg.kb_variant)

    def is_valid(self) -> Tuple[bool, str]:
        return True, _("Language: {loc} • Keyboard: {kb}", loc=self.cfg.locale, kb=self.cfg.kb_display)

    def retranslate_ui(self):
        self.title_lbl.setText(_("Language & Keyboard"))
        self.subtitle_lbl.setText(
            _("Select your preferred system language and keyboard layout. You can change these settings later.")
        )
        self.lang_title_lbl.setText(_("System Language"))
        self.kb_title_lbl.setText(_("Keyboard Layout"))
        self.kb_test_lbl.setText(_("Test your keyboard layout:"))
        self.kb_test_input.setPlaceholderText(_("Type here to test keys (e.g. ğüşıöç @ #)..."))


__all__ = ["LanguageKeyboardStep"]
