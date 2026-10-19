# -*- coding: utf-8 -*-
"""
Vitre Package Installer - Main Window & Embedded Content Widget
Integrates Drop Zone, Package Details & Actions View, Live Log Stream,
and acrylic frosted glass backdrop matching Vitre Desktop Environment.
Can run standalone or embedded directly inside the Vitre Window Manager.
"""

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal, QSize, QPoint, QRect
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget, QFileDialog, QMessageBox
)
from PySide6.QtGui import (
    QDragEnterEvent, QDropEvent, QKeySequence, QShortcut,
    QMouseEvent, QCursor, QIcon
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_debinstaller.models import DebPackage
from src.vitre_debinstaller.extractor import DebExtractor
from src.vitre_debinstaller.widgets.drop_zone import DebDropZone
from src.vitre_debinstaller.widgets.package_view import PackageDetailsWidget
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class DebInstallerContentWidget(QWidget):
    """
    Core content widget for Vitre Package Installer.
    Can run embedded inside VitreWindowContainer or standalone inside VitreDebInstallerWindow.
    """
    package_loaded = Signal(object)  # DebPackage
    title_changed = Signal(str)

    DEFAULT_WIDTH = 760
    DEFAULT_HEIGHT = 580

    def __init__(self, initial_deb_path: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._container = None
        self.current_package: Optional[DebPackage] = None

        self.setObjectName("debInstallerContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.setProperty("has_internal_scroll", True)
        self._init_ui()

        try:
            from src.vitre_locales import subscribe as vl_subscribe, unsubscribe as vl_unsubscribe
            vl_subscribe(self.retranslate_ui)
            self.destroyed.connect(lambda: vl_unsubscribe(self.retranslate_ui))
        except Exception:
            pass

        if initial_deb_path:
            self.load_package(initial_deb_path)

    def retranslate_ui(self):
        self.btn_back_dropzone.setText(_("Choose Another Package"))
        self.btn_open_file.setText(_("Open Package..."))
        if hasattr(self, "drop_zone"):
            self.drop_zone.retranslate_ui()
        if hasattr(self, "package_view"):
            self.package_view.retranslate_ui()
        title_str = f"{self.current_package.package_name} - {_('Package Installer')}" if self.current_package else _("Package Installer")
        self.title_changed.emit(title_str)
        if self._container and hasattr(self._container, "set_title"):
            self._container.set_title(title_str)
        p = self.window()
        if p and hasattr(p, "set_title") and p is not self:
            p.set_title(title_str)

    def attach_to_container(self, container):
        """Called by VitreWindowContainer when embedded into the system window manager."""
        self._container = container
        if self.current_package:
            container.set_title(f"{self.current_package.package_name} - {_('Package Installer')}")
        else:
            container.set_title(_("Package Installer"))

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # -------------------------------------------------------------
        # 1. Subtle Header Action Bar (Back / Open Package)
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

        # Left: Back to Drop Zone button (shown on Page 1)
        self.btn_back_dropzone = QPushButton(self.toolbar)
        self.btn_back_dropzone.setCursor(Qt.PointingHandCursor)
        self.btn_back_dropzone.setFixedHeight(30)
        self.btn_back_dropzone.setText(_("Choose Another Package"))
        self.btn_back_dropzone.setIcon(SvgIconHelper.icon("arrow_left", color="#cbd5e1", size=14))
        self.btn_back_dropzone.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                color: #cbd5e1;
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.14);
                color: #ffffff;
            }
        """)
        self.btn_back_dropzone.clicked.connect(self._reset_to_drop_zone)
        self.btn_back_dropzone.hide()
        tb_layout.addWidget(self.btn_back_dropzone)

        tb_layout.addStretch()

        # Right: "Open Package..." Button
        self.btn_open_file = QPushButton(_("Open Package..."), self.toolbar)
        self.btn_open_file.setCursor(Qt.PointingHandCursor)
        self.btn_open_file.setFixedHeight(30)
        self.btn_open_file.setIcon(SvgIconHelper.icon("folder", color="#38bdf8", size=14))
        self.btn_open_file.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #f8fafc;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.16);
                color: #ffffff;
            }
        """)
        self.btn_open_file.clicked.connect(self._on_browse_file)
        tb_layout.addWidget(self.btn_open_file)

        root_layout.addWidget(self.toolbar)

        # -------------------------------------------------------------
        # 2. Error Banner (Dismissible)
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

        err_close_btn = QPushButton("✕", self.error_banner)
        err_close_btn.setFixedSize(20, 20)
        err_close_btn.setCursor(Qt.PointingHandCursor)
        err_close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #fca5a5;
                font-weight: 700;
                border: none;
            }
            QPushButton:hover { color: #ffffff; }
        """)
        err_close_btn.clicked.connect(self.error_banner.hide)
        err_layout.addWidget(err_close_btn)

        self.error_banner.hide()
        root_layout.addWidget(self.error_banner)

        # -------------------------------------------------------------
        # 3. Stack Container: Drop Zone (0) & Details View (1)
        # -------------------------------------------------------------
        self.stack = QStackedWidget(self)

        # Page 0: Drop Target
        self.drop_zone = DebDropZone(self.stack)
        self.drop_zone.package_selected.connect(self.load_package)
        self.stack.addWidget(self.drop_zone)

        # Page 1: Details & Installer
        self.package_view = PackageDetailsWidget(self.stack)
        self.package_view.open_another_requested.connect(self._reset_to_drop_zone)
        self.stack.addWidget(self.package_view)

        root_layout.addWidget(self.stack, 1)

        # Keyboard Shortcut: Ctrl+O to open file
        QShortcut(QKeySequence("Ctrl+O"), self, self._on_browse_file)

    def load_package(self, path: Path):
        """Inspects and displays package metadata for the given .deb file."""
        self.error_banner.hide()
        path = Path(path).resolve()

        try:
            pkg = DebExtractor.parse_deb(path)
            self.current_package = pkg
            self.package_view.set_package(pkg)
            self.stack.setCurrentIndex(1)
            self.btn_back_dropzone.show()

            title_str = f"{pkg.package_name} - {_('Package Installer')}"
            self.title_changed.emit(title_str)
            if self._container and hasattr(self._container, "set_title"):
                self._container.set_title(title_str)
            p = self.window()
            if p and hasattr(p, "set_title") and p is not self:
                p.set_title(title_str)

            self.package_loaded.emit(pkg)
        except Exception as e:
            self._show_error(_("Could not read package '{file}': {error}", file=path.name, error=str(e)))

    def _reset_to_drop_zone(self):
        self.stack.setCurrentIndex(0)
        self.btn_back_dropzone.hide()
        self.current_package = None

        title_str = _("Package Installer")
        self.title_changed.emit(title_str)
        if self._container and hasattr(self._container, "set_title"):
            self._container.set_title(title_str)
        p = self.window()
        if p and hasattr(p, "set_title") and p is not self:
            p.set_title(title_str)

    def _on_browse_file(self):
        title = _("Select Debian Package")
        directory = str(Path.home() / "Downloads")
        filter_str = _("Debian Packages (*.deb);;All Files (*)")
        file_path = ""
        try:
            from src.vitre_ui.dialogs.dialog import VitreFileDialog
            file_path, _filter = VitreFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        except Exception:
            file_path, _filter = QFileDialog.getOpenFileName(
                self,
                title,
                directory,
                filter_str
            )
        if file_path:
            self.load_package(Path(file_path))

    def _show_error(self, message: str):
        self.err_lbl.setText(message)
        self.error_banner.show()

    # -------------------------------------------------------------
    # Drag and Drop Handlers
    # -------------------------------------------------------------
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


class _DebInstallerStandaloneTitleBar(QFrame):
    """Standalone drag-enabled titlebar for VitreDebInstallerWindow."""

    def __init__(self, window: QMainWindow, parent=None):
        super().__init__(parent)
        self.window = window
        self._drag_pos = None
        self.setFixedHeight(48)
        self.setObjectName("debInstallerTitleBar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        # App Icon
        icon_lbl = QLabel(self)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("package", "#38bdf8", 16))
        icon_lbl.setFixedSize(16, 16)
        layout.addWidget(icon_lbl)

        # Title
        self.title_lbl = QLabel(_("Package Installer") + " - Artan Linux", self)
        self.title_lbl.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 700;")
        layout.addWidget(self.title_lbl)
        layout.addStretch(1)

        # Minimize Button
        self.btn_min = QPushButton(self)
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#ffffff", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_min.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
            QPushButton:hover { background: rgba(255, 255, 255, 0.18); }
        """)
        self.btn_min.clicked.connect(self.window.showMinimized)
        layout.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        # Maximize Button
        self.btn_max = QPushButton(self)
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#ffffff", 12))
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_max.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
            QPushButton:hover { background: rgba(255, 255, 255, 0.18); }
        """)
        self.btn_max.clicked.connect(self._toggle_maximize)
        layout.addWidget(self.btn_max, 0, Qt.AlignVCenter)

        # Close Button
        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }
            QPushButton:hover { background: rgba(239, 68, 68, 0.88); }
        """)
        self.btn_close.clicked.connect(self.window.close)
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self.setStyleSheet("""
            QFrame#debInstallerTitleBar {
                background: transparent;
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
        """)

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self.window)

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.handle_titlebar_context_menu(gp)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e: QMouseEvent):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.window.move(self.window.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e: QMouseEvent):
        self._drag_pos = None
        e.accept()

    def mouseDoubleClickEvent(self, e: QMouseEvent):
        if e.button() == Qt.LeftButton:
            self._toggle_maximize()
            e.accept()


