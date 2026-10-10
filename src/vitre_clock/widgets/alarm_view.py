# -*- coding: utf-8 -*-
"""
Vitre Clock - Alarms Management and Trigger Engine
Provides alarm scheduling, editing, persistence, and firing with sound and notifications.
"""

from datetime import datetime
from typing import List, Optional

from PySide6.QtCore import Qt, QTimer, Signal, QSize, Property, QPropertyAnimation, QEasingCurve, QRectF
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QDialog, QLineEdit, QSpinBox, QCheckBox
)
from PySide6.QtGui import QCursor, QColor, QPainter, QBrush, QPen

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.dialog import QVitreDialog
from src.vitre_clock.models import AlarmItem, ClockStorage

try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None

try:
    from src.vitre_shell.services.audio import audio_service
except Exception:
    audio_service = None


class AlarmToggleSwitch(QWidget):
    """
    Modern animated toggle switch with smooth sliding thumb and hover feedback.
    Provides clear circular thumb knob for enabled/disabled alarm states.
    """
    toggled = Signal(bool)

    def __init__(self, checked: bool = False, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._checked = checked
        self._thumb_position = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"thumb_position", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)

        self.setFixedSize(48, 26)
        self.setCursor(Qt.PointingHandCursor)

    @Property(float)
    def thumb_position(self) -> float:
        return self._thumb_position

    @thumb_position.setter
    def thumb_position(self, pos: float):
        self._thumb_position = pos
        self.update()

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, animate: bool = True):
        if self._checked == checked:
            return
        self._checked = checked
        if animate:
            self._anim.stop()
            self._anim.setStartValue(self._thumb_position)
            self._anim.setEndValue(1.0 if checked else 0.0)
            self._anim.start()
        else:
            self._thumb_position = 1.0 if checked else 0.0
            self.update()
        self.toggled.emit(self._checked)

    def toggle(self):
        self.setChecked(not self._checked)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            event.accept()
            self.toggle()
        else:
            super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        radius = h / 2.0

        # Background track
        if self._checked:
            track_color = QColor("#0284c7")
            border_color = QColor("#38bdf8")
        else:
            track_color = QColor(255, 255, 255, 28)
            border_color = QColor(255, 255, 255, 45)

        painter.setPen(QPen(border_color, 1.2))
        painter.setBrush(QBrush(track_color))
        painter.drawRoundedRect(QRectF(0.6, 0.6, w - 1.2, h - 1.2), radius, radius)

        # Circular thumb knob with shadow
        thumb_diameter = h - 6.0
        min_x = 3.0
        max_x = w - 3.0 - thumb_diameter
        thumb_x = min_x + (max_x - min_x) * self._thumb_position
        thumb_y = 3.0

        # Thumb drop shadow
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 70))
        painter.drawEllipse(QRectF(thumb_x, thumb_y + 1.2, thumb_diameter, thumb_diameter))

        # Thumb circle
        thumb_knob_color = QColor("#ffffff") if self._checked else QColor("#e2e8f0")
        painter.setBrush(QBrush(thumb_knob_color))
        painter.drawEllipse(QRectF(thumb_x, thumb_y, thumb_diameter, thumb_diameter))


