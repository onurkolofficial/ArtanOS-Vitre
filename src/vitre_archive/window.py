# -*- coding: utf-8 -*-
"""
Vitre Archive (vitre-archive) - Main Window & Embedded Content Widget
QVitre pencere sistemiyle uyumlu acrylic/karanlık arayüz:
- Standalone frameless pencere (VitreArchiveWindow)
- Gömülü içerik (ArchiveContentWidget + create_archive_widget fabrikası)
- Sürükle-bırak, arşiv listesi, çıkarma/sıkıştırma, parola desteği, ilerleme çubuğu

7Zip / WinRAR uyumluluğu engine.py tarafından garanti edilir
(ZIP_DEFLATED + allowZip64 + UTF-8; TAR PAX_FORMAT).
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from PySide6.QtCore import Qt, QSize, Signal, QThread
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QTableWidget, QTableWidgetItem, QHeaderView,
    QLineEdit, QProgressBar, QFileDialog, QMessageBox, QInputDialog,
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QAbstractItemView,
)

from src.vitre_shell.i18n import _
from src.vitre_ui.svgicons import SvgIconHelper
from src.vitre_shell.core.blur import enable_window_blur
from src.vitre_ui.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag

from .models import (
    ArchiveEntry, ArchiveInfo, detect_format, is_archive_path,
    format_label, format_size, suggest_archive_name, PRIMARY_CREATE_FORMATS,
)
from .engine import (
    ArchiveError, ArchivePasswordError, is_password_error,
    list_archive, extract_archive, extract_here,
    extract_to_folder, create_archive,
)



# ---------------------------------------------------------------------------
# Arka plan işçisi (UI donmasın diye liste/çıkar/oluştur işleri burada koşar)
# ---------------------------------------------------------------------------

class _ArchiveWorker(QThread):
    progressed = Signal(int, int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, task: Callable, parent=None):
        super().__init__(parent)
        self._task = task

    def run(self):
        try:
            result = self._task(self.prog)
        except ArchiveError as e:
            self.failed.emit(str(e))
        except Exception as e:  # beklenmeyen hata: yine de kullanıcıya göster
            self.failed.emit(f"{e}")
        else:
            self.done.emit(result)

    def prog(self, done_n: int, total_n: int, name: str = ""):
        try:
            self.progressed.emit(int(done_n), int(total_n), str(name))
        except Exception:
            pass


from .dialogs import (
    QVitreArchiveMessageBox,
    QVitrePasswordDialog,
    NewArchiveDialog,
    ArchiveProgressDialog,
)

_NewArchiveDialog = NewArchiveDialog


# ---------------------------------------------------------------------------
# Ana içerik
# ---------------------------------------------------------------------------

class ArchiveContentWidget(QWidget):
    """Gömülü / bağımsız çalışabilen arşiv yöneticisi içeriği."""

    title_changed = Signal(str)

    DEFAULT_WIDTH = 920
    DEFAULT_HEIGHT = 620

    def __init__(self, initial_archive: Optional[Path] = None, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._container = None
        self._worker: Optional[_ArchiveWorker] = None
        self._info: Optional[ArchiveInfo] = None
        self._password: Optional[str] = None
        self._prefix: str = ""  # klasör içi gezinme
        self._all_entries: List[ArchiveEntry] = []

        self.setObjectName("archiveContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)

        self._init_ui()
        self._set_busy(False)
        self._update_actions()

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

        if initial_archive:
            self.open_archive(Path(initial_archive))

    # -- QVitre gömülü pencere protokolü -----------------------------------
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

    # -- Arayüz -------------------------------------------------------------
    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Üst araç çubuğu
        bar = QHBoxLayout()
        bar.setSpacing(6)

        self.btn_open = QPushButton(_("Open"))
        self.btn_open.setIcon(SvgIconHelper.icon("folder", "#38bdf8", 15))
        self.btn_open.clicked.connect(self._on_open_clicked)
        bar.addWidget(self.btn_open)

        self.btn_new = QPushButton(_("New"))
        self.btn_new.setIcon(SvgIconHelper.icon("file_plus", "#38bdf8", 15))
        self.btn_new.clicked.connect(self._on_new_clicked)
        bar.addWidget(self.btn_new)

        self.btn_add = QPushButton(_("Add"))
        self.btn_add.setIcon(SvgIconHelper.icon("plus", "#38bdf8", 15))
        self.btn_add.clicked.connect(self._on_add_clicked)
        bar.addWidget(self.btn_add)

        self.btn_extract = QPushButton(_("Extract"))
        self.btn_extract.setIcon(SvgIconHelper.icon("paste", "#38bdf8", 15))
        self.btn_extract.clicked.connect(self._on_extract_clicked)
        bar.addWidget(self.btn_extract)

        self.btn_extract_to = QPushButton(_("Extract To..."))
        self.btn_extract_to.setIcon(SvgIconHelper.icon("copy", "#38bdf8", 15))
        self.btn_extract_to.clicked.connect(self._on_extract_to_clicked)
        bar.addWidget(self.btn_extract_to)

        self.btn_up = QPushButton(_("Up"))
        self.btn_up.setIcon(SvgIconHelper.icon("folder", "#94a3b8", 14))
        self.btn_up.clicked.connect(self._on_up_clicked)
        bar.addWidget(self.btn_up)

        bar.addStretch(1)

        self.search = QLineEdit(self)
        self.search.setPlaceholderText(_("Search in archive..."))
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(220)
        self.search.textChanged.connect(self._refresh_table)
        bar.addWidget(self.search)

        self.fmt_badge = QLabel("", self)
        self.fmt_badge.setStyleSheet(
            "background: rgba(56,189,248,0.16); color: #38bdf8; "
            "border: 1px solid rgba(56,189,248,0.35); border-radius: 6px; "
            "padding: 3px 10px; font-weight: 700; font-size: 11px;")
        self.fmt_badge.setVisible(False)
        bar.addWidget(self.fmt_badge)

        root.addLayout(bar)

        # Yol / bilgi satırı
        self.path_label = QLabel(_("No archive open. Drop an archive here or use Open."), self)
        self.path_label.setStyleSheet("color: #94a3b8; font-size: 12px;")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        root.addWidget(self.path_label)

        # Tablo
        self.table = QTableWidget(0, 5, self)
        self.table.setHorizontalHeaderLabels(
            [_("Name"), _("Size"), _("Packed"), _("Modified"), _("Ratio")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3, 4):
            self.table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.table.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.table.setStyleSheet("""
            QTableWidget { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08);
                           border-radius: 8px; color: #e2e8f0; font-size: 12px; gridline-color: rgba(255,255,255,0.06); }
            QTableWidget::item { padding: 4px 6px; }
            QTableWidget::item:selected { background: rgba(56,189,248,0.22); color: #ffffff; }
            QHeaderView::section { background: rgba(255,255,255,0.05); color: #94a3b8; border: none;
                                   padding: 6px; font-weight: 600; font-size: 11px; }
        """)
        root.addWidget(self.table, 1)

        # Alt durum çubuğu
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self.status = QLabel("", self)
        self.status.setStyleSheet("color: #94a3b8; font-size: 11.5px;")
        foot.addWidget(self.status, 1)
        self.progress = QProgressBar(self)
        self.progress.setMaximumWidth(260)
        self.progress.setVisible(False)
        self.progress.setTextVisible(True)
        foot.addWidget(self.progress)
        root.addLayout(foot)

        self.setStyleSheet("QWidget#archiveContentWidget { background: transparent; }"
                           "QPushButton { background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.10);"
                           " border-radius: 7px; padding: 5px 12px; color: #e2e8f0; font-size: 12px; font-weight: 600; }"
                           "QPushButton:hover { background: rgba(56,189,248,0.16); border-color: rgba(56,189,248,0.35); }"
                           "QPushButton:disabled { color: #475569; background: rgba(255,255,255,0.02); }"
                           "QLineEdit { background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.10);"
                           " border-radius: 7px; padding: 5px 10px; color: #e2e8f0; font-size: 12px; }")

    def retranslate_ui(self):
        self.btn_open.setText(_("Open"))
        self.btn_new.setText(_("New"))
        self.btn_add.setText(_("Add"))
        self.btn_extract.setText(_("Extract"))
        self.btn_extract_to.setText(_("Extract To..."))
        self.btn_up.setText(_("Up"))
        self.search.setPlaceholderText(_("Search in archive..."))
        self.table.setHorizontalHeaderLabels(
            [_("Name"), _("Size"), _("Packed"), _("Modified"), _("Ratio")])
        if not self._info:
            self.path_label.setText(_("No archive open. Drop an archive here or use Open."))
        self._push_title()

    # -- Durum yardımcıları --------------------------------------------------
    def _set_busy(self, busy: bool, text: str = ""):
        self.progress.setVisible(busy)
        if busy:
            self.progress.setRange(0, 100)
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
        self.status.setText(
            _("{n} files, {size} total").format(n=n_files, size=format_size(total)))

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

    def _on_prog(self, done_n: int, total_n: int, name: str):
        total_n = max(total_n, 1)
        self.progress.setValue(int(done_n * 100 / total_n))
        if name:
            self.status.setText(f"{done_n}/{total_n} - {name[:80]}")

    def _on_fail(self, msg: str):
        self._set_busy(False)
        self._update_actions()
        if is_password_error(msg):
            target_path = getattr(self, "_current_archive_path", None) or (self._info.path if self._info else None)
            if target_path:
                pwd, ok = QVitrePasswordDialog.getPassword(self, _("Password Required"),
                                                           _("Archive password:"))
                if ok and pwd:
                    self._password = pwd
                    self.open_archive(target_path, password=pwd)
                    return
        QVitreArchiveMessageBox.warning(self, _("Archive Manager"), msg)

    def _on_done(self, result, on_done: Callable):
        self._set_busy(False)
        self._update_actions()
        try:
            on_done(result)
        except Exception as e:
            QVitreArchiveMessageBox.warning(self, _("Archive Manager"), f"{e}")

    # -- Arşiv açma ----------------------------------------------------------
    def open_archive(self, path: Path | str, password: Optional[str] = None):
        p = Path(str(path))
        if not p.is_file():
            QVitreArchiveMessageBox.warning(self, _("Archive Manager"),
                                            _("File not found: {p}").format(p=p))
            return
        if not is_archive_path(p):
            QVitreArchiveMessageBox.warning(self, _("Archive Manager"),
                                            _("Unsupported archive format: {p}").format(p=p.name))
            return
        self._current_archive_path = p
        if password is not None:
            self._password = password
        pwd = self._password

        def task(prog):
            prog(0, 1, p.name)
            info = list_archive(p, password=pwd)
            prog(1, 1, p.name)
            return info

        def applied(info: ArchiveInfo):
            if info.password_protected and not pwd:
                pw, ok = QVitrePasswordDialog.getPassword(self, _("Password Required"),
                                                          _("Archive password:"))
                if ok and pw:
                    self._password = pw
                    if not info.entries:
                        self.open_archive(p, password=pw)
                        return
                elif not info.entries:
                    self._info = info
                    self._all_entries = []
                    self._prefix = ""
                    self._render_header()
                    self._refresh_table()
                    return
            self._info = info
            self._all_entries = list(info.entries)
            self._prefix = ""
            self._render_header()
            self._refresh_table()
            self._update_status()
            self._push_title()

        self._run(_("Opening archive..."), task, applied)

    def _render_header(self):
        if not self._info:
            self.path_label.setText(_("No archive open. Drop an archive here or use Open."))
            return
        lock = " 🔒" if self._info.password_protected else ""
        shown = f"{self._prefix}" if self._prefix else ""
        self.path_label.setText(f"{self._info.path}{lock}  {shown}")
        self._update_actions()

    # -- Tablo ----------------------------------------------------------------
    def _visible_entries(self) -> List[ArchiveEntry]:
        q = self.search.text().strip().lower()
        out = []
        for e in self._all_entries:
            name = e.name
            if self._prefix:
                if not name.startswith(self._prefix):
                    continue
                name = name[len(self._prefix):]
                if not name or "/" in name.strip("/"):
                    # Yalnızca bir alt düzeyi göster
                    continue
            if q and q not in name.lower():
                continue
            out.append((e, name))
        return out

    def _refresh_table(self):
        if not self._info:
            self.table.setRowCount(0)
            return
        rows = self._visible_entries()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for r, (e, shown) in enumerate(rows):
            it_name = QTableWidgetItem(("📁 " if e.is_dir else "📄 ") + shown.strip("/"))
            it_name.setData(Qt.UserRole, e.name)
            self.table.setItem(r, 0, it_name)
            it_size = QTableWidgetItem("" if e.is_dir else format_size(e.size))
            it_size.setData(Qt.UserRole, e.size)
            self.table.setItem(r, 1, it_size)
            it_pack = QTableWidgetItem("" if e.is_dir else format_size(e.compressed_size))
            it_pack.setData(Qt.UserRole, e.compressed_size)
            self.table.setItem(r, 2, it_pack)
            it_mod = QTableWidgetItem(e.modified.strftime("%Y-%m-%d %H:%M") if e.modified else "—")
            self.table.setItem(r, 3, it_mod)
            it_ratio = QTableWidgetItem("" if e.is_dir else f"%{e.ratio * 100:.0f}")
            it_ratio.setData(Qt.UserRole, e.ratio)
            self.table.setItem(r, 4, it_ratio)
        self.table.setSortingEnabled(True)
        self._update_status()

    def _selected_names(self) -> List[str]:
        names = []
        for it in self.table.selectedItems():
            if it.column() == 0:
                names.append(it.data(Qt.UserRole))
        return names

    def _on_item_double_clicked(self, item: QTableWidgetItem):
        full = item.data(Qt.UserRole) if item.column() == 0 else None
        if not full:
            row_item = self.table.item(item.row(), 0)
            full = row_item.data(Qt.UserRole) if row_item else None
        if not full or not self._info:
            return
        entry = next((e for e in self._all_entries if e.name == full), None)
        if entry and entry.is_dir:
            self._prefix = full if full.endswith("/") else full + "/"
            self._render_header()
            self._refresh_table()
            self._update_actions()
            return
        # Dosyayı geçici klasöre çıkarıp varsayılan uygulamayla aç
        try:
            from src.vitre_files.operations import FileOperations

            tmp = Path(tempfile.mkdtemp(prefix="vitre-archive-open-"))
            extract_archive(self._info.path, tmp, members=[full],
                            password=self._password)
            target = tmp / Path(full).name
            # İç içe yollarda gerçek konumu bul
            if not target.exists():
                found = list(tmp.rglob(Path(full).name))
                target = found[0] if found else tmp / full
            FileOperations.open_item(target, parent=self)
        except Exception as e:
            if is_password_error(e):
                pwd, ok = QVitrePasswordDialog.getPassword(self, _("Password Required"),
                                                           _("Archive password:"))
                if ok and pwd:
                    self._password = pwd
                    self._on_item_double_clicked(item)
                    return
            QVitreArchiveMessageBox.warning(self, _("Archive Manager"), str(e))

    def _on_up_clicked(self):
        if not self._prefix:
            return
        stripped = self._prefix.strip("/")
        if "/" in stripped:
            self._prefix = stripped.rsplit("/", 1)[0] + "/"
        else:
            self._prefix = ""
        self._render_header()
        self._refresh_table()
        self._update_actions()

    # -- Dosya iletişim kutuları ----------------------------------------------
    def _on_open_clicked(self):
        from .models import ARCHIVE_EXTENSIONS

        filt = _("Archives ({exts})").format(
            exts=" ".join("*" + e for e in sorted(ARCHIVE_EXTENSIONS))) + ";;" + _("All files (*)")
        path, _ = QFileDialog.getOpenFileName(self, _("Open Archive"), str(Path.home()), filt)
        if path:
            self._password = None
            self.open_archive(Path(path))

    def _on_new_clicked(self):
        srcs, _ = QFileDialog.getOpenFileNames(self, _("Files to compress"),
                                               str(Path.home()))
        if not srcs and QVitreArchiveMessageBox.question(
                self, _("New Archive"), _("No file chosen. Pick a folder instead?")):
            folder = QFileDialog.getExistingDirectory(self, _("Choose Folder"),
                                                      str(Path.home()))
            if folder:
                srcs = [folder]
        if not srcs:
            return
        dlg = NewArchiveDialog([Path(s) for s in srcs], self)
        if dlg.exec() != QDialog.Accepted:
            return
        name, fmt, level, pwd = dlg.values()
        if not name:
            return
        first_parent = Path(srcs[0]).parent if Path(srcs[0]).is_file() else Path(srcs[0]).parent
        dest = first_parent / name

        def task(prog):
            return create_archive(dest, [Path(s) for s in srcs], fmt=fmt,
                                  password=pwd, level=level, progress=prog)

        def applied(res: Path):
            QVitreArchiveMessageBox.information(self, _("Archive Manager"),
                                                _("Archive created: {p}").format(p=res))
            self._password = pwd
            self.open_archive(res, password=pwd)

        ArchiveProgressDialog.run_task(
            parent=self,
            title=_("Creating archive..."),
            action_text=_("Compressing files..."),
            icon_name="package",
            task_fn=task,
            on_done=applied,
        )

    def _on_add_clicked(self):
        if not self._info:
            return
        paths, _ = QFileDialog.getOpenFileNames(self, _("Add files to archive"),
                                                str(Path.home()))
        if not paths:
            folder = QFileDialog.getExistingDirectory(self, _("Choose Folder (optional)"),
                                                      str(Path.home()))
            if not folder:
                return
            paths = [folder]
        new_paths = [Path(p) for p in paths]
        archive = self._info.path
        fmt = self._info.format
        pwd = self._password

        def task(prog):
            _add_files_to_archive(archive, new_paths, fmt, prog)
            return list_archive(archive, password=pwd)

        def applied(info: ArchiveInfo):
            self._info = info
            self._all_entries = list(info.entries)
            self._render_header()
            self._refresh_table()

        ArchiveProgressDialog.run_task(
            parent=self,
            title=_("Adding files..."),
            action_text=_("Adding files to archive..."),
            icon_name="package",
            task_fn=task,
            on_done=applied,
        )

    def _on_extract_clicked(self):
        if not self._info:
            return
        names = self._selected_names()
        dest = self._info.path.parent
        if self._ask_password_if_needed():
            return
        archive = self._info.path

        def task(prog):
            return extract_archive(archive, dest,
                                   members=names or None, password=self._password, progress=prog)

        def applied(res: Path):
            QVitreArchiveMessageBox.information(self, _("Archive Manager"),
                                                _("Extracted to: {p}").format(p=res))

        def on_fail(err_msg: str):
            if is_password_error(err_msg):
                pwd, ok = QVitrePasswordDialog.getPassword(self, _("Password Required"),
                                                           _("Archive password:"))
                if ok and pwd:
                    self._password = pwd
                    self._on_extract_clicked()
                    return
            QVitreArchiveMessageBox.warning(self, _("Archive Manager"), err_msg)

        ArchiveProgressDialog.run_task(
            parent=self,
            title=_("Extracting..."),
            action_text=_("Extracting archive..."),
            icon_name="archive",
            task_fn=task,
            on_done=applied,
            on_fail=on_fail,
        )

    def _on_extract_to_clicked(self):
        if not self._info:
            return
        folder = QFileDialog.getExistingDirectory(self, _("Extract To..."),
                                                  str(self._info.path.parent))
        if not folder:
            return
        names = self._selected_names()
        if self._ask_password_if_needed():
            return
        archive = self._info.path

        def task(prog):
            return extract_archive(archive, Path(folder),
                                   members=names or None, password=self._password, progress=prog)

        def applied(res: Path):
            QVitreArchiveMessageBox.information(self, _("Archive Manager"),
                                                _("Extracted to: {p}").format(p=res))

        def on_fail(err_msg: str):
            if is_password_error(err_msg):
                pwd, ok = QVitrePasswordDialog.getPassword(self, _("Password Required"),
                                                           _("Archive password:"))
                if ok and pwd:
                    self._password = pwd
                    self._on_extract_to_clicked()
                    return
            QVitreArchiveMessageBox.warning(self, _("Archive Manager"), err_msg)

        ArchiveProgressDialog.run_task(
            parent=self,
            title=_("Extracting..."),
            action_text=_("Extracting archive..."),
            icon_name="archive",
            task_fn=task,
            on_done=applied,
            on_fail=on_fail,
        )

    def _ask_password_if_needed(self) -> bool:
        """Parola gerekliyse sorar; kullanıcı vazgeçerse True döndürür."""
        if self._info and self._info.password_protected and not self._password:
            pwd, ok = QVitrePasswordDialog.getPassword(self, _("Password Required"),
                                                       _("Archive password:"))
            if not ok or not pwd:
                return True
            self._password = pwd
        return False

    # -- Sürükle-bırak ---------------------------------------------------------
    def dragEnterEvent(self, event):
        try:
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
                return
        except Exception:
            pass
        super().dragEnterEvent(event)

    def dropEvent(self, event):
        try:
            urls = event.mimeData().urls()
            paths = [Path(u.toLocalFile()) for u in urls if u.isLocalFile()]
            paths = [p for p in paths if p.exists()]
            if not paths:
                return
            event.acceptProposedAction()
            archives = [p for p in paths if p.is_file() and is_archive_path(p)]
            others = [p for p in paths if p not in archives]
            if archives and not others and not self._info:
                self._password = None
                self.open_archive(archives[0])
            elif archives and not others and len(archives) == 1 and self._info:
                self._password = None
                self.open_archive(archives[0])
            elif self._info and others:
                # Açık arşive dosya ekle
                info_path, fmt = self._info.path, self._info.format

                def task(prog):
                    _add_files_to_archive(info_path, others, fmt, prog)
                    return list_archive(info_path, password=self._password)

                def applied(info: ArchiveInfo):
                    self._info = info
                    self._all_entries = list(info.entries)
                    self._render_header()
                    self._refresh_table()

                self._run(_("Adding files..."), task, applied)
            elif others:
                # Yeni arşiv akışı
                dlg = _NewArchiveDialog(others, self)
                if dlg.exec() == QDialog.Accepted:
                    name, fmt, level, pwd = dlg.values()
                    dest = others[0].parent / name if others[0].is_file() else others[0].parent / name

                    def task2(prog):
                        return create_archive(dest, others, fmt=fmt,
                                              password=pwd, level=level, progress=prog)

                    def applied2(res: Path):
                        self._password = pwd
                        self.open_archive(res, password=pwd)

                    self._run(_("Creating archive..."), task2, applied2)
        except Exception:
            super().dropEvent(event)


# ---------------------------------------------------------------------------
# Arşive dosya ekleme (zip doğrudan; tar yeniden kurularak; diğerleri hata)
# ---------------------------------------------------------------------------

def _add_files_to_archive(archive: Path, new_paths: List[Path], fmt: str, prog=None) -> None:
    from datetime import datetime
    from .engine import _iter_source_files

    if fmt == "zip":
        import zipfile

        existing = set()
        try:
            with zipfile.ZipFile(archive, "r") as zf:
                existing = set(zf.namelist())
        except Exception:
            existing = set()
        total = sum(1 for _ in new_paths)
        with zipfile.ZipFile(archive, "a", compression=zipfile.ZIP_DEFLATED,
                             allowZip64=True) as zf:
            for idx, p in enumerate(new_paths, 1):
                items = _iter_source_files([p])
                for real, rel_arc in items:
                    arc = rel_arc
                    if arc in existing:
                        continue
                    existing.add(arc)
                    st = real.stat()
                    mtime = datetime.fromtimestamp(st.st_mtime).timetuple()[:6]
                    if arc.endswith("/") and real.is_dir():
                        zinfo = zipfile.ZipInfo(arc, date_time=mtime)
                        zinfo.external_attr = (0o40755 << 16) | 0x10
                        zinfo.compress_type = zipfile.ZIP_STORED
                        zinfo.flag_bits |= 0x800
                        zf.writestr(zinfo, b"")
                    else:
                        arc_name = arc.replace("\\", "/").rstrip("/")
                        zinfo = zipfile.ZipInfo(arc_name, date_time=mtime)
                        mode = 0o100755 if (st.st_mode & 0o111) else 0o100644
                        zinfo.external_attr = (mode << 16) | 0x20
                        zinfo.compress_type = zipfile.ZIP_DEFLATED
                        zinfo.flag_bits |= 0x800
                        with open(real, "rb") as fin:
                            with zf.open(zinfo, "w") as fout:
                                shutil.copyfileobj(fin, fout, 1024 * 64)
                if prog:
                    prog(idx, max(total, 1), p.name)
        return
    if fmt in ("tar", "tar.gz", "tar.bz2", "tar.xz"):
        # Güvenli yol: mevcut içeriği geçici klasöre çıkar, yenilerle birleştir, yeniden yaz
        with tempfile.TemporaryDirectory(prefix="vitre-archive-add-") as tmp:
            tmp_p = Path(tmp) / "content"
            tmp_p.mkdir()
            extract_archive(archive, tmp_p)
            for p in new_paths:
                target = tmp_p / p.name
                j = 2
                while target.exists():
                    target = tmp_p / f"{p.stem} ({j}){p.suffix if p.is_file() else ''}"
                    j += 1
                if p.is_file():
                    shutil.copy2(p, target)
                else:
                    shutil.copytree(p, target)
            merged = [x for x in tmp_p.iterdir()]
            new_file = archive.with_name(archive.name + ".new")
            create_archive(new_file, merged, fmt=fmt, progress=prog)
            new_file.replace(archive)
        return
    raise ArchiveError(
        _("Adding files to {fmt} archives is not supported; create a new ZIP or TAR.GZ.").format(
            fmt=format_label(fmt)))


# ---------------------------------------------------------------------------
# Başlık çubuğu + bağımsız pencere (QVitre deseni: clock/calculator ile aynı)
# ---------------------------------------------------------------------------

class _ArchiveTitleBar(QWidget):
    def __init__(self, window: QMainWindow, parent=None):
        super().__init__(parent)
        self.window = window
        self.setObjectName("archiveTitleBar")
        self.setFixedHeight(48)
        self._drag_pos = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 8, 0)
        lay.setSpacing(8)

        icon = QLabel(self)
        icon.setPixmap(SvgIconHelper.pixmap("package", "#38bdf8", 16))
        icon.setFixedSize(16, 16)
        lay.addWidget(icon)

        self.title_lbl = QLabel(_("Archive Manager") + " - Artan Linux", self)
        self.title_lbl.setStyleSheet("color: #e2e8f0; font-size: 12px; font-weight: 700;")
        lay.addWidget(self.title_lbl)
        lay.addStretch(1)

        self.btn_min = QPushButton(self)
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#ffffff", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setCursor(Qt.PointingHandCursor)
        self.btn_min.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }"
            "QPushButton:hover { background: rgba(255,255,255,0.18); }")
        self.btn_min.clicked.connect(self.window.showMinimized)
        lay.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 6px; padding: 0px; }"
            "QPushButton:hover { background: rgba(239, 68, 68, 0.88); }")
        self.btn_close.clicked.connect(self.window.close)
        lay.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self.setStyleSheet(
            "QWidget#archiveTitleBar { background: transparent; "
            "border-bottom: 1px solid rgba(255,255,255,0.08); }")

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        elif e.button() == Qt.RightButton:
            gp = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.handle_titlebar_context_menu(gp)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.window.move(self.window.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        e.accept()


class VitreArchiveWindow(FrostedGlassMixin, QMainWindow):
    """Standalone frameless pencere (saat/hesap makinesi deseniyle aynı)."""

    def __init__(self, initial_archive: Optional[Path] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Archive Manager") + " - Artan Linux")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(ArchiveContentWidget.DEFAULT_WIDTH, ArchiveContentWidget.DEFAULT_HEIGHT)
        self.setMinimumSize(720, 460)
        self._init_ui(initial_archive)
        # Shared QVitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "title_bar", None))

    def _init_ui(self, initial_archive: Optional[Path]):
        central = QWidget(self)
        central.setObjectName("archiveCentralWidget")
        central.setStyleSheet("""
            QWidget#archiveCentralWidget { background: transparent; }
        """)
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.setCentralWidget(central)

        self.title_bar = _ArchiveTitleBar(self, central)
        lay.addWidget(self.title_bar)

        self.content_widget = ArchiveContentWidget(
            initial_archive=initial_archive, parent=central)
        self.content_widget.title_changed.connect(
            lambda t: self.title_bar.title_lbl.setText(t + " - Artan Linux"))
        lay.addWidget(self.content_widget, 1)

        try:
            enable_window_blur(self)
        except Exception:
            pass


#: Geriye dönük takma ad (debinstaller'daki VitreDebInstallerWindow gibi)
ArchiveWindow = VitreArchiveWindow


def create_archive_widget(initial_archive: Optional[Path] = None, theme=None) -> ArchiveContentWidget:
    """QVitre pencere yöneticisi için gömülü içerik fabrikası."""
    if isinstance(initial_archive, str):
        initial_archive = Path(initial_archive)
    return ArchiveContentWidget(initial_archive=initial_archive, theme=theme)


__all__ = [
    "ArchiveContentWidget",
    "VitreArchiveWindow",
    "ArchiveWindow",
    "create_archive_widget",
]
