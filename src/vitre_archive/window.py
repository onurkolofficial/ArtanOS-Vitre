# -*- coding: utf-8 -*-
"""
Vitre Archive - VitreArchiveWindow
Standalone top-level window for Archive Manager powered by standard Vitre UI (VitreWindow).
"""

from pathlib import Path
from typing import Optional, Union

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreWindow
from src.vitre_archive.core.constants import (
    APP_ID,
    APP_TITLE,
    DEFAULT_WIDTH,
    DEFAULT_HEIGHT,
    MIN_WIDTH,
    MIN_HEIGHT,
)
from src.vitre_archive.views.main_view import ArchiveMainView

# Backward compatibility alias for shell embedded components
ArchiveContentWidget = ArchiveMainView


class VitreArchiveWindow(VitreWindow):
    """
    Native Vitre Archive Manager standalone window.
    Subclasses VitreWindow to provide standard window controls, acrylic blur,
    themed SVG icons, and smooth resizing.
    """

    def __init__(
        self,
        initial_archive: Optional[Union[Path, str]] = None,
        as_admin: Optional[bool] = None,
        parent=None,
    ):
        if isinstance(initial_archive, str):
            initial_archive = Path(initial_archive)

        super().__init__(
            title=APP_TITLE,
            app_id=APP_ID,
            icon="archive_manager",
            show_title=True,
            width=DEFAULT_WIDTH,
            height=DEFAULT_HEIGHT,
            min_width=MIN_WIDTH,
            min_height=MIN_HEIGHT,
            as_admin=as_admin,
            parent=parent,
        )

        self.main_view = ArchiveMainView(initial_archive=initial_archive, parent=self)
        self.set_content_widget(self.main_view)

        # Sync window title with archive filename
        self.main_view.title_changed.connect(self._on_title_changed)

    def _on_title_changed(self, new_title: str):
        self.set_title(new_title)

    def open_archive(self, path: Union[Path, str]):
        self.main_view.open_archive(Path(path))

    def closeEvent(self, event: QCloseEvent):
        super().closeEvent(event)


def create_archive_widget(
    initial_archive: Optional[Union[Path, str]] = None,
    theme=None,
) -> ArchiveMainView:
    """Factory creating an archive view widget for embedding into the Vitre shell desktop."""
    if isinstance(initial_archive, str):
        initial_archive = Path(initial_archive)
    return ArchiveMainView(initial_archive=initial_archive)


__all__ = [
    "VitreArchiveWindow",
    "ArchiveContentWidget",
    "ArchiveMainView",
    "create_archive_widget",
]
