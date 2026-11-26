# -*- coding: utf-8 -*-
"""
Vitre UI - VitreLayout
Modern layout architecture for native ArtanOS applications.
Provides fluent margin/padding helpers, dynamic element ID tracking (VitreLayout.getId),
integrated VitreSpacer instantiation, and recursive child widget lifecycle management.
"""

from typing import Optional, Union, Tuple, List, Any
from PySide6.QtWidgets import (
    QWidget,
    QLayout,
    QBoxLayout,
    QHBoxLayout,
    QVBoxLayout,
    QGridLayout,
    QStackedLayout,
    QStackedWidget,
)
from PySide6.QtCore import Qt

from src.vitre_ui.core.element import VitreElementMixin


class _VitreLayoutMixin(VitreElementMixin):
    """
    Common mixin providing enhanced layout manipulation methods and VitreElementMixin
    ID integration to all Vitre layout classes.
    """

    _is_vitre_layout: bool = True

    def set_margins(
        self,
        left: Union[int, Tuple[int, int, int, int]],
        top: Optional[int] = None,
        right: Optional[int] = None,
        bottom: Optional[int] = None,
    ):
        """
        Sets content margins with flexible signatures:
        - `set_margins(12)` -> 12px on all 4 edges
        - `set_margins(12, 8)` -> 12px horizontal, 8px vertical
        - `set_margins(10, 8, 10, 8)` -> left, top, right, bottom
        - `set_margins((10, 8, 10, 8))` -> 4-tuple
        """
        if isinstance(left, (tuple, list)):
            if len(left) == 4:
                l, t, r, b = left
            elif len(left) == 2:
                l, t, r, b = left[0], left[1], left[0], left[1]
            elif len(left) == 1:
                l = t = r = b = left[0]
            else:
                l = t = r = b = 0
        elif top is None:
            # Single value: all 4 sides
            l = t = r = b = int(left)
        elif right is None:
            # Two values: horizontal (left), vertical (top)
            l = r = int(left)
            t = b = int(top)
        else:
            # 4 values
            l = int(left)
            t = int(top)
            r = int(right) if right is not None else int(left)
            b = int(bottom) if bottom is not None else int(top)

        self.setContentsMargins(l, t, r, b)
        return self

    def set_padding(self, *args, **kwargs):
        """Web/CSS alias for set_margins."""
        return self.set_margins(*args, **kwargs)

    def set_spacing(self, spacing: int):
        """Sets the spacing between elements in this layout."""
        self.setSpacing(int(spacing))
        return self

    def add_widget(self, widget: QWidget, stretch: int = 0, alignment: Qt.AlignmentFlag = Qt.AlignmentFlag(0)) -> QWidget:
        """Fluent helper for adding a widget to the layout."""
        self.addWidget(widget, stretch, alignment)
        return widget

    def add_layout(self, layout: QLayout, stretch: int = 0) -> QLayout:
        """Fluent helper for adding a sub-layout."""
        self.addLayout(layout, stretch)
        return layout

    def add_spacer(
        self,
        width: Optional[int] = None,
        height: Optional[int] = None,
        size: Optional[int] = None,
        stretch: int = 1,
        line: bool = False,
        id: Optional[str] = None,
    ) -> Any:
        """
        Creates and appends a VitreSpacer to this layout.
        Returns the created VitreSpacer instance.
        """
        from src.vitre_ui.controls.spacer import VitreSpacer

        spacer = VitreSpacer(
            width=width,
            height=height,
            size=size,
            stretch=stretch,
            line=line,
            id=id,
        )
        self.addWidget(spacer, stretch)
        return spacer

    def add_stretch(self, stretch: int = 1):
        """Adds a stretch spacer item to the layout."""
        self.addStretch(stretch)
        return self

    def clear_widgets(self) -> None:
        """
        Safely clears and deletes all child widgets and sub-layouts in this layout.
        Prevents orphaned Qt handles and memory leaks.
        """
        while self.count() > 0:
            item = self.takeAt(0)
            if item is None:
                continue
            w = item.widget()
            if w is not None:
                w.deleteLater()
            sub_layout = item.layout()
            if sub_layout is not None:
                if hasattr(sub_layout, "clear_widgets"):
                    sub_layout.clear_widgets()
                sub_layout.deleteLater()

    @property
    def widgets(self) -> List[QWidget]:
        """Returns a list of all immediate child QWidgets inside this layout."""
        result = []
        for i in range(self.count()):
            item = self.itemAt(i)
            if item is not None and item.widget() is not None:
                result.append(item.widget())
        return result


