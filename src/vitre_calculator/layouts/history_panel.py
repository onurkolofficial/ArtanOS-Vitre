# -*- coding: utf-8 -*-
"""
Vitre Calculator - History Panel Widget
Frosted acrylic panel displaying recent calculation tape, with click-to-recall,
clear history, and responsive theme support built on Vitre UI components.
"""

from typing import List, Dict, Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QScrollArea, QSizePolicy
)
from PySide6.QtGui import QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreCard, VitreButton, VitreBadge, VitreList, SvgIconHelper, enable_drag_scroll,
    theme, VitreTheme, VitreLayout, VitreText
)


class HistoryItemWidget(VitreCard):
    """Single interactive frosted card in the history tape."""
    item_recalled = Signal(dict)

    def __init__(self, item: Dict[str, Any], is_dark: bool = True, parent=None):
        super().__init__(parent=parent, hoverable=True, radius=8.0)
        self.item = item
        self._is_dark = is_dark
        self.setObjectName("historyItemCard")
        self.setToolTip(_("Click to use this result"))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(76)

        layout = VitreLayout.vertical(self, spacing=2, margins=(12, 8, 12, 8))

        # Header: Timestamp & Mode
        top_row = VitreLayout.horizontal(margins=(0, 0, 0, 0))

        self.time_lbl = VitreText(item.get("timestamp", ""), parent=self, variant="muted", size="small", weight="medium")
        self.time_lbl.setObjectName("historyItemTime")
        top_row.addWidget(self.time_lbl)

        top_row.addStretch(1)

        mode_str = _("Scientific") if item.get("mode") == "advanced" else _("Standard")
        mode_var = "primary" if item.get("mode") == "advanced" else "secondary"
        self.mode_badge = VitreBadge(mode_str, variant=mode_var, parent=self)
        self.mode_badge.setFixedHeight(18)
        font = self.mode_badge.font()
        font.setPointSize(9)
        self.mode_badge.setFont(font)
        top_row.addWidget(self.mode_badge)
        layout.addLayout(top_row)

        # Expression
        self.expr_lbl = VitreText(item.get("expression", ""), parent=self, variant="secondary", size="code", weight="medium")
        self.expr_lbl.setObjectName("historyItemExpr")
        self.expr_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.expr_lbl)

        # Result
        self.res_lbl = VitreText(item.get("result", ""), parent=self, variant="primary", size="subtitle", weight="bold")
        self.res_lbl.setObjectName("historyItemResult")
        self.res_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.res_lbl)

        self.clicked.connect(lambda: self.item_recalled.emit(self.item))
        self.apply_theme(self._is_dark)

    def apply_theme(self, is_dark: bool):
        self._is_dark = is_dark
        pal = VitreTheme.palette(is_dark=is_dark)
        self.setStyleSheet(f"""
            #historyItemTime {{
                color: {pal.text_muted};
                font-size: 10px;
                font-weight: 500;
            }}
            #historyItemExpr {{
                color: {pal.text_secondary};
                font-size: 12px;
                font-weight: 500;
                font-family: 'Segoe UI', 'Inter', monospace;
            }}
            #historyItemResult {{
                color: {pal.text_primary};
                font-size: 16px;
                font-weight: 700;
                font-family: 'Segoe UI', 'Inter', sans-serif;
            }}
        """)


class CalculatorHistoryPanel(VitreCard):
    """
    Collapsible side drawer or panel showing past calculations built on VitreCard.
    """
    item_recalled = Signal(dict)
    close_requested = Signal()
    clear_requested = Signal()

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent=parent, hoverable=False, radius=10.0)
        self._is_dark = is_dark
        self.setObjectName("calculatorHistoryPanel")
        self.setFixedWidth(260)

        self._init_ui()
        self.set_theme(self._is_dark)

    def _init_ui(self):
        layout = VitreLayout.vertical(self, spacing=8, margins=(10, 10, 10, 10))

        # Header Row
        header_row = VitreLayout.horizontal(margins=(4, 0, 4, 0))

        title_lbl = VitreText(_("History"), parent=self, size="subtitle", weight="bold")
        title_lbl.setObjectName("historyTitleLabel")
        header_row.addWidget(title_lbl)

        header_row.addStretch(1)

        # Clear history button (VitreButton)
        self.clear_btn = VitreButton(self, variant="ghost", size="icon")
        self.clear_btn.setObjectName("historyClearBtn")
        self.clear_btn.setFixedSize(26, 26)
        self.clear_btn.setToolTip(_("Clear History"))
        self.clear_btn.set_icon_name("trash", 14)
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        header_row.addWidget(self.clear_btn)

        # Close panel button (VitreButton)
        self.close_btn = VitreButton(self, variant="ghost", size="icon")
        self.close_btn.setObjectName("historyCloseBtn")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setToolTip(_("Close"))
        self.close_btn.set_icon_name("window_close", 14)
        self.close_btn.clicked.connect(self.close_requested.emit)
        header_row.addWidget(self.close_btn)

        layout.addLayout(header_row)

        # Universal VitreList with custom HistoryItemWidget builder
        self.list_view = VitreList(
            parent=self,
            item_builder=self._build_history_card,
            empty_text=_("No calculation history yet"),
            empty_icon="history",
            spacing=6,
            margins=(2, 4, 2, 4)
        )
        self.list_view.item_clicked.connect(lambda item, idx: self.item_recalled.emit(item))
        layout.addWidget(self.list_view, 1)

    def _build_history_card(self, item: Dict[str, Any], index: int, parent: QWidget) -> QWidget:
        """Custom item view builder (Android Adapter style)."""
        card = HistoryItemWidget(item, is_dark=self._is_dark, parent=parent)
        return card

    # Compatibility properties for tests and external callers
    @property
    def empty_widget(self):
        return self.list_view.empty_widget

    @property
    def empty_lbl(self):
        return self.list_view._empty_text_lbl

    @property
    def empty_icon(self):
        return self.list_view._empty_icon_lbl

    @property
    def list_layout(self):
        return self.list_view._list_layout

    def update_history(self, items: List[Dict[str, Any]]):
        """Rebuilds the history card list via VitreList."""
        self.list_view.set_items(items)
        self.clear_btn.setEnabled(bool(items))

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self.clear_btn.set_icon_name("trash", 14)
        self.close_btn.set_icon_name("window_close", 14)

        self.list_view.set_theme(is_dark)

        pal = VitreTheme.palette(is_dark=is_dark)
        self.setStyleSheet(f"""
            #historyTitleLabel {{
                color: {pal.text_primary};
                font-size: 14px;
                font-weight: 700;
            }}
        """)
