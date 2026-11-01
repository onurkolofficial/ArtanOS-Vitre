# -*- coding: utf-8 -*-
"""
Vitre Archive - ArchiveMainView
Primary workspace view for browsing, inspecting, extracting, and creating archives.
Powered by Vitre UI components (VitreButton, VitreInput, VitreBadge, VitreTableWidget,
VitreProgressBar, VitreMenu).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from PySide6.QtCore import Qt, Signal, QThread, QPoint
from PySide6.QtGui import QIcon, QAction
from PySide6.QtWidgets import (
    QWidget,
    QAbstractItemView,
    QHeaderView,
    QTableWidgetItem,
    QApplication,
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreLayout,
    VitreText,
    VitreButton,
    VitreInput,
    VitreBadge,
    VitreTableWidget,
    VitreProgressBar,
    VitreMenu,
    VitreMessageBox,
    VitrePasswordDialog,
    VitreFileDialog,
    VitreSystemDialogs,
    SvgIconHelper,
)
from src.vitre_archive.core.constants import (
    DEFAULT_WIDTH,
    DEFAULT_HEIGHT,
)
from src.vitre_archive.core.models import (
    ArchiveEntry,
    ArchiveInfo,
    detect_format,
    format_label,
    format_size,
    is_archive_path,
)
from src.vitre_archive.core.engine import (
    ArchiveError,
    ArchivePasswordError,
    add_to_archive,
    create_archive,
    delete_from_archive,
    extract_archive,
    extract_entries,
    extract_single_entry,
    is_archive_password_protected,
    is_password_error,
    list_archive,
)
from src.vitre_archive.dialogs import (
    NewArchiveDialog,
    ArchiveProgressDialog,
)


class _ArchiveWorker(QThread):
    """Background worker executing heavy archive operations asynchronously."""

    progressed = Signal(int, int, str)
    done = Signal(object)
    failed = Signal(Exception)

    def __init__(self, task: Callable, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._task = task
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        def _prog(done_val: int, total_val: int, item_name: str = ""):
            if not self._is_cancelled:
                self.progressed.emit(done_val, total_val, item_name)

        try:
            res = self._task(_prog)
            if not self._is_cancelled:
                self.done.emit(res)
        except Exception as e:
            if not self._is_cancelled:
                self.failed.emit(e)


class _SortTableItem(QTableWidgetItem):
    """Custom table item enabling accurate numeric and date sorting."""

    def __init__(self, text: str, sort_key=None):
        super().__init__(text)
        self.sort_key = sort_key if sort_key is not None else text

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, _SortTableItem):
            try:
                return self.sort_key < other.sort_key
            except TypeError:
                return str(self.sort_key) < str(other.sort_key)
        return super().__lt__(other)


class ArchiveMainView(QWidget):
    """
    Vitre Archive Main View.
    Can be used standalone in VitreArchiveWindow or embedded inside Vitre shell desktop.
    """

    title_changed = Signal(str)

    def __init__(self, initial_archive: Optional[Path] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._container = None
        self._worker: Optional[_ArchiveWorker] = None
        self._info: Optional[ArchiveInfo] = None
        self._password: Optional[str] = None
        self._prefix: str = ""  # Subfolder navigation path inside archive
        self._all_entries: List[ArchiveEntry] = []
        self._visible_entries: List[ArchiveEntry] = []

        self.setObjectName("archiveMainView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)

        self._init_ui()
        self._set_busy(False)
        self._update_actions()

        if initial_archive:
            self.open_archive(Path(initial_archive))

    # ---------------------------------------------------------------------------
    # Container / Window Protocol
    # ---------------------------------------------------------------------------
    def attach_to_container(self, container):
        self._container = container
        self._push_title()

    def _push_title(self):
        title = self._title_text()
        self.title_changed.emit(title)
        try:
            if self._container and hasattr(self._container, "set_title"):
                self._container.set_title(title)
        except Exception:
            pass
        try:
            w = self.window()
            if w is not None and w is not self and hasattr(w, "setWindowTitle"):
                w.setWindowTitle(title)
        except Exception:
            pass

    def _title_text(self) -> str:
        if self._info:
            return f"{self._info.path.name} - {_('Archive Manager')}"
        return _("Archive Manager")

    # ---------------------------------------------------------------------------
    # UI Layout & Construction
    # ---------------------------------------------------------------------------
    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=10, margins=(14, 12, 14, 12))

        # 1. Top Modern Toolbar
        toolbar = VitreLayout.horizontal(spacing=8)

        self.btn_open = VitreButton(
            text=_("Open"),
            icon_name="folder_open",
            variant="secondary",
            size="normal",
            parent=self,
        )
        self.btn_open.clicked.connect(self._on_open_clicked)
        toolbar.addWidget(self.btn_open)

        self.btn_new = VitreButton(
            text=_("New"),
            icon_name="file_plus",
            variant="secondary",
            size="normal",
            parent=self,
        )
        self.btn_new.clicked.connect(self._on_new_clicked)
        toolbar.addWidget(self.btn_new)

        self.btn_add = VitreButton(
            text=_("Add"),
            icon_name="plus",
            variant="secondary",
            size="normal",
            parent=self,
        )
        self.btn_add.clicked.connect(self._on_add_clicked)
        toolbar.addWidget(self.btn_add)

        self.btn_extract = VitreButton(
            text=_("Extract"),
            icon_name="paste",
            variant="secondary",
            size="normal",
            parent=self,
        )
        self.btn_extract.clicked.connect(self._on_extract_clicked)
        toolbar.addWidget(self.btn_extract)

        self.btn_extract_to = VitreButton(
            text=_("Extract To..."),
            icon_name="folder_open",
            variant="secondary",
            size="normal",
            parent=self,
        )
        self.btn_extract_to.clicked.connect(self._on_extract_to_clicked)
        toolbar.addWidget(self.btn_extract_to)

        self.btn_up = VitreButton(
            text=_("Up"),
            icon_name="arrow_up",
            variant="ghost",
            size="normal",
            parent=self,
        )
        self.btn_up.clicked.connect(self._on_up_clicked)
        toolbar.addWidget(self.btn_up)

        toolbar.addStretch(1)

        # Search Bar
        self.search = VitreInput(
            placeholder_text=_("Search in archive..."),
            icon="search",
            parent=self,
        )
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(240)
        self.search.textChanged.connect(self._refresh_table)
        toolbar.addWidget(self.search)

        # Format Badge
        self.fmt_badge = VitreBadge(
            text="",
            variant="info",
            size="normal",
            parent=self,
        )
        self.fmt_badge.setVisible(False)
        toolbar.addWidget(self.fmt_badge)

        root.addLayout(toolbar)

        # 2. Location Path / Breadcrumb Bar
        self.nav_bar = VitreLayout.horizontal(spacing=6)

        self.path_icon = VitreText(parent=self)
        self.path_icon.setPixmap(SvgIconHelper.get_icon("archive_manager", size=16).pixmap(16, 16))
        self.nav_bar.addWidget(self.path_icon)

        self.path_label = VitreText(
            _("No archive open. Drag and drop an archive here or click Open."),
            parent=self,
            variant="muted",
            size="caption",
            weight="medium",
        )
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.nav_bar.addWidget(self.path_label, 1)

        root.addLayout(self.nav_bar)

        # 3. Vitre Frosted Glass Table Widget
        self.table = VitreTableWidget(0, 5, parent=self)
        self.table.setHorizontalHeaderLabels([
            _("Name"), _("Size"), _("Packed"), _("Modified"), _("Ratio")
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2, 3, 4):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)

        self.table.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        root.addWidget(self.table, 1)

        # 4. Status Bar & Progress
        foot = VitreLayout.horizontal(spacing=12)

        self.status = VitreText("", parent=self, variant="muted", size="caption")
        foot.addWidget(self.status, 1)

        self.progress = VitreProgressBar(size="small", variant="primary", parent=self)
        self.progress.setMaximumWidth(240)
        self.progress.setVisible(False)
        foot.addWidget(self.progress)

        root.addLayout(foot)

    # ---------------------------------------------------------------------------
    # State & Action Controls
    # ---------------------------------------------------------------------------
    def _set_busy(self, busy: bool, text: str = ""):
        self.progress.setVisible(busy)
        if busy:
            self.progress.setValue(0)
            self.status.setText(text)
        for b in (self.btn_open, self.btn_new, self.btn_add,
                  self.btn_extract, self.btn_extract_to, self.btn_up):
            b.setEnabled(not busy or b is self.btn_open)
        if not busy and not text:
            self._update_status()

    def _update_status(self):
        if not self._info:
            self.status.setText("")
            return
        n_files = sum(1 for e in self._all_entries if not e.is_dir)
        total = sum(e.size for e in self._all_entries if not e.is_dir)
        packed = sum(e.compressed_size for e in self._all_entries if not e.is_dir)
        ratio = (1.0 - (packed / total)) * 100 if total > 0 and packed > 0 else 0.0
        msg = _("{n} files, {size} total").format(n=n_files, size=format_size(total))
        if ratio > 0:
            msg += f"  ({ratio:.1f}% {_('saved')})"
        self.status.setText(msg)

    def _update_actions(self):
        has = self._info is not None
        busy = self.progress.isVisible()
        self.btn_add.setEnabled(has and not busy)
        self.btn_extract.setEnabled(has and not busy)
        self.btn_extract_to.setEnabled(has and not busy)
        self.btn_up.setEnabled(has and bool(self._prefix) and not busy)
        self.fmt_badge.setVisible(has)
        if has and self._info:
            self.fmt_badge.setText(format_label(self._info.format))

    def _run(self, label: str, task: Callable, on_done: Callable):
        if self._worker and self._worker.isRunning():
            return
        self._set_busy(True, label)

        def wrapped(prog):
            return task(prog)

        self._worker = _ArchiveWorker(wrapped, self)
        self._worker.progressed.connect(self._on_prog)
        self._worker.failed.connect(self._on_fail)
        self._worker.done.connect(lambda res: self._on_done(res, on_done))
        self._worker.start()

    def _on_prog(self, completed: int, total: int, item_name: str):
        if total > 0:
            pct = int((completed / total) * 100)
            self.progress.setValue(pct)
            if item_name:
                self.status.setText(f"{completed}/{total} - {Path(item_name).name}")
        else:
            self.progress.setValue(completed % 100)

    def _on_fail(self, err: Exception):
        self._set_busy(False)
        self._update_actions()
        if is_password_error(err):
            self._prompt_password_and_retry()
            return
        VitreMessageBox.warning(
            parent=self,
            title=_("Archive Error"),
            text=str(err),
        )

    def _on_done(self, result, callback: Callable):
        self._set_busy(False)
        try:
            callback(result)
        finally:
            self._update_actions()
            self._update_status()

    # ---------------------------------------------------------------------------
    # Archive Operations: Open, New, Add, Extract, Up
    # ---------------------------------------------------------------------------
    def open_archive(self, path: Path, password: Optional[str] = None):
        """Opens and inspects an archive."""
        p = Path(path).resolve()
        if not p.exists() or not p.is_file():
            VitreMessageBox.warning(
                parent=self,
                title=_("Error"),
                text=_("File does not exist: {path}").format(path=str(p)),
            )
            return

        fmt = detect_format(p)
        if not fmt:
            VitreMessageBox.warning(
                parent=self,
                title=_("Unsupported Format"),
                text=_("The archive format could not be recognized: {name}").format(name=p.name),
            )
            return

        self._password = password
        self._prefix = ""

        # Check password requirement upfront if possible
        if not self._password and is_archive_password_protected(p):
            pwd = self._ask_password(p.name)
            if pwd is None:
                return
            self._password = pwd

        def task(prog):
            return list_archive(p, password=self._password)

        def on_done(info: ArchiveInfo):
            self._info = info
            self._all_entries = list(info.entries)
            self._push_title()
            self._update_path_label()
            self._refresh_table()

        self._run(_("Reading archive..."), task, on_done)

    def _prompt_password_and_retry(self):
        if not self._info:
            return
        pwd = self._ask_password(self._info.path.name)
        if pwd is None:
            return
        self.open_archive(self._info.path, password=pwd)

    def _ask_password(self, archive_name: str) -> Optional[str]:
        pwd, ok = VitrePasswordDialog.getPassword(
            title=_("Password Required"),
            label=_("Enter password for '{name}':").format(name=archive_name),
            parent=self,
        )
        return pwd if ok else None

    def _on_open_clicked(self):
        file_path, _filter = VitreFileDialog.getOpenFileName(
            parent=self,
            title=_("Open Archive"),
            directory=str(Path.home()),
            filter_str=_("Archive Files (*.zip *.rar *.tar *.tar.gz *.tar.bz2 *.tar.xz *.7z *.iso);;All Files (*)"),
        )
        if file_path:
            self.open_archive(Path(file_path))

    def _on_new_clicked(self):
        dlg = NewArchiveDialog([], parent=self)
        if dlg.exec() != NewArchiveDialog.DialogCode.Accepted:
            return
        name, fmt, level, pwd = dlg.values()
        save_path, _filter = VitreFileDialog.getSaveFileName(
            parent=self,
            title=_("Save New Archive As"),
            directory=str(Path.home() / name),
            filter_str=_("All Files (*)"),
        )
        if not save_path:
            return
        dest = Path(save_path)

        def task(prog):
            return create_archive(dest, [], fmt=fmt, level=level, password=pwd, progress=prog)

        def on_done(out_path):
            self.open_archive(out_path, password=pwd)

        self._run(_("Creating archive..."), task, on_done)

    def _on_add_clicked(self):
        if not self._info:
            return
        files, _filter = VitreFileDialog.getOpenFileNames(
            parent=self,
            title=_("Select Files to Add"),
            directory=str(Path.home()),
            filter_str=_("All Files (*)"),
        )
        if not files:
            return
        file_paths = [Path(f) for f in files]

        def task(prog):
            return add_to_archive(self._info.path, file_paths, password=self._password, progress=prog)

        def on_done(_):
            self.open_archive(self._info.path, password=self._password)

        self._run(_("Adding files..."), task, on_done)

    def _on_extract_clicked(self):
        """Extracts whole archive or selected entries to default target directory."""
        if not self._info:
            return
        target = self._info.path.parent / self._info.path.stem
        self._do_extract(target)

    def _on_extract_to_clicked(self):
        if not self._info:
            return
        dest_dir = VitreFileDialog.getExistingDirectory(
            parent=self,
            title=_("Select Target Directory for Extraction"),
            directory=str(self._info.path.parent),
        )
        if not dest_dir:
            return
        self._do_extract(Path(dest_dir))

    def _do_extract(self, target_dir: Path):
        selected_entries = self._get_selected_entries()
        dest = Path(target_dir)

        if selected_entries:
            names = [e.name for e in selected_entries]

            def task(prog):
                return extract_entries(
                    self._info.path, names, dest, password=self._password, progress=prog
                )
        else:
            def task(prog):
                return extract_archive(
                    self._info.path, dest, password=self._password, progress=prog
                )

        def on_done(out_path):
            VitreMessageBox.information(
                parent=self,
                title=_("Extraction Complete"),
                text=_("Files successfully extracted to:\n{path}").format(path=str(out_path)),
            )

        self._run(_("Extracting files..."), task, on_done)

    def _on_up_clicked(self):
        if not self._prefix:
            return
        cleaned = self._prefix.rstrip("/")
        if "/" in cleaned:
            self._prefix = cleaned.rsplit("/", 1)[0] + "/"
        else:
            self._prefix = ""
        self._update_path_label()
        self._refresh_table()
        self._update_actions()

    def _update_path_label(self):
        if not self._info:
            self.path_label.setText(_("No archive open. Drag and drop an archive here or click Open."))
            return
        rel = f"/{self._prefix}" if self._prefix else "/"
        self.path_label.setText(f"{self._info.path.name} {rel}")

    # ---------------------------------------------------------------------------
    # Table View & Navigation
    # ---------------------------------------------------------------------------
    def _refresh_table(self):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(0)
        if not self._info:
            return

        query = self.search.text().strip().lower()
        items = self._compute_visible_entries(query)
        self._visible_entries = items

        for row, entry in enumerate(items):
            self.table.insertRow(row)

            # 1. Icon & Name
            icon_name = "folder" if entry.is_dir else self._resolve_icon_for_entry(entry.name)
            ico = SvgIconHelper.get_icon(icon_name, size=18)
            name_item = _SortTableItem(entry.name, sort_key=(0 if entry.is_dir else 1, entry.name.lower()))
            name_item.setIcon(ico)
            self.table.setItem(row, 0, name_item)

            # 2. Size
            sz_str = "" if entry.is_dir else format_size(entry.size)
            sz_item = _SortTableItem(sz_str, sort_key=entry.size)
            sz_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 1, sz_item)

            # 3. Packed Size
            pk_str = "" if entry.is_dir else format_size(entry.compressed_size)
            pk_item = _SortTableItem(pk_str, sort_key=entry.compressed_size)
            pk_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 2, pk_item)

            # 4. Modified Date
            dt_str = entry.modified.strftime("%Y-%m-%d %H:%M") if entry.modified else ""
            dt_key = entry.modified.timestamp() if entry.modified else 0.0
            dt_item = _SortTableItem(dt_str, sort_key=dt_key)
            self.table.setItem(row, 3, dt_item)

            # 5. Ratio
            ratio_str = "" if entry.is_dir else f"{int(entry.ratio * 100)}%"
            ratio_item = _SortTableItem(ratio_str, sort_key=entry.ratio)
            ratio_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 4, ratio_item)

        self.table.setSortingEnabled(True)

    def _resolve_icon_for_entry(self, filename: str) -> str:
        ext = Path(filename).suffix.lower()
        if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"):
            return "image"
        if ext in (".mp4", ".mkv", ".avi", ".mov", ".webm"):
            return "video"
        if ext in (".mp3", ".wav", ".flac", ".ogg", ".aac"):
            return "volume_high"
        if ext in (".pdf",):
            return "file_pdf"
        if ext in (".doc", ".docx", ".odt"):
            return "file_doc"
        if ext in (".xls", ".xlsx", ".ods", ".csv"):
            return "file_sheet"
        if ext in (".ppt", ".pptx", ".odp"):
            return "file_slide"
        if ext in (".py", ".js", ".ts", ".html", ".css", ".json", ".xml", ".c", ".cpp", ".rs", ".go"):
            return "file_code"
        if ext in (".zip", ".rar", ".tar", ".gz", ".bz2", ".xz", ".7z", ".iso"):
            return "archive_manager"
        return "file"

    def _compute_visible_entries(self, query: str = "") -> List[ArchiveEntry]:
        if not self._all_entries:
            return []

        # If searching, search across all entries
        if query:
            return [
                e for e in self._all_entries
                if query in e.name.lower()
            ]

        # Directory view mode
        prefix = self._prefix
        result_map = {}
        for e in self._all_entries:
            name = e.name
            if prefix and not name.startswith(prefix):
                continue
            rel = name[len(prefix):].lstrip("/")
            if not rel:
                continue
            parts = rel.split("/", 1)
            is_folder = len(parts) > 1 or e.is_dir or name.endswith("/")
            base = parts[0]
            if is_folder:
                if base not in result_map:
                    result_map[base] = ArchiveEntry(
                        name=base,
                        is_dir=True,
                        modified=e.modified,
                    )
            else:
                result_map[base] = ArchiveEntry(
                    name=base,
                    size=e.size,
                    compressed_size=e.compressed_size,
                    modified=e.modified,
                    is_dir=False,
                )

        return sorted(result_map.values(), key=lambda x: (not x.is_dir, x.name.lower()))

    def _on_item_double_clicked(self, item: QTableWidgetItem):
        row = item.row()
        if 0 <= row < len(self._visible_entries):
            entry = self._visible_entries[row]
            if entry.is_dir:
                self._prefix = f"{self._prefix}{entry.name}/"
                self._update_path_label()
                self._refresh_table()
                self._update_actions()
            else:
                self._preview_entry(entry)

    def _preview_entry(self, entry: ArchiveEntry):
        """Extracts single entry to temp directory and opens with OS viewer."""
        if not self._info:
            return
        full_entry_path = f"{self._prefix}{entry.name}"
        tmp_dir = Path(tempfile.gettempdir()) / "vitre_preview"
        tmp_dir.mkdir(parents=True, exist_ok=True)

        try:
            extracted_file = extract_single_entry(
                self._info.path, full_entry_path, tmp_dir, password=self._password
            )
            if extracted_file and extracted_file.exists():
                if sys.platform == "win32":
                    os.startfile(str(extracted_file))
                else:
                    subprocess.Popen(["xdg-open", str(extracted_file)])
        except Exception as e:
            VitreMessageBox.warning(
                parent=self,
                title=_("Preview Error"),
                text=str(e),
            )

    def _get_selected_entries(self) -> List[ArchiveEntry]:
        selected_rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))
        entries = []
        for r in selected_rows:
            if 0 <= r < len(self._visible_entries):
                e = self._visible_entries[r]
                full_name = f"{self._prefix}{e.name}"
                entries.append(ArchiveEntry(
                    name=full_name,
                    size=e.size,
                    compressed_size=e.compressed_size,
                    modified=e.modified,
                    is_dir=e.is_dir,
                ))
        return entries

    # ---------------------------------------------------------------------------
    # Context Menu
    # ---------------------------------------------------------------------------
    def _show_context_menu(self, pos: QPoint):
        menu = VitreMenu(self)
        selected = self._get_selected_entries()

        act_extract = QAction(SvgIconHelper.get_icon("paste", size=16), _("Extract Selected..."), self)
        act_extract.triggered.connect(self._on_extract_to_clicked)
        act_extract.setEnabled(bool(selected))
        menu.addAction(act_extract)

        if len(selected) == 1 and not selected[0].is_dir:
            act_open = QAction(SvgIconHelper.get_icon("file", size=16), _("Open / Preview"), self)
            act_open.triggered.connect(lambda: self._preview_entry(selected[0]))
            menu.addAction(act_open)

        menu.addSeparator()

        act_select_all = QAction(SvgIconHelper.get_icon("check_square", size=16), _("Select All"), self)
        act_select_all.triggered.connect(self.table.selectAll)
        menu.addAction(act_select_all)

        if selected:
            menu.addSeparator()
            act_delete = QAction(SvgIconHelper.get_icon("trash", size=16), _("Delete from Archive"), self)
            act_delete.triggered.connect(self._on_delete_selected)
            menu.addAction(act_delete)

        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _on_delete_selected(self):
        selected = self._get_selected_entries()
        if not selected or not self._info:
            return
        ans = VitreMessageBox.question(
            parent=self,
            title=_("Confirm Deletion"),
            text=_("Are you sure you want to delete {n} items from the archive?").format(n=len(selected)),
        )
        if ans != VitreMessageBox.StandardButton.Yes:
            return

        names = [e.name for e in selected]

        def task(prog):
            return delete_from_archive(self._info.path, names, password=self._password, progress=prog)

        def on_done(_):
            self.open_archive(self._info.path, password=self._password)

        self._run(_("Deleting items..."), task, on_done)

    # ---------------------------------------------------------------------------
    # Drag and Drop Support
    # ---------------------------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if not urls:
            return
        paths = [Path(u.toLocalFile()) for u in urls if Path(u.toLocalFile()).exists()]
        if not paths:
            return

        # Case 1: Drop archive to open it
        if len(paths) == 1 and is_archive_path(paths[0]):
            self.open_archive(paths[0])
            event.acceptProposedAction()
            return

        # Case 2: Drop files onto existing open archive
        if self._info:
            ans = VitreMessageBox.question(
                parent=self,
                title=_("Add Files to Archive"),
                text=_("Do you want to add {n} files to '{archive}'?").format(
                    n=len(paths), archive=self._info.path.name
                ),
            )
            if ans == VitreMessageBox.StandardButton.Yes:
                def task(prog):
                    return add_to_archive(self._info.path, paths, password=self._password, progress=prog)

                def on_done(_):
                    self.open_archive(self._info.path, password=self._password)

                self._run(_("Adding files..."), task, on_done)
                event.acceptProposedAction()

    def closeEvent(self, event):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(1500)
        super().closeEvent(event)

    # ---------------------------------------------------------------------------
    # Retranslate UI
    # ---------------------------------------------------------------------------
    def retranslate_ui(self):
        self.btn_open.setText(_("Open"))
        self.btn_new.setText(_("New"))
        self.btn_add.setText(_("Add"))
        self.btn_extract.setText(_("Extract"))
        self.btn_extract_to.setText(_("Extract To..."))
        self.btn_up.setText(_("Up"))
        self.search.setPlaceholderText(_("Search in archive..."))
        self.table.setHorizontalHeaderLabels([
            _("Name"), _("Size"), _("Packed"), _("Modified"), _("Ratio")
        ])
        self._update_path_label()
        self._push_title()
