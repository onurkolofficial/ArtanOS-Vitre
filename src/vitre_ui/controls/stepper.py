# -*- coding: utf-8 -*-
"""
Vitre UI - VitreStepper (src/vitre_ui/controls/stepper.py)
Horizontal multi-step progress pill indicator for wizards, installers, and multi-stage flows.
"""

from typing import List, Optional, Sequence
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.surfaces.layout import VitreLayout
from src.vitre_ui.controls.badge import VitreBadge


class VitreStepper(QWidget, VitreElementMixin):
    """
    Compact horizontal wizard stepper using theme-reactive frosted pill badges.
    Supports unique ID registration and querying via VitreStepper.getId("element_id").
    """
    step_clicked = Signal(int)

    def __init__(
        self,
        steps: Optional[Sequence[str]] = None,
        active_index: int = 0,
        clickable: bool = False,
        spacing: int = 6,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self._steps: List[str] = list(steps or [])
        self._active_index: int = max(0, int(active_index))
        self._clickable: bool = bool(clickable)
        self._spacing: int = int(spacing)
        self._badges: List[VitreBadge] = []

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._layout = VitreLayout.horizontal(self, spacing=self._spacing, margins=0)
        self._rebuild_pills()

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    @property
    def active_index(self) -> int:
        return self._active_index

    def set_steps(self, steps: Sequence[str], active_index: Optional[int] = None):
        """Updates the step labels and refreshes the pills."""
        self._steps = list(steps)
        if active_index is not None:
            self._active_index = max(0, int(active_index))
        if len(self._badges) != len(self._steps):
            self._rebuild_pills()
        else:
            self._sync_pill_states()
        return self

    def set_active_step(self, index: int):
        """Highlights the given step index and marks preceding steps as completed."""
        self._active_index = max(0, int(index))
        self._sync_pill_states()
        return self

    def _rebuild_pills(self):
        self._layout.clear_widgets()
        self._badges.clear()
        self._layout.add_stretch(1)
        for idx, title in enumerate(self._steps):
            badge = VitreBadge(title, variant="secondary", clickable=self._clickable, parent=self)
            badge.setFixedHeight(24)
            if self._clickable:
                badge.clicked.connect(lambda i=idx: self.step_clicked.emit(i))
            self._badges.append(badge)
            self._layout.add_widget(badge)
        self._layout.add_stretch(1)
        self._sync_pill_states()

    def _sync_pill_states(self):
        for idx, badge in enumerate(self._badges):
            title = self._steps[idx] if idx < len(self._steps) else str(idx + 1)
            if idx < self._active_index:
                badge.setText(f"✓ {title}")
                badge.set_variant("success")
            elif idx == self._active_index:
                badge.setText(title)
                badge.set_variant("accent")
            else:
                badge.setText(title)
                badge.set_variant("secondary")

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self._sync_pill_states()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreStepper"]
