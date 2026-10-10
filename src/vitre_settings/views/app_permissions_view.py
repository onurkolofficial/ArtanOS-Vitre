"""
Vitre Settings - Application Permissions Management View (Uygulama İzinleri)
Master-detail application permission management:
- Master list of applications with permission summaries and live search.
- Detail screen per application with toggle switches for Camera, Microphone,
  Location, Notifications, Files/Storage, Network, Audio, and Background Tray.
"""

from typing import Optional, List, Dict, Any
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QScrollArea, QStackedWidget, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QCursor

from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.theme_helper import get_theme_tokens
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


# Canonical permissions definitions
PERMISSIONS_DEFINITIONS = [
    {
        "key": "camera",
        "category": "hardware",
        "icon": "camera",
        "title_key": "Camera",
        "desc_key": "Allow application to capture video and access camera hardware",
        "default": False,
    },
    {
        "key": "microphone",
        "category": "hardware",
        "icon": "mic",
        "title_key": "Microphone",
        "desc_key": "Allow application to record audio from microphones and input devices",
        "default": False,
    },
    {
        "key": "location",
        "category": "hardware",
        "icon": "pin",
        "title_key": "Location",
        "desc_key": "Allow application to determine physical device geolocation",
        "default": False,
    },
    {
        "key": "notifications",
        "category": "system",
        "icon": "bell",
        "title_key": "Notifications",
        "desc_key": "Allow application to post desktop notifications and sound alerts",
        "default": True,
    },
    {
        "key": "files",
        "category": "system",
        "icon": "file_text",
        "title_key": "Files & Storage",
        "desc_key": "Allow read and write access to personal documents, downloads, and media files",
        "default": True,
    },
    {
        "key": "network",
        "category": "system",
        "icon": "network",
        "title_key": "Network & Internet",
        "desc_key": "Allow application to connect to local network and internet services",
        "default": True,
    },
    {
        "key": "audio",
        "category": "system",
        "icon": "audio",
        "title_key": "Audio Playback",
        "desc_key": "Allow application to output sound to speakers and headphones via PipeWire",
        "default": True,
    },
    {
        "key": "background",
        "category": "system",
        "icon": "sliders",
        "title_key": "Background Execution & Tray",
        "desc_key": "Allow application to stay active in system tray when closed",
        "default": True,
    },
]


class AppPermissionListItemRow(QWidget):
    """
    List item in master view with icon, app name, category,
    active permissions badge, and navigation chevron.
    """
    clicked = Signal(dict)

    def __init__(self, app: dict, active_perm_count: int, total_perm_count: int, theme=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.active_perm_count = active_perm_count
        self.total_perm_count = total_perm_count
        self.setObjectName("appPermissionListItemRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(56)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(12)

        # App Icon
        icon_src = app.get("icon", "") or app.get("exec", "") or "application-x-executable"
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(36, 36)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_src, "#38bdf8", 30))
        layout.addWidget(self.icon_lbl)

        # Text Column
        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        text_col.setContentsMargins(0, 0, 0, 0)

        app_name = app.get("name", _("Application"))
        self.name_lbl = QLabel(app_name, self)
        self.name_lbl.setStyleSheet("font-size: 13.5px; font-weight: 600; background: transparent; border: none;")
        text_col.addWidget(self.name_lbl)

        cat_key = app.get("category_key") or "Utilities"
        sub_text = app.get("comment", "") or _(cat_key) or app.get("id", "")
        self.sub_lbl = QLabel(sub_text, self)
        self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent; border: none;")
        text_col.addWidget(self.sub_lbl)
        layout.addLayout(text_col, 1)

        # Active Permissions Count Pill
        self.badge_count = QLabel(self)
        self.update_count_text()
        self.badge_count.setStyleSheet(
            "font-size: 10.5px; font-weight: 700; color: #38bdf8; "
            "background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        layout.addWidget(self.badge_count)

        # Chevron Arrow
        self.chevron = QLabel(self)
        self.chevron.setFixedSize(14, 14)
        self.chevron.setPixmap(SvgIconHelper.pixmap("chevron_right", "#94a3b8", 12))
        layout.addWidget(self.chevron)

        self.update_theme(self.theme)

    def update_count_text(self):
        self.badge_count.setText(f"● {self.active_perm_count}/{self.total_perm_count}")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.app)
        super().mousePressEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.name_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.sub_lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_muted']}; background: transparent; border: none;")

        bg_hover = "rgba(255, 255, 255, 0.05)" if not tokens["is_light"] else "rgba(0, 0, 0, 0.03)"
        self.setStyleSheet(f"""
            QWidget#appPermissionListItemRow {{
                background: transparent;
                border-radius: 8px;
            }}
            QWidget#appPermissionListItemRow:hover {{
                background: {bg_hover};
            }}
        """)

    def retranslate_ui(self):
        app_name = self.app.get("name", _("Application"))
        app_id = self.app.get("id", "").replace(".desktop", "").strip()
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
            "vitre-mail": _("Vitre Mail"),
        }
        if app_id in system_app_names:
            app_name = system_app_names[app_id]
        self.name_lbl.setText(app_name)

        cat_key = self.app.get("category_key") or "Utilities"
        sub_text = self.app.get("comment", "") or _(cat_key) or self.app.get("id", "")
        self.sub_lbl.setText(sub_text)


