# -*- coding: utf-8 -*-
"""
Vitre Clock - Countdown Timer Screen (TimerViewWidget)
Hosts the circular countdown visualizer, VitreBanner expiration alert,
quick preset pills, and custom VitreSpinBox duration selectors.
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreButton, VitreSpinBox, VitreBanner, VitreTheme, VitrePalette
)
from src.vitre_clock.core.constants import TIMER_PRESETS
from src.vitre_clock.controllers.timer_controller import TimerController
from src.vitre_clock.layouts.timer_ring import TimerRingWidget


class TimerViewWidget(QWidget):
    """Main Countdown Timer tab view."""

    def __init__(self, controller: TimerController, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.setObjectName("timerViewWidget")

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        # Connect controller signals
        self.controller.tick.connect(self._on_tick)
        self.controller.finished.connect(self._on_finished)
        self.controller.state_changed.connect(self._on_state_changed)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        if hasattr(self, "lbl_presets") and self.lbl_presets:
            self.lbl_presets.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {palette.text_primary}; background: transparent;")
        if hasattr(self, "lbl_custom") and self.lbl_custom:
            self.lbl_custom.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {palette.text_primary}; margin-top: 6px; background: transparent;")
        for lbl in (getattr(self, "lbl_h", None), getattr(self, "lbl_m", None), getattr(self, "lbl_s", None)):
            if lbl:
                lbl.setStyleSheet(f"font-size: 10px; color: {palette.text_muted}; background: transparent;")
        if hasattr(self, "ring_widget") and self.ring_widget:
            self.ring_widget.apply_palette(palette)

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
        self.ring_widget = TimerRingWidget(theme=self.theme, parent=self)
        dial_box.addWidget(self.ring_widget)
        dial_box.addStretch(1)
        root_layout.addLayout(dial_box)

        # 2. Expiration Banner (VitreBanner)
        self.finish_banner = VitreBanner(
            title=_("Timer Finished"),
            message=_("Your timer has expired!"),
            variant="success",
            icon="⏳",
            closable=False,
            parent=self
        )
        self.btn_dismiss_fin = self.finish_banner.add_action_button(
            _("Dismiss"),
            callback=self.controller.dismiss_finished,
            variant="primary"
        )
        self.finish_banner.hide()
        root_layout.addWidget(self.finish_banner)

        # 3. Control Buttons Row: [Reset]  [Start/Pause]
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        btn_row.addStretch(1)

        # Reset button
        self.btn_reset = VitreButton(_("Reset"), parent=self, variant="secondary", size="md")
        self.btn_reset.setFixedWidth(90)
        self.btn_reset.setEnabled(False)
        self.btn_reset.clicked.connect(self.controller.reset)
        btn_row.addWidget(self.btn_reset)

        # Primary Start / Pause button
        self.btn_start = VitreButton(_("Start"), parent=self, variant="primary", size="md")
        self.btn_start.setFixedWidth(120)
        self.btn_start.clicked.connect(self.controller.toggle)
        btn_row.addWidget(self.btn_start)

        btn_row.addStretch(1)
        root_layout.addLayout(btn_row)

        # 4. Setup Section: Quick Presets & Custom Picker Container
        self.setup_container = QWidget(self)
        setup_layout = QVBoxLayout(self.setup_container)
        setup_layout.setContentsMargins(0, 4, 0, 0)
        setup_layout.setSpacing(8)

        # Quick Presets Header
        self.lbl_presets = QLabel(_("Quick Presets"), self.setup_container)
        setup_layout.addWidget(self.lbl_presets)

        # Preset Pills Row 1 & 2
        pills_row1 = QHBoxLayout()
        pills_row1.setSpacing(6)
        for label, secs in TIMER_PRESETS[:4]:
            b = VitreButton(label, parent=self.setup_container, variant="secondary", size="sm")
            b.clicked.connect(lambda _, s=secs: self.controller.set_duration(s))
            pills_row1.addWidget(b)
        setup_layout.addLayout(pills_row1)

        pills_row2 = QHBoxLayout()
        pills_row2.setSpacing(6)
        for label, secs in TIMER_PRESETS[4:]:
            b = VitreButton(label, parent=self.setup_container, variant="secondary", size="sm")
            b.clicked.connect(lambda _, s=secs: self.controller.set_duration(s))
            pills_row2.addWidget(b)
        setup_layout.addLayout(pills_row2)

        # Custom Time Picker
        self.lbl_custom = QLabel(_("Custom Time"), self.setup_container)
        setup_layout.addWidget(self.lbl_custom)

        custom_row = QHBoxLayout()
        custom_row.setSpacing(8)
        custom_row.addStretch(1)

        # Hours VitreSpinBox
        v_h = QVBoxLayout()
        v_h.setSpacing(2)
        self.lbl_h = QLabel(_("Hours"), self.setup_container)
        self.lbl_h.setStyleSheet("font-size: 10px; color: #94a3b8;")
        v_h.addWidget(self.lbl_h, 0, Qt.AlignCenter)
        self.spin_hrs = VitreSpinBox(
            parent=self.setup_container,
            min_val=0,
            max_val=23,
            value=self.controller.total_seconds // 3600,
            leading_zeros=2,
            show_buttons=False
        )
        self.spin_hrs.setAlignment(Qt.AlignCenter)
        self.spin_hrs.setFixedWidth(56)
        self.spin_hrs.valueChanged.connect(self._on_custom_spin_changed)
        v_h.addWidget(self.spin_hrs)
        custom_row.addLayout(v_h)

        # Minutes VitreSpinBox
        v_m = QVBoxLayout()
        v_m.setSpacing(2)
        self.lbl_m = QLabel(_("Minutes"), self.setup_container)
        self.lbl_m.setStyleSheet("font-size: 10px; color: #94a3b8;")
        v_m.addWidget(self.lbl_m, 0, Qt.AlignCenter)
        self.spin_mins = VitreSpinBox(
            parent=self.setup_container,
            min_val=0,
            max_val=59,
            value=(self.controller.total_seconds % 3600) // 60,
            leading_zeros=2,
            show_buttons=False
        )
        self.spin_mins.setAlignment(Qt.AlignCenter)
        self.spin_mins.setFixedWidth(56)
        self.spin_mins.valueChanged.connect(self._on_custom_spin_changed)
        v_m.addWidget(self.spin_mins)
        custom_row.addLayout(v_m)

        # Seconds VitreSpinBox
        v_s = QVBoxLayout()
        v_s.setSpacing(2)
        self.lbl_s = QLabel(_("Seconds"), self.setup_container)
        self.lbl_s.setStyleSheet("font-size: 10px; color: #94a3b8;")
        v_s.addWidget(self.lbl_s, 0, Qt.AlignCenter)
        self.spin_secs = VitreSpinBox(
            parent=self.setup_container,
            min_val=0,
            max_val=59,
            value=self.controller.total_seconds % 60,
            leading_zeros=2,
            show_buttons=False
        )
        self.spin_secs.setAlignment(Qt.AlignCenter)
        self.spin_secs.setFixedWidth(56)
        self.spin_secs.valueChanged.connect(self._on_custom_spin_changed)
        v_s.addWidget(self.spin_secs)
        custom_row.addLayout(v_s)

        custom_row.addStretch(1)
        setup_layout.addLayout(custom_row)

        root_layout.addWidget(self.setup_container)
        root_layout.addStretch(1)

        self._on_tick(
            self.controller.remaining_seconds,
            self.controller.total_seconds,
            self.controller.is_running,
            self.controller.is_finished
        )

    def _on_tick(self, remaining: int, total: int, running: bool, finished: bool):
        self.ring_widget.set_state(remaining=remaining, total=total, running=running, finished=finished)

        # Update spinboxes when not running
        if not running and not finished:
            self.spin_hrs.blockSignals(True)
            self.spin_mins.blockSignals(True)
            self.spin_secs.blockSignals(True)
            self.spin_hrs.setValue(total // 3600)
            self.spin_mins.setValue((total % 3600) // 60)
            self.spin_secs.setValue(total % 60)
            self.spin_hrs.blockSignals(False)
            self.spin_mins.blockSignals(False)
            self.spin_secs.blockSignals(False)

        if not finished:
            self.finish_banner.hide()

    def _on_finished(self):
        self.finish_banner.show()
        self.btn_start.setText(_("Reset"))
        self.setup_container.show()

    def _on_state_changed(self, running: bool):
        if running:
            self.btn_start.setText(_("Pause"))
            self.btn_start.variant = "accent"
            self.btn_reset.setEnabled(True)
            self.setup_container.hide()
            self.finish_banner.hide()
        else:
            self.btn_start.setText(_("Start"))
            self.btn_start.variant = "primary"
            has_progress = self.controller.remaining_seconds < self.controller.total_seconds
            self.btn_reset.setEnabled(has_progress)
            self.setup_container.show()

    def _on_custom_spin_changed(self):
        h = self.spin_hrs.value()
        m = self.spin_mins.value()
        s = self.spin_secs.value()
        total = (h * 3600) + (m * 60) + s
        if total > 0 and not self.controller.is_running:
            self.controller.set_duration(total)

    def retranslate_ui(self):
        self._on_state_changed(self.controller.is_running)
        self.btn_reset.setText(_("Reset"))
        self.lbl_presets.setText(_("Quick Presets"))
        self.lbl_custom.setText(_("Custom Time"))
        self.lbl_h.setText(_("Hours"))
        self.lbl_m.setText(_("Minutes"))
        self.lbl_s.setText(_("Seconds"))
        self.finish_banner.set_title(_("Timer Finished"))
        self.finish_banner.set_message(_("Your timer has expired!"))
        self.btn_dismiss_fin.setText(_("Dismiss"))


__all__ = ["TimerViewWidget"]
