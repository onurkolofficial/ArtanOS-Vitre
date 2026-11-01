# -*- coding: utf-8 -*-
"""
Vitre Settings - Cards, Rows, Badges and Navigation Tiles
Modern acrylic frosted glass components powered by Vitre UI.
"""

from typing import Optional, Union, List
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QHBoxLayout, QVBoxLayout, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor, QFont

from src.vitre_ui import (
    VitreCard, VitreSettingCard, VitreSettingRow, VitreNavCard, VitreBadge,
    VitreTheme, VitrePalette, Colors
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text


class SettingCard(VitreSettingCard):
    """
    Frosted acrylic card container for grouping related settings.
    Inherits VitreSettingCard with full theme reactivity and antialiased rendering.
    """
    def __init__(self, parent=None, theme=None, title: str = "", description: str = ""):
        super().__init__(title=title, description=description, parent=parent, radius=12.0)
        self.theme = theme

    @property
    def _layout(self):
        return self._content_layout

    @property
    def widget_count(self) -> int:
        return self._content_layout.count()

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.apply_palette(VitreTheme.current())


class SettingRow(VitreSettingRow):
    """
    Interactive row with title, description, leading icon, and an action control on the right.
    Inherits VitreSettingRow with full theme reactivity.
    """
    def __init__(
        self,
        title: str,
        description: str = "",
        control: Optional[QWidget] = None,
        parent: Optional[QWidget] = None,
        theme=None,
        widget: Optional[QWidget] = None,
        icon: str = "",
        clickable: bool = False,
    ):
        act = control if control is not None else widget
        super().__init__(
            title=title,
            description=description,
            icon=icon,
            control=act,
            clickable=clickable,
            parent=parent
        )
        self.theme = theme
        self.raw_title = title
        self.raw_desc = description

    @property
    def title_lbl(self) -> QLabel:
        return self.lbl_title

    @property
    def desc_lbl(self) -> QLabel:
        return self.lbl_desc

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.apply_palette(VitreTheme.current())


class NavCard(VitreNavCard):
    """
    Home page navigation tile with modern elevated acrylic card styling.
    Inherits VitreNavCard and emits clicked(tab_id) on selection.
    """
    def __init__(
        self,
        tab_id: str,
        icon_name_or_str: str,
        title: str,
        description: str,
        parent=None,
        theme=None
    ):
        super().__init__(
            target_id=tab_id,
            icon=icon_name_or_str,
            title=title,
            description=description,
            parent=parent,
            radius=10.0
        )
        self.theme = theme
        self.icon_name = icon_name_or_str
        self.title_text = title
        self.desc_text = description

    @property
    def icon_lbl(self) -> QLabel:
        return self.lbl_icon

    @property
    def title_lbl(self) -> QLabel:
        return self.lbl_title

    @property
    def desc_lbl(self) -> QLabel:
        return self.lbl_desc

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.apply_palette(VitreTheme.current())


class StatusBadge(VitreBadge):
    """
    Color-coded status badge pill powered by VitreBadge.
    Variants: 'success', 'warning', 'danger', 'info', 'primary', 'secondary'.
    """
    def __init__(self, text: str, variant: str = "success", parent=None, theme=None):
        v = variant.lower() if variant else "success"
        super().__init__(text=text, variant=v, parent=parent)
        self.theme = theme

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.apply_palette(VitreTheme.current())


__all__ = [
    "SettingCard",
    "SettingRow",
    "NavCard",
    "StatusBadge",
]
