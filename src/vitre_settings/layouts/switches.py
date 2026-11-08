# -*- coding: utf-8 -*-
"""
Vitre Settings - Native Switch & Segmented Button Controls
Powered by Vitre UI VitreSwitch and VitreSegmentedControl.
"""

from typing import List, Tuple, Optional
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, Signal

from src.vitre_ui import (
    VitreSwitch, VitreSegmentedControl, VitreTheme, VitrePalette
)
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text


class ToggleSwitch(VitreSwitch):
    """
    Modern animated toggle switch with smooth sliding thumb and theme feedback.
    Subclasses VitreSwitch with drop-in compatibility for Vitre Settings.
    """
    def __init__(
        self,
        checked: bool = False,
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs
    ):
        super().__init__(text="", checked=checked, parent=parent, theme=theme, id=id, **kwargs)

    def setChecked(self, checked: bool, animate: bool = True):
        super().setChecked(bool(checked))

    def update_theme(self, theme=None):
        if theme is not None and hasattr(theme, "palette"):
            self.apply_palette(theme.palette)
        else:
            self.apply_palette(VitreTheme.current())


class SegmentedButtonGroup(VitreSegmentedControl):
    """
    Segmented multi-option button group powered by VitreSegmentedControl.
    """
    selection_changed = Signal(str)

    def __init__(
        self,
        options: List[Tuple[str, str]],
        default_value: str = "",
        parent: Optional[QWidget] = None,
        theme=None,
        id: Optional[str] = None,
        **kwargs
    ):
        # Format segments as [(key, label), ...]
        formatted_segments = [(opt_id, format_btn_text(label)) for opt_id, label in options]
        def_key = default_value or (options[0][0] if options else "")

        super().__init__(
            parent=parent,
            segments=formatted_segments,
            default_key=def_key,
            theme=theme,
            radius=8.0,
            height=34,
            id=id,
            **kwargs
        )
        self.theme = theme

        # Bridge current_changed to selection_changed for Settings API compatibility
        self.current_changed.connect(self.selection_changed.emit)

    def set_selected(self, opt_id: str):
        self.set_current(opt_id)

    def get_selected(self) -> str:
        return self.current()

    def set_option_label(self, opt_id: str, label: str):
        """Updates the text and tooltip of a given option segment."""
        clean_text = format_btn_text(label)
        self.set_segment_text(opt_id, clean_text)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.apply_palette(VitreTheme.current())


__all__ = [
    "ToggleSwitch",
    "SegmentedButtonGroup",
]
