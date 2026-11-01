"""
Vitre Files - Grid and List File Views
High-resolution Grid cards with inline renaming, folder drag-and-drop, marquee multi-selection,
and detailed List view with column sorting.
"""

import json
from pathlib import Path
from typing import List, Optional, Set

from PySide6.QtWidgets import (
    QWidget, QScrollArea,
    QMenu, QRubberBand, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QApplication, QStackedWidget, QLineEdit,
    QStyledItemDelegate, QStyleOptionViewItem, QStyle
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QRect, QRectF, QMimeData, QEvent, QUrl, QItemSelection, QItemSelectionModel
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QCursor, QDrag, QMouseEvent,
    QKeyEvent, QAction, QDragEnterEvent, QDragMoveEvent, QDragLeaveEvent, QDropEvent,
    QContextMenuEvent, QPixmap, QIcon, QPainterPath
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.scrollbar import (
    VitreScrollBar,
    apply_vitre_scrollbar_style,
    get_scrollbar_stylesheet,
)
from src.vitre_ui import VitreLayout, VitreText, VitreCard
from src.vitre_files.core import FileInfo, ViewMode, SortField, SortOrder, IconSize
from src.vitre_files.core import FileOperations, clipboard


_GRID_PIXMAP_CACHE = {}
_LIST_ICON_CACHE = {}


def _get_cached_grid_pixmap(icon_name: str, color: str, size: int) -> QPixmap:
    key = (icon_name, color, size)
    cached = _GRID_PIXMAP_CACHE.get(key)
    if cached is None or cached.isNull():
        cached = SvgIconHelper.pixmap(icon_name, color, size)
        _GRID_PIXMAP_CACHE[key] = cached
    return cached


def _get_cached_list_icon(icon_name: str, color: str, size: int) -> QIcon:
    key = (icon_name, color, size)
    cached = _LIST_ICON_CACHE.get(key)
    if cached is None:
        cached = SvgIconHelper.icon(icon_name, color, size)
        _LIST_ICON_CACHE[key] = cached
    return cached


class InlineRenameEdit(QLineEdit):
    """
    Inline rename editor line edit with Escape cancel and FocusOut commit.
    """
    escape_pressed = Signal()
    editing_finished_custom = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_MacShowFocusRect, False)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape:
            self.escape_pressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.editing_finished_custom.emit()


