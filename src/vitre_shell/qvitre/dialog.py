"""
Vitre Desktop Environment - QVitreDialog & QVitreFileDialog
Modern, theme-reactive, frosted-glass acrylic dialogs for embedded apps and windows.

Features:
  - Live Gaussian-blurred acrylic frosted glass background (SharedBlurProvider)
  - 14px rounded corners with active specular highlight glass border
  - Sizable and movable with sleek drag-enabled titlebar (icon, title, close ✕ button)
  - Automatic registration with parent VitreWindowContainer for z-order and focus management
  - Full modal hierarchy: parent window focus automatically brings dialog to the front
  - Complete drop-in file picker (QVitreFileDialog) with places, file listing, search, and filters
"""

import os
import sys
from pathlib import Path
from typing import Optional, List, Tuple, Union

from PySide6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QLineEdit, QListWidget, QListWidgetItem, QSplitter,
    QGraphicsDropShadowEffect, QApplication, QFileDialog, QComboBox
)
from PySide6.QtCore import Qt, QPoint, QRect, QSize, Signal, QEvent, QTimer
from PySide6.QtGui import (
    QPainter, QColor, QPainterPath, QPen, QBrush, QMouseEvent,
    QCursor, QPixmap, QIcon, QFont
)

from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


class QVitreDialogTitleBar(QFrame):
    """Sleek drag-enabled titlebar for frosted glass acrylic dialogs."""
    def __init__(self, dialog: 'QVitreDialog', title: str = "", icon_name: str = "app", parent=None):
        super().__init__(parent)
        self.dialog = dialog
        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._window_start_pos = QPoint()

        self.setObjectName("vitreDialogTitleBar")
        self.setFixedHeight(40)
        self.setMouseTracking(True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        # Icon
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(18, 18)
        self.icon_lbl.setScaledContents(True)
        self.icon_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)
        self.set_icon(icon_name)

        # Title
        self.title_lbl = QLabel(title)
        self.title_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; background: transparent; border: none;")
        layout.addWidget(self.title_lbl, 1)

        # Close button (✕)
        self.btn_close = QPushButton()
        self.btn_close.setObjectName("vitreDialogCloseBtn")
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(_("Close"))
        self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self.dialog.reject)
        layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self.update_theme()

    def set_icon(self, icon_name: str):
        mode = getattr(self.dialog.theme, "mode", "dark") if self.dialog.theme else "dark"
        col = "#0284c7" if mode == "light" else "#38bdf8"
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, col, 16))

    def set_title(self, title: str):
        self.title_lbl.setText(title)

    def update_theme(self):
        theme = self.dialog.theme
        mode = getattr(theme, "mode", "dark") if theme else "dark"
        is_light = (mode == "light")
        icon_col = "#475569" if is_light else "#cbd5e1"
        btn_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
        btn_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"
        text_col = "#0f172a" if is_light else "#f8fafc"

        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {text_col}; background: transparent; border: none;")
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", icon_col, 12))
        self.btn_close.setStyleSheet(f"""
            QPushButton#vitreDialogCloseBtn {{
                background: {btn_bg};
                border: 1px solid {btn_border};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton#vitreDialogCloseBtn:hover {{
                background: rgba(239, 68, 68, 0.88);
                border-color: #ef4444;
            }}
            QPushButton#vitreDialogCloseBtn:pressed {{
                background: #dc2626;
                border-color: #b91c1c;
            }}
        """)

        bg_col = "rgba(255, 255, 255, 0.18)" if is_light else "rgba(255, 255, 255, 0.03)"
        border_b = "1px solid rgba(0, 0, 0, 0.08)" if is_light else "1px solid rgba(255, 255, 255, 0.08)"
        self.setStyleSheet(f"""
            QFrame#vitreDialogTitleBar {{
                background: {bg_col};
                border-bottom: {border_b};
                border-top-left-radius: 14px;
                border-top-right-radius: 14px;
            }}
        """)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.dialog.pos()
            self.dialog.raise_()
            self.dialog.activateWindow()
            self.grabMouse()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            p = self.dialog.parentWidget()
            if p:
                new_x = max(0, min(new_pos.x(), p.width() - self.dialog.width()))
                new_y = max(32, min(new_pos.y(), p.height() - self.dialog.height()))
                self.dialog.move(new_x, new_y)
            else:
                self.dialog.move(new_pos)
            self.dialog.update()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._is_dragging:
            self._is_dragging = False
            self.releaseMouse()
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class QVitreDialog(QDialog):
    """
    Frosted-glass acrylic dialog with live Gaussian blur, 14px rounded corners,
    titlebar, theme responsiveness, and container z-order/focus registration.
    """
    def __init__(self, title: str = "", icon_name: str = "app", theme=None, parent: Optional[QWidget] = None, modal: bool = True):
        # Resolve desktop and container
        desktop = None
        parent_container = None
        curr = parent
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    parent_container = curr
                    desktop = curr.parentWidget()
                    break
                if hasattr(curr, "window_manager") or hasattr(curr, "bridge"):
                    desktop = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        if not desktop and parent:
            desktop = parent.window()

        super().__init__(desktop or parent)
        self._parent_container = parent_container
        self.theme = theme or getattr(parent, "theme", None) or (getattr(desktop, "theme", None) if desktop else None)
        self.icon_name = icon_name
        self._is_modal = modal
        self._is_active = True
        self._cached_preview_pixmap: Optional[QPixmap] = None
        self._initial_positioned = False

        self.setWindowTitle(title)
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(modal)

        # Drop shadow
        try:
            from src.vitre_shell.core.config import config as _cfg
            self._shadows_enabled: bool = bool(_cfg.get("theme.shadowsEnabled", True))
        except Exception:
            self._shadows_enabled: bool = True

        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setOffset(0, 8)
        self.shadow.setBlurRadius(28)
        self.shadow.setColor(QColor(0, 0, 0, 100))
        self.shadow.setEnabled(self._shadows_enabled)
        self.setGraphicsEffect(self.shadow)

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("shadows_changed", self.set_shadow_enabled)
        except Exception:
            pass

        # Layout
        self._root_layout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(1, 1, 1, 1)
        self._root_layout.setSpacing(0)

        # Titlebar
        self.titlebar = QVitreDialogTitleBar(self, title, icon_name, self)
        self._root_layout.addWidget(self.titlebar)

        # Content area
        self.content_widget = QWidget(self)
        self.content_widget.setObjectName("vitreDialogContent")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(16, 16, 16, 16)
        self.content_layout.setSpacing(12)
        self._root_layout.addWidget(self.content_widget, 1)

        # Auto register with parent VitreWindowContainer
        if not self._parent_container:
            self._parent_container = self._find_parent_container()
        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=modal)

    def _find_parent_container(self):
        """Finds the VitreWindowContainer hosting this dialog's parent widget."""
        curr = self.parentWidget()
        while curr:
            from src.vitre_shell.window_manager.container import VitreWindowContainer
            if isinstance(curr, VitreWindowContainer):
                return curr
            curr = curr.parentWidget()
        return None

    def set_title(self, title: str):
        self.setWindowTitle(title)
        self.titlebar.set_title(title)

    def set_icon(self, icon_name: str):
        self.icon_name = icon_name
        self.titlebar.set_icon(icon_name)

    def mousePressEvent(self, event):
        self.raise_()
        if hasattr(self, "activateWindow"):
            self.activateWindow()
        super().mousePressEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_initial_positioned", False):
            self._initial_positioned = True
            p = self.parentWidget()
            if self._parent_container:
                cg = self._parent_container.geometry()
                cx = cg.x() + (cg.width() - self.width()) // 2
                cy = cg.y() + (cg.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
            elif p:
                cx = (p.width() - self.width()) // 2
                cy = (p.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
        self.raise_()
        if hasattr(self, "activateWindow"):
            self.activateWindow()
        self.update()
        QTimer.singleShot(100, self._update_cached_pixmap)
        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=self._is_modal)

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._parent_container and hasattr(self._parent_container, "unregister_child_dialog"):
            self._parent_container.unregister_child_dialog(self)

    def set_shadow_enabled(self, enabled: bool):
        """Toggles dialog drop shadow on or off in response to system settings."""
        self._shadows_enabled = bool(enabled)
        if hasattr(self, "shadow") and self.shadow:
            self.shadow.setEnabled(self._shadows_enabled)
        self.update()

    def closeEvent(self, event):
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("shadows_changed", self.set_shadow_enabled)
        except Exception:
            pass
        if self._parent_container and hasattr(self._parent_container, "unregister_child_dialog"):
            self._parent_container.unregister_child_dialog(self)
        super().closeEvent(event)

    def _update_cached_pixmap(self):
        try:
            if self.isVisible() and self.width() > 0 and self.height() > 0:
                self._cached_preview_pixmap = self.grab()
        except Exception:
            pass

    def paintEvent(self, event):
        painter = QPainter(self)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        is_shadow_on = getattr(self, "_shadows_enabled", True)
        if is_light:
            tint = QColor(248, 250, 252, 170)
            accent_hex = getattr(self.theme, "accent", "#3b82f6") if self.theme else "#3b82f6"
            if self._is_active:
                border_col = QColor(accent_hex)
                border_w = 2.0
            else:
                border_col = QColor(0, 0, 0, 50) if not is_shadow_on else QColor(0, 0, 0, 25)
                border_w = 1.0
        else:
            tint = QColor(15, 20, 30, 160)
            if self._is_active:
                border_col = QColor(56, 189, 248, 210)
                border_w = 2.0
            else:
                border_col = QColor(255, 255, 255, 60) if not is_shadow_on else QColor(255, 255, 255, 30)
                border_w = 1.0

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        desktop_pos = self.pos()
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=desktop_pos,
            tint_color=tint,
            border_color=border_col,
            corner_radius=14,
            blur_enabled=blur_on,
            border_width=border_w
        )


