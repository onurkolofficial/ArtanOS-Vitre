# -*- coding: utf-8 -*-
"""
Vitre UI - VitreTableWidget (Modern Frosted Glass Data Table)
Features:
  - Frosted translucent glassmorphism background matching VitreList & VitreCard
  - High-performance kinetic drag scroll via enable_drag_scroll
  - Built-in Vitre modern scrollbars (VitreScrollBar & apply_vitre_scrollbar_style)
  - Subtle hairline gridlines and borderless header sections
  - Full theme reactivity via VitreTheme subscription and apply_palette
  - 100% drop-in subclass of QTableWidget with VitreElementMixin
"""

from typing import Optional, List, Sequence, Any
from PySide6.QtWidgets import QTableWidget, QWidget, QHeaderView, QTableWidgetItem
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QCursor

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.controls.scrollbar import VitreScrollBar, apply_vitre_scrollbar_style
from src.vitre_ui.controls.scroll import enable_drag_scroll


class VitreTableWidget(QTableWidget, VitreElementMixin):
    """
    Modern theme-reactive frosted glass table view for Artan Linux native apps.
    Supports unique ID registration and querying via VitreTableWidget.getId("element_id").
    """

    def __init__(
        self,
        rows: int = 0,
        columns: int = 0,
        headers: Optional[Sequence[str]] = None,
        parent: Optional[QWidget] = None,
        theme=None,
        radius: float = 8.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(rows, columns if not headers else len(headers), parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._radius = float(radius)

        if headers:
            self.setHorizontalHeaderLabels(list(headers))

        self.setShowGrid(True)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

        # Scrollbars and kinetic drag scrolling
        apply_vitre_scrollbar_style(self)
        enable_drag_scroll(self)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_headers(self, headers: Sequence[str]):
        """Sets table columns and header titles."""
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(list(headers))

    def clear_rows(self):
        """Clears all table rows while preserving columns and headers."""
        self.setRowCount(0)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        accent = palette.accent
        bg = palette.bg_card
        border = palette.border
        text_color = palette.text_primary
        text_muted = palette.text_muted
        header_bg = palette.bg_surface_hover
        hover_bg = palette.bg_surface_hover
        sel_bg = Colors.rgba(accent, 0.25)
        grid_col = palette.border_muted

        self.setStyleSheet(f"""
            QTableWidget {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {int(self._radius)}px;
                color: {text_color};
                gridline-color: {grid_col};
                font-size: 12px;
                outline: none;
            }}
            QTableWidget::item {{
                padding: 6px 10px;
                border-bottom: 1px solid {grid_col};
            }}
            QTableWidget::item:hover {{
                background-color: {hover_bg};
            }}
            QTableWidget::item:selected {{
                background-color: {sel_bg};
                color: #ffffff;
            }}
            QHeaderView::section {{
                background-color: {header_bg};
                color: {text_muted};
                font-size: 11px;
                font-weight: 700;
                padding: 6px 8px;
                border: none;
                border-bottom: 1px solid {border};
            }}
        """)
        apply_vitre_scrollbar_style(self, palette=palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreTableWidget"]