class PermissionItemRow(QWidget):
    """
    Row in detail page displaying a permission with its icon, title, description,
    and interactive ToggleSwitch.
    """
    toggled = Signal(str, bool)  # perm_key, is_checked

    def __init__(self, perm_def: dict, is_checked: bool, theme=None, parent=None):
        super().__init__(parent)
        self.perm_def = perm_def
        self.theme = theme
        self.is_checked = is_checked

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        # Icon box
        self.icon_box = QLabel(self)
        self.icon_box.setFixedSize(32, 32)
        self.icon_box.setAlignment(Qt.AlignCenter)
        self.icon_box.setStyleSheet("background: rgba(56, 189, 248, 0.12); border-radius: 8px; border: none;")
        self.icon_box.setPixmap(SvgIconHelper.pixmap(perm_def["icon"], "#38bdf8", 16))
        layout.addWidget(self.icon_box)

        # Text column
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.title_lbl = QLabel(_(perm_def["title_key"]), self)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; background: transparent; border: none;")
        text_col.addWidget(self.title_lbl)

        self.desc_lbl = QLabel(_(perm_def["desc_key"]), self)
        self.desc_lbl.setStyleSheet("font-size: 11px; background: transparent; border: none;")
        self.desc_lbl.setWordWrap(True)
        text_col.addWidget(self.desc_lbl)
        layout.addLayout(text_col, 1)

        # Switch
        self.switch = ToggleSwitch(checked=is_checked, theme=self.theme, parent=self)
        self.switch.toggled.connect(self._on_switch_toggled)
        layout.addWidget(self.switch)

        self.update_theme(self.theme)

    def _on_switch_toggled(self, checked: bool):
        self.is_checked = checked
        self.toggled.emit(self.perm_def["key"], checked)

    def set_checked(self, checked: bool, animate: bool = True):
        self.is_checked = checked
        self.switch.setChecked(checked, animate=animate)

    def retranslate_ui(self):
        self.title_lbl.setText(_(self.perm_def["title_key"]))
        self.desc_lbl.setText(_(self.perm_def["desc_key"]))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.desc_lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_muted']}; background: transparent; border: none;")
        self.switch.update_theme(self.theme)


