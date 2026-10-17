# -*- coding: utf-8 -*-
"""
Vitre Demo App - Main Showcase Window (VitreDemoWindow)
Top-level native frameless acrylic window featuring VitreHeaderBar, VitreTabWidget,
and full lifecycle integration.
"""

from typing import Optional
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton
from PySide6.QtGui import QIcon

from src.vitre_ui import (
    VitreWindow, VitreButton, VitreTheme, ThemeMode,
    QVitreNotification, SvgIconHelper
)
from src.vitre_demoapp.views import (
    LifecycleView, ControlsView, InputsView,
    SurfacesView, DialogsView, CodeView
)


class VitreDemoWindow(VitreWindow):
    """
    Main Showcase Window for Artan OS Vitre UI and Application Lifecycle.
    """

    def __init__(self, app, parent: Optional[QWidget] = None):
        self.app = app
        super().__init__(
            title="Vitre Demo & SDK Showcase",
            app_id="vitre-demoapp",
            icon="app",
            width=1000,
            height=680,
            min_width=780,
            min_height=520,
            show_title=True,
            parent=parent
        )
        self._init_tabs()
        self._setup_header_actions()

    def _init_tabs(self):
        """Initializes the tabbed interface using the native VitreTabWidget scaffold."""
        self.tab_widget = self.enable_tabs(show_new_button=False)

        # 1. Lifecycle & Diagnostics View
        self.view_lifecycle = LifecycleView(app=self.app, parent=self)
        self.tab_widget.add_tab(self.view_lifecycle, "Yaşam Döngüsü", icon_name="settings")

        # 2. Controls & Widgets View
        self.view_controls = ControlsView(parent=self)
        self.tab_widget.add_tab(self.view_controls, "Kontroller", icon_name="check")

        # 3. Inputs & Forms View
        self.view_inputs = InputsView(parent=self)
        self.tab_widget.add_tab(self.view_inputs, "Girişler & Arama", icon_name="edit")

        # 4. Surfaces & Acrylic Cards View
        self.view_surfaces = SurfacesView(parent=self)
        self.tab_widget.add_tab(self.view_surfaces, "Yüzeyler & Kartlar", icon_name="folder")

        # 5. Dialogs, Alerts & Notifications View
        self.view_dialogs = DialogsView(parent=self)
        self.tab_widget.add_tab(self.view_dialogs, "İletişim & Alert", icon_name="bell")

        # 6. Developer Code Reference View
        self.view_code = CodeView(parent=self)
        self.tab_widget.add_tab(self.view_code, "Geliştirici SDK", icon_name="code")

    def _setup_header_actions(self):
        """Adds custom quick action buttons directly into the VitreHeaderBar slot area."""
        header_slot = QWidget(self.header_bar)
        slot_layout = QHBoxLayout(header_slot)
        slot_layout.setContentsMargins(0, 0, 8, 0)
        slot_layout.setSpacing(6)

        # Quick Theme Switcher Button
        self.btn_theme_toggle = QPushButton(self.header_bar)
        self.btn_theme_toggle.setFixedSize(30, 26)
        self.btn_theme_toggle.setToolTip("Koyu / Aydınlık Tema Geçişi")
        self.btn_theme_toggle.setCursor(Qt.PointingHandCursor)
        self._update_theme_icon()
        self.btn_theme_toggle.clicked.connect(self._toggle_theme)

        slot_layout.addWidget(self.btn_theme_toggle)
        self.header_bar.add_action_widget(header_slot)

    def _toggle_theme(self):
        current_mode = VitreTheme.current().mode
        new_mode = ThemeMode.LIGHT if current_mode == ThemeMode.DARK else ThemeMode.DARK
        VitreTheme.set_mode(new_mode)
        self._update_theme_icon()

    def _update_theme_icon(self):
        is_dark = VitreTheme.current().is_dark
        icon_name = "weather-clear-night" if is_dark else "weather-clear"
        col = "#cbd5e1" if is_dark else "#334155"
        pix = SvgIconHelper.pixmap(icon_name, col, 16)
        if pix and not pix.isNull():
            self.btn_theme_toggle.setIcon(QIcon(pix))
        else:
            self.btn_theme_toggle.setText("🌙" if is_dark else "☀️")

        self.btn_theme_toggle.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
            }
            QPushButton:hover {
                background: rgba(14, 165, 233, 0.20);
                border-color: rgba(14, 165, 233, 0.40);
            }
        """)

    def get_current_tab_index(self) -> int:
        """Returns the active tab index for session persistence."""
        if hasattr(self, "tab_widget") and self.tab_widget:
            return self.tab_widget.current_index()
        return 0

    def restore_session_tab(self, index: int) -> None:
        """Restores previously active tab index from saved state."""
        if hasattr(self, "tab_widget") and self.tab_widget and 0 <= index < self.tab_widget.count():
            self.tab_widget.set_current_index(index)

    def notify_file_opened(self, file_path: str) -> None:
        """Displays toast alert when an external file is passed via CLI / IPC."""
        file_name = Path(file_path).name
        try:
            toast = QVitreNotification(
                title="Dosya Açıldı",
                message=f"'{file_name}' uygulamaya başarıyla iletildi.",
                duration_ms=4000,
                parent=self
            )
            toast.show_toast()
        except Exception:
            pass
