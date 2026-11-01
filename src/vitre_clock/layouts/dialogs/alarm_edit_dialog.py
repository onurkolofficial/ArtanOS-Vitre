# -*- coding: utf-8 -*-
"""
Vitre Clock - Alarm Edit Dialog (AlarmEditDialog)
Frosted acrylic dialog for creating or updating scheduled alarms using VitreSpinBox,
VitreInput, VitreCheckbox, and VitreButton.
"""

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreDialog, VitreSpinBox, VitreInput, VitreCheckbox, VitreButton, VitreTheme,
    VitreLayout, VitreText, VitreCard
)
from src.vitre_clock.data.models.alarm_item import AlarmItem


class AlarmEditDialog(VitreDialog):
    """
    Frosted glass modal dialog to configure alarm time, label, repeat days, and sound.
    """

    def __init__(self, alarm: Optional[AlarmItem] = None, theme=None, parent: Optional[QWidget] = None):
        self.alarm = alarm or AlarmItem()
        self.is_new = (alarm is None)
        title = _("New Alarm") if self.is_new else _("Edit Alarm")

        super().__init__(
            title=title,
            icon_name="alarm",
            theme=theme,
            parent=parent,
            modal=True
        )
        self.setFixedSize(360, 480)

        # 1. Time Picker Row (VitreSpinBox for Hour : Minute)
        time_container = VitreCard(self, radius=12.0)
        time_container.setStyleSheet("background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 12px; padding: 6px;")
        time_layout = VitreLayout.horizontal(time_container, spacing=8)
        time_layout.setAlignment(Qt.AlignCenter)

        self.spin_hour = VitreSpinBox(
            parent=time_container,
            min_val=0,
            max_val=23,
            value=self.alarm.hour,
            leading_zeros=2,
            show_buttons=False,
            radius=10.0
        )
        self.spin_hour.setAlignment(Qt.AlignCenter)
        self.spin_hour.setFixedSize(80, 50)
        font = self.spin_hour.font()
        font.setPointSize(24)
        font.setBold(True)
        self.spin_hour.setFont(font)
        time_layout.addWidget(self.spin_hour)

        lbl_colon = VitreText(":", parent=time_container)
        lbl_colon.setStyleSheet("font-size: 28px; font-weight: 800; color: #94a3b8; background: transparent;")
        time_layout.addWidget(lbl_colon)

        self.spin_min = VitreSpinBox(
            parent=time_container,
            min_val=0,
            max_val=59,
            value=self.alarm.minute,
            leading_zeros=2,
            show_buttons=False,
            radius=10.0
        )
        self.spin_min.setAlignment(Qt.AlignCenter)
        self.spin_min.setFixedSize(80, 50)
        self.spin_min.setFont(font)
        time_layout.addWidget(self.spin_min)

        self.content_layout.addWidget(time_container)

        # 2. Alarm Label Input
        lbl_name = VitreText(_("Alarm Label"), parent=self, variant="muted", size="caption", weight="demibold")
        lbl_name.setStyleSheet("font-size: 12px; font-weight: 600; color: #94a3b8;")
        self.content_layout.addWidget(lbl_name)

        self.txt_label = VitreInput(placeholder=_("Alarm Label"), text=self.alarm.label, parent=self)
        self.content_layout.addWidget(self.txt_label)

        # 3. Repeat Days (7 pill toggles)
        lbl_rep = VitreText(_("Repeat"), parent=self, variant="muted", size="caption", weight="demibold")
        lbl_rep.setStyleSheet("font-size: 12px; font-weight: 600; color: #94a3b8;")
        self.content_layout.addWidget(lbl_rep)

        self.day_pills: List[VitreButton] = []
        pills_layout = VitreLayout.horizontal(spacing=4)

        day_labels = [_("Mon"), _("Tue"), _("Wed"), _("Thu"), _("Fri"), _("Sat"), _("Sun")]
        for i, dname in enumerate(day_labels):
            btn = VitreButton(dname, parent=self, variant="secondary", size="sm")
            btn.setCheckable(True)
            btn.setChecked(i in self.alarm.repeat_days)
            btn.setFixedHeight(28)
            pills_layout.addWidget(btn)
            self.day_pills.append(btn)
        self.content_layout.addLayout(pills_layout)

        # Quick Repeat Presets
        preset_row = VitreLayout.horizontal(spacing=6)
        presets = [
            (_("Every Day"), [0, 1, 2, 3, 4, 5, 6]),
            (_("Weekdays"), [0, 1, 2, 3, 4]),
            (_("Once"), []),
        ]
        for pname, pdays in presets:
            b = VitreButton(pname, parent=self, variant="ghost", size="sm")
            b.clicked.connect(lambda _, days=pdays: self._apply_preset(days))
            preset_row.addWidget(b)
        self.content_layout.addLayout(preset_row)

        # 4. Sound Alert Checkbox
        self.chk_sound = VitreCheckbox(_("Sound Alert"), checked=self.alarm.sound, parent=self)
        self.content_layout.addWidget(self.chk_sound)

        self.content_layout.addStretch(1)

        # 5. Bottom Action Buttons: Cancel, Save
        btn_row = VitreLayout.horizontal(spacing=8)
        btn_row.addStretch(1)

        self.btn_cancel = VitreButton(_("Cancel"), parent=self, variant="secondary", size="sm")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_save = VitreButton(_("Save"), parent=self, variant="primary", size="sm")
        self.btn_save.clicked.connect(self._on_save)
        btn_row.addWidget(self.btn_save)

        self.content_layout.addLayout(btn_row)

    def _apply_preset(self, days: List[int]):
        for i, btn in enumerate(self.day_pills):
            btn.setChecked(i in days)

    def _on_save(self):
        h = self.spin_hour.value()
        m = self.spin_min.value()
        self.alarm.time_str = f"{h:02d}:{m:02d}"
        self.alarm.label = self.txt_label.text().strip() or _("Alarm")
        self.alarm.repeat_days = [i for i, b in enumerate(self.day_pills) if b.isChecked()]
        self.alarm.sound = self.chk_sound.isChecked()
        self.alarm.enabled = True
        self.accept()


__all__ = ["AlarmEditDialog"]
