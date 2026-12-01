# -*- coding: utf-8 -*-
"""
Vitre Store (vitre-store) - Standalone Entry Point & Application
Modern curated software center adhering to Vitre UI & ArtanOS Application Architecture.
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
from src.vitre_store.core.models import StoreCategory
from src.vitre_store.views.main_window import VitreStoreWindow


class VitreStoreApp(VitreApplication):
    """
    Vitre Software Store Application.
    Manages single-instance lifecycle, theme propagation, and CLI arguments.
    """
    def __init__(self, parent=None):
        super().__init__(
            app_id="vitre-store",
            app_title=_("Software Store"),
            icon="store",
            version="1.0.0.202612",
            single_instance=True,
            parent=parent,
        )
        self.window: VitreStoreWindow = None

    def on_init(self) -> None:
        """Invoked during early initialization."""
        pass

    def on_start(self) -> None:
        """Constructs primary window and launches user interface."""
        args = self.parsed_args
        start_cat = None
        if getattr(args, "category", None):
            try:
                start_cat = StoreCategory(args.category)
            except Exception:
                pass

        self.window = VitreStoreWindow(
            start_category=start_cat,
            start_app_id=getattr(args, "app", None),
        )
        self.set_main_window(self.window)
        self.window.show()

    def on_new_instance_invoked(self, argv: list, cwd: str) -> None:
        """Brings existing window to front when another instance is launched."""
        if self.window:
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()


def main():
    parser = argparse.ArgumentParser(description=_("Vitre Software Store"))
    parser.add_argument("--app", type=str, help=_("Open details for specified application ID"))
    parser.add_argument("--category", type=str, help=_("Open specified category"))
    parser.add_argument("--cli", action="store_true", help=_("Print featured applications to terminal"))

    # If --cli, run headless scan
    if "--cli" in sys.argv:
        from src.vitre_store.core.models import StoreCatalog
        catalog = StoreCatalog()
        print(f"{'ID':<16} {'Name':<24} {'Category':<16} {'Size':<10} {'Status'}")
        print("-" * 80)
        for app in catalog.get_all_apps()[:30]:
            stat = _("Installed") if app.is_installed else _("Available")
            print(f"{app.id:<16} {app.name[:24]:<24} {app.category.title:<16} {app.size_str:<10} {stat}")
        return 0

    return VitreStoreApp.launch(argv=sys.argv)


if __name__ == "__main__":
    sys.exit(main())
