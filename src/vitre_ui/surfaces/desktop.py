# -*- coding: utf-8 -*-
"""
Vitre UI - Desktop Surfaces & Controls (VitreDesktopSurface, VitreDesktopShortcut, VitreRubberBand)
Foundation components for desktop canvas layout, grid geometry calculations,
theme-reactive desktop shortcuts with acrylic selection feedback, and frosted rubberband selection.
"""

from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QToolButton, QRubberBand, QApplication,
    QSizePolicy, QToolTip,
)
from PySide6.QtCore import (
    Qt, QSize, Signal, QRect, QRectF, QPoint, QEvent,
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush, QGuiApplication,
)

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme as current_theme, VitreTheme
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.input import VitreInput


class VitreRubberBand(QRubberBand, VitreElementMixin):
    """
    Modern theme-reactive frosted glass rubber band selection rectangle.
    Displays an acrylic accent border and translucent tinted backdrop.
    """

    def __init__(self, shape=QRubberBand.Rectangle, parent: Optional[QWidget] = None, theme=None, id: Optional[str] = None, **kwargs):
        super().__init__(shape, parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.update_style()

    def update_style(self):
        accent = getattr(self.theme, "accent", "#3b82f6") if self.theme else "#3b82f6"
        self.setStyleSheet(f"""
            QRubberBand {{
                border: 1.5px solid {accent};
                background-color: rgba(59, 130, 246, 0.22);
                border-radius: 4px;
            }}
        """)


class VitreDesktopShortcut(QToolButton, VitreElementMixin):
    """
    Vitre UI desktop icon shortcut component.
    Features:
    - Dynamic icon size scaling (small 36px, medium 44px, large 56px)
    - Acrylic frosted glass hover, active, and selected states with rounded corners
    - Integrated VitreInput inline rename editor
    - Word-wrapping and multiline label expansion
    - Theme reactivity and custom SVG rendering
    """

    def __init__(
        self,
        name: str = "",
        icon_name: str = "app",
        parent: Optional[QWidget] = None,
        theme=None,
        layer=None,
        id: Optional[str] = None,
        file_path: Optional[Path] = None,
        is_special: bool = False,
        special_id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.layer = layer
        self.icon_name = icon_name
        self.raw_name = name
        self.file_path = Path(file_path) if file_path else None
        self.is_special = is_special
        self.special_id = special_id
        self.base_w = 88
        self.base_h = 82
        self.icon_size = 44

        self.setObjectName("desktopShortcut")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        super().setText(name)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.StrongFocus)

        self._is_renaming = False
        self._is_cut = False
        self._is_dragging_item = False

        # Integrated Vitre UI Inline Rename Editor
        self.name_edit = VitreInput(parent=self, clear_button=False)
        self.name_edit.setObjectName("desktopShortcutEdit")
        self.name_edit.setAlignment(Qt.AlignCenter)
        self.name_edit.setClearButtonEnabled(False)
        self.name_edit.hide()
        self.name_edit.installEventFilter(self)

        self.set_icon_size(self.icon_size)

    def text(self) -> str:
        return getattr(self, "raw_name", "") or super().text()

    def setText(self, text: str):
        self.raw_name = text
        super().setText(text)
        self._update_display_mode()

    def set_icon_size(self, size: int):
        """Dynamically scales icon, button dimensions, font size, and geometry."""
        self.icon_size = size
        if size <= 36:
            self.base_w, self.base_h = 76, 72
        elif size >= 56:
            self.base_w, self.base_h = 104, 96
        else:
            self.base_w, self.base_h = 88, 82

        self.setIconSize(QSize(size, size))
        self.setFixedSize(self.base_w, self.base_h)
        if hasattr(self, "name_edit"):
            icon_y = 6
            text_top = icon_y + size + 4
            self.name_edit.setGeometry(2, text_top, max(10, self.base_w - 4), 26)
        self.update_theme()
        self.update_icon()
        self._update_display_mode()

    def _is_focused(self) -> bool:
        return (self.property("selected") is True) or self.hasFocus()

    def _update_display_mode(self):
        is_foc = self._is_focused()
        if is_foc:
            self.raise_()
            font_px = 11 if self.icon_size <= 36 else (13 if self.icon_size >= 56 else 12)
            font = QFont(self.font())
            font.setPixelSize(font_px)
            font.setBold(True)
            fm = QFontMetrics(font)
            text_w = max(40, self.base_w - 8)
            raw = self.raw_name or ""
            words = raw.split()
            has_long_word = any(fm.horizontalAdvance(w) > text_w for w in words)
            flags = (Qt.TextWordWrap | Qt.TextWrapAnywhere | Qt.AlignHCenter) if has_long_word else (Qt.TextWordWrap | Qt.AlignHCenter)
            text_rect = fm.boundingRect(QRect(0, 0, text_w, 1000), flags, raw)
            icon_y = 6
            text_top = icon_y + self.icon_size + 4
            needed_h = max(self.base_h, text_top + text_rect.height() + 8)
            if self.height() != needed_h or self.width() != self.base_w:
                self.setFixedSize(self.base_w, needed_h)
            super().setText(raw)
        else:
            if self.height() != self.base_h or self.width() != self.base_w:
                self.setFixedSize(self.base_w, self.base_h)
            raw = self.raw_name or ""
            font_px = 11 if self.icon_size <= 36 else (13 if self.icon_size >= 56 else 12)
            font = QFont(self.font())
            font.setPixelSize(font_px)
            fm = QFontMetrics(font)
            text_w = max(40, self.base_w - 8)
            elided = fm.elidedText(raw, Qt.ElideRight, text_w)
            super().setText(elided)

    def update_icon(self):
        pass

    def update_theme(self):
        pass

    def set_selected(self, selected: bool):
        if self.property("selected") != selected:
            self.setProperty("selected", selected)
            self.style().unpolish(self)
            self.style().polish(self)
            self._update_display_mode()
            self.update()

    def is_selected(self) -> bool:
        return bool(self.property("selected"))


class VitreDesktopSurface(QWidget, VitreElementMixin):
    """
    Vitre UI desktop canvas and shortcuts layout surface.
    Features:
    - Dynamic responsive grid geometry calculations:
      - Symmetrical 16px top spacing in single bottom panel mode
      - Dynamic top reserve accommodation when a top panel is present
      - Clamped column/row cell mathematics
    - Automatic nearest free cell placement
    - Grid snapping layout engine
    - Acrylic rubber band selection box integration
    - Theme reactivity
    """

    GRID_START_X = 16
    GRID_START_Y = 60
    GRID_CELL_W = 96
    GRID_CELL_H = 92

    def __init__(self, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.setObjectName("vitre_desktop_surface")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)

        self.buttons: List[VitreDesktopShortcut] = []
        self._top_reserve: Optional[int] = None
        self._bottom_reserve: int = 64
        self._initial_placed: bool = False
        self._last_context_pos: Optional[QPoint] = None
        self._next_created_item_position: Optional[QPoint] = None
        self._pending_drop_positions: Dict[Any, QPoint] = {}

    @property
    def current_icon_size(self) -> int:
        try:
            from src.vitre_shell.core.config import config
            return int(config.get("desktop.iconSize", 44))
        except Exception:
            return 44

    @property
    def cell_width(self) -> int:
        s = self.current_icon_size
        if s <= 36:
            return 84
        elif s >= 56:
            return 114
        return self.GRID_CELL_W

    @property
    def cell_height(self) -> int:
        s = self.current_icon_size
        if s <= 36:
            return 80
        elif s >= 56:
            return 106
        return self.GRID_CELL_H

    @property
    def grid_start_y(self) -> int:
        if getattr(self, "_top_reserve", None) is not None:
            return self._top_reserve
        try:
            from src.vitre_shell.core.config import config
            panel_mode = config.get("panel.mode", "dual")
            if panel_mode not in ("dual", "top"):
                return 16
        except Exception:
            pass
        return self.GRID_START_Y

    def set_top_reserve(self, reserve: int):
        if reserve != getattr(self, "_top_reserve", None):
            self._top_reserve = reserve
            if getattr(self, "_initial_placed", False):
                self.arrange_default_grid()

    def set_bottom_reserve(self, reserve: int):
        if reserve != self._bottom_reserve:
            self._bottom_reserve = reserve
            if getattr(self, "_initial_placed", False):
                self.arrange_default_grid()

    def get_grid_cell_for_point(self, pt: QPoint) -> Tuple[int, int]:
        """
        Calculates grid cell (col, row) corresponding to a point in VitreDesktopSurface coordinates.
        Ensures the point maps to the containing cell and clamps within usable desktop area.
        """
        cw = self.cell_width
        ch = self.cell_height
        gy = self.grid_start_y
        gx = self.GRID_START_X
        btn_w = 76 if self.current_icon_size <= 36 else (104 if self.current_icon_size >= 56 else 88)
        btn_h = 72 if self.current_icon_size <= 36 else (96 if self.current_icon_size >= 56 else 82)

        avail_w = max(100, self.width())
        usable_h = max(100, self.height() - self._bottom_reserve)
        max_cols = max(1, (avail_w - gx - btn_w) // cw + 1)
        max_rows = max(1, int((usable_h - gy - btn_h) // ch) + 1) if usable_h - gy >= btn_h else 1

        col = max(0, min(max_cols - 1, int((pt.x() - gx) // cw)))
        row = max(0, min(max_rows - 1, int((pt.y() - gy) // ch)))
        return col, row

    def find_free_grid_cell(
        self,
        preferred_col: int,
        preferred_row: int,
        exclude_btn: Optional[VitreDesktopShortcut] = None,
        exclude_sid: Optional[str] = None,
    ) -> Tuple[int, int]:
        """
        Finds the nearest unoccupied grid cell (col, row) to (preferred_col, preferred_row).
        If (preferred_col, preferred_row) is already free, returns it directly.
        """
        cw = self.cell_width
        ch = self.cell_height
        gy = self.grid_start_y
        gx = self.GRID_START_X
        btn_w = 76 if self.current_icon_size <= 36 else (104 if self.current_icon_size >= 56 else 88)
        btn_h = 72 if self.current_icon_size <= 36 else (96 if self.current_icon_size >= 56 else 82)

        avail_h = 0
        if self.height() > 200:
            avail_h = self.height()
        elif self.parentWidget() and self.parentWidget().height() > 200:
            avail_h = self.parentWidget().height()
        if avail_h <= 200:
            screen = self.screen() or (QGuiApplication.primaryScreen() if QGuiApplication.instance() else None)
            avail_h = screen.geometry().height() if screen else 768

        avail_w = max(300, self.width())

        usable_h = max(100, avail_h - self._bottom_reserve)
        max_cols = max(1, (avail_w - gx - btn_w) // cw + 1)
        max_rows = max(1, int((usable_h - gy - btn_h) // ch) + 1) if usable_h - gy >= btn_h else 1

        occupied = set()
        for b in self.buttons:
            if b is not exclude_btn:
                sid = getattr(b, "text", lambda: "")()
                if hasattr(self, "_get_shortcut_id"):
                    sid = self._get_shortcut_id(b)
                if exclude_sid and sid == exclude_sid:
                    continue
                c = max(0, round((b.x() - gx) / cw))
                r = max(0, round((b.y() - gy) / ch))
                occupied.add((c, r))

        pref_c = max(0, min(max_cols - 1, preferred_col))
        pref_r = max(0, min(max_rows - 1, preferred_row))

        if (pref_c, pref_r) not in occupied:
            return pref_c, pref_r

        # Find closest unoccupied cell
        best_cell = None
        min_dist = float("inf")
        for c in range(max_cols):
            for r in range(max_rows):
                if (c, r) not in occupied:
                    dist = (c - pref_c) ** 2 + (r - pref_r) ** 2
                    if dist < min_dist:
                        min_dist = dist
                        best_cell = (c, r)

        if best_cell is not None:
            return best_cell
        return pref_c, pref_r

    def snap_buttons_to_grid(self, moved_buttons=None):
        """Snaps moved buttons to nearest grid cells avoiding collisions."""
        if not moved_buttons:
            moved_buttons = self.buttons

        cw = self.cell_width
        ch = self.cell_height
        gy = self.grid_start_y
        btn_w = 76 if self.current_icon_size <= 36 else (104 if self.current_icon_size >= 56 else 88)
        btn_h = 72 if self.current_icon_size <= 36 else (96 if self.current_icon_size >= 56 else 82)

        max_w = max(100, self.width())
        usable_h = max(100, self.height() - self._bottom_reserve)
        max_cols = max(1, (max_w - self.GRID_START_X - btn_w) // cw + 1)
        max_rows = max(1, int((usable_h - gy - btn_h) // ch) + 1) if usable_h - gy >= btn_h else 1

        occupied = {}
        for btn in self.buttons:
            if btn not in moved_buttons:
                col = max(0, round((btn.x() - self.GRID_START_X) / cw))
                row = max(0, round((btn.y() - gy) / ch))
                occupied[(col, row)] = btn

        for btn in moved_buttons:
            ideal_col = max(0, min(max_cols - 1, round((btn.x() - self.GRID_START_X) / cw)))
            ideal_row = max(0, min(max_rows - 1, round((btn.y() - gy) / ch)))

            if (ideal_col, ideal_row) not in occupied:
                occupied[(ideal_col, ideal_row)] = btn
                target_x = self.GRID_START_X + ideal_col * cw
                target_y = gy + ideal_row * ch
                btn.move(target_x, target_y)
            else:
                best_cell = None
                min_dist = float("inf")
                for c in range(max_cols):
                    for r in range(max_rows):
                        if (c, r) not in occupied:
                            dist = (c - ideal_col) ** 2 + (r - ideal_row) ** 2
                            if dist < min_dist:
                                min_dist = dist
                                best_cell = (c, r)
                if best_cell:
                    occupied[best_cell] = btn
                    target_x = self.GRID_START_X + best_cell[0] * cw
                    target_y = gy + best_cell[1] * ch
                    btn.move(target_x, target_y)
                else:
                    target_x = self.GRID_START_X + ideal_col * cw
                    target_y = gy + ideal_row * ch
                    btn.move(target_x, target_y)

        if hasattr(self, "save_shortcut_positions"):
            self.save_shortcut_positions()

    def set_pending_position(self, path_or_name, pos: QPoint):
        """Sets target position for newly added item and saves to config."""
        if not hasattr(self, "_pending_drop_positions"):
            self._pending_drop_positions = {}

        if isinstance(path_or_name, Path):
            name = path_or_name.name
            self._pending_drop_positions[path_or_name] = pos
            try:
                self._pending_drop_positions[path_or_name.resolve()] = pos
            except Exception:
                pass
            self._pending_drop_positions[name] = pos
        else:
            name = str(path_or_name)
            self._pending_drop_positions[name] = pos
            if hasattr(self, "desktop_dir"):
                self._pending_drop_positions[self.desktop_dir / name] = pos

        col, row = self.get_grid_cell_for_point(pos)
        free_col, free_row = self.find_free_grid_cell(col, row, exclude_sid=name)

        try:
            from src.vitre_shell.core.config import config
            positions = dict(config.get("desktop.shortcut_positions", {}) or {})
            positions[name] = {"col": free_col, "row": free_row}
            config.set("desktop.shortcut_positions", positions)
            config.save()
        except Exception:
            pass

    def set_next_created_item_position(self, pos: QPoint):
        self._next_created_item_position = pos

    def selected_buttons(self) -> List[VitreDesktopShortcut]:
        return [b for b in self.buttons if b.property("selected") is True]

    def clear_selection(self):
        for btn in self.buttons:
            if hasattr(btn, "set_selected"):
                btn.set_selected(False)
            elif btn.property("selected"):
                btn.setProperty("selected", False)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
                btn.update()
            btn.clearFocus()

    def select_button(self, btn: VitreDesktopShortcut):
        if hasattr(btn, "set_selected"):
            btn.set_selected(True)
        elif not btn.property("selected"):
            btn.setProperty("selected", True)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()
        try:
            btn.setFocus()
        except Exception:
            pass

    def deselect_button(self, btn: VitreDesktopShortcut):
        if hasattr(btn, "set_selected"):
            btn.set_selected(False)
        elif btn.property("selected"):
            btn.setProperty("selected", False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()

    def arrange_default_grid(self, reset_to_default: bool = False):
        pass


__all__ = [
    "VitreRubberBand",
    "VitreDesktopShortcut",
    "VitreDesktopSurface",
]
