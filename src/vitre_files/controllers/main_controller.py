# -*- coding: utf-8 -*-
"""
Vitre Files - Application Main Controller (FilesController)
Coordinates navigation, filesystem services, file operations, clipboard, and view state.
"""

from pathlib import Path
from typing import Optional, List, Union

from PySide6.QtCore import QObject, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_files.core.constants import ViewMode, SortField, SortOrder, IconSize
from src.vitre_files.core.services import FileInfo, FileSystemService
from src.vitre_files.core.operations import FileOperations, clipboard
from src.vitre_ui import (
    VitrePropertiesDialog,
    VitreDeleteConfirmDialog,
    VitreProtectedFolderDialog,
    VitreOpenWithDialog,
    VitreNewItemDialog,
)


class FilesController(QObject):
    """
    Main controller for Vitre Files tab sessions and filesystem orchestration.
    """
    status_changed = Signal(str)
    operation_finished = Signal(str)

    def __init__(self, service: Optional[FileSystemService] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.service = service or FileSystemService(parent=self)
        self.clipboard = clipboard

    def navigate_to(self, path: Union[Path, str]) -> bool:
        p = Path(path).resolve()
        return self.service.navigate_to(p)

    def go_back(self) -> bool:
        return self.service.go_back()

    def go_forward(self) -> bool:
        return self.service.go_forward()

    def go_up(self) -> bool:
        return self.service.go_up()

    def refresh(self):
        self.service.refresh()

    def set_search_query(self, query: str):
        self.service.set_search_query(query)

    def set_show_hidden(self, show: bool):
        self.service.set_show_hidden(show)

    def set_sort(self, field: SortField, order: Optional[SortOrder] = None):
        self.service.set_sort(field, order)

    def copy_items(self, paths: List[Path]):
        self.clipboard.set_copy(paths)
        self.status_changed.emit(_("{count} öğe kopyalandı").format(count=len(paths)))

    def cut_items(self, paths: List[Path]):
        self.clipboard.set_cut(paths)
        self.status_changed.emit(_("{count} öğe kesildi").format(count=len(paths)))

    def paste_items(self, destination: Path) -> bool:
        if not self.clipboard.has_items():
            return False
        items = list(self.clipboard.items)
        is_cut = self.clipboard.is_cut
        if is_cut:
            ok = FileOperations.move_items(items, destination, is_async=True)
            self.clipboard.clear()
        else:
            ok = FileOperations.copy_items(items, destination, is_async=True)
        return ok

    def delete_or_trash_items(self, items: List[Path], permanent: bool = False, parent=None) -> bool:
        protected = [p for p in items if FileOperations.is_protected_folder(p)]
        if protected:
            dlg = VitreProtectedFolderDialog(items=protected, parent=parent)
            dlg.exec()
            return False

        if permanent:
            dlg = VitreDeleteConfirmDialog(files=items, permanent=True, parent=parent)
            if dlg.exec() != VitreDeleteConfirmDialog.DialogCode.Accepted:
                return False
            return FileOperations.delete_items(items, is_async=True)
        else:
            return FileOperations.trash_or_delete_items(items, is_async=True)

    def rename_item(self, target: Path, new_name: str) -> bool:
        return FileOperations.rename_item(target, new_name)

    def create_folder(self, parent_dir: Path, folder_name: str) -> Optional[Path]:
        return FileOperations.create_folder(parent_dir, folder_name)

    def create_file(self, parent_dir: Path, file_name: str) -> Optional[Path]:
        return FileOperations.create_file(parent_dir, file_name)

    def open_item(self, path: Path, bridge=None, parent=None, as_admin: Optional[bool] = None) -> bool:
        return FileOperations.open_item(path, bridge=bridge, parent=parent, as_admin=as_admin)

    def open_with(self, path: Path, parent=None, bridge=None, as_admin: Optional[bool] = None) -> bool:
        return FileOperations.open_with(path, parent=parent, bridge=bridge, as_admin=as_admin)

    def show_properties(self, paths: List[Path], parent=None):
        dlg = VitrePropertiesDialog(paths, parent=parent)
        dlg.exec()


__all__ = ["FilesController"]

