# -*- coding: utf-8 -*-
"""
Vitre Screen Recorder - Reusable HUD Widget Building Blocks
Uses Vitre UI primitives (VitreWidget, VitreRow, VitreButton, VitreBadge, VitreSpacer).
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QWidget

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreBadge,
    VitreButton,
    VitreRow,
    VitreSpacer,
    VitreWidget,
)


class HudDivider(VitreSpacer):
    """Vertical hairline separator for floating acrylic HUD bars."""

    def __init__(self, parent: Optional[QWidget] = None, id: Optional[str] = None):
        super().__init__(width=1, height=22, line=True, parent=parent, id=id)


class ScreenshotActionPanel(VitreWidget):
    """Action controls page for screenshot mode (Select Area & Full Screen)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent, id="screc_page_screenshot")
        layout = VitreRow(self, spacing=8, margins=0)

        self.btn_area = VitreButton(
            _("Select Area"),
            icon="crop",
            variant="primary",
            size="sm",
            parent=self,
            id="screc_btn_area",
        )
        self.btn_full = VitreButton(
            _("Full Screen"),
            icon="camera",
            variant="secondary",
            size="sm",
            parent=self,
            id="screc_btn_full",
        )
        layout.add_widget(self.btn_area)
        layout.add_widget(self.btn_full)


class RecordIdlePanel(VitreWidget):
    """Action controls page for idle video recording mode."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent, id="screc_page_rec_idle")
        layout = VitreRow(self, spacing=8, margins=0)

        self.btn_rec = VitreButton(
            _("Start Recording"),
            icon="record",
            variant="danger",
            size="sm",
            parent=self,
            id="screc_btn_rec",
        )
        self.btn_rec_area = VitreButton(
            _("Select Area"),
            icon="crop",
            variant="secondary",
            size="sm",
            parent=self,
            id="screc_btn_rec_area",
        )
        self.badge_area = VitreBadge(
            "",
            variant="info",
            parent=self,
            id="screc_badge_area",
        )
        self.badge_area.setVisible(False)

        layout.add_widget(self.btn_rec)
        layout.add_widget(self.btn_rec_area)
        layout.add_widget(self.badge_area)


class RecordActivePanel(VitreWidget):
    """Action controls page during an active screen recording session."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent=parent, id="screc_page_rec_active")
        layout = VitreRow(self, spacing=8, margins=0)

        self.badge_timer = VitreBadge(
            "REC 00:00",
            variant="danger",
            parent=self,
            id="screc_badge_timer",
        )
        self.btn_pause = VitreButton(
            _("Pause"),
            icon="pause",
            variant="secondary",
            size="sm",
            parent=self,
            id="screc_btn_pause",
        )
        self.btn_stop = VitreButton(
            _("Stop & Save"),
            icon="stop",
            variant="danger",
            size="sm",
            parent=self,
            id="screc_btn_stop",
        )
        layout.add_widget(self.badge_timer)
        layout.add_widget(self.btn_pause)
        layout.add_widget(self.btn_stop)


__all__ = [
    "HudDivider",
    "ScreenshotActionPanel",
    "RecordIdlePanel",
    "RecordActivePanel",
]
