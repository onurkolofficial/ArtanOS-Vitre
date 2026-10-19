# -*- coding: utf-8 -*-
"""
Vitre UI - VitreList & VitreListItem
Universal frosted acrylic list view component inspired by modern mobile / desktop
adapter patterns (such as Android ListView / RecyclerView).

Features:
- Dynamic data binding (set_items, add_item, insert_item, remove_item, clear)
- Custom item appearance through item_builder delegate (or default VitreListItem)
- Clickable / actionable items emitting item_clicked(item, index)
- Built-in centered expanding empty state view with customizable icon & text
- Kinetic drag scrolling via enable_drag_scroll
- Full theme & palette synchronization across all list item cards
"""

from typing import Optional, List, Any, Callable, Iterable, Tuple
from PySide6.QtCore import Qt, Signal, QObject, QEvent, QPoint
from PySide6.QtWidgets import (
    QFrame, QWidget, QLabel,
    QScrollArea, QSizePolicy
)
from PySide6.QtGui import QCursor, QMouseEvent

from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette, ThemeMode
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import VitreRow, VitreColumn
from src.vitre_ui.surfaces.card import VitreCard
from src.vitre_ui.controls.badge import VitreBadge
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.scroll import enable_drag_scroll
from src.vitre_ui.controls.scrollbar import VitreScrollBar, apply_vitre_scrollbar_style


