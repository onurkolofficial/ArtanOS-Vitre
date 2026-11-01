"""
Vitre Files - Navigation Places Sidebar
Frosted glass acrylic sidebar for quick navigation across system locations, drives, and bookmarks.
"""

import json
import os
import sys
from pathlib import Path
from typing import List, Tuple, Optional

from PySide6.QtWidgets import (
    QWidget, QScrollArea
)
from PySide6.QtCore import Qt, Signal, QSize, QMimeData, QUrl
from PySide6.QtGui import QColor, QCursor, QDragEnterEvent, QDragMoveEvent, QDragLeaveEvent, QDropEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_files.core import ensure_default_user_folders
from src.vitre_ui.controls.scrollbar import VitreScrollBar, apply_vitre_scrollbar_style
from src.vitre_ui import VitreCard, VitreButton, VitreText, VitreLayout


class SidebarNavButton(VitreButton):
    """Navigation button in Places sidebar with drag-and-drop drop support."""
    items_dropped = Signal(list, object)  # (sources: List[Path], dest: Path)

    def __init__(self, loc_id: str, title: str, icon_name: str, path: Path, parent=None):
        super().__init__(text=title, parent=parent, variant="ghost", align="left")
        self.loc_id = loc_id
        self.location_path = Path(path).resolve()
        self.setObjectName("sidebarNavBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(str(path))
        self.setProperty("location_path", str(path))
        self.setProperty("icon_name", icon_name)
        self.setProperty("align", "left")
        self._horizontal_padding = 10.0
        self.setAcceptDrops(True)

    def _extract_drag_paths(self, mime: QMimeData) -> List[Path]:
        paths = []
        if mime.hasFormat("application/x-vitre-files"):
            try:
                raw = mime.data("application/x-vitre-files").data().decode("utf-8")
                paths = [Path(p) for p in json.loads(raw)]
            except Exception:
                pass
        elif mime.hasUrls():
            paths = [Path(u.toLocalFile()) for u in mime.urls() if u.toLocalFile()]
        elif mime.hasText():
            try:
                paths = [Path(p) for p in json.loads(mime.text())]
            except Exception:
                paths = [Path(mime.text())]
        return [p for p in paths if p.exists()]

    def dragEnterEvent(self, event: QDragEnterEvent):
        sources = self._extract_drag_paths(event.mimeData())
        if sources and self.location_path.exists():
            self.setProperty("drag_over", True)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent):
        sources = self._extract_drag_paths(event.mimeData())
        if sources and self.location_path.exists():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.setProperty("drag_over", False)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self.setProperty("drag_over", False)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

        sources = self._extract_drag_paths(event.mimeData())
        if sources and self.location_path.exists():
            from src.vitre_files.core import FileOperations
            if self.loc_id == "trash":
                ok = FileOperations.trash_or_delete_items(sources, is_async=False)
            else:
                ok = FileOperations.move_items(sources, self.location_path, is_async=False)
            if ok:
                self.items_dropped.emit(sources, self.location_path)
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def contextMenuEvent(self, event):
        sidebar = self.parent()
        while sidebar and not isinstance(sidebar, PlacesSidebar):
            sidebar = sidebar.parent()
        if sidebar:
            gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            sidebar.show_button_context_menu(self, gpos)
            event.accept()
        else:
            super().contextMenuEvent(event)


