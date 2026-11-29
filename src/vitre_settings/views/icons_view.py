"""
Vitre Settings - Icons & Icon Themes View (Simgeler & Simge Paketleri)
Provides selection of Vitre icon packs (Modern, Neon, Pastel), system icon themes,
and desktop icon preferences with instant live reactivity across the desktop shell.
"""

from pathlib import Path
from typing import Optional, List, Dict
from PySide6.QtWidgets import (
    QWidget, QLabel, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QPixmap, QCursor, QColor, QPainter, QBrush, QPen

from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreButton, VitreText, VitreSelectBox
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow
from src.vitre_settings.layouts.switches import ToggleSwitch
from src.vitre_settings.core.theme_helper import get_theme_tokens
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_ui.core.svgicons import SvgIconHelper, get_installed_system_icon_themes, hex_to_rgba
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class IconPackCard(QFrame):
    """
    Rich interactive showcase card for a Vitre icon theme with live SVG preview badges.
    """
    selected = Signal(str)

    def __init__(self, theme_data: dict, is_active: bool = False, parent=None, theme=None):
        super().__init__(parent)
        self.theme_data = theme_data
        self.theme_id = theme_data["id"]
        self.is_active = is_active
        self.theme = theme
        self._showcase_items = []
        self.setObjectName("iconPackCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._init_ui()

    def _init_ui(self):
        if self.layout() is not None:
            self.retranslate_ui()
            return
        self._showcase_items = []
        tokens = get_theme_tokens(self.theme)
        layout = VitreLayout.vertical(self, spacing=12, margins=(18, 16, 18, 16))

        # 1. Header row: Title + Badge + Selection indicator
        hdr_row = VitreLayout.horizontal(spacing=8)

        self.title_lbl = QLabel(_(self.theme_data["name"]))
        self.title_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        hdr_row.addWidget(self.title_lbl)

        # Theme category badge
        badge_text = _(self.theme_data.get("badge", "Vitre"))
        self.badge_lbl = QLabel(f" {badge_text} ")
        self.badge_lbl.setStyleSheet("""
            background: rgba(56, 189, 248, 0.15);
            color: #38bdf8;
            border: 1px solid rgba(56, 189, 248, 0.3);
            border-radius: 6px;
            font-size: 10px;
            font-weight: bold;
            padding: 2px 6px;
        """)
        hdr_row.addWidget(self.badge_lbl)
        hdr_row.addStretch(1)

        self.check_lbl = QLabel("✓ " + _("Active") if self.is_active else "")
        self.check_lbl.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 700; background: transparent; border: none;")
        hdr_row.addWidget(self.check_lbl)
        layout.addLayout(hdr_row)

        # 2. Description
        self.desc_lbl = QLabel(_(self.theme_data.get("description", "")))
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        layout.addWidget(self.desc_lbl)

        # 3. Live Icons Showcase Box
        self.showcase_box = QFrame()
        self.showcase_box.setStyleSheet(f"""
            QFrame {{
                background: {'rgba(0,0,0,0.04)' if tokens['is_light'] else 'rgba(0,0,0,0.25)'};
                border: 1px solid {tokens['card_border']};
                border-radius: 12px;
            }}
        """)
        sc_layout = VitreLayout.horizontal(self.showcase_box, spacing=10, margins=(12, 10, 12, 10))
        sc_layout.setAlignment(Qt.AlignCenter)

        # Icons to showcase with clear localized labels
        showcase_icons = [
            ("folder", "Folder"),
            ("image", "Image"),
            ("video", "Video"),
            ("volume_high", "Audio"),
            ("package", "Archive"),
            ("file_text", "Text"),
            ("file_code", "Code"),
            ("terminal", "Terminal"),
        ]

        for icon_name, tooltip_key in showcase_icons:
            tooltip = _(tooltip_key)
            col_box = VitreLayout.vertical(spacing=5)
            col_box.setAlignment(Qt.AlignCenter)

            orig_theme = SvgIconHelper.get_theme()
            SvgIconHelper._current_theme = self.theme_id
            icon_col = SvgIconHelper.get_theme_color(icon_name, self.theme_data.get("accent", "#38bdf8"))
            pix = SvgIconHelper.pixmap(icon_name, icon_col, 26)
            SvgIconHelper._current_theme = orig_theme

            tile = QFrame()
            tile.setFixedSize(46, 46)
            tile.setToolTip(tooltip)
            bg_col = hex_to_rgba(icon_col, 0.12)
            bdr_col = hex_to_rgba(icon_col, 0.35)
            tile.setStyleSheet(f"""
                QFrame {{
                    background: {bg_col};
                    border: 1px solid {bdr_col};
                    border-radius: 10px;
                }}
            """)
            t_layout = VitreLayout.vertical(tile, spacing=0, margins=(0, 0, 0, 0))
            t_layout.setAlignment(Qt.AlignCenter)

            lbl = QLabel()
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setFixedSize(30, 30)
            lbl.setStyleSheet("background: transparent; border: none;")
            lbl.setPixmap(pix)
            t_layout.addWidget(lbl)

            col_box.addWidget(tile, 0, Qt.AlignCenter)

            sub_lbl = QLabel(tooltip)
            sub_lbl.setAlignment(Qt.AlignCenter)
            sub_lbl.setStyleSheet(f"font-size: 10.5px; font-weight: 600; color: {tokens['text_secondary']}; background: transparent; border: none;")
            col_box.addWidget(sub_lbl, 0, Qt.AlignCenter)

            sc_layout.addLayout(col_box)
            self._showcase_items.append((tooltip_key, tile, sub_lbl))

        layout.addWidget(self.showcase_box)
        self.update_card_style()

    def retranslate_ui(self):
        """Retranslates all text on the card in-place."""
        self.title_lbl.setText(_(self.theme_data["name"]))
        badge_text = _(self.theme_data.get("badge", "Vitre"))
        self.badge_lbl.setText(f" {badge_text} ")
        self.check_lbl.setText("✓ " + _("Active") if self.is_active else "")
        self.desc_lbl.setText(_(self.theme_data.get("description", "")))
        for tooltip_key, tile, sub_lbl in getattr(self, "_showcase_items", []):
            txt = _(tooltip_key)
            tile.setToolTip(txt)
            sub_lbl.setText(txt)

    def set_active(self, active: bool):
        self.is_active = active
        self.check_lbl.setText("✓ " + _("Active") if active else "")
        self.update_card_style()

    def update_card_style(self):
        tokens = get_theme_tokens(self.theme)
        if self.is_active:
            accent = self.theme_data.get("accent", "#38bdf8")
            bg = f"rgba(56, 189, 248, 0.12)" if tokens["is_light"] else f"rgba(56, 189, 248, 0.08)"
            border = f"1.8px solid {accent}"
        else:
            bg = tokens["card_bg"]
            border = f"1px solid {tokens['card_border']}"

        self.setStyleSheet(f"""
            QFrame#iconPackCard {{
                background: {bg};
                border: {border};
                border-radius: 14px;
            }}
            QFrame#iconPackCard:hover {{
                border: 1.5px solid {tokens['accent']};
                background: {'rgba(0, 0, 0, 0.04)' if tokens['is_light'] else 'rgba(255, 255, 255, 0.05)'};
            }}
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.theme_id)
        super().mousePressEvent(event)


class IconsView(QWidget):
    """
    Main Settings view for icon themes (Vitre Modern, Neon, Pastel & XDG system packs).
    """
    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.pack_cards = {}
        self._init_ui()
        try:
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
        except Exception:
            pass
        try:
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def _init_ui(self):
        # If UI is already constructed, only update in-place without destroying layout
        if self.layout() is not None:
            self.retranslate_ui()
            return

        self.pack_cards.clear()

        tokens = get_theme_tokens(self.theme)
        layout = VitreLayout.vertical(self, spacing=16, margins=(0, 0, 0, 24))

        # -------------------------------------------------------------
        # Hero Banner
        # -------------------------------------------------------------
        self.banner = QFrame()
        self.banner.setObjectName("iconsHeroBanner")
        self.banner.setStyleSheet(f"""
            QFrame#iconsHeroBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("app", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        b_text_box = VitreLayout.vertical(spacing=2)
        self.title_lbl = QLabel(_("Icons & Icon Themes"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        self.sub_lbl = QLabel(_("Customize theme preferences for desktop, file manager and dock."))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        b_text_box.addWidget(self.title_lbl)
        b_text_box.addWidget(self.sub_lbl)
        b_layout.addLayout(b_text_box, 1)

        tdata = SvgIconHelper.get_theme_data()
        self.lbl_active_pill = QLabel(f"{_('Active')}: {_(tdata.get('name', ''))}")
        self.lbl_active_pill.setStyleSheet(f"""
            background: {tokens['highlight_bg']};
            border: 1px solid {tokens['accent']};
            border-radius: 8px;
            color: {tokens['accent']};
            font-size: 11.5px;
            font-weight: 700;
            padding: 4px 12px;
        """)
        b_layout.addWidget(self.lbl_active_pill, 0, Qt.AlignVCenter)
        layout.addWidget(self.banner)

        # -------------------------------------------------------------
        # Section 1: Vitre Icon Packs (Cards Showcase)
        # -------------------------------------------------------------
        self.sec_vitre = QLabel(_("Vitre Icon Themes"))
        self.sec_vitre.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_vitre)

        active_tid = SvgIconHelper.get_theme()

        for tid, tdata_item in SvgIconHelper.VITRE_THEMES.items():
            card = IconPackCard(tdata_item, is_active=(tid == active_tid), parent=self, theme=self.theme)
            card.selected.connect(self._select_icon_theme)
            self.pack_cards[tid] = card
            layout.addWidget(card)

        # -------------------------------------------------------------
        # Section 2: System Icon Themes (XDG)
        # -------------------------------------------------------------
        self.sec_sys = QLabel(_("System Icon Themes"))
        self.sec_sys.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 8px; background: transparent; border: none;")
        layout.addWidget(self.sec_sys)

        card_sys = SettingCard(theme=self.theme)
        self.card_sys = card_sys

        self.combo_sys = VitreSelectBox(theme=self.theme)
        self.combo_sys.addItem(_("Use Default Vitre Themes"), "none")

        installed = get_installed_system_icon_themes()
        sys_active_idx = 0

        for i, st in enumerate(installed):
            clean_name = st.get("clean_name") or st.get("raw_id") or st["name"].replace(" (Sistem)", "").replace(" (System)", "").strip()
            display_name = f"{clean_name} ({_('System')})"
            self.combo_sys.addItem(SvgIconHelper.icon("package", "#38bdf8", 16), display_name, st["id"])
            if st["id"] == active_tid:
                sys_active_idx = i + 1

        self.combo_sys.setCurrentIndex(sys_active_idx)
        self.combo_sys.currentIndexChanged.connect(self._on_sys_combo_changed)

        row_sys = SettingRow(
            _("Installed System Themes"),
            _("System icon packages under /usr/share/icons"),
            self.combo_sys,
            theme=self.theme
        )
        self.row_sys = row_sys
        card_sys.add_widget(row_sys)
        layout.addWidget(card_sys)

        # -------------------------------------------------------------
        # Section 3: Desktop Icon Preferences
        # -------------------------------------------------------------
        self.sec_dt = QLabel(_("Desktop & View Preferences"))
        self.sec_dt.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 8px; background: transparent; border: none;")
        layout.addWidget(self.sec_dt)

        card_dt = SettingCard(theme=self.theme)
        self.card_dt = card_dt

        # Desktop icon size combo
        self.combo_size = VitreSelectBox(theme=self.theme)
        self.combo_size.addItem(f"{_('Small')} (36px)", 36)
        self.combo_size.addItem(f"{_('Standard')} (44px)", 44)
        self.combo_size.addItem(f"{_('Large')} (56px)", 56)

        cur_size = config.get("desktop.iconSize", 44)
        size_idx = 0 if cur_size <= 36 else (2 if cur_size >= 56 else 1)
        self.combo_size.setCurrentIndex(size_idx)
        self.combo_size.currentIndexChanged.connect(self._on_icon_size_changed)

        row_size = SettingRow(_("Desktop Icon Size"), _("Pixel size of desktop icons"), self.combo_size, theme=self.theme)
        self.row_size = row_size
        card_dt.add_widget(row_size)
        card_dt.add_separator()

        # Show Home switch
        self.switch_home = ToggleSwitch(theme=self.theme)
        self.switch_home.setChecked(config.get("desktop.showHome", True))
        self.switch_home.toggled.connect(self._on_home_toggled)
        row_home = SettingRow(_("Home Folder Icon"), _("Show Home folder shortcut on desktop"), self.switch_home, theme=self.theme)
        self.row_home = row_home
        card_dt.add_widget(row_home)
        card_dt.add_separator()

        # Show Trash switch
        self.switch_trash = ToggleSwitch(theme=self.theme)
        self.switch_trash.setChecked(config.get("desktop.showTrash", True))
        self.switch_trash.toggled.connect(self._on_trash_toggled)
        row_trash = SettingRow(_("Trash Icon"), _("Show Trash shortcut on desktop"), self.switch_trash, theme=self.theme)
        self.row_trash = row_trash
        card_dt.add_widget(row_trash)

        layout.addWidget(card_dt)

    def _select_icon_theme(self, theme_id: str):
        """Applies chosen Vitre icon theme and updates UI."""
        SvgIconHelper.set_theme(theme_id)
        self._update_selection_indicators(theme_id)
        self._notify_shell_icon_theme(theme_id)

    def _on_sys_combo_changed(self, idx: int):
        target_id = self.combo_sys.itemData(idx)
        if target_id == "none":
            SvgIconHelper.set_theme("vitre-default")
            self._update_selection_indicators("vitre-default")
            self._notify_shell_icon_theme("vitre-default")
        elif target_id:
            SvgIconHelper.set_theme(target_id)
            self._update_selection_indicators(target_id)
            self._notify_shell_icon_theme(target_id)

    def _notify_shell_icon_theme(self, theme_id: str):
        """Notify shell process about icon theme change via IPC socket."""
        try:
            import socket
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect("/tmp/vitre-shell.sock")
            sock.sendall(f"ICON_THEME:{theme_id}\n".encode("utf-8"))
            sock.close()
        except Exception:
            pass

    def _on_icon_size_changed(self, idx: int):
        val = self.combo_size.itemData(idx)
        if val:
            config.set("desktop.iconSize", val)
            try:
                bus.emit("desktop_icon_size_changed", val)
            except Exception:
                pass

    def _on_home_toggled(self, val: bool):
        config.set("desktop.showHome", val)
        try:
            bus.emit("desktop_show_home_changed", val)
        except Exception:
            pass

    def _on_trash_toggled(self, val: bool):
        config.set("desktop.showTrash", val)
        try:
            bus.emit("desktop_show_trash_changed", val)
        except Exception:
            pass

    def _update_selection_indicators(self, active_tid: str):
        for tid, card in self.pack_cards.items():
            card.set_active(tid == active_tid)
        tdata = SvgIconHelper.get_theme_data(active_tid)
        if active_tid.startswith("system:"):
            raw = tdata.get("clean_name") or tdata.get("raw_name") or active_tid.replace("system:", "")
            tname = f"{raw} ({_('System')})"
        else:
            tname = _(tdata.get("name", active_tid))
        self.lbl_active_pill.setText(f"{_('Active')}: {tname}")
        if hasattr(self, "combo_sys"):
            self.combo_sys.blockSignals(True)
            if active_tid.startswith("system:"):
                matched = False
                for i in range(self.combo_sys.count()):
                    if self.combo_sys.itemData(i) == active_tid:
                        self.combo_sys.setCurrentIndex(i)
                        matched = True
                        break
                if not matched:
                    self.combo_sys.setCurrentIndex(0)
            else:
                self.combo_sys.setCurrentIndex(0)
            self.combo_sys.blockSignals(False)

    def _on_icon_theme_changed(self, theme_id: str):
        self._update_selection_indicators(theme_id)

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui(lang_code)

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def retranslate_ui(self, lang_code: str = None):
        """Retranslates all displayed text in-place without destroying layout or child widgets."""
        tokens = get_theme_tokens(self.theme)

        # 1. Hero Banner
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Icons & Icon Themes"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Customize theme preferences for desktop, file manager and dock."))

        # 2. Vitre Icon Themes Section & Cards
        if hasattr(self, "sec_vitre"):
            self.sec_vitre.setText(_("Vitre Icon Themes"))

        for card in self.pack_cards.values():
            if hasattr(card, "retranslate_ui"):
                card.retranslate_ui()

        # 3. System Themes Section
        if hasattr(self, "sec_sys"):
            self.sec_sys.setText(_("System Icon Themes"))

        if hasattr(self, "row_sys") and hasattr(self.row_sys, "title_lbl"):
            self.row_sys.title_lbl.setText(_("Installed System Themes"))
            if self.row_sys.desc_lbl:
                self.row_sys.desc_lbl.setText(_("System icon packages under /usr/share/icons"))

        if hasattr(self, "combo_sys"):
            self.combo_sys.blockSignals(True)
            self.combo_sys.setItemText(0, _("Use Default Vitre Themes"))
            installed = get_installed_system_icon_themes()
            for i, st in enumerate(installed):
                clean_name = st.get("clean_name") or st.get("raw_id") or st["name"].replace(" (Sistem)", "").replace(" (System)", "").strip()
                display_name = f"{clean_name} ({_('System')})"
                if i + 1 < self.combo_sys.count():
                    self.combo_sys.setItemText(i + 1, display_name)
            self.combo_sys.blockSignals(False)

        # 4. Desktop & View Preferences Section
        if hasattr(self, "sec_dt"):
            self.sec_dt.setText(_("Desktop & View Preferences"))

        if hasattr(self, "row_size") and hasattr(self.row_size, "title_lbl"):
            self.row_size.title_lbl.setText(_("Desktop Icon Size"))
            if self.row_size.desc_lbl:
                self.row_size.desc_lbl.setText(_("Pixel size of desktop icons"))

        if hasattr(self, "combo_size"):
            self.combo_size.blockSignals(True)
            self.combo_size.setItemText(0, f"{_('Small')} (36px)")
            self.combo_size.setItemText(1, f"{_('Standard')} (44px)")
            self.combo_size.setItemText(2, f"{_('Large')} (56px)")
            self.combo_size.blockSignals(False)

        if hasattr(self, "row_home") and hasattr(self.row_home, "title_lbl"):
            self.row_home.title_lbl.setText(_("Home Folder Icon"))
            if self.row_home.desc_lbl:
                self.row_home.desc_lbl.setText(_("Show Home folder shortcut on desktop"))

        if hasattr(self, "row_trash") and hasattr(self.row_trash, "title_lbl"):
            self.row_trash.title_lbl.setText(_("Trash Icon"))
            if self.row_trash.desc_lbl:
                self.row_trash.desc_lbl.setText(_("Show Trash shortcut on desktop"))

        # 5. Update active pill indicator
        active_tid = SvgIconHelper.get_theme()
        self._update_selection_indicators(active_tid)

    def update_theme(self, theme=None):
        """Updates theme tokens and stylesheets in-place without rebuilding the widget tree."""
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#iconsHeroBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("app", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "sec_vitre"):
            self.sec_vitre.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "sec_sys"):
            self.sec_sys.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 8px; background: transparent; border: none;")
        if hasattr(self, "sec_dt"):
            self.sec_dt.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 8px; background: transparent; border: none;")

        if hasattr(self, "card_sys"):
            self.card_sys.update_theme(self.theme)
        if hasattr(self, "card_dt"):
            self.card_dt.update_theme(self.theme)

        for card in self.pack_cards.values():
            card.theme = self.theme
            card.update_card_style()

        self._update_selection_indicators(SvgIconHelper.get_theme())

