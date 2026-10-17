# -*- coding: utf-8 -*-
"""
Vitre Calculator - Core Constants
Shared enumerations, layout geometry metrics, and numeric calculation limits.
"""


class CalcMode:
    """Supported calculator operation modes."""
    NORMAL = "normal"
    ADVANCED = "advanced"


class AngleMode:
    """Trigonometric angle measurement units."""
    DEG = "DEG"
    RAD = "RAD"


# Numeric input constraints
MAX_INPUT_LENGTH: int = 32

# Standard layout geometry constants (px)
NORMAL_WIDTH: int = 370
ADVANCED_WIDTH: int = 680
BASE_HEIGHT: int = 560
MIN_WIDTH: int = 320
MIN_HEIGHT: int = 480
HISTORY_PANEL_WIDTH: int = 260
