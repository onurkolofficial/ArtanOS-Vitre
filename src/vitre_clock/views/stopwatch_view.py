# -*- coding: utf-8 -*-
"""
Vitre Clock - Precision Stopwatch Screen (StopwatchViewWidget)
Hosts the circular animated gauge, millisecond stopwatch readout,
start/pause/lap actions, and lap splits table powered by VitreTableWidget.
"""

from typing import Optional, List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidgetItem
)
from PySide6.QtGui import QColor

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreButton, VitreTableWidget, VitreTheme, VitrePalette
from src.vitre_clock.controllers.stopwatch_controller import StopwatchController
from src.vitre_clock.data.models.lap_record import LapRecord
from src.vitre_clock.layouts.stopwatch_ring import StopwatchRingWidget


class StopwatchViewWidget(QWidget):
    """Main Stopwatch tab view."""

    def __init__(self, controller: StopwatchController, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.setObjectName("stopwatchViewWidget")

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        # Connect controller signals
        self.controller.tick.connect(self.ring_widget.set_time)
        self.controller.state_changed.connect(self._on_state_changed)
        self.controller.laps_changed.connect(self._update_laps_table)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        if hasattr(self, "lbl_laps") and self.lbl_laps:
            self.lbl_laps.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {palette.text_primary}; background: transparent;")
        if hasattr(self, "ring_widget") and self.ring_widget:
            self.ring_widget.apply_palette(palette)
        if hasattr(self, "table_laps") and self.table_laps:
            self.table_laps.apply_palette(palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(12)
        root_layout.setAlignment(Qt.AlignTop)

        # 1. Center Dial Gauge
        dial_box = QHBoxLayout()
        dial_box.addStretch(1)
        self.ring_widget = StopwatchRingWidget(theme=self.theme, parent=self)
        dial_box.addWidget(self.ring_widget)
        dial_box.addStretch(1)
        root_layout.addLayout(dial_box)

        # 2. Control Buttons Row: [Reset]  [Start/Pause]  [Lap]
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.addStretch(1)

        # Reset button
        self.btn_reset = VitreButton(_("Reset"), parent=self, variant="secondary", size="md")
        self.btn_reset.setFixedWidth(86)
        self.btn_reset.setEnabled(False)
        self.btn_reset.clicked.connect(self._on_reset_clicked)
        btn_row.addWidget(self.btn_reset)

        # Start / Pause toggle button
        self.btn_start = VitreButton(_("Start"), parent=self, variant="primary", size="md")
        self.btn_start.setFixedWidth(110)
        self.btn_start.clicked.connect(self.controller.toggle)
        btn_row.addWidget(self.btn_start)

        # Lap button
        self.btn_lap = VitreButton(_("Lap"), parent=self, variant="secondary", size="md")
        self.btn_lap.setFixedWidth(86)
        self.btn_lap.setEnabled(False)
        self.btn_lap.clicked.connect(self.controller.record_lap)
        btn_row.addWidget(self.btn_lap)

        btn_row.addStretch(1)
        root_layout.addLayout(btn_row)

        # 3. Laps Header
        laps_hdr = QHBoxLayout()
        laps_hdr.setContentsMargins(4, 6, 4, 0)
        self.lbl_laps = QLabel(_("Laps"), self)
        laps_hdr.addWidget(self.lbl_laps)
        laps_hdr.addStretch(1)

        self.btn_clear_laps = VitreButton(_("Clear Laps"), parent=self, variant="ghost", size="sm")
        self.btn_clear_laps.clicked.connect(self.controller.clear_laps)
        self.btn_clear_laps.hide()
        laps_hdr.addWidget(self.btn_clear_laps)
        root_layout.addLayout(laps_hdr)

        # 4. Laps Table (VitreTableWidget)
        self.table_laps = VitreTableWidget(
            headers=[_("Lap"), _("Lap Time"), _("Split Time")],
            parent=self
        )
        self.table_laps.setEditTriggers(VitreTableWidget.EditTrigger.NoEditTriggers)
        self.table_laps.setSelectionMode(VitreTableWidget.SelectionMode.NoSelection)
        root_layout.addWidget(self.table_laps, 1)

    def _on_state_changed(self, running: bool):
        if running:
            self.btn_start.setText(_("Pause"))
            self.btn_start.variant = "accent"
            self.btn_lap.setEnabled(True)
            self.btn_reset.setEnabled(True)
        else:
            self.btn_start.setText(_("Start"))
            self.btn_start.variant = "primary"
            self.btn_lap.setEnabled(False)
            has_time = self.controller.accumulated_ms > 0
            self.btn_reset.setEnabled(has_time)

    def _on_reset_clicked(self):
        self.controller.reset()
        self.btn_reset.setEnabled(False)
        self.btn_lap.setEnabled(False)
        self.btn_start.setText(_("Start"))
        self.btn_start.variant = "primary"

    def _update_laps_table(self, laps: List[LapRecord]):
        self.table_laps.setRowCount(len(laps))
        if not laps:
            self.btn_clear_laps.hide()
            return
        self.btn_clear_laps.show()

        fastest_ms = min(l.lap_ms for l in laps) if len(laps) >= 2 else -1
        slowest_ms = max(l.lap_ms for l in laps) if len(laps) >= 2 else -1

        for row, lap in enumerate(laps):
            item_num = QTableWidgetItem(f"{_('Lap')} {lap.lap_num}")
            item_num.setTextAlignment(Qt.AlignCenter)

            item_lap = QTableWidgetItem(LapRecord.format_ms(lap.lap_ms))
            item_lap.setTextAlignment(Qt.AlignCenter)

            if lap.lap_ms == fastest_ms and fastest_ms != slowest_ms:
                item_lap.setForeground(QColor("#34d399"))  # Emerald
            elif lap.lap_ms == slowest_ms and fastest_ms != slowest_ms:
                item_lap.setForeground(QColor("#f87171"))  # Red

            item_split = QTableWidgetItem(LapRecord.format_ms(lap.total_ms))
            item_split.setTextAlignment(Qt.AlignCenter)

            self.table_laps.setItem(row, 0, item_num)
            self.table_laps.setItem(row, 1, item_lap)
            self.table_laps.setItem(row, 2, item_split)

    def retranslate_ui(self):
        self._on_state_changed(self.controller.is_running)
        self.btn_reset.setText(_("Reset"))
        self.btn_lap.setText(_("Lap"))
        self.lbl_laps.setText(_("Laps"))
        self.btn_clear_laps.setText(_("Clear Laps"))
        self.table_laps.set_headers([_("Lap"), _("Lap Time"), _("Split Time")])
        self._update_laps_table(self.controller.laps)


__all__ = ["StopwatchViewWidget"]