class VitreLayout(QBoxLayout, _VitreLayoutMixin):
    """
    Unified Vitre Layout manager.
    Can be configured as horizontal or vertical upon creation, or instantiated
    via convenient factory methods (VitreLayout.horizontal, VitreLayout.vertical).
    Subclasses QBoxLayout for 100% native Qt layout interoperability.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        orientation: Union[str, Qt.Orientation] = "vertical",
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ):
        if orientation in ("horizontal", "h", Qt.Orientation.Horizontal):
            direction = QBoxLayout.Direction.LeftToRight
        else:
            direction = QBoxLayout.Direction.TopToBottom

        super().__init__(direction, parent)
        self.init_element(id)

        if spacing is not None:
            self.set_spacing(spacing)
        if margins is not None:
            self.set_margins(margins)

    @classmethod
    def horizontal(
        cls,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ) -> "VitreRow":
        """Factory creating a horizontal Vitre layout (VitreRow)."""
        return VitreRow(parent, spacing=spacing, margins=margins, id=id)

    @classmethod
    def vertical(
        cls,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ) -> "VitreColumn":
        """Factory creating a vertical Vitre layout (VitreColumn)."""
        return VitreColumn(parent, spacing=spacing, margins=margins, id=id)

    @classmethod
    def row(
        cls,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ) -> "VitreRow":
        """Semantic alias creating a horizontal Vitre layout (VitreRow)."""
        return cls.horizontal(parent, spacing=spacing, margins=margins, id=id)

    @classmethod
    def column(
        cls,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ) -> "VitreColumn":
        """Semantic alias creating a vertical Vitre layout (VitreColumn)."""
        return cls.vertical(parent, spacing=spacing, margins=margins, id=id)

    @classmethod
    def grid(
        cls,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ) -> "VitreGrid":
        """Factory creating a Vitre grid layout (VitreGrid)."""
        return VitreGrid(parent, spacing=spacing, margins=margins, id=id)

    @classmethod
    def stacked(
        cls,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
    ) -> "VitreStack":
        """Factory creating a Vitre stacked layout (VitreStack)."""
        return VitreStack(parent, id=id)


class VitreRow(VitreLayout):
    """
    Horizontal Vitre Layout container (Row).
    Modern semantic horizontal layout with fluid margin/spacing methods
    and VitreElementMixin ID support. Replaces legacy QHBoxLayout.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ):
        super().__init__(
            parent=parent,
            orientation="horizontal",
            spacing=spacing,
            margins=margins,
            id=id,
        )


class VitreColumn(VitreLayout):
    """
    Vertical Vitre Layout container (Column).
    Modern semantic vertical layout with fluid margin/spacing methods
    and VitreElementMixin ID support. Replaces legacy QVBoxLayout.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ):
        super().__init__(
            parent=parent,
            orientation="vertical",
            spacing=spacing,
            margins=margins,
            id=id,
        )


class VitreGrid(QGridLayout, _VitreLayoutMixin):
    """
    Grid Vitre Layout container (Grid).
    Subclasses QGridLayout with fluid margin/spacing methods and VitreElementMixin ID support.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        spacing: Optional[int] = None,
        margins: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        id: Optional[str] = None,
    ):
        super().__init__(parent)
        self.init_element(id)
        if spacing is not None:
            self.set_spacing(spacing)
        if margins is not None:
            self.set_margins(margins)


class VitreStack(QStackedLayout, _VitreLayoutMixin):
    """
    Stacked Vitre Layout container (Stack).
    Subclasses QStackedLayout with VitreElementMixin ID support.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
    ):
        super().__init__(parent)
        self.init_element(id)


class VitreViewStack(QStackedWidget, VitreElementMixin):
    """
    Multi-page view container widget (VitreViewStack).
    Subclasses QStackedWidget with fluent page helpers and VitreElementMixin ID support.
    Replaces raw QStackedWidget in Vitre applications and wizards.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
    ):
        super().__init__(parent)
        self.init_element(id)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def add_page(self, widget: QWidget) -> int:
        """Adds a page widget to the view stack and returns its index."""
        return self.addWidget(widget)

    def set_current_index(self, index: int):
        """Switches the visible page by index."""
        self.setCurrentIndex(index)
        return self

    def current_index(self) -> int:
        """Returns the active page index."""
        return self.currentIndex()


# Backward compatibility aliases for transition from legacy Qt naming:
VitreGridLayout = VitreGrid
VitreStackedLayout = VitreStack

__all__ = [
    "VitreLayout",
    "VitreRow",
    "VitreColumn",
    "VitreGrid",
    "VitreStack",
    "VitreViewStack",
    "VitreGridLayout",
    "VitreStackedLayout",
]
