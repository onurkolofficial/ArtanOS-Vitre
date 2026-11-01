# -*- coding: utf-8 -*-
"""
Vitre UI - Properties Dialog (VitrePropertiesDialog)
Modern, theme-reactive, frosted-glass acrylic properties dialog for desktop shortcuts,
files, directories, and multi-selections.

Features:
- Built on VitreDialog (live Gaussian blur, 14px rounded corners, specular border, draggable titlebar)
- Segmented tab navigation (General, Permissions, and Shortcut for .desktop items)
- Asynchronous folder and multi-selection size calculation using background QThread worker
- Desktop application shortcut (.desktop) deep inspection (Name, Exec, Icon, Comment, Terminal)
- Theme responsiveness (VitreTheme Dark/Light mode tokens)
- Integration with VitreWindowContainer and desktop modal hierarchy
"""

import os
import sys
import stat
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Union, Tuple, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QLabel, QFrame, QVBoxLayout, QHBoxLayout,
    QGridLayout, QStackedWidget, QApplication, QScrollArea
)
from PySide6.QtCore import Qt, Signal, QThread, QPoint, QSize, QTimer
from PySide6.QtGui import QCursor, QFont, QColor

from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.surfaces.card import VitreCard
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.controls.badge import VitreBadge
from src.vitre_ui.controls.segmented import VitreSegmentedControl
from src.vitre_ui.surfaces.layout import VitreRow, VitreColumn
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.theme import theme as current_theme, VitreTheme, VitrePalette
from src.vitre_shell.core.i18n import _, get_current_language

try:
    from src.vitre_files.core import FileInfo
except Exception:
    FileInfo = None


def format_file_size(b: Union[int, float]) -> str:
    """Formats byte size into localized human-readable string (B, KB, MB, GB, TB)."""
    b = max(0, int(b))
    if b < 1024:
        return f"{b} B"
    elif b < 1024 * 1024:
        return f"{b / 1024:.1f} KB"
    elif b < 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024):.1f} MB"
    elif b < 1024 * 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024 * 1024):.2f} GB"
    else:
        return f"{b / (1024 * 1024 * 1024 * 1024):.2f} TB"


class FolderSizeWorker(QThread):
    """
    Asynchronously traverses directory trees and calculates total size in bytes,
    number of files, and number of subdirectories without blocking the UI thread.
    """
    finished_calc = Signal(object, int, int)  # (total_bytes: int, files_count: int, dirs_count: int)

    def __init__(self, targets: List[Path], parent=None):
        super().__init__(parent)
        self.targets = [Path(t) for t in targets]
        self._is_aborted = False

    def abort(self):
        self._is_aborted = True

    def run(self):
        total_bytes = 0
        files_count = 0
        dirs_count = 0

        for target in self.targets:
            if self._is_aborted:
                return

            if not target.exists():
                continue

            try:
                if not target.is_dir():
                    st = target.stat()
                    total_bytes += st.st_size
                    files_count += 1
                    continue
            except Exception:
                continue

            stack = [target]
            while stack and not self._is_aborted:
                curr_dir = stack.pop()
                try:
                    with os.scandir(curr_dir) as it:
                        for entry in it:
                            if self._is_aborted:
                                return
                            try:
                                is_dir = entry.is_dir(follow_symlinks=False)
                                if is_dir:
                                    dirs_count += 1
                                    stack.append(Path(entry.path))
                                else:
                                    st = entry.stat(follow_symlinks=False)
                                    total_bytes += st.st_size
                                    files_count += 1
                            except Exception:
                                pass
                except Exception:
                    pass

        if not self._is_aborted:
            self.finished_calc.emit(total_bytes, files_count, dirs_count)


