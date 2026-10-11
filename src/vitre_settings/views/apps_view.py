"""
Vitre Settings - Applications Management View (Uygulamalar)
Provides master-detail application management:
- Master list with live search, status filters (All, Running, Disabled), and process badges.
- Detail screen with app information, storage usage calculation, cache/data cleanup,
  running process detection, and force-stop process termination.
"""

import os
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QScrollArea, QStackedWidget, QSizePolicy, QApplication
)
from PySide6.QtCore import Qt, Signal, QSize, QTimer
from PySide6.QtGui import QCursor, QFont

from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.alert import QVitreAlert
from src.vitre_shell.qvitre.scroll import enable_drag_scroll
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


def _format_bytes(val: int) -> str:
    """Formats bytes to human-readable string."""
    if val <= 0:
        return "0 B"
    if val < 1024:
        return f"{val} B"
    elif val < 1024 * 1024:
        return f"{val / 1024:.1f} KB"
    elif val < 1024 * 1024 * 1024:
        return f"{val / (1024 * 1024):.1f} MB"
    else:
        return f"{val / (1024 * 1024 * 1024):.2f} GB"


class AppListItemRow(QWidget):
    """
    Interactive application list item with icon, name, category, status pill, and chevron.
    """
    clicked = Signal(dict)

    def __init__(self, app: dict, theme=None, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("appListItemRow")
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

        # Status Badges
        self.badge_box = QHBoxLayout()
        self.badge_box.setSpacing(6)
        self.badge_box.setContentsMargins(0, 0, 0, 0)

        # Running Badge
        self.badge_running = QLabel(self)
        self.badge_running.setText(f"● {_('Running')}")
        self.badge_running.setStyleSheet(
            "font-size: 10.5px; font-weight: 700; color: #4ade80; "
            "background: rgba(74, 222, 128, 0.12); border: 1px solid rgba(74, 222, 128, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.badge_running.setVisible(False)
        self.badge_box.addWidget(self.badge_running)

        # Disabled Badge
        self.badge_disabled = QLabel(self)
        self.badge_disabled.setText(_("Disabled"))
        self.badge_disabled.setStyleSheet(
            "font-size: 10.5px; font-weight: 700; color: #fbbf24; "
            "background: rgba(251, 191, 36, 0.12); border: 1px solid rgba(251, 191, 36, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.badge_disabled.setVisible(bool(app.get("is_disabled", False)))
        self.badge_box.addWidget(self.badge_disabled)

        layout.addLayout(self.badge_box)

        # Chevron Arrow
        self.chevron = QLabel(self)
        self.chevron.setFixedSize(14, 14)
        self.chevron.setPixmap(SvgIconHelper.pixmap("chevron_right", "#94a3b8", 12))
        layout.addWidget(self.chevron)

        self.update_theme(self.theme)

    def retranslate_ui(self):
        """Retranslates row labels and badges."""
        app_name = self.app.get("name", _("Application"))
        app_id = self.app.get("id", "").replace(".desktop", "").strip()
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
        }
        if app_id in system_app_names:
            app_name = system_app_names[app_id]
        self.name_lbl.setText(app_name)

        cat_key = self.app.get("category_key") or "Utilities"
        comment = self.app.get("comment", "")
        system_app_comments = {
            "vitre-files": _("Manage, search, and organize files and folders"),
            "vitre-terminal": _("Modern and tabbed Artan Linux terminal emulator"),
            "vitre-settings": _("System, desktop, network, and hardware control center"),
            "vitre-store": _("Application package installer and store"),
        }
        if app_id in system_app_comments:
            comment = system_app_comments[app_id]

        sub_text = comment or _(cat_key) or self.app.get("id", "")
        self.sub_lbl.setText(sub_text)

        self.badge_running.setText(f"● {_('Running')}")
        self.badge_disabled.setText(_("Disabled"))

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        is_light = tokens.get("is_light", False)
        text_color = tokens.get("text_main", "#ffffff")
        muted_color = tokens.get("text_muted", "#94a3b8")
        hover_bg = tokens.get("hover_bg", "rgba(255,255,255,0.06)")

        self.name_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 600; color: {text_color}; background: transparent; border: none;")
        self.sub_lbl.setStyleSheet(f"font-size: 11px; color: {muted_color}; background: transparent; border: none;")
        self.setStyleSheet(f"""
            QWidget#appListItemRow {{
                background: transparent;
                border-radius: 8px;
            }}
            QWidget#appListItemRow:hover {{
                background: {hover_bg};
            }}
        """)

    def set_running_state(self, is_running: bool):
        self.badge_running.setVisible(is_running)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.app)
            event.accept()
            return
        super().mousePressEvent(event)


class AppsView(QWidget):
    """
    Settings Applications View:
    - Page 0: Master Application List with Search & Filtering
    - Page 1: Application Details with Storage Info, Data Clear, and Process Controls
    """
    navigate_to_notifications = Signal(str)
    navigate_to_permissions = Signal(str)

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("appsView")
        self.current_app = None
        self._app_rows = []
        self._filter_mode = "all"  # 'all', 'running', 'disabled'
        self._saved_list_scroll_pos = 0

        self._init_ui()
        self.refresh_apps_list()

        try:
            vl_subscribe(self._on_language_changed)
            self.destroyed.connect(lambda: vl_unsubscribe(self._on_language_changed))
        except Exception:
            pass

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui()

    def _get_parent_scroll_area(self) -> Optional[QScrollArea]:
        """Traverses widget hierarchy to find the enclosing QScrollArea."""
        p = self.parent()
        while p:
            if isinstance(p, QScrollArea):
                return p
            p = p.parent()
        return None

    def _is_local_app(self, app: dict) -> bool:
        """Determines if the application is a built-in / native ArtanOS Vitre application."""
        if not app:
            return False
        app_id = (app.get("id") or "").lower()
        clean_id = app_id.replace(".desktop", "").strip()
        exec_cmd = (app.get("exec") or "").lower().strip()
        if (
            clean_id.startswith("vitre-")
            or exec_cmd.startswith("vitre-")
            or app.get("is_system", False)
            or clean_id in {
                "vitre-settings", "vitre-files", "vitre-terminal", "vitre-store",
                "vitre-sysman", "vitre-diskman", "vitre-photos", "vitre-notepad", "vitre-videos",
                "vitre-calc", "vitre-calculator", "vitre-archive", "vitre-clock", "vitre-camera", "vitre-screcorder", "vitre-scsaver",
                "vitre-drivers", "vitre-welcome"
            }
        ):
            return True
        return False

    def _is_core_system(self, app: dict) -> bool:
        """Determines if the application is a non-disableable core system component (Settings, Files)."""
        if not app:
            return False
        app_id = (app.get("id") or "").lower()
        clean_id = app_id.replace(".desktop", "").strip()
        exec_cmd = (app.get("exec") or "").lower().strip()
        return (
            clean_id in ("vitre-settings", "vitre-files")
            or clean_id.startswith("vitre-settings")
            or clean_id.startswith("vitre-files")
            or exec_cmd.startswith("vitre-settings")
            or exec_cmd.startswith("vitre-files")
        )

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.stack = QStackedWidget(self)
        main_layout.addWidget(self.stack)

        # Page 0: Master List Page
        self.page_list = QWidget()
        self._init_list_page()
        self.stack.addWidget(self.page_list)

        # Page 1: Application Detail Page
        self.page_detail = QWidget()
        self._init_detail_page()
        self.stack.addWidget(self.page_detail)

        self.stack.setCurrentIndex(0)
        self.update_theme(self.theme)

    # -----------------------------------------------------------------------
    # PAGE 0: APPLICATIONS LIST
    # -----------------------------------------------------------------------
    def _init_list_page(self):
        layout = QVBoxLayout(self.page_list)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)

        # 1. Welcome Header Banner Card (matching Vitre Settings design system)
        self.banner = QFrame()
        self.banner.setObjectName("appsBanner")
        self.banner.setStyleSheet(f"""
            QFrame#appsBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("grid", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)
        info_col.setContentsMargins(0, 0, 0, 0)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title_row.setContentsMargins(0, 0, 0, 0)

        self.title_lbl = QLabel(_("Applications"))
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

        self.sub_lbl = QLabel(_("Manage installed applications, view storage usage, and control processes"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)

        b_layout.addLayout(info_col, 1)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Section Title
        self.sec_title = QLabel(_("Installed Applications"))
        self.sec_title.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_title)

        # 3. Search Box & Filter Chips Bar
        self.search_input = QLineEdit()
        self.search_input.setObjectName("appsSearchInput")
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

        self.chip_running = QPushButton(_("Running ({n})").format(n=0))
        self.chip_running.setObjectName("appFilterChip")
        self.chip_running.setFixedHeight(28)
        self.chip_running.setCursor(Qt.PointingHandCursor)
        self.chip_running.setProperty("active", False)
        self.chip_running.clicked.connect(lambda: self._set_filter_mode("running"))
        chips_layout.addWidget(self.chip_running)

        self.chip_disabled = QPushButton(_("Disabled ({n})").format(n=0))
        self.chip_disabled.setObjectName("appFilterChip")
        self.chip_disabled.setFixedHeight(28)
        self.chip_disabled.setCursor(Qt.PointingHandCursor)
        self.chip_disabled.setProperty("active", False)
        self.chip_disabled.clicked.connect(lambda: self._set_filter_mode("disabled"))
        chips_layout.addWidget(self.chip_disabled)

        chips_layout.addStretch(1)
        layout.addLayout(chips_layout)

        # 4. Applications List Card Container
        self.list_card = SettingCard(theme=self.theme)
        self.list_layout = QVBoxLayout()
        self.list_layout.setContentsMargins(4, 4, 4, 4)
        self.list_layout.setSpacing(2)
        self.list_card.add_widget(QWidget())  # spacer placeholder
        self.list_card.layout().addLayout(self.list_layout)
        layout.addWidget(self.list_card)
        layout.addStretch(1)

        # Empty state label
        self.empty_lbl = QLabel(_("No applications found"))
        self.empty_lbl.setAlignment(Qt.AlignCenter)
        self.empty_lbl.setStyleSheet(f"font-size: 13px; color: {tokens['text_muted']}; padding: 30px; background: transparent; border: none;")
        self.empty_lbl.setVisible(False)
        self.list_layout.addWidget(self.empty_lbl)

    def _set_filter_mode(self, mode: str):
        self._filter_mode = mode
        for chip, m in [(self.chip_all, "all"), (self.chip_running, "running"), (self.chip_disabled, "disabled")]:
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
            is_disabled = bool(app.get("is_disabled", False))
            is_running = getattr(row, "_is_running_cached", False)

            # Check query match
            matches_query = (not query) or (query in name or query in exec_cmd or query in cat or query in app_id)

            # Check filter chip match
            matches_filter = True
            if self._filter_mode == "running":
                matches_filter = is_running
            elif self._filter_mode == "disabled":
                matches_filter = is_disabled

            show_item = matches_query and matches_filter
            row.setVisible(show_item)
            if show_item:
                visible_count += 1

        self.empty_lbl.setVisible(visible_count == 0)

    def refresh_apps_list(self):
        """Loads all installed applications and populates the master list."""
        all_apps = apps_manager.get_all_apps(include_disabled=True)
        running_count = 0
        disabled_count = 0
        proc_map = apps_manager.get_running_process_map()

        # Clear existing rows
        for row in self._app_rows:
            row.setParent(None)
            row.deleteLater()
        self._app_rows.clear()

        for app in all_apps:
            row = AppListItemRow(app, theme=self.theme)
            is_running = apps_manager.is_app_running(app, proc_map=proc_map)
            row._is_running_cached = is_running
            row.set_running_state(is_running)

            if is_running:
                running_count += 1
            if app.get("is_disabled", False):
                disabled_count += 1

            row.clicked.connect(self._open_app_detail)
            self.list_layout.addWidget(row)
            self._app_rows.append(row)

        total_count = len(all_apps)
        self.count_badge.setText(str(total_count))
        self.chip_all.setText(_("All ({n})").format(n=total_count))
        self.chip_running.setText(_("Running ({n})").format(n=running_count))
        self.chip_disabled.setText(_("Disabled ({n})").format(n=disabled_count))

        self._apply_filter()

    # -----------------------------------------------------------------------
    # PAGE 1: APPLICATION DETAIL
    # -----------------------------------------------------------------------
    def _init_detail_page(self):
        layout = QVBoxLayout(self.page_detail)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)

        # 1. Back Button
        self.btn_back = QPushButton(f"← {_('Applications')}")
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

        # Status Badges
        self.d_badges_layout = QHBoxLayout()
        self.d_badges_layout.setSpacing(6)

        self.d_badge_running = QLabel()
        self.d_badge_running.setText(f"● {_('Running')}")
        self.d_badge_running.setStyleSheet(
            "font-size: 10.5px; font-weight: 700; color: #4ade80; "
            "background: rgba(74, 222, 128, 0.12); border: 1px solid rgba(74, 222, 128, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.d_badges_layout.addWidget(self.d_badge_running)

        self.d_badge_stopped = QLabel()
        self.d_badge_stopped.setText(f"○ {_('Stopped')}")
        self.d_badge_stopped.setStyleSheet(
            "font-size: 10.5px; font-weight: 600; color: #94a3b8; "
            "background: rgba(148, 163, 184, 0.12); border: 1px solid rgba(148, 163, 184, 0.22); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.d_badges_layout.addWidget(self.d_badge_stopped)

        self.d_badge_disabled = QLabel()
        self.d_badge_disabled.setText(_("Disabled"))
        self.d_badge_disabled.setStyleSheet(
            "font-size: 10.5px; font-weight: 700; color: #fbbf24; "
            "background: rgba(251, 191, 36, 0.12); border: 1px solid rgba(251, 191, 36, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.d_badges_layout.addWidget(self.d_badge_disabled)

        self.d_badge_system = QLabel()
        self.d_badge_system.setText(_("System Application"))
        self.d_badge_system.setStyleSheet(
            "font-size: 10.5px; font-weight: 600; color: #38bdf8; "
            "background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.28); "
            "border-radius: 6px; padding: 2px 7px;"
        )
        self.d_badges_layout.addWidget(self.d_badge_system)

        self.d_badges_layout.addStretch(1)
        name_box.addLayout(self.d_badges_layout)
        top_info.addLayout(name_box, 1)
        b_layout.addLayout(top_info)

        # Action Buttons Row
        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)

        # 1. Open Button
        self.btn_open = QPushButton(_("Open"))
        self.btn_open.setObjectName("appDetailActionBtn")
        self.btn_open.setIcon(SvgIconHelper.fixed_icon("play", "#ffffff", 14))
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.btn_open.setFixedHeight(34)
        self.btn_open.setStyleSheet(
            "QPushButton { background: #3b82f6; color: #ffffff; border: 1px solid #2563eb; border-radius: 8px; padding: 0 16px; font-weight: 600; font-size: 12.5px; }"
            "QPushButton:hover { background: #2563eb; }"
        )
        self.btn_open.clicked.connect(self._action_open_app)
        actions_row.addWidget(self.btn_open)

        # 2. Force Stop Button
        self.btn_force_stop = QPushButton(_("Force Stop"))
        self.btn_force_stop.setObjectName("appDetailActionBtn")
        self.btn_force_stop.setIcon(SvgIconHelper.fixed_icon("window_close", "#ffffff", 13))
        self.btn_force_stop.setCursor(Qt.PointingHandCursor)
        self.btn_force_stop.setFixedHeight(34)
        self.btn_force_stop.setStyleSheet(
            "QPushButton { background: #ef4444; color: #ffffff; border: 1px solid #dc2626; border-radius: 8px; padding: 0 16px; font-weight: 600; font-size: 12.5px; }"
            "QPushButton:hover { background: #dc2626; }"
            "QPushButton:disabled { background: rgba(255,255,255,0.06); color: #64748b; border-color: rgba(255,255,255,0.10); }"
        )
        self.btn_force_stop.clicked.connect(self._action_force_stop)
        actions_row.addWidget(self.btn_force_stop)

        # 3. Disable / Enable or Uninstall Button
        self.btn_toggle_disabled = QPushButton(_("Disable"))
        self.btn_toggle_disabled.setObjectName("appDetailActionBtn")
        self.btn_toggle_disabled.setCursor(Qt.PointingHandCursor)
        self.btn_toggle_disabled.setFixedHeight(34)
        self.btn_toggle_disabled.clicked.connect(self._action_toggle_or_uninstall)
        self.btn_uninstall = self.btn_toggle_disabled  # Alias
        actions_row.addWidget(self.btn_toggle_disabled)

        # 4. Notifications Button
        self.btn_notif = QPushButton(_("Notifications"))
        self.btn_notif.setObjectName("appDetailActionBtn")
        self.btn_notif.setIcon(SvgIconHelper.fixed_icon("bell", "#38bdf8", 13))
        self.btn_notif.setCursor(Qt.PointingHandCursor)
        self.btn_notif.setFixedHeight(34)
        self.btn_notif.setStyleSheet(
            "QPushButton { background: rgba(56, 189, 248, 0.12); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 8px; padding: 0 14px; font-weight: 600; font-size: 12.5px; }"
            "QPushButton:hover { background: rgba(56, 189, 248, 0.22); color: #ffffff; }"
        )
        self.btn_notif.clicked.connect(self._action_open_notifications)
        actions_row.addWidget(self.btn_notif)

        # 5. Permissions Button
        self.btn_perm = QPushButton(_("Permissions"))
        self.btn_perm.setObjectName("appDetailActionBtn")
        self.btn_perm.setIcon(SvgIconHelper.fixed_icon("shield", "#38bdf8", 13))
        self.btn_perm.setCursor(Qt.PointingHandCursor)
        self.btn_perm.setFixedHeight(34)
        self.btn_perm.setStyleSheet(
            "QPushButton { background: rgba(56, 189, 248, 0.12); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 8px; padding: 0 14px; font-weight: 600; font-size: 12.5px; }"
            "QPushButton:hover { background: rgba(56, 189, 248, 0.22); color: #ffffff; }"
        )
        self.btn_perm.clicked.connect(self._action_open_permissions)
        actions_row.addWidget(self.btn_perm)

        actions_row.addStretch(1)
        b_layout.addLayout(actions_row)

        self.detail_banner.add_widget(QWidget())
        self.detail_banner.layout().addLayout(b_layout)
        layout.addWidget(self.detail_banner)

        # 3. Application Information Section
        self.sec_info = QLabel(_("Application Information"))
        self.sec_info.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_info)

        self.info_card = SettingCard(theme=self.theme)
        self.row_exec = SettingRow(_("Executable Command"), "")
        self.row_path = SettingRow(_("Desktop File"), "")
        self.row_cat = SettingRow(_("Category"), "")
        self.row_status = SettingRow(_("Process Status"), "")

        self.info_card.add_widget(self.row_exec)
        self.info_card.add_separator()
        self.info_card.add_widget(self.row_path)
        self.info_card.add_separator()
        self.info_card.add_widget(self.row_cat)
        self.info_card.add_separator()
        self.info_card.add_widget(self.row_status)
        layout.addWidget(self.info_card)

        # 4. Storage & Cache Section
        self.sec_storage = QLabel(_("Storage & Cache"))
        self.sec_storage.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_storage)

        self.storage_card = SettingCard(theme=self.theme)

        self.row_cache_size = SettingRow(_("Application Cache"), "0 B")
        self.row_data_size = SettingRow(_("User Data & Config"), "0 B")
        self.row_total_size = SettingRow(_("Total Disk Usage"), "0 B")

        self.storage_card.add_widget(self.row_cache_size)
        self.storage_card.add_separator()
        self.storage_card.add_widget(self.row_data_size)
        self.storage_card.add_separator()
        self.storage_card.add_widget(self.row_total_size)
        self.storage_card.add_separator()

        # Storage actions
        storage_btn_row = QHBoxLayout()
        storage_btn_row.setContentsMargins(4, 4, 4, 4)
        storage_btn_row.setSpacing(10)

        self.btn_clear_cache = QPushButton(_("Clear Cache"))
        self.btn_clear_cache.setObjectName("appDetailActionBtn")
        self.btn_clear_cache.setCursor(Qt.PointingHandCursor)
        self.btn_clear_cache.setFixedHeight(32)
        self.btn_clear_cache.clicked.connect(self._action_clear_cache)
        storage_btn_row.addWidget(self.btn_clear_cache)

        self.btn_clear_data = QPushButton(_("Clear Data and Cache"))
        self.btn_clear_data.setObjectName("appDetailActionBtn")
        self.btn_clear_data.setCursor(Qt.PointingHandCursor)
        self.btn_clear_data.setFixedHeight(32)
        self.btn_clear_data.clicked.connect(self._action_clear_data)
        storage_btn_row.addWidget(self.btn_clear_data)

        storage_btn_row.addStretch(1)
        self.storage_card.layout().addLayout(storage_btn_row)
        layout.addWidget(self.storage_card)

        # 5. Permissions & Notifications Section
        self.sec_perm_notif = QLabel(_("Permissions & Notifications"))
        self.sec_perm_notif.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_perm_notif)

        self.perm_notif_card = SettingCard(theme=self.theme)

        self.btn_go_notif = QPushButton(_("Configure"))
        self.btn_go_notif.setCursor(Qt.PointingHandCursor)
        self.btn_go_notif.setFixedHeight(28)
        self.btn_go_notif.setStyleSheet(
            "QPushButton { background: rgba(56, 189, 248, 0.12); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.3); border-radius: 6px; padding: 0 12px; font-size: 11.5px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(56, 189, 248, 0.22); color: #ffffff; }"
        )
        self.btn_go_notif.clicked.connect(self._action_open_notifications)

        self.row_perm_notif = SettingRow(
            _("Notifications"),
            _("Configure desktop notification settings for this application"),
            widget=self.btn_go_notif
        )

        self.btn_go_perm = QPushButton(_("Manage"))
        self.btn_go_perm.setCursor(Qt.PointingHandCursor)
        self.btn_go_perm.setFixedHeight(28)
        self.btn_go_perm.setStyleSheet(
            "QPushButton { background: rgba(56, 189, 248, 0.12); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.3); border-radius: 6px; padding: 0 12px; font-size: 11.5px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(56, 189, 248, 0.22); color: #ffffff; }"
        )
        self.btn_go_perm.clicked.connect(self._action_open_permissions)

        self.row_perm_mgmt = SettingRow(
            _("Permissions"),
            _("Manage hardware, storage, and privacy access permissions"),
            widget=self.btn_go_perm
        )

        self.perm_notif_card.add_widget(self.row_perm_notif)
        self.perm_notif_card.add_separator()
        self.perm_notif_card.add_widget(self.row_perm_mgmt)
        layout.addWidget(self.perm_notif_card)

        # 5. Process & System Controls Section
        self.sec_proc = QLabel(_("Process Control"))
        self.sec_proc.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")
        layout.addWidget(self.sec_proc)
        self.process_card = SettingCard(theme=self.theme)
        self.row_proc_name = SettingRow(_("Process Name"), "—")
        self.row_pids = SettingRow(_("Active PIDs"), _("Not Running"))

        self.process_card.add_widget(self.row_proc_name)
        self.process_card.add_separator()
        self.process_card.add_widget(self.row_pids)
        layout.addWidget(self.process_card)

        layout.addStretch(1)

    def _update_filter_counts(self):
        """Refreshes the filter chip badge counts without rebuilding row widgets."""
        running_count = sum(1 for r in self._app_rows if getattr(r, "_is_running_cached", False))
        disabled_count = sum(1 for r in self._app_rows if r.app.get("is_disabled", False))
        total_count = len(self._app_rows)
        self.count_badge.setText(str(total_count))
        self.chip_all.setText(_("All ({n})").format(n=total_count))
        self.chip_running.setText(_("Running ({n})").format(n=running_count))
        self.chip_disabled.setText(_("Disabled ({n})").format(n=disabled_count))

    def _open_app_detail(self, app: dict):
        """Displays the details of a clicked application and resets scroll to top."""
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
        """Finds an application by ID/name/exec and directly navigates to its detail view."""
        if not target_id:
            return False
        self._saved_list_scroll_pos = 0
        target_clean = target_id.lower().replace(".desktop", "").strip()
        all_apps = apps_manager.get_all_apps(include_disabled=True)
        # 1. Exact ID or clean ID match
        for app in all_apps:
            cur_id = (app.get("id") or "").lower()
            clean_cur = cur_id.replace(".desktop", "").strip()
            if target_clean == clean_cur or target_id.lower() == cur_id:
                self._open_app_detail(app)
                return True
        # 2. Exec command match
        for app in all_apps:
            cur_exec = (app.get("exec") or "").lower()
            if target_clean == cur_exec or target_clean in cur_exec.split():
                self._open_app_detail(app)
                return True
        # 3. Name or path substring fallback
        for app in all_apps:
            cur_name = (app.get("name") or "").lower()
            cur_path = (app.get("path") or "").lower()
            if target_clean in cur_name or target_clean in cur_path:
                self._open_app_detail(app)
                return True
        return False

    def _back_to_list(self):
        """Returns to the master applications list and restores previous list scroll position."""
        self.stack.setCurrentIndex(0)
        # Update row badges and filter if app state changed
        if self.current_app:
            for row in self._app_rows:
                if row.app.get("id") == self.current_app.get("id"):
                    row.app = self.current_app
                    row.badge_disabled.setVisible(bool(self.current_app.get("is_disabled", False)))
                    break
            self._update_filter_counts()
            self._apply_filter()

        scroll_area = self._get_parent_scroll_area()
        if scroll_area and hasattr(self, "_saved_list_scroll_pos"):
            target_pos = self._saved_list_scroll_pos
            scroll_area.verticalScrollBar().setValue(target_pos)
            QTimer.singleShot(0, lambda: scroll_area.verticalScrollBar().setValue(target_pos) if self.stack.currentIndex() == 0 else None)
            QTimer.singleShot(50, lambda: scroll_area.verticalScrollBar().setValue(target_pos) if self.stack.currentIndex() == 0 else None)

    def _populate_detail_view(self, app: dict):
        tokens = get_theme_tokens(self.theme)
        app_name = app.get("name", _("Application"))
        app_id = app.get("id", "").replace(".desktop", "").strip()
        exec_cmd = app.get("exec", "")
        path_str = app.get("path", "")
        cat_key = app.get("category_key") or "Utilities"
        category = _(cat_key)
        is_disabled = bool(app.get("is_disabled", False))

        # Check core system and local/native apps
        clean_id = app_id.lower()
        is_core_system = self._is_core_system(app)
        is_local = self._is_local_app(app)

        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
        }
        if clean_id in system_app_names:
            app_name = system_app_names[clean_id]

        # Set labels
        self.d_name.setText(app_name)
        self.d_id.setText(f"{app_id} • {app.get('id', '')}")
        icon_src = app.get("icon", "") or exec_cmd or "application-x-executable"
        self.d_icon_box.setPixmap(SvgIconHelper.pixmap(icon_src, "#38bdf8", 42))

        # Running status & PIDs
        pids = apps_manager.get_app_pids(app)
        is_running = len(pids) > 0

        self.d_badge_running.setText(f"● {_('Running')}")
        self.d_badge_stopped.setText(f"○ {_('Stopped')}")
        self.d_badge_disabled.setText(_("Disabled"))
        self.d_badge_system.setText(_("System Application"))

        self.d_badge_running.setVisible(is_running)
        self.d_badge_stopped.setVisible(not is_running)
        self.d_badge_disabled.setVisible(is_disabled)
        self.d_badge_system.setVisible(is_local)

        # Force Stop Button status
        self.btn_force_stop.setText(_("Force Stop"))
        self.btn_force_stop.setEnabled(is_running)
        self.btn_force_stop.setToolTip(_("Force Stop") if is_running else _("Application is not currently running"))

        # Disable / Enable or Uninstall Button
        if is_core_system:
            self.btn_toggle_disabled.setVisible(False)
            self.btn_toggle_disabled.setEnabled(False)
            self.btn_toggle_disabled.setText(_("Disable"))
            self.btn_toggle_disabled.setToolTip(_("System application cannot be modified or disabled"))
        elif is_local:
            self.btn_toggle_disabled.setVisible(True)
            self.btn_toggle_disabled.setEnabled(True)
            self.btn_toggle_disabled.setText(_("Enable") if is_disabled else _("Disable"))
            self.btn_toggle_disabled.setToolTip(_("Enable") if is_disabled else _("Disable"))
            self.btn_toggle_disabled.setIcon(SvgIconHelper.fixed_icon("eye" if is_disabled else "eye_off", "#ffffff", 13))
            self.btn_toggle_disabled.setStyleSheet("")
        else:
            # Non-local installed applications: Display "Kaldır" ("Uninstall")
            self.btn_toggle_disabled.setVisible(True)
            self.btn_toggle_disabled.setEnabled(True)
            self.btn_toggle_disabled.setText(_("Uninstall"))
            self.btn_toggle_disabled.setToolTip(_("Uninstall Application"))
            self.btn_toggle_disabled.setIcon(SvgIconHelper.fixed_icon("trash", "#ffffff", 13))
            self.btn_toggle_disabled.setStyleSheet(
                "QPushButton { background: #ef4444; color: #ffffff; border: 1px solid #dc2626; border-radius: 8px; padding: 0 16px; font-weight: 600; font-size: 12px; }"
                "QPushButton:hover { background: #dc2626; }"
            )

        # Rows titles and values
        self.row_exec.set_title(_("Executable Command"))
        self.row_exec.set_description(exec_cmd or "—")

        self.row_path.set_title(_("Desktop File"))
        self.row_path.set_description(path_str or "—")

        self.row_cat.set_title(_("Category"))
        self.row_cat.set_description(category)

        status_str = f"{_('Running')} (PID: {', '.join(map(str, pids))})" if is_running else _("Not Running")
        self.row_status.set_title(_("Process Status"))
        self.row_status.set_description(status_str)

        # Process Card
        bin_name = apps_manager.get_app_binary_name(app)
        self.row_proc_name.set_title(_("Process Name"))
        self.row_proc_name.set_description(bin_name or "—")

        self.row_pids.set_title(_("Active PIDs"))
        self.row_pids.set_description(", ".join(map(str, pids)) if pids else _("Not Running"))

        # Storage Card
        storage = apps_manager.get_app_storage_info(app)
        self.row_cache_size.set_title(_("Application Cache"))
        self.row_cache_size.set_description(_format_bytes(storage["cache_bytes"]))

        self.row_data_size.set_title(_("User Data & Config"))
        self.row_data_size.set_description(_format_bytes(storage["data_bytes"]))

        self.row_total_size.set_title(_("Total Disk Usage"))
        self.row_total_size.set_description(_format_bytes(storage["total_bytes"]))

        # Buttons
        self.btn_open.setText(_("Open"))
        self.btn_notif.setText(_("Notifications"))
        self.btn_perm.setText(_("Permissions"))
        self.btn_clear_cache.setText(_("Clear Cache"))
        self.btn_clear_data.setText(_("Clear Data and Cache"))

    # Actions in detail view
    def _action_open_app(self):
        if self.current_app and self.current_app.get("exec"):
            apps_manager.launch(self.current_app["exec"])
            # Recheck running status shortly
            QTimer.singleShot(1000, lambda: self._populate_detail_view(self.current_app))

    def _action_force_stop(self):
        if not self.current_app:
            return
        app_name = self.current_app.get("name", _("Application"))

        def _do_kill():
            ok = apps_manager.force_stop_app(self.current_app)
            if ok:
                QVitreAlert.information(
                    parent=self,
                    title=_("Force Stop"),
                    message=_("Process terminated successfully"),
                    theme=self.theme
                )
            self._populate_detail_view(self.current_app)

        alert = QVitreAlert.question(
            parent=self,
            title=_("Force Stop"),
            message=_("Are you sure you want to force stop '{name}'?").format(name=app_name),
            theme=self.theme
        )
        alert.accepted.connect(_do_kill)

    def _action_toggle_or_uninstall(self):
        """Dispatcher for the secondary action button: toggles disable for local apps or uninstalls non-local apps."""
        if not self.current_app:
            return
        if self._is_local_app(self.current_app):
            self._action_toggle_disable()
        else:
            self._action_uninstall_app()

    def _action_toggle_disable(self):
        if not self.current_app:
            return
        app_id = self.current_app.get("id", "")
        clean_id = (app_id or "").replace(".desktop", "").strip().lower()
        exec_cmd = (self.current_app.get("exec") or "").lower()
        if self._is_core_system(self.current_app):
            return
        if self.current_app.get("is_disabled", False):
            apps_manager.enable_app(app_id)
            self.current_app["is_disabled"] = False
        else:
            apps_manager.disable_app(app_id)
            self.current_app["is_disabled"] = True
        self._populate_detail_view(self.current_app)

    def _action_uninstall_app(self):
        """Prompts for confirmation and completely uninstalls / removes the installed application."""
        if not self.current_app:
            return
        app = self.current_app
        app_name = app.get("name", _("Application"))
        app_id = (app.get("id") or "").replace(".desktop", "").strip()

        def _do_uninstall():
            try:
                apps_manager.force_stop_app(app)
            except Exception:
                pass

            path_str = app.get("path", "")
            if path_str:
                p = Path(path_str)
                if p.exists() and (str(Path.home()) in str(p) or sys.platform == "win32"):
                    try:
                        p.unlink()
                    except Exception:
                        pass
                elif sys.platform != "win32":
                    try:
                        import subprocess
                        subprocess.Popen(f"pkexec apt-get remove -y {app_id}", shell=True)
                    except Exception:
                        pass

            try:
                from src.vitre_store.backend import store_backend
                store_backend.uninstall_app(app_id)
            except Exception:
                pass

            try:
                apps_manager.rescan()
            except Exception:
                pass

            QVitreAlert.information(
                parent=self,
                title=_("Uninstall"),
                message=_("'{name}' was removed successfully.").format(name=app_name),
                theme=self.theme
            )
            self.current_app = None
            self._back_to_list()

        # Show confirmation dialog
        try:
            from src.vitre_shell.qvitre.confirm_auth import AppActionConfirmDialog
            from PySide6.QtWidgets import QDialog
            confirm_dlg = AppActionConfirmDialog(
                app=app,
                action_type="uninstall",
                theme=self.theme,
                parent=self.window() or self
            )
            if confirm_dlg.exec() in (QDialog.Accepted, 1):
                _do_uninstall()
        except Exception:
            alert = QVitreAlert.question(
                parent=self,
                title=_("Uninstall Application"),
                message=_("Are you sure you want to uninstall '{name}'?").format(name=app_name),
                theme=self.theme
            )
            alert.accepted.connect(_do_uninstall)

    def _action_clear_cache(self):
        if not self.current_app:
            return
        app_name = self.current_app.get("name", _("Application"))

        def _do_clear():
            apps_manager.clear_app_data(self.current_app, clear_config=False)
            QVitreAlert.information(
                parent=self,
                title=_("Clear Cache"),
                message=_("Application cache cleared successfully"),
                theme=self.theme
            )
            self._populate_detail_view(self.current_app)

        alert = QVitreAlert.question(
            parent=self,
            title=_("Clear Cache"),
            message=_("Are you sure you want to clear cache for '{name}'?").format(name=app_name),
            theme=self.theme
        )
        alert.accepted.connect(_do_clear)

    def _action_clear_data(self):
        if not self.current_app:
            return
        app_name = self.current_app.get("name", _("Application"))

        def _do_clear():
            apps_manager.clear_app_data(self.current_app, clear_config=True)
            QVitreAlert.information(
                parent=self,
                title=_("Clear Data and Cache"),
                message=_("Application data cleared successfully"),
                theme=self.theme
            )
            self._populate_detail_view(self.current_app)

        # Show prompt
        alert = QVitreAlert.question(
            parent=self,
            title=_("Clear Data and Cache"),
            message=_("Are you sure you want to clear cache and data for '{name}'?").format(name=app_name),
            theme=self.theme
        )
        alert.accepted.connect(_do_clear)

    def _action_open_notifications(self):
        if self.current_app:
            self.navigate_to_notifications.emit(self.current_app.get("id", ""))

    def _action_open_permissions(self):
        if self.current_app:
            self.navigate_to_permissions.emit(self.current_app.get("id", ""))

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
            QWidget#appsView {{
                background: transparent;
            }}
            QLineEdit#appsSearchInput {{
                background: {tokens.get('input_bg', 'rgba(0,0,0,0.25)')};
                border: 1px solid {tokens.get('input_border', 'rgba(255,255,255,0.12)')};
                border-radius: 8px;
                padding: 6px 10px 6px 8px;
                color: {text_color};
                placeholder-text-color: {muted_color};
                font-size: 13px;
            }}
            QLineEdit#appsSearchInput:focus {{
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
                QFrame#appsBanner {{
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
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("grid", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        for sec in ("sec_title", "sec_info", "sec_storage", "sec_perm_notif", "sec_proc"):
            if hasattr(self, sec):
                getattr(self, sec).setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 6px; background: transparent; border: none;")

        self.list_card.update_theme(self.theme)
        self.detail_banner.update_theme(self.theme)
        self.info_card.update_theme(self.theme)
        self.storage_card.update_theme(self.theme)
        if hasattr(self, "perm_notif_card"):
            self.perm_notif_card.update_theme(self.theme)
        self.process_card.update_theme(self.theme)

        for row in self._app_rows:
            row.update_theme(self.theme)

        if self.current_app and not self._is_local_app(self.current_app):
            self.btn_toggle_disabled.setStyleSheet(
                "QPushButton { background: #ef4444; color: #ffffff; border: 1px solid #dc2626; border-radius: 8px; padding: 0 16px; font-weight: 600; font-size: 12px; }"
                "QPushButton:hover { background: #dc2626; }"
            )

    def retranslate_ui(self):
        """Retranslates all text upon language switch."""
        self.title_lbl.setText(_("Applications"))
        self.sub_lbl.setText(_("Manage installed applications, view storage usage, and control processes"))
        if hasattr(self, "sec_title"):
            self.sec_title.setText(_("Installed Applications"))
        if hasattr(self, "sec_info"):
            self.sec_info.setText(_("Application Information"))
        if hasattr(self, "sec_storage"):
            self.sec_storage.setText(_("Storage & Cache"))
        if hasattr(self, "sec_perm_notif"):
            self.sec_perm_notif.setText(_("Permissions & Notifications"))
        if hasattr(self, "sec_proc"):
            self.sec_proc.setText(_("Process Control"))
        self.search_input.setPlaceholderText(_("Search applications…"))
        self.btn_back.setText(f"← {_('Applications')}")
        self.btn_open.setText(_("Open"))
        if hasattr(self, "btn_notif"):
            self.btn_notif.setText(_("Notifications"))
        if hasattr(self, "btn_perm"):
            self.btn_perm.setText(_("Permissions"))
        if hasattr(self, "btn_go_notif"):
            self.btn_go_notif.setText(_("Configure"))
        if hasattr(self, "btn_go_perm"):
            self.btn_go_perm.setText(_("Manage"))
        if hasattr(self, "row_perm_notif"):
            self.row_perm_notif.set_title(_("Notifications"))
            self.row_perm_notif.set_description(_("Configure desktop notification settings for this application"))
        if hasattr(self, "row_perm_mgmt"):
            self.row_perm_mgmt.set_title(_("Permissions"))
            self.row_perm_mgmt.set_description(_("Manage hardware, storage, and privacy access permissions"))
        self.btn_force_stop.setText(_("Force Stop"))
        self.btn_clear_cache.setText(_("Clear Cache"))
        self.btn_clear_data.setText(_("Clear Data and Cache"))
        if hasattr(self, "btn_toggle_disabled") and not self.current_app:
            self.btn_toggle_disabled.setText(_("Disable"))
        self.empty_lbl.setText(_("No applications found"))

        # Retranslate row titles in detail view
        if hasattr(self, "row_exec"):
            self.row_exec.set_title(_("Executable Command"))
            self.row_path.set_title(_("Desktop File"))
            self.row_cat.set_title(_("Category"))
            self.row_status.set_title(_("Process Status"))
            self.row_cache_size.set_title(_("Application Cache"))
            self.row_data_size.set_title(_("User Data & Config"))
            self.row_total_size.set_title(_("Total Disk Usage"))
            self.row_proc_name.set_title(_("Process Name"))
            self.row_pids.set_title(_("Active PIDs"))

        # Retranslate badges in detail view
        if hasattr(self, "d_badge_running"):
            self.d_badge_running.setText(f"● {_('Running')}")
            self.d_badge_stopped.setText(f"○ {_('Stopped')}")
            self.d_badge_disabled.setText(_("Disabled"))
            self.d_badge_system.setText(_("System Application"))

        # Rescan apps to get new translations from .desktop files and system apps
        try:
            apps_manager.rescan()
        except Exception:
            pass

        # Refresh applications list rows
        self.refresh_apps_list()

        # Refresh detail view if currently open
        if self.current_app:
            app_id = self.current_app.get("id")
            for a in apps_manager.get_all_apps(include_disabled=True):
                if a.get("id") == app_id:
                    self.current_app = a
                    break
            self._populate_detail_view(self.current_app)