class AlarmCard(QFrame):
    """Card representing an alarm in the list."""

    toggled = Signal(object, bool)  # alarm, enabled
    edit_requested = Signal(object)  # alarm
    delete_requested = Signal(object)  # alarm

    def __init__(self, alarm: AlarmItem, theme=None, parent=None):
        super().__init__(parent)
        self.alarm = alarm
        self.theme = theme
        self.setObjectName("alarmCard")

        self.setStyleSheet("""
            QFrame#alarmCard {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 12px;
                padding: 6px;
            }
            QFrame#alarmCard:hover {
                background: rgba(255, 255, 255, 0.08);
                border-color: rgba(56, 189, 248, 0.35);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)

        # Left Info
        left_box = QVBoxLayout()
        left_box.setSpacing(2)

        time_row = QHBoxLayout()
        time_row.setSpacing(8)

        self.lbl_time = QLabel(alarm.time_str)
        self.lbl_time.setStyleSheet(f"""
            QLabel {{
                font-size: 26px;
                font-weight: 800;
                color: {'#38bdf8' if alarm.enabled else '#64748b'};
                font-family: 'Inter', monospace;
                background: transparent;
            }}
        """)
        time_row.addWidget(self.lbl_time)

        self.lbl_label = QLabel(alarm.label)
        self.lbl_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13.5px;
                font-weight: 600;
                color: {'#f1f5f9' if alarm.enabled else '#64748b'};
                background: transparent;
            }}
        """)
        time_row.addWidget(self.lbl_label)
        time_row.addStretch(1)
        left_box.addLayout(time_row)

        self.lbl_repeat = QLabel(alarm.repeat_summary())
        self.lbl_repeat.setStyleSheet("font-size: 11.5px; color: #94a3b8; background: transparent;")
        left_box.addWidget(self.lbl_repeat)

        layout.addLayout(left_box, 1)

        # Right Controls: Toggle Switch, Edit Button, Delete Button
        right_box = QHBoxLayout()
        right_box.setSpacing(8)

        # Edit button
        btn_edit = QPushButton()
        btn_edit.setFixedSize(28, 28)
        btn_edit.setIcon(SvgIconHelper.icon("file_plus", "#94a3b8", 14))
        btn_edit.setIconSize(QSize(14, 14))
        btn_edit.setToolTip(_("Edit Alarm"))
        btn_edit.setCursor(QCursor(Qt.PointingHandCursor))
        btn_edit.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 7px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.20);
                border-color: #38bdf8;
            }
        """)
        btn_edit.clicked.connect(lambda: self.edit_requested.emit(self.alarm))
        right_box.addWidget(btn_edit)

        # Delete button
        btn_del = QPushButton()
        btn_del.setFixedSize(28, 28)
        btn_del.setIcon(SvgIconHelper.icon("trash", "#94a3b8", 14))
        btn_del.setIconSize(QSize(14, 14))
        btn_del.setToolTip(_("Delete"))
        btn_del.setCursor(QCursor(Qt.PointingHandCursor))
        btn_del.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 7px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.25);
                border-color: #ef4444;
            }
        """)
        btn_del.clicked.connect(lambda: self.delete_requested.emit(self.alarm))
        right_box.addWidget(btn_del)

        # Toggle Switch
        self.btn_toggle = AlarmToggleSwitch(alarm.enabled, parent=self, theme=self.theme)
        self._update_toggle_style()
        self.btn_toggle.toggled.connect(self._on_toggle)
        right_box.addWidget(self.btn_toggle)

        layout.addLayout(right_box)

    def _update_toggle_style(self):
        is_on = self.btn_toggle.isChecked()
        self.lbl_time.setStyleSheet(f"""
            QLabel {{
                font-size: 26px;
                font-weight: 800;
                color: {'#38bdf8' if is_on else '#64748b'};
                font-family: 'Inter', monospace;
                background: transparent;
            }}
        """)
        self.lbl_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13.5px;
                font-weight: 600;
                color: {'#f1f5f9' if is_on else '#64748b'};
                background: transparent;
            }}
        """)

    def _on_toggle(self, checked: bool):
        self.alarm.enabled = checked
        self._update_toggle_style()
        self.toggled.emit(self.alarm, checked)


class LeadingZeroSpinBox(QSpinBox):
    """QSpinBox that displays values with two digits (e.g. 07 instead of 7)."""
    def textFromValue(self, val: int) -> str:
        return f"{val:02d}"


class AlarmEditDialog(QVitreDialog):
    """
    System acrylic frosted-glass dialog to create or edit an alarm.
    Features drag-enabled titlebar, live Gaussian blur, rounded glass corners,
    large responsive spinboxes, day selector pills, and sound toggling.
    """

    def __init__(self, alarm: Optional[AlarmItem] = None, theme=None, parent=None):
        if parent is None and theme is not None and not hasattr(theme, "primary") and hasattr(theme, "theme"):
            # in case parent was passed as 2nd positional argument
            parent = theme
            theme = getattr(parent, "theme", None)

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

        # 1. Time Picker Row (Large Spinboxes for Hour : Minute)
        time_container = QFrame()
        time_container.setStyleSheet("background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 12px; padding: 6px;")
        time_layout = QHBoxLayout(time_container)
        time_layout.setAlignment(Qt.AlignCenter)
        time_layout.setSpacing(8)

        spin_style = """
            QSpinBox {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 10px;
                padding: 6px;
                color: #38bdf8;
                font-size: 28px;
                font-weight: 800;
                font-family: 'Inter', monospace;
            }
            QSpinBox:focus {
                border-color: #38bdf8;
                background: rgba(56, 189, 248, 0.12);
            }
            QSpinBox::up-button, QSpinBox::down-button {
                width: 0px;
                height: 0px;
                border: none;
            }
        """

        self.spin_hour = LeadingZeroSpinBox()
        self.spin_hour.setRange(0, 23)
        self.spin_hour.setValue(self.alarm.hour)
        self.spin_hour.setAlignment(Qt.AlignCenter)
        self.spin_hour.setFixedSize(76, 48)
        self.spin_hour.setStyleSheet(spin_style)
        time_layout.addWidget(self.spin_hour)

        lbl_colon = QLabel(":")
        lbl_colon.setStyleSheet("font-size: 28px; font-weight: 800; color: #94a3b8; background: transparent;")
        time_layout.addWidget(lbl_colon)

        self.spin_min = LeadingZeroSpinBox()
        self.spin_min.setRange(0, 59)
        self.spin_min.setValue(self.alarm.minute)
        self.spin_min.setAlignment(Qt.AlignCenter)
        self.spin_min.setFixedSize(76, 48)
        self.spin_min.setStyleSheet(spin_style)
        time_layout.addWidget(self.spin_min)

        self.content_layout.addWidget(time_container)

        # 2. Alarm Label Input
        lbl_name = QLabel(_("Alarm Label"))
        lbl_name.setStyleSheet("font-size: 12px; font-weight: 600; color: #94a3b8;")
        self.content_layout.addWidget(lbl_name)

        self.txt_label = QLineEdit()
        self.txt_label.setText(self.alarm.label)
        self.txt_label.setPlaceholderText(_("Alarm Label"))
        self.txt_label.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 8px;
                padding: 6px 12px;
                color: #f8fafc;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
                background: rgba(255, 255, 255, 0.12);
            }
        """)
        self.content_layout.addWidget(self.txt_label)

        # 3. Repeat Days (7 pill toggles)
        lbl_rep = QLabel(_("Repeat"))
        lbl_rep.setStyleSheet("font-size: 12px; font-weight: 600; color: #94a3b8;")
        self.content_layout.addWidget(lbl_rep)

        self.day_pills: List[QPushButton] = []
        pills_layout = QHBoxLayout()
        pills_layout.setSpacing(4)

        day_labels = [_("Mon"), _("Tue"), _("Wed"), _("Thu"), _("Fri"), _("Sat"), _("Sun")]
        pill_style = """
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                color: #94a3b8;
                font-size: 11px;
                font-weight: 600;
                padding: 4px;
            }
            QPushButton:hover {
                color: #f1f5f9;
                background: rgba(255, 255, 255, 0.12);
            }
            QPushButton:checked {
                background: #0284c7;
                border-color: #38bdf8;
                color: #ffffff;
                font-weight: 700;
            }
        """
        for i, dname in enumerate(day_labels):
            btn = QPushButton(dname)
            btn.setCheckable(True)
            btn.setChecked(i in self.alarm.repeat_days)
            btn.setStyleSheet(pill_style)
            btn.setFixedHeight(28)
            pills_layout.addWidget(btn)
            self.day_pills.append(btn)
        self.content_layout.addLayout(pills_layout)

        # Quick Repeat Presets
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        presets = [
            (_("Every Day"), [0, 1, 2, 3, 4, 5, 6]),
            (_("Weekdays"), [0, 1, 2, 3, 4]),
            (_("Once"), []),
        ]
        for pname, pdays in presets:
            b = QPushButton(pname)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    border: 1px dashed rgba(255, 255, 255, 0.18);
                    border-radius: 5px;
                    color: #94a3b8;
                    font-size: 11px;
                    padding: 3px 8px;
                }
                QPushButton:hover {
                    color: #38bdf8;
                    border-color: #38bdf8;
                    background: rgba(56, 189, 248, 0.10);
                }
            """)
            b.clicked.connect(lambda _, days=pdays: self._apply_preset(days))
            preset_row.addWidget(b)
        self.content_layout.addLayout(preset_row)

        # 4. Sound Alert Checkbox
        self.chk_sound = QCheckBox(_("Sound Alert"))
        self.chk_sound.setChecked(self.alarm.sound)
        self.chk_sound.setCursor(QCursor(Qt.PointingHandCursor))
        self.chk_sound.setStyleSheet("""
            QCheckBox {
                color: #f1f5f9;
                font-size: 12.5px;
                font-weight: 600;
                margin-top: 4px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid rgba(255, 255, 255, 0.25);
                background: rgba(255, 255, 255, 0.08);
            }
            QCheckBox::indicator:checked {
                background: #0284c7;
                border-color: #38bdf8;
            }
        """)
        self.content_layout.addWidget(self.chk_sound)

        self.content_layout.addStretch(1)

        # 5. Bottom Action Buttons: Cancel, Save
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch(1)

        btn_cancel = QPushButton(_("Cancel"))
        btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        btn_cancel.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 7px;
                padding: 6px 16px;
                color: #94a3b8;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.15);
                color: #ffffff;
            }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton(_("Save"))
        btn_save.setCursor(QCursor(Qt.PointingHandCursor))
        btn_save.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                border: none;
                border-radius: 7px;
                padding: 6px 20px;
                color: #ffffff;
                font-weight: 700;
                font-size: 12px;
            }
            QPushButton:hover {
                background: #0369a1;
            }
        """)
        btn_save.clicked.connect(self._on_save)
        btn_row.addWidget(btn_save)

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


