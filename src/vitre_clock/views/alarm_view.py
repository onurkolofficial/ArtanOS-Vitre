# -*- coding: utf-8 -*-
"""
Vitre Clock - Alarms Management Screen (AlarmViewWidget)
Displays alarm schedule, active count, VitreBanner ringing alert, and interactive AlarmCards.
"""

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreButton, VitreBanner, VitreTheme, VitrePalette,
    apply_vitre_scrollbar_style, enable_drag_scroll
)
from src.vitre_clock.controllers.alarm_controller import AlarmController
from src.vitre_clock.data.models.alarm_item import AlarmItem
from src.vitre_clock.layouts.alarm_card import AlarmCard
from src.vitre_clock.layouts.dialogs.alarm_edit_dialog import AlarmEditDialog


class AlarmViewWidget(QWidget):
    """Main Alarms management and background monitoring view."""

    def __init__(self, controller: AlarmController, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.controller = controller
        self.theme = theme
        self.setObjectName("alarmViewWidget")

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        # Connect controller signals
        self.controller.alarms_changed.connect(self._render_alarms)
        self.controller.ringing_changed.connect(self._on_ringing_changed)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        if hasattr(self, "lbl_title") and self.lbl_title:
            self.lbl_title.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {palette.text_primary}; background: transparent;")
        if hasattr(self, "lbl_sub") and self.lbl_sub:
            self.lbl_sub.setStyleSheet(f"font-size: 11px; color: {palette.text_muted}; background: transparent;")
        if hasattr(self, "alarms_layout") and self.alarms_layout:
            for i in range(self.alarms_layout.count()):
                item = self.alarms_layout.itemAt(i)
                if item and item.widget() and hasattr(item.widget(), "apply_palette"):
                    item.widget().apply_palette(palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 10, 14, 10)
        root_layout.setSpacing(10)

        # 1. Header Bar
        hdr_row = QHBoxLayout()
        hdr_row.setContentsMargins(2, 0, 2, 0)

        left_hdr = QVBoxLayout()
        left_hdr.setSpacing(1)
        self.lbl_title = QLabel(_("Alarms"), self)
        left_hdr.addWidget(self.lbl_title)

        self.lbl_sub = QLabel(self)
        left_hdr.addWidget(self.lbl_sub)
        hdr_row.addLayout(left_hdr)
        hdr_row.addStretch(1)

        self.btn_new = VitreButton("+ " + _("New Alarm"), parent=self, variant="primary", size="sm")
        self.btn_new.clicked.connect(self._on_new_alarm)
        hdr_row.addWidget(self.btn_new)
        root_layout.addLayout(hdr_row)

        # 2. In-App Ringing Banner (VitreBanner)
        self.ringing_banner = VitreBanner(
            title=_("Alarm ringing!"),
            message="",
            variant="danger",
            icon="⏰",
            closable=False,
            parent=self
        )
        self.btn_snooze = self.ringing_banner.add_action_button(
            _("Snooze (10 min)"),
            callback=self._on_snooze_clicked,
            variant="secondary"
        )
        self.btn_dismiss = self.ringing_banner.add_action_button(
            _("Dismiss"),
            callback=self._on_dismiss_clicked,
            variant="primary"
        )
        self.ringing_banner.hide()
        root_layout.addWidget(self.ringing_banner)

        # 3. Scroll Area for Alarms
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        apply_vitre_scrollbar_style(self.scroll)
        enable_drag_scroll(self.scroll)

        self.scroll_content = QWidget(self.scroll)
        self.scroll_content.setStyleSheet("background: transparent;")
        self.alarms_layout = QVBoxLayout(self.scroll_content)
        self.alarms_layout.setContentsMargins(0, 2, 0, 2)
        self.alarms_layout.setSpacing(8)
        self.scroll.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll, 1)

        self._render_alarms()

    def _render_alarms(self, *args):
        while self.alarms_layout.count():
            item = self.alarms_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.deleteLater()

        alarms = self.controller.alarms
        if not alarms:
            self.lbl_empty = QLabel(_("No alarms set"), self.scroll_content)
            self.lbl_empty.setAlignment(Qt.AlignCenter)
            self.lbl_empty.setStyleSheet("font-size: 13px; color: #64748b; margin-top: 40px;")
            self.alarms_layout.addWidget(self.lbl_empty)
            self.lbl_sub.setText("0 " + _("Alarms"))
            return

        active_count = sum(1 for a in alarms if a.enabled)
        self.lbl_sub.setText(f"{active_count} " + _("Active"))

        for alarm in alarms:
            card = AlarmCard(alarm, theme=self.theme, parent=self.scroll_content)
            card.toggled.connect(lambda a, en: self.controller.toggle_alarm(a.id, en))
            card.edit_requested.connect(self._on_edit_alarm)
            card.delete_requested.connect(lambda a: self.controller.delete_alarm(a.id))
            self.alarms_layout.addWidget(card)

        self.alarms_layout.addStretch(1)

    def _on_new_alarm(self):
        dlg = AlarmEditDialog(None, theme=self.theme, parent=self)
        if dlg.exec():
            self.controller.add_alarm(dlg.alarm)

    def _on_edit_alarm(self, alarm: AlarmItem):
        dlg = AlarmEditDialog(alarm, theme=self.theme, parent=self)
        if dlg.exec():
            self.controller.update_alarm(dlg.alarm)

    def _on_ringing_changed(self, is_ringing: bool, alarm: Optional[AlarmItem]):
        if is_ringing and alarm:
            self.ringing_banner.set_message(f"{alarm.label}  ·  {alarm.time_str}")
            self.ringing_banner.show()
        else:
            self.ringing_banner.hide()

    def _on_snooze_clicked(self):
        self.controller.snooze_alarm(10)

    def _on_dismiss_clicked(self):
        self.controller.dismiss_alarm()

    def retranslate_ui(self):
        self.lbl_title.setText(_("Alarms"))
        self.btn_new.setText("+ " + _("New Alarm"))
        self.ringing_banner.set_title(_("Alarm ringing!"))
        self.btn_snooze.setText(_("Snooze (10 min)"))
        self.btn_dismiss.setText(_("Dismiss"))
        self._render_alarms()


__all__ = ["AlarmViewWidget"]
