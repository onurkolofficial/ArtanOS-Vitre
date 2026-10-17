# -*- coding: utf-8 -*-
"""Vitre Calculator - Core Logic & Math Engine Package."""

from .constants import (
    CalcMode, AngleMode, MAX_INPUT_LENGTH, NORMAL_WIDTH, ADVANCED_WIDTH,
    BASE_HEIGHT, MIN_WIDTH, MIN_HEIGHT, HISTORY_PANEL_WIDTH
)
from .calc_engine import CalcEngine, evaluate_expression

__all__ = [
    "CalcEngine",
    "CalcMode",
    "AngleMode",
    "evaluate_expression",
    "MAX_INPUT_LENGTH",
    "NORMAL_WIDTH",
    "ADVANCED_WIDTH",
    "BASE_HEIGHT",
    "MIN_WIDTH",
    "MIN_HEIGHT",
    "HISTORY_PANEL_WIDTH",
]
