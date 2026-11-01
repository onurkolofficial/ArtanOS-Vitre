# -*- coding: utf-8 -*-
"""
Vitre Notepad - Document Page (Tab Content)
Represents a single open document page containing an editor, a splitter,
and an optional Markdown live preview pane.
"""

from pathlib import Path
from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QSplitter
from src.vitre_ui.dialogs.message_box import VitreMessageBox
from src.vitre_ui.dialogs.dialog import VitreFileDialog
from src.vitre_shell.core.i18n import _
from src.vitre_notepad.core.text_utils import is_markdown_file, detect_file_encoding
from src.vitre_notepad.data.models.document_item import DocumentItem
from .editor import NotepadEditor
from .markdown_preview import MarkdownPreviewWidget


class DocumentPage(QWidget):
    """
    Houses the editor and markdown preview pane for a single tab.
    """
    modified_changed = Signal(bool)
    title_updated = Signal(str, bool, bool)  # (title, is_modified, is_markdown)
    cursor_info_changed = Signal(int, int, int, int, int)
    format_state_changed = Signal(bool, bool, bool, bool, str, int)
    zoom_changed = Signal(int)

    def __init__(self, file_path: Optional[Path] = None, is_dark: bool = True, parent=None, document_item: Optional[DocumentItem] = None):
        super().__init__(parent)
        self.is_dark = is_dark
        self.document_item = document_item or DocumentItem(path=file_path)
        self._current_path: Optional[Path] = self.document_item.path
        self._is_modified: bool = self.document_item.is_modified
        self._encoding: str = self.document_item.encoding

        self._init_ui()
        self._connect_signals()

        if self._current_path:
            self.load_file(self._current_path)
        else:
            self._update_title()

    def _init_ui(self):
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.splitter = QSplitter(Qt.Horizontal, self)
        self.splitter.setAttribute(Qt.WA_TranslucentBackground, True)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(2)
        self.splitter.setStyleSheet("""
            QSplitter {
                background: transparent;
            }
            QSplitter::handle {
                background: rgba(255, 255, 255, 0.08);
            }
        """)

        # Editor
        self.editor = NotepadEditor(self, is_dark=self.is_dark)
        self.splitter.addWidget(self.editor)

        # Markdown Preview Pane
        self.preview = MarkdownPreviewWidget(self, is_dark=self.is_dark)
        self.preview.setVisible(False)
        self.preview.closed.connect(lambda: self.toggle_markdown_preview(False))
        self.splitter.addWidget(self.preview)

        lay.addWidget(self.splitter)

    def _connect_signals(self):
        self.editor.textChanged.connect(self._on_text_changed)
        self.editor.cursor_info_changed.connect(self.cursor_info_changed.emit)
        self.editor.format_state_changed.connect(self.format_state_changed.emit)
        self.editor.zoom_changed.connect(self.zoom_changed.emit)

    def _on_text_changed(self):
        if not self._is_modified:
            self._is_modified = True
            self.document_item.is_modified = True
            self.modified_changed.emit(True)
            self._update_title()

        if self.preview.isVisible():
            self.preview.update_markdown(self.editor.toPlainText())

    def _update_title(self):
        title = self.get_display_title()
        is_md = self.is_markdown
        self.title_updated.emit(title, self._is_modified, is_md)

    def get_display_title(self) -> str:
        if self._current_path:
            return self._current_path.name
        return _("Untitled.txt")

    def get_file_format_label(self) -> str:
        if self.is_markdown:
            return _("Markdown (*.md)")
        return _("Plain Text")

    def load_file(self, path: Path) -> bool:
        """Loads file content from disk."""
        resolved = Path(path).resolve()
        if not resolved.exists() or not resolved.is_file():
            return False

        encoding = detect_file_encoding(resolved)
        try:
            with open(resolved, "r", encoding=encoding, errors="replace") as f:
                content = f.read()
        except Exception as e:
            VitreMessageBox.critical(self, _("Error"), f"{_('Failed to open file')}:\n{e}")
            return False

        self._current_path = resolved
        self._encoding = encoding
        self.document_item.mark_saved(resolved)
        self.document_item.encoding = encoding

        self.editor.blockSignals(True)
        if self.document_item.is_markdown:
            self.editor.setPlainText(content)
        elif resolved.suffix.lower() in [".html", ".htm"]:
            self.editor.setHtml(content)
        else:
            self.editor.setPlainText(content)
        self.editor.document().setModified(False)
        self.editor.blockSignals(False)

        self._is_modified = False
        self.document_item.is_modified = False
        self.modified_changed.emit(False)

        if self.is_markdown:
            self.toggle_markdown_preview(True)
        else:
            self.toggle_markdown_preview(False)

        self._update_title()
        self.editor._on_cursor_changed()
        return True

    def save_file(self, path: Optional[Path] = None) -> bool:
        """Saves current content to disk."""
        target_path = Path(path).resolve() if path else self._current_path
        if not target_path:
            return self.save_file_as()
        return self._write_to_disk(target_path)

    def save_file_as(self) -> bool:
        initial_dir = str(self._current_path.parent) if self._current_path else str(Path.home())
        default_name = self.get_display_title()
        initial_target = str(Path(initial_dir) / default_name)

        file_path, selected_filter = VitreFileDialog.getSaveFileName(
            self,
            _("Save Document As"),
            initial_target,
            _("Text Document (*.txt);;Markdown Document (*.md);;All Files (*)")
        )
        if file_path:
            p = Path(file_path).resolve()
            if self._write_to_disk(p):
                self._current_path = p
                self.document_item.mark_saved(p)
                self._update_title()
                return True
        return False

    def _write_to_disk(self, path: Path) -> bool:
        content = self.editor.toPlainText()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", encoding=self._encoding, errors="replace") as f:
                f.write(content)
            self.editor.document().setModified(False)
            self._current_path = path
            self._is_modified = False
            self.document_item.mark_saved(path)
            self.modified_changed.emit(False)
            self._update_title()
            return True
        except PermissionError:
            try:
                import subprocess, sys
                if sys.platform != "win32":
                    proc = subprocess.run(
                        ["pkexec", "tee", str(path)],
                        input=content.encode(self._encoding, errors="replace"),
                        stdout=subprocess.DEVNULL,
                        check=True
                    )
                    self.editor.document().setModified(False)
                    self._current_path = path
                    self._is_modified = False
                    self.document_item.mark_saved(path)
                    self.modified_changed.emit(False)
                    self._update_title()
                    return True
            except Exception:
                pass
            VitreMessageBox.critical(self, _("Error"), f"{_('Failed to save file')}:\n{_('Permission denied')}")
            return False
        except Exception as e:
            VitreMessageBox.critical(self, _("Error"), f"{_('Failed to save file')}:\n{e}")
            return False

    def export_file(self, fmt: str):
        default_dir = str(self._current_path.parent) if self._current_path else str(Path.home())
        base_stem = self._current_path.stem if self._current_path else _("Document")

        if fmt == "pdf":
            file_path, selected_filter = VitreFileDialog.getSaveFileName(
                self, _("Export as PDF"), str(Path(default_dir) / f"{base_stem}.pdf"), "PDF Files (*.pdf)"
            )
            if file_path:
                try:
                    from PySide6.QtGui import QPdfWriter, QPageSize
                    writer = QPdfWriter(file_path)
                    writer.setPageSize(QPageSize(QPageSize.A4))
                    self.editor.document().print_(writer)
                except Exception:
                    try:
                        from PySide6.QtPrintSupport import QPrinter
                        printer = QPrinter(QPrinter.HighResolution)
                        printer.setOutputFormat(QPrinter.PdfFormat)
                        printer.setOutputFileName(file_path)
                        self.editor.document().print_(printer)
                    except Exception as e:
                        VitreMessageBox.warning(self, _("Export Error"), f"{_('Failed to export PDF')}:\n{e}")
        elif fmt == "html":
            file_path, selected_filter = VitreFileDialog.getSaveFileName(
                self, _("Export as HTML"), str(Path(default_dir) / f"{base_stem}.html"), "HTML Files (*.html)"
            )
            if file_path:
                html = self.editor.toHtml()
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(html)
        elif fmt in ("md", "txt"):
            ext = ".md" if fmt == "md" else ".txt"
            file_path, selected_filter = VitreFileDialog.getSaveFileName(
                self, _("Export File"), str(Path(default_dir) / f"{base_stem}{ext}"), f"*{ext}"
            )
            if file_path:
                text = self.editor.toPlainText()
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(text)

    def toggle_markdown_preview(self, show: Optional[bool] = None) -> bool:
        """Toggles the side-by-side Markdown preview pane."""
        if show is None:
            show = not self.preview.isVisible()
        self.preview.setVisible(show)
        if show:
            self.preview.update_markdown(self.editor.toPlainText())
            self.splitter.setSizes([int(self.width() * 0.5), int(self.width() * 0.5)])
        return show

    def apply_theme(self, is_dark: bool):
        self.is_dark = is_dark
        if hasattr(self, "editor") and self.editor:
            self.editor.apply_theme(is_dark)
        if hasattr(self, "preview") and self.preview:
            self.preview.apply_theme(is_dark)

    @property
    def current_path(self) -> Optional[Path]:
        return self._current_path

    @property
    def is_modified(self) -> bool:
        return self._is_modified

    @property
    def is_markdown(self) -> bool:
        if self._current_path:
            return is_markdown_file(self._current_path)
        return self.document_item.is_markdown

    @property
    def encoding(self) -> str:
        return self._encoding
