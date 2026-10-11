# -*- coding: utf-8 -*-
"""
Vitre System Manager (vitre-sysman) - Package Exports
"""

from .window import SysmanContentWidget, VitreSysmanWindow, create_sysman_widget
from .collector import SystemMetricsCollector

__version__ = "1.0.0.202610"

__all__ = [

    "SysmanContentWidget",
    "VitreSysmanWindow",
    "create_sysman_widget",
    "SystemMetricsCollector",
]