class FileGridCard(VitreCard):
    """
    Card item representing a file/folder in the Grid View.
    Supports inline renaming and folder drag-and-drop receiving.
    """
    clicked = Signal(object, object)  # (FileInfo, QMouseEvent)
    double_clicked = Signal(object)   # (FileInfo)
    context_menu_requested = Signal(object, object)  # (FileInfo, QPoint)
    renamed = Signal(object, str)     # (FileInfo, new_name)
    items_dropped = Signal(list, object)  # (sources: List[Path], dest: Path)

    def __init__(self, file_info: FileInfo, theme=None, parent_view=None, parent=None):
        super().__init__(parent=parent or parent_view, radius=8.0)
        self.file_info = file_info
        self.theme = theme
        self.parent_view = parent_view
        self.setObjectName("fileGridCard")
        self.setFixedSize(100, 98)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setToolTip(self.file_info.get_tooltip_text())

        self._is_selected = False
        self._is_cut = False
        self._is_renaming = False
        self._drag_start_pos: Optional[QPoint] = None
        self._drag_start_global_pos: Optional[QPoint] = None
        self._is_dragging_item: bool = False
        self._drag_cards: list = []
        self._drag_start_positions: dict = {}
        self._ctrl_at_press: bool = False
        self._shift_at_press: bool = False
        self._was_selected_at_press: bool = False
        self._has_dragged: bool = False
        self._icon_size: IconSize = IconSize.MEDIUM
        self.no_drag_scroll = True

        if self.file_info.is_dir:
            self.setAcceptDrops(True)

        self._init_ui()
        self.update_theme(self.theme)

    def set_icon_size(self, size: IconSize):
        self._icon_size = size
        if size == IconSize.SMALL:
            self.setFixedSize(84, 86)
            self.icon_lbl.setFixedSize(34, 34)
            self.name_lbl.setMaximumHeight(26)
        elif size == IconSize.LARGE:
            self.setFixedSize(124, 122)
            self.icon_lbl.setFixedSize(60, 60)
            self.name_lbl.setMaximumHeight(38)
        else:
            self.setFixedSize(100, 98)
            self.icon_lbl.setFixedSize(44, 44)
            self.name_lbl.setMaximumHeight(32)
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = VitreLayout.vertical(self, spacing=4, margins=6)
        layout.setAlignment(Qt.AlignCenter)

        # 1. Icon
        self.icon_lbl = VitreText("", parent=self)
        self.icon_lbl.setFixedSize(44, 44)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.icon_lbl.setAttribute(Qt.WA_TranslucentBackground, True)
        layout.addWidget(self.icon_lbl, 0, Qt.AlignCenter)

        # 2. Text Label
        self.name_lbl = VitreText(self.file_info.display_name, parent=self, variant="primary", size="caption")
        self.name_lbl.setObjectName("cardName")
        self.name_lbl.setAlignment(Qt.AlignCenter | Qt.AlignTop)
        self.name_lbl.setWordWrap(True)
        self.name_lbl.setMaximumHeight(32)
        self.name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.name_lbl.setAttribute(Qt.WA_TranslucentBackground, True)
        layout.addWidget(self.name_lbl, 1, Qt.AlignHCenter)

        # 3. Inline Edit (Hidden by default)
        self.name_edit = InlineRenameEdit(self)
        self.name_edit.setObjectName("cardNameEdit")
        self.name_edit.setAlignment(Qt.AlignCenter)
        self.name_edit.hide()
        self.name_edit.returnPressed.connect(self._commit_rename)
        self.name_edit.escape_pressed.connect(self._cancel_rename)
        self.name_edit.editing_finished_custom.connect(self._commit_rename)
        layout.addWidget(self.name_edit, 1, Qt.AlignHCenter)

    def set_selected(self, selected: bool):
        self._is_selected = selected
        self.setProperty("selected", selected)
        if hasattr(self, "name_lbl"):
            font = self.name_lbl.font()
            font.setBold(selected)
            self.name_lbl.setFont(font)
        self.update()

    def is_selected(self) -> bool:
        return self._is_selected

    def set_cut(self, is_cut: bool):
        self._is_cut = is_cut
        self.setProperty("cut", is_cut)
        try:
            if is_cut:
                from PySide6.QtWidgets import QGraphicsOpacityEffect
                eff = QGraphicsOpacityEffect(self)
                eff.setOpacity(0.50)
                self.setGraphicsEffect(eff)
            else:
                self.setGraphicsEffect(None)
        except Exception:
            pass
        self.update()

    def is_cut(self) -> bool:
        return self._is_cut

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        card_rect = self.rect().adjusted(1, 1, -1, -1)
        accent = getattr(self.theme, "accent", None) if self.theme else None
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        if not accent:
            accent = "#0284c7" if is_light else "#38bdf8"

        is_selected = self._is_selected or (self.property("selected") is True)
        is_cut = self._is_cut or (self.property("cut") is True)
        is_drag_over = self.property("drag_over") is True
        is_dragging = self.property("dragging") is True
        is_hover = self.underMouse()
        is_foc = self.hasFocus() or is_selected

        if is_dragging:
            painter.setOpacity(0.85)

        if is_dragging:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.40)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 2, Qt.SolidLine))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_drag_over:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.35)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 1.5, Qt.DashLine))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_cut:
            fill_col = QColor(15, 23, 42, 60 if is_light else 160)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 1.5, Qt.DashLine))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_selected or is_foc:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.35 if is_hover else 0.25)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 1.5))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_hover:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.12)
            border_col = QColor(accent)
            border_col.setAlphaF(0.35)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(border_col, 1.5))
            painter.drawRoundedRect(card_rect, 8, 8)

    def start_rename(self):
        """Activates inline rename box directly over the card."""
        self._is_renaming = True
        self.name_lbl.hide()
        self.name_edit.setText(self.file_info.name)
        self.name_edit.show()
        self.name_edit.setFocus()
        if self.file_info.is_dir:
            self.name_edit.selectAll()
        else:
            stem_len = len(self.file_info.path.stem)
            self.name_edit.setSelection(0, stem_len)

    def _commit_rename(self):
        if not self._is_renaming:
            return
        self._is_renaming = False
        new_name = self.name_edit.text().strip()
        self.name_edit.hide()
        self.name_lbl.show()
        if new_name and new_name != self.file_info.name:
            ok = FileOperations.rename_item(self.file_info.path, new_name)
            if ok:
                new_path = self.file_info.path.parent / new_name
                self.file_info.path = new_path
                self.file_info.name = new_name
                self.file_info._resolve_type_and_icon()
                self.name_lbl.setText(self.file_info.display_name)
                self.setToolTip(self.file_info.get_tooltip_text())
                self.update_theme(self.theme)
                self.renamed.emit(self.file_info, new_name)

    def retranslate_ui(self):
        """Refreshes card display name and tooltip upon language change."""
        if hasattr(self.file_info, "retranslate"):
            self.file_info.retranslate()
        self.name_lbl.setText(self.file_info.display_name)
        self.setToolTip(self.file_info.get_tooltip_text())

    def _cancel_rename(self):
        if not self._is_renaming:
            return
        self._is_renaming = False
        self.name_edit.hide()
        self.name_lbl.show()

    def mousePressEvent(self, event: QMouseEvent):
        if self._is_renaming:
            super().mousePressEvent(event)
            return

        self.setFocus()
        if self.parent_view:
            self.parent_view.setFocus()

        if event.button() == Qt.LeftButton:
            self._drag_start_global_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._drag_start_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            self._ctrl_at_press = bool(event.modifiers() & Qt.ControlModifier)
            self._shift_at_press = bool(event.modifiers() & Qt.ShiftModifier)
            self._was_selected_at_press = self._is_selected
            self._is_dragging_item = False
            self._has_dragged = False

            if self._ctrl_at_press or self._shift_at_press:
                self.clicked.emit(self.file_info, event)
            else:
                if not self._was_selected_at_press:
                    self.clicked.emit(self.file_info, event)
            event.accept()
            return
        elif event.button() == Qt.RightButton:
            if not self._is_selected:
                self.clicked.emit(self.file_info, event)
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key_Escape and getattr(self, "_is_dragging_item", False):
            self._cancel_drag()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key_Delete, Qt.Key.Key_Back, Qt.Key_Back):
            if not self._is_renaming:
                if self.parent_view and hasattr(self.parent_view, "delete_requested"):
                    self.parent_view.delete_requested.emit()
                    event.accept()
                    return
        if event.key() == Qt.Key_F2 and not self._is_renaming:
            self.start_rename()
            event.accept()
            return
        if event.key() == Qt.Key.Key_F5 and not self._is_renaming:
            if self.parent_view and hasattr(self.parent_view, "request_refresh"):
                self.parent_view.request_refresh.emit()
                event.accept()
                return
        if event.key() in (Qt.Key.Key_Return, Qt.Key_Enter) and not self._is_renaming:
            self.double_clicked.emit(self.file_info)
            event.accept()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        if self._is_renaming:
            event.accept()
            return
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        if not self._is_selected:
            self.clicked.emit(self.file_info, None)
        self.context_menu_requested.emit(self.file_info, gp)
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if self._is_renaming:
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit(self.file_info)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _safe_grab_mouse(self):
        try:
            if self.mouseGrabber() is None:
                self.grabMouse()
        except Exception:
            pass

    def _safe_release_mouse(self):
        try:
            if self.mouseGrabber() == self:
                self.releaseMouse()
        except Exception:
            pass

    def _cancel_drag(self):
        self._is_dragging_item = False
        self._drag_start_global_pos = None
        self._drag_start_pos = None
        self._safe_release_mouse()

        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("pointer") or QCursor(Qt.PointingHandCursor))
        except Exception:
            self.setCursor(QCursor(Qt.PointingHandCursor))

        dragged_cards = getattr(self, "_drag_cards", [self])
        for c in dragged_cards:
            c.setProperty("dragging", False)
            c.style().unpolish(c)
            c.style().polish(c)
            c.update()

        self._clear_all_drag_over()

        for c, orig_pos in getattr(self, "_drag_start_positions", {}).items():
            c.move(orig_pos)

        if self.parent_view and hasattr(self.parent_view, "_relayout_cards"):
            self.parent_view._relayout_cards()

        self._drag_cards = []
        self._drag_start_positions = {}

    def focusOutEvent(self, event):
        if getattr(self, "_is_dragging_item", False):
            self._cancel_drag()
        super().focusOutEvent(event)

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.ActivationChange, QEvent.Type.FocusOut):
            if getattr(self, "_is_dragging_item", False):
                self._cancel_drag()
        super().changeEvent(event)

    def hideEvent(self, event):
        if getattr(self, "_is_dragging_item", False):
            self._cancel_drag()
        super().hideEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_renaming:
            super().mouseMoveEvent(event)
            return

        if getattr(self, "_is_dragging_item", False) and not (event.buttons() & Qt.LeftButton):
            self._cancel_drag()
            event.accept()
            return

        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_global_pos", None) is not None:
            cur_global = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = cur_global - self._drag_start_global_pos

            if not getattr(self, "_is_dragging_item", False):
                if delta.manhattanLength() >= QApplication.startDragDistance():
                    self._is_dragging_item = True
                    self._has_dragged = True
                    self._safe_grab_mouse()

                    parent_view = self.parent_view
                    selected_files = parent_view.get_selected_files() if parent_view and hasattr(parent_view, "get_selected_files") else []
                    sel_paths = {fi.path.resolve() for fi in selected_files if hasattr(fi, "path")}

                    cards_to_drag = []
                    if parent_view and hasattr(parent_view, "_cards"):
                        for c in parent_view._cards:
                            if c.file_info.path.resolve() in sel_paths:
                                cards_to_drag.append(c)

                    if self not in cards_to_drag:
                        cards_to_drag.append(self)

                    self._drag_cards = cards_to_drag
                    self._drag_start_positions = {c: c.pos() for c in cards_to_drag}

                    for c in cards_to_drag:
                        c.raise_()
                        c.setProperty("dragging", True)
                        c.style().unpolish(c)
                        c.style().polish(c)
                        c.update()

                    try:
                        from src.vitre_shell.services.cursor_service import cursor_service
                        self.setCursor(cursor_service.cursor("closedhand") or QCursor(Qt.ClosedHandCursor))
                    except Exception:
                        self.setCursor(QCursor(Qt.ClosedHandCursor))

            if getattr(self, "_is_dragging_item", False):
                container = self.parentWidget()
                max_w = container.width() if container else 4000
                max_h = container.height() if container else 4000

                for c, orig_pos in getattr(self, "_drag_start_positions", {}).items():
                    nx = max(4, min(max_w - c.width() - 4, orig_pos.x() + delta.x()))
                    ny = max(4, min(max_h - c.height() - 4, orig_pos.y() + delta.y()))
                    c.move(nx, ny)

                self._update_drag_hover(cur_global)
                event.accept()
                return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            if getattr(self, "_is_dragging_item", False):
                self._safe_release_mouse()
                self._is_dragging_item = False
                self._drag_start_global_pos = None

                try:
                    from src.vitre_shell.services.cursor_service import cursor_service
                    self.setCursor(cursor_service.cursor("pointer") or QCursor(Qt.PointingHandCursor))
                except Exception:
                    self.setCursor(QCursor(Qt.PointingHandCursor))

                dragged_cards = getattr(self, "_drag_cards", [self])
                for c in dragged_cards:
                    c.setProperty("dragging", False)
                    c.style().unpolish(c)
                    c.style().polish(c)
                    c.update()

                self._clear_all_drag_over()

                cur_global = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                drop_target = self._find_drop_target_folder(cur_global)
                sources = [c.file_info.path for c in dragged_cards if hasattr(c, "file_info") and c.file_info.path.exists()]

                if drop_target and sources:
                    target_kind, target_path = drop_target
                    from src.vitre_files.core import FileOperations
                    if target_kind == "trash":
                        ok = FileOperations.trash_or_delete_items(sources, is_async=False)
                    else:
                        ok = FileOperations.move_items(sources, target_path, is_async=False)

                    if ok:
                        if self.parent_view and hasattr(self.parent_view, "items_moved"):
                            self.parent_view.items_moved.emit(sources, target_path)
                        if self.parent_view and hasattr(self.parent_view, "request_refresh"):
                            self.parent_view.request_refresh.emit()
                    else:
                        for c, orig_pos in getattr(self, "_drag_start_positions", {}).items():
                            c.move(orig_pos)
                        if self.parent_view and hasattr(self.parent_view, "_relayout_cards"):
                            self.parent_view._relayout_cards()
                else:
                    for c, orig_pos in getattr(self, "_drag_start_positions", {}).items():
                        c.move(orig_pos)
                    if self.parent_view and hasattr(self.parent_view, "_relayout_cards"):
                        self.parent_view._relayout_cards()

                self._drag_cards = []
                self._drag_start_positions = {}
                self.setFocus()
                event.accept()
                return

            self._drag_start_global_pos = None
            if not getattr(self, "_has_dragged", False):
                if not getattr(self, "_ctrl_at_press", False) and not getattr(self, "_shift_at_press", False):
                    if getattr(self, "_was_selected_at_press", False):
                        # User clicked without dragging on an already-selected card -> select only this one
                        self.clicked.emit(self.file_info, event)
            self._has_dragged = False
            self._was_selected_at_press = False
            self._ctrl_at_press = False
            self._shift_at_press = False
            self.setFocus()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    @staticmethod
    def _can_accept_sources(target_dir: Path, sources: List[Path]) -> bool:
        if not target_dir or not target_dir.exists() or not target_dir.is_dir():
            return False
        try:
            t_res = target_dir.resolve()
            for s in sources:
                s_res = s.resolve()
                if s_res == t_res or t_res.is_relative_to(s_res) or s_res.parent == t_res:
                    return False
            return True
        except Exception:
            return False

    def _update_drag_hover(self, cur_global: QPoint):
        dragged_cards = getattr(self, "_drag_cards", [self])
        sources = [c.file_info.path for c in dragged_cards if hasattr(c, "file_info") and c.file_info.path.exists()]

        parent_view = self.parent_view
        cards = getattr(parent_view, "_cards", []) if parent_view else []
        for other in cards:
            if other in dragged_cards:
                continue
            other_grect = QRect(other.mapToGlobal(QPoint(0, 0)), other.size())
            is_over = False
            if other.file_info.is_dir and other_grect.contains(cur_global):
                is_over = self._can_accept_sources(other.file_info.path, sources)

            if other.property("drag_over") != is_over:
                other.setProperty("drag_over", is_over)
                other.style().unpolish(other)
                other.style().polish(other)
                other.update()

        # Check sidebar nav buttons
        hovered_w = QApplication.widgetAt(cur_global)
        nav_btn = None
        w = hovered_w
        while w is not None:
            if hasattr(w, "location_path") and hasattr(w, "loc_id"):
                nav_btn = w
                break
            w = w.parent()

        sidebar = None
        top_win = self.window()
        if hasattr(top_win, "content_widget") and hasattr(top_win.content_widget, "sidebar"):
            sidebar = top_win.content_widget.sidebar
        elif hasattr(parent_view, "window") and hasattr(parent_view.window(), "sidebar"):
            sidebar = parent_view.window().sidebar

        if sidebar and hasattr(sidebar, "findChildren"):
            from src.vitre_ui import VitreButton
            for btn in sidebar.findChildren(VitreButton):
                if hasattr(btn, "location_path"):
                    is_btn_over = (btn is nav_btn) and (
                        getattr(btn, "loc_id", None) == "trash" or self._can_accept_sources(btn.location_path, sources)
                    )
                    if btn.property("drag_over") != is_btn_over:
                        btn.setProperty("drag_over", is_btn_over)
                        btn.style().unpolish(btn)
                        btn.style().polish(btn)
                        btn.update()

    def _clear_all_drag_over(self):
        parent_view = self.parent_view
        cards = getattr(parent_view, "_cards", []) if parent_view else []
        for c in cards:
            if c.property("drag_over"):
                c.setProperty("drag_over", False)
                c.style().unpolish(c)
                c.style().polish(c)
                c.update()

        top_win = self.window()
        sidebar = None
        if hasattr(top_win, "content_widget") and hasattr(top_win.content_widget, "sidebar"):
            sidebar = top_win.content_widget.sidebar
        if sidebar and hasattr(sidebar, "findChildren"):
            from src.vitre_ui import VitreButton
            for btn in sidebar.findChildren(VitreButton):
                if btn.property("drag_over"):
                    btn.setProperty("drag_over", False)
                    btn.style().unpolish(btn)
                    btn.style().polish(btn)
                    btn.update()

    def _find_drop_target_folder(self, cur_global: QPoint):
        dragged_cards = getattr(self, "_drag_cards", [self])
        sources = [c.file_info.path for c in dragged_cards if hasattr(c, "file_info") and c.file_info.path.exists()]

        parent_view = self.parent_view
        cards = getattr(parent_view, "_cards", []) if parent_view else []
        for other in cards:
            if other in dragged_cards:
                continue
            other_grect = QRect(other.mapToGlobal(QPoint(0, 0)), other.size())
            if other.file_info.is_dir and other_grect.contains(cur_global):
                if self._can_accept_sources(other.file_info.path, sources):
                    return ("card", other.file_info.path)

        w = QApplication.widgetAt(cur_global)
        while w is not None:
            if hasattr(w, "location_path") and hasattr(w, "loc_id"):
                if getattr(w, "loc_id", None) == "trash":
                    return ("trash", w.location_path)
                if self._can_accept_sources(w.location_path, sources):
                    return ("sidebar", w.location_path)
            if hasattr(w, "file_path") and getattr(w, "file_path", None) is not None:
                p = getattr(w, "file_path")
                if getattr(w, "special_id", None) == "trash":
                    return ("trash", p)
                if hasattr(p, "is_dir") and p.is_dir() and self._can_accept_sources(p, sources):
                    return ("desktop_folder", p)
            w = w.parent()

        return None

    def _extract_drag_paths(self, mime: QMimeData) -> List[Path]:
        paths = []
        if mime.hasFormat("application/x-vitre-files"):
            try:
                raw = mime.data("application/x-vitre-files").data().decode("utf-8")
                paths = [Path(p) for p in json.loads(raw)]
            except Exception:
                pass
        elif mime.hasUrls():
            paths = [Path(u.toLocalFile()) for u in mime.urls() if u.toLocalFile()]
        elif mime.hasText():
            try:
                paths = [Path(p) for p in json.loads(mime.text())]
            except Exception:
                lines = [line.strip() for line in mime.text().splitlines() if line.strip()]
                paths = [Path(line) for line in lines]
        return [p for p in paths if p.exists()]

    def _get_valid_drop_sources(self, mime: QMimeData) -> List[Path]:
        if not self.file_info.is_dir:
            return []
        sources = self._extract_drag_paths(mime)
        if not sources:
            return []
        target_res = self.file_info.path.resolve()
        valid = []
        for src in sources:
            src_res = src.resolve()
            if src_res != target_res and not target_res.is_relative_to(src_res) and src_res.parent != target_res:
                valid.append(src)
        return valid

    def _can_accept_drop(self, mime: QMimeData) -> bool:
        return bool(self._get_valid_drop_sources(mime))

    def dragEnterEvent(self, event: QDragEnterEvent):
        if self._can_accept_drop(event.mimeData()):
            self.setProperty("drag_over", True)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent):
        if self._can_accept_drop(event.mimeData()):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.setProperty("drag_over", False)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self.setProperty("drag_over", False)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

        valid_sources = self._get_valid_drop_sources(event.mimeData())
        if valid_sources:
            ok = FileOperations.move_items(valid_sources, self.file_info.path, is_async=False)
            if ok:
                self.items_dropped.emit(valid_sources, self.file_info.path)
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        icon_col = "#0284c7" if mode == "light" else "#38bdf8"
        pix_dim = 38
        sz = getattr(self, "_icon_size", IconSize.MEDIUM)
        if sz == IconSize.SMALL:
            pix_dim = 30
        elif sz == IconSize.LARGE:
            pix_dim = 52

        # Fast cached pixmap lookup
        self.icon_lbl.setPixmap(_get_cached_grid_pixmap(self.file_info.icon_name, icon_col, pix_dim))


