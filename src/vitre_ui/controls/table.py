# -*- coding: utf-8 -*-
"""
Vitre UI - VitreTableWidget (Modern Frosted Glass Data Table)
Features:
  - Frosted translucent glassmorphism background matching VitreList & VitreCard
  - High-performance kinetic drag scroll via enable_drag_scroll
  - Built-in Vitre modern scrollbars (VitreScrollBar & apply_vitre_scrollbar_style)
  - Subtle hairline gridlines and borderless header sections
  - Full-row hover highlight across all columns (row-aware delegate)
  - Full theme reactivity via VitreTheme subscription and apply_palette
  - 100% drop-in subclass of QTableWidget with VitreElementMixin
"""

from typing import Optional, List, Sequence, Any
from PySide6.QtWidgets import (
    QTableWidget, QWidget, QHeaderView, QTableWidgetItem,
    QStyledItemDelegate, QStyleOptionViewItem, QStyle,
)
from PySide6.QtCore import Qt, Signal, QRectF, QEvent
from PySide6.QtGui import QColor, QFont, QCursor, QPainter, QPen

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.controls.scrollbar import VitreScrollBar, apply_vitre_scrollbar_style
from src.vitre_ui.controls.scroll import enable_drag_scroll


class _TableRowDelegate(QStyledItemDelegate):
    """
    Row-aware custom item delegate that renders seamless, full-row hover highlights
    across all table columns, matching the active selection pill aesthetic with
    rounded outer corners.
    """
    def __init__(self, table: QTableWidget):
        super().__init__(table)
        self.table = table
        self.hover_color = QColor(56, 189, 248, 30)
        self.sel_hover_overlay = QColor(255, 255, 255, 20)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        # Suppress single-cell mouse-over state from native style
        opt.state &= ~QStyle.State_MouseOver

        hover_row = getattr(self.table, "_hover_row", -1)
        is_hovered = (index.row() == hover_row)
        is_selected = bool(opt.state & QStyle.State_Selected)

        if is_hovered:
            visual_col = self.table.horizontalHeader().visualIndex(index.column())
            is_first = (visual_col == 0)
            is_last = (visual_col == self.table.columnCount() - 1)

            fill_col = self.sel_hover_overlay if is_selected else self.hover_color
            border_pen = Qt.NoPen

            rect = QRectF(opt.rect)
            top = rect.top() + 1
            bottom = rect.bottom() - 1
            height = max(1.0, bottom - top)
            left = rect.left() + (2 if is_first else 0)
            right = rect.right() - (2 if is_last else 0)
            cell_rect = QRectF(left, top, max(1.0, right - left), height)

            painter.save()
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setPen(Qt.NoPen)
            painter.setBrush(fill_col)
            # Tüm sütunlarda basit tam-satır dikdörtgen vurgusu; metin üstüne
            # super().paint() ile yazılır ve hiçbir zaman kapatılmaz.
            painter.drawRect(cell_rect)
            painter.restore()

        super().paint(painter, opt, index)


class VitreTableWidget(QTableWidget, VitreElementMixin):
    """
    Modern theme-reactive frosted glass table view for ArtanOS native apps.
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
        self._hover_row = -1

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

        # Mouse tracking for full-row hover delegate
        self.setMouseTracking(True)
        if self.viewport():
            self.viewport().setMouseTracking(True)
            self.viewport().installEventFilter(self)

        # Row-aware hover delegate (full-row highlight across all columns)
        self.row_delegate = _TableRowDelegate(self)
        self.setItemDelegate(self.row_delegate)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def set_headers(self, headers: Sequence[str]):
        """Sets table columns and header titles."""
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(list(headers))

    def clear_rows(self):
        """Clears all table rows while preserving columns and headers."""
        self.setRowCount(0)

    def eventFilter(self, watched, event):
        """Tracks mouse movement over the viewport to update the hovered row."""
        if watched == self.viewport() and event.type() == QEvent.Type.MouseMove:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            row = self.rowAt(pos.y())
            if row != self._hover_row:
                self._hover_row = row
                self.viewport().update()
        return super().eventFilter(watched, event)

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

        # Delegate hover colours from palette
        if hasattr(palette, "accent"):
            ac = QColor(palette.accent)
            self.row_delegate.hover_color = QColor(ac.red(), ac.green(), ac.blue(), 30)
            self.row_delegate.sel_hover_overlay = QColor(255, 255, 255, 20)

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
                border: none;
                outline: none;
            }}
            QTableWidget::item:hover {{
                background-color: transparent;
                border: none;
                outline: none;
            }}
            QTableWidget::item:selected {{
                background-color: {sel_bg};
                color: #ffffff;
                border: none;
                outline: none;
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
