# -*- coding: utf-8 -*-
"""
Vitre UI - VitreLogView (src/vitre_ui/controls/log_view.py)
Theme-reactive frosted-glass monospace terminal/command log viewer.
Replaces raw QPlainTextEdit across installers, package managers, and build tools.
"""

from typing import Optional
from PySide6.QtWidgets import QPlainTextEdit, QWidget

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.controls.scrollbar import apply_vitre_scrollbar_style


class VitreLogView(QPlainTextEdit, VitreElementMixin):
    """
    Read-only frosted monospace terminal output viewer with auto-scroll.
    Supports unique ID registration and querying via VitreLogView.getId("element_id").
    """

    def __init__(
        self,
        placeholder: str = "",
        max_lines: int = 2000,
        radius: float = 10.0,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self._radius = float(radius)

        self.setReadOnly(True)
        self.setMaximumBlockCount(max(100, int(max_lines)))
        if placeholder:
            self.setPlaceholderText(placeholder)

        apply_vitre_scrollbar_style(self)
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def append_line(self, line: str, auto_scroll: bool = True):
        """Appends a log line and scrolls to the bottom."""
        self.appendPlainText(str(line))
        if auto_scroll:
            sb = self.verticalScrollBar()
            if sb:
                sb.setValue(sb.maximum())
        return self

    def clear_log(self):
        """Clears all log output."""
        self.clear()
        return self

    def text(self) -> str:
        return self.toPlainText()

    def set_text(self, content: str):
        self.setPlainText(str(content))
        return self

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        is_dark = palette.is_dark
        bg = "rgba(7, 10, 18, 0.78)" if is_dark else "rgba(241, 245, 249, 0.90)"
        border = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.12)"
        fg = "#94a3b8" if is_dark else "#334155"

        self.setStyleSheet(f"""
            QPlainTextEdit {{
                background: {bg};
                border: 1px solid {border};
                border-radius: {int(self._radius)}px;
                padding: 8px 10px;
                color: {fg};
                font-family: 'Cascadia Code', 'JetBrains Mono', 'Consolas', monospace;
                font-size: 11px;
            }}
        """)
        apply_vitre_scrollbar_style(self, palette=palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreLogView"]
