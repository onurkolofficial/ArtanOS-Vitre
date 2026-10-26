# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Inline Settings View (DebInstallerSettingsView)
Provides an in-window preferences and 'About' screen:
- Installation & Simulation Preferences: Simulate mode, auto-close, auto-launch, confirmation dialogs
- History & Storage: Clear recent package history
- Keyboard Shortcuts reference
- 'About' application card
"""

from typing import Optional
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
    QGridLayout, QSizePolicy
)
from PySide6.QtGui import QFont, QKeySequence, QShortcut, QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreSettingCard, VitreSettingRow, VitreButton, VitreSwitch,
    VitreBadge, VitreTheme, VitrePalette, SvgIconHelper, Colors, apply_vitre_scrollbar_style
)
from src.vitre_debinstaller.core.constants import APP_ID, APP_VERSION
from src.vitre_debinstaller.data.storage.installer_storage import (
    DebInstallerStorage, deb_installer_storage
)


class DebInstallerSettingsView(QWidget):
    """
    Inline settings and about screen for Vitre Package Installer.
    Embedded directly within the DebInstallerWindow / MainView content stack.
    """
    back_requested = Signal()

    def __init__(self, storage: Optional[DebInstallerStorage] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("debInstallerSettingsView")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.ArrowCursor)

        self._storage = storage or deb_installer_storage
        self._palette = VitreTheme.current()

        self._init_ui()
        self.apply_palette(self._palette)
        VitreTheme.subscribe(self._on_system_theme_update)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self._on_system_theme_update)
        super().closeEvent(event)

    def _on_system_theme_update(self, palette: VitrePalette):
        self.apply_palette(palette)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 12, 16, 16)
        root_layout.setSpacing(10)

        # ---------------------------------------------------------------------
        # 1. Header Navigation Bar
        # ---------------------------------------------------------------------
        self.header_bar = QWidget(self)
        header_layout = QHBoxLayout(self.header_bar)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        self.btn_back = VitreButton(
            text=_("Back"),
            icon="arrow_left",
            variant="secondary",
            size="small",
            parent=self.header_bar
        )
        self.btn_back.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.btn_back)

        self.lbl_header_title = QLabel(_("Package Installer Settings"), self.header_bar)
        self.lbl_header_title.setFont(QFont("Inter", 14, QFont.Weight.DemiBold))
        self.lbl_header_title.setStyleSheet("color: #f8fafc;")
        header_layout.addWidget(self.lbl_header_title)
        header_layout.addStretch(1)

        self.btn_reset = VitreButton(
            text=_("Reset to Defaults"),
            icon="refresh_cw",
            variant="secondary",
            size="small",
            parent=self.header_bar
        )
        self.btn_reset.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_reset.clicked.connect(self._on_reset_clicked)
        header_layout.addWidget(self.btn_reset)

        root_layout.addWidget(self.header_bar)

        # ---------------------------------------------------------------------
        # 2. Scroll Area for Settings Cards
        # ---------------------------------------------------------------------
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        apply_vitre_scrollbar_style(self.scroll_area, palette=self._palette)

        self.scroll_content = QWidget()
        self.scroll_content.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll_content.setStyleSheet("background: transparent;")
        content_layout = QVBoxLayout(self.scroll_content)
        content_layout.setContentsMargins(0, 4, 0, 8)
        content_layout.setSpacing(14)

        # ---------------------------------------------------------------------
        # Card 1: Operation & Automation Preferences
        # ---------------------------------------------------------------------
        self.card_ops = VitreSettingCard(
            title=_("Installation & Automation"),
            icon_name="settings",
            description=_("Configure package installation behavior and automated triggers."),
            parent=self.scroll_content
        )

        # Row 1: Simulation Mode
        self.switch_simulate = VitreSwitch(parent=self.card_ops)
        self.switch_simulate.setChecked(bool(self._storage.get("simulate_mode", False)))
        self.switch_simulate.toggled.connect(lambda v: self._storage.set("simulate_mode", v))
        self.row_simulate = VitreSettingRow(
            title=_("Simulation / Testing Mode"),
            description=_("Simulate package operations with mock progress without modifying the host filesystem."),
            control=self.switch_simulate,
            parent=self.card_ops
        )
        self.card_ops.add_row(self.row_simulate)

        # Row 2: Auto Close on Success
        self.switch_auto_close = VitreSwitch(parent=self.card_ops)
        self.switch_auto_close.setChecked(bool(self._storage.get("auto_close_on_success", False)))
        self.switch_auto_close.toggled.connect(lambda v: self._storage.set("auto_close_on_success", v))
        self.row_auto_close = VitreSettingRow(
            title=_("Auto Close on Success"),
            description=_("Automatically close the installer window when installation completes successfully."),
            control=self.switch_auto_close,
            parent=self.card_ops
        )
        self.card_ops.add_row(self.row_auto_close)

        # Row 3: Auto Launch Desktop App
        self.switch_auto_launch = VitreSwitch(parent=self.card_ops)
        self.switch_auto_launch.setChecked(bool(self._storage.get("auto_launch_desktop", False)))
        self.switch_auto_launch.toggled.connect(lambda v: self._storage.set("auto_launch_desktop", v))
        self.row_auto_launch = VitreSettingRow(
            title=_("Auto Launch Application"),
            description=_("Immediately launch the newly installed program if a desktop entry was detected."),
            control=self.switch_auto_launch,
            parent=self.card_ops
        )
        self.card_ops.add_row(self.row_auto_launch)

        # Row 4: Confirm Removal
        self.switch_confirm_removal = VitreSwitch(parent=self.card_ops)
        self.switch_confirm_removal.setChecked(bool(self._storage.get("confirm_removal", True)))
        self.switch_confirm_removal.toggled.connect(lambda v: self._storage.set("confirm_removal", v))
        self.row_confirm_removal = VitreSettingRow(
            title=_("Confirm Package Removal"),
            description=_("Display a confirmation prompt prior to uninstalling system packages."),
            control=self.switch_confirm_removal,
            parent=self.card_ops
        )
        self.card_ops.add_row(self.row_confirm_removal)

        content_layout.addWidget(self.card_ops)

        # ---------------------------------------------------------------------
        # Card 2: History & Privacy
        # ---------------------------------------------------------------------
        self.card_history = VitreSettingCard(
            title=_("History & Storage"),
            icon_name="clock",
            description=_("Manage recently accessed Debian packages and cache."),
            parent=self.scroll_content
        )

        self.btn_clear_history = VitreButton(
            text=_("Clear History"),
            icon="trash",
            variant="danger",
            size="small",
            parent=self.card_history
        )
        self.btn_clear_history.clicked.connect(self._on_clear_history_clicked)
        self.row_clear_history = VitreSettingRow(
            title=_("Recent Packages List"),
            description=_("Remove stored references to recently opened .deb packages."),
            control=self.btn_clear_history,
            parent=self.card_history
        )
        self.card_history.add_row(self.row_clear_history)
        content_layout.addWidget(self.card_history)

        # ---------------------------------------------------------------------
        # Card 3: Keyboard Shortcuts Guide
        # ---------------------------------------------------------------------
        self.card_shortcuts = VitreCard(self.scroll_content)
        sc_layout = QVBoxLayout(self.card_shortcuts)
        sc_layout.setContentsMargins(16, 14, 16, 14)
        sc_layout.setSpacing(10)

        sc_title_box = QHBoxLayout()
        sc_icon = QLabel(self.card_shortcuts)
        sc_icon.setPixmap(SvgIconHelper.pixmap("keyboard", color="#38bdf8", size=18))
        sc_title_box.addWidget(sc_icon)
        sc_title = QLabel(_("Keyboard Shortcuts"), self.card_shortcuts)
        sc_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #f8fafc;")
        sc_title_box.addWidget(sc_title)
        sc_title_box.addStretch()
        sc_layout.addLayout(sc_title_box)

        shortcuts = [
            ("Ctrl+O", _("Open Package File")),
            ("Ctrl+,", _("Toggle Settings Screen")),
            ("Ctrl+I", _("Install / Reinstall Active Package")),
            ("Esc", _("Return to Drop Zone / Dismiss Settings")),
        ]
        grid = QGridLayout()
        grid.setSpacing(8)
        for row_idx, (key, desc) in enumerate(shortcuts):
            badge = VitreBadge(key, variant="neutral", parent=self.card_shortcuts)
            desc_lbl = QLabel(desc, self.card_shortcuts)
            desc_lbl.setStyleSheet("color: #cbd5e1; font-size: 12px;")
            grid.addWidget(badge, row_idx, 0, Qt.AlignLeft)
            grid.addWidget(desc_lbl, row_idx, 1, Qt.AlignLeft)
        sc_layout.addLayout(grid)
        content_layout.addWidget(self.card_shortcuts)

        # ---------------------------------------------------------------------
        # Card 4: About Vitre Package Installer
        # ---------------------------------------------------------------------
        self.card_about = VitreCard(self.scroll_content)
        about_layout = QHBoxLayout(self.card_about)
        about_layout.setContentsMargins(18, 16, 18, 16)
        about_layout.setSpacing(16)

        about_icon_frame = QFrame(self.card_about)
        about_icon_frame.setFixedSize(56, 56)
        about_icon_frame.setStyleSheet("""
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 12px;
        """)
        about_icon_box = QVBoxLayout(about_icon_frame)
        about_icon_box.setAlignment(Qt.AlignCenter)
        about_icon_box.setContentsMargins(0, 0, 0, 0)
        about_icon_lbl = QLabel(about_icon_frame)
        about_icon_lbl.setPixmap(SvgIconHelper.pixmap("package", color="#38bdf8", size=32))
        about_icon_box.addWidget(about_icon_lbl)
        about_layout.addWidget(about_icon_frame)

        about_info = QVBoxLayout()
        about_info.setSpacing(4)
        about_name = QLabel(f"{_('Vitre Package Installer')} (vitre-debinstaller)", self.card_about)
        about_name.setStyleSheet("font-size: 14px; font-weight: 700; color: #f8fafc;")
        about_info.addWidget(about_name)

        about_desc = QLabel(_("Modern graphical Debian package installer for Artan Linux."), self.card_about)
        about_desc.setStyleSheet("font-size: 12px; color: #94a3b8;")
        about_info.addWidget(about_desc)

        about_meta = QLabel(f"v{APP_VERSION} • Vitre Architecture • Artan Linux OS", self.card_about)
        about_meta.setStyleSheet("font-size: 11px; color: #64748b; font-weight: 600;")
        about_info.addWidget(about_meta)

        about_layout.addLayout(about_info, 1)
        content_layout.addWidget(self.card_about)

        content_layout.addStretch(1)
        self.scroll_area.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll_area, 1)

    def apply_palette(self, palette: VitrePalette):
        """Refreshes themed palette styling."""
        self._palette = palette
        apply_vitre_scrollbar_style(self.scroll_area, palette=self._palette)

    def _on_reset_clicked(self):
        self._storage.reset_to_defaults()
        self.switch_simulate.setChecked(bool(self._storage.get("simulate_mode", False)))
        self.switch_auto_close.setChecked(bool(self._storage.get("auto_close_on_success", False)))
        self.switch_auto_launch.setChecked(bool(self._storage.get("auto_launch_desktop", False)))
        self.switch_confirm_removal.setChecked(bool(self._storage.get("confirm_removal", True)))

    def _on_clear_history_clicked(self):
        self._storage.clear_recent_packages()

    def retranslate_ui(self):
        self.btn_back.setText(_("Back"))
        self.lbl_header_title.setText(_("Package Installer Settings"))
        self.btn_reset.setText(_("Reset to Defaults"))
        self.card_ops.set_title(_("Installation & Automation"))
        self.card_ops.set_description(_("Configure package installation behavior and automated triggers."))
        self.row_simulate.set_title(_("Simulation / Testing Mode"))
        self.row_simulate.set_description(_("Simulate package operations with mock progress without modifying the host filesystem."))
        self.row_auto_close.set_title(_("Auto Close on Success"))
        self.row_auto_close.set_description(_("Automatically close the installer window when installation completes successfully."))
        self.row_auto_launch.set_title(_("Auto Launch Application"))
        self.row_auto_launch.set_description(_("Immediately launch the newly installed program if a desktop entry was detected."))
        self.row_confirm_removal.set_title(_("Confirm Package Removal"))
        self.row_confirm_removal.set_description(_("Display a confirmation prompt prior to uninstalling system packages."))
        self.card_history.set_title(_("History & Storage"))
        self.card_history.set_description(_("Manage recently accessed Debian packages and cache."))
        self.btn_clear_history.setText(_("Clear History"))
        self.row_clear_history.set_title(_("Recent Packages List"))
        self.row_clear_history.set_description(_("Remove stored references to recently opened .deb packages."))