class QVitreFileDialog(QVitreDialog):
    """
    Modern Frosted-Glass Acrylic File/Folder Picker Dialog matching Vitre aesthetics.
    """
    file_selected = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = "",
        save_mode: bool = False,
        select_folder: bool = False,
        theme=None
    ):
        if title:
            dlg_title = _(title)
        else:
            dlg_title = _("Save File") if save_mode else (_("Select Folder") if select_folder else _("Select File"))
        super().__init__(title=dlg_title, icon_name="folder", theme=theme, parent=parent, modal=True)
        self.resize(720, 480)
        self.setMinimumSize(560, 360)
        self.save_mode = save_mode
        self.select_folder = select_folder
        self.selected_path: Optional[str] = None

        # Parse directory and optional pre-selected filename
        self._init_filename = ""
        if directory and os.path.exists(directory):
            p_dir = Path(directory).resolve()
            if p_dir.is_file():
                self._init_filename = p_dir.name
                self.current_dir = p_dir.parent
            else:
                self.current_dir = p_dir
        else:
            self.current_dir = Path.home().resolve()

        # Parse filters
        self.filter_str = filter_str
        self._parsed_exts = self._parse_filter_extensions(filter_str)

        self._build_ui()
        self._refresh_file_list()

    def _parse_filter_extensions(self, filter_str: str) -> List[str]:
        exts = []
        if not filter_str:
            return exts
        import re
        matches = re.findall(r"\*\.([a-zA-Z0-9]+)", filter_str)
        return [f".{m.lower()}" for m in matches]

    def _build_ui(self):
        splitter = QSplitter(Qt.Horizontal, self.content_widget)
        splitter.setHandleWidth(2)

        # 1. Left Sidebar: Places
        left_pane = QWidget(splitter)
        left_layout = QVBoxLayout(left_pane)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(4)

        lbl_places = QLabel(_("Places"))
        lbl_places.setStyleSheet("font-size: 11px; font-weight: 700; color: #94a3b8; padding: 2px 6px;")
        left_layout.addWidget(lbl_places)

        self.places_list = QListWidget(left_pane)
        self.places_list.setFixedWidth(160)
        self.places_list.setObjectName("filePlacesList")
        self._populate_places()
        self.places_list.itemClicked.connect(self._on_place_clicked)
        left_layout.addWidget(self.places_list, 1)

        splitter.addWidget(left_pane)

        # 2. Right Pane: Navigation, File List, and Action Buttons
        right_pane = QWidget(splitter)
        right_layout = QVBoxLayout(right_pane)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(8)

        # Top Nav Bar
        nav_bar = QHBoxLayout()
        nav_bar.setSpacing(6)

        self.btn_up = QPushButton()
        self.btn_up.setObjectName("fileDialogUpBtn")
        self.btn_up.setFixedSize(46, 34)
        self.btn_up.setIconSize(QSize(16, 16))
        self.btn_up.setToolTip(_("Up One Level"))
        self.btn_up.setIcon(SvgIconHelper.icon("arrow_up", "#38bdf8", 16))
        self.btn_up.clicked.connect(self._go_up)
        nav_bar.addWidget(self.btn_up)

        self.path_edit = QLineEdit(str(self.current_dir))
        self.path_edit.setFixedHeight(34)
        self.path_edit.setPlaceholderText(_("Search or enter path..."))
        self.path_edit.returnPressed.connect(self._on_path_edit_entered)
        nav_bar.addWidget(self.path_edit, 1)

        right_layout.addLayout(nav_bar)

        # File List
        self.file_list = QListWidget(right_pane)
        self.file_list.setObjectName("fileItemsList")
        self.file_list.itemDoubleClicked.connect(self._on_file_double_clicked)
        self.file_list.itemSelectionChanged.connect(self._on_selection_changed)
        right_layout.addWidget(self.file_list, 1)

        # Bottom Filename & Action Row
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)

        lbl_fn = QLabel(_("File Name:"))
        lbl_fn.setStyleSheet("font-size: 13px; font-weight: 500;")
        bottom_row.addWidget(lbl_fn)

        self.fn_edit = QLineEdit(self._init_filename)
        self.fn_edit.setFixedHeight(34)
        self.fn_edit.setPlaceholderText(_("File name..."))
        self.fn_edit.returnPressed.connect(self._confirm_selection)
        bottom_row.addWidget(self.fn_edit, 1)

        # Filter combo
        raw_filters = [f.strip() for f in self.filter_str.split(";;") if f.strip()]
        if not raw_filters:
            raw_filters = [f"{_('All Files')} (*.*)"]
        self.combo_filter = QComboBox()
        self.combo_filter.setFixedHeight(34)
        for f in raw_filters:
            self.combo_filter.addItem(f)
        self._parsed_exts = self._parse_filter_extensions(raw_filters[0])
        self.combo_filter.currentIndexChanged.connect(self._on_filter_changed)
        bottom_row.addWidget(self.combo_filter)

        self.btn_cancel = QPushButton(_("Cancel"))
        self.btn_cancel.setFixedHeight(34)
        self.btn_cancel.clicked.connect(self.reject)
        bottom_row.addWidget(self.btn_cancel)

        ok_text = _("Save") if self.save_mode else (_("Select") if self.select_folder else _("Open"))
        self.btn_ok = QPushButton(ok_text)
        self.btn_ok.setFixedHeight(34)
        self.btn_ok.setStyleSheet("background: #0284c7; color: #ffffff; font-weight: 600; border-radius: 8px; padding: 0px 16px;")
        self.btn_ok.clicked.connect(self._confirm_selection)
        bottom_row.addWidget(self.btn_ok)

        right_layout.addLayout(bottom_row)
        splitter.addWidget(right_pane)

        self.content_layout.addWidget(splitter, 1)

        self._apply_theme_styling()

    def _on_filter_changed(self, index: int):
        f_text = self.combo_filter.itemText(index)
        self._parsed_exts = self._parse_filter_extensions(f_text)
        self._refresh_file_list()

    def _populate_places(self):
        self.places_list.clear()
        home = Path.home()

        def _get_user_dir(names: List[str]) -> Optional[Path]:
            for n in names:
                p = home / n
                if p.exists() and p.is_dir():
                    return p
            return None

        places = [
            (_("Home"), home, "home"),
            (_("Desktop"), _get_user_dir(["Desktop", "Masaüstü"]) or (home / "Desktop"), "monitor"),
            (_("Documents"), _get_user_dir(["Documents", "Belgeler"]) or (home / "Documents"), "file_text"),
            (_("Downloads"), _get_user_dir(["Downloads", "İndirilenler"]) or (home / "Downloads"), "download"),
            (_("Pictures"), _get_user_dir(["Pictures", "Resimler"]) or (home / "Pictures"), "image"),
            (_("Music"), _get_user_dir(["Music", "Müzik"]) or (home / "Music"), "audio"),
            (_("Videos"), _get_user_dir(["Videos", "Videolar"]) or (home / "Videos"), "video"),
        ]
        for name, p, icon_name in places:
            if p and p.exists():
                item = QListWidgetItem(SvgIconHelper.icon(icon_name, "#38bdf8", 16), name)
                item.setData(Qt.UserRole, str(p))
                self.places_list.addItem(item)

    def _on_place_clicked(self, item: QListWidgetItem):
        path_str = item.data(Qt.UserRole)
        if path_str and os.path.isdir(path_str):
            self.current_dir = Path(path_str)
            self.path_edit.setText(str(self.current_dir))
            self._refresh_file_list()

    def _go_up(self):
        parent = self.current_dir.parent
        if parent and parent != self.current_dir and parent.exists():
            self.current_dir = parent
            self.path_edit.setText(str(self.current_dir))
            self._refresh_file_list()

    def _on_path_edit_entered(self):
        cand = Path(self.path_edit.text().strip())
        if cand.exists() and cand.is_dir():
            self.current_dir = cand
            self._refresh_file_list()
        else:
            self.path_edit.setText(str(self.current_dir))

    def _refresh_file_list(self):
        self.file_list.clear()
        try:
            entries = sorted(list(self.current_dir.iterdir()), key=lambda e: (not e.is_dir(), e.name.lower()))
        except Exception:
            return

        for entry in entries:
            try:
                name = entry.name
                if name.startswith(".") and not name.startswith(".."):
                    continue  # skip hidden
                if entry.is_dir():
                    item = QListWidgetItem(SvgIconHelper.icon("folder", "#f59e0b", 16), name)
                    item.setData(Qt.UserRole, str(entry))
                    self.file_list.addItem(item)
                elif not self.select_folder:
                    ext = entry.suffix.lower()
                    if self._parsed_exts and ext not in self._parsed_exts:
                        continue
                    item = QListWidgetItem(SvgIconHelper.icon("file", "#38bdf8", 16), name)
                    item.setData(Qt.UserRole, str(entry))
                    self.file_list.addItem(item)
            except Exception:
                continue

        if self.file_list.count() == 0:
            empty_item = QListWidgetItem(SvgIconHelper.icon("folder", "#94a3b8", 16), _("This folder is empty"))
            empty_item.setFlags(Qt.NoItemFlags)
            self.file_list.addItem(empty_item)

    def _on_selection_changed(self):
        items = self.file_list.selectedItems()
        if items:
            item = items[0]
            path_str = item.data(Qt.UserRole)
            if path_str:
                p = Path(path_str)
                if not p.is_dir() or self.select_folder:
                    self.fn_edit.setText(p.name)

    def _on_file_double_clicked(self, item: QListWidgetItem):
        path_str = item.data(Qt.UserRole)
        if not path_str:
            return
        p = Path(path_str)
        if p.is_dir():
            if self.select_folder and self.fn_edit.text() == p.name:
                self.selected_path = str(p)
                self.file_selected.emit(self.selected_path)
                self.accept()
            else:
                self.current_dir = p
                self.path_edit.setText(str(self.current_dir))
                self._refresh_file_list()
        else:
            self.selected_path = str(p)
            self.file_selected.emit(self.selected_path)
            self.accept()

    def _confirm_selection(self):
        if self.select_folder:
            selected_items = self.file_list.selectedItems()
            if selected_items:
                path_str = selected_items[0].data(Qt.UserRole)
                if path_str and Path(path_str).is_dir():
                    self.selected_path = path_str
                    self.file_selected.emit(self.selected_path)
                    self.accept()
                    return
            self.selected_path = str(self.current_dir)
            self.file_selected.emit(self.selected_path)
            self.accept()
            return

        fn = self.fn_edit.text().strip()
        if not fn:
            return
        target = self.current_dir / fn
        if self.save_mode:
            if not target.suffix and self._parsed_exts:
                target = target.with_suffix(self._parsed_exts[0])
            self.selected_path = str(target)
            self.file_selected.emit(self.selected_path)
            self.accept()
            return
        elif target.exists():
            self.selected_path = str(target)
            self.file_selected.emit(self.selected_path)
            self.accept()

    def _apply_theme_styling(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        bg_card = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        border_col = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"
        text_main = "#0f172a" if is_light else "#f8fafc"

        style = f"""
            QListWidget {{
                background: {bg_card};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_main};
                padding: 4px;
            }}
            QListWidget::item {{
                height: 28px;
                border-radius: 4px;
                padding-left: 6px;
            }}
            QListWidget::item:hover {{
                background: rgba(56, 189, 248, 0.15);
            }}
            QListWidget::item:selected {{
                background: rgba(2, 132, 199, 0.35);
                color: #ffffff;
            }}
            QLineEdit {{
                background: {bg_card};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_main};
                padding: 0px 10px;
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border: 1px solid #0284c7;
            }}
            QComboBox {{
                background: {bg_card};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_main};
                padding: 0px 10px;
                font-size: 12px;
            }}
            QWidget#vitreDialogContent QPushButton {{
                background: {bg_card};
                border: 1px solid {border_col};
                border-radius: 8px;
                color: {text_main};
                padding: 0px 14px;
                font-size: 13px;
            }}
            QWidget#vitreDialogContent QPushButton:hover {{
                background: rgba(56, 189, 248, 0.20);
            }}
            QPushButton#fileDialogUpBtn {{
                padding: 0px;
            }}
        """
        self.setStyleSheet(style)

    @classmethod
    def getOpenFileName(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = ""
    ) -> Tuple[str, str]:
        """Convenience method matching QFileDialog.getOpenFileName signature."""
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)
        dlg = cls(parent=parent, title=title or _("Select File"), directory=directory, filter_str=filter_str, save_mode=False, theme=theme)
        if dlg.exec() == QDialog.Accepted and dlg.selected_path:
            return (dlg.selected_path, filter_str)
        return ("", "")

    @classmethod
    def getSaveFileName(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = "",
        filter_str: str = ""
    ) -> Tuple[str, str]:
        """Convenience method matching QFileDialog.getSaveFileName signature."""
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)
        dlg = cls(parent=parent, title=title or _("Save File"), directory=directory, filter_str=filter_str, save_mode=True, theme=theme)
        if dlg.exec() == QDialog.Accepted and dlg.selected_path:
            return (dlg.selected_path, filter_str)
        return ("", "")

    @classmethod
    def getExistingDirectory(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        directory: str = ""
    ) -> str:
        """Convenience method matching QFileDialog.getExistingDirectory signature."""
        theme = getattr(parent, "theme", None)
        if not theme and parent and hasattr(parent, "window"):
            theme = getattr(parent.window(), "theme", None)
        dlg = cls(parent=parent, title=title or _("Select Folder"), directory=directory, filter_str="", save_mode=False, select_folder=True, theme=theme)
        if dlg.exec() == QDialog.Accepted and dlg.selected_path:
            return dlg.selected_path
        return ""


__all__ = ["QVitreDialog", "QVitreFileDialog", "QVitreDialogTitleBar"]

