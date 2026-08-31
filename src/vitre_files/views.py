"""
Vitre Files - Grid and List File Views
High-resolution Grid cards with marquee multi-selection and detailed List view with column sorting.
"""

from pathlib import Path
from typing import List, Optional, Set

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
    QGridLayout, QMenu, QRubberBand, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QApplication, QStackedWidget
)
from PySide6.QtCore import Qt, Signal, QSize, QPoint, QRect, QMimeData, QEvent
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QCursor, QDrag, QMouseEvent,
    QKeyEvent, QAction
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_files.file_model import FileInfo, ViewMode, SortField, SortOrder
from src.vitre_files.operations import FileOperations, clipboard
from src.vitre_files.dialogs import FilePropertiesDialog, NewItemDialog


class FileGridCard(QFrame):
    """
    Card item representing a file/folder in the Grid View.
    """
    clicked = Signal(object, object)  # (FileInfo, QMouseEvent)
    double_clicked = Signal(object)   # (FileInfo)
    context_menu_requested = Signal(object, object)  # (FileInfo, QPoint)

    def __init__(self, file_info: FileInfo, theme=None, parent=None):
        super().__init__(parent)
        self.file_info = file_info
        self.theme = theme
        self.setObjectName("fileGridCard")
        self.setFixedSize(100, 96)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{file_info.name}\n{_('Type')}: {file_info.file_type}\n{_('Size')}: {file_info.size_str}\n{_('Modified')}: {file_info.modified_str}")

        self._is_selected = False
        self._drag_start_pos: Optional[QPoint] = None
        self.no_drag_scroll = True

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignCenter)

        # 1. Icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(44, 44)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl, 0, Qt.AlignCenter)

        # 2. Text Label
        self.name_lbl = QLabel(self.file_info.name, self)
        self.name_lbl.setObjectName("cardName")
        self.name_lbl.setAlignment(Qt.AlignCenter | Qt.AlignTop)
        self.name_lbl.setWordWrap(True)
        self.name_lbl.setMaximumHeight(32)
        self.name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.name_lbl, 1, Qt.AlignHCenter)

    def set_selected(self, selected: bool):
        self._is_selected = selected
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def is_selected(self) -> bool:
        return self._is_selected

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.pos()
            self.clicked.emit(self.file_info, event)
            event.accept()
            return
        elif event.button() == Qt.RightButton:
            if not self._is_selected:
                self.clicked.emit(self.file_info, event)
            # Do NOT emit context_menu_requested here to prevent duplicate menu stacking;
            # contextMenuEvent will handle it cleanly.
            event.accept()
            return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        if not self._is_selected:
            self.clicked.emit(self.file_info, None)
        self.context_menu_requested.emit(self.file_info, gp)
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit(self.file_info)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if (event.buttons() & Qt.LeftButton) and self._drag_start_pos:
            if (event.pos() - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                drag = QDrag(self)
                mime = QMimeData()
                mime.setText(str(self.file_info.path))
                drag.setMimeData(mime)
                pix = SvgIconHelper.pixmap(self.file_info.icon_name, "#38bdf8", 32)
                drag.setPixmap(pix)
                drag.setHotSpot(QPoint(16, 16))
                drag.exec(Qt.CopyAction | Qt.MoveAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        text_col = "#0f172a" if is_light else "#ffffff"
        icon_col = "#0284c7" if is_light else "#38bdf8"
        hover_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
        sel_bg = "rgba(56, 189, 248, 0.20)"
        sel_border = "#38bdf8"

        self.setStyleSheet(f"""
            QFrame#fileGridCard {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 8px;
            }}
            QFrame#fileGridCard:hover {{
                background: {hover_bg};
                border: 1px solid rgba(255, 255, 255, 0.08);
            }}
            QFrame#fileGridCard[selected="true"] {{
                background: {sel_bg};
                border: 1px solid {sel_border};
            }}
            QLabel#cardName {{
                color: {text_col};
                font-size: 11.5px;
                font-weight: 500;
                background: transparent;
            }}
        """)

        # Icon
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.file_info.icon_name, icon_col, 38))


