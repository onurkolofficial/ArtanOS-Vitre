"""
Artan Linux / Vitre Desktop - QVitre Widget Toolkit
Universal frosted glass UI component library for Artan Linux native applications.

Usage:
    from src.vitre_shell.qvitre import (
        QVitreWindow, QVitrePanel, QVitreMenu, QVitrePopup,
        QVitreAlert, QVitreNotification, QVitreDropDown,
        QVitreSelectBox, QVitreSlider, QVitreDialog,
        QVitreButton, QVitreInput, QVitreSearchInput,
        QVitreCheckbox, QVitreSwitch, QVitreRadioButton,
        QVitreCard, QVitreBadge,
        WidgetAnimator, SvgIconHelper
    )
"""

from .base import QVitreWindow
from .panel import QVitrePanel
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

__all__ = [
    # Windows & Surfaces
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
    # Utilities
    "WidgetAnimator",
    "SvgIconHelper",
    "HAS_SVG",
    "enable_drag_scroll",
    "enable_window_drag_scroll",
    "DragScrollFilter",
]
