# -*- coding: utf-8 -*-
"""
Vitre Installer - Application Lifecycle Controller (VitreInstallerApp)
Subclasses VitreApplication with support for --install-session and --simulate CLI flags.
"""

import argparse
import sys
from typing import Optional

from src.vitre_ui import VitreApplication
from src.vitre_installer.window import VitreInstallerWindow


class VitreInstallerApp(VitreApplication):
    """Standardized VitreApplication controller for the ArtanOS System Installer."""

    def __init__(self, simulate: bool = False):
        super().__init__(
            app_id="vitre-installer",
            app_title="Install ArtanOS",
            version="1.0.0.202612",
            single_instance=True,
        )
        self.simulate = simulate
        self.main_window: Optional[VitreInstallerWindow] = None

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--install-session",
            action="store_true",
            help="Launch directly in standalone installation mode (artan.mode=install)",
        )
        parser.add_argument(
            "--direct",
            action="store_true",
            help="Bypass live desktop confirmation dialog and open installer window directly",
        )
        parser.add_argument(
            "--simulate",
            action="store_true",
            help="Run installation engine in safe high-fidelity simulation mode",
        )
        return parser

    def create_main_window(self) -> VitreInstallerWindow:
        sim = self.simulate or (not sys.platform.startswith("linux"))
        if self._parsed_args and getattr(self._parsed_args, "simulate", False):
            sim = True
        self.main_window = VitreInstallerWindow(simulate=sim)
        return self.main_window


__all__ = ["VitreInstallerApp"]
