# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Main Content View (DebInstallerMainView)
Coordinates the Drop Zone, Package Details, and Inline Settings views inside a QStackedWidget.
Also serves as the embedded content widget for the Vitre desktop window manager.
"""

from pathlib import Path
from typing import Optional, Union

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QFrame, QStackedWidget, QFileDialog
)
from PySide6.QtGui import (
    QDragEnterEvent, QDropEvent, QKeySequence, QShortcut, QCursor
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreTheme, VitrePalette, VitreFileDialog, SvgIconHelper
)
from src.vitre_debinstaller.core.constants import (
    DEFAULT_WIDTH, DEFAULT_HEIGHT, APP_TITLE
)
from src.vitre_debinstaller.data.models.package_model import DebPackage
from src.vitre_debinstaller.data.storage.installer_storage import (
    DebInstallerStorage, deb_installer_storage
)
from src.vitre_debinstaller.controllers.deb_controller import DebInstallerController
from src.vitre_debinstaller.views.drop_zone_view import DebDropZoneView
from src.vitre_debinstaller.views.package_view import DebPackageDetailsView
from src.vitre_debinstaller.views.settings_view import DebInstallerSettingsView


class DebInstallerMainView(QWidget):
    """
    Main View container for Vitre Package Installer.
    Can run standalone inside VitreDebInstallerWindow or embedded directly in VitreWindowContainer.
    """
    package_loaded = Signal(object)  # DebPackage
    title_changed = Signal(str)
    close_requested = Signal()

    DEFAULT_WIDTH = DEFAULT_WIDTH
    DEFAULT_HEIGHT = DEFAULT_HEIGHT

    def __init__(
        self,
        controller: Optional[DebInstallerController] = None,
        storage: Optional[DebInstallerStorage] = None,
        initial_deb_path: Optional[Path] = None,
        theme=None,
        parent=None
    ):
        super().__init__(parent)
        self.theme = theme
        self._container = None
        self.storage = storage or deb_installer_storage
        self.controller = controller or DebInstallerController(storage=self.storage, parent=self)

        self.setObjectName("debInstallerMainView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.setProperty("has_internal_scroll", True)
        self.setCursor(Qt.CursorShape.ArrowCursor)

        self._init_ui()
        self._connect_signals()

        try:
            from src.vitre_locales import subscribe as vl_subscribe, unsubscribe as vl_unsubscribe
            vl_subscribe(self.retranslate_ui)
            self.destroyed.connect(lambda: vl_unsubscribe(self.retranslate_ui))
        except Exception:
            pass

        if initial_deb_path:
            self.load_package(initial_deb_path)

    @property
    def current_package(self) -> Optional[DebPackage]:
        return self.controller.current_package

    def attach_to_container(self, container):
        """Called by VitreWindowContainer when embedded into the desktop window manager."""
        self._container = container
        self._update_container_title()

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # -------------------------------------------------------------
        # 1. Subtle Action Toolbar
        # -------------------------------------------------------------
        self.toolbar = QFrame(self)
        self.toolbar.setFixedHeight(44)
        self.toolbar.setObjectName("debInstallerToolbar")
        self.toolbar.setStyleSheet("""
            QFrame#debInstallerToolbar {
                background: rgba(15, 23, 42, 0.50);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)
        tb_layout = QHBoxLayout(self.toolbar)
        tb_layout.setContentsMargins(16, 0, 16, 0)
        tb_layout.setSpacing(10)

        # Left: Back to Drop Zone button
        self.btn_back_dropzone = VitreButton(
            text=_("Choose Another Package"),
            icon="arrow_left",
            variant="secondary",
            size="small",
            parent=self.toolbar
        )
        self.btn_back_dropzone.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_back_dropzone.clicked.connect(self._reset_to_drop_zone)
        self.btn_back_dropzone.hide()
        tb_layout.addWidget(self.btn_back_dropzone)

        tb_layout.addStretch()

        # Right: Settings button
        self.btn_settings = VitreButton(
            icon="settings",
            variant="ghost",
            size="small",
            parent=self.toolbar
        )
        self.btn_settings.setToolTip(_("Settings (Ctrl+,)"))
        self.btn_settings.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_settings.clicked.connect(self.toggle_settings)
        tb_layout.addWidget(self.btn_settings)

        # Right: Open Package button
        self.btn_open_file = VitreButton(
            text=_("Open Package..."),
            icon="folder",
            variant="secondary",
            size="small",
            parent=self.toolbar
        )
        self.btn_open_file.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_open_file.clicked.connect(self._on_browse_file)
        tb_layout.addWidget(self.btn_open_file)

        root_layout.addWidget(self.toolbar)

        # -------------------------------------------------------------
        # 2. Dismissible Error Banner
        # -------------------------------------------------------------
        self.error_banner = QFrame(self)
        self.error_banner.setStyleSheet("""
            QFrame {
                background: rgba(239, 68, 68, 0.2);
                border-bottom: 1px solid rgba(239, 68, 68, 0.4);
                padding: 8px 16px;
            }
        """)
        err_layout = QHBoxLayout(self.error_banner)
        err_layout.setContentsMargins(16, 8, 16, 8)
        err_layout.setSpacing(10)

        self.err_lbl = QLabel(self.error_banner)
        self.err_lbl.setStyleSheet("color: #fca5a5; font-size: 13px; font-weight: 500;")
        err_layout.addWidget(self.err_lbl, 1)

        err_close_btn = VitreButton(
            text="✕",
            variant="ghost",
            size="small",
            parent=self.error_banner
        )
        err_close_btn.setFixedSize(24, 24)
        err_close_btn.clicked.connect(self.error_banner.hide)
        err_layout.addWidget(err_close_btn)

        self.error_banner.hide()
        root_layout.addWidget(self.error_banner)

        # -------------------------------------------------------------
        # 3. Stack: Drop Zone (0), Package Details (1), Settings (2)
        # -------------------------------------------------------------
        self.stack = QStackedWidget(self)

        # Page 0: Drop Zone View
        self.drop_zone = DebDropZoneView(storage=self.storage, parent=self.stack)
        self.stack.addWidget(self.drop_zone)

        # Page 1: Package Details View
        self.package_view = DebPackageDetailsView(
            controller=self.controller,
            storage=self.storage,
            parent=self.stack
        )
        self.stack.addWidget(self.package_view)

        # Page 2: Settings View
        self.settings_view = DebInstallerSettingsView(
            storage=self.storage,
            parent=self.stack
        )
        self.stack.addWidget(self.settings_view)

        root_layout.addWidget(self.stack, 1)

        # Accelerators
        QShortcut(QKeySequence("Ctrl+O"), self, self._on_browse_file)
        QShortcut(QKeySequence("Ctrl+,"), self, self.toggle_settings)
        QShortcut(QKeySequence("Ctrl+I"), self, self._on_ctrl_install)
        QShortcut(QKeySequence("Escape"), self, self._on_escape_pressed)

    def _connect_signals(self):
        # Drop Zone connection
        self.drop_zone.package_selected.connect(self.load_package)

        # Package View connection
        self.package_view.open_another_requested.connect(self._reset_to_drop_zone)
        self.package_view.close_window_requested.connect(self.close_requested.emit)

        # Settings View connection
        self.settings_view.back_requested.connect(self._on_settings_back)

        # Controller connection
        self.controller.package_loaded.connect(self._on_package_loaded)
        self.controller.error_occurred.connect(self._show_error)

    def load_package(self, path: Union[str, Path]):
        """Inspects and loads a package file."""
        self.error_banner.hide()
        self.controller.load_package(path)

    def _on_package_loaded(self, pkg: DebPackage):
        if hasattr(self, "toolbar") and self.toolbar:
            self.toolbar.show()
        self.stack.setCurrentIndex(1)
        self.btn_back_dropzone.show()
        self.drop_zone.refresh_recent_packages()
        self._update_container_title()
        self.package_loaded.emit(pkg)

    def _reset_to_drop_zone(self):
        self.controller.clear_package()
        if hasattr(self, "toolbar") and self.toolbar:
            self.toolbar.show()
        self.stack.setCurrentIndex(0)
        self.btn_back_dropzone.hide()
        self.drop_zone.refresh_recent_packages()
        self._update_container_title()

    def is_settings_open(self) -> bool:
        """Returns True if settings view is currently active."""
        return self.stack.currentIndex() == 2

    def show_settings(self):
        """Switches inline view to Settings."""
        if not self.is_settings_open():
            self._previous_index = self.stack.currentIndex()
            if hasattr(self, "toolbar") and self.toolbar:
                self.toolbar.hide()
            self.stack.setCurrentIndex(2)
            self.btn_back_dropzone.hide()
            self._update_container_title()

    def hide_settings(self):
        """Switches inline view back to previous view."""
        if self.is_settings_open():
            self._on_settings_back()

    def toggle_settings(self):
        """Switches between settings and previous view."""
        if self.is_settings_open():
            self._on_settings_back()
        else:
            self.show_settings()

    def _on_settings_back(self):
        if hasattr(self, "toolbar") and self.toolbar:
            self.toolbar.show()
        target = getattr(self, "_previous_index", 0)
        self.stack.setCurrentIndex(target)
        if target == 1:
            self.btn_back_dropzone.show()
        else:
            self.btn_back_dropzone.hide()
        self._update_container_title()

    def _on_browse_file(self):
        title = _("Select Debian Package")
        directory = str(Path.home() / "Downloads")
        filter_str = _("Debian Packages (*.deb);;All Files (*)")
        file_path = ""
        try:
            file_path, selected_filter = VitreFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        except Exception:
            file_path, selected_filter = QFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        if file_path:
            self.load_package(Path(file_path))

    def _on_ctrl_install(self):
        if self.stack.currentIndex() == 1 and self.controller.current_package:
            self.controller.start_install()

    def _on_escape_pressed(self):
        if self.stack.currentIndex() == 2:
            self._on_settings_back()
        elif self.stack.currentIndex() == 1:
            self._reset_to_drop_zone()

    def _show_error(self, message: str):
        self.err_lbl.setText(message)
        self.error_banner.show()

    def _update_container_title(self):
        if self.stack.currentIndex() == 2:
            title_str = f"{_('Settings')} - {_('Package Installer')}"
        elif self.current_package:
            title_str = f"{self.current_package.package_name} - {_('Package Installer')}"
        else:
            title_str = _("Package Installer")

        self.title_changed.emit(title_str)
        if self._container and hasattr(self._container, "set_title"):
            self._container.set_title(title_str)
        p = self.window()
        if p and hasattr(p, "set_title") and p is not self:
            p.set_title(title_str)

    def retranslate_ui(self):
        self.btn_back_dropzone.setText(_("Choose Another Package"))
        self.btn_open_file.setText(_("Open Package..."))
        self.btn_settings.setToolTip(_("Settings (Ctrl+,)"))

        if hasattr(self, "drop_zone"):
            self.drop_zone.retranslate_ui()
        if hasattr(self, "package_view"):
            self.package_view.retranslate_ui()
        if hasattr(self, "settings_view"):
            self.settings_view.retranslate_ui()

        self._update_container_title()

    # Drag and drop delegation to current page or drop zone
    def dragEnterEvent(self, event: QDragEnterEvent):
        if self._has_deb_file(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.suffix.lower() == ".deb" and p.is_file():
                event.acceptProposedAction()
                self.load_package(p)
                return
        event.ignore()

    def _has_deb_file(self, event: QDragEnterEvent) -> bool:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".deb"):
                    return True
        return False


# Compatibility alias
DebInstallerContentWidget = DebInstallerMainView