def parse_desktop_file_metadata(path: Path) -> Dict[str, Any]:
    """Extracts application name, command, description, and properties from a .desktop file."""
    meta = {
        "name": "",
        "exec": "",
        "icon": "application",
        "comment": "",
        "terminal": False,
        "type": "Application",
    }
    if not path or not path.exists():
        return meta

    try:
        raw_lang = (get_current_language() or "en").lower()
        curr_lang = raw_lang.split("_")[0].split("-")[0]
        content = path.read_text(encoding="utf-8", errors="ignore")
        in_entry = False

        for line in content.splitlines():
            line = line.strip()
            if line.startswith("["):
                in_entry = (line.lower() == "[desktop entry]")
                continue
            if not in_entry or "=" not in line:
                continue

            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip()

            if k == f"Name[{raw_lang}]" or k == f"Name[{curr_lang}]":
                meta["name"] = v
            elif k == "Name" and not meta["name"]:
                meta["name"] = v
            elif k == f"Comment[{raw_lang}]" or k == f"Comment[{curr_lang}]":
                meta["comment"] = v
            elif k == "Comment" and not meta["comment"]:
                meta["comment"] = v
            elif k == "Exec":
                meta["exec"] = v
            elif k == "Icon":
                meta["icon"] = v
            elif k == "Terminal":
                meta["terminal"] = (v.lower() == "true")
            elif k == "Type":
                meta["type"] = v
    except Exception:
        pass

    return meta


