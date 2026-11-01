# -*- coding: utf-8 -*-
"""
Vitre Archive - Dialogs Package
Modern acrylic dialogs powered by Vitre UI:
- NewArchiveDialog: Archive configuration
- ArchiveProgressDialog: Live progress dialog for compression/extraction
- VitrePasswordDialog: Masked password prompting
- VitreArchiveMessageBox: System message and confirmation boxes
"""

from typing import Optional, Callable
from PySide6.QtCore import Signal, QThread
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreProgressDialog,
    VitrePasswordDialog,
    VitreMessageBox,
    VitreFileDialog,
    VitreSystemDialogs,
)
from src.vitre_archive.dialogs.new_archive import NewArchiveDialog

# Drop-in MessageBox
VitreArchiveMessageBox = VitreMessageBox


class ArchiveProgressDialog(VitreProgressDialog):
    """
    Dedicated progress monitor dialog for compression and extraction operations.
    Subclasses VitreProgressDialog to provide seamless integration with archive workers.
    """

    cancelled = Signal()

    def __init__(
        self,
        title: str = "",
        action_text: str = "",
        icon_name: str = "archive_manager",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(
            title=title or _("Compressing..."),
            description=action_text or _("Processing archive items..."),
            icon_name=icon_name,
            cancellable=True,
            parent=parent,
        )
        self.is_cancelled = False
        if hasattr(self, "cancel_btn") and self.cancel_btn:
            self.cancel_btn.clicked.connect(self._on_cancel_requested)

    def _on_cancel_requested(self):
        self.is_cancelled = True
        self.cancelled.emit()
        self.reject()

    def set_active_file(self, filename: str):
        self.set_status(filename)

    def set_percentage(self, pct: int):
        self.set_progress(pct, 100)

    def update_progress(self, completed: int, total: int, current_file: str = ""):
        if total > 0:
            self.set_progress(completed, total)
        else:
            self.set_progress(completed % 100, 100)
        if current_file:
            self.set_status(current_file)

    @classmethod
    def run_task(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        action_text: str = "",
        icon_name: str = "archive_manager",
        task_fn: Optional[Callable] = None,
        on_done: Optional[Callable] = None,
        on_fail: Optional[Callable] = None,
    ):
        """Convenience method to execute a blocking/threaded task with live progress dialog."""
        dlg = cls(title=title, action_text=action_text, icon_name=icon_name, parent=parent)

        class _SimpleWorker(QThread):
            progressed = Signal(int, int, str)
            done = Signal(object)
            failed = Signal(str)

            def run(self):
                try:
                    res = task_fn(self._prog) if task_fn else None
                    self.done.emit(res)
                except Exception as e:
                    self.failed.emit(str(e))

            def _prog(self, c, t, n=""):
                self.progressed.emit(c, t, n)

        worker = _SimpleWorker(dlg)
        dlg.run_worker(worker, on_finished=on_done, on_error=on_fail)

    def run_worker(
        self,
        worker: QThread,
        on_finished: Optional[Callable] = None,
        on_error: Optional[Callable] = None,
    ):
        """Connects and runs a QThread worker with progress updates."""
        if hasattr(worker, "progressed"):
            worker.progressed.connect(self.update_progress)
        if hasattr(worker, "item_processing"):
            worker.item_processing.connect(self.set_active_file)
        if hasattr(worker, "done"):
            def _done(res):
                if on_finished:
                    on_finished(res)
                self.accept()
            worker.done.connect(_done)
        if hasattr(worker, "failed"):
            def _fail(err):
                if on_error:
                    on_error(err)
                self.reject()
            worker.failed.connect(_fail)
        self.cancelled.connect(lambda: getattr(worker, "cancel", lambda: None)())
        worker.start()
        self.exec()


__all__ = [
    "NewArchiveDialog",
    "ArchiveProgressDialog",
    "VitrePasswordDialog",
    "VitreArchiveMessageBox",
    "VitreFileDialog",
    "VitreSystemDialogs",
]
