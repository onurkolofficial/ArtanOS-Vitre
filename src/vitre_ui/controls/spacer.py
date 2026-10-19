# -*- coding: utf-8 -*-
"""
Vitre UI - VitreSpacer
Flexible spacing and layout distribution component for Vitre UI.
Enables clean visual gaps, fluid stretchers, and structural spacing between elements:
[ELEMENT_1] [ELEMENT_2] ------[SPACER]------ [ELEMENT_3]
"""

from typing import Optional
from PySide6.QtWidgets import QWidget, QSizePolicy
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPainter, QPen

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import theme
from src.vitre_ui.core.colors import Colors


class VitreSpacer(QWidget, VitreElementMixin):
    """
    Layout spacing component.
    Can operate as an expanding stretch spacer (default) or a fixed-dimension spacer block.
    Integrates directly with VitreElementMixin for unique ID tracking:
    `VitreSpacer.getId("element_id")`
    """

    def __init__(
        self,
        width: Optional[int] = None,
        height: Optional[int] = None,
        size: Optional[int] = None,
        orientation: Optional[str] = None,
        stretch: int = 1,
        line: bool = False,
        id: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.init_element(id)

        self._width = width
        self._height = height
        self._size = size
        self._orientation = orientation
        self._stretch = stretch
        self._line = line

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._apply_size_policy()

    def _apply_size_policy(self) -> None:
        """Configures Qt size policy and fixed dimension constraints based on properties."""
        w = self._width if self._width is not None else self._size
        h = self._height if self._height is not None else self._size

        if self._orientation == "horizontal":
            h_policy = QSizePolicy.Policy.Fixed if w is not None else QSizePolicy.Policy.Expanding
            v_policy = QSizePolicy.Policy.Minimum
        elif self._orientation == "vertical":
            h_policy = QSizePolicy.Policy.Minimum
            v_policy = QSizePolicy.Policy.Fixed if h is not None else QSizePolicy.Policy.Expanding
        else:
            h_policy = QSizePolicy.Policy.Fixed if w is not None else QSizePolicy.Policy.Expanding
            v_policy = QSizePolicy.Policy.Fixed if h is not None else QSizePolicy.Policy.Expanding

        self.setSizePolicy(h_policy, v_policy)

        if w is not None:
            self.setFixedWidth(int(w))
        if h is not None:
            self.setFixedHeight(int(h))

    def set_size(self, width: Optional[int] = None, height: Optional[int] = None):
        """Dynamically updates the width and/or height constraints of the spacer."""
        self._width = width
        self._height = height
        self._apply_size_policy()
        return self

    @property
    def stretch_factor(self) -> int:
        """Returns the stretch factor configured for this spacer."""
        return self._stretch

    @property
    def width_val(self) -> Optional[int]:
        """Returns the fixed width constraint, or None if fluid."""
        return self._width

    @property
    def height_val(self) -> Optional[int]:
        """Returns the fixed height constraint, or None if fluid."""
        return self._height

    @property
    def has_line(self) -> bool:
        """Returns True if a divider line is enabled."""
        return self._line

    def sizeHint(self) -> QSize:
        """Returns the preferred size hint for this spacer."""
        w = self._width if self._width is not None else (self._size or 0)
        h = self._height if self._height is not None else (self._size or 0)
        return QSize(int(w), int(h))

    def paintEvent(self, event):
        """Paints an optional delicate hairline divider if line=True is specified."""
        if not self._line:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(Colors.to_qcolor(theme.border), 1.0)
        painter.setPen(pen)

        if self.width() >= self.height():
            mid_y = self.height() // 2
            painter.drawLine(0, mid_y, self.width(), mid_y)
        else:
            mid_x = self.width() // 2
            painter.drawLine(mid_x, 0, mid_x, self.height())
        painter.end()

    # Factory Helpers
    @classmethod
    def horizontal(
        cls,
        width: Optional[int] = None,
        id: Optional[str] = None,
        parent: Optional[QWidget] = None,
        line: bool = False,
    ) -> "VitreSpacer":
        """Creates a dedicated horizontal spacer (fixed width or expanding horizontally)."""
        return cls(
            width=width,
            height=0 if width is not None else None,
            orientation="horizontal",
            line=line,
            id=id,
            parent=parent,
        )

    @classmethod
    def vertical(
        cls,
        height: Optional[int] = None,
        id: Optional[str] = None,
        parent: Optional[QWidget] = None,
        line: bool = False,
    ) -> "VitreSpacer":
        """Creates a dedicated vertical spacer (fixed height or expanding vertically)."""
        return cls(
            width=0 if height is not None else None,
            height=height,
            orientation="vertical",
            line=line,
            id=id,
            parent=parent,
        )

    @classmethod
    def stretch(
        cls,
        stretch: int = 1,
        id: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> "VitreSpacer":
        """Creates an expanding stretch spacer."""
        return cls(stretch=stretch, id=id, parent=parent)

    @classmethod
    def fixed(
        cls,
        width: int,
        height: int,
        id: Optional[str] = None,
        parent: Optional[QWidget] = None,
        line: bool = False,
    ) -> "VitreSpacer":
        """Creates a spacer with fixed width and height dimensions."""
        return cls(width=width, height=height, line=line, id=id, parent=parent)


__all__ = ["VitreSpacer"]
