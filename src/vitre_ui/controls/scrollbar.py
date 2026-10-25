# -*- coding: utf-8 -*-
"""
Vitre UI - VitreScrollBar & Scrollbar Styling Utilities
Provides sleek, frosted glass modern scrollbars for desktop applications (matching
Windows 11 Fluent and macOS acrylic interfaces).

Features:
- Minimalist rounded pill handles without retro square arrow buttons
- Fully theme-reactive with centralized design tokens (theme.scrollbar_thumb, etc.)
- Vertical and horizontal orientation support
- Reusable apply_vitre_scrollbar_style helper for any QScrollArea or widget tree
"""

from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollBar, QWidget, QAbstractScrollArea

from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin


def get_scrollbar_stylesheet(
    is_dark: Optional[bool] = None,
    thickness: int = 8,
    palette: Optional[VitrePalette] = None
) -> str:
    """
    Generates modern frosted acrylic scrollbar QSS for both vertical and horizontal scrollbars.
    Utilizes centralized theme tokens (theme.scrollbar_thumb, etc.) rather than hardcoded colors.
    """
    radius = max(2, thickness // 2)

    if palette is not None:
        pal = palette
    elif is_dark is not None:
        pal = VitreTheme.palette(is_dark=is_dark)
    else:
        pal = VitreTheme.current()

    handle_default = pal.scrollbar_thumb
    handle_hover = pal.scrollbar_thumb_hover
    handle_pressed = pal.scrollbar_thumb_pressed
    track_color = pal.scrollbar_track

    return f"""
    /* Vertical ScrollBar */
    QScrollBar:vertical {{
        border: none;
        background: {track_color};
        width: {thickness}px;
        margin: 2px 1px 2px 0px;
        border-radius: {radius}px;
    }}
    QScrollBar::handle:vertical {{
        background: {handle_default};
        min-height: 26px;
        border-radius: {radius}px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {handle_hover};
    }}
    QScrollBar::handle:vertical:pressed {{
        background: {handle_pressed};
    }}
    QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {{
        border: none;
        background: none;
        height: 0px;
        subcontrol-position: none;
    }}
    QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical {{
        background: none;
        border: none;
        width: 0px;
        height: 0px;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
        border: none;
    }}

    /* Horizontal ScrollBar */
    QScrollBar:horizontal {{
        border: none;
        background: {track_color};
        height: {thickness}px;
        margin: 0px 2px 1px 2px;
        border-radius: {radius}px;
    }}
    QScrollBar::handle:horizontal {{
        background: {handle_default};
        min-width: 26px;
        border-radius: {radius}px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {handle_hover};
    }}
    QScrollBar::handle:horizontal:pressed {{
        background: {handle_pressed};
    }}
    QScrollBar::sub-line:horizontal, QScrollBar::add-line:horizontal {{
        border: none;
        background: none;
        width: 0px;
        subcontrol-position: none;
    }}
    QScrollBar::left-arrow:horizontal, QScrollBar::right-arrow:horizontal {{
        background: none;
        border: none;
        width: 0px;
        height: 0px;
    }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
        border: none;
    }}

    /* Corner area when both scrollbars are active */
    QScrollBar::corner {{
        background: transparent;
        border: none;
    }}
    """


def apply_vitre_scrollbar_style(
    target: QWidget,
    is_dark: Optional[bool] = None,
    thickness: int = 8,
    palette: Optional[VitrePalette] = None
):
    """
    Applies the Vitre frosted scrollbar stylesheet to any QScrollArea, QAbstractScrollArea,
    or QWidget.
    """
    if target is None:
        return

    qss = get_scrollbar_stylesheet(is_dark=is_dark, thickness=thickness, palette=palette)

    # If it's a scroll area, apply directly to the scroll area and its scrollbars
    if isinstance(target, QAbstractScrollArea):
        vbar = target.verticalScrollBar()
        if vbar:
            vbar.setStyleSheet(qss)
        hbar = target.horizontalScrollBar()
        if hbar:
            hbar.setStyleSheet(qss)
    else:
        target.setStyleSheet(target.styleSheet() + "\n" + qss)


class VitreScrollBar(QScrollBar, VitreElementMixin):
    """
    Vitre UI Frosted Glass ScrollBar.
    Drop-in replacement for QScrollBar with theme-aware rounded pill handles.
    Supports unique ID registration and querying via VitreScrollBar.getId("element_id").
    """

    def __init__(
        self,
        orientation: Qt.Orientation = Qt.Vertical,
        parent: Optional[QWidget] = None,
        is_dark: bool = True,
        thickness: int = 8,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(orientation, parent)
        self.init_element(id or kwargs.pop("id", None))
        if not self._id:
            self.setObjectName("vitreScrollBar")
        self._is_dark = is_dark
        self._thickness = thickness

        # Connect to Vitre Theme
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self._is_dark = palette.is_dark
        self.setStyleSheet(get_scrollbar_stylesheet(thickness=self._thickness, palette=palette))

    def apply_theme(self, is_dark: bool):
        self._is_dark = is_dark
        pal = VitreTheme.palette(is_dark=is_dark)
        self.apply_palette(pal)

    def set_theme(self, is_dark: bool):
        self.apply_theme(is_dark)

    def set_thickness(self, thickness: int):
        self._thickness = thickness
        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))


# Aliases
get_vitre_scrollbar_stylesheet = get_scrollbar_stylesheet

__all__ = [
    "VitreScrollBar",
    "apply_vitre_scrollbar_style",
    "get_scrollbar_stylesheet",
    "get_vitre_scrollbar_stylesheet",
]
