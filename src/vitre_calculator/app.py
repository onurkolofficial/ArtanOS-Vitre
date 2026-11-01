# -*- coding: utf-8 -*-
"""
Vitre Calculator - Application Lifecycle Implementation (VitreCalculatorApp)
Standardized native Artan OS calculator application powered by VitreApplication.
"""

import sys
import argparse
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreApplication
from src.vitre_calculator.window import VitreCalculatorWindow
from .core.calc_engine import CalcMode, AngleMode


class VitreCalculatorApp(VitreApplication):
    """
    Native Vitre Calculator Application Lifecycle Controller.
    Features:
    - Multi-instance calculator support (single_instance=False)
    - State persistence (Standard vs Scientific mode, Angle unit DEG/RAD, and History panel state)
    - Automated window geometry management
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(
            app_id="vitre-calculator",
            app_title=_("Calculator"),
            icon="calculator",
            version="1.0.0.202611",
            single_instance=False,
            default_settings={
                "mode": CalcMode.NORMAL,
                "angle_mode": AngleMode.DEG,
                "history_open": False
            },
            parent=parent
        )

    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Adds custom --mode and --c calculation CLI parameters."""
        parser = super()._create_arg_parser()
        parser.add_argument(
            "--mode",
            choices=["normal", "advanced"],
            default=None,
            help=_("Initial calculation mode (normal, advanced)")
        )
        parser.add_argument(
            "-c", "--calc", "--calculate", "--c",
            dest="cli_calc",
            nargs="*",
            metavar="EXPR",
            help=_("Calculate expression directly in terminal and exit (e.g. --c '(2x10)/4')")
        )
        return parser

    def run(self, argv: Optional[List[str]] = None) -> int:
        """Evaluates CLI calculation directly if requested, or runs full GUI application."""
        args = self.parse_arguments(argv)

        # Check if direct CLI calculation was requested
        if args and args.cli_calc is not None:
            raw_expr = " ".join(args.cli_calc).strip()
            # If user passed expression via positional args or joined string
            if not raw_expr and args.files:
                raw_expr = " ".join(args.files).strip()
            if not raw_expr:
                print(_("Error: No expression provided to calculate."), file=sys.stderr)
                return 1
            try:
                from .core.calc_engine import evaluate_expression
                result = evaluate_expression(raw_expr)
                print(result)
                return 0
            except ZeroDivisionError:
                print(_("Error: Cannot divide by zero"), file=sys.stderr)
                return 1
            except Exception as e:
                print(f"{_('Error')}: {e}", file=sys.stderr)
                return 1

        return super().run(argv)

    def create_main_window(self) -> QWidget:
        """Instantiates the standalone frameless VitreCalculatorWindow."""
        return VitreCalculatorWindow()

    def on_start(self) -> None:
        """Configures initial calculation mode from CLI args or persistent settings."""
        if not isinstance(self.main_window, VitreCalculatorWindow):
            return

        target_mode = None
        # 1. Highest precedence: CLI argument (--mode)
        if self._parsed_args and getattr(self._parsed_args, "mode", None):
            target_mode = self._parsed_args.mode
        # 2. Settings fallback
        if not target_mode:
            target_mode = self.settings.get("mode", CalcMode.NORMAL)

        if target_mode in ("normal", "advanced"):
            self.main_window.content_widget.set_mode(target_mode)

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """Brings existing calculator window to front and updates mode if requested."""
        super().on_new_instance(args, cwd)
        if not isinstance(self.main_window, VitreCalculatorWindow):
            return

        # Check if new instance specified --mode
        for i, arg in enumerate(args):
            if arg == "--mode" and i + 1 < len(args):
                new_mode = args[i + 1].lower()
                if new_mode in ("normal", "advanced"):
                    self.main_window.content_widget.set_mode(new_mode)
            elif arg.startswith("--mode="):
                new_mode = arg.split("=", 1)[1].lower()
                if new_mode in ("normal", "advanced"):
                    self.main_window.content_widget.set_mode(new_mode)

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """Persists calculation mode, angle units, and drawer open/closed state."""
        if isinstance(self.main_window, VitreCalculatorWindow) and hasattr(self.main_window, "content_widget"):
            cw = self.main_window.content_widget
            mode = getattr(cw.engine, "calc_mode", CalcMode.NORMAL)
            angle = getattr(cw.engine, "angle_mode", AngleMode.DEG)
            hist = getattr(cw, "_history_open", False)

            state_dict["mode"] = mode
            state_dict["angle_mode"] = angle
            state_dict["history_open"] = hist

            # Also update AppSettings for quick default lookup
            self.settings.set("mode", mode, auto_save=False)
            self.settings.set("angle_mode", angle, auto_save=False)
            self.settings.set("history_open", hist, auto_save=True)

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """Restores previous calculation mode and history panel state."""
        if isinstance(self.main_window, VitreCalculatorWindow) and hasattr(self.main_window, "content_widget"):
            cw = self.main_window.content_widget
            saved_mode = state_dict.get("mode")
            if saved_mode in ("normal", "advanced"):
                cw.set_mode(saved_mode)

            saved_angle = state_dict.get("angle_mode")
            if saved_angle in (AngleMode.DEG, AngleMode.RAD):
                cw.engine.angle_mode = saved_angle
                cw.display.set_angle_mode(saved_angle)

            if state_dict.get("history_open") and not cw._history_open:
                cw.toggle_history()