class VitreDebInstallerWindow(FrostedGlassMixin, QMainWindow):
    """
    Standalone Desktop Window for Vitre .deb Package Installer.
    Hosts _DebInstallerStandaloneTitleBar and DebInstallerContentWidget.
    """

    def __init__(self, initial_deb_path: Optional[Path] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Package Installer") + " - Artan Linux")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(DebInstallerContentWidget.DEFAULT_WIDTH, DebInstallerContentWidget.DEFAULT_HEIGHT)
        self.setMinimumSize(600, 460)

        self._init_ui(initial_deb_path)

        try:
            from src.vitre_locales import subscribe as vl_subscribe, unsubscribe as vl_unsubscribe
            vl_subscribe(self.retranslate_ui)
            self.destroyed.connect(lambda: vl_unsubscribe(self.retranslate_ui))
        except Exception:
            pass
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "title_bar", None))

    def retranslate_ui(self):
        title_str = f"{self.current_package.package_name} - {_('Package Installer')}" if self.current_package else _("Package Installer")
        self.setWindowTitle(f"{title_str} - Artan Linux")
        if hasattr(self, "title_bar") and hasattr(self.title_bar, "title_lbl"):
            self.title_bar.title_lbl.setText(f"{title_str} - Artan Linux")
        if hasattr(self, "content_widget"):
            self.content_widget.retranslate_ui()

    def _init_ui(self, initial_deb_path: Optional[Path] = None):
        central = QWidget(self)
        central.setObjectName("debInstallerCentral")
        central.setStyleSheet("""
            QWidget#debInstallerCentral { background: transparent; }
        """)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        # Titlebar
        self.title_bar = _DebInstallerStandaloneTitleBar(self, central)
        layout.addWidget(self.title_bar)

        # Main Content Widget
        self.content_widget = DebInstallerContentWidget(initial_deb_path=initial_deb_path, parent=central)
        layout.addWidget(self.content_widget, 1)

        try:
            enable_window_blur(self)
        except Exception:
            pass

    def set_title(self, title: str):
        self.setWindowTitle(f"{title} - Artan Linux")
        if hasattr(self, "title_bar") and hasattr(self.title_bar, "title_lbl"):
            self.title_bar.title_lbl.setText(f"{title} - Artan Linux")

    def load_package(self, path: Path):
        self.content_widget.load_package(path)

    @property
    def stack(self):
        return self.content_widget.stack

    @property
    def current_package(self):
        return self.content_widget.current_package


DebInstallerWindow = VitreDebInstallerWindow


def create_debinstaller_widget(initial_deb_path: Optional[Path] = None, theme=None) -> DebInstallerContentWidget:
    """Factory creating an embedded .deb package installer widget for VitreWindowContainer."""
    return DebInstallerContentWidget(initial_deb_path=initial_deb_path, theme=theme)
