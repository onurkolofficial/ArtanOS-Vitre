# -*- coding: utf-8 -*-
"""
Vitre Calculator (vitre-calculator)
Modern Frosted Acrylic Calculator for Artan Linux (Vitre DE).
Supports Normal (Standard) and Scientific (Advanced) calculation modes.
Modular Clean Architecture: views, widgets, controllers, core, data.
"""

from .app import VitreCalculatorApp
from .window import VitreCalculatorWindow, CalculatorContentWidget, create_calculator_widget
from .views import (
    CalculatorMainView, StandardCalculatorView, ScientificCalculatorView
)
from .controllers import CalculatorController
from .core import (
    CalcEngine, CalcMode, AngleMode, evaluate_expression,
    NORMAL_WIDTH, ADVANCED_WIDTH, BASE_HEIGHT
)
from .data import HistoryItem, HistoryStorage
from .layouts import (
    CalculatorDisplayWidget, CalculatorKeypad, CalculatorHistoryPanel
)

__version__ = "1.1.0.202610"
__app_name__ = "vitre-calculator"

__all__ = [
    # Application & Windows
    "VitreCalculatorApp",
    "VitreCalculatorWindow",
    "CalculatorContentWidget",
    "create_calculator_widget",
    # Views & Controllers
    "CalculatorMainView",
    "StandardCalculatorView",
    "ScientificCalculatorView",
    "CalculatorController",
    # Core Engine & Constants
    "CalcEngine",
    "CalcMode",
    "AngleMode",
    "evaluate_expression",
    "NORMAL_WIDTH",
    "ADVANCED_WIDTH",
    "BASE_HEIGHT",
    # Data Layer
    "HistoryItem",
    "HistoryStorage",
    # Widgets
    "CalculatorDisplayWidget",
    "CalculatorKeypad",
    "CalculatorHistoryPanel",
    # Metadata
    "__version__",
    "__app_name__",
]
