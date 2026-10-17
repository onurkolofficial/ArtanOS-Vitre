"""
Artan Linux / Vitre Desktop - QVitre Widget Toolkit
Universal frosted glass UI component library for Artan Linux native applications.

Usage:
    from src.vitre_ui import (
        QVitreWindow, QVitrePanel, QVitreMenu, QVitrePopup,
        QVitreAlert, QVitreNotification, QVitreDropDown,
        QVitreSelectBox, QVitreSlider, QVitreDialog,
        QVitreButton, QVitreInput, QVitreSearchInput,
        QVitreCheckbox, QVitreSwitch, QVitreRadioButton,
        QVitreCard, QVitreBadge,
        WidgetAnimator, SvgIconHelper
    )
"""

from .theme import (
    ThemeMode, Colors, VitrePalette, VitreTheme, DARK_PALETTE, LIGHT_PALETTE, theme
)
from .colors import Colors
from .text import QVitreText, VitreText
from .app_settings import AppSettings
from .application import (
    VitreApplication, VitreApp, LifecycleState, SingleInstanceGuard, WindowStateManager
)
from .base import QVitreWindow
from .window import VitreWindow
from .headerbar import VitreHeaderBar
from .window_controls import VitreWindowControls
from .tabbar import VitreTabBar, VitreTabWidget, VitreTabItem
from .panel import QVitrePanel, VitrePanel
from .popup import QVitrePopup
from .menu import QVitreMenu
from .alert import QVitreAlert
from .notification import QVitreNotification
from .dropdown import QVitreDropDown
from .selectbox import QVitreSelectBox, VitreSelectBox
from .slider import QVitreSlider, VitreSlider
from .dialog import (
    QVitreDialog, QVitreFileDialog, QVitreColorDialog, QVitreFontDialog, QVitreDialogTitleBar
)
from .animation import WidgetAnimator
from .svgicons import SvgIconHelper, HAS_SVG
from .scroll import enable_drag_scroll, enable_window_drag_scroll, DragScrollFilter

# Interactive Controls & Material Surfaces
from .button import QVitreButton, VitreButton
from .input import QVitreInput, QVitreSearchInput, VitreInput, VitreSearchInput
from .checkbox import QVitreCheckbox, VitreCheckbox
from .switch import QVitreSwitch, VitreSwitch, VitreToggle
from .card import QVitreCard, VitreCard
from .badge import QVitreBadge, VitreBadge
from .radio import QVitreRadioButton, VitreRadioButton
from .segmented import QVitreSegmentedControl, VitreSegmentedControl
from .list import QVitreList, VitreList, QVitreListItem, VitreListItem
from .scrollbar import (
    QVitreScrollBar, VitreScrollBar, apply_vitre_scrollbar_style, get_scrollbar_stylesheet
)
from .responsive import (
    Breakpoint, VitreBreakpoint, VitreResponsiveMixin, VitreAdaptiveContainer
)

__all__ = [
    # Theme & Design Tokens
    "ThemeMode",
    "Colors",
    "VitrePalette",
    "VitreTheme",
    "DARK_PALETTE",
    "LIGHT_PALETTE",
    "theme",
    # Application Architecture & Lifecycle
    "VitreApplication",
    "VitreApp",
    "LifecycleState",
    "AppSettings",
    "SingleInstanceGuard",
    "WindowStateManager",
    # Windows & Surfaces
    "VitreWindow",
    "VitreHeaderBar",
    "VitreWindowControls",
    "VitreTabBar",
    "VitreTabWidget",
    "VitreTabItem",
    "QVitreWindow",
    "QVitrePanel",
    "QVitrePopup",
    "QVitreMenu",
    "QVitreAlert",
    "QVitreNotification",
    "QVitreDropDown",
    "QVitreDialog",
    "QVitreFileDialog",
    "QVitreColorDialog",
    "QVitreFontDialog",
    "QVitreDialogTitleBar",
    "QVitreCard",
    "VitreCard",
    # Controls
    "QVitreButton",
    "VitreButton",
    "QVitreInput",
    "VitreInput",
    "QVitreSearchInput",
    "VitreSearchInput",
    "QVitreCheckbox",
    "VitreCheckbox",
    "QVitreSwitch",
    "VitreSwitch",
    "VitreToggle",
    "QVitreRadioButton",
    "VitreRadioButton",
    "QVitreSelectBox",
    "VitreSelectBox",
    "QVitreSlider",
    "VitreSlider",
    "QVitreBadge",
    "VitreBadge",
    "QVitreText",
    "VitreText",
    "QVitreSegmentedControl",
    "VitreSegmentedControl",
    "QVitreList",
    "VitreList",
    "QVitreListItem",
    "VitreListItem",
    # Responsive Architecture
    "Breakpoint",
    "VitreBreakpoint",
    "VitreResponsiveMixin",
    "VitreAdaptiveContainer",
    # Utilities
    "WidgetAnimator",
    "SvgIconHelper",
    "HAS_SVG",
    "enable_drag_scroll",
    "enable_window_drag_scroll",
    "DragScrollFilter",
    "QVitreScrollBar",
    "VitreScrollBar",
    "apply_vitre_scrollbar_style",
    "get_scrollbar_stylesheet",
]