class VitrePropertiesDialog(VitreDialog):
    """
    Modern frosted-glass acrylic properties dialog for desktop shortcuts, files, and folders.
    Supports single-item inspection (including deep .desktop shortcut attributes) and multi-selection properties.
    """

    def __init__(
        self,
        target: Union[Any, List[Any]],
        theme=None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        # 1. Normalize items into a uniform list
        if isinstance(target, (list, tuple, set)):
            raw_items = list(target)
        else:
            raw_items = [target] if target is not None else []

        self.items: List[Any] = []
        for it in raw_items:
            if FileInfo is not None and isinstance(it, FileInfo):
                self.items.append(it)
            elif isinstance(it, (str, Path)):
                p = Path(it)
                self.items.append(FileInfo(p) if FileInfo is not None else p)
            elif hasattr(it, "file_path") and getattr(it, "file_path", None):
                p = Path(it.file_path)
                self.items.append(FileInfo(p) if FileInfo is not None else p)
            elif hasattr(it, "path") and getattr(it, "path", None):
                p = Path(it.path)
                self.items.append(FileInfo(p) if FileInfo is not None else p)
            else:
                self.items.append(it)

        if not self.items:
            home_p = Path.home()
            self.items = [FileInfo(home_p) if FileInfo is not None else home_p]

        self.is_multi = (len(self.items) > 1)
        self.primary_item = self.items[0]

        # Extract primary attributes
        self.item_path: Optional[Path] = getattr(self.primary_item, "path", None)
        if self.item_path is None and isinstance(self.primary_item, Path):
            self.item_path = self.primary_item

        is_dir_attr = getattr(self.primary_item, "is_dir", False)
        if callable(is_dir_attr):
            self.is_dir = bool(is_dir_attr())
        else:
            self.is_dir = bool(is_dir_attr)

        if not self.is_dir and self.item_path:
            try:
                self.is_dir = self.item_path.is_dir()
            except Exception:
                self.is_dir = False

        self.is_desktop_file = bool(
            not self.is_multi and self.item_path and self.item_path.suffix.lower() == ".desktop"
        )
        self.desktop_meta = parse_desktop_file_metadata(self.item_path) if self.is_desktop_file else {}

        # Multi-selection counts
        def _check_item_dir(it):
            attr = getattr(it, "is_dir", False)
            if callable(attr):
                return bool(attr())
            return bool(attr)

        self.folder_count = sum(1 for it in self.items if _check_item_dir(it))
        self.file_count = len(self.items) - self.folder_count

        # Dialog Title & Icon
        if self.is_multi:
            dlg_title = f"{_('{n} items selected', n=len(self.items))} - {_('Properties')}"
            dlg_icon = "layers"
        else:
            name = getattr(self.primary_item, "display_name", None) or getattr(self.primary_item, "name", None)
            if not name and self.item_path:
                name = self.item_path.name
            if self.is_desktop_file and self.desktop_meta.get("name"):
                name = self.desktop_meta["name"]
            dlg_title = f"{name or _('File')} - {_('Properties')}"
            dlg_icon = "info"

        super().__init__(
            title=dlg_title,
            icon_name=dlg_icon,
            theme=theme,
            parent=parent,
            modal=True,
            id=id or "vitre_properties_dialog",
            **kwargs,
        )

        self.setFixedSize(460, 480)
        self._worker: Optional[FolderSizeWorker] = None
        self._calc_needed = (self.is_multi or self.is_dir)

        # Dynamic labels for async size updates
        self.lbl_val_size: Optional[QLabel] = None
        self.lbl_val_contents: Optional[QLabel] = None

        self._build_ui()
        self.apply_theme_tokens()

        # Connect theme reactivity
        VitreTheme.subscribe(self.apply_theme_tokens)

    def _build_ui(self):
        # Configure content layout margins
        self.content_layout.setContentsMargins(18, 12, 18, 16)
        self.content_layout.setSpacing(12)

        # ------------------------------------------------------------------
        # 1. Header Card (Icon, Title, Badge, Path)
        # ------------------------------------------------------------------
        header_row = VitreRow()
        header_row.setSpacing(14)

        # Icon box
        self.icon_box = QLabel(self)
        self.icon_box.setFixedSize(58, 58)
        self.icon_box.setAlignment(Qt.AlignCenter)
        self._update_icon_box()
        header_row.addWidget(self.icon_box)

        # Title column
        title_col = VitreColumn()
        title_col.setSpacing(4)

        if self.is_multi:
            title_text = _("{n} items selected", n=len(self.items))
            badge_text = f"{self.folder_count} {_('folders')}, {self.file_count} {_('files')}"
            parents = {it.path.parent.resolve() for it in self.items if getattr(it, "path", None)}
            path_text = str(list(parents)[0]) if len(parents) == 1 else _("Multiple locations")
        else:
            if self.is_desktop_file and self.desktop_meta.get("name"):
                title_text = self.desktop_meta["name"]
                badge_text = _("Application Shortcut")
            else:
                title_text = getattr(self.primary_item, "display_name", None) or getattr(self.primary_item, "name", None)
                if not title_text and self.item_path:
                    title_text = self.item_path.name
                badge_text = getattr(self.primary_item, "file_type", None) or (_("Folder") if self.is_dir else _("File"))

            path_text = str(self.item_path.parent) if self.item_path else ""

        self.lbl_title = QLabel(title_text or _("Item"), self)
        self.lbl_title.setObjectName("propTitle")
        self.lbl_title.setWordWrap(True)
        self.lbl_title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        title_col.addWidget(self.lbl_title)

        meta_row = VitreRow()
        meta_row.setSpacing(8)
        self.type_badge = VitreBadge(badge_text, variant="primary", parent=self)
        meta_row.addWidget(self.type_badge)
        meta_row.addStretch(1)
        title_col.addLayout(meta_row)

        self.lbl_path = QLabel(path_text, self)
        self.lbl_path.setObjectName("propPath")
        self.lbl_path.setWordWrap(True)
        self.lbl_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        title_col.addWidget(self.lbl_path)

        header_row.addLayout(title_col, 1)
        self.content_layout.addLayout(header_row)

        # ------------------------------------------------------------------
        # 2. Segmented Navigation (General | Permissions | [Shortcut])
        # ------------------------------------------------------------------
        segments = [
            ("general", _("General")),
            ("permissions", _("Permissions")),
        ]
        if self.is_desktop_file:
            segments.insert(1, ("shortcut", _("Shortcut")))

        self.nav_segments = VitreSegmentedControl(
            segments=segments,
            default_key="general",
            equal_widths=True,
            radius=9.0,
            height=36,
            parent=self,
        )
        self.nav_segments.current_changed.connect(self._on_segment_changed)
        self.content_layout.addWidget(self.nav_segments)

        # ------------------------------------------------------------------
        # 3. Stacked Pages
        # ------------------------------------------------------------------
        self.stack = QStackedWidget(self)
        self.content_layout.addWidget(self.stack, 1)

        # Page 1: General
        self.page_general = self._build_general_page()
        self.stack.addWidget(self.page_general)

        # Page 2: Shortcut (if applicable)
        if self.is_desktop_file:
            self.page_shortcut = self._build_shortcut_page()
            self.stack.addWidget(self.page_shortcut)

        # Page 3: Permissions
        self.page_permissions = self._build_permissions_page()
        self.stack.addWidget(self.page_permissions)

        # ------------------------------------------------------------------
        # 4. Footer Close Button
        # ------------------------------------------------------------------
        footer = VitreRow()
        footer.setSpacing(8)
        footer.addStretch(1)

        self.btn_close = VitreButton(_("Close"), variant="primary", size="md", parent=self)
        self.btn_close.setFixedWidth(110)
        self.btn_close.clicked.connect(self.accept)
        footer.addWidget(self.btn_close)

        self.content_layout.addLayout(footer)

    def _update_icon_box(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        accent = "#0284c7" if mode == "light" else "#38bdf8"
        bg_col = "rgba(2,132,199,0.12)" if mode == "light" else "rgba(56,189,248,0.14)"
        border_col = "rgba(2,132,199,0.30)" if mode == "light" else "rgba(56,189,248,0.28)"

        if self.is_multi:
            icon_name = "folder" if self.folder_count == len(self.items) else ("documents" if self.file_count == len(self.items) else "layers")
        elif self.is_desktop_file:
            icon_name = self.desktop_meta.get("icon") or "application"
        else:
            icon_name = getattr(self.primary_item, "icon_name", "file")

        self.icon_box.setPixmap(SvgIconHelper.pixmap(icon_name, accent, 36))
        self.icon_box.setStyleSheet(
            f"QLabel {{ background: {bg_col}; border: 1.5px solid {border_col}; border-radius: 14px; }}"
        )

    def _build_general_page(self) -> QWidget:
        card = VitreCard(parent=self)
        layout = QGridLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(1, 1)

        row = 0
        def add_field(label_text: str, val_text: str) -> QLabel:
            nonlocal row
            lbl = QLabel(label_text, card)
            lbl.setObjectName("propFieldLabel")
            val = QLabel(val_text, card)
            val.setObjectName("propFieldValue")
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            val.setWordWrap(True)
            layout.addWidget(lbl, row, 0, Qt.AlignTop)
            layout.addWidget(val, row, 1, Qt.AlignTop)
            row += 1
            return val

        if self.is_multi:
            add_field(_("Selection:"), f"{len(self.items)} {_('items')}")
            add_field(_("Folders:"), f"{self.folder_count} {_('folders')}")
            add_field(_("Files:"), f"{self.file_count} {_('files')}")
            self.lbl_val_size = add_field(_("Total Size:"), _("Calculating..."))
            self.lbl_val_contents = add_field(_("Contents:"), _("Calculating..."))
        else:
            if self.is_desktop_file:
                add_field(_("Type:"), _("Application Shortcut (.desktop)"))
                if self.desktop_meta.get("comment"):
                    add_field(_("Description:"), self.desktop_meta["comment"])
            else:
                ft = getattr(self.primary_item, "file_type", None) or (_("Folder") if self.is_dir else _("File"))
                add_field(_("Type:"), ft)

            loc_str = str(self.item_path.parent) if self.item_path else "—"
            add_field(_("Location:"), loc_str)

            if self.is_dir:
                self.lbl_val_size = add_field(_("Size:"), _("Calculating..."))
                self.lbl_val_contents = add_field(_("Contents:"), _("Calculating..."))
            else:
                sz_str = getattr(self.primary_item, "size_str", None)
                sz_bytes = getattr(self.primary_item, "size_bytes", 0)
                if not sz_str and self.item_path and self.item_path.exists():
                    try:
                        sz_bytes = self.item_path.stat().st_size
                        sz_str = format_file_size(sz_bytes)
                    except Exception:
                        sz_str = "—"
                add_field(_("Size:"), f"{sz_str or '—'} ({sz_bytes:,} bytes)")

            mod_str = getattr(self.primary_item, "modified_str", None)
            if not mod_str and self.item_path and self.item_path.exists():
                try:
                    mtime = datetime.fromtimestamp(self.item_path.stat().st_mtime)
                    mod_str = mtime.strftime("%d.%m.%Y %H:%M:%S")
                except Exception:
                    mod_str = "—"
            add_field(_("Modified:"), mod_str or "—")

            if not self.is_dir and not self.is_desktop_file:
                mime = getattr(self.primary_item, "mime_type", None)
                if mime:
                    add_field(_("MIME Type:"), mime)

            # Symbolic link target if symlink
            if self.item_path:
                try:
                    if self.item_path.is_symlink():
                        add_field(_("Link Target:"), str(self.item_path.resolve()))
                except Exception:
                    pass

        layout.setRowStretch(row, 1)
        return card

    def _build_shortcut_page(self) -> QWidget:
        card = VitreCard(parent=self)
        layout = QGridLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(1, 1)

        row = 0
        def add_field(label_text: str, val_text: str) -> QLabel:
            nonlocal row
            lbl = QLabel(label_text, card)
            lbl.setObjectName("propFieldLabel")
            val = QLabel(val_text, card)
            val.setObjectName("propFieldValue")
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            val.setWordWrap(True)
            layout.addWidget(lbl, row, 0, Qt.AlignTop)
            layout.addWidget(val, row, 1, Qt.AlignTop)
            row += 1
            return val

        add_field(_("App Name:"), self.desktop_meta.get("name") or self.item_path.stem)
        add_field(_("Command (Exec):"), self.desktop_meta.get("exec") or "—")
        if self.desktop_meta.get("comment"):
            add_field(_("Description:"), self.desktop_meta["comment"])
        add_field(_("Icon Name:"), self.desktop_meta.get("icon") or "application")
        add_field(_("Run in Terminal:"), _("Yes") if self.desktop_meta.get("terminal") else _("No"))
        add_field(_("Target Desktop File:"), self.item_path.name if self.item_path else "—")

        layout.setRowStretch(row, 1)
        return card

    def _build_permissions_page(self) -> QWidget:
        card = VitreCard(parent=self)
        layout = QGridLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(8)
        layout.setColumnStretch(1, 1)

        row = 0
        def add_field(label_text: str, val_text: str) -> QLabel:
            nonlocal row
            lbl = QLabel(label_text, card)
            lbl.setObjectName("propFieldLabel")
            val = QLabel(val_text, card)
            val.setObjectName("propFieldValue")
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            val.setWordWrap(True)
            layout.addWidget(lbl, row, 0, Qt.AlignTop)
            layout.addWidget(val, row, 1, Qt.AlignTop)
            row += 1
            return val

        if self.is_multi:
            add_field(_("Selection:"), f"{len(self.items)} {_('items')}")
            add_field(_("Permissions:"), _("Varies by file"))
            layout.setRowStretch(row, 1)
            return card

        # Permissions filemode
        perm_str = getattr(self.primary_item, "permissions", None)
        owner_name = "—"
        group_name = "—"

        if self.item_path and self.item_path.exists():
            try:
                st = self.item_path.stat()
                if not perm_str or perm_str == "—":
                    perm_str = stat.filemode(st.st_mode)

                if sys.platform != "win32":
                    try:
                        import pwd
                        owner_name = pwd.getpwuid(st.st_uid).pw_name
                    except Exception:
                        owner_name = str(getattr(st, "st_uid", "—"))
                    try:
                        import grp
                        group_name = grp.getgrgid(st.st_gid).gr_name
                    except Exception:
                        group_name = str(getattr(st, "st_gid", "—"))
                else:
                    try:
                        owner_name = os.getlogin()
                    except Exception:
                        owner_name = "User"
            except Exception:
                pass

        add_field(_("Permission Mode:"), perm_str or "—")
        add_field(_("Owner:"), owner_name)
        add_field(_("Group:"), group_name)

        # Access summary flags
        if self.item_path and self.item_path.exists():
            can_read = os.access(self.item_path, os.R_OK)
            can_write = os.access(self.item_path, os.W_OK)
            can_exec = os.access(self.item_path, os.X_OK)

            add_field(_("Read Access:"), _("Allowed") if can_read else _("Denied"))
            add_field(_("Write Access:"), _("Allowed") if can_write else _("Denied"))
            if not self.is_dir:
                add_field(_("Executable:"), _("Allowed") if can_exec else _("No"))

        layout.setRowStretch(row, 1)
        return card

    def _on_segment_changed(self, key: str):
        if key == "general":
            self.stack.setCurrentWidget(self.page_general)
        elif key == "shortcut" and hasattr(self, "page_shortcut"):
            self.stack.setCurrentWidget(self.page_shortcut)
        elif key == "permissions":
            self.stack.setCurrentWidget(self.page_permissions)

    def _start_size_worker(self):
        if not self._calc_needed or self._worker is not None:
            return
        targets = []
        for it in self.items:
            p = getattr(it, "path", None)
            if p is None and isinstance(it, Path):
                p = it
            if p and p.exists():
                targets.append(p)

        if not targets:
            return

        self._worker = FolderSizeWorker(targets, parent=self)
        self._worker.finished_calc.connect(self._on_calc_finished)
        self._worker.start()

    def _on_calc_finished(self, total_bytes: int, files_count: int, dirs_count: int):
        if hasattr(self, "lbl_val_size") and self.lbl_val_size:
            self.lbl_val_size.setText(f"{format_file_size(total_bytes)} ({total_bytes:,} bytes)")
        if hasattr(self, "lbl_val_contents") and self.lbl_val_contents:
            if files_count == 0 and dirs_count == 0:
                self.lbl_val_contents.setText(_("0 items"))
            else:
                self.lbl_val_contents.setText(
                    _("{files} files, {folders} folders", files=files_count, folders=dirs_count)
                )

    def _abort_worker(self):
        if hasattr(self, "_worker") and self._worker:
            try:
                self._worker.abort()
                if self._worker.isRunning():
                    self._worker.wait(150)
            except Exception:
                pass
            self._worker = None

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_calc_needed", False):
            QTimer.singleShot(50, self._start_size_worker)

    def done(self, r):
        self._abort_worker()
        super().done(r)

    def hideEvent(self, event):
        self._abort_worker()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._abort_worker()
        super().closeEvent(event)

    def apply_theme_tokens(self, palette: Optional[VitrePalette] = None):
        """Applies dynamic Dark and Light tokens to labels, typography, and card containers."""
        pal = palette or getattr(self, "_palette", None) or VitreTheme.current()

        text_main = pal.text_primary
        text_muted = pal.text_secondary

        self.setStyleSheet(f"""
            QLabel#propTitle {{
                font-size: 15px;
                font-weight: 700;
                color: {text_main};
                background: transparent;
                border: none;
            }}
            QLabel#propPath {{
                font-size: 11.5px;
                color: {text_muted};
                background: transparent;
                border: none;
            }}
            QLabel#propFieldLabel {{
                font-size: 12.5px;
                font-weight: 600;
                color: {text_muted};
                background: transparent;
                border: none;
            }}
            QLabel#propFieldValue {{
                font-size: 12.5px;
                color: {text_main};
                background: transparent;
                border: none;
            }}
        """)
        self._update_icon_box()
        self.update()


# Backwards compatibility drop-in alias
FilePropertiesDialog = VitrePropertiesDialog