class AppPermissionsView(QWidget):
    """
    Settings view for managing system and hardware permissions per application.
    Implements a master-detail workflow with instant state persistence.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("appPermissionsView")
        self.current_app: Optional[dict] = None
        self._app_rows: List[AppPermissionListItemRow] = []
        self._filter_mode = "all"
        self._saved_list_scroll_pos = 0

        self._init_ui()
        self.refresh_apps_list()
        self.update_theme(self.theme)

        try:
            vl_subscribe(self._on_language_changed)
            self.destroyed.connect(lambda: vl_unsubscribe(self._on_language_changed))
        except Exception:
            pass

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui()

    def _get_parent_scroll_area(self) -> Optional[QScrollArea]:
        p = self.parent()
        while p:
            if isinstance(p, QScrollArea):
                return p
            p = p.parent()
        return None

    def _get_clean_app_id(self, app: dict) -> str:
        app_id = (app.get("id") or "").replace(".desktop", "").strip().lower()
        if not app_id and app.get("exec"):
            app_id = app.get("exec").split()[0].lower()
        return app_id

    def _get_app_permissions(self, clean_id: str) -> Dict[str, bool]:
        saved_perms = config.get(f"permissions.apps.{clean_id}", {})
        result = {}
        for p in PERMISSIONS_DEFINITIONS:
            k = p["key"]
            if k in saved_perms:
                result[k] = bool(saved_perms[k])
            else:
                result[k] = bool(p["default"])
        # Cross-sync notifications
        if "notifications" in saved_perms:
            result["notifications"] = bool(saved_perms["notifications"])
        else:
            notif_cfg = config.get("notifications.apps", {})
            if clean_id in notif_cfg:
                result["notifications"] = bool(notif_cfg[clean_id])
        return result

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.stack = QStackedWidget(self)
        main_layout.addWidget(self.stack)

        # Page 0: Master List
        self.page_list = QWidget()
        self._init_list_page()
        self.stack.addWidget(self.page_list)

        # Page 1: Detail View
        self.page_detail = QWidget()
        self._init_detail_page()
        self.stack.addWidget(self.page_detail)

        self.stack.setCurrentIndex(0)
        self.update_theme(self.theme)

    # -----------------------------------------------------------------------
    # PAGE 0: MASTER LIST
    # -----------------------------------------------------------------------
    def _init_list_page(self):
        layout = QVBoxLayout(self.page_list)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("appPermBanner")
        self.banner.setStyleSheet(f"""
            QFrame#appPermBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("shield", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)
        info_col.setContentsMargins(0, 0, 0, 0)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title_row.setContentsMargins(0, 0, 0, 0)

        self.title_lbl = QLabel(_("App Permissions"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        title_row.addWidget(self.title_lbl, 0, Qt.AlignVCenter)

        self.count_badge = QLabel("0")
        self.count_badge.setFixedHeight(22)
        self.count_badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.count_badge.setAlignment(Qt.AlignCenter)
        self.count_badge.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #38bdf8; "
            "background: rgba(56, 189, 248, 0.14); border: 1px solid rgba(56, 189, 248, 0.28); "
            "border-radius: 11px; padding: 0 10px;"
        )
        title_row.addWidget(self.count_badge, 0, Qt.AlignVCenter)
        title_row.addStretch(1)
        info_col.addLayout(title_row)

        self.sub_lbl = QLabel(_("Control access permissions for system resources and hardware per application"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)

        b_layout.addLayout(info_col, 1)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Section Title
        self.sec_apps = QLabel(_("Installed Applications"))
        self.sec_apps.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_apps)

        # 3. Search Box & Filter Chips
        self.search_input = QLineEdit()
        self.search_input.setObjectName("permSearchInput")
        self.search_input.setFixedHeight(36)
        self.search_input.setPlaceholderText(_("Search applications…"))
        self.search_input.addAction(SvgIconHelper.fixed_icon("search", "#94a3b8", 14), QLineEdit.LeadingPosition)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        layout.addWidget(self.search_input)

        chips_layout = QHBoxLayout()
        chips_layout.setSpacing(8)

        self.chip_all = QPushButton(_("All ({n})").format(n=0))
        self.chip_all.setObjectName("appFilterChip")
        self.chip_all.setFixedHeight(28)
        self.chip_all.setCursor(Qt.PointingHandCursor)
        self.chip_all.setProperty("active", True)
        self.chip_all.clicked.connect(lambda: self._set_filter_mode("all"))
        chips_layout.addWidget(self.chip_all)

        self.chip_special = QPushButton(_("Special Permissions ({n})").format(n=0))
        self.chip_special.setObjectName("appFilterChip")
        self.chip_special.setFixedHeight(28)
        self.chip_special.setCursor(Qt.PointingHandCursor)
        self.chip_special.setProperty("active", False)
        self.chip_special.clicked.connect(lambda: self._set_filter_mode("special"))
        chips_layout.addWidget(self.chip_special)

        chips_layout.addStretch(1)
        layout.addLayout(chips_layout)

        # 4. List Card Container
        self.list_card = SettingCard(theme=self.theme)
        self.list_layout = QVBoxLayout()
        self.list_layout.setContentsMargins(4, 4, 4, 4)
        self.list_layout.setSpacing(2)
        self.list_card.add_widget(QWidget())
        self.list_card.layout().addLayout(self.list_layout)
        layout.addWidget(self.list_card)

        # Empty State
        self.empty_lbl = QLabel(_("No applications found"))
        self.empty_lbl.setAlignment(Qt.AlignCenter)
        self.empty_lbl.setStyleSheet(f"font-size: 13px; color: {tokens['text_muted']}; padding: 30px; background: transparent; border: none;")
        self.empty_lbl.setVisible(False)
        self.list_layout.addWidget(self.empty_lbl)

        layout.addStretch(1)

    # -----------------------------------------------------------------------
    # PAGE 1: DETAIL VIEW
    # -----------------------------------------------------------------------
    def _init_detail_page(self):
        layout = QVBoxLayout(self.page_detail)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)

        # 1. Back Button
        self.btn_back = QPushButton(f"← {_('App Permissions')}")
        self.btn_back.setObjectName("appDetailBackBtn")
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setFixedHeight(32)
        self.btn_back.clicked.connect(self._back_to_list)
        layout.addWidget(self.btn_back, 0, Qt.AlignLeft)

        # 2. Hero Banner Card
        self.detail_banner = SettingCard(theme=self.theme)
        b_layout = QVBoxLayout()
        b_layout.setContentsMargins(8, 8, 8, 8)
        b_layout.setSpacing(14)

        top_info = QHBoxLayout()
        top_info.setSpacing(14)

        self.d_icon_box = QLabel()
        self.d_icon_box.setFixedSize(56, 56)
        self.d_icon_box.setAlignment(Qt.AlignCenter)
        self.d_icon_box.setStyleSheet("background: rgba(56, 189, 248, 0.12); border: 1.2px solid rgba(56, 189, 248, 0.28); border-radius: 12px;")
        top_info.addWidget(self.d_icon_box)

        name_box = QVBoxLayout()
        name_box.setSpacing(2)
        self.d_name = QLabel()
        self.d_name.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        name_box.addWidget(self.d_name)

        self.d_id = QLabel()
        self.d_id.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_muted']}; font-family: monospace; background: transparent; border: none;")
        name_box.addWidget(self.d_id)

        # Badges Row
        self.d_badges_layout = QHBoxLayout()
        self.d_badges_layout.setSpacing(6)

        self.d_badge_system = QLabel()
        self.d_badge_system.setText(_("System Application"))
        self.d_badge_system.setStyleSheet(
            "font-size: 10.5px; font-weight: 600; color: #38bdf8; "
            "background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.d_badges_layout.addWidget(self.d_badge_system)

        self.d_badge_count = QLabel()
        self.d_badge_count.setStyleSheet(
            "font-size: 10.5px; font-weight: 700; color: #4ade80; "
            "background: rgba(74, 222, 128, 0.12); border: 1px solid rgba(74, 222, 128, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.d_badges_layout.addWidget(self.d_badge_count)
        self.d_badges_layout.addStretch(1)

        name_box.addLayout(self.d_badges_layout)
        top_info.addLayout(name_box, 1)
        b_layout.addLayout(top_info)

        # Quick Actions Row
        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)

        self.btn_allow_all = QPushButton(_("Allow All"))
        self.btn_allow_all.setObjectName("appDetailActionBtn")
        self.btn_allow_all.setCursor(Qt.PointingHandCursor)
        self.btn_allow_all.setFixedHeight(34)
        self.btn_allow_all.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                color: #ffffff;
                border: 1px solid rgba(56, 189, 248, 0.6);
                border-radius: 8px;
                padding: 0 16px;
                font-weight: 600;
                font-size: 12.5px;
            }
            QPushButton:hover {
                background: #0369a1;
            }
        """)
        self.btn_allow_all.clicked.connect(self._action_allow_all)
        actions_row.addWidget(self.btn_allow_all)

        self.btn_reset_defaults = QPushButton(_("Reset to Defaults"))
        self.btn_reset_defaults.setObjectName("appDetailActionBtn")
        self.btn_reset_defaults.setCursor(Qt.PointingHandCursor)
        self.btn_reset_defaults.setFixedHeight(34)
        self.btn_reset_defaults.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #e2e8f0;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 0 16px;
                font-weight: 600;
                font-size: 12.5px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """)
        self.btn_reset_defaults.clicked.connect(self._action_reset_defaults)
        actions_row.addWidget(self.btn_reset_defaults)

        actions_row.addStretch(1)
        b_layout.addLayout(actions_row)

        self.detail_banner.add_widget(QWidget())
        self.detail_banner.layout().addLayout(b_layout)
        layout.addWidget(self.detail_banner)

        # 3. Hardware & Privacy Permissions Section
        self.sec_hardware = QLabel(_("Hardware & Privacy Permissions"))
        self.sec_hardware.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_hardware)

        self.card_hardware = SettingCard(theme=self.theme)
        self._hardware_rows: Dict[str, PermissionItemRow] = {}
        for p in [p for p in PERMISSIONS_DEFINITIONS if p["category"] == "hardware"]:
            row = PermissionItemRow(p, is_checked=p["default"], theme=self.theme)
            row.toggled.connect(self._on_permission_toggled)
            self._hardware_rows[p["key"]] = row
            if self.card_hardware.widget_count > 0:
                self.card_hardware.add_separator()
            self.card_hardware.add_widget(row)
        layout.addWidget(self.card_hardware)

        # 4. System & Resource Permissions Section
        self.sec_system = QLabel(_("System & Resource Permissions"))
        self.sec_system.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_system)

        self.card_system = SettingCard(theme=self.theme)
        self._system_rows: Dict[str, PermissionItemRow] = {}
        for p in [p for p in PERMISSIONS_DEFINITIONS if p["category"] == "system"]:
            row = PermissionItemRow(p, is_checked=p["default"], theme=self.theme)
            row.toggled.connect(self._on_permission_toggled)
            self._system_rows[p["key"]] = row
            if self.card_system.widget_count > 0:
                self.card_system.add_separator()
            self.card_system.add_widget(row)
        layout.addWidget(self.card_system)

        layout.addStretch(1)

    def _set_filter_mode(self, mode: str):
        self._filter_mode = mode
        self.chip_all.setProperty("active", (mode == "all"))
        self.chip_special.setProperty("active", (mode == "special"))
        self.chip_all.style().unpolish(self.chip_all)
        self.chip_all.style().polish(self.chip_all)
        self.chip_special.style().unpolish(self.chip_special)
        self.chip_special.style().polish(self.chip_special)
        self._apply_filter()

    def _on_search_text_changed(self, text: str):
        self._apply_filter()

    def _apply_filter(self):
        query = self.search_input.text().strip().lower()
        visible_count = 0

        for row in self._app_rows:
            app = row.app
            name = app.get("name", "").lower()
            exec_cmd = app.get("exec", "").lower()
            cat = app.get("category_display", "").lower()
            app_id = app.get("id", "").lower()

            matches_query = (not query) or (query in name or query in exec_cmd or query in cat or query in app_id)

            matches_filter = True
            if self._filter_mode == "special":
                # Special = has camera, mic, or location enabled
                clean_id = self._get_clean_app_id(app)
                perms = self._get_app_permissions(clean_id)
                matches_filter = bool(perms.get("camera") or perms.get("microphone") or perms.get("location"))

            show_item = matches_query and matches_filter
            row.setVisible(show_item)
            if show_item:
                visible_count += 1

        self.empty_lbl.setVisible(visible_count == 0)

    def refresh_apps_list(self):
        all_apps = apps_manager.get_all_apps(include_disabled=True)
        total_perms = len(PERMISSIONS_DEFINITIONS)

        for row in self._app_rows:
            row.setParent(None)
            row.deleteLater()
        self._app_rows.clear()

        special_count = 0

        for app in all_apps:
            clean_id = self._get_clean_app_id(app)
            perms = self._get_app_permissions(clean_id)
            active_count = sum(1 for v in perms.values() if v)
            if perms.get("camera") or perms.get("microphone") or perms.get("location"):
                special_count += 1

            row = AppPermissionListItemRow(
                app=app,
                active_perm_count=active_count,
                total_perm_count=total_perms,
                theme=self.theme,
                parent=self
            )
            row.clicked.connect(self._open_app_detail)
            self.list_layout.addWidget(row)
            self._app_rows.append(row)

        total_count = len(all_apps)
        self.count_badge.setText(str(total_count))
        self.chip_all.setText(_("All ({n})").format(n=total_count))
        self.chip_special.setText(_("Special Permissions ({n})").format(n=special_count))

        self._apply_filter()

    def _open_app_detail(self, app: dict):
        scroll_area = self._get_parent_scroll_area()
        if scroll_area:
            self._saved_list_scroll_pos = scroll_area.verticalScrollBar().value()
        self.current_app = app
        self._populate_detail_view(app)
        self.stack.setCurrentIndex(1)
        if scroll_area:
            scroll_area.verticalScrollBar().setValue(0)
            QTimer.singleShot(0, lambda: scroll_area.verticalScrollBar().setValue(0) if self.stack.currentIndex() == 1 else None)
            QTimer.singleShot(50, lambda: scroll_area.verticalScrollBar().setValue(0) if self.stack.currentIndex() == 1 else None)

    def open_app_by_id(self, target_id: str) -> bool:
        """Finds an application and immediately opens its permissions detail view."""
        if not target_id:
            return False
        self._saved_list_scroll_pos = 0
        target_clean = target_id.lower().replace(".desktop", "").strip()
        all_apps = apps_manager.get_all_apps(include_disabled=True)

        for app in all_apps:
            cur_id = (app.get("id") or "").lower().replace(".desktop", "").strip()
            if target_clean == cur_id or target_id.lower() == (app.get("id") or "").lower():
                self._open_app_detail(app)
                return True

        for app in all_apps:
            cur_exec = (app.get("exec") or "").lower()
            if target_clean == cur_exec or target_clean in cur_exec.split():
                self._open_app_detail(app)
                return True

        return False

    def _back_to_list(self):
        self.stack.setCurrentIndex(0)
        # Update row active count in master list
        if self.current_app:
            clean_id = self._get_clean_app_id(self.current_app)
            perms = self._get_app_permissions(clean_id)
            active_count = sum(1 for v in perms.values() if v)
            for row in self._app_rows:
                if self._get_clean_app_id(row.app) == clean_id:
                    row.active_perm_count = active_count
                    row.update_count_text()
                    break

        scroll_area = self._get_parent_scroll_area()
        if scroll_area and hasattr(self, "_saved_list_scroll_pos"):
            target_pos = self._saved_list_scroll_pos
            scroll_area.verticalScrollBar().setValue(target_pos)
            QTimer.singleShot(0, lambda: scroll_area.verticalScrollBar().setValue(target_pos) if self.stack.currentIndex() == 0 else None)
            QTimer.singleShot(50, lambda: scroll_area.verticalScrollBar().setValue(target_pos) if self.stack.currentIndex() == 0 else None)

    def _populate_detail_view(self, app: dict):
        clean_id = self._get_clean_app_id(app)
        app_name = app.get("name", _("Application"))
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
            "vitre-mail": _("Vitre Mail"),
        }
        if clean_id in system_app_names:
            app_name = system_app_names[clean_id]

        self.d_name.setText(app_name)
        self.d_id.setText(f"{clean_id} • {app.get('id', '')}")
        icon_src = app.get("icon", "") or app.get("exec", "") or "application-x-executable"
        self.d_icon_box.setPixmap(SvgIconHelper.pixmap(icon_src, "#38bdf8", 42))

        is_system = app.get("is_system", False) or clean_id.startswith("vitre-")
        self.d_badge_system.setVisible(is_system)

        perms = self._get_app_permissions(clean_id)
        for k, row in self._hardware_rows.items():
            row.set_checked(bool(perms.get(k, False)), animate=False)

        for k, row in self._system_rows.items():
            row.set_checked(bool(perms.get(k, True)), animate=False)

        self._update_detail_badge_count()

    def _update_detail_badge_count(self):
        if not self.current_app:
            return
        clean_id = self._get_clean_app_id(self.current_app)
        perms = self._get_app_permissions(clean_id)
        active_count = sum(1 for v in perms.values() if v)
        total_count = len(PERMISSIONS_DEFINITIONS)
        self.d_badge_count.setText(f"● {active_count}/{total_count} {_('Active')}")

    def _on_permission_toggled(self, perm_key: str, is_checked: bool):
        if not self.current_app:
            return
        clean_id = self._get_clean_app_id(self.current_app)
        config.set(f"permissions.apps.{clean_id}.{perm_key}", is_checked)

        if perm_key == "notifications":
            app_notifs_cfg = dict(config.get("notifications.apps", {}))
            app_notifs_cfg[clean_id] = is_checked
            config.set("notifications.apps", app_notifs_cfg)
            bus.emit("app_notifications_changed", {"app_id": clean_id, "enabled": is_checked})

        self._update_detail_badge_count()

    def _action_allow_all(self):
        if not self.current_app:
            return
        clean_id = self._get_clean_app_id(self.current_app)
        for p in PERMISSIONS_DEFINITIONS:
            k = p["key"]
            config.set(f"permissions.apps.{clean_id}.{k}", True)
            if k == "notifications":
                app_notifs_cfg = dict(config.get("notifications.apps", {}))
                app_notifs_cfg[clean_id] = True
                config.set("notifications.apps", app_notifs_cfg)
                bus.emit("app_notifications_changed", {"app_id": clean_id, "enabled": True})

        for row in list(self._hardware_rows.values()) + list(self._system_rows.values()):
            row.set_checked(True, animate=True)

        self._update_detail_badge_count()

    def _action_reset_defaults(self):
        if not self.current_app:
            return
        clean_id = self._get_clean_app_id(self.current_app)
        for p in PERMISSIONS_DEFINITIONS:
            k = p["key"]
            def_val = bool(p["default"])
            config.set(f"permissions.apps.{clean_id}.{k}", def_val)
            if k == "notifications":
                app_notifs_cfg = dict(config.get("notifications.apps", {}))
                app_notifs_cfg[clean_id] = def_val
                config.set("notifications.apps", app_notifs_cfg)
                bus.emit("app_notifications_changed", {"app_id": clean_id, "enabled": def_val})

        for row in self._hardware_rows.values():
            row.set_checked(row.perm_def["default"], animate=True)

        for row in self._system_rows.values():
            row.set_checked(row.perm_def["default"], animate=True)

        self._update_detail_badge_count()

    def retranslate_ui(self):
        tokens = get_theme_tokens(self.theme)
        self.btn_back.setText(f"← {_('App Permissions')}")
        self.title_lbl.setText(_("App Permissions"))
        self.sub_lbl.setText(_("Control access permissions for system resources and hardware per application"))
        self.sec_apps.setText(_("Installed Applications"))
        self.search_input.setPlaceholderText(_("Search applications…"))

        total_count = len(self._app_rows)
        special_count = sum(1 for r in self._app_rows if bool(self._get_app_permissions(self._get_clean_app_id(r.app)).get("camera") or self._get_app_permissions(self._get_clean_app_id(r.app)).get("microphone") or self._get_app_permissions(self._get_clean_app_id(r.app)).get("location")))
        self.chip_all.setText(_("All ({n})").format(n=total_count))
        self.chip_special.setText(_("Special Permissions ({n})").format(n=special_count))
        self.empty_lbl.setText(_("No applications found"))

        self.btn_allow_all.setText(_("Allow All"))
        self.btn_reset_defaults.setText(_("Reset to Defaults"))
        self.sec_hardware.setText(_("Hardware & Privacy Permissions"))
        self.sec_system.setText(_("System & Resource Permissions"))

        for row in self._app_rows:
            row.retranslate_ui()

        for row in list(self._hardware_rows.values()) + list(self._system_rows.values()):
            row.retranslate_ui()

        self._update_detail_badge_count()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens.get("is_light", False)
        text_color = tokens.get("text_main", "#ffffff")
        muted_color = tokens.get("text_muted", "#94a3b8")
        btn_bg = tokens.get("btn_bg", "rgba(255, 255, 255, 0.08)")
        btn_border = tokens.get("btn_border", "rgba(255, 255, 255, 0.14)")
        btn_hover = "rgba(255, 255, 255, 0.14)" if not is_light else "rgba(0, 0, 0, 0.06)"
        chip_active_bg = "#38bdf8" if not is_light else "#0284c7"

        self.setStyleSheet(f"""
            QWidget#appPermissionsView {{
                background: transparent;
            }}
            QLineEdit#permSearchInput {{
                background: {tokens.get('input_bg', 'rgba(0,0,0,0.25)')};
                border: 1px solid {tokens.get('input_border', 'rgba(255,255,255,0.12)')};
                border-radius: 8px;
                padding: 6px 10px 6px 8px;
                color: {text_color};
                placeholder-text-color: {muted_color};
                font-size: 13px;
            }}
            QLineEdit#permSearchInput:focus {{
                border-color: #38bdf8;
            }}
            QPushButton#appFilterChip {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 14px;
                color: {muted_color};
                font-size: 11.5px;
                font-weight: 600;
                padding: 4px 12px;
            }}
            QPushButton#appFilterChip:hover {{
                background: {btn_hover};
                color: {text_color};
            }}
            QPushButton#appFilterChip[active="true"] {{
                background: {chip_active_bg};
                color: #ffffff;
                border-color: {chip_active_bg};
            }}
            QPushButton#appDetailBackBtn {{
                background: transparent;
                border: none;
                color: #38bdf8;
                font-size: 13px;
                font-weight: 700;
                padding: 2px 6px;
            }}
            QPushButton#appDetailBackBtn:hover {{
                color: #7dd3fc;
            }}
            QPushButton#appDetailActionBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 8px;
                color: {text_color};
                font-weight: 600;
                font-size: 12px;
                padding: 0 14px;
            }}
            QPushButton#appDetailActionBtn:hover {{
                background: {btn_hover};
            }}
        """)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#appPermBanner {{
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
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("shield", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "sec_apps"):
            self.sec_apps.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        if hasattr(self, "empty_lbl"):
            self.empty_lbl.setStyleSheet(f"font-size: 13px; color: {tokens['text_muted']}; padding: 30px; background: transparent; border: none;")
        if hasattr(self, "sec_hardware"):
            self.sec_hardware.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        if hasattr(self, "sec_system"):
            self.sec_system.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")

        if hasattr(self, "list_card"):
            self.list_card.update_theme(self.theme)
        if hasattr(self, "detail_banner"):
            self.detail_banner.update_theme(self.theme)
        if hasattr(self, "card_hardware"):
            self.card_hardware.update_theme(self.theme)
        if hasattr(self, "card_system"):
            self.card_system.update_theme(self.theme)

        for row in self._app_rows:
            row.update_theme(self.theme)

        for row in list(self._hardware_rows.values()) + list(self._system_rows.values()):
            row.update_theme(self.theme)