class FilesGridView(QScrollArea):
    """
    Grid View hosting file cards with marquee multi-selection.
    """
    item_opened = Signal(object)          # (FileInfo)
    selection_changed = Signal(list)     # (List[FileInfo])
    context_menu_requested = Signal(object) # (QPoint)
    request_refresh = Signal()

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("filesGridView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.no_drag_scroll = True

        if self.viewport():
            self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
            self.viewport().setAutoFillBackground(False)
            self.viewport().no_drag_scroll = True

        self._files: List[FileInfo] = []
        self._cards: List[FileGridCard] = []
        self._selected_items: List[FileInfo] = []

        # Marquee Rubber Band parented to viewport
        self.rubber_band = QRubberBand(QRubberBand.Rectangle, self.viewport())
        self.rubber_band_origin = QPoint()
        self._marquee_active = False

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        self.container = QWidget(self)
        self.container.setObjectName("gridContainer")
        self.container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.container.setStyleSheet("QWidget#gridContainer { background: transparent; }")
        self.container.no_drag_scroll = True
        
        self.grid_layout = QGridLayout(self.container)
        self.grid_layout.setContentsMargins(14, 14, 14, 14)
        self.grid_layout.setSpacing(10)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.setWidget(self.container)

        # Install event filters to guarantee marquee selection and context menus
        self.viewport().installEventFilter(self)
        self.container.installEventFilter(self)

    def set_files(self, files: List[FileInfo]):
        self._files = files
        self._selected_items.clear()
        self.selection_changed.emit([])

        # Clear existing cards
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._cards.clear()

        cols = max(1, (self.width() - 32) // 110)
        for i, fi in enumerate(files):
            card = FileGridCard(fi, theme=self.theme, parent=self.container)
            card.clicked.connect(self._on_card_clicked)
            card.double_clicked.connect(self.item_opened.emit)
            card.context_menu_requested.connect(lambda fi, gp: self.context_menu_requested.emit(gp))
            self.grid_layout.addWidget(card, i // cols, i % cols)
            self._cards.append(card)

        if not files:
            empty = QLabel(_("This folder is empty"), self.container)
            empty.setObjectName("emptyLabel")
            empty.setStyleSheet("color: rgba(255, 255, 255, 0.40); font-size: 13px; padding: 40px;")
            empty.setAlignment(Qt.AlignCenter)
            self.grid_layout.addWidget(empty, 0, 0, 1, max(1, cols))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._files:
            cols = max(1, (self.width() - 32) // 110)
            for i, card in enumerate(self._cards):
                self.grid_layout.removeWidget(card)
                self.grid_layout.addWidget(card, i // cols, i % cols)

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
                idx_start = [c.file_info for c in self._cards].index(self._selected_items[0])
                idx_end = [c.file_info for c in self._cards].index(file_info)
                lo, hi = min(idx_start, idx_end), max(idx_start, idx_end)
                self._selected_items = [self._cards[i].file_info for i in range(lo, hi + 1)]
            except ValueError:
                self._selected_items = [file_info]
        else:
            self._selected_items = [file_info]

        self._sync_card_selection()
        self.selection_changed.emit(self._selected_items)

    def _sync_card_selection(self):
        for card in self._cards:
            card.set_selected(card.file_info in self._selected_items)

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
                    self.rubber_band_origin = vp_pos
                    self.rubber_band.setGeometry(QRect(self.rubber_band_origin, QSize()))
                    self.rubber_band.show()
                    self._marquee_active = True
                    return True
                elif event.button() == Qt.RightButton:
                    self.clear_selection()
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

        return super().eventFilter(watched, event)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        bg_col = "rgba(255, 255, 255, 0.40)" if is_light else "rgba(10, 16, 26, 0.35)"
        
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
        """)
        if self.viewport():
            self.viewport().setStyleSheet("background: transparent;")
        for card in self._cards:
            card.update_theme(self.theme)


class FilesListView(QTableWidget):
    """
    Detailed column List View for files and folders.
    """
    item_opened = Signal(object)          # (FileInfo)
    selection_changed = Signal(list)     # (List[FileInfo])
    context_menu_requested = Signal(object) # (QPoint)
    request_refresh = Signal()

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("filesListView")
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels([_("Name"), _("Size"), _("Type"), _("Modified")])
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setShowGrid(False)
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.no_drag_scroll = True
        if self.viewport():
            self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
            self.viewport().setAutoFillBackground(False)
            self.viewport().no_drag_scroll = True

        self._files: List[FileInfo] = []
        self.itemDoubleClicked.connect(self._on_double_click)
        self.itemSelectionChanged.connect(self._on_selection_changed)

        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_custom_context_menu)

        self.update_theme(self.theme)

    def _on_custom_context_menu(self, pos: QPoint):
        item = self.itemAt(pos)
        if item:
            r = item.row()
            if not self.isItemSelected(item):
                self.clearSelection()
                self.selectRow(r)
        else:
            self.clearSelection()
        gp = self.viewport().mapToGlobal(pos)
        self.context_menu_requested.emit(gp)

    def set_files(self, files: List[FileInfo]):
        self._files = files
        self.setRowCount(len(files))

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        icon_col = "#0284c7" if mode == "light" else "#38bdf8"

        for row, fi in enumerate(files):
            # 1. Name with Icon
            name_item = QTableWidgetItem(fi.name)
            name_item.setIcon(SvgIconHelper.icon(fi.icon_name, icon_col, 16))
            name_item.setData(Qt.UserRole, fi)
            self.setItem(row, 0, name_item)

            # 2. Size
            size_item = QTableWidgetItem(fi.size_str)
            size_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.setItem(row, 1, size_item)

            # 3. Type
            type_item = QTableWidgetItem(fi.file_type)
            self.setItem(row, 2, type_item)

            # 4. Modified Date
            date_item = QTableWidgetItem(fi.modified_str)
            self.setItem(row, 3, date_item)

            self.setRowHeight(row, 32)

    def _on_double_click(self, item: QTableWidgetItem):
        fi = self.item(item.row(), 0).data(Qt.UserRole)
        if fi:
            self.item_opened.emit(fi)

    def _on_selection_changed(self):
        rows = set(item.row() for item in self.selectedItems())
        selected = []
        for r in rows:
            name_item = self.item(r, 0)
            if name_item:
                fi = name_item.data(Qt.UserRole)
                if fi:
                    selected.append(fi)
        self.selection_changed.emit(selected)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg_col = "rgba(255, 255, 255, 0.40)" if is_light else "rgba(10, 16, 26, 0.35)"
        text = "#0f172a" if is_light else "#ffffff"
        hdr_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        hdr_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = "rgba(15, 23, 42, 0.60)" if is_light else "rgba(255, 255, 255, 0.50)"
        sel_bg = "rgba(56, 189, 248, 0.20)"

        self.setStyleSheet(f"""
            QTableWidget#filesListView {{
                background: {bg_col};
                border: none;
                color: {text};
                font-size: 12.5px;
            }}
            QTableWidget#filesListView > QWidget > QWidget {{
                background: transparent;
            }}
            QHeaderView::section {{
                background: {hdr_bg};
                border: none;
                border-bottom: 1px solid {hdr_border};
                padding: 6px 10px;
                font-weight: 600;
                font-size: 12px;
                color: {hdr_col};
            }}
            QTableWidget::item {{
                padding: 2px 8px;
                border-radius: 4px;
            }}
            QTableWidget::item:selected {{
                background: {sel_bg};
                color: {text};
            }}
        """)
        if self.viewport():
            self.viewport().setStyleSheet("background: transparent;")