class PlacesSidebar(VitreCard):
    """
    Left-hand navigation sidebar for Places, Devices, and Bookmarks.
    """
    location_selected = Signal(Path)
    location_dropped = Signal(list, object)  # (sources: List[Path], dest: Path)

    def __init__(self, theme=None, parent=None):
        super().__init__(parent=parent, radius=0.0)
        self.theme = theme
        self.setObjectName("filesSidebar")
        self.setFixedWidth(200)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._nav_buttons = {}
        self._current_path: Optional[Path] = None

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer_layout = VitreLayout.vertical(self, spacing=0, margins=0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(self.scroll.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBar(VitreScrollBar(Qt.Orientation.Vertical, self.scroll))
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        if self.scroll.viewport():
            self.scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
            self.scroll.viewport().setStyleSheet("background: transparent;")

        container = QWidget(self.scroll)
        container.setAttribute(Qt.WA_TranslucentBackground, True)
        container.setStyleSheet("background: transparent;")
        self.main_layout = VitreLayout.vertical(container, spacing=4, margins=(10, 14, 10, 14))

        # Standard XDG User Dirs / Home Dirs
        user_dirs = ensure_default_user_folders()
        home = Path.home()
        places = [
            ("home", _("Home"), "home", home),
            ("desktop", _("Desktop"), "display", user_dirs.get("desktop", home / "Desktop")),
            ("documents", _("Documents"), "documents", user_dirs.get("documents", home / "Documents")),
            ("downloads", _("Downloads"), "download", user_dirs.get("downloads", home / "Downloads")),
            ("music", _("Music"), "audio", user_dirs.get("music", home / "Music")),
            ("pictures", _("Pictures"), "image", user_dirs.get("pictures", home / "Pictures")),
            ("videos", _("Videos"), "video", user_dirs.get("videos", home / "Videos")),
            ("trash", _("Trash"), "trash", Path(os.path.expanduser("~/.local/share/Trash/files"))),
        ]

        self._section_headers = {}
        self._add_section_header("places", _("Places"))
        for loc_id, title, icon_name, path in places:
            btn = self._create_nav_button(loc_id, title, icon_name, path)
            self.main_layout.addWidget(btn)

        # Devices / Drives
        self.main_layout.addSpacing(10)
        self._add_section_header("drives", _("Drives"))

        root_path = Path("/") if sys.platform != "win32" else Path(os.getenv("SystemDrive", "C:") + "\\")
        drives = [
            ("root", _("System Drive"), "display", root_path),
        ]

        # Scan mounted drives on Linux / Windows
        if sys.platform == "win32":
            try:
                import ctypes, string
                bitmask = ctypes.windll.kernel32.GetLogicalDrives()
                for i, letter in enumerate(string.ascii_uppercase):
                    if bitmask & (1 << i):
                        dp = Path(f"{letter}:\\")
                        if dp != root_path:
                            drives.append((f"drive_{letter}", f"{_('Drive')} ({letter}:)", "display", dp))
            except Exception:
                pass
        else:
            for mp in (Path("/mnt"), Path("/media")):
                if mp.exists():
                    drives.append((mp.name, mp.name.capitalize(), "display", mp))

        for loc_id, title, icon_name, path in drives:
            btn = self._create_nav_button(loc_id, title, icon_name, path)
            self.main_layout.addWidget(btn)

        self.main_layout.addStretch(1)
        self.scroll.setWidget(container)
        outer_layout.addWidget(self.scroll)

    def _add_section_header(self, key: str, text: str):
        lbl = VitreText(text.upper(), parent=self, variant="muted", size="small", weight="extrabold")
        lbl.setObjectName("sidebarHeader")
        self.main_layout.addWidget(lbl)
        self._section_headers[key] = lbl

    def retranslate_ui(self):
        """Updates translated texts of headers and navigation buttons."""
        if "places" in self._section_headers:
            self._section_headers["places"].setText(_("Places").upper())
        if "drives" in self._section_headers:
            self._section_headers["drives"].setText(_("Drives").upper())

        place_labels = {
            "home": _("Home"),
            "desktop": _("Desktop"),
            "documents": _("Documents"),
            "downloads": _("Downloads"),
            "music": _("Music"),
            "pictures": _("Pictures"),
            "videos": _("Videos"),
            "trash": _("Trash"),
            "root": _("System Drive"),
        }
        for loc_id, btn in self._nav_buttons.items():
            if loc_id in place_labels:
                btn.setText(place_labels[loc_id])
            elif loc_id.startswith("drive_"):
                letter = loc_id[6:]
                btn.setText(f"{_('Drive')} ({letter}:)")

    def _create_nav_button(self, loc_id: str, title: str, icon_name: str, path: Path) -> SidebarNavButton:
        btn = SidebarNavButton(loc_id, title, icon_name, path, parent=self)
        btn.clicked.connect(lambda: self._on_btn_clicked(path))
        btn.items_dropped.connect(self.location_dropped.emit)
        self._nav_buttons[loc_id] = btn
        return btn

    def _on_btn_clicked(self, path: Path):
        self.location_selected.emit(path)

    def show_button_context_menu(self, btn: SidebarNavButton, global_pos):
        path = btn.location_path
        loc_id = btn.loc_id
        win = self.window()
        theme = getattr(win, "theme", self.theme)

        from src.vitre_ui.controls.menu import VitreMenu
        try:
            from src.vitre_shell.services.apps_manager import apps_manager
        except Exception:
            apps_manager = None

        menu = VitreMenu(theme=theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        # 1. Aç (Open)
        menu.add_action(_("Open"), lambda: self.location_selected.emit(path), icon_name="play")

        # 2. Yeni Sekmede Aç (Open in New Tab)
        if hasattr(win, "create_tab"):
            menu.add_action(_("Open in New Tab"), lambda: win.create_tab(initial_path=path, switch_to=True), icon_name="plus")

        # 3. Yeni Pencerede Aç (Open in New Window)
        def _open_new_window():
            import shlex
            is_adm = getattr(win, "is_admin", False)
            apps_manager.launch(f"vitre-files {shlex.quote(str(path))}", as_admin=is_adm)
        menu.add_action(_("Open in New Window"), _open_new_window, icon_name="layout")

        # 4. Terminalde Aç (Open in Terminal)
        if path.exists() and path.is_dir() and loc_id != "trash":
            def _open_in_terminal():
                import shlex
                is_adm = getattr(win, "is_admin", False)
                apps_manager.launch(f"vitre-terminal --dir {shlex.quote(str(path))}", as_admin=is_adm)
            menu.add_action(_("Open in Terminal"), _open_in_terminal, icon_name="terminal")

        # 5. Çöp Kutusunu Boşalt (Empty Trash)
        if loc_id == "trash":
            menu.addSeparator()
            def _empty_trash():
                import shutil
                trash_dir = Path(os.path.expanduser("~/.local/share/Trash/files"))
                if trash_dir.exists():
                    for item in list(trash_dir.iterdir()):
                        try:
                            if item.is_dir() and not item.is_symlink():
                                shutil.rmtree(item, ignore_errors=True)
                            else:
                                item.unlink(missing_ok=True)
                        except Exception:
                            pass
                if hasattr(win, "service") and win.service:
                    win.service.refresh()
            menu.add_action(_("Empty Trash"), _empty_trash, icon_name="trash")

        menu.addSeparator()

        # 6. Özellikler (Properties)
        def _open_properties():
            if path.exists():
                from src.vitre_ui import VitrePropertiesDialog
                from src.vitre_files.core import FileInfo
                dlg = VitrePropertiesDialog(FileInfo(path), theme=theme, parent=win)
                dlg.exec()
        menu.add_action(_("Properties"), _open_properties, icon_name="info")

        menu.exec(global_pos)

    def set_current_path(self, path: Path):
        self._current_path = path.resolve()
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        icon_active_col = "#0f172a" if is_light else "#ffffff"
        icon_inactive_col = "#64748b" if is_light else "#cbd5e1"
        for loc_id, btn in self._nav_buttons.items():
            btn_path_str = btn.property("location_path")
            is_active = False
            if btn_path_str:
                try:
                    is_active = (Path(btn_path_str).resolve() == self._current_path)
                except Exception:
                    pass
            btn.setProperty("active", is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            icon_name = btn.property("icon_name") or "folder"
            icon_col = icon_active_col if is_active else icon_inactive_col
            btn.setIcon(SvgIconHelper.fixed_icon(icon_name, icon_col, 15))
            btn.update()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        sb_bg = "rgba(255, 255, 255, 0.40)" if is_light else "rgba(15, 23, 42, 0.35)"
        sb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = "#475569" if is_light else "rgba(255, 255, 255, 0.45)"
        btn_col = "#475569" if is_light else "#94a3b8"
        btn_hover_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"
        btn_hover_border = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_active_bg = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"
        btn_active_border = "rgba(0, 0, 0, 0.14)" if is_light else "rgba(255, 255, 255, 0.20)"
        btn_active_col = "#0f172a" if is_light else "#ffffff"
        icon_active_col = "#0f172a" if is_light else "#ffffff"
        icon_inactive_col = "#64748b" if is_light else "#cbd5e1"

        apply_vitre_scrollbar_style(self.scroll, is_dark=(not is_light), thickness=6)

        self.setStyleSheet(f"""
            QFrame#filesSidebar {{
                background-color: {sb_bg};
                border-right: 1px solid {sb_border};
            }}
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QLabel#sidebarHeader {{
                font-size: 10.5px;
                font-weight: 800;
                letter-spacing: 0.8px;
                color: {hdr_col};
                padding: 6px 10px 2px 10px;
                background: transparent;
            }}
            QPushButton#sidebarNavBtn {{
                text-align: left;
                min-height: 34px;
                padding: 0px 12px;
                border-radius: 8px;
                border: 1px solid transparent;
                font-size: 12.5px;
                font-weight: 500;
                color: {btn_col};
                background: transparent;
            }}
            QPushButton#sidebarNavBtn:hover {{
                color: {btn_active_col};
                background-color: {btn_hover_bg};
                border: 1px solid {btn_hover_border};
            }}
            QPushButton#sidebarNavBtn[active="true"] {{
                color: {btn_active_col};
                font-weight: 600;
                background-color: {btn_active_bg};
                border: 1px solid {btn_active_border};
            }}
            QPushButton#sidebarNavBtn[drag_over="true"] {{
                color: {btn_active_col};
                background-color: {btn_active_bg};
                border: 1.5px dashed rgba(255, 255, 255, 0.40);
            }}
        """)

        # Update button icons with correct color
        for loc_id, btn in self._nav_buttons.items():
            icon_name = btn.property("icon_name") or "folder"
            is_active = (btn.property("active") is True)
            icon_col = icon_active_col if is_active else icon_inactive_col
            btn.setIcon(SvgIconHelper.fixed_icon(icon_name, icon_col, 15))
            btn.setIconSize(QSize(15, 15))
