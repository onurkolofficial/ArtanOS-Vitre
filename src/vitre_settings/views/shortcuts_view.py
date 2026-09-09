"""
Vitre Settings - Shortcuts View (Kısayollar)
Comprehensive list of system, window management, workspace, and media shortcuts
with interactive live filtering, category pills, and tactile key badges.
"""

from typing import List, Tuple, Dict, Any, Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QLineEdit, QPushButton, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont, QCursor

from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


class KeyBadge(QFrame):
    """
    Tactile keyboard key chip widget resembling a physical keycap.
    """
    def __init__(self, key_text: str, theme=None, parent=None):
        super().__init__(parent)
        self.key_text = key_text
        self.theme = theme
        self.setObjectName("keyBadge")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(0)

        self.lbl = QLabel(key_text)
        self.lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl)

        self.update_theme(theme)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.08)"
        border = "rgba(0, 0, 0, 0.15)" if is_light else "rgba(255, 255, 255, 0.18)"
        bottom_border = "rgba(0, 0, 0, 0.28)" if is_light else "rgba(0, 0, 0, 0.50)"
        text_col = tokens["text_main"]

        self.setStyleSheet(f"""
            QFrame#keyBadge {{
                background: {bg};
                border: 1px solid {border};
                border-bottom: 2px solid {bottom_border};
                border-radius: 6px;
                min-height: 22px;
            }}
            QFrame#keyBadge:hover {{
                background: {tokens['card_hover_bg']};
                border-color: {tokens['accent']};
            }}
        """)
        self.lbl.setStyleSheet(f"""
            QLabel {{
                color: {text_col};
                font-family: 'JetBrains Mono', 'Consolas', 'Segoe UI', monospace, sans-serif;
                font-size: 11px;
                font-weight: 700;
                background: transparent;
                border: none;
            }}
        """)


class KeyComboWidget(QWidget):
    """
    Renders a key sequence or multiple alternative combinations (e.g. 'Super' or 'Super + Space').
    """
    def __init__(self, combos: List[List[str]], theme=None, parent=None):
        super().__init__(parent)
        self.combos = combos
        self.theme = theme
        self._badges: List[KeyBadge] = []
        self._separators: List[QLabel] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        for combo_idx, combo in enumerate(combos):
            if combo_idx > 0:
                # "or" separator between alternative shortcuts
                sep_or = QLabel(_("or"))
                sep_or.setStyleSheet("font-size: 11px; font-weight: 500; opacity: 0.6; background: transparent;")
                self._separators.append(sep_or)
                layout.addWidget(sep_or)

            for key_idx, key in enumerate(combo):
                if key_idx > 0:
                    plus_lbl = QLabel("+")
                    plus_lbl.setStyleSheet("font-size: 11px; font-weight: 700; opacity: 0.6; background: transparent;")
                    self._separators.append(plus_lbl)
                    layout.addWidget(plus_lbl)

                badge = KeyBadge(key, theme=self.theme, parent=self)
                self._badges.append(badge)
                layout.addWidget(badge)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        for badge in self._badges:
            badge.update_theme(self.theme)
        for sep in self._separators:
            sep.setStyleSheet(f"color: {tokens['text_secondary']}; font-size: 11px; font-weight: 600; background: transparent; border: none;")


