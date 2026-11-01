# -*- coding: utf-8 -*-
"""
Vitre Archive - Application Lifecycle (VitreArchiveApp)
Unified application controller powered by VitreApplication.
Handles headless CLI operations (extract-to, extract-here, output)
and GUI desktop application lifecycle.
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_archive.core.constants import APP_ID, APP_VERSION, APP_TITLE
from src.vitre_archive.window import VitreArchiveWindow


def _clean_path(p: str) -> Path:
    s = p.strip().strip("'").strip('"')
    if s.startswith("file://"):
        s = s[7:]
    return Path(s)


class VitreArchiveApp(VitreApplication):
    """
    Native Vitre Archive Manager Application Lifecycle Controller.
    Features:
    - Multi-instance support (single_instance=False)
    - Headless CLI extraction and compression tools
    - GUI window creation with VitreArchiveWindow
    - Unified theme and cursor service management
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id=APP_ID,
            app_title=APP_TITLE,
            icon="archive_manager",
            version=APP_VERSION,
            single_instance=False,
            parent=parent,
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Constructs argument parser extending VitreApplication defaults."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--extract-to",
            dest="extract_to",
            default=None,
            help=_("Extract archive to directory (headless) and exit"),
        )
        parser.add_argument(
            "--extract-here",
            action="store_true",
            help=_("Extract archive next to itself (headless) and exit"),
        )
        parser.add_argument(
            "--format",
            dest="fmt",
            default="zip",
            help=_("Archive format for --output (zip, tar.gz, tar, tar.bz2, tar.xz, 7z)"),
        )
        parser.add_argument(
            "--output",
            dest="output",
            default=None,
            help=_("Create archive at this path from SOURCES (headless)"),
        )
        parser.add_argument(
            "--password",
            dest="password",
            default=None,
            help=_("Archive password (extract / zip, 7z create)"),
        )
        return parser

    def run(self, argv: Optional[List[str]] = None) -> int:
        """Parses CLI arguments. Executes headless operations or launches GUI."""
        if argv is not None:
            if not argv or argv[0].startswith("-") or not argv[0].endswith(("vitre-archive", ".py")):
                argv = ["vitre-archive"] + list(argv)

        args = self.parse_arguments(argv)

        if getattr(args, "as_admin", False) or os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1":
            os.environ["VITRE_ADMIN"] = "1"
            os.environ["ARTAN_ADMIN"] = "1"

        # --- Headless Mode ---
        if getattr(args, "extract_to", None) or getattr(args, "extract_here", False) or getattr(args, "output", None):
            from src.vitre_archive.core.engine import (
                ArchiveError,
                extract_archive,
                extract_here,
                create_archive,
            )
            try:
                raw_files = getattr(args, "files", []) or []
                if args.output:
                    if not raw_files:
                        print(_("No source files given."), file=sys.stderr)
                        return 2
                    srcs = [_clean_path(s) for s in raw_files]
                    dest = create_archive(
                        _clean_path(args.output),
                        srcs,
                        fmt=args.fmt,
                        password=args.password,
                    )
                    print(str(dest))
                    return 0

                target = _clean_path(raw_files[0]) if raw_files else None
                if not target:
                    print(_("No archive specified."), file=sys.stderr)
                    return 2

                if args.extract_here:
                    dest = extract_here(target, password=args.password)
                else:
                    dest = extract_archive(
                        target,
                        _clean_path(args.extract_to),
                        password=args.password,
                    )
                print(str(dest))
                return 0
            except (ArchiveError, Exception) as e:
                print(f"vitre-archive: {e}", file=sys.stderr)
                return 1

        # --- GUI Mode ---
        return super().run(argv)

    def create_main_window(self) -> QWidget:
        """Instantiates the primary VitreArchiveWindow."""
        initial = None
        as_admin = False

        if self._parsed_args:
            raw_files = getattr(self._parsed_args, "files", []) or []
            if raw_files:
                cand = _clean_path(raw_files[0])
                if cand.exists() and cand.is_file():
                    initial = cand
            as_admin = bool(getattr(self._parsed_args, "as_admin", False))

        if not as_admin:
            as_admin = bool(os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1")

        win = VitreArchiveWindow(initial_archive=initial, as_admin=as_admin)
        return win

    def on_open_file(self, file_path: Path):
        """Handles opening an archive in an existing or new window."""
        win = self.main_window
        if win and isinstance(win, VitreArchiveWindow):
            win.open_archive(file_path)
            self.activate_main_window()
        else:
            win = VitreArchiveWindow(initial_archive=file_path)
            win.show()
            self.set_main_window(win)

    def on_theme_changed(self, mode, palette):
        """Theme reactive callback."""
        super().on_theme_changed(mode, palette)
        win = self.main_window
        if win and isinstance(win, VitreArchiveWindow) and hasattr(win.main_view, "_refresh_table"):
            win.main_view._refresh_table()
