# -*- coding: utf-8 -*-
"""
Vitre Disk Manager (vitre-diskman) - Standalone Entry Point & Application
Block storage and partition management tool adhering to Vitre UI & ArtanOS Application Architecture.
"""

import sys
import os
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.application import VitreApplication
from src.vitre_diskman.views.main_window import VitreDiskmanWindow


class VitreDiskmanApp(VitreApplication):
    """
    Vitre Disk Manager Application.
    Manages single-instance lifecycle, theme propagation, and CLI arguments.
    """
    def __init__(self, parent=None):
        super().__init__(
            app_id="vitre-diskman",
            app_title=_("Disk Manager"),
            icon="harddrive",
            version="1.0.0.202612",
            single_instance=True,
            parent=parent,
        )
        self.window: VitreDiskmanWindow = None

    def on_init(self) -> None:
        """Invoked during early initialization."""
        pass

    def on_start(self) -> None:
        """Constructs primary window and launches user interface."""
        self.window = VitreDiskmanWindow()
        self.set_main_window(self.window)
        self.window.show()

        args = self.parsed_args
        if getattr(args, "iso", None):
            # Open Flash ISO dialog with prefilled ISO path
            from src.vitre_diskman.views.dialogs import FlashIsoDialog
            dlg = FlashIsoDialog(
                self.window.content_widget.controller.drives,
                preselected_drive=self.window.content_widget.controller.current_drive,
                parent=self.window
            )
            dlg._load_iso(args.iso)
            dlg.exec()

    def on_new_instance_invoked(self, argv: list, cwd: str) -> None:
        """Brings existing window to front when another instance is launched."""
        if self.window:
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Disk Manager"))
    parser.add_argument("--iso", type=str, help=_("Open Bootable USB writer with pre-selected ISO file"))
    parser.add_argument("--cli", action="store_true", help=_("Print detected block devices to terminal"))

    # If --cli, run headless scan
    if "--cli" in sys.argv:
        from src.vitre_diskman.core.backend import DiskManagerBackend
        backend = DiskManagerBackend()
        drives = backend.get_drives(force_refresh=True)
        print(f"{'Path':<12} {'Model':<30} {'Size':<10} {'Type':<8} {'Partitions'}")
        print("-" * 80)
        for d in drives:
            parts_str = ", ".join(p.path or p.name for p in d.partitions)
            print(f"{d.path:<12} {d.model[:30]:<30} {d.display_size:<10} {d.drive_type:<8} {parts_str}")
        return 0

    return VitreDiskmanApp.launch(argv=sys.argv)


if __name__ == "__main__":
    sys.exit(main())