class ShortcutsView(QWidget):
    """
    Full shortcuts gallery with search bar and category filters.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("shortcutsView")
        self._active_category = "all"
        self._category_buttons: Dict[str, QPushButton] = {}
        self._section_cards: Dict[str, SettingCard] = {}
        self._shortcut_rows: List[Tuple[str, SettingRow, str]] = []  # (category_id, row, search_text)
        self._init_ui()

    def _get_shortcuts_data(self) -> List[Dict[str, Any]]:
        """Definitions of all system shortcuts grouped by category."""
        return [
            {
                "category_id": "system",
                "category_title": _("System & Desktop"),
                "category_icon": "layout",
                "items": [
                    {
                        "title": _("App Launcher / Start Menu"),
                        "description": _("Opens or closes the application launcher and search"),
                        "combos": [["Super"], ["Super", "Space"]],
                        "keywords": "launcher başlatıcı ara search start app menu"
                    },
                    {
                        "title": _("Lock Screen"),
                        "description": _("Locks the current user session"),
                        "combos": [["Super", "L"]],
                        "keywords": "lock kilit kilitle oturum"
                    },
                    {
                        "title": _("Open Settings"),
                        "description": _("Opens Artan Linux Control Center"),
                        "combos": [["Super", "I"]],
                        "keywords": "settings ayarlar kontrol merkezi"
                    },
                    {
                        "title": _("Terminal"),
                        "description": _("Launches a new terminal window"),
                        "combos": [["Ctrl", "Alt", "T"]],
                        "keywords": "terminal konsol bash shell uçbirim"
                    },
                    {
                        "title": _("Show Desktop"),
                        "description": _("Minimizes or restores all open windows"),
                        "combos": [["Super", "D"]],
                        "keywords": "desktop masaüstü göster pencereleri küçült hide windows"
                    },
                    {
                        "title": _("Take Screenshot"),
                        "description": _("Launches the screenshot capture tool"),
                        "combos": [["PrintScreen"]],
                        "keywords": "screenshot ekran görüntüsü yakala print capture"
                    },
                    {
                        "title": _("Delete Desktop Item"),
                        "description": _("Deletes the selected desktop shortcut with confirmation"),
                        "combos": [["Delete"]],
                        "keywords": "delete sil masaüstü kısayol kaldır"
                    },
                ]
            },
            {
                "category_id": "windows",
                "category_title": _("Windows & Navigation"),
                "category_icon": "display",
                "items": [
                    {
                        "title": _("Close Window"),
                        "description": _("Closes the currently active application window"),
                        "combos": [["Alt", "F4"]],
                        "keywords": "close kapat pencere pencereyi kapat quit"
                    },
                    {
                        "title": _("Cycle Open Windows"),
                        "description": _("Switches focus between active windows"),
                        "combos": [["Alt", "Tab"]],
                        "keywords": "switch tab geçiş pencereler arası task switch"
                    },
                    {
                        "title": _("Maximize / Restore"),
                        "description": _("Double-click titlebar to toggle maximize or restore window"),
                        "combos": [[_("Double Click (Titlebar)")]],
                        "keywords": "maximize kapla büyüt restore çift tık başlık"
                    },
                    {
                        "title": _("Window Context Menu"),
                        "description": _("Right-click titlebar to move to workspace, minimize, or close"),
                        "combos": [[_("Right Click (Titlebar)")]],
                        "keywords": "right click sağ tık menü taşı çalışma alanı bağlam menüsü"
                    },
                ]
            },
            {
                "category_id": "workspaces",
                "category_title": _("Workspaces & Desktops"),
                "category_icon": "layers",
                "items": [
                    {
                        "title": _("Switch to Workspace 1"),
                        "description": _("Switches directly to workspace 1"),
                        "combos": [["Super", "1"]],
                        "keywords": "workspace 1 çalışma alanı alan 1 birinci alan"
                    },
                    {
                        "title": _("Switch to Workspace 2"),
                        "description": _("Switches directly to workspace 2"),
                        "combos": [["Super", "2"]],
                        "keywords": "workspace 2 çalışma alanı alan 2 ikinci alan"
                    },
                    {
                        "title": _("Switch to Workspace 3"),
                        "description": _("Switches directly to workspace 3"),
                        "combos": [["Super", "3"]],
                        "keywords": "workspace 3 çalışma alanı alan 3 üçüncü alan"
                    },
                    {
                        "title": _("Switch to Workspace 4"),
                        "description": _("Switches directly to workspace 4"),
                        "combos": [["Super", "4"]],
                        "keywords": "workspace 4 çalışma alanı alan 4 dördüncü alan"
                    },
                    {
                        "title": _("Previous Workspace"),
                        "description": _("Switches to the previous virtual workspace"),
                        "combos": [["Ctrl", "Alt", "←"]],
                        "keywords": "prev previous önceki çalışma alanı sol sol ok"
                    },
                    {
                        "title": _("Next Workspace"),
                        "description": _("Switches to the next virtual workspace"),
                        "combos": [["Ctrl", "Alt", "→"]],
                        "keywords": "next sonraki çalışma alanı sağ sağ ok"
                    },
                    {
                        "title": _("Move Window to Workspace"),
                        "description": _("Right-click window titlebar and select 'Move to Workspace'"),
                        "combos": [[_("Titlebar Right Click → Move")]],
                        "keywords": "move taşı çalışma alanına taşı başka alana gönder"
                    },
                ]
            },
            {
                "category_id": "sound",
                "category_title": _("Sound & Media"),
                "category_icon": "volume_high",
                "items": [
                    {
                        "title": _("Volume Up"),
                        "description": _("Increases audio volume and displays on-screen indicator"),
                        "combos": [[_("Volume Up")]],
                        "keywords": "volume ses artır yükselt volumeup"
                    },
                    {
                        "title": _("Volume Down"),
                        "description": _("Decreases audio volume and displays on-screen indicator"),
                        "combos": [[_("Volume Down")]],
                        "keywords": "volume ses azalt düşür volumedown"
                    },
                    {
                        "title": _("Mute Audio"),
                        "description": _("Mutes or unmutes audio output"),
                        "combos": [[_("Volume Mute")]],
                        "keywords": "mute sessiz sesi kapat aç mute"
                    },
                ]
            },
            {
                "category_id": "brightness",
                "category_title": _("Display & Brightness"),
                "category_icon": "sun",
                "items": [
                    {
                        "title": _("Brightness Up"),
                        "description": _("Increases display brightness with on-screen indicator"),
                        "combos": [[_("Brightness Up")]],
                        "keywords": "brightness parlaklık artır ekran ışığı monbrightnessup"
                    },
                    {
                        "title": _("Brightness Down"),
                        "description": _("Decreases display brightness with on-screen indicator"),
                        "combos": [[_("Brightness Down")]],
                        "keywords": "brightness parlaklık azalt ekran ışığı monbrightnessdown"
                    },
                ]
            },
        ]

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        self._shortcut_rows.clear()
        self._section_cards.clear()
        self._category_buttons.clear()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        tokens = get_theme_tokens(self.theme)

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("shortcutsBanner")
        self.banner.setStyleSheet(f"""
            QFrame#shortcutsBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("keyboard", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Shortcuts"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.desc_lbl = QLabel(_("Sistem ve masaüstü klavye kısayolları, pencereler ve çalışma alanları"))
        self.desc_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.desc_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)

        layout.addWidget(self.banner)

        # 2. In-view Search Bar & Category Filter Pills
        controls_layout = QVBoxLayout()
        controls_layout.setSpacing(10)

        # Search bar
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(_("Search shortcuts (e.g. Super, Terminal, Workspace)…"))
        self.search_input.textChanged.connect(self._on_search_text_changed)
        self.search_action = self.search_input.addAction(
            SvgIconHelper.fixed_icon("search", "#94a3b8", 14),
            QLineEdit.LeadingPosition
        )
        self.search_action.setVisible(True)
        controls_layout.addWidget(self.search_input)

        # Category Filter Pills
        pills_layout = QHBoxLayout()
        pills_layout.setSpacing(8)

        categories = [
            ("all", _("All")),
            ("system", _("System & Desktop")),
            ("windows", _("Windows & Navigation")),
            ("workspaces", _("Workspaces & Desktops")),
            ("sound", _("Sound & Media")),
            ("brightness", _("Display & Brightness")),
        ]

        for cat_id, cat_name in categories:
            btn = QPushButton(cat_name)
            btn.setObjectName("filterPill")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, cid=cat_id: self._set_category_filter(cid))
            self._category_buttons[cat_id] = btn
            pills_layout.addWidget(btn)

        pills_layout.addStretch(1)
        controls_layout.addLayout(pills_layout)
        layout.addLayout(controls_layout)

        # 3. Shortcut Category Cards
        sections_data = self._get_shortcuts_data()
        for sec in sections_data:
            sec_id = sec["category_id"]
            sec_title = sec["category_title"]
            sec_icon = sec.get("category_icon", "keyboard")
            items = sec["items"]

            card = SettingCard(theme=self.theme)
            card.setObjectName(f"shortcutCard_{sec_id}")

            # Section Card Title
            card_title_layout = QHBoxLayout()
            card_title_layout.setSpacing(8)

            icon_lbl = QLabel()
            icon_lbl.setFixedSize(18, 18)
            icon_lbl.setObjectName("secIcon")
            icon_lbl.setProperty("icon_name", sec_icon)
            card_title_layout.addWidget(icon_lbl)

            card_lbl = QLabel(sec_title)
            card_lbl.setObjectName("secTitle")
            card_lbl.setStyleSheet("font-size: 14px; font-weight: 700; background: transparent; border: none;")
            card_title_layout.addWidget(card_lbl)
            card_title_layout.addStretch(1)

            card.add_widget(QWidget())
            # Replace placeholder widget layout
            w = card._layout.itemAt(card._layout.count() - 1).widget()
            w.setLayout(card_title_layout)

            card.add_separator()

            for item_idx, item in enumerate(items):
                title = item["title"]
                desc = item["description"]
                combos = item["combos"]
                keywords = item.get("keywords", "")

                combo_widget = KeyComboWidget(combos, theme=self.theme)
                row = SettingRow(title, desc, control=combo_widget, theme=self.theme)
                card.add_widget(row)

                full_search_text = f"{title} {desc} {keywords} {' '.join([' '.join(c) for c in combos])}".lower()
                self._shortcut_rows.append((sec_id, row, full_search_text))

                if item_idx < len(items) - 1:
                    card.add_separator()

            self._section_cards[sec_id] = card
            layout.addWidget(card)

        # No results feedback label
        self.no_results_lbl = QLabel(_("No matching shortcuts found."))
        self.no_results_lbl.setAlignment(Qt.AlignCenter)
        self.no_results_lbl.hide()
        layout.addWidget(self.no_results_lbl)

        layout.addStretch(1)
        self.update_theme(self.theme)
        self._update_pills_ui()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#shortcutsBanner {{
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
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("keyboard", tokens['banner_icon_fg'], 26))
        if hasattr(self, "title_lbl"):
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        if hasattr(self, "desc_lbl"):
            self.desc_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        # Search bar styling
        if hasattr(self, "search_input"):
            is_light = (tokens.get("window_bg") == "#f4f4f5" or getattr(getattr(self, "theme", None), "mode", "dark") == "light")
            placeholder_col = "#475569" if is_light else "rgba(255, 255, 255, 0.40)"
            icon_col = "#475569" if is_light else "#94a3b8"
            if hasattr(self, "search_action") and self.search_action:
                self.search_action.setIcon(SvgIconHelper.fixed_icon("search", icon_col, 14))
            self.search_input.setStyleSheet(f"""
                QLineEdit {{
                    background: {tokens['input_bg']};
                    border: 1px solid {tokens['input_border']};
                    border-radius: 8px;
                    padding: 8px 12px 8px 6px;
                    font-size: 13px;
                    color: {tokens['text_main']};
                    placeholder-text-color: {placeholder_col};
                }}
                QLineEdit:focus {{
                    border-color: {tokens['accent']};
                    background: {tokens['input_bg']};
                }}
            """)

        # Filter Pills styling
        pill_bg = tokens["card_bg"]
        pill_border = tokens["card_border"]
        pill_fg = tokens["text_secondary"]
        active_bg = tokens["sidebar_btn_active_bg"]
        active_border = tokens["sidebar_btn_active_border"]
        active_fg = tokens["sidebar_btn_active_fg"]

        pill_qss = f"""
            QPushButton#filterPill {{
                background: {pill_bg};
                border: 1px solid {pill_border};
                border-radius: 14px;
                padding: 4px 12px;
                font-size: 12px;
                font-weight: 500;
                color: {pill_fg};
            }}
            QPushButton#filterPill:hover {{
                background: {tokens['card_hover_bg']};
                color: {active_fg};
            }}
            QPushButton#filterPill[active="true"] {{
                background: {active_bg};
                border: 1px solid {active_border};
                color: {active_fg};
                font-weight: 700;
            }}
        """
        for btn in self._category_buttons.values():
            btn.setStyleSheet(pill_qss)

        # Update cards and section icons
        for card in self._section_cards.values():
            card.update_theme(self.theme)
            for icon_lbl in card.findChildren(QLabel, "secIcon"):
                icon_name = icon_lbl.property("icon_name") or "keyboard"
                icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, tokens["accent"], 18))
            for title_lbl in card.findChildren(QLabel, "secTitle"):
                title_lbl.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")

        # No results styling
        if hasattr(self, "no_results_lbl"):
            self.no_results_lbl.setStyleSheet(f"font-size: 13px; color: {tokens['text_muted']}; padding: 30px; background: transparent; border: none;")

        self._update_pills_ui()

    def _set_category_filter(self, cat_id: str):
        self._active_category = cat_id
        self._update_pills_ui()
        self._filter_shortcuts()

    def _update_pills_ui(self):
        for cid, btn in self._category_buttons.items():
            is_active = (cid == self._active_category)
            btn.setProperty("active", is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_search_text_changed(self, text: str):
        self._filter_shortcuts()

    def _filter_shortcuts(self):
        query = self.search_input.text().strip().lower() if hasattr(self, "search_input") else ""
        selected_cat = self._active_category

        card_visible_count: Dict[str, int] = {cid: 0 for cid in self._section_cards.keys()}

        for cat_id, row, search_text in self._shortcut_rows:
            cat_match = (selected_cat == "all" or cat_id == selected_cat)
            text_match = (not query or query in search_text)
            should_show = cat_match and text_match
            row.setVisible(should_show)
            if should_show:
                card_visible_count[cat_id] = card_visible_count.get(cat_id, 0) + 1

        total_visible = 0
        for cat_id, card in self._section_cards.items():
            count = card_visible_count.get(cat_id, 0)
            card.setVisible(count > 0)
            total_visible += count

        if hasattr(self, "no_results_lbl"):
            self.no_results_lbl.setVisible(total_visible == 0)

    def retranslate_ui(self):
        """Retranslates all text on language change."""
        self._init_ui()


__all__ = ["ShortcutsView", "KeyBadge", "KeyComboWidget"]
