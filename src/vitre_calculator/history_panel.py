# -*- coding: utf-8 -*-
"""
Vitre Calculator - History Panel Widget
Frosted acrylic panel displaying recent calculation tape, with click-to-recall,
clear history, and responsive theme support.
"""

from typing import List, Dict, Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame
)
from PySide6.QtGui import QCursor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper


class HistoryItemWidget(QFrame):
    """Single interactive card in the history tape."""
    clicked = Signal(dict)

    def __init__(self, item: Dict[str, Any], is_dark: bool = True, parent=None):
        super().__init__(parent)
        self.item = item
        self._is_dark = is_dark
        self.setObjectName("historyItemCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(_("Click to use this result"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(3)

        # Header: Timestamp & Mode
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        
        self.time_lbl = QLabel(item.get("timestamp", ""), self)
        self.time_lbl.setObjectName("historyItemTime")
        top_row.addWidget(self.time_lbl)
        
        top_row.addStretch(1)
        
        mode_str = _("Scientific") if item.get("mode") == "advanced" else _("Standard")
        self.mode_lbl = QLabel(mode_str, self)
        self.mode_lbl.setObjectName("historyItemMode")
        top_row.addWidget(self.mode_lbl)
        layout.addLayout(top_row)

        # Expression
        self.expr_lbl = QLabel(item.get("expression", ""), self)
        self.expr_lbl.setObjectName("historyItemExpr")
        self.expr_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.expr_lbl)

        # Result
        self.res_lbl = QLabel(item.get("result", ""), self)
        self.res_lbl.setObjectName("historyItemResult")
        self.res_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.res_lbl)

        self.apply_theme(self._is_dark)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.item)
            event.accept()
        else:
            super().mousePressEvent(event)

    def apply_theme(self, is_dark: bool):
        self._is_dark = is_dark
        if is_dark:
            self.setStyleSheet("""
                QFrame#historyItemCard {
                    background: rgba(255, 255, 255, 0.04);
                    border: 1px solid rgba(255, 255, 255, 0.07);
                    border-radius: 8px;
                }
                QFrame#historyItemCard:hover {
                    background: rgba(56, 189, 248, 0.12);
                    border-color: rgba(56, 189, 248, 0.35);
                }
                QLabel#historyItemTime {
                    color: #64748b;
                    font-size: 10px;
                    font-weight: 500;
                }
                QLabel#historyItemMode {
                    color: #38bdf8;
                    font-size: 9px;
                    font-weight: 700;
                    letter-spacing: 0.5px;
                }
                QLabel#historyItemExpr {
                    color: #94a3b8;
                    font-size: 12px;
                    font-weight: 500;
                    font-family: 'Segoe UI', 'Inter', monospace;
                }
                QLabel#historyItemResult {
                    color: #f1f5f9;
                    font-size: 16px;
                    font-weight: 700;
                    font-family: 'Segoe UI', 'Inter', sans-serif;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame#historyItemCard {
                    background: rgba(0, 0, 0, 0.03);
                    border: 1px solid rgba(0, 0, 0, 0.06);
                    border-radius: 8px;
                }
                QFrame#historyItemCard:hover {
                    background: rgba(14, 165, 233, 0.10);
                    border-color: rgba(14, 165, 233, 0.30);
                }
                QLabel#historyItemTime {
                    color: #94a3b8;
                    font-size: 10px;
                    font-weight: 500;
                }
                QLabel#historyItemMode {
                    color: #0284c7;
                    font-size: 9px;
                    font-weight: 700;
                    letter-spacing: 0.5px;
                }
                QLabel#historyItemExpr {
                    color: #64748b;
                    font-size: 12px;
                    font-weight: 500;
                    font-family: 'Segoe UI', 'Inter', monospace;
                }
                QLabel#historyItemResult {
                    color: #0f172a;
                    font-size: 16px;
                    font-weight: 700;
                    font-family: 'Segoe UI', 'Inter', sans-serif;
                }
            """)


