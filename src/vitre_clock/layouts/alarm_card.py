# -*- coding: utf-8 -*-
"""
Vitre Clock - Alarm Card Item Widget (AlarmCard)
Interactive frosted glass card displaying scheduled alarm time, label, recurrence summary,
modern VitreSwitch toggle, and VitreButton actions.
"""

from typing import Optional

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel

from src.vitre_shell.core.i18n import _
from src.vitre_ui import VitreCard, VitreSwitch, VitreButton, VitreTheme, VitrePalette
from src.vitre_clock.data.models.alarm_item import AlarmItem


class AlarmCard(VitreCard):
    """Card representing an alarm item in the schedule list."""

    toggled = Signal(object, bool)      # (alarm: AlarmItem, enabled: bool)
    edit_requested = Signal(object)     # (alarm: AlarmItem)
    delete_requested = Signal(object)   # (alarm: AlarmItem)

    def __init__(self, alarm: AlarmItem, theme=None, parent: Optional[QWidget] = None):
        self.alarm = alarm
        super().__init__(parent=parent, hoverable=True, radius=12.0, theme=theme)
        self.setObjectName("alarmCard")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)

        # 1. Left Information (Time + Label + Repeat)
        left_box = QVBoxLayout()
        left_box.setSpacing(2)

        time_row = QHBoxLayout()
        time_row.setSpacing(8)

        self.lbl_time = QLabel(alarm.time_str, self)
        time_row.addWidget(self.lbl_time)

        self.lbl_label = QLabel(alarm.label, self)
        time_row.addWidget(self.lbl_label)
        time_row.addStretch(1)
        left_box.addLayout(time_row)

        self.lbl_repeat = QLabel(alarm.repeat_summary(), self)
        left_box.addWidget(self.lbl_repeat)

        layout.addLayout(left_box, 1)

        # 2. Right Controls: Edit Button, Delete Button, VitreSwitch
        right_box = QHBoxLayout()
        right_box.setSpacing(6)

        # Edit button
        self.btn_edit = VitreButton(parent=self, variant="ghost", size="icon")
        self.btn_edit.setFixedSize(28, 28)
        self.btn_edit.set_icon_name("file_plus", 14)
        self.btn_edit.setToolTip(_("Edit Alarm"))
        self.btn_edit.clicked.connect(lambda: self.edit_requested.emit(self.alarm))
        right_box.addWidget(self.btn_edit)

        # Delete button
        self.btn_del = VitreButton(parent=self, variant="ghost", size="icon")
        self.btn_del.setFixedSize(28, 28)
        self.btn_del.set_icon_name("trash", 14)
        self.btn_del.setToolTip(_("Delete"))
        self.btn_del.clicked.connect(lambda: self.delete_requested.emit(self.alarm))
        right_box.addWidget(self.btn_del)

        # Modern VitreSwitch
        self.toggle_switch = VitreSwitch(checked=alarm.enabled, parent=self)
        self.toggle_switch.toggled.connect(self._on_toggled)
        right_box.addWidget(self.toggle_switch)

        layout.addLayout(right_box)

        self._refresh_styles()

    def _refresh_styles(self):
        if not hasattr(self, "alarm") or not hasattr(self, "lbl_time"):
            return
        pal = getattr(self, "_palette", VitreTheme.current())
        is_on = self.alarm.enabled
        time_col = pal.accent if is_on else pal.text_muted
        label_col = pal.text_primary if is_on else pal.text_muted

        self.lbl_time.setStyleSheet(f"""
            QLabel {{
                font-size: 26px;
                font-weight: 800;
                color: {time_col};
                font-family: 'Inter', monospace;
                background: transparent;
            }}
        """)
        self.lbl_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13.5px;
                font-weight: 600;
                color: {label_col};
                background: transparent;
            }}
        """)
        self.lbl_repeat.setStyleSheet(f"""
            QLabel {{
                font-size: 11.5px;
                color: {pal.text_muted};
                background: transparent;
            }}
        """)

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        self._refresh_styles()

    def _on_toggled(self, checked: bool):
        self.alarm.enabled = checked
        self._refresh_styles()
        self.toggled.emit(self.alarm, checked)


__all__ = ["AlarmCard"]
