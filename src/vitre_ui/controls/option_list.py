# -*- coding: utf-8 -*-
"""
Vitre UI - VitreOptionList (src/vitre_ui/controls/option_list.py)
Theme-reactive frosted glass single-selection list control with kinetic scroll
and VitreScrollBar integration. Replaces raw QListWidget across Vitre apps.
"""

from typing import Any, List, Optional, Sequence, Tuple, Union
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.controls.scroll import enable_drag_scroll
from src.vitre_ui.controls.scrollbar import apply_vitre_scrollbar_style


class VitreOptionList(QListWidget, VitreElementMixin):
    """
    Modern frosted-glass single-selection option list.
    Supports unique ID registration and querying via VitreOptionList.getId("element_id").
    """
    current_changed = Signal(int, object)  # (row_index, user_data)

    def __init__(
        self,
        options: Optional[Sequence[Union[str, Tuple[str, Any]]]] = None,
        parent: Optional[QWidget] = None,
        radius: float = 8.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        if not self._id:
            self.setObjectName("vitreOptionList")
        self._radius = float(radius)

        apply_vitre_scrollbar_style(self)
        enable_drag_scroll(self)
        self.currentRowChanged.connect(self._on_row_changed)

        if options:
            self.set_options(options)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def clear_options(self):
        """Removes all options from the list."""
        self.clear()
        return self

    def add_option(self, label: str, data: Any = None, icon: Optional[str] = None) -> QListWidgetItem:
        """Appends an option item with optional user data and SVG icon."""
        item = QListWidgetItem(str(label))
        item.setData(Qt.UserRole, data if data is not None else label)
        if icon:
            pal = getattr(self, "_palette", VitreTheme.current())
            item.setIcon(SvgIconHelper.icon(icon, pal.accent, 16))
        self.addItem(item)
        return item

    def set_options(self, options: Sequence[Union[str, Tuple[str, Any]]]):
        """Replaces all options from a sequence of strings or (label, data) tuples."""
        self.blockSignals(True)
        self.clear()
        for opt in options:
            if isinstance(opt, (tuple, list)) and len(opt) >= 2:
                self.add_option(str(opt[0]), opt[1])
            else:
                self.add_option(str(opt), opt)
        self.blockSignals(False)
        return self

    def set_current_index(self, row: int, emit_signal: bool = False):
        """Selects the item at `row`."""
        if not emit_signal:
            self.blockSignals(True)
        self.setCurrentRow(row)
        if not emit_signal:
            self.blockSignals(False)
        return self

    def current_index(self) -> int:
        return self.currentRow()

    def current_data(self) -> Any:
        item = self.currentItem()
        return item.data(Qt.UserRole) if item is not None else None

    def current_text(self) -> str:
        item = self.currentItem()
        return item.text() if item is not None else ""

    def _on_row_changed(self, row: int):
        item = self.item(row) if row >= 0 else None
        data = item.data(Qt.UserRole) if item is not None else None
        self.current_changed.emit(row, data)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        is_dark = palette.is_dark
        bg = "rgba(9, 13, 22, 0.45)" if is_dark else "rgba(241, 245, 249, 0.75)"
        border = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.10)"
        hover_bg = "rgba(255, 255, 255, 0.06)" if is_dark else "rgba(0, 0, 0, 0.05)"
        sel_bg = Colors.rgba(palette.accent, 0.22)
        sel_border = Colors.rgba(palette.accent, 0.55)
        text_col = palette.text_primary
        sel_text = "#ffffff" if is_dark else palette.text_primary

        self.setStyleSheet(f"""
            QListWidget {{
                background: {bg};
                border: 1px solid {border};
                border-radius: {int(self._radius)}px;
                padding: 4px;
                color: {text_col};
                font-size: 13px;
                outline: none;
            }}
            QListWidget::item {{
                padding: 7px 10px;
                border-radius: 6px;
                margin-bottom: 2px;
                border: 1px solid transparent;
            }}
            QListWidget::item:hover {{
                background: {hover_bg};
            }}
            QListWidget::item:selected {{
                background: {sel_bg};
                border: 1px solid {sel_border};
                color: {sel_text};
                font-weight: 600;
            }}
        """)
        apply_vitre_scrollbar_style(self, palette=palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreOptionList"]
