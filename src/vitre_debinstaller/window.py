# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Main Window & Embedded Widget Scaffold
Powered by Vitre UI (VitreWindow) and clean modular architecture.
Integrates Drop Zone, Package Details & Actions View, Live Log Stream,
and acrylic frosted glass backdrop matching Vitre Desktop Environment.
Can run standalone or embedded directly inside the Vitre Window Manager.
"""

from pathlib import Path
from typing import Optional, Union

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreWindow, VitreHeaderBar, SvgIconHelper
)
from src.vitre_debinstaller.core.constants import (
    APP_ID, APP_TITLE, DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT
)
from src.vitre_debinstaller.data.models.package_model import DebPackage
from src.vitre_debinstaller.data.storage.installer_storage import (
    DebInstallerStorage, deb_installer_storage
)
from src.vitre_debinstaller.controllers.deb_controller import DebInstallerController
from src.vitre_debinstaller.views.main_view import (
    DebInstallerMainView, DebInstallerContentWidget
)


class VitreDebInstallerWindow(VitreWindow):
    """
    Standalone Desktop Window for Vitre .deb Package Installer powered by Vitre UI.
    Hosts DebInstallerController and DebInstallerMainView.
    """

    def __init__(
        self,
        initial_deb_path: Optional[Path] = None,
        storage: Optional[DebInstallerStorage] = None,
        parent: Optional[QWidget] = None
    ):
        super().__init__(
            title=_("Package Installer") + " - Artan Linux",
            app_id=APP_ID,
            icon="package",
            width=DEFAULT_WIDTH,
            height=DEFAULT_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
            show_title=True,
            parent=parent
        )
        self.storage = storage or deb_installer_storage
        self.controller = DebInstallerController(storage=self.storage, parent=self)

        self._init_ui(initial_deb_path)

        try:
            from src.vitre_locales import subscribe as vl_subscribe, unsubscribe as vl_unsubscribe
            vl_subscribe(self.retranslate_ui)
            self.destroyed.connect(lambda: vl_unsubscribe(self.retranslate_ui))
        except Exception:
            pass

    def _init_ui(self, initial_deb_path: Optional[Path] = None):
        # Instantiate core main view
        self.content_widget = DebInstallerMainView(
            controller=self.controller,
            storage=self.storage,
            initial_deb_path=initial_deb_path,
            parent=self
        )
        self.content_widget.title_changed.connect(self.set_title)
        self.content_widget.close_requested.connect(self.close)

        self.set_content_widget(self.content_widget)

    def set_title(self, title: str):
        """Sets window title and header bar title label."""
        full_title = f"{title} - Artan Linux" if not title.endswith("Artan Linux") else title
        self.setWindowTitle(full_title)
        if hasattr(self, "header_bar") and self.header_bar:
            self.header_bar.set_title(title)

    def load_package(self, path: Union[str, Path]):
        """Delegates package loading to main view and controller."""
        self.content_widget.load_package(path)

    @property
    def stack(self):
        return self.content_widget.stack

    @property
    def current_package(self) -> Optional[DebPackage]:
        return self.content_widget.current_package

    def toggle_settings(self):
        """Toggles between Settings and main content views."""
        self.content_widget.toggle_settings()

    def show_settings(self):
        """Switches view to Settings."""
        self.content_widget.show_settings()

    def hide_settings(self):
        """Switches back from Settings."""
        self.content_widget.hide_settings()

    def is_settings_open(self) -> bool:
        """Returns True if settings view is open."""
        return self.content_widget.is_settings_open()

    def retranslate_ui(self):
        title_str = (
            f"{self.current_package.package_name} - {_('Package Installer')}"
            if self.current_package else _("Package Installer")
        )
        self.set_title(title_str)
        if hasattr(self, "content_widget"):
            self.content_widget.retranslate_ui()


# Compatibility alias
DebInstallerWindow = VitreDebInstallerWindow


def create_debinstaller_widget(
    initial_deb_path: Optional[Path] = None,
    theme=None
) -> DebInstallerMainView:
    """
    Factory creating an embedded .deb package installer widget for VitreWindowContainer.
    Used by src/vitre_shell/main.py:2272.
    """
    return DebInstallerMainView(initial_deb_path=initial_deb_path, theme=theme)
