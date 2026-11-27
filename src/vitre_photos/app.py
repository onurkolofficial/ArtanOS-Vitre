# -*- coding: utf-8 -*-
"""
Vitre Photos - Application Lifecycle Implementation (VitrePhotosApp)
Standardized native ArtanOS photo viewer & editor powered by VitreApplication.
"""

import sys
import argparse
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_photos.window import VitrePhotosWindow


class VitrePhotosApp(VitreApplication):
    """
    Native Vitre Photos Application Lifecycle Controller.
    Features:
    - Multi-instance photo viewer support (single_instance=False)
    - CLI arguments: file path, --slideshow, --as-admin
    - Slideshow startup option
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id="vitre-photos",
            app_title=_("Photos"),
            icon="image",
            version="1.0.0.202611",
            single_instance=False,
            default_settings={
                "slideshow": False,
                "show_toolbar": True,
                "show_filmstrip": True,
            },
            parent=parent
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Extends standard argument parser with Photos-specific options."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--slideshow",
            action="store_true",
            help=_("Start directly in slideshow mode"),
        )
        return parser

    def run(self, argv: Optional[List[str]] = None) -> int:
        """Evaluates CLI arguments and launches the photos window."""
        args = self.parse_arguments(argv)

        # Use first positional file if provided
        target_path = Path(str(args.files[0]).strip("'\"")).resolve() if args.files else None
        win = VitrePhotosWindow(initial_path=target_path)

        if args.slideshow:
            win.show()
            win._toggle_slideshow()
        else:
            win.show()

        return self.qapp.exec()

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone frameless VitrePhotosWindow."""
        return VitrePhotosWindow()

    def on_start(self) -> None:
        """Configures initial slideshow mode from CLI args or persistent settings."""
        if not isinstance(self.main_window, VitrePhotosWindow):
            return

        if self._parsed_args and getattr(self._parsed_args, "slideshow", False):
            self.main_window.start_slideshow()

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Brings existing photos window to front if opened again."""
        super().on_new_instance(args, cwd)
        if not isinstance(self.main_window, VitrePhotosWindow):
            return

        if "--slideshow" in args:
            self.main_window.start_slideshow()

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists slideshow and visibility state."""
        if isinstance(self.main_window, VitrePhotosWindow):
            cw = self.main_window.content_widget
            state_dict["slideshow"] = cw._is_slideshow
            state_dict["show_toolbar"] = cw.toolbar.isVisible()
            state_dict["show_filmstrip"] = cw.filmstrip.isVisible()
            self.settings.set("slideshow", cw._is_slideshow, auto_save=False)
            self.settings.set("show_toolbar", cw.toolbar.isVisible(), auto_save=False)
            self.settings.set("show_filmstrip", cw.filmstrip.isVisible(), auto_save=True)

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores previous slideshow and visibility state."""
        if isinstance(self.main_window, VitrePhotosWindow):
            cw = self.main_window.content_widget
            if state_dict.get("slideshow"):
                cw.start_slideshow()


if __name__ == "__main__":
    app = VitrePhotosApp()
    sys.exit(app.run())