class FilesGridView(QScrollArea):
    """
    Grid View hosting file cards with marquee multi-selection and progressive batch rendering.
    """
    item_opened = Signal(object)          # (FileInfo)
    selection_changed = Signal(list)     # (List[FileInfo])
    context_menu_requested = Signal(object) # (QPoint)
    request_refresh = Signal()
    items_moved = Signal(list, object)
    delete_requested = Signal()

    INITIAL_BATCH_SIZE = 120
    SCROLL_BATCH_SIZE = 80

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("filesGridView")
        self.setWidgetResizable(True)
        self.setFrameShape(self.Shape.NoFrame)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAcceptDrops(True)
        self.no_drag_scroll = True
        self.current_path: Optional[Path] = None

        self.setVerticalScrollBar(VitreScrollBar(Qt.Orientation.Vertical, self))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        if self.viewport():
            self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
            self.viewport().setAutoFillBackground(False)
            self.viewport().setAcceptDrops(True)
            self.viewport().no_drag_scroll = True

        self._files: List[FileInfo] = []
        self._cards: List[FileGridCard] = []
        self._rendered_count: int = 0
        self._selected_items: List[FileInfo] = []
        self._cut_paths: Set[Path] = set()
        self._icon_size: IconSize = IconSize.MEDIUM

        # Marquee Rubber Band parented to viewport
        self.rubber_band = QRubberBand(QRubberBand.Rectangle, self.viewport())
        self.rubber_band_origin = QPoint()
        self._marquee_active = False

        self._init_ui()
        self.update_theme(self.theme)

    def _get_column_step(self) -> int:
        sz = getattr(self, "_icon_size", IconSize.MEDIUM)
        if sz == IconSize.SMALL:
            return 94
        elif sz == IconSize.LARGE:
            return 136
        return 110

    def set_icon_size(self, size: IconSize):
        self._icon_size = size
        for card in self._cards:
            card.set_icon_size(size)
        self._relayout_cards()
        self.update_theme(self.theme)

    def _relayout_cards(self):
        if not self._cards:
            return
        step = self._get_column_step()
        cols = max(1, (self.width() - 32) // step)
        self.setUpdatesEnabled(False)
        try:
            for i, card in enumerate(self._cards):
                self.grid_layout.removeWidget(card)
                self.grid_layout.addWidget(card, i // cols, i % cols)
        finally:
            self.setUpdatesEnabled(True)

    def _init_ui(self):
        self.container = QWidget(self)
        self.container.setObjectName("gridContainer")
        self.container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.container.setStyleSheet("QWidget#gridContainer { background: transparent; }")
        self.container.no_drag_scroll = True
        
        self.grid_layout = VitreLayout.grid(self.container, spacing=10, margins=14)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.setWidget(self.container)

        # Connect scrollbar for progressive batch loading
        self.verticalScrollBar().valueChanged.connect(self._on_scroll_changed)

        # Install event filters to guarantee marquee selection and context menus
        self.viewport().installEventFilter(self)
        self.container.installEventFilter(self)

    def _render_batch(self, count: int):
        start = self._rendered_count
        end = min(len(self._files), start + count)
        if start >= end:
            return
        
        step = self._get_column_step()
        cols = max(1, (self.width() - 32) // step)
        cur_sz = getattr(self, "_icon_size", IconSize.MEDIUM)
        cut_paths = getattr(self, "_cut_paths", set())
        sel_set = set(self._selected_items)

        for i in range(start, end):
            fi = self._files[i]
            card = FileGridCard(fi, theme=self.theme, parent_view=self, parent=self.container)
            if cur_sz != IconSize.MEDIUM:
                card.set_icon_size(cur_sz)
            if cut_paths and fi.path.resolve() in cut_paths:
                card.set_cut(True)
            if fi in sel_set:
                card.set_selected(True)
            card.clicked.connect(self._on_card_clicked)
            card.double_clicked.connect(self.item_opened.emit)
            card.context_menu_requested.connect(lambda fi, gp: self.context_menu_requested.emit(gp))
            card.renamed.connect(lambda fi, name: self.request_refresh.emit())
            card.items_dropped.connect(lambda srcs, dest: self._on_items_dropped(srcs, dest))
            self.grid_layout.addWidget(card, i // cols, i % cols)
            self._cards.append(card)

        self._rendered_count = end

    def _on_scroll_changed(self, value: int):
        if self._rendered_count < len(self._files):
            max_val = self.verticalScrollBar().maximum()
            if max_val == 0 or (max_val - value) < 350 or (value / max(1, max_val)) > 0.70:
                self.setUpdatesEnabled(False)
                try:
                    self._render_batch(self.SCROLL_BATCH_SIZE)
                finally:
                    self.setUpdatesEnabled(True)

    def set_current_path(self, path: Optional[Path]):
        self.current_path = Path(path).resolve() if path else None

    def set_files(self, files: List[FileInfo], current_path: Optional[Path] = None):
        self._hover_row = -1
        self._files = files
        if current_path:
            self.set_current_path(current_path)
        elif files and hasattr(files[0], "path") and files[0].path:
            self.set_current_path(files[0].path.parent)

        self._selected_items.clear()
        self.selection_changed.emit([])

        # Clear existing cards efficiently with updates disabled
        self.setUpdatesEnabled(False)
        try:
            while self.grid_layout.count():
                item = self.grid_layout.takeAt(0)
                if item.widget():
                    w = item.widget()
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()
            self._cards.clear()
            self._rendered_count = 0

            # Render initial batch
            count_to_render = min(len(files), self.INITIAL_BATCH_SIZE)
            self._render_batch(count_to_render)
        finally:
            self.setUpdatesEnabled(True)

        if hasattr(self, "_cut_paths") and self._cut_paths:
            self.update_cut_items(list(self._cut_paths))

    def update_cut_items(self, cut_paths: List[Path]):
        self._cut_paths = {p.resolve() for p in cut_paths}
        for card in self._cards:
            is_cut = (card.file_info.path.resolve() in self._cut_paths)
            card.set_cut(is_cut)

    def _on_items_dropped(self, sources: List[Path], dest: Path):
        self.items_moved.emit(sources, dest)
        self.request_refresh.emit()

    def get_selected_files(self) -> List[FileInfo]:
        return list(self._selected_items)

    def select_file_path(self, path: Path) -> bool:
        """Selects the card matching the given path, loading batches if needed."""
        p_res = path.resolve()
        for card in self._cards:
            if card.file_info.path.resolve() == p_res:
                self._selected_items = [card.file_info]
                self._sync_card_selection()
                self.selection_changed.emit(self._selected_items)
                self.ensureWidgetVisible(card)
                return True

        for idx, fi in enumerate(self._files):
            if fi.path.resolve() == p_res:
                needed = (idx + 1) - self._rendered_count + 40
                if needed > 0:
                    self.setUpdatesEnabled(False)
                    try:
                        self._render_batch(needed)
                    finally:
                        self.setUpdatesEnabled(True)
                for card in self._cards:
                    if card.file_info.path.resolve() == p_res:
                        self._selected_items = [card.file_info]
                        self._sync_card_selection()
                        self.selection_changed.emit(self._selected_items)
                        self.ensureWidgetVisible(card)
                        return True
        return False

    def start_rename_selected(self):
        """Starts inline rename on the first selected item."""
        if not self._selected_items:
            return
        target = self._selected_items[0]
        for card in self._cards:
            if card.file_info == target:
                card.start_rename()
                break

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_cards()

    def _on_card_clicked(self, file_info: FileInfo, event: Optional[QMouseEvent]):
        is_ctrl = bool(event and (event.modifiers() & Qt.ControlModifier))
        is_shift = bool(event and (event.modifiers() & Qt.ShiftModifier))

        if is_ctrl:
            if file_info in self._selected_items:
                self._selected_items.remove(file_info)
            else:
                self._selected_items.append(file_info)
        elif is_shift and self._selected_items:
            # Range select
            try:
                card_files = [c.file_info for c in self._cards]
                idx_start = card_files.index(self._selected_items[0]) if self._selected_items[0] in card_files else 0
                idx_end = card_files.index(file_info)
                lo, hi = min(idx_start, idx_end), max(idx_start, idx_end)
                self._selected_items = [self._cards[i].file_info for i in range(lo, hi + 1)]
            except ValueError:
                self._selected_items = [file_info]
        else:
            self._selected_items = [file_info]

        self._sync_card_selection()
        self.setFocus()
        self.selection_changed.emit(self._selected_items)

    def _sync_card_selection(self):
        sel_set = set(self._selected_items)
        for card in self._cards:
            card.set_selected(card.file_info in sel_set)

    def clear_selection(self):
        self._selected_items.clear()
        self._sync_card_selection()
        self.selection_changed.emit([])

    def select_all(self):
        self._selected_items = list(self._files)
        self._sync_card_selection()
        self.selection_changed.emit(self._selected_items)

    def eventFilter(self, watched, event):
        if watched in (self.viewport(), self.container):
            et = event.type()
            if et == QEvent.Type.MouseButtonPress:
                epos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                if event.button() == Qt.LeftButton:
                    vp_pos = watched.mapTo(self.viewport(), epos) if watched != self.viewport() else epos
                    if not (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                        self.clear_selection()
                    self.setFocus()
                    self.rubber_band_origin = vp_pos
                    self.rubber_band.setGeometry(QRect(self.rubber_band_origin, QSize()))
                    self.rubber_band.show()
                    self._marquee_active = True
                    return True
                elif event.button() == Qt.RightButton:
                    self.clear_selection()
                    self.setFocus()
                    return False

            elif et == QEvent.Type.MouseMove:
                if self._marquee_active and (event.buttons() & Qt.LeftButton):
                    epos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                    vp_pos = watched.mapTo(self.viewport(), epos) if watched != self.viewport() else epos
                    rect = QRect(self.rubber_band_origin, vp_pos).normalized()
                    self.rubber_band.setGeometry(rect)

                    selected = []
                    for card in self._cards:
                        card_vp_pos = card.mapTo(self.viewport(), QPoint(0, 0))
                        card_rect = QRect(card_vp_pos, card.size())
                        if rect.intersects(card_rect):
                            selected.append(card.file_info)

                    self._selected_items = selected
                    self._sync_card_selection()
                    self.selection_changed.emit(self._selected_items)
                    return True

            elif et == QEvent.Type.MouseButtonRelease:
                if self._marquee_active:
                    self._marquee_active = False
                    self.rubber_band.hide()
                    return True

            elif et == QEvent.Type.ContextMenu:
                gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
                self.context_menu_requested.emit(gp)
                return True

            elif et == QEvent.Type.DragEnter:
                self.dragEnterEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.DragMove:
                self.dragMoveEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.DragLeave:
                self.dragLeaveEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.Drop:
                self.dropEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.KeyPress:
                if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Back):
                    # Don't delete while inline rename active
                    if any(getattr(c, "_is_renaming", False) for c in self._cards):
                        return super().eventFilter(watched, event)
                    if self._selected_items:
                        self.delete_requested.emit()
                        return True

        return super().eventFilter(watched, event)

    def cancel_active_drags(self):
        for c in getattr(self, "_cards", []):
            if getattr(c, "_is_dragging_item", False):
                c._cancel_drag()

    def focusOutEvent(self, event):
        self.cancel_active_drags()
        super().focusOutEvent(event)

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.ActivationChange, QEvent.Type.FocusOut):
            self.cancel_active_drags()
        super().changeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.cancel_active_drags()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Back):
            if any(getattr(c, "_is_renaming", False) for c in self._cards):
                super().keyPressEvent(event)
                return
            if self._selected_items:
                self.delete_requested.emit()
                event.accept()
                return
        if event.key() == Qt.Key.Key_F5:
            self.request_refresh.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def _extract_drag_paths(self, mime: QMimeData) -> List[Path]:
        paths = []
        if mime.hasFormat("application/x-vitre-files"):
            try:
                raw = mime.data("application/x-vitre-files").data().decode("utf-8")
                paths = [Path(p) for p in json.loads(raw)]
            except Exception:
                pass
        elif mime.hasUrls():
            paths = [Path(u.toLocalFile()) for u in mime.urls() if u.toLocalFile()]
        elif mime.hasText():
            try:
                paths = [Path(p) for p in json.loads(mime.text())]
            except Exception:
                lines = [line.strip() for line in mime.text().splitlines() if line.strip()]
                paths = [Path(line) for line in lines]
        return [p for p in paths if p.exists()]

    def dragEnterEvent(self, event: QDragEnterEvent):
        sources = self._extract_drag_paths(event.mimeData())
        if sources:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent):
        sources = self._extract_drag_paths(event.mimeData())
        if not sources:
            super().dragMoveEvent(event)
            return

        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self.viewport() and self.container:
            container_pos = self.container.mapFrom(self.viewport(), pos)
        else:
            container_pos = pos
        target_card = None
        for card in self._cards:
            if card.geometry().contains(container_pos):
                target_card = card
                break

        # Highlight target card if it is a directory and can accept drop
        for card in self._cards:
            is_over = False
            if card is target_card and card.file_info.is_dir:
                target_res = card.file_info.path.resolve()
                is_over = any(
                    s.resolve() != target_res
                    and not target_res.is_relative_to(s.resolve())
                    and s.resolve().parent != target_res
                    for s in sources
                )
            if card.property("drag_over") != is_over:
                card.setProperty("drag_over", is_over)
                card.update()

        event.acceptProposedAction()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        for card in self._cards:
            if card.property("drag_over"):
                card.setProperty("drag_over", False)
                card.update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        for card in self._cards:
            if card.property("drag_over"):
                card.setProperty("drag_over", False)
                card.update()

        sources = self._extract_drag_paths(event.mimeData())
        if not sources:
            super().dropEvent(event)
            return

        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self.viewport() and self.container:
            container_pos = self.container.mapFrom(self.viewport(), pos)
        else:
            container_pos = pos
        target_card = None
        for card in self._cards:
            if card.geometry().contains(container_pos):
                target_card = card
                break

        if target_card and getattr(target_card, "file_info", None) and target_card.file_info.is_dir:
            target_res = target_card.file_info.path.resolve()
            valid_sources = [
                s for s in sources
                if s.resolve() != target_res
                and not target_res.is_relative_to(s.resolve())
                and s.resolve().parent != target_res
            ]
            if valid_sources:
                ok = FileOperations.move_items(valid_sources, target_card.file_info.path, is_async=False)
                if ok:
                    self.items_moved.emit(valid_sources, target_card.file_info.path)
                    self.request_refresh.emit()
            event.acceptProposedAction()
            return

        # Dropped on empty space or non-directory card
        dest_path = self.current_path
        if dest_path:
            dest_res = dest_path.resolve()
            all_internal = all(s.resolve().parent == dest_res for s in sources)
            if all_internal:
                # Internal drag within the same folder: safe no-op! Never send to desktop!
                event.acceptProposedAction()
                return
            else:
                valid_sources = [
                    s for s in sources
                    if s.resolve() != dest_res
                    and not dest_res.is_relative_to(s.resolve())
                    and s.resolve().parent != dest_res
                ]
                if valid_sources:
                    ok = FileOperations.move_items(valid_sources, dest_path, is_async=False)
                    if ok:
                        self.items_moved.emit(valid_sources, dest_path)
                        self.request_refresh.emit()
        event.acceptProposedAction()

    def viewportEvent(self, event):
        et = event.type()
        if et == QEvent.Type.DragEnter:
            self.dragEnterEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.DragMove:
            self.dragMoveEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.DragLeave:
            self.dragLeaveEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.Drop:
            self.dropEvent(event)
            return event.isAccepted()
        return super().viewportEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        bg_col = "rgba(255, 255, 255, 0.40)" if is_light else "rgba(10, 16, 26, 0.35)"
        text_col = "#0f172a" if is_light else "#ffffff"

        # Desktop-matching accent highlight colors
        accent = "#0284c7" if is_light else "#38bdf8"
        hover_bg = "rgba(2, 132, 199, 0.10)" if is_light else "rgba(56, 189, 248, 0.12)"
        hover_border = "rgba(2, 132, 199, 0.35)" if is_light else "rgba(56, 189, 248, 0.35)"
        sel_bg = "rgba(2, 132, 199, 0.22)" if is_light else "rgba(56, 189, 248, 0.25)"
        sel_hover_bg = "rgba(2, 132, 199, 0.30)" if is_light else "rgba(56, 189, 248, 0.35)"
        sel_border = "#0284c7" if is_light else "#38bdf8"

        cut_bg = "rgba(15, 23, 42, 0.25)" if is_light else "rgba(0, 0, 0, 0.60)"
        cut_sel_bg = "rgba(15, 23, 42, 0.35)" if is_light else "rgba(15, 23, 42, 0.85)"
        cut_border = "#0284c7" if is_light else "#38bdf8"
        edit_bg = "rgba(255, 255, 255, 0.95)" if is_light else "rgba(15, 23, 42, 0.90)"

        sz = getattr(self, "_icon_size", IconSize.MEDIUM)
        f_size = "11.5px"
        if sz == IconSize.SMALL:
            f_size = "10px"
        elif sz == IconSize.LARGE:
            f_size = "12.5px"

        sb_css = get_scrollbar_stylesheet(is_dark=(not is_light), thickness=8)

        self.setStyleSheet(f"""
            QScrollArea#filesGridView {{
                background: {bg_col};
                border: none;
            }}
            QScrollArea#filesGridView > QWidget > QWidget {{
                background: transparent;
            }}
            QWidget#gridContainer {{
                background: transparent;
            }}
            QFrame#fileGridCard {{
                background: transparent;
                border: none;
            }}
            QRubberBand {{
                background: {sel_bg};
                border: 1.5px solid {sel_border};
                border-radius: 4px;
            }}
            QLabel#cardName {{
                color: {text_col};
                font-size: {f_size};
                font-weight: 500;
                background: transparent;
                border: none;
            }}
            QLineEdit#cardNameEdit {{
                background: {edit_bg};
                border: 1.5px solid {sel_border};
                border-radius: 4px;
                color: {text_col};
                padding: 1px 3px;
                font-size: 11px;
                font-weight: 500;
                max-height: 22px;
            }}
            {sb_css}
        """)
        apply_vitre_scrollbar_style(self, is_dark=(not is_light), thickness=8)
        if self.viewport():
            self.viewport().setStyleSheet("background: transparent;")
        for card in self._cards:
            card.update_theme(self.theme)

    def apply_palette(self, palette):
        self.update_theme(palette)

    def retranslate_ui(self):
        """Retranslates all grid cards upon language change."""
        for card in self._cards:
            card.retranslate_ui()


class ListRowDelegate(QStyledItemDelegate):
    """
    Row-aware custom item delegate that renders seamless, full-row hover highlights
    across all table columns, matching the active selection pill aesthetic with rounded outer corners.
    """
    def __init__(self, table: "FilesListView"):
        super().__init__(table)
        self.table = table
        self.hover_color = QColor(56, 189, 248, 30)
        self.sel_hover_overlay = QColor(255, 255, 255, 20)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        # Suppress single-cell mouse-over state from native style
        opt.state &= ~QStyle.State_MouseOver

        hover_row = getattr(self.table, "_hover_row", -1)
        drop_row = getattr(self.table, "_drop_target_row", -1)
        is_drop_target = (index.row() == drop_row)
        is_hovered = (index.row() == hover_row) and not is_drop_target
        is_selected = bool(opt.state & QStyle.State_Selected)

        if is_drop_target or is_hovered:
            visual_col = self.table.horizontalHeader().visualIndex(index.column())
            is_first = (visual_col == 0)
            is_last = (visual_col == self.table.columnCount() - 1)

            if is_drop_target:
                fill_col = QColor(56, 189, 248, 65)
                border_pen = QPen(QColor(56, 189, 248, 220), 1.5, Qt.DashLine)
            else:
                fill_col = self.sel_hover_overlay if is_selected else self.hover_color
                border_pen = Qt.NoPen

            rect = QRectF(opt.rect)
            top = rect.top() + 1
            bottom = rect.bottom() - 1
            height = max(1.0, bottom - top)
            left = rect.left() + (2 if is_first else 0)
            right = rect.right() - (2 if is_last else 0)
            cell_rect = QRectF(left, top, max(1.0, right - left), height)
            radius = 4.0

            painter.save()
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setPen(border_pen)
            painter.setBrush(fill_col)

            if is_first and is_last:
                painter.drawRoundedRect(cell_rect, radius, radius)
            elif is_first:
                path = QPainterPath()
                path.moveTo(cell_rect.right(), cell_rect.top())
                path.lineTo(cell_rect.left() + radius, cell_rect.top())
                path.quadTo(cell_rect.left(), cell_rect.top(), cell_rect.left(), cell_rect.top() + radius)
                path.lineTo(cell_rect.left(), cell_rect.bottom() - radius)
                path.quadTo(cell_rect.left(), cell_rect.bottom(), cell_rect.left() + radius, cell_rect.bottom())
                path.lineTo(cell_rect.right(), cell_rect.bottom())
                path.closeSubpath()
                painter.drawPath(path)
            elif is_last:
                path = QPainterPath()
                path.moveTo(cell_rect.left(), cell_rect.top())
                path.lineTo(cell_rect.right() - radius, cell_rect.top())
                path.quadTo(cell_rect.right(), cell_rect.top(), cell_rect.right(), cell_rect.top() + radius)
                path.lineTo(cell_rect.right(), cell_rect.bottom() - radius)
                path.quadTo(cell_rect.right(), cell_rect.bottom(), cell_rect.right() - radius, cell_rect.bottom())
                path.lineTo(cell_rect.left(), cell_rect.bottom())
                path.closeSubpath()
                painter.drawPath(path)
            else:
                painter.drawRect(cell_rect)

            painter.restore()

        super().paint(painter, opt, index)


class ListDragGhost(VitreCard):
    """
    Floating acrylic drag ghost pill displaying vector icon and filename
    or count badge (+N) when dragging files in list view.
    """
    def __init__(self, count: int, icon_name: str, name_text: str, theme=None, parent=None):
        super().__init__(parent=parent, radius=8.0)
        self.setObjectName("listDragGhost")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedHeight(34)

        mode = getattr(theme, "mode", "dark") if theme else "dark"
        is_light = (mode == "light")
        accent = "#0284c7" if is_light else "#38bdf8"
        bg_col = "rgba(255, 255, 255, 0.94)" if is_light else "rgba(15, 23, 42, 0.90)"
        text_col = "#0f172a" if is_light else "#ffffff"

        self.setStyleSheet(f"""
            VitreCard#listDragGhost {{
                background: {bg_col};
                border: 1.5px solid {accent};
                border-radius: 8px;
            }}
            QLabel {{
                background: transparent;
                color: {text_col};
                font-size: 12px;
                font-weight: 600;
            }}
        """)

        layout = VitreLayout.horizontal(self, spacing=8, margins=(10, 4, 12, 4))

        self.icon_lbl = VitreText("", parent=self)
        self.icon_lbl.setFixedSize(20, 20)
        pix = SvgIconHelper.pixmap(icon_name if count == 1 else "package", accent, 18)
        self.icon_lbl.setPixmap(pix)
        layout.addWidget(self.icon_lbl)

        display_title = name_text if count == 1 else f"{name_text} (+{count - 1})"
        self.text_lbl = VitreText(display_title, parent=self, variant="primary", size="caption", weight="bold")
        layout.addWidget(self.text_lbl)

        self.adjustSize()
        self.raise_()


class FilesListView(QTableWidget):
    """
    Detailed column List View for files and folders.
    Supports inline cell editing for rename, resizable frosted header columns,
    interactive column header sorting (Name, Type, Date, Size),
    rubber band marquee multi-selection, right-click context menu, and drag-and-drop.
    """
    item_opened = Signal(object)          # (FileInfo)
    selection_changed = Signal(list)     # (List[FileInfo])
    context_menu_requested = Signal(object) # (QPoint)
    sort_requested = Signal(object, object) # (SortField, SortOrder)
    request_refresh = Signal()
    items_moved = Signal(list, object)
    delete_requested = Signal()

    COLUMN_TO_SORT_FIELD = {
        0: SortField.NAME,
        1: SortField.TYPE,
        2: SortField.DATE,
        3: SortField.SIZE,
    }
    SORT_FIELD_TO_COLUMN = {
        SortField.NAME: 0,
        SortField.TYPE: 1,
        SortField.DATE: 2,
        SortField.SIZE: 3,
    }

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("filesListView")
        self.setVerticalScrollBar(VitreScrollBar(Qt.Orientation.Vertical, self))
        self.setHorizontalScrollBar(VitreScrollBar(Qt.Orientation.Horizontal, self))
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels([_("Name"), _("Type"), _("Modified Date"), _("Size")])
        
        self._current_sort_field: SortField = SortField.NAME
        self._current_sort_order: SortOrder = SortOrder.ASCENDING

        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setSectionsMovable(True)
        header.setStretchLastSection(False)
        header.resizeSection(0, 280)
        header.resizeSection(1, 140)
        header.resizeSection(2, 170)
        header.resizeSection(3, 110)
        header.setAttribute(Qt.WA_StyledBackground, True)
        header.setAttribute(Qt.WA_TranslucentBackground, True)
        header.setAttribute(Qt.WA_Hover, True)
        header.setMouseTracking(True)
        header.setSortIndicatorShown(True)
        header.setSortIndicator(0, Qt.AscendingOrder)
        header.sectionClicked.connect(self._on_header_section_clicked)

        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.setFrameShape(self.Shape.NoFrame)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.no_drag_scroll = True
        self.setDragEnabled(False)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setMouseTracking(True)

        if self.viewport():
            self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
            self.viewport().setAutoFillBackground(False)
            self.viewport().no_drag_scroll = True
            self.viewport().setAcceptDrops(True)
            self.viewport().setMouseTracking(True)
            self.viewport().installEventFilter(self)

        self.rubber_band = QRubberBand(QRubberBand.Rectangle, self.viewport())
        self._marquee_active: bool = False
        self._marquee_origin: QPoint = QPoint()

        self._files: List[FileInfo] = []
        self._drag_start_pos: Optional[QPoint] = None
        self._drag_start_global_pos: Optional[QPoint] = None
        self._is_dragging_item: bool = False
        self._drag_ghost: Optional[QWidget] = None
        self._is_editing: bool = False
        self._last_hovered_row: int = -1
        self._hover_row: int = -1
        self._drop_target_row: int = -1
        self._icon_size: IconSize = IconSize.MEDIUM

        self.row_delegate = ListRowDelegate(self)
        self.setItemDelegate(self.row_delegate)
        self.current_path: Optional[Path] = None
        icon_dim, _row_h = self._get_icon_dim_and_height()
        self.setIconSize(QSize(icon_dim, icon_dim))

        self.itemDoubleClicked.connect(self._on_double_click)
        self.itemSelectionChanged.connect(self._on_selection_changed)
        self.itemChanged.connect(self._on_item_changed)

        self.update_theme(self.theme)

    def _get_icon_dim_and_height(self) -> tuple:
        sz = getattr(self, "_icon_size", IconSize.MEDIUM)
        if sz == IconSize.SMALL:
            return 14, 26
        elif sz == IconSize.LARGE:
            return 24, 40
        return 18, 32

    def set_icon_size(self, size: IconSize):
        self._icon_size = size
        icon_dim, row_h = self._get_icon_dim_and_height()
        self.setIconSize(QSize(icon_dim, icon_dim))
        self.verticalHeader().setDefaultSectionSize(row_h)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        icon_col = "#0284c7" if mode == "light" else "#38bdf8"
        self.setUpdatesEnabled(False)
        try:
            for r in range(self.rowCount()):
                name_item = self.item(r, 0)
                if name_item:
                    fi = name_item.data(Qt.UserRole)
                    if fi:
                        name_item.setIcon(_get_cached_list_icon(fi.icon_name, icon_col, icon_dim))
        finally:
            self.setUpdatesEnabled(True)
        self.update_theme(self.theme)

    def _on_header_section_clicked(self, logical_index: int):
        target_field = self.COLUMN_TO_SORT_FIELD.get(logical_index, SortField.NAME)
        if target_field == self._current_sort_field:
            if self._current_sort_order == SortOrder.ASCENDING:
                self._current_sort_order = SortOrder.DESCENDING
            else:
                self._current_sort_order = SortOrder.ASCENDING
        else:
            self._current_sort_field = target_field
            self._current_sort_order = SortOrder.ASCENDING

        self.horizontalHeader().setSortIndicator(
            logical_index,
            Qt.AscendingOrder if self._current_sort_order == SortOrder.ASCENDING else Qt.DescendingOrder
        )
        self.sort_requested.emit(self._current_sort_field, self._current_sort_order)

    def set_sorting(self, field: SortField, order: SortOrder):
        self._current_sort_field = field
        self._current_sort_order = order
        col = self.SORT_FIELD_TO_COLUMN.get(field, 0)
        self.horizontalHeader().setSortIndicator(
            col,
            Qt.AscendingOrder if order == SortOrder.ASCENDING else Qt.DescendingOrder
        )

    def select_file_path(self, path: Path) -> bool:
        """Selects the row matching the given path."""
        p_res = path.resolve()
        self.clearSelection()
        for r in range(self.rowCount()):
            item = self.item(r, 0)
            if item:
                fi = item.data(Qt.UserRole)
                if fi and fi.path.resolve() == p_res:
                    self.selectRow(r)
                    return True
        return False

    def start_rename_selected(self):
        """Starts inline editing on the selected item in the list view."""
        sel_rows = list(set(item.row() for item in self.selectedItems()))
        if not sel_rows:
            return
        r = sel_rows[0]
        name_item = self.item(r, 0)
        if name_item:
            fi = name_item.data(Qt.UserRole)
            self.blockSignals(True)
            try:
                if fi:
                    name_item.setText(fi.name)
                name_item.setFlags(name_item.flags() | Qt.ItemIsEditable)
            finally:
                self.blockSignals(False)
            self._is_editing = True
            self.editItem(name_item)

    def _on_item_changed(self, item: QTableWidgetItem):
        if not self._is_editing or item.column() != 0:
            return
        self._is_editing = False
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        fi = item.data(Qt.UserRole)
        new_name = item.text().strip()
        if fi and new_name and new_name != fi.name:
            ok = FileOperations.rename_item(fi.path, new_name)
            if ok:
                self.request_refresh.emit()
            else:
                item.setText(fi.display_name)
        elif fi:
            item.setText(fi.display_name)

    def get_selected_files(self) -> List[FileInfo]:
        rows = set(item.row() for item in self.selectedItems())
        selected = []
        for r in rows:
            name_item = self.item(r, 0)
            if name_item:
                fi = name_item.data(Qt.UserRole)
                if fi:
                    selected.append(fi)
        return selected

    def eventFilter(self, watched, event):
        if watched == self.viewport():
            et = event.type()
            if et == QEvent.Type.MouseButtonPress:
                epos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                if event.button() == Qt.LeftButton:
                    item = self.itemAt(epos)
                    if item is None:
                        if not (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                            self.clearSelection()
                        self._marquee_origin = epos
                        self.rubber_band.setGeometry(QRect(self._marquee_origin, QSize()))
                        self.rubber_band.show()
                        self._marquee_active = True
                        self._drag_start_pos = None
                        self._drag_start_global_pos = None
                        self._is_dragging_item = False
                        return True
                    else:
                        self._drag_start_pos = epos
                        self._drag_start_global_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                        self._is_dragging_item = False
                        self._marquee_active = False
                elif event.button() == Qt.RightButton:
                    item = self.itemAt(epos)
                    if item:
                        if not item.isSelected():
                            self.clearSelection()
                            self.selectRow(item.row())
                    else:
                        self.clearSelection()
                    self._marquee_active = False
                    return False

            elif et == QEvent.Type.MouseMove:
                epos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                if self._marquee_active and (event.buttons() & Qt.LeftButton):
                    rect = QRect(self._marquee_origin, epos).normalized()
                    self.rubber_band.setGeometry(rect)

                    selection = QItemSelection()
                    for r in range(self.rowCount()):
                        row_item = self.item(r, 0)
                        if row_item:
                            row_rect = self.visualItemRect(row_item)
                            full_row_rect = QRect(0, row_rect.y(), self.viewport().width(), row_rect.height())
                            if rect.intersects(full_row_rect):
                                top_left = self.model().index(r, 0)
                                bottom_right = self.model().index(r, self.columnCount() - 1)
                                selection.select(top_left, bottom_right)

                    flags = QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows
                    if (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                        flags = QItemSelectionModel.Select | QItemSelectionModel.Rows
                    self.selectionModel().select(selection, flags)

                    self.selection_changed.emit(self.get_selected_files())
                    return True
                elif getattr(self, "_is_dragging_item", False) or ((event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_global_pos", None) is not None):
                    self.mouseMoveEvent(event)
                    return True
                elif not (event.buttons() & Qt.LeftButton):
                    item = self.itemAt(epos)
                    current_row = item.row() if item else -1
                    if current_row != getattr(self, "_last_hovered_row", -1):
                        self._last_hovered_row = current_row
                        try:
                            from src.vitre_ui.dialogs.tooltip import VitreToolTipManager
                            if current_row >= 0:
                                r0 = self.item(current_row, 0)
                                tip_text = r0.toolTip() if r0 else ""
                                if tip_text and tip_text.strip():
                                    gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                                    if VitreToolTipManager.is_visible():
                                        VitreToolTipManager.show_for_widget(self.viewport(), tip_text.strip(), gp)
                            else:
                                if VitreToolTipManager.is_visible():
                                    VitreToolTipManager.hide_tooltip(immediate=True)
                        except Exception:
                            pass

            elif et == QEvent.Type.MouseButtonRelease:
                if getattr(self, "_is_dragging_item", False):
                    self.mouseReleaseEvent(event)
                    return True
                if self._marquee_active:
                    self._marquee_active = False
                    self.rubber_band.hide()
                    self.selection_changed.emit(self.get_selected_files())
                    return True

            elif et == QEvent.Type.MouseButtonDblClick:
                if event.button() == Qt.LeftButton:
                    epos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                    item = self.itemAt(epos)
                    if item:
                        fi = self.item(item.row(), 0).data(Qt.UserRole)
                        if fi:
                            self.item_opened.emit(fi)
                            return True

            elif et == QEvent.Type.ContextMenu:
                gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
                pos = self.viewport().mapFromGlobal(gp)
                item = self.itemAt(pos)
                if item:
                    r = item.row()
                    if not item.isSelected():
                        self.clearSelection()
                        self.selectRow(r)
                else:
                    self.clearSelection()
                self.context_menu_requested.emit(gp)
                return True

            elif et == QEvent.Type.DragEnter:
                self.dragEnterEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.DragMove:
                self.dragMoveEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.DragLeave:
                self.dragLeaveEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.Drop:
                self.dropEvent(event)
                return event.isAccepted()

            elif et == QEvent.Type.ToolTip:
                pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                item = self.itemAt(pos)
                self._last_hovered_row = item.row() if item else -1
                tip_text = ""
                if item:
                    tip_text = item.toolTip()
                    if not tip_text:
                        r0 = self.item(item.row(), 0)
                        if r0:
                            tip_text = r0.toolTip()
                if tip_text and tip_text.strip():
                    try:
                        from src.vitre_ui.dialogs.tooltip import VitreToolTipManager
                        VitreToolTipManager.show_for_widget(self.viewport(), tip_text.strip(), gp)
                        event.accept()
                        return True
                    except Exception:
                        pass
                else:
                    try:
                        from src.vitre_ui.dialogs.tooltip import VitreToolTipManager
                        VitreToolTipManager.hide_tooltip(immediate=True)
                    except Exception:
                        pass

            elif et == QEvent.Type.Leave:
                self._last_hovered_row = -1
                if getattr(self, "_hover_row", -1) != -1:
                    self._hover_row = -1
                    self.viewport().update()
                try:
                    from src.vitre_ui.dialogs.tooltip import VitreToolTipManager
                    VitreToolTipManager.schedule_leave_hide(40)
                except Exception:
                    pass

            elif et == QEvent.Type.KeyPress:
                if event.key() in (Qt.Key.Key_Delete, Qt.Key_Delete, Qt.Key.Key_Back, Qt.Key_Back):
                    if getattr(self, "_is_editing", False):
                        return super().eventFilter(watched, event)
                    if self.get_selected_files():
                        self.delete_requested.emit()
                        return True

        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and getattr(self, "_is_dragging_item", False):
            self._cancel_drag()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Delete, Qt.Key_Delete, Qt.Key.Key_Back, Qt.Key_Back):
            if getattr(self, "_is_editing", False):
                super().keyPressEvent(event)
                return
            if self.get_selected_files():
                self.delete_requested.emit()
                event.accept()
                return
        if event.key() == Qt.Key.Key_F5:
            self.request_refresh.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        pos = self.viewport().mapFromGlobal(gp)
        item = self.itemAt(pos)
        if item:
            r = item.row()
            if not item.isSelected():
                self.clearSelection()
                self.selectRow(r)
        else:
            self.clearSelection()
        self.context_menu_requested.emit(gp)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            row = self.rowAt(pos.y())
            ctrl = bool(event.modifiers() & Qt.ControlModifier)
            shift = bool(event.modifiers() & Qt.ShiftModifier)

            if row < 0:
                # Click on empty background below rows
                if not ctrl and not shift:
                    self.clearSelection()
                    self.selection_changed.emit([])
                self._marquee_origin = pos
                self.rubber_band.setGeometry(QRect(self._marquee_origin, QSize()))
                self.rubber_band.show()
                self._marquee_active = True
                self._drag_start_pos = None
                self._drag_start_global_pos = None
                self._is_dragging_item = False
                self._pending_single_select_row = None
                self.setFocus()
                event.accept()
                return
            else:
                self._drag_start_pos = pos
                self._drag_start_global_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                self._is_dragging_item = False
                self._marquee_active = False
                name_item = self.item(row, 0)
                is_selected = name_item.isSelected() if name_item else False
                idx = self.model().index(row, 0)

                if not ctrl and not shift:
                    if not is_selected:
                        self.selectionModel().select(idx, QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)
                        self.selectionModel().setCurrentIndex(idx, QItemSelectionModel.NoUpdate)
                        self.selection_changed.emit(self.get_selected_files())
                        self._pending_single_select_row = None
                    else:
                        # Already selected: keep multi-selection intact for possible drag,
                        # but collapse to this row on release if no drag occurred
                        self._pending_single_select_row = row
                    self.setFocus()
                    event.accept()
                    return
                elif ctrl:
                    self._pending_single_select_row = None
                    action = (QItemSelectionModel.Deselect if is_selected else QItemSelectionModel.Select) | QItemSelectionModel.Rows
                    self.selectionModel().select(idx, action)
                    self.selectionModel().setCurrentIndex(idx, QItemSelectionModel.NoUpdate)
                    self.selection_changed.emit(self.get_selected_files())
                    self.setFocus()
                    event.accept()
                    return
                elif shift:
                    self._pending_single_select_row = None
                    cur_idx = self.selectionModel().currentIndex()
                    anchor = cur_idx.row() if cur_idx.isValid() else 0
                    start_r = min(anchor, row)
                    end_r = max(anchor, row)
                    top_l = self.model().index(start_r, 0)
                    bot_r = self.model().index(end_r, self.columnCount() - 1)
                    sel = QItemSelection(top_l, bot_r)
                    action = (QItemSelectionModel.Select if ctrl else QItemSelectionModel.ClearAndSelect) | QItemSelectionModel.Rows
                    self.selectionModel().select(sel, action)
                    self.selectionModel().setCurrentIndex(idx, QItemSelectionModel.NoUpdate)
                    self.selection_changed.emit(self.get_selected_files())
                    self.setFocus()
                    event.accept()
                    return

        elif event.button() == Qt.RightButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            row = self.rowAt(pos.y())
            if row >= 0:
                name_item = self.item(row, 0)
                if name_item and not name_item.isSelected():
                    self.clearSelection()
                    self.selectRow(row)
                    self.setCurrentCell(row, 0)
                    self.selection_changed.emit(self.get_selected_files())
            else:
                self.clearSelection()
                self.selection_changed.emit([])
            self._marquee_active = False
            self.setFocus()

        super().mousePressEvent(event)

    def leaveEvent(self, event):
        if getattr(self, "_hover_row", -1) != -1:
            self._hover_row = -1
            self.viewport().update()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        row = self.rowAt(pos.y())
        if row != getattr(self, "_hover_row", -1):
            self._hover_row = row
            self.viewport().update()

        if self._marquee_active and (event.buttons() & Qt.LeftButton):
            rect = QRect(self._marquee_origin, pos).normalized()
            self.rubber_band.setGeometry(rect)

            selection = QItemSelection()
            for r in range(self.rowCount()):
                row_item = self.item(r, 0)
                if row_item:
                    row_rect = self.visualItemRect(row_item)
                    full_row_rect = QRect(0, row_rect.y(), self.viewport().width(), row_rect.height())
                    if rect.intersects(full_row_rect):
                        top_left = self.model().index(r, 0)
                        bottom_right = self.model().index(r, self.columnCount() - 1)
                        selection.select(top_left, bottom_right)

            flags = QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows
            if (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                flags = QItemSelectionModel.Select | QItemSelectionModel.Rows
            self.selectionModel().select(selection, flags)

            self.selection_changed.emit(self.get_selected_files())
            event.accept()
            return

        if getattr(self, "_is_dragging_item", False) and not (event.buttons() & Qt.LeftButton):
            self._cancel_drag()
            event.accept()
            return

        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_global_pos", None) is not None:
            cur_global = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = cur_global - self._drag_start_global_pos

            if not getattr(self, "_is_dragging_item", False):
                if delta.manhattanLength() >= QApplication.startDragDistance():
                    self._is_dragging_item = True
                    self._pending_single_select_row = None
                    self._safe_grab_mouse()
                    sel = self.get_selected_files()
                    if not sel and self._drag_start_pos:
                        r = self.rowAt(self._drag_start_pos.y())
                        if r >= 0:
                            item0 = self.item(r, 0)
                            if item0:
                                fi = item0.data(Qt.UserRole)
                                if fi:
                                    sel = [fi]

                    if sel:
                        if getattr(self, "_drag_ghost", None) is not None:
                            try:
                                self._drag_ghost.hide()
                                self._drag_ghost.deleteLater()
                            except Exception:
                                pass
                        self._drag_ghost = ListDragGhost(
                            count=len(sel),
                            icon_name=sel[0].icon_name,
                            name_text=sel[0].display_name,
                            theme=self.theme,
                            parent=self.viewport()
                        )
                        self._drag_ghost.show()
                        try:
                            from src.vitre_shell.services.cursor_service import cursor_service
                            self.setCursor(cursor_service.cursor("closedhand") or QCursor(Qt.ClosedHandCursor))
                        except Exception:
                            self.setCursor(QCursor(Qt.ClosedHandCursor))

            if getattr(self, "_is_dragging_item", False):
                vp_pos = self.viewport().mapFromGlobal(cur_global)
                if getattr(self, "_drag_ghost", None):
                    self._drag_ghost.move(vp_pos.x() + 14, vp_pos.y() + 14)

                sel_files = self.get_selected_files()
                sources = [fi.path for fi in sel_files if hasattr(fi, "path") and fi.path.exists()]
                target_row = -1
                hover_row = self.rowAt(vp_pos.y())
                if hover_row >= 0:
                    item0 = self.item(hover_row, 0)
                    if item0:
                        fi = item0.data(Qt.UserRole)
                        if fi and fi.is_dir and FileGridCard._can_accept_sources(fi.path, sources):
                            target_row = hover_row

                if target_row != getattr(self, "_drop_target_row", -1):
                    self._drop_target_row = target_row
                    self.viewport().update()

                self._update_sidebar_hover(cur_global, sources)
                event.accept()
                return

        super().mouseMoveEvent(event)

    def _safe_grab_mouse(self):
        try:
            if self.viewport().mouseGrabber() is None:
                self.viewport().grabMouse()
        except Exception:
            pass

    def _safe_release_mouse(self):
        try:
            if self.viewport().mouseGrabber() == self.viewport():
                self.viewport().releaseMouse()
        except Exception:
            pass

    def _cancel_drag(self):
        self._is_dragging_item = False
        self._drag_start_global_pos = None
        self._drag_start_pos = None
        self._safe_release_mouse()

        if getattr(self, "_drag_ghost", None):
            try:
                self._drag_ghost.hide()
                self._drag_ghost.deleteLater()
            except Exception:
                pass
            self._drag_ghost = None

        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("pointer") or QCursor(Qt.PointingHandCursor))
        except Exception:
            self.setCursor(QCursor(Qt.PointingHandCursor))

        self._drop_target_row = -1
        self._clear_sidebar_hover()
        self.viewport().update()

    def focusOutEvent(self, event):
        if getattr(self, "_is_dragging_item", False):
            self._cancel_drag()
        super().focusOutEvent(event)

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.ActivationChange, QEvent.Type.FocusOut):
            if getattr(self, "_is_dragging_item", False):
                self._cancel_drag()
        super().changeEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._marquee_active:
            self._marquee_active = False
            self.rubber_band.hide()
            self.selection_changed.emit(self.get_selected_files())
            event.accept()
            return

        if event.button() == Qt.LeftButton:
            if getattr(self, "_is_dragging_item", False):
                self._safe_release_mouse()
                self._is_dragging_item = False
                self._drag_start_global_pos = None
                self._drag_start_pos = None

                if getattr(self, "_drag_ghost", None):
                    try:
                        self._drag_ghost.hide()
                        self._drag_ghost.deleteLater()
                    except Exception:
                        pass
                    self._drag_ghost = None

                try:
                    from src.vitre_shell.services.cursor_service import cursor_service
                    self.setCursor(cursor_service.cursor("pointer") or QCursor(Qt.PointingHandCursor))
                except Exception:
                    self.setCursor(QCursor(Qt.PointingHandCursor))

                sel_files = self.get_selected_files()
                sources = [fi.path for fi in sel_files if hasattr(fi, "path") and fi.path.exists()]

                drop_row = getattr(self, "_drop_target_row", -1)
                self._drop_target_row = -1
                self._clear_sidebar_hover()
                self.viewport().update()

                cur_global = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                drop_sidebar = self._find_sidebar_drop_target(cur_global, sources)

                if drop_row >= 0 and sources:
                    item0 = self.item(drop_row, 0)
                    if item0:
                        target_fi = item0.data(Qt.UserRole)
                        if target_fi and target_fi.is_dir:
                            from src.vitre_files.core import FileOperations
                            ok = FileOperations.move_items(sources, target_fi.path, is_async=False)
                            if ok:
                                self.items_moved.emit(sources, target_fi.path)
                                self.request_refresh.emit()
                elif drop_sidebar and sources:
                    target_kind, target_path = drop_sidebar
                    from src.vitre_files.core import FileOperations
                    if target_kind == "trash":
                        ok = FileOperations.trash_or_delete_items(sources, is_async=False)
                    else:
                        ok = FileOperations.move_items(sources, target_path, is_async=False)
                    if ok:
                        self.items_moved.emit(sources, target_path)
                        self.request_refresh.emit()

                event.accept()
                return

            self._drag_start_global_pos = None
            self._drag_start_pos = None
            pending_row = getattr(self, "_pending_single_select_row", None)
            if pending_row is not None:
                self._pending_single_select_row = None
                self.clearSelection()
                self.selectRow(pending_row)
                self.setCurrentCell(pending_row, 0)
                self.selection_changed.emit(self.get_selected_files())
            event.accept()
            return

        super().mouseReleaseEvent(event)

    def _update_sidebar_hover(self, cur_global: QPoint, sources: List[Path]):
        hovered_w = QApplication.widgetAt(cur_global)
        nav_btn = None
        w = hovered_w
        while w is not None:
            if hasattr(w, "location_path") and hasattr(w, "loc_id"):
                nav_btn = w
                break
            w = w.parent()

        sidebar = None
        top_win = self.window()
        if hasattr(top_win, "content_widget") and hasattr(top_win.content_widget, "sidebar"):
            sidebar = top_win.content_widget.sidebar
        elif hasattr(self, "parent") and hasattr(self.parent(), "sidebar"):
            sidebar = self.parent().sidebar

        if sidebar and hasattr(sidebar, "findChildren"):
            from src.vitre_ui import VitreButton
            for btn in sidebar.findChildren(VitreButton):
                if hasattr(btn, "location_path"):
                    is_btn_over = (btn is nav_btn) and (
                        getattr(btn, "loc_id", None) == "trash" or FileGridCard._can_accept_sources(btn.location_path, sources)
                    )
                    if btn.property("drag_over") != is_btn_over:
                        btn.setProperty("drag_over", is_btn_over)
                        btn.style().unpolish(btn)
                        btn.style().polish(btn)
                        btn.update()

    def _clear_sidebar_hover(self):
        top_win = self.window()
        sidebar = None
        if hasattr(top_win, "content_widget") and hasattr(top_win.content_widget, "sidebar"):
            sidebar = top_win.content_widget.sidebar
        if sidebar and hasattr(sidebar, "findChildren"):
            from src.vitre_ui import VitreButton
            for btn in sidebar.findChildren(VitreButton):
                if btn.property("drag_over"):
                    btn.setProperty("drag_over", False)
                    btn.style().unpolish(btn)
                    btn.style().polish(btn)
                    btn.update()

    def _find_sidebar_drop_target(self, cur_global: QPoint, sources: List[Path]):
        w = QApplication.widgetAt(cur_global)
        while w is not None:
            if hasattr(w, "location_path") and hasattr(w, "loc_id"):
                if getattr(w, "loc_id", None) == "trash":
                    return ("trash", w.location_path)
                if FileGridCard._can_accept_sources(w.location_path, sources):
                    return ("sidebar", w.location_path)
            w = w.parent()
        return None

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            item = self.itemAt(pos)
            if item:
                fi = self.item(item.row(), 0).data(Qt.UserRole)
                if fi:
                    self.item_opened.emit(fi)
                    event.accept()
                    return
        super().mouseDoubleClickEvent(event)

    def _extract_drag_paths(self, mime: QMimeData) -> List[Path]:
        paths = []
        if mime.hasFormat("application/x-vitre-files"):
            try:
                raw = mime.data("application/x-vitre-files").data().decode("utf-8")
                paths = [Path(p) for p in json.loads(raw)]
            except Exception:
                pass
        elif mime.hasUrls():
            paths = [Path(u.toLocalFile()) for u in mime.urls() if u.toLocalFile()]
        elif mime.hasText():
            try:
                paths = [Path(p) for p in json.loads(mime.text())]
            except Exception:
                lines = [line.strip() for line in mime.text().splitlines() if line.strip()]
                paths = [Path(line) for line in lines]
        return [p for p in paths if p.exists()]

    def dragEnterEvent(self, event: QDragEnterEvent):
        sources = self._extract_drag_paths(event.mimeData())
        if sources:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent):
        sources = self._extract_drag_paths(event.mimeData())
        if not sources:
            super().dragMoveEvent(event)
            return

        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        item = self.itemAt(pos)
        target_row = -1
        if item:
            name_item = self.item(item.row(), 0)
            fi = name_item.data(Qt.UserRole) if name_item else None
            if fi and fi.is_dir:
                target_res = fi.path.resolve()
                can_drop = any(
                    s.resolve() != target_res
                    and not target_res.is_relative_to(s.resolve())
                    and s.resolve().parent != target_res
                    for s in sources
                )
                if can_drop:
                    target_row = item.row()

        if self._drop_target_row != target_row:
            self._drop_target_row = target_row
            self.viewport().update()

        event.acceptProposedAction()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        if getattr(self, "_drop_target_row", -1) != -1:
            self._drop_target_row = -1
            self.viewport().update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        if getattr(self, "_drop_target_row", -1) != -1:
            self._drop_target_row = -1
            self.viewport().update()

        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        sources = self._extract_drag_paths(event.mimeData())
        if not sources:
            super().dropEvent(event)
            return

        item = self.itemAt(pos)
        if item:
            name_item = self.item(item.row(), 0)
            fi = name_item.data(Qt.UserRole) if name_item else None
            if fi and fi.is_dir:
                target_res = fi.path.resolve()
                valid_sources = [
                    s for s in sources 
                    if s.resolve() != target_res 
                    and not target_res.is_relative_to(s.resolve()) 
                    and s.resolve().parent != target_res
                ]
                if valid_sources:
                    ok = FileOperations.move_items(valid_sources, fi.path, is_async=False)
                    if ok:
                        self.items_moved.emit(valid_sources, fi.path)
                        self.request_refresh.emit()
                event.acceptProposedAction()
                return

        # Dropped on empty space or non-directory row
        dest_path = self.current_path
        if dest_path:
            dest_res = dest_path.resolve()
            all_internal = all(s.resolve().parent == dest_res for s in sources)
            if all_internal:
                # Internal drag within the same folder: safe no-op! Never bubble to desktop!
                event.acceptProposedAction()
                return
            else:
                valid_sources = [
                    s for s in sources
                    if s.resolve() != dest_res
                    and not dest_res.is_relative_to(s.resolve())
                    and s.resolve().parent != dest_res
                ]
                if valid_sources:
                    ok = FileOperations.move_items(valid_sources, dest_path, is_async=False)
                    if ok:
                        self.items_moved.emit(valid_sources, dest_path)
                        self.request_refresh.emit()
        event.acceptProposedAction()

    def viewportEvent(self, event):
        et = event.type()
        if et == QEvent.Type.DragEnter:
            self.dragEnterEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.DragMove:
            self.dragMoveEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.DragLeave:
            self.dragLeaveEvent(event)
            return event.isAccepted()
        elif et == QEvent.Type.Drop:
            self.dropEvent(event)
            return event.isAccepted()
        return super().viewportEvent(event)

    def set_current_path(self, path: Optional[Path]):
        self.current_path = Path(path).resolve() if path else None

    def set_files(self, files: List[FileInfo], current_path: Optional[Path] = None):
        self._files = files
        if current_path:
            self.set_current_path(current_path)
        elif files and hasattr(files[0], "path") and files[0].path:
            self.set_current_path(files[0].path.parent)
        self.setUpdatesEnabled(False)
        self.blockSignals(True)
        try:
            self.setRowCount(len(files))

            icon_dim, row_h = self._get_icon_dim_and_height()
            self.setIconSize(QSize(icon_dim, icon_dim))
            self.verticalHeader().setDefaultSectionSize(row_h)

            mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
            icon_col = "#0284c7" if mode == "light" else "#38bdf8"

            for row, fi in enumerate(files):
                tip = fi.get_tooltip_text()
                # 1. Name with Icon (cached QIcon lookup)
                name_item = QTableWidgetItem(fi.display_name)
                name_item.setIcon(_get_cached_list_icon(fi.icon_name, icon_col, icon_dim))
                name_item.setData(Qt.UserRole, fi)
                name_item.setToolTip(tip)
                name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
                self.setItem(row, 0, name_item)

                # 2. Type
                type_item = QTableWidgetItem(fi.file_type)
                type_item.setToolTip(tip)
                type_item.setFlags(type_item.flags() & ~Qt.ItemIsEditable)
                self.setItem(row, 1, type_item)

                # 3. Modified Date
                date_item = QTableWidgetItem(fi.modified_str)
                date_item.setToolTip(tip)
                date_item.setFlags(date_item.flags() & ~Qt.ItemIsEditable)
                self.setItem(row, 2, date_item)

                # 4. Size
                size_item = QTableWidgetItem(fi.size_str)
                size_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                size_item.setToolTip(tip)
                size_item.setFlags(size_item.flags() & ~Qt.ItemIsEditable)
                self.setItem(row, 3, size_item)

            if hasattr(self, "_cut_paths") and self._cut_paths:
                self.update_cut_items(list(self._cut_paths))
        finally:
            self.blockSignals(False)
            self.setUpdatesEnabled(True)

    def update_cut_items(self, cut_paths: List[Path]):
        self._cut_paths = {p.resolve() for p in cut_paths}
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        cut_bg = QColor(15, 23, 42, 60) if is_light else QColor(0, 0, 0, 140)
        dim_fg = QColor("#64748b" if is_light else "#94a3b8")
        norm_fg = QColor("#0f172a" if is_light else "#ffffff")

        self.setUpdatesEnabled(False)
        try:
            for r in range(self.rowCount()):
                name_item = self.item(r, 0)
                if name_item:
                    fi = name_item.data(Qt.UserRole)
                    if fi:
                        is_cut = (fi.path.resolve() in self._cut_paths)
                        fg = dim_fg if is_cut else norm_fg
                        for c in range(self.columnCount()):
                            ci = self.item(r, c)
                            if ci:
                                if is_cut:
                                    ci.setBackground(cut_bg)
                                else:
                                    ci.setData(Qt.BackgroundRole, None)
                                ci.setForeground(fg)
        finally:
            self.setUpdatesEnabled(True)

    def _on_double_click(self, item: QTableWidgetItem):
        fi = self.item(item.row(), 0).data(Qt.UserRole)
        if fi:
            self.item_opened.emit(fi)

    def _on_selection_changed(self):
        selected = self.get_selected_files()
        self.selection_changed.emit(selected)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg_col = "rgba(255, 255, 255, 0.40)" if is_light else "rgba(10, 16, 26, 0.35)"
        text = "#0f172a" if is_light else "#ffffff"
        hdr_bg = "rgba(241, 245, 249, 0.75)" if is_light else "rgba(15, 23, 42, 0.55)"
        hdr_hover_bg = "rgba(255, 255, 255, 0.90)" if is_light else "rgba(30, 41, 59, 0.70)"
        hdr_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = "rgba(15, 23, 42, 0.75)" if is_light else "rgba(255, 255, 255, 0.70)"

        accent = getattr(self.theme, "accent", None) if self.theme else None
        if not accent:
            accent = "#0284c7" if is_light else "#38bdf8"
        hover_bg = "rgba(2, 132, 199, 0.10)" if is_light else "rgba(56, 189, 248, 0.12)"
        sel_bg = "rgba(2, 132, 199, 0.22)" if is_light else "rgba(56, 189, 248, 0.25)"
        sel_hover_bg = "rgba(2, 132, 199, 0.30)" if is_light else "rgba(56, 189, 248, 0.35)"
        sel_border = accent

        tip_bg = "rgba(255, 255, 255, 0.95)" if is_light else "rgba(15, 23, 42, 0.95)"
        tip_border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.18)"

        if hasattr(self, "row_delegate") and self.row_delegate:
            if is_light:
                self.row_delegate.hover_color = QColor(2, 132, 199, 28)
                self.row_delegate.sel_hover_overlay = QColor(2, 132, 199, 25)
            else:
                self.row_delegate.hover_color = QColor(56, 189, 248, 30)
                self.row_delegate.sel_hover_overlay = QColor(255, 255, 255, 20)

        f_size = "12.5px"
        i_pad = "2px 8px"
        sz = getattr(self, "_icon_size", IconSize.MEDIUM)
        if sz == IconSize.SMALL:
            f_size = "11px"
            i_pad = "1px 6px"
        elif sz == IconSize.LARGE:
            f_size = "13.5px"
            i_pad = "4px 10px"

        sb_css = get_scrollbar_stylesheet(is_dark=(not is_light), thickness=8)

        self.setStyleSheet(f"""
            QTableWidget#filesListView {{
                background-color: {bg_col};
                border: none;
                outline: none;
                color: {text};
                font-size: {f_size};
            }}
            QTableWidget#filesListView:focus {{
                border: none;
                outline: none;
            }}
            QTableWidget#filesListView > QWidget > QWidget {{
                background: transparent;
            }}
            QHeaderView {{
                background-color: {hdr_bg};
                border: none;
                border-bottom: 1px solid {hdr_border};
            }}
            QHeaderView::section {{
                background-color: {hdr_bg};
                border: none;
                border-bottom: 1px solid {hdr_border};
                border-right: 1px solid {hdr_border};
                padding: 6px 12px;
                font-weight: 600;
                font-size: 12px;
                color: {hdr_col};
            }}
            QHeaderView::section:hover {{
                background-color: {hdr_hover_bg};
                color: {text};
            }}
            QTableWidget::item {{
                padding: {i_pad};
                border: none;
                outline: none;
                border-radius: 4px;
            }}
            QTableWidget::item:focus {{
                border: none;
                outline: none;
            }}
            QTableWidget::item:hover {{
                background-color: transparent;
                border: none;
                outline: none;
            }}
            QTableWidget::item:selected {{
                background-color: {sel_bg};
                color: {text};
                border: none;
                outline: none;
            }}
            QTableWidget::item:selected:hover {{
                background-color: {sel_bg};
                color: {text};
                border: none;
                outline: none;
            }}
            QTableWidget::item:selected:active {{
                background-color: {sel_bg};
                color: {text};
                border: none;
                outline: none;
            }}
            QTableWidget::item:selected:!active {{
                background-color: {sel_bg};
                color: {text};
                border: none;
                outline: none;
            }}
            QRubberBand {{
                background: {sel_bg};
                border: 1.5px solid {sel_border};
                border-radius: 4px;
            }}
            QToolTip {{
                background-color: {tip_bg};
                color: {text};
                border: 1px solid {tip_border};
                border-radius: 8px;
                padding: 6px 10px;
                font-size: 12px;
            }}
            {sb_css}
        """)
        apply_vitre_scrollbar_style(self, is_dark=(not is_light), thickness=8)
        if self.viewport():
            self.viewport().setStyleSheet("background: transparent;")

    def apply_palette(self, palette):
        self.update_theme(palette)

    def retranslate_ui(self):
        """Retranslates table headers and rows upon language change."""
        self.setHorizontalHeaderLabels([_("Name"), _("Type"), _("Modified Date"), _("Size")])
        for r in range(self.rowCount()):
            item = self.item(r, 0)
            if item:
                fi = item.data(Qt.UserRole)
                if fi:
                    if hasattr(fi, "retranslate"):
                        fi.retranslate()
                    item.setText(fi.display_name)
                    tip = fi.get_tooltip_text()
                    for col in range(self.columnCount()):
                        ci = self.item(r, col)
                        if ci:
                            ci.setToolTip(tip)
            type_item = self.item(r, 1)
            if type_item:
                fi = self.item(r, 0).data(Qt.UserRole) if self.item(r, 0) else None
                if fi:
                    type_item.setText(fi.file_type)