class AlarmViewWidget(QWidget):
    """Main Alarms list and background monitoring view."""

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("alarmViewWidget")

        self.storage_data = ClockStorage.load()
        self.alarms: List[AlarmItem] = [
            AlarmItem.from_dict(d) for d in self.storage_data.get("alarms", [])
        ]

        self._active_ringing_alarm: Optional[AlarmItem] = None

        self._init_ui()

        # Engine tick timer every 1s
        self._check_timer = QTimer(self)
        self._check_timer.timeout.connect(self._check_alarms)
        self._check_timer.start(1000)

        if bus:
            try:
                has_active = any(a.enabled for a in self.alarms)
                bus.emit("alarm_state_changed", has_active)
            except Exception:
                pass

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 10, 14, 10)
        root_layout.setSpacing(10)

        # Header Bar
        hdr_row = QHBoxLayout()
        hdr_row.setContentsMargins(2, 0, 2, 0)

        left_hdr = QVBoxLayout()
        left_hdr.setSpacing(1)
        self.lbl_title = QLabel(_("Alarms"))
        self.lbl_title.setStyleSheet("font-size: 16px; font-weight: 800; color: #f8fafc;")
        left_hdr.addWidget(self.lbl_title)

        self.lbl_sub = QLabel()
        self.lbl_sub.setStyleSheet("font-size: 11px; color: #94a3b8;")
        left_hdr.addWidget(self.lbl_sub)
        hdr_row.addLayout(left_hdr)
        hdr_row.addStretch(1)

        self.btn_new = QPushButton("+ " + _("New Alarm"))
        self.btn_new.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_new.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                border: none;
                border-radius: 7px;
                padding: 5px 12px;
                color: #ffffff;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #0369a1;
            }
        """)
        self.btn_new.clicked.connect(self._on_new_alarm)
        hdr_row.addWidget(self.btn_new)
        root_layout.addLayout(hdr_row)

        # In-App Ringing Banner (Hidden by default, shown when an alarm rings)
        self.ringing_banner = QFrame()
        self.ringing_banner.setObjectName("ringingBanner")
        self.ringing_banner.setStyleSheet("""
            QFrame#ringingBanner {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b91c1c, stop:1 #dc2626);
                border: 1px solid #ef4444;
                border-radius: 10px;
                padding: 10px;
            }
        """)
        ring_layout = QHBoxLayout(self.ringing_banner)
        ring_layout.setContentsMargins(10, 8, 10, 8)
        ring_layout.setSpacing(10)

        lbl_ring_icon = QLabel("⏰")
        lbl_ring_icon.setStyleSheet("font-size: 20px; background: transparent;")
        ring_layout.addWidget(lbl_ring_icon)

        ring_text_box = QVBoxLayout()
        ring_text_box.setSpacing(2)
        self.lbl_ring_title = QLabel(_("Alarm ringing!"))
        self.lbl_ring_title.setStyleSheet("font-size: 14px; font-weight: 800; color: #ffffff; background: transparent;")
        ring_text_box.addWidget(self.lbl_ring_title)

        self.lbl_ring_body = QLabel()
        self.lbl_ring_body.setStyleSheet("font-size: 11.5px; color: #fecaca; background: transparent;")
        ring_text_box.addWidget(self.lbl_ring_body)
        ring_layout.addLayout(ring_text_box, 1)

        # Snooze Button
        self.btn_snooze = QPushButton(_("Snooze (10 min)"))
        self.btn_snooze.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_snooze.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.35);
                border-radius: 6px;
                padding: 5px 10px;
                color: #ffffff;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover { background: rgba(255, 255, 255, 0.30); }
        """)
        self.btn_snooze.clicked.connect(self._on_snooze_clicked)
        ring_layout.addWidget(self.btn_snooze)

        # Dismiss Button
        self.btn_dismiss = QPushButton(_("Dismiss"))
        self.btn_dismiss.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_dismiss.setStyleSheet("""
            QPushButton {
                background: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
                color: #b91c1c;
                font-size: 11px;
                font-weight: 800;
            }
            QPushButton:hover { background: #f1f5f9; }
        """)
        self.btn_dismiss.clicked.connect(self._on_dismiss_clicked)
        ring_layout.addWidget(self.btn_dismiss)

        self.ringing_banner.hide()
        root_layout.addWidget(self.ringing_banner)

        # Scroll Area for Alarms
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical { background: transparent; width: 6px; }
            QScrollBar::handle:vertical { background: rgba(255, 255, 255, 0.18); border-radius: 3px; }
        """)
        self.scroll_content = QWidget()
        self.alarms_layout = QVBoxLayout(self.scroll_content)
        self.alarms_layout.setContentsMargins(0, 2, 0, 2)
        self.alarms_layout.setSpacing(8)
        self.scroll.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll, 1)

        # Empty State Label
        self.lbl_empty = QLabel(_("No alarms set"))
        self.lbl_empty.setAlignment(Qt.AlignCenter)
        self.lbl_empty.setStyleSheet("font-size: 13px; color: #64748b; margin-top: 40px;")
        self.alarms_layout.addWidget(self.lbl_empty)

        self._render_alarms()

    def _render_alarms(self):
        while self.alarms_layout.count():
            item = self.alarms_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if not self.alarms:
            self.lbl_empty = QLabel(_("No alarms set"))
            self.lbl_empty.setAlignment(Qt.AlignCenter)
            self.lbl_empty.setStyleSheet("font-size: 13px; color: #64748b; margin-top: 40px;")
            self.alarms_layout.addWidget(self.lbl_empty)
            self.lbl_sub.setText("0 " + _("Alarms"))
            return

        active_count = sum(1 for a in self.alarms if a.enabled)
        self.lbl_sub.setText(f"{active_count} " + _("Active"))

        for alarm in self.alarms:
            card = AlarmCard(alarm, theme=self.theme, parent=self)
            card.toggled.connect(self._on_alarm_toggled)
            card.edit_requested.connect(self._on_edit_alarm)
            card.delete_requested.connect(self._on_delete_alarm)
            self.alarms_layout.addWidget(card)

        self.alarms_layout.addStretch(1)

    def _save_all(self):
        self.storage_data["alarms"] = [a.to_dict() for a in self.alarms]
        ClockStorage.save(self.storage_data)
        if bus:
            try:
                has_active = any(a.enabled for a in self.alarms)
                bus.emit("alarm_state_changed", has_active)
            except Exception:
                pass

    def _on_alarm_toggled(self, alarm: AlarmItem, enabled: bool):
        alarm.enabled = enabled
        self._save_all()
        active_count = sum(1 for a in self.alarms if a.enabled)
        self.lbl_sub.setText(f"{active_count} " + _("Active"))

    def _on_new_alarm(self):
        dlg = AlarmEditDialog(None, theme=self.theme, parent=self)
        if dlg.exec():
            self.alarms.insert(0, dlg.alarm)
            self._save_all()
            self._render_alarms()

    def _on_edit_alarm(self, alarm: AlarmItem):
        dlg = AlarmEditDialog(alarm, theme=self.theme, parent=self)
        if dlg.exec():
            self._save_all()
            self._render_alarms()

    def _on_delete_alarm(self, alarm: AlarmItem):
        self.alarms = [a for a in self.alarms if a.id != alarm.id]
        self._save_all()
        self._render_alarms()

    def _check_alarms(self):
        now = datetime.now()
        for alarm in self.alarms:
            if alarm.should_fire(now):
                self._trigger_alarm(alarm, now)
                break

    def _trigger_alarm(self, alarm: AlarmItem, now: datetime):
        alarm.mark_fired(now)
        self._save_all()
        self._render_alarms()
        self._active_ringing_alarm = alarm

        # 1. Show Ringing Banner in UI
        self.lbl_ring_body.setText(f"{alarm.label}  ·  {alarm.time_str}")
        self.ringing_banner.show()

        # 2. Play Audio Tone
        if alarm.sound and audio_service:
            try:
                audio_service.play_sound("alert")
            except Exception:
                pass

        # 3. Emit Desktop Notification
        if bus:
            try:
                bus.emit("notification_popup", {
                    "id": 880000 + (hash(alarm.id) % 10000),
                    "app_name": _("Clock"),
                    "summary": _("Alarm ringing!"),
                    "body": f"{alarm.label}  ·  {alarm.time_str}",
                    "icon": "alarm",
                    "timeout_ms": 15000,
                    "urgency": 2,
                })
            except Exception:
                pass

    def _on_dismiss_clicked(self):
        self.ringing_banner.hide()
        self._active_ringing_alarm = None

    def _on_snooze_clicked(self):
        if self._active_ringing_alarm:
            self._active_ringing_alarm.snooze(10)
            self._save_all()
        self.ringing_banner.hide()
        self._active_ringing_alarm = None

    def retranslate_ui(self):
        self.lbl_title.setText(_("Alarms"))
        self.btn_new.setText("+ " + _("New Alarm"))
        self.btn_snooze.setText(_("Snooze (10 min)"))
        self.btn_dismiss.setText(_("Dismiss"))
        self.lbl_ring_title.setText(_("Alarm ringing!"))
        self._render_alarms()
