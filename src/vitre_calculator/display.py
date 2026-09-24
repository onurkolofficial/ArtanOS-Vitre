# -*- coding: utf-8 -*-
"""
Vitre Calculator - Acrylic Display Widget
Features:
- Primary display with dynamic font autoscaling (prevents overflow on long numbers)
- Secondary expression history tape line
- Status badges: Mode (Standart / Bilimsel), Angle (DEG / RAD), Memory active (M)
- Fast clipboard copy with feedback toast pill
- Frosted acrylic styling with theme awareness
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QApplication
)
from PySide6.QtGui import QFont, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from .calc_engine import AngleMode, CalcMode


class CalculatorDisplayWidget(QFrame):
    """
    Frosted acrylic display showing expression history, current input / result,
    and status badges (DEG/RAD, Memory, Mode, Copy).
    """
    angle_mode_clicked = Signal()

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent)
        self._is_dark = is_dark
        self.setObjectName("calculatorDisplayWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedHeight(125)

        self._init_ui()
        self.set_theme(self._is_dark)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 12)
        layout.setSpacing(4)

        # ---------------------------------------------------------------------
        # Top Badge Row (Mode, Angle, Memory, Copy)
        # ---------------------------------------------------------------------
        self.top_row = QHBoxLayout()
        self.top_row.setSpacing(6)

        # Mode Badge Pill
        self.mode_badge = QLabel(_("Standard"), self)
        self.mode_badge.setObjectName("displayModeBadge")
        self.top_row.addWidget(self.mode_badge)

        # Angle Mode Pill (DEG / RAD) - clickable
        self.angle_btn = QPushButton("DEG", self)
        self.angle_btn.setObjectName("displayAngleBtn")
        self.angle_btn.setCursor(Qt.PointingHandCursor)
        self.angle_btn.setToolTip(_("Toggle Angle Mode (DEG / RAD)"))
        self.angle_btn.clicked.connect(self.angle_mode_clicked.emit)
        self.top_row.addWidget(self.angle_btn)

        # Memory Indicator Badge (M)
        self.memory_badge = QLabel("M", self)
        self.memory_badge.setObjectName("displayMemoryBadge")
        self.memory_badge.setVisible(False)
        self.top_row.addWidget(self.memory_badge)

        self.top_row.addStretch(1)

        # Toast Feedback Label ("Kopyalandı!" / "Copied!")
        self.toast_lbl = QLabel("", self)
        self.toast_lbl.setObjectName("displayToastLabel")
        self.toast_lbl.setVisible(False)
        self.top_row.addWidget(self.toast_lbl)

        # Copy to Clipboard Button
        self.copy_btn = QPushButton(self)
        self.copy_btn.setObjectName("displayCopyBtn")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.setFixedSize(26, 26)
        self.copy_btn.setToolTip(_("Copy result (Ctrl+C)"))
        self._update_copy_icon()
        self.copy_btn.clicked.connect(self.copy_to_clipboard)
        self.top_row.addWidget(self.copy_btn)

        layout.addLayout(self.top_row)

        # ---------------------------------------------------------------------
        # Secondary Expression History Tape
        # ---------------------------------------------------------------------
        self.expression_lbl = QLabel("", self)
        self.expression_lbl.setObjectName("displayExpressionLabel")
        self.expression_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.expression_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.expression_lbl)

        # ---------------------------------------------------------------------
        # Primary Current Input / Result
        # ---------------------------------------------------------------------
        self.result_lbl = QLabel("0", self)
        self.result_lbl.setObjectName("displayResultLabel")
        self.result_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.result_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.result_lbl)

        # Toast auto-hide timer
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(1800)
        self._toast_timer.timeout.connect(lambda: self.toast_lbl.setVisible(False))

    def _update_copy_icon(self):
        stroke = "#94a3b8" if self._is_dark else "#64748b"
        self.copy_btn.setIcon(SvgIconHelper.icon("copy", stroke, 14))

    # -------------------------------------------------------------------------
    # Public State Update Methods
    # -------------------------------------------------------------------------
    def update_display(self, main_text: str, expr_text: str):
        self.result_lbl.setText(main_text)
        self.expression_lbl.setText(expr_text)
        self._adjust_font_size(main_text)

    def set_mode(self, mode: str):
        if mode == CalcMode.ADVANCED:
            self.mode_badge.setText(_("Scientific"))
            self.angle_btn.setVisible(True)
        else:
            self.mode_badge.setText(_("Standard"))
            self.angle_btn.setVisible(False)

    def set_angle_mode(self, angle_mode: str):
        self.angle_btn.setText(angle_mode)

    def set_memory_state(self, has_memory: bool, value: float = 0.0):
        self.memory_badge.setVisible(has_memory)
        if has_memory:
            self.memory_badge.setToolTip(f"{_('Memory')}: {value}")

    def copy_to_clipboard(self):
        text = self.result_lbl.text()
        if text:
            clipboard = QApplication.clipboard()
            clipboard.setText(text)
            self.toast_lbl.setText(_("Copied!"))
            self.toast_lbl.setVisible(True)
            self._toast_timer.start()

    def _adjust_font_size(self, text: str):
        """Autoscale font size dynamically so numbers never overflow."""
        length = len(text)
        if length > 22:
            size = 18
        elif length > 16:
            size = 22
        elif length > 12:
            size = 28
        elif length > 9:
            size = 32
        else:
            size = 38

        font = self.result_lbl.font()
        font.setPointSize(size)
        self.result_lbl.setFont(font)

    # -------------------------------------------------------------------------
    # Theme Styling
    # -------------------------------------------------------------------------
    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        self._update_copy_icon()

        if is_dark:
            self.setStyleSheet("""
                QFrame#calculatorDisplayWidget {
                    background: rgba(10, 16, 28, 0.75);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 12px;
                }
                QLabel#displayModeBadge {
                    color: #38bdf8;
                    font-size: 11px;
                    font-weight: 700;
                    letter-spacing: 0.5px;
                    background: rgba(56, 189, 248, 0.12);
                    border: 1px solid rgba(56, 189, 248, 0.25);
                    border-radius: 6px;
                    padding: 2px 7px;
                }
                QPushButton#displayAngleBtn {
                    color: #cbd5e1;
                    font-size: 10px;
                    font-weight: 700;
                    background: rgba(255, 255, 255, 0.07);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 6px;
                    padding: 2px 7px;
                }
                QPushButton#displayAngleBtn:hover {
                    background: rgba(56, 189, 248, 0.18);
                    border-color: rgba(56, 189, 248, 0.40);
                    color: #38bdf8;
                }
                QLabel#displayMemoryBadge {
                    color: #fbbf24;
                    font-size: 11px;
                    font-weight: 800;
                    background: rgba(251, 191, 36, 0.15);
                    border: 1px solid rgba(251, 191, 36, 0.30);
                    border-radius: 6px;
                    padding: 2px 6px;
                }
                QLabel#displayToastLabel {
                    color: #4ade80;
                    font-size: 11px;
                    font-weight: 600;
                    background: rgba(34, 197, 94, 0.15);
                    border: 1px solid rgba(34, 197, 94, 0.3);
                    border-radius: 6px;
                    padding: 2px 8px;
                }
                QPushButton#displayCopyBtn {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                }
                QPushButton#displayCopyBtn:hover {
                    background: rgba(255, 255, 255, 0.10);
                    border-color: rgba(255, 255, 255, 0.15);
                }
                QPushButton#displayCopyBtn:pressed {
                    background: rgba(255, 255, 255, 0.16);
                }
                QLabel#displayExpressionLabel {
                    color: #94a3b8;
                    font-size: 13px;
                    font-weight: 500;
                    font-family: 'Segoe UI', 'Inter', monospace;
                }
                QLabel#displayResultLabel {
                    color: #f8fafc;
                    font-weight: 700;
                    font-family: 'Segoe UI', 'Inter', sans-serif;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame#calculatorDisplayWidget {
                    background: rgba(255, 255, 255, 0.85);
                    border: 1px solid rgba(0, 0, 0, 0.08);
                    border-radius: 12px;
                }
                QLabel#displayModeBadge {
                    color: #0284c7;
                    font-size: 11px;
                    font-weight: 700;
                    letter-spacing: 0.5px;
                    background: rgba(14, 165, 233, 0.12);
                    border: 1px solid rgba(14, 165, 233, 0.25);
                    border-radius: 6px;
                    padding: 2px 7px;
                }
                QPushButton#displayAngleBtn {
                    color: #475569;
                    font-size: 10px;
                    font-weight: 700;
                    background: rgba(0, 0, 0, 0.05);
                    border: 1px solid rgba(0, 0, 0, 0.10);
                    border-radius: 6px;
                    padding: 2px 7px;
                }
                QPushButton#displayAngleBtn:hover {
                    background: rgba(14, 165, 233, 0.16);
                    border-color: rgba(14, 165, 233, 0.35);
                    color: #0284c7;
                }
                QLabel#displayMemoryBadge {
                    color: #d97706;
                    font-size: 11px;
                    font-weight: 800;
                    background: rgba(245, 158, 11, 0.15);
                    border: 1px solid rgba(245, 158, 11, 0.30);
                    border-radius: 6px;
                    padding: 2px 6px;
                }
                QLabel#displayToastLabel {
                    color: #16a34a;
                    font-size: 11px;
                    font-weight: 600;
                    background: rgba(22, 163, 74, 0.15);
                    border: 1px solid rgba(22, 163, 74, 0.3);
                    border-radius: 6px;
                    padding: 2px 8px;
                }
                QPushButton#displayCopyBtn {
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 6px;
                }
                QPushButton#displayCopyBtn:hover {
                    background: rgba(0, 0, 0, 0.06);
                    border-color: rgba(0, 0, 0, 0.10);
                }
                QPushButton#displayCopyBtn:pressed {
                    background: rgba(0, 0, 0, 0.12);
                }
                QLabel#displayExpressionLabel {
                    color: #64748b;
                    font-size: 13px;
                    font-weight: 500;
                    font-family: 'Segoe UI', 'Inter', monospace;
                }
                QLabel#displayResultLabel {
                    color: #0f172a;
                    font-weight: 700;
                    font-family: 'Segoe UI', 'Inter', sans-serif;
                }
            """)
