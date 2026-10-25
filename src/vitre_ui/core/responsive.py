# -*- coding: utf-8 -*-
"""
Vitre Desktop Environment - Responsive Layout & Breakpoint System (src.vitre_ui.responsive)
Provides:
  - Breakpoint enum (COMPACT, MEDIUM, EXPANDED, LARGE) with width threshold detection
  - VitreResponsiveMixin: Automatic resize monitoring and breakpoint change dispatching
  - VitreAdaptiveContainer: Container widget that automatically switches orientation
    (horizontal <-> vertical) or toggles widget visibility based on active breakpoint
"""

from enum import Enum
from typing import Optional, Callable, Dict, List, Any
from PySide6.QtWidgets import QWidget, QBoxLayout, QLayout
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QResizeEvent

from src.vitre_ui.core.element import VitreElementMixin


class Breakpoint(str, Enum):
    """
    Standard responsive breakpoints for Artan Linux / Vitre desktop applications.
    """
    COMPACT = "compact"      # Width < 480px (Narrow/Compact window, single column)
    MEDIUM = "medium"        # 480px <= Width < 768px (Standard window, overlay drawers)
    EXPANDED = "expanded"    # 768px <= Width < 1024px (Wide window, dual panes, sidebars)
    LARGE = "large"          # Width >= 1024px (Expansive window, persistent panels)

    @classmethod
    def from_width(cls, width: int) -> "Breakpoint":
        """Resolves active breakpoint from pixel width."""
        if width < 480:
            return cls.COMPACT
        elif width < 768:
            return cls.MEDIUM
        elif width < 1024:
            return cls.EXPANDED
        else:
            return cls.LARGE

    @property
    def is_compact(self) -> bool:
        return self == Breakpoint.COMPACT

    @property
    def is_medium(self) -> bool:
        return self == Breakpoint.MEDIUM

    @property
    def is_expanded(self) -> bool:
        return self in (Breakpoint.EXPANDED, Breakpoint.LARGE)

    def __ge__(self, other: "Breakpoint") -> bool:
        order = [Breakpoint.COMPACT, Breakpoint.MEDIUM, Breakpoint.EXPANDED, Breakpoint.LARGE]
        return order.index(self) >= order.index(other)

    def __gt__(self, other: "Breakpoint") -> bool:
        order = [Breakpoint.COMPACT, Breakpoint.MEDIUM, Breakpoint.EXPANDED, Breakpoint.LARGE]
        return order.index(self) > order.index(other)

    def __le__(self, other: "Breakpoint") -> bool:
        order = [Breakpoint.COMPACT, Breakpoint.MEDIUM, Breakpoint.EXPANDED, Breakpoint.LARGE]
        return order.index(self) <= order.index(other)

    def __lt__(self, other: "Breakpoint") -> bool:
        order = [Breakpoint.COMPACT, Breakpoint.MEDIUM, Breakpoint.EXPANDED, Breakpoint.LARGE]
        return order.index(self) < order.index(other)


# Alias
VitreBreakpoint = Breakpoint


class VitreResponsiveMixin:
    """
    Mixin for QWidget / VitreWindow that monitors geometry changes and dispatches
    on_breakpoint_changed callbacks when crossing layout thresholds.
    """

    def init_responsive(self):
        """Initializes responsive tracking."""
        initial_w = self.width() if hasattr(self, "width") else 600
        self._current_breakpoint: Breakpoint = Breakpoint.from_width(initial_w)

    def current_breakpoint(self) -> Breakpoint:
        """Returns the currently active responsive breakpoint."""
        if not hasattr(self, "_current_breakpoint"):
            self.init_responsive()
        return self._current_breakpoint

    def check_breakpoint(self, width: int):
        """Checks width and triggers on_breakpoint_changed if threshold crossed."""
        if not hasattr(self, "_current_breakpoint"):
            self.init_responsive()

        new_bp = Breakpoint.from_width(width)
        if new_bp != self._current_breakpoint:
            old_bp = self._current_breakpoint
            self._current_breakpoint = new_bp
            self.on_breakpoint_changed(old_bp, new_bp)

    def on_breakpoint_changed(self, old_bp: Breakpoint, new_bp: Breakpoint):
        """
        Hook called whenever the window or widget crosses a breakpoint threshold.
        Override in subclasses to rearrange layouts, collapse/expand sidebars, etc.
        """
        pass

    def resizeEvent(self, event: QResizeEvent):
        """Intercepts resize events to monitor breakpoint changes."""
        self.check_breakpoint(event.size().width())
        super().resizeEvent(event)


class VitreAdaptiveContainer(QWidget, VitreResponsiveMixin, VitreElementMixin):
    """
    Layout container that automatically adapts its layout orientation or visibility
    of child widgets based on responsive breakpoints.
    Supports unique ID registration and querying via VitreAdaptiveContainer.getId("element_id").
    """
    breakpoint_changed = Signal(str, str)  # (old_bp, new_bp)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        auto_orientation: bool = True,
        threshold_breakpoint: Breakpoint = Breakpoint.MEDIUM,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.init_responsive()
        self._auto_orientation = auto_orientation
        self._threshold_bp = threshold_breakpoint
        self._visibility_rules: Dict[QWidget, Breakpoint] = {}

        from src.vitre_ui.surfaces.layout import VitreLayout
        self._main_layout = VitreLayout(self, orientation="horizontal")
        self._main_layout.setContentsMargins(0, 0, 0, 0)
        self._main_layout.setSpacing(8)

    def add_widget(self, widget: QWidget, stretch: int = 0, min_breakpoint: Optional[Breakpoint] = None):
        """Adds a widget to the container with optional responsive visibility threshold."""
        self._main_layout.addWidget(widget, stretch)
        if min_breakpoint:
            self._visibility_rules[widget] = min_breakpoint
            widget.setVisible(self.current_breakpoint() >= min_breakpoint)

    def on_breakpoint_changed(self, old_bp: Breakpoint, new_bp: Breakpoint):
        """Adapts child visibility and layout orientation on breakpoint changes."""
        # Update visibility rules
        for widget, min_bp in self._visibility_rules.items():
            widget.setVisible(new_bp >= min_bp)

        # Update orientation if enabled
        if self._auto_orientation:
            is_horizontal = (new_bp >= self._threshold_bp)
            target_dir = QBoxLayout.Direction.LeftToRight if is_horizontal else QBoxLayout.Direction.TopToBottom
            if self._main_layout.direction() != target_dir:
                self._main_layout.setDirection(target_dir)

        self.breakpoint_changed.emit(old_bp.value, new_bp.value)


__all__ = [
    "Breakpoint",
    "VitreBreakpoint",
    "VitreResponsiveMixin",
    "VitreResponsiveContainer",
]
