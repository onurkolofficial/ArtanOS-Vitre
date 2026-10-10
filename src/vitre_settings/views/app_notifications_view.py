"""
Vitre Settings - Application Notifications Management View (Uygulama Bildirimleri)
Allows toggling desktop notifications on/off per installed application.
"""

from typing import Optional, List, Dict
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QCursor

from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.theme_helper import get_theme_tokens
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.services.notifications import notification_service
from src.vitre_shell.core.config import config
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class AppNotificationRow(QWidget):
    """
    List item representing an application with its icon, name, category,
    and an interactive ToggleSwitch for enabling/disabling notifications.
    """
    toggled = Signal(dict, bool)

    def __init__(self, app: dict, is_enabled: bool = True, theme=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.is_enabled = is_enabled
        self.setObjectName("appNotificationRow")
        self.setFixedHeight(56)
        self.setCursor(Qt.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(12)

        # App Icon
        icon_src = app.get("icon", "") or app.get("exec", "") or "application-x-executable"
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(36, 36)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_src, "#38bdf8", 30))
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        # Text Column
        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        text_col.setContentsMargins(0, 0, 0, 0)

        app_name = app.get("name", _("Application"))
        self.name_lbl = QLabel(app_name, self)
        self.name_lbl.setStyleSheet("font-size: 13.5px; font-weight: 600; background: transparent; border: none;")
        self.name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_col.addWidget(self.name_lbl)

        cat_key = app.get("category_key") or "Utilities"
        sub_text = app.get("comment", "") or _(cat_key) or app.get("id", "")
        self.sub_lbl = QLabel(sub_text, self)
        self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent; border: none;")
        self.sub_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_col.addWidget(self.sub_lbl)
        layout.addLayout(text_col, 1)

        # Toggle Switch
        self.switch = ToggleSwitch(checked=self.is_enabled, theme=self.theme, parent=self)
        self.switch.toggled.connect(self._on_switch_toggled)
        layout.addWidget(self.switch)

        self.update_theme(self.theme)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pt = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if not self.switch.geometry().contains(pt):
                self.switch.toggle()
            event.accept()
            return
        super().mousePressEvent(event)

    def _on_switch_toggled(self, checked: bool):
        self.is_enabled = checked
        self.toggled.emit(self.app, checked)

    def set_enabled_state(self, enabled: bool):
        self.is_enabled = enabled
        self.switch.setChecked(enabled, animate=False)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.name_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.sub_lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_muted']}; background: transparent; border: none;")
        self.switch.update_theme(self.theme)

        bg_hover = "rgba(255, 255, 255, 0.05)" if not tokens["is_light"] else "rgba(0, 0, 0, 0.03)"
        self.setStyleSheet(f"""
            QWidget#appNotificationRow {{
                background: transparent;
                border-radius: 8px;
            }}
            QWidget#appNotificationRow:hover {{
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


class AppNotificationsView(QWidget):
    """
    Settings view for configuring application notification permissions.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("appNotificationsView")
        self._filter_mode = "all"  # all, allowed, blocked
        self._app_rows: List[AppNotificationRow] = []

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

    def _get_clean_app_id(self, app: dict) -> str:
        app_id = (app.get("id") or "").replace(".desktop", "").strip().lower()
        if not app_id and app.get("exec"):
            app_id = app.get("exec").split()[0].lower()
        return app_id

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)

        # 1. Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("appNotifBanner")
        self.banner.setStyleSheet(f"""
            QFrame#appNotifBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("bell", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)
        info_col.setContentsMargins(0, 0, 0, 0)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title_row.setContentsMargins(0, 0, 0, 0)

        self.title_lbl = QLabel(_("App Notifications"))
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

        self.sub_lbl = QLabel(_("Manage which applications are allowed to send desktop notifications"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)

        b_layout.addLayout(info_col, 1)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Master Global Notification Card
        self.sec_global = QLabel(_("Global Desktop Notifications"))
        self.sec_global.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_global)

        self.card_global = SettingCard(theme=self.theme)
        is_global_enabled = config.get("notifications.enabled", True)
        self.sw_global = ToggleSwitch(checked=bool(is_global_enabled), theme=self.theme)
        self.sw_global.toggled.connect(self._on_global_notif_toggled)
        self.row_global = SettingRow(
            _("Global Desktop Notifications"),
            _("Enable or disable all desktop notification popups system-wide"),
            widget=self.sw_global
        )
        self.card_global.add_widget(self.row_global)
        layout.addWidget(self.card_global)

        # 3. Application List Section Header
        self.sec_apps = QLabel(_("Installed Applications"))
        self.sec_apps.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_apps)

        # Search Box
        self.search_input = QLineEdit()
        self.search_input.setObjectName("notifSearchInput")
        self.search_input.setFixedHeight(36)
        self.search_input.setPlaceholderText(_("Search applications…"))
        self.search_input.addAction(SvgIconHelper.fixed_icon("search", "#94a3b8", 14), QLineEdit.LeadingPosition)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        layout.addWidget(self.search_input)

        # Filter Chips Bar
        chips_layout = QHBoxLayout()
        chips_layout.setSpacing(8)

        self.chip_all = QPushButton(_("All ({n})").format(n=0))
        self.chip_all.setObjectName("appFilterChip")
        self.chip_all.setFixedHeight(28)
        self.chip_all.setCursor(Qt.PointingHandCursor)
        self.chip_all.setProperty("active", True)
        self.chip_all.clicked.connect(lambda: self._set_filter_mode("all"))
        chips_layout.addWidget(self.chip_all)

        self.chip_allowed = QPushButton(_("Allowed ({n})").format(n=0))
        self.chip_allowed.setObjectName("appFilterChip")
        self.chip_allowed.setFixedHeight(28)
        self.chip_allowed.setCursor(Qt.PointingHandCursor)
        self.chip_allowed.setProperty("active", False)
        self.chip_allowed.clicked.connect(lambda: self._set_filter_mode("allowed"))
        chips_layout.addWidget(self.chip_allowed)

        self.chip_blocked = QPushButton(_("Blocked ({n})").format(n=0))
        self.chip_blocked.setObjectName("appFilterChip")
        self.chip_blocked.setFixedHeight(28)
        self.chip_blocked.setCursor(Qt.PointingHandCursor)
        self.chip_blocked.setProperty("active", False)
        self.chip_blocked.clicked.connect(lambda: self._set_filter_mode("blocked"))
        chips_layout.addWidget(self.chip_blocked)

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

    def _on_global_notif_toggled(self, checked: bool):
        config.set("notifications.enabled", checked)
        bus.emit("notifications_global_toggled", checked)

    def _set_filter_mode(self, mode: str):
        self._filter_mode = mode
        for chip, m in [(self.chip_all, "all"), (self.chip_allowed, "allowed"), (self.chip_blocked, "blocked")]:
            chip.setProperty("active", (m == mode))
            chip.style().unpolish(chip)
            chip.style().polish(chip)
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
            is_enabled = row.is_enabled

            matches_query = (not query) or (query in name or query in exec_cmd or query in cat or query in app_id)

            matches_filter = True
            if self._filter_mode == "allowed":
                matches_filter = is_enabled
            elif self._filter_mode == "blocked":
                matches_filter = not is_enabled

            show_item = matches_query and matches_filter
            row.setVisible(show_item)
            if show_item:
                visible_count += 1

        self.empty_lbl.setVisible(visible_count == 0)

    def refresh_apps_list(self):
        all_apps = apps_manager.get_all_apps(include_disabled=True)
        app_notifs_cfg = config.get("notifications.apps", {})

        for row in self._app_rows:
            row.setParent(None)
            row.deleteLater()
        self._app_rows.clear()

        allowed_count = 0
        blocked_count = 0

        for app in all_apps:
            clean_id = self._get_clean_app_id(app)
            # Default to enabled (True) unless explicitly set to False
            is_enabled = bool(app_notifs_cfg.get(clean_id, True))
            if is_enabled:
                allowed_count += 1
            else:
                blocked_count += 1

            row = AppNotificationRow(app, is_enabled=is_enabled, theme=self.theme, parent=self)
            row.toggled.connect(self._on_app_toggled)
            self.list_layout.addWidget(row)
            self._app_rows.append(row)

        total_count = len(all_apps)
        self.count_badge.setText(str(total_count))
        self.chip_all.setText(_("All ({n})").format(n=total_count))
        self.chip_allowed.setText(_("Allowed ({n})").format(n=allowed_count))
        self.chip_blocked.setText(_("Blocked ({n})").format(n=blocked_count))

        self._apply_filter()

    def _on_app_toggled(self, app: dict, checked: bool):
        clean_id = self._get_clean_app_id(app)
        app_notifs_cfg = dict(config.get("notifications.apps", {}))
        app_notifs_cfg[clean_id] = checked
        config.set("notifications.apps", app_notifs_cfg)

        # Harmonize with app permissions
        config.set(f"permissions.apps.{clean_id}.notifications", checked)

        # Notify bus
        bus.emit("app_notifications_changed", {"app_id": clean_id, "enabled": checked})

        # Update chip counts
        allowed_count = sum(1 for r in self._app_rows if r.is_enabled)
        blocked_count = sum(1 for r in self._app_rows if not r.is_enabled)
        self.chip_allowed.setText(_("Allowed ({n})").format(n=allowed_count))
        self.chip_blocked.setText(_("Blocked ({n})").format(n=blocked_count))

    def highlight_or_filter_app(self, app_id: str):
        """Sets the search input to filter down to the target application immediately."""
        clean_id = app_id.replace(".desktop", "").strip().lower()
        self.search_input.setText(clean_id)
        self._set_filter_mode("all")

    def retranslate_ui(self):
        tokens = get_theme_tokens(self.theme)
        self.title_lbl.setText(_("App Notifications"))
        self.sub_lbl.setText(_("Manage which applications are allowed to send desktop notifications"))
        self.sec_global.setText(_("Global Desktop Notifications"))
        self.row_global.set_title(_("Global Desktop Notifications"))
        self.row_global.set_description(_("Enable or disable all desktop notification popups system-wide"))
        self.sec_apps.setText(_("Installed Applications"))
        self.search_input.setPlaceholderText(_("Search applications…"))

        total_count = len(self._app_rows)
        allowed_count = sum(1 for r in self._app_rows if r.is_enabled)
        blocked_count = sum(1 for r in self._app_rows if not r.is_enabled)
        self.chip_all.setText(_("All ({n})").format(n=total_count))
        self.chip_allowed.setText(_("Allowed ({n})").format(n=allowed_count))
        self.chip_blocked.setText(_("Blocked ({n})").format(n=blocked_count))
        self.empty_lbl.setText(_("No applications found"))

        for row in self._app_rows:
            row.retranslate_ui()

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
            QWidget#appNotificationsView {{
                background: transparent;
            }}
            QLineEdit#notifSearchInput {{
                background: {tokens.get('input_bg', 'rgba(0,0,0,0.25)')};
                border: 1px solid {tokens.get('input_border', 'rgba(255,255,255,0.12)')};
                border-radius: 8px;
                padding: 6px 10px 6px 8px;
                color: {text_color};
                placeholder-text-color: {muted_color};
                font-size: 13px;
            }}
            QLineEdit#notifSearchInput:focus {{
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
        """)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#appNotifBanner {{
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
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("bell", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "sec_global"):
            self.sec_global.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        if hasattr(self, "sec_apps"):
            self.sec_apps.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        if hasattr(self, "empty_lbl"):
            self.empty_lbl.setStyleSheet(f"font-size: 13px; color: {tokens['text_muted']}; padding: 30px; background: transparent; border: none;")

        if hasattr(self, "card_global"):
            self.card_global.update_theme(self.theme)
        if hasattr(self, "list_card"):
            self.list_card.update_theme(self.theme)
        if hasattr(self, "sw_global"):
            self.sw_global.update_theme(self.theme)

        for row in self._app_rows:
            row.update_theme(self.theme)
