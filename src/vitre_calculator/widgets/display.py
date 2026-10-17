# -*- coding: utf-8 -*-
"""
Vitre Calculator - Acrylic Display Widget
Features:
- Primary display with dynamic font autoscaling (prevents overflow on long numbers)
- Secondary expression history tape line
- Status badges: Mode (Standart / Bilimsel), Angle (DEG / RAD), Memory active (M)
- Fast clipboard copy with feedback toast pill
- Built on Vitre UI components: QVitreCard, QVitreBadge, QVitreButton
"""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QApplication
)
from PySide6.QtGui import QFont, QColor

from src.vitre_shell.i18n import _
from src.vitre_ui import QVitreCard, QVitreBadge, QVitreButton, SvgIconHelper
from ..core.calc_engine import AngleMode, CalcMode


class CalculatorDisplayWidget(QVitreCard):
    """
    Frosted acrylic display showing expression history, current input / result,
    and status badges (DEG/RAD, Memory, Mode, Copy) using Vitre UI components.
    """
    angle_mode_clicked = Signal()

    def __init__(self, is_dark: bool = True, parent=None):
        super().__init__(parent=parent, hoverable=False, radius=12.0)
        self._is_dark = is_dark
        self.setObjectName("calculatorDisplayWidget")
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

        # Mode Badge Pill (QVitreBadge)
        self.mode_badge = QVitreBadge(_("Standard"), variant="secondary", parent=self)
        self.mode_badge.setObjectName("displayModeBadge")
        self.top_row.addWidget(self.mode_badge)

        # Angle Mode Pill (DEG / RAD) - clickable QVitreBadge
        self.angle_btn = QVitreBadge("DEG", variant="primary", clickable=True, parent=self)
        self.angle_btn.setObjectName("displayAngleBtn")
        self.angle_btn.setToolTip(_("Toggle Angle Mode (DEG / RAD)"))
        self.angle_btn.clicked.connect(self.angle_mode_clicked.emit)
        self.top_row.addWidget(self.angle_btn)

        # Memory Indicator Badge (M) - QVitreBadge
        self.memory_badge = QVitreBadge("M", variant="warning", parent=self)
        self.memory_badge.setObjectName("displayMemoryBadge")
        self.memory_badge.setVisible(False)
        self.top_row.addWidget(self.memory_badge)

        self.top_row.addStretch(1)

        # Toast Feedback Badge ("Kopyalandı!" / "Copied!")
        self.toast_lbl = QVitreBadge(_("Copied!"), variant="success", parent=self)
        self.toast_lbl.setObjectName("displayToastLabel")
        self.toast_lbl.setVisible(False)
        self.top_row.addWidget(self.toast_lbl)

        # Copy to Clipboard Button (QVitreButton)
        self.copy_btn = QVitreButton(self, variant="ghost", size="icon")
        self.copy_btn.setObjectName("displayCopyBtn")
        self.copy_btn.setFixedSize(26, 26)
        self.copy_btn.set_icon_name("copy", 14)
        self.copy_btn.setToolTip(_("Copy result (Ctrl+C)"))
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
            self.mode_badge.set_variant("primary")
            self.angle_btn.setVisible(True)
        else:
            self.mode_badge.setText(_("Standard"))
            self.mode_badge.set_variant("secondary")
            self.angle_btn.setVisible(False)

    def set_angle_mode(self, angle_mode: str):
        self.angle_btn.setText(angle_mode.upper())
        self.angle_btn.set_variant("primary" if angle_mode == AngleMode.DEG else "secondary")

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
        self.copy_btn.set_icon_name("copy", 14)

        if is_dark:
            self.setStyleSheet("""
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
