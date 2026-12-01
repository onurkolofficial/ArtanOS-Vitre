# -*- coding: utf-8 -*-
"""
Vitre Clock - Alarm Controller (AlarmController)
Manages alarm schedules, 1-second background evaluation, sound/notifications, and snooze state.
"""

from datetime import datetime
from typing import List, Optional

from PySide6.QtCore import QObject, QTimer, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_clock.data.models.alarm_item import AlarmItem
from src.vitre_clock.data.storage.clock_storage import ClockStorage

try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None

try:
    from src.vitre_shell.services.audio import audio_service
except Exception:
    audio_service = None


class AlarmController(QObject):
    """
    Orchestrates scheduled alarms, firing evaluation, and notification delivery.
    """

    alarms_changed = Signal(list)                       # (alarms: List[AlarmItem])
    alarm_triggered = Signal(object)                    # (alarm: AlarmItem)
    ringing_changed = Signal(bool, object)              # (is_ringing: bool, alarm: Optional[AlarmItem])

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.alarms: List[AlarmItem] = []
        self._active_ringing_alarm: Optional[AlarmItem] = None

        self._check_timer = QTimer(self)
        self._check_timer.setInterval(1000)
        self._check_timer.timeout.connect(self._check_alarms)

        self.load_from_storage()
        self._check_timer.start()

    def load_from_storage(self):
        """Loads saved alarms from ClockStorage."""
        data = ClockStorage.load()
        raw_alarms = data.get("alarms", [])
        self.alarms = [AlarmItem.from_dict(d) for d in raw_alarms]
        self._notify_bus_active_state()
        self.alarms_changed.emit(self.alarms)

    def save_to_storage(self):
        """Persists current alarms to disk."""
        data = ClockStorage.load()
        data["alarms"] = [a.to_dict() for a in self.alarms]
        ClockStorage.save(data)
        self._notify_bus_active_state()
        self.alarms_changed.emit(self.alarms)

    def _notify_bus_active_state(self):
        if bus:
            try:
                has_active = any(a.enabled for a in self.alarms)
                bus.emit("alarm_state_changed", has_active)
            except Exception:
                pass

    def add_alarm(self, alarm: AlarmItem):
        """Adds a new alarm item."""
        self.alarms.insert(0, alarm)
        self.save_to_storage()

    def update_alarm(self, alarm: AlarmItem):
        """Updates an existing alarm item."""
        for i, a in enumerate(self.alarms):
            if a.id == alarm.id:
                self.alarms[i] = alarm
                break
        self.save_to_storage()

    def delete_alarm(self, alarm_id: str):
        """Deletes an alarm by ID."""
        self.alarms = [a for a in self.alarms if a.id != alarm_id]
        if self._active_ringing_alarm and self._active_ringing_alarm.id == alarm_id:
            self.dismiss_alarm()
        self.save_to_storage()

    def toggle_alarm(self, alarm_id: str, enabled: bool):
        """Toggles active state of an alarm."""
        for a in self.alarms:
            if a.id == alarm_id:
                a.enabled = enabled
                break
        self.save_to_storage()

    def active_ringing_alarm(self) -> Optional[AlarmItem]:
        return self._active_ringing_alarm

    def snooze_alarm(self, minutes: int = 10):
        """Snoozes the currently ringing alarm."""
        if self._active_ringing_alarm:
            self._active_ringing_alarm.snooze(minutes)
            self.save_to_storage()
        self._active_ringing_alarm = None
        self.ringing_changed.emit(False, None)

    def dismiss_alarm(self):
        """Dismisses the currently ringing alarm."""
        self._active_ringing_alarm = None
        self.ringing_changed.emit(False, None)

    def _check_alarms(self):
        now = datetime.now()
        for alarm in self.alarms:
            if alarm.should_fire(now):
                self._trigger_alarm(alarm, now)
                break

    def _trigger_alarm(self, alarm: AlarmItem, now: datetime):
        alarm.mark_fired(now)
        self.save_to_storage()
        self._active_ringing_alarm = alarm

        # Emit in-app ringing signal
        self.ringing_changed.emit(True, alarm)
        self.alarm_triggered.emit(alarm)

        # Play audio alert
        if alarm.sound and audio_service:
            try:
                audio_service.play_sound("alert")
            except Exception:
                pass

        # Send system notification through the shell IPC socket. A plain
        # bus.emit() only reaches this app's own process (toplevel apps run
        # separately from the shell), so it would never show up on screen.
        try:
            from src.vitre_shell.services.notifications import send_ipc_notification
            send_ipc_notification(
                app_name=_("Clock"),
                summary=_("Alarm ringing!"),
                body=f"{alarm.label}  ·  {alarm.time_str}",
                icon="alarm",
                timeout_ms=15000,
                urgency=2,
                app_id="vitre-clock",
                desktop_entry="vitre-clock",
                sound=False,
            )
        except Exception:
            pass


__all__ = ["AlarmController"]
