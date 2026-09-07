"""
Vitre Settings - Icons & Icon Themes View (Simgeler & Simge Paketleri)
Provides selection of Vitre icon packs (Modern, Neon, Pastel), system icon themes,
and desktop icon preferences with instant live reactivity across the desktop shell.
"""

from pathlib import Path
from typing import Optional, List, Dict
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QSizePolicy
)
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QPixmap, QCursor, QColor, QPainter, QBrush, QPen

from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets import QVitreSelectBox
from src.vitre_settings.theme_helper import get_theme_tokens
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.qvitre.svgicons import SvgIconHelper, get_installed_system_icon_themes, hex_to_rgba
from src.vitre_shell.i18n import _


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
        self.setObjectName("iconPackCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._init_ui()

    def _init_ui(self):
        tokens = get_theme_tokens(self.theme)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # 1. Header row: Title + Badge + Selection indicator
        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(8)

        self.title_lbl = QLabel(self.theme_data["name"])
        self.title_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        hdr_row.addWidget(self.title_lbl)

        # Theme category badge
        badge_text = self.theme_data.get("badge", "Vitre")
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
        self.desc_lbl = QLabel(self.theme_data.get("description", ""))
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
        sc_layout = QHBoxLayout(self.showcase_box)
        sc_layout.setContentsMargins(12, 10, 12, 10)
        sc_layout.setSpacing(10)
        sc_layout.setAlignment(Qt.AlignCenter)

        # Icons to showcase with clear localized labels
        showcase_icons = [
            ("folder", _("Folder")),
            ("image", _("Image")),
            ("video", _("Video")),
            ("volume_high", _("Audio")),
            ("package", _("Archive")),
            ("file_code", _("Code")),
            ("terminal", _("Terminal")),
        ]

        for icon_name, tooltip in showcase_icons:
            col_box = QVBoxLayout()
            col_box.setSpacing(5)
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
            t_layout = QVBoxLayout(tile)
            t_layout.setContentsMargins(0, 0, 0, 0)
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

        layout.addWidget(self.showcase_box)
        self.update_card_style()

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

    def _init_ui(self):
        tokens = get_theme_tokens(self.theme)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 24)
        layout.setSpacing(16)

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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("app", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        b_text_box = QVBoxLayout()
        b_text_box.setSpacing(2)
        self.title_lbl = QLabel("Simgeler & Simge Paketleri")
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        self.sub_lbl = QLabel("Masaüstü, dosya yöneticisi ve dock için tema tercihlerini özelleştirin.")
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        b_text_box.addWidget(self.title_lbl)
        b_text_box.addWidget(self.sub_lbl)
        b_layout.addLayout(b_text_box, 1)

        self.lbl_active_pill = QLabel(f"Aktif: {SvgIconHelper.get_theme_data()['name']}")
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
        sec_vitre = QLabel("Vitre Simge Paketleri")
        sec_vitre.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(sec_vitre)

        active_tid = SvgIconHelper.get_theme()

        for tid, tdata in SvgIconHelper.VITRE_THEMES.items():
            card = IconPackCard(tdata, is_active=(tid == active_tid), parent=self, theme=self.theme)
            card.selected.connect(self._select_icon_theme)
            self.pack_cards[tid] = card
            layout.addWidget(card)

        # -------------------------------------------------------------
        # Section 2: System Icon Themes (XDG)
        # -------------------------------------------------------------
        sec_sys = QLabel("Sistem Simge Paketleri")
        sec_sys.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 8px; background: transparent; border: none;")
        layout.addWidget(sec_sys)

        card_sys = SettingCard(theme=self.theme)

        self.combo_sys = QVitreSelectBox(theme=self.theme)
        self.combo_sys.addItem("Varsayılan Vitre Temaları Kullanılsın", "none")

        installed = get_installed_system_icon_themes()
        sys_active_idx = 0

        for i, st in enumerate(installed):
            self.combo_sys.addItem(SvgIconHelper.icon("package", "#38bdf8", 16), st["name"], st["id"])
            if st["id"] == active_tid:
                sys_active_idx = i + 1

        self.combo_sys.setCurrentIndex(sys_active_idx)
        self.combo_sys.currentIndexChanged.connect(self._on_sys_combo_changed)

        row_sys = SettingRow(
            "Yüklü Sistem Temaları",
            "Linux /usr/share/icons altındaki sistem simge paketleri",
            self.combo_sys,
            theme=self.theme
        )
        card_sys.add_widget(row_sys)
        layout.addWidget(card_sys)

        # -------------------------------------------------------------
        # Section 3: Desktop Icon Preferences
        # -------------------------------------------------------------
        sec_dt = QLabel("Masaüstü ve Görünüm Tercihleri")
        sec_dt.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 8px; background: transparent; border: none;")
        layout.addWidget(sec_dt)

        card_dt = SettingCard(theme=self.theme)

        # Desktop icon size combo
        self.combo_size = QVitreSelectBox(theme=self.theme)
        self.combo_size.addItem("Küçük (36px)", 36)
        self.combo_size.addItem("Standart (44px)", 44)
        self.combo_size.addItem("Büyük (56px)", 56)

        cur_size = config.get("desktop.iconSize", 44)
        size_idx = 0 if cur_size <= 36 else (2 if cur_size >= 56 else 1)
        self.combo_size.setCurrentIndex(size_idx)
        self.combo_size.currentIndexChanged.connect(self._on_icon_size_changed)

        row_size = SettingRow("Masaüstü Simge Boyutu", "Masaüstündeki simgelerin piksel büyüklüğü", self.combo_size, theme=self.theme)
        card_dt.add_widget(row_size)
        card_dt.add_separator()

        # Show Home switch
        self.switch_home = ToggleSwitch(theme=self.theme)
        self.switch_home.setChecked(config.get("desktop.showHome", True))
        self.switch_home.toggled.connect(self._on_home_toggled)
        row_home = SettingRow("Ev Klasörü Simgesi", "Masaüstünde Ev klasörü kısayolunu göster", self.switch_home, theme=self.theme)
        card_dt.add_widget(row_home)
        card_dt.add_separator()

        # Show Trash switch
        self.switch_trash = ToggleSwitch(theme=self.theme)
        self.switch_trash.setChecked(config.get("desktop.showTrash", True))
        self.switch_trash.toggled.connect(self._on_trash_toggled)
        row_trash = SettingRow("Çöp Kutusu Simgesi", "Masaüstünde Çöp Kutusu kısayolunu göster", self.switch_trash, theme=self.theme)
        card_dt.add_widget(row_trash)

        layout.addWidget(card_dt)

    def _select_icon_theme(self, theme_id: str):
        """Applies chosen Vitre icon theme and updates UI."""
        SvgIconHelper.set_theme(theme_id)
        self._update_selection_indicators(theme_id)

    def _on_sys_combo_changed(self, idx: int):
        target_id = self.combo_sys.itemData(idx)
        if target_id == "none":
            SvgIconHelper.set_theme("vitre-default")
            self._update_selection_indicators("vitre-default")
        elif target_id:
            SvgIconHelper.set_theme(target_id)
            self._update_selection_indicators(target_id)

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
        tname = tdata.get("name", active_tid)
        self.lbl_active_pill.setText(f"Aktif: {tname}")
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

    def update_theme(self, theme=None):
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
            self.lbl_active_pill.setStyleSheet(f"""
                background: {tokens['highlight_bg']};
                border: 1px solid {tokens['accent']};
                border-radius: 8px;
                color: {tokens['accent']};
                font-size: 11.5px;
                font-weight: 700;
                padding: 4px 12px;
            """)
        for card in self.pack_cards.values():
            card.theme = theme
            card.update_card_style()