class CalculatorHistoryPanel(QFrame):
    """
    Collapsible side drawer or panel showing past calculations.
    """
    item_recalled = Signal(dict)
    close_requested = Signal()
    clear_requested = Signal()

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self._is_dark = is_dark
        self.setObjectName("calculatorHistoryPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(260)

        self._init_ui()
        self.set_theme(self._is_dark)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Header Row
        header_row = QHBoxLayout()
        header_row.setContentsMargins(4, 0, 4, 0)

        title_lbl = QLabel(_("History"), self)
        title_lbl.setObjectName("historyTitleLabel")
        header_row.addWidget(title_lbl)

        header_row.addStretch(1)

        # Clear history button
        self.clear_btn = QPushButton(self)
        self.clear_btn.setObjectName("historyClearBtn")
        self.clear_btn.setFixedSize(26, 26)
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setToolTip(_("Clear History"))
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        header_row.addWidget(self.clear_btn)

        # Close panel button
        self.close_btn = QPushButton(self)
        self.close_btn.setObjectName("historyCloseBtn")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setToolTip(_("Close"))
        self.close_btn.clicked.connect(self.close_requested.emit)
        header_row.addWidget(self.close_btn)

        layout.addLayout(header_row)

        # Scroll area for history list
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("historyScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setFrameShape(QFrame.NoFrame)

        self.list_container = QWidget(self.scroll_area)
        self.list_container.setObjectName("historyListContainer")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(2, 4, 2, 4)
        self.list_layout.setSpacing(6)
        self.list_layout.setAlignment(Qt.AlignTop)

        # Empty state widget
        self.empty_widget = QWidget(self.list_container)
        empty_layout = QVBoxLayout(self.empty_widget)
        empty_layout.setContentsMargins(16, 40, 16, 40)
        empty_layout.setAlignment(Qt.AlignCenter)

        empty_lbl = QLabel(_("No calculation history yet"), self.empty_widget)
        empty_lbl.setObjectName("historyEmptyLabel")
        empty_lbl.setAlignment(Qt.AlignCenter)
        empty_lbl.setWordWrap(True)
        empty_layout.addWidget(empty_lbl)

        self.list_layout.addWidget(self.empty_widget)
        self.scroll_area.setWidget(self.list_container)
        layout.addWidget(self.scroll_area, 1)

        self._update_icons()

    def _update_icons(self):
        stroke = "#94a3b8" if self._is_dark else "#64748b"
        self.clear_btn.setIcon(SvgIconHelper.icon("trash", stroke, 14))
        self.close_btn.setIcon(SvgIconHelper.icon("window_close", stroke, 14))

    def update_history(self, items: List[Dict[str, Any]]):
        """Rebuilds the history card list."""
        # Clear existing cards except empty_widget
        for i in reversed(range(self.list_layout.count())):
            w = self.list_layout.itemAt(i).widget()
            if w and w != self.empty_widget:
                w.deleteLater()

        if not items:
            self.empty_widget.setVisible(True)
            self.clear_btn.setEnabled(False)
            return

        self.empty_widget.setVisible(False)
        self.clear_btn.setEnabled(True)

        for item in items:
            card = HistoryItemWidget(item, is_dark=self._is_dark, parent=self.list_container)
            card.clicked.connect(self.item_recalled.emit)
            self.list_layout.addWidget(card)

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self._update_icons()

        # Update existing cards
        for i in range(self.list_layout.count()):
            w = self.list_layout.itemAt(i).widget()
            if isinstance(w, HistoryItemWidget):
                w.apply_theme(is_dark)

        if is_dark:
            self.setStyleSheet("""
                QFrame#calculatorHistoryPanel {
                    background: rgba(12, 18, 32, 0.92);
                    border-left: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 0px 10px 10px 0px;
                }
                QLabel#historyTitleLabel {
                    color: #f1f5f9;
                    font-size: 14px;
                    font-weight: 700;
                }
                QPushButton#historyClearBtn, QPushButton#historyCloseBtn {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                }
                QPushButton#historyClearBtn:hover, QPushButton#historyCloseBtn:hover {
                    background: rgba(255, 255, 255, 0.08);
                    border-color: rgba(255, 255, 255, 0.12);
                }
                QScrollArea#historyScrollArea, QWidget#historyListContainer {
                    background: transparent;
                }
                QLabel#historyEmptyLabel {
                    color: #64748b;
                    font-size: 13px;
                    font-weight: 500;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame#calculatorHistoryPanel {
                    background: rgba(248, 250, 252, 0.94);
                    border-left: 1px solid rgba(0, 0, 0, 0.08);
                    border-radius: 0px 10px 10px 0px;
                }
                QLabel#historyTitleLabel {
                    color: #0f172a;
                    font-size: 14px;
                    font-weight: 700;
                }
                QPushButton#historyClearBtn, QPushButton#historyCloseBtn {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                }
                QPushButton#historyClearBtn:hover, QPushButton#historyCloseBtn:hover {
                    background: rgba(0, 0, 0, 0.05);
                    border-color: rgba(0, 0, 0, 0.10);
                }
                QScrollArea#historyScrollArea, QWidget#historyListContainer {
                    background: transparent;
                }
                QLabel#historyEmptyLabel {
                    color: #94a3b8;
                    font-size: 13px;
                    font-weight: 500;
                }
            """)