class _ListItemEventFilter(QObject):
    """
    Event filter for capturing click events on custom widgets that do not have
    a native 'clicked' signal.
    """
    def __init__(self, callback: Callable[[], None], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.callback = callback
        self._press_pos: Optional[QPoint] = None

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.MouseButtonPress:
            if isinstance(event, QMouseEvent) and event.button() == Qt.LeftButton:
                pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                self._press_pos = pos
        elif event.type() == QEvent.MouseButtonRelease:
            if isinstance(event, QMouseEvent) and event.button() == Qt.LeftButton:
                if self._press_pos is not None:
                    pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                    diff = (pos - self._press_pos).manhattanLength()
                    self._press_pos = None
                    if diff < 8 and watched.rect().contains(pos):
                        self.callback()
        return super().eventFilter(watched, event)


class VitreListItem(VitreCard):
    """
    Default interactive frosted glass row item card for VitreList.
    Displays title, subtitle, optional leading icon, and trailing badge / timestamp.
    """

    def __init__(
        self,
        item: Any,
        parent: Optional[QWidget] = None,
        is_dark: bool = True,
        radius: float = 8.0,
        hoverable: bool = True,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent=parent, hoverable=hoverable, radius=radius, id=id, **kwargs)
        self.item = item
        self._is_dark = is_dark
        if not self._id:
            self.setObjectName("vitreListItemCard")

        self._init_ui()
        self.apply_theme(self._is_dark)

    def _init_ui(self):
        self.main_layout = VitreRow(self)
        self.main_layout.setContentsMargins(12, 10, 12, 10)
        self.main_layout.setSpacing(10)

        # Parse item data
        title_text, subtitle_text, icon_name, badge_text, meta_text = self._extract_item_data(self.item)

        # 1. Leading Icon
        self.icon_lbl = None
        if icon_name:
            self.icon_lbl = QLabel(self)
            self.icon_lbl.setObjectName("vitreListItemIcon")
            self.icon_lbl.setFixedSize(20, 20)
            self.icon_lbl.setAlignment(Qt.AlignCenter)
            self.main_layout.addWidget(self.icon_lbl)

        # 2. Text Column (Title + Subtitle)
        self.text_col = VitreColumn()
        self.text_col.setContentsMargins(0, 0, 0, 0)
        self.text_col.setSpacing(2)

        self.title_lbl = QLabel(title_text, self)
        self.title_lbl.setObjectName("vitreListItemTitle")
        self.title_lbl.setTextFormat(Qt.PlainText)
        self.text_col.addWidget(self.title_lbl)

        self.subtitle_lbl = None
        if subtitle_text:
            self.subtitle_lbl = QLabel(subtitle_text, self)
            self.subtitle_lbl.setObjectName("vitreListItemSubtitle")
            self.subtitle_lbl.setTextFormat(Qt.PlainText)
            self.subtitle_lbl.setWordWrap(True)
            self.text_col.addWidget(self.subtitle_lbl)

        self.main_layout.addLayout(self.text_col, 1)

        # 3. Trailing Meta / Badge
        self.meta_lbl = None
        if meta_text:
            self.meta_lbl = QLabel(meta_text, self)
            self.meta_lbl.setObjectName("vitreListItemMeta")
            self.main_layout.addWidget(self.meta_lbl, 0, Qt.AlignVCenter)

        self.badge = None
        if badge_text:
            self.badge = VitreBadge(badge_text, variant="secondary", parent=self)
            self.badge.setFixedHeight(20)
            self.main_layout.addWidget(self.badge, 0, Qt.AlignVCenter)

    def _extract_item_data(self, item: Any) -> Tuple[str, str, str, str, str]:
        """Extracts display fields from various data structures (str, dict, object)."""
        if isinstance(item, str):
            return item, "", "", "", ""

        if isinstance(item, dict):
            title = str(item.get("title") or item.get("text") or item.get("name") or item.get("expression") or "")
            subtitle = str(item.get("subtitle") or item.get("description") or item.get("desc") or item.get("result") or "")
            icon = str(item.get("icon") or "")
            badge = str(item.get("badge") or item.get("mode") or "")
            meta = str(item.get("meta") or item.get("timestamp") or item.get("time") or "")
            return title, subtitle, icon, badge, meta

        # Generic Python object with attributes
        title = str(getattr(item, "title", getattr(item, "name", str(item))))
        subtitle = str(getattr(item, "subtitle", getattr(item, "description", "")))
        icon = str(getattr(item, "icon", ""))
        badge = str(getattr(item, "badge", ""))
        meta = str(getattr(item, "meta", getattr(item, "timestamp", "")))
        return title, subtitle, icon, badge, meta

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self._is_dark = palette.is_dark
        self.setStyleSheet(f"""
            QLabel#vitreListItemTitle {{
                color: {palette.text_primary};
                font-size: 13px;
                font-weight: 600;
            }}
            QLabel#vitreListItemSubtitle {{
                color: {palette.text_secondary};
                font-size: 11px;
                font-weight: 400;
            }}
            QLabel#vitreListItemMeta {{
                color: {palette.text_muted};
                font-size: 11px;
                font-weight: 500;
            }}
        """)

    def apply_theme(self, is_dark: bool):
        self._is_dark = is_dark
        pal = VitreTheme.palette(is_dark=is_dark)
        self.apply_palette(pal)


class VitreList(QFrame, VitreElementMixin):
    """
    Universal Vitre UI List component inspired by Android ListView / Adapter pattern.
    Manages data items, custom item widget builders, click interactions, kinetic scrolling,
    and centered empty state views.
    Supports unique ID registration and querying via VitreList.getId("element_id").
    """

    item_clicked = Signal(object, int)          # (item, index)
    item_double_clicked = Signal(object, int)   # (item, index)
    items_changed = Signal(list)                # (all_items)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        items: Optional[Iterable[Any]] = None,
        item_builder: Optional[Callable[[Any, int, QWidget], QWidget]] = None,
        empty_text: str = "",
        empty_icon: str = "history",
        spacing: int = 6,
        margins: Tuple[int, int, int, int] = (2, 4, 2, 4),
        scrollbar_thickness: int = 8,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        if not self._id:
            self.setObjectName("vitreList")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._items: List[Any] = []
        self._item_widgets: List[QWidget] = []
        self._item_builder: Optional[Callable[[Any, int, QWidget], QWidget]] = item_builder
        self._empty_text: str = empty_text
        self._empty_icon_name: str = empty_icon
        self._spacing: int = spacing
        self._margins: Tuple[int, int, int, int] = margins
        self._scrollbar_thickness: int = int(scrollbar_thickness)
        self._is_dark: bool = True

        self._init_ui()

        # Connect theme subscription
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

        if items:
            self.set_items(items)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self):
        root_layout = VitreColumn(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Scroll Area
        self._scroll_area = QScrollArea(self)
        self._scroll_area.setObjectName("vitreListScrollArea")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll_area.setFrameShape(QFrame.NoFrame)
        self._scroll_area.setStyleSheet("background: transparent; border: none;")

        # Custom Vitre modern frosted scrollbars
        self._v_scrollbar = VitreScrollBar(
            Qt.Vertical, parent=self._scroll_area, is_dark=self._is_dark, thickness=self._scrollbar_thickness
        )
        self._scroll_area.setVerticalScrollBar(self._v_scrollbar)
        self._h_scrollbar = VitreScrollBar(
            Qt.Horizontal, parent=self._scroll_area, is_dark=self._is_dark, thickness=self._scrollbar_thickness
        )
        self._scroll_area.setHorizontalScrollBar(self._h_scrollbar)
        apply_vitre_scrollbar_style(self._scroll_area, is_dark=self._is_dark, thickness=self._scrollbar_thickness)

        # Enable smooth kinetic drag scrolling
        enable_drag_scroll(self._scroll_area)

        # 2. Content Container
        self._list_container = QWidget(self._scroll_area)
        self._list_container.setObjectName("vitreListContainer")
        self._list_container.setStyleSheet("background: transparent;")

        self._list_layout = VitreColumn(self._list_container)
        self._list_layout.setContentsMargins(*self._margins)
        self._list_layout.setSpacing(self._spacing)
        self._list_layout.setAlignment(Qt.AlignTop)

        # 3. Empty State View
        self._empty_container = QWidget(self._list_container)
        self._empty_container.setObjectName("vitreListEmptyWidget")
        self._empty_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        empty_layout = VitreColumn(self._empty_container)
        empty_layout.setContentsMargins(16, 40, 16, 40)
        empty_layout.setSpacing(10)
        empty_layout.addStretch(1)

        self._empty_icon_lbl = QLabel(self._empty_container)
        self._empty_icon_lbl.setObjectName("vitreListEmptyIcon")
        self._empty_icon_lbl.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(self._empty_icon_lbl)

        self._empty_text_lbl = QLabel(self._empty_text, self._empty_container)
        self._empty_text_lbl.setObjectName("vitreListEmptyLabel")
        self._empty_text_lbl.setAlignment(Qt.AlignCenter)
        self._empty_text_lbl.setWordWrap(True)
        self._empty_text_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._empty_text_lbl.setMinimumHeight(44)
        empty_layout.addWidget(self._empty_text_lbl)

        empty_layout.addStretch(1)

        self._list_layout.addWidget(self._empty_container, 1)
        self._scroll_area.setWidget(self._list_container)
        root_layout.addWidget(self._scroll_area, 1)

        self._update_empty_state()

    # -------------------------------------------------------------------------
    # Data Management (Android ListView Style)
    # -------------------------------------------------------------------------
    def set_items(self, items: Iterable[Any]):
        """
        Populates the list with a new dataset. Rebuilds row widgets and updates empty state.
        """
        self._items = list(items) if items is not None else []
        self._rebuild_widgets()
        self.items_changed.emit(self._items)

    def get_items(self) -> List[Any]:
        """Returns a shallow copy of the current data items."""
        return list(self._items)

    def add_item(self, item: Any):
        """Appends a new data item to the end of the list."""
        if self._list_layout.count() > 0:
            last_item = self._list_layout.itemAt(self._list_layout.count() - 1)
            if last_item and last_item.widget() is None:
                self._list_layout.takeAt(self._list_layout.count() - 1)

        index = len(self._items)
        self._items.append(item)
        widget = self._create_item_widget(item, index)
        self._item_widgets.append(widget)
        self._list_layout.addWidget(widget)

        self._list_layout.addStretch(1)
        self._update_empty_state()
        self.items_changed.emit(self._items)

    def insert_item(self, index: int, item: Any):
        """Inserts a new data item at a specific index."""
        index = max(0, min(index, len(self._items)))
        self._items.insert(index, item)
        self._rebuild_widgets()
        self.items_changed.emit(self._items)

    def remove_at(self, index: int) -> Optional[Any]:
        """Removes the item at the specified index."""
        if 0 <= index < len(self._items):
            removed = self._items.pop(index)
            self._rebuild_widgets()
            self.items_changed.emit(self._items)
            return removed
        return None

    def remove_item(self, item: Any) -> bool:
        """Removes the first occurrence of item if present."""
        if item in self._items:
            self._items.remove(item)
            self._rebuild_widgets()
            self.items_changed.emit(self._items)
            return True
        return False

    def clear(self):
        """Removes all items from the list."""
        self._items.clear()
        self._rebuild_widgets()
        self.items_changed.emit(self._items)

    def count(self) -> int:
        """Returns the number of items in the list."""
        return len(self._items)

    def __len__(self) -> int:
        return len(self._items)

    def item_at(self, index: int) -> Optional[Any]:
        """Returns the data item at the given index."""
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def widget_at(self, index: int) -> Optional[QWidget]:
        """Returns the rendered QWidget at the given index."""
        if 0 <= index < len(self._item_widgets):
            return self._item_widgets[index]
        return None

    # -------------------------------------------------------------------------
    # Custom Item Builder (Adapter Delegate)
    # -------------------------------------------------------------------------
    def set_item_builder(self, builder: Optional[Callable[[Any, int, QWidget], QWidget]]):
        """
        Sets a custom item view factory (analogous to Android ListView Adapter getView).
        Signature: (item: Any, index: int, parent: QWidget) -> QWidget
        """
        self._item_builder = builder
        self._rebuild_widgets()

    def refresh(self):
        """Re-renders existing items using the active item builder."""
        self._rebuild_widgets()

    def _create_item_widget(self, item: Any, index: int) -> QWidget:
        """Creates and wires click handling for a single item widget."""
        if self._item_builder is not None:
            widget = self._item_builder(item, index, self._list_container)
        else:
            widget = VitreListItem(item, parent=self._list_container, is_dark=self._is_dark)

        # Wire click dispatching
        self._wire_item_click(widget, item, index)
        return widget

    def _wire_item_click(self, widget: QWidget, item: Any, index: int):
        """Attaches click listeners using signal or fallback event filter."""
        # 1. Native clicked signal (e.g. VitreCard, VitreButton)
        if hasattr(widget, "clicked") and isinstance(getattr(widget, "clicked"), Signal):
            widget.clicked.connect(lambda it=item, idx=index: self._on_item_clicked(it, idx))
        else:
            # 2. Universal mouse release event filter
            evt_filter = _ListItemEventFilter(
                callback=lambda it=item, idx=index: self._on_item_clicked(it, idx),
                parent=widget
            )
            widget.installEventFilter(evt_filter)
            widget.setCursor(QCursor(Qt.PointingHandCursor))

    def _on_item_clicked(self, item: Any, index: int):
        """Internal callback when an item is tapped."""
        self.item_clicked.emit(item, index)

    def _rebuild_widgets(self):
        """Destroys existing item cards and rebuilds from self._items."""
        for i in reversed(range(self._list_layout.count())):
            item = self._list_layout.itemAt(i)
            if item is None:
                continue
            w = item.widget()
            if w == self._empty_container:
                continue
            taken = self._list_layout.takeAt(i)
            if taken and taken.widget():
                taken.widget().deleteLater()

        self._item_widgets.clear()

        for idx, item in enumerate(self._items):
            w = self._create_item_widget(item, idx)
            self._item_widgets.append(w)
            self._list_layout.addWidget(w)

        if self._items:
            self._list_layout.addStretch(1)

        self._update_empty_state()
        self._apply_theme_to_children()

    # -------------------------------------------------------------------------
    # Empty State View Management
    # -------------------------------------------------------------------------
    def set_empty_text(self, text: str, icon_name: str = "history"):
        """Configures the empty state message and icon."""
        self._empty_text = text
        self._empty_icon_name = icon_name
        self._empty_text_lbl.setText(text)
        self._update_empty_icon()

    def set_empty_widget(self, widget: QWidget):
        """Replaces the default empty container with a completely custom empty view."""
        if self._empty_container:
            self._list_layout.removeWidget(self._empty_container)
            self._empty_container.deleteLater()

        self._empty_container = widget
        self._empty_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._list_layout.insertWidget(0, self._empty_container, 1)
        self._update_empty_state()

    @property
    def empty_widget(self) -> QWidget:
        """Returns the active empty state container widget."""
        return self._empty_container

    def _update_empty_state(self):
        has_items = bool(self._items)
        if self._empty_container:
            self._empty_container.setVisible(not has_items)

    def _update_empty_icon(self):
        if hasattr(self, "_empty_icon_lbl") and self._empty_icon_lbl:
            icon_color = "#64748b" if self._is_dark else "#94a3b8"
            self._empty_icon_lbl.setPixmap(SvgIconHelper.pixmap(self._empty_icon_name, icon_color, 32))

    # -------------------------------------------------------------------------
    # Layout & Scrolling Helpers
    # -------------------------------------------------------------------------
    def set_spacing(self, spacing: int):
        self._spacing = spacing
        self._list_layout.setSpacing(spacing)

    def set_content_margins(self, left: int, top: int, right: int, bottom: int):
        self._margins = (left, top, right, bottom)
        self._list_layout.setContentsMargins(left, top, right, bottom)

    def scroll_to_bottom(self):
        bar = self._scroll_area.verticalScrollBar()
        bar.setValue(bar.maximum())

    def scroll_to_top(self):
        bar = self._scroll_area.verticalScrollBar()
        bar.setValue(bar.minimum())

    def scroll_to_item(self, index: int):
        w = self.widget_at(index)
        if w:
            self._scroll_area.ensureWidgetVisible(w)

    # -------------------------------------------------------------------------
    # Theme & Palette Synchronization
    # -------------------------------------------------------------------------
    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self._is_dark = palette.is_dark
        self._update_empty_icon()

        if hasattr(self, "_v_scrollbar") and self._v_scrollbar:
            self._v_scrollbar.apply_palette(palette)
        if hasattr(self, "_h_scrollbar") and self._h_scrollbar:
            self._h_scrollbar.apply_palette(palette)
        if hasattr(self, "_scroll_area") and self._scroll_area:
            apply_vitre_scrollbar_style(self._scroll_area, palette=palette)

        self.setStyleSheet(f"""
            QLabel#vitreListEmptyLabel {{
                color: {palette.text_muted};
                font-size: 12px;
                font-weight: 500;
                line-height: 1.4;
                padding: 0 4px;
            }}
        """)

        self._apply_theme_to_children()

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        pal = VitreTheme.palette(is_dark=is_dark)
        self.apply_palette(pal)

    def _apply_theme_to_children(self):
        for w in self._item_widgets:
            if hasattr(w, "apply_theme") and callable(getattr(w, "apply_theme")):
                w.apply_theme(self._is_dark)
            elif hasattr(w, "set_theme") and callable(getattr(w, "set_theme")):
                w.set_theme(self._is_dark)
            elif hasattr(w, "apply_palette") and callable(getattr(w, "apply_palette")) and hasattr(self, "_palette"):
                w.apply_palette(self._palette)


# Backward compatibility and standard naming aliases
VitreList = VitreList
VitreListItem = VitreListItem
