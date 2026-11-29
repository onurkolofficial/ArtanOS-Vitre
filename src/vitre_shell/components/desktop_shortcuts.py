"""
Desktop Shortcuts Layer and Items for Vitre Desktop Environment.
"""
import json
import logging
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

logger = logging.getLogger("ArtanOS.Desktop")

from PySide6.QtWidgets import (
    QWidget, QToolButton, QMenu, QApplication,
    QGraphicsDropShadowEffect, QSizePolicy, QToolTip,
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QPoint, QEvent, QMimeData,
    QFileSystemWatcher, QUrl, QThread,
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush, QAction, QDrag, QDragEnterEvent, QDragMoveEvent, QDragLeaveEvent, QDropEvent,
    QKeySequence, QGuiApplication,
)

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui.core.svgicons import SvgIconHelper, get_icon_for_file
from src.vitre_shell.components.common import (
    _extract_drag_paths, _get_icon_for_desktop_file, ClickableIconLabel, _rgba_to_qcolor
)
from src.vitre_ui.surfaces.desktop import (
    VitreDesktopShortcut,
    VitreDesktopSurface,
    VitreRubberBand,
)
from src.vitre_ui.controls.input import VitreInput


STANDARD_XDG_NAMES = {
    # English
    "desktop": "Desktop",
    "downloads": "Downloads",
    "documents": "Documents",
    "pictures": "Pictures",
    "music": "Music",
    "videos": "Videos",
    "templates": "Templates",
    "public": "Public",
    "trash": "Trash",
    "home": "Home",
    # Turkish
    "masaüstü": "Desktop",
    "indirilenler": "Downloads",
    "belgeler": "Documents",
    "resimler": "Pictures",
    "müzik": "Music",
    "videolar": "Videos",
    "şablonlar": "Templates",
    "genel": "Public",
    "çöp kutusu": "Trash",
    "ev": "Home",
}


def _update_desktop_file_name(desktop_file: Path, new_name: str):
    """Updates the Name= and Name[<current_locale>]= values inside a .desktop file."""
    if not desktop_file.exists():
        return
    try:
        from src.vitre_shell.core.i18n import get_current_language
        raw_lang = (get_current_language() or "en").lower()
        curr_lang = raw_lang.split("_")[0].split("-")[0]
    except Exception:
        raw_lang = "en"
        curr_lang = "en"

    try:
        content = desktop_file.read_text(encoding="utf-8", errors="ignore")
        lines = content.splitlines()
        new_lines = []
        found_desktop_entry = False
        in_main_section = False
        name_updated = False
        lang_updated = False

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("["):
                if in_main_section:
                    if not name_updated:
                        new_lines.append(f"Name={new_name}")
                        name_updated = True
                    if curr_lang not in ("en", "") and not lang_updated:
                        new_lines.append(f"Name[{curr_lang}]={new_name}")
                        lang_updated = True
                in_main_section = (stripped.lower() == "[desktop entry]")
                if in_main_section:
                    found_desktop_entry = True
                new_lines.append(line)
                continue

            if in_main_section:
                if stripped.startswith("Name=") and not stripped.startswith("Name["):
                    new_lines.append(f"Name={new_name}")
                    name_updated = True
                    continue
                if stripped.startswith(f"Name[{curr_lang}]=") or stripped.startswith(f"Name[{raw_lang}]="):
                    new_lines.append(f"Name[{curr_lang}]={new_name}")
                    lang_updated = True
                    continue

            new_lines.append(line)

        if in_main_section or not found_desktop_entry:
            if not found_desktop_entry:
                new_lines.insert(0, "[Desktop Entry]")
            if not name_updated:
                new_lines.append(f"Name={new_name}")
            if curr_lang not in ("en", "") and not lang_updated:
                new_lines.append(f"Name[{curr_lang}]={new_name}")

        desktop_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    except Exception:
        pass


class DesktopShortcutItem(VitreDesktopShortcut):
    def __init__(
        self,
        name: str,
        icon_name: str,
        exec_cmd: str,
        bridge=None,
        theme=None,
        layer=None,
        file_path: Optional[Path] = None,
        parent=None,
        is_special: bool = False,
        special_id: Optional[str] = None,
    ):
        effective_parent = parent or layer
        if theme is None:
            from src.vitre_shell.core.theme import Theme
            from src.vitre_shell.core.config import config as app_config
            theme = Theme(app_config)
        super().__init__(
            name=name,
            icon_name=icon_name,
            parent=effective_parent,
            theme=theme,
            layer=layer,
            file_path=file_path,
            is_special=is_special,
            special_id=special_id,
        )
        if self.isWindow() and effective_parent is not None and not effective_parent.isWindow():
            try:
                self.setParent(effective_parent)
            except Exception:
                pass
        self.file_path = Path(file_path) if file_path else None
        self.exec_cmd = exec_cmd
        self.bridge = bridge
        self.theme = theme
        self.layer = layer
        self.icon_name = icon_name
        self.is_special = is_special
        self.special_id = special_id
        self.raw_name = name
        self.base_w = 88
        self.base_h = 82

        self.setObjectName("desktopShortcut")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        super().setText(name)

        from src.vitre_shell.core.config import config as app_config
        self.icon_size = getattr(layer, "current_icon_size", int(app_config.get("desktop.iconSize", 44)))
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFocusPolicy(Qt.StrongFocus)
        is_droppable = bool(self.file_path and self.file_path.is_dir()) or getattr(self, "special_id", None) == "trash"
        self.setAcceptDrops(is_droppable)

        self._drag_start_global_pos = None
        self._ctrl_at_press = False
        self._was_selected_at_press = False
        self._is_renaming = False
        self._is_cut = False
        self._is_dragging_item = False
        self._drag_buttons = []
        self._drag_start_positions = {}

        # Vitre UI Inline Rename Editor (no clear button, auto-expanding geometry)
        parent_widget = self.layer if self.layer else self
        self.name_edit = VitreInput(parent=parent_widget, clear_button=False)
        self.name_edit.setObjectName("desktopShortcutEdit")
        self.name_edit.setAlignment(Qt.AlignCenter)
        self.name_edit.setClearButtonEnabled(False)
        self.name_edit.setCursor(QCursor(Qt.IBeamCursor))
        self.name_edit.setFocusPolicy(Qt.StrongFocus)
        self.name_edit.setMinimumHeight(24)
        self.name_edit.setMaximumHeight(32)
        self.name_edit.hide()
        self.name_edit.installEventFilter(self)
        self.name_edit.textChanged.connect(self._sync_rename_geometry)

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
        if hasattr(self, "name_edit") and getattr(self, "_is_renaming", False):
            self._sync_rename_geometry()
        self.update_theme()
        self.update_icon()
        self._update_display_mode()

    def _is_focused(self) -> bool:
        return (self.property("selected") is True) or self.hasFocus()

    def _update_display_mode(self):
        is_foc = self._is_focused()
        if is_foc:
            if not getattr(self, "_is_renaming", False):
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
        else:
            if self.height() != self.base_h or self.width() != self.base_w:
                self.setFixedSize(self.base_w, self.base_h)
        self.update()

    def set_selected(self, selected: bool):
        if self.property("selected") != selected:
            self.setProperty("selected", selected)
            self.style().unpolish(self)
            self.style().polish(self)
        self._update_display_mode()

    def set_cut(self, is_cut: bool):
        self._is_cut = is_cut
        self.setProperty("cut", is_cut)
        self.style().unpolish(self)
        self.style().polish(self)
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
        return getattr(self, "_is_cut", False) or (self.property("cut") is True)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self._update_display_mode()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._update_display_mode()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def update_icon(self):
        """Refreshes shortcut icon honoring the active icon theme and icon size."""
        if self.file_path and not getattr(self, "is_special", False):
            self.icon_name = _get_icon_for_desktop_file(self.file_path)
        icon_sz = getattr(self, "icon_size", 44)
        icon_col = SvgIconHelper.get_theme_color(self.icon_name, "#38bdf8")
        icon = SvgIconHelper.icon(self.icon_name, icon_col, icon_sz)
        self.setIcon(icon)
        self.update()

    def update_theme(self):
        edit_bg = "rgba(255, 255, 255, 0.95)" if getattr(self.theme, "mode", "dark") == "light" else "rgba(15, 23, 42, 0.95)"
        edit_fg = getattr(self.theme, "text", "#ffffff")
        accent = getattr(self.theme, "accent", "#38bdf8")
        edit_style = f"""
            QLineEdit#desktopShortcutEdit {{
                background: {edit_bg};
                border: 1.5px solid {accent};
                border-radius: 6px;
                color: {edit_fg};
                font-size: 11px;
                font-weight: 600;
                padding: 2px 6px;
                selection-background-color: {accent};
                selection-color: #ffffff;
            }}
        """
        self.setStyleSheet(f"""
            QToolButton#desktopShortcut {{
                background-color: transparent;
                border: none;
                color: transparent;
            }}
            {edit_style}
        """)
        self.style().unpolish(self)
        self.style().polish(self)
        if hasattr(self, "name_edit") and self.name_edit:
            self.name_edit.theme = self.theme
            self.name_edit.setStyleSheet(edit_style)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        is_selected = self.property("selected") is True
        is_cut = getattr(self, "_is_cut", False) or (self.property("cut") is True)
        is_drag_over = self.property("drag_over") is True
        is_dragging = self.property("dragging") is True
        is_hover = self.underMouse()
        is_foc = self._is_focused()

        if is_dragging:
            painter.setOpacity(0.85)

        accent = getattr(self.theme, "accent", "#3b82f6")

        # 1. Background selection / hover card
        card_rect = self.rect().adjusted(1, 1, -1, -1)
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
            fill_col = QColor(0, 0, 0, 160 if not is_hover else 200)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(QColor(accent), 1.5, Qt.DashLine))
            painter.drawRoundedRect(card_rect, 8, 8)
        elif is_selected or is_foc:
            if not getattr(self, "_is_renaming", False):
                fill_col = QColor(accent)
                fill_col.setAlphaF(0.35 if is_hover else 0.25)
                painter.setBrush(QBrush(fill_col))
                painter.setPen(QPen(QColor(accent), 1.5))
                painter.drawRoundedRect(card_rect, 8, 8)
            else:
                fill_col = QColor(accent)
                fill_col.setAlphaF(0.12)
                painter.setBrush(QBrush(fill_col))
                painter.setPen(QPen(QColor(accent), 1.0, Qt.DashLine))
                painter.drawRoundedRect(card_rect, 8, 8)
        elif is_hover:
            fill_col = QColor(accent)
            fill_col.setAlphaF(0.12)
            border_col = QColor(accent)
            border_col.setAlphaF(0.35)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(QPen(border_col, 1.5))
            painter.drawRoundedRect(card_rect, 8, 8)

        # 2. Icon
        icon_sz = getattr(self, "icon_size", 44)
        icon_x = (self.width() - icon_sz) // 2
        icon_y = 6
        icon = self.icon()
        if not icon.isNull():
            icon.paint(painter, icon_x, icon_y, icon_sz, icon_sz)

        # 3. Text (only when not renaming)
        if not getattr(self, "_is_renaming", False):
            font_px = 11 if icon_sz <= 36 else (13 if icon_sz >= 56 else 12)
            font = QFont(self.font())
            font.setPixelSize(font_px)
            font.setBold(True)
            painter.setFont(font)
            fm = QFontMetrics(font)

            text_top = icon_y + icon_sz + 4
            text_x = 4
            text_w = max(10, self.width() - 8)
            raw = self.raw_name or ""

            if is_foc:
                display_text = raw
                words = raw.split()
                has_long_word = any(fm.horizontalAdvance(w) > text_w for w in words)
                flags = (Qt.TextWordWrap | Qt.TextWrapAnywhere | Qt.AlignHCenter | Qt.AlignTop) if has_long_word else (Qt.TextWordWrap | Qt.AlignHCenter | Qt.AlignTop)
                text_rect = QRect(text_x, text_top, text_w, max(20, self.height() - text_top - 4))
            else:
                display_text = fm.elidedText(raw, Qt.ElideMiddle, text_w)
                flags = Qt.AlignHCenter | Qt.AlignTop
                text_rect = QRect(text_x, text_top, text_w, max(20, self.height() - text_top - 4))

            # 1px border / drop shadow for distinct readability across all wallpapers
            outline_color = QColor(0, 0, 0, 200)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
                painter.setPen(outline_color)
                painter.drawText(text_rect.translated(dx, dy), flags, display_text)

            painter.setPen(QColor(255, 255, 255))
            painter.drawText(text_rect, flags, display_text)

    def _can_accept_drop(self, mime: QMimeData) -> bool:
        if getattr(self, "special_id", None) == "trash":
            sources = _extract_drag_paths(mime)
            return bool(sources)
        if not self.file_path or not self.file_path.is_dir():
            return False
        sources = _extract_drag_paths(mime)
        if not sources:
            return False
        target_res = self.file_path.resolve()
        for src in sources:
            src_res = src.resolve()
            if src_res == target_res or target_res.is_relative_to(src_res) or src_res.parent == target_res:
                return False
        return True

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

        if self._can_accept_drop(event.mimeData()):
            sources = _extract_drag_paths(event.mimeData())
            if getattr(self, "special_id", None) == "trash":
                from src.vitre_files.core import FileOperations
                ok = FileOperations.trash_or_delete_items(sources, is_async=True)
                if ok:
                    if self.layer:
                        self.layer.load_desktop_items()
                    if self.bridge:
                        try:
                            self.bridge.play_sound("trash")
                        except Exception:
                            pass
                event.acceptProposedAction()
                return

            target_res = self.file_path.resolve()
            valid_sources = [
                s for s in sources
                if s.resolve() != target_res
                and not target_res.is_relative_to(s.resolve())
                and s.resolve().parent != target_res
            ]
            if valid_sources:
                from src.vitre_files.core import FileOperations
                ok = FileOperations.move_items(valid_sources, self.file_path, is_async=True)
                if ok:
                    if self.layer:
                        self.layer.load_desktop_items()
                    from src.vitre_shell.core.config import config
                    if config.get("notifications.allEvents", False) and self.bridge and hasattr(self.bridge, "show_notification"):
                        self.bridge.show_notification({
                            "app_name": "ArtanOS",
                            "summary": _("Files Moved"),
                            "body": _("Moved to {folder}").format(folder=self.file_path.name),
                            "timeout_ms": 10000,
                        })
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def mousePressEvent(self, event):
        if getattr(self, "_is_renaming", False):
            layer = self.layer or self.parentWidget()
            if layer and hasattr(self, "name_edit") and self.name_edit and self.name_edit.isVisible():
                pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                click_layer_pos = self.mapTo(layer, pos)
                if self.name_edit.geometry().contains(click_layer_pos):
                    self.name_edit.raise_()
                    self.name_edit.setFocus()
                    event.ignore()
                    return
            self._commit_rename()
            event.accept()
            return

        desktop = self.window()
        if desktop and hasattr(desktop, "window_manager") and desktop.window_manager:
            desktop.window_manager.clear_active_focus()
        self.setFocus()
        if event.button() == Qt.LeftButton:
            self._drag_start_global_pos = event.globalPosition().toPoint()
            self._ctrl_at_press = bool(event.modifiers() & Qt.ControlModifier)
            self._was_selected_at_press = self.property("selected") is True
            self._is_dragging_item = False
            self._drag_buttons = []
            self._drag_start_positions = {}

            if not self._ctrl_at_press:
                if not self._was_selected_at_press:
                    if self.layer:
                        self.layer.clear_selection()
                        self.layer.select_button(self)

            event.accept()
            return
        elif event.button() == Qt.RightButton:
            self.setFocus()
            if not (self.property("selected") is True) and not (event.modifiers() & Qt.ControlModifier):
                if self.layer:
                    self.layer.clear_selection()
                    self.layer.select_button(self)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if getattr(self, "_is_renaming", False):
            super().mouseMoveEvent(event)
            return

        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_global_pos", None) is not None:
            cur_global = event.globalPosition().toPoint()
            delta = cur_global - self._drag_start_global_pos

            if not getattr(self, "_is_dragging_item", False):
                if delta.manhattanLength() >= QApplication.startDragDistance():
                    self._is_dragging_item = True
                    layer = self.layer or self.parentWidget()
                    selected_btns = layer.selected_buttons() if layer and hasattr(layer, "selected_buttons") else []
                    if self not in selected_btns:
                        selected_btns = [self]
                    self._drag_buttons = selected_btns
                    self._drag_start_positions = {b: b.pos() for b in selected_btns}
                    for b in selected_btns:
                        b.raise_()
                        b.setProperty("dragging", True)
                        b.style().unpolish(b)
                        b.style().polish(b)
                        b.update()
                    try:
                        from src.vitre_shell.services.cursor_service import cursor_service
                        self.setCursor(cursor_service.cursor("closedhand") or QCursor(Qt.ClosedHandCursor))
                    except Exception:
                        self.setCursor(QCursor(Qt.ClosedHandCursor))

            if getattr(self, "_is_dragging_item", False):
                layer = self.layer or self.parentWidget()
                max_w = layer.width() if layer else 1920
                max_h = layer.height() if layer else 1080
                for b, orig_pos in self._drag_start_positions.items():
                    nx = max(4, min(max_w - b.width() - 4, orig_pos.x() + delta.x()))
                    ny = max(4, min(max_h - b.height() - 4, orig_pos.y() + delta.y()))
                    b.move(nx, ny)
                event.accept()
                return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if getattr(self, "_is_dragging_item", False):
                self._is_dragging_item = False
                self._drag_start_global_pos = None
                try:
                    from src.vitre_shell.services.cursor_service import cursor_service
                    self.setCursor(cursor_service.cursor("pointer") or QCursor(Qt.PointingHandCursor))
                except Exception:
                    self.setCursor(QCursor(Qt.PointingHandCursor))

                layer = self.layer or self.parentWidget()
                dragged_buttons = getattr(self, "_drag_buttons", [self])
                for b in dragged_buttons:
                    b.setProperty("dragging", False)
                    b.style().unpolish(b)
                    b.style().polish(b)
                    b.update()

                # Check if dropped onto a folder or Trash
                cur_global = event.globalPosition().toPoint()
                layer_pos = layer.mapFromGlobal(cur_global) if layer else cur_global
                drop_target = None
                if layer and hasattr(layer, "buttons"):
                    for other in layer.buttons:
                        if other not in dragged_buttons and other.geometry().contains(layer_pos):
                            if (other.file_path and other.file_path.is_dir()) or getattr(other, "special_id", None) == "trash":
                                drop_target = other
                                break

                if drop_target:
                    sources = [b.file_path for b in dragged_buttons if b.file_path and b.file_path.exists()]
                    if getattr(drop_target, "special_id", None) == "trash":
                        from src.vitre_files.core import FileOperations
                        FileOperations.trash_or_delete_items(sources, is_async=True)
                        if layer and hasattr(layer, "load_desktop_items"):
                            layer.load_desktop_items()
                    elif drop_target.file_path and drop_target.file_path.is_dir():
                        from src.vitre_files.core import FileOperations
                        FileOperations.move_items(sources, drop_target.file_path, is_async=True)
                        if layer and hasattr(layer, "load_desktop_items"):
                            layer.load_desktop_items()
                else:
                    # Snap to nearest grid cells and save positions permanently to config
                    if layer and hasattr(layer, "snap_buttons_to_grid"):
                        layer.snap_buttons_to_grid(dragged_buttons)
                    elif layer and hasattr(layer, "save_shortcut_positions"):
                        layer.save_shortcut_positions()

                self._drag_buttons = []
                self._drag_start_positions = {}
                self.setFocus()
                event.accept()
                return

            self._drag_start_global_pos = None
            if getattr(self, "_ctrl_at_press", False):
                if self.layer:
                    self.layer.toggle_button(self)
            else:
                if getattr(self, "_was_selected_at_press", False):
                    if self.layer:
                        self.layer.clear_selection()
                        self.layer.select_button(self)
            self.setFocus()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _launch_item(self):
        desktop = self.window()
        if self.file_path and self.file_path.is_dir():
            if desktop and hasattr(desktop, "launch_app"):
                desktop.launch_app(f"vitre-files '{self.file_path}'")
            elif self.bridge:
                self.bridge.launch_app(f"vitre-files '{self.file_path}'")
        elif self.file_path and self.file_path.suffix.lower() == ".desktop":
            if self.bridge:
                self.bridge.launch_app(self.exec_cmd)
        elif self.file_path and self.file_path.is_file():
            from src.vitre_files.core import FileOperations
            FileOperations.open_item(self.file_path, bridge=self.bridge, parent=self.window() or self)
        else:
            if self.bridge:
                self.bridge.launch_app(self.exec_cmd)

    def _request_admin_auth(self, action_text: str = "") -> bool:
        """Shows frosted AdminAuthDialog for desktop shortcut elevation."""
        try:
            from src.vitre_shell.services.auth_service import is_running_as_admin as _is_admin
            if _is_admin():
                return True
        except Exception:
            pass
        try:
            from src.vitre_ui import AdminAuthDialog
            dlg = AdminAuthDialog(theme=self.theme, parent=self.window() or self, action_text=action_text or _("Enter password to run as administrator"))
            from PySide6.QtWidgets import QDialog as _QDialog
            return dlg.exec() == _QDialog.Accepted and dlg.is_authenticated()
        except Exception:
            return True

    def _launch_item_as_admin(self):
        """Launch the same shortcut with elevated privileges (with auth dialog)."""
        if not self._request_admin_auth():
            return
        try:
            from src.vitre_shell.services.auth_service import is_running_as_admin
        except Exception:
            is_running_as_admin = lambda: False

        # If already running as admin, just launch normally (already elevated)
        desktop = self.window()
        if self.file_path and self.file_path.is_dir():
            target = f"vitre-files '{self.file_path}'"
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(target, as_admin=True)
                    return
                except TypeError:
                    self.bridge.launch_app(target)
            # Fallback via apps_manager directly
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(target, as_admin=True)
            except Exception:
                pass
            return
        elif self.file_path and self.file_path.suffix.lower() == ".desktop":
            # For .desktop, use the stored Exec. Terminal and Files will be elevated via pkexec/runas
            exec_cmd = self.exec_cmd or ""
            # Heuristic: ensure vitre-terminal / vitre-files are launched elevated
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(exec_cmd, as_admin=True)
                    return
                except TypeError:
                    self.bridge.launch_app(exec_cmd)
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(exec_cmd, as_admin=True)
            except Exception:
                pass
            return
        elif self.file_path and self.file_path.is_file():
            from src.vitre_files.core import FileOperations
            if FileOperations.open_item(self.file_path, bridge=self.bridge, parent=self.window() or self, as_admin=True):
                return
            parent = str(self.file_path.parent) if self.file_path else ""
            target = f"vitre-files '{parent}'" if parent else "vitre-files"
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(target, as_admin=True)
                    return
                except TypeError:
                    pass
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(target, as_admin=True)
            except Exception:
                pass
            return
        else:
            exec_cmd = self.exec_cmd or ""
            if self.bridge and hasattr(self.bridge, "launch_app"):
                try:
                    self.bridge.launch_app(exec_cmd, as_admin=True)
                    return
                except TypeError:
                    self.bridge.launch_app(exec_cmd)
            try:
                from src.vitre_shell.services.apps_manager import apps_manager
                apps_manager.launch(exec_cmd, as_admin=True)
            except Exception:
                pass

    def _action_open_with(self):
        if not self.file_path or not self.file_path.is_file():
            return
        from src.vitre_files.core import FileOperations
        FileOperations.open_with(self.file_path, parent=self.window() or self, bridge=self.bridge)

    def _sync_rename_geometry(self):
        if not getattr(self, "_is_renaming", False):
            return
        curr_text = self.name_edit.text() or "A"
        fm = self.name_edit.fontMetrics()
        text_w = fm.horizontalAdvance(curr_text) + 24

        layer = getattr(self, "layer", None)
        is_layer_parent = bool(layer and self.name_edit.parent() == layer)
        container_w = layer.width() if is_layer_parent else self.width()

        max_allowed_w = max(self.width() - 4, min(text_w, min(320, container_w - 24)))
        edit_w = max(self.width() - 4, max_allowed_w)
        edit_h = 26

        icon_y = 6
        text_top = icon_y + getattr(self, "icon_size", 44) + 4

        if is_layer_parent:
            center_x = self.x() + self.width() // 2
            edit_x = max(8, min(layer.width() - edit_w - 8, center_x - edit_w // 2))
            edit_y = self.y() + text_top
        else:
            edit_x = max(2, (self.width() - edit_w) // 2)
            edit_y = text_top

        self.name_edit.setGeometry(edit_x, edit_y, edit_w, edit_h)
        self.name_edit.raise_()

    def start_rename(self):
        """Starts inline rename directly over the desktop shortcut item."""
        if getattr(self, "is_special", False):
            return
        is_desktop_file = bool(self.file_path and self.file_path.suffix.lower() == ".desktop")
        if is_desktop_file:
            # Display and edit the application name (e.g. 'Kamera') instead of 'app-name.desktop'
            curr_name = self.raw_name or self.text() or self.file_path.stem
            is_dir = False
            stem = curr_name
        elif not self.file_path or not self.file_path.exists():
            curr_name = self.text()
            is_dir = False
            stem = curr_name
        else:
            curr_name = self.file_path.name
            is_dir = self.file_path.is_dir()
            stem = self.file_path.stem

        self._is_renaming = True
        if self.layer and self.name_edit.parent() != self.layer:
            self.name_edit.setParent(self.layer)
        self.name_edit.setText(curr_name)
        self._sync_rename_geometry()
        self.name_edit.show()
        self.name_edit.raise_()
        self.name_edit.setFocus()
        if is_dir or is_desktop_file or "." not in curr_name:
            self.name_edit.selectAll()
        else:
            self.name_edit.setSelection(0, len(stem))
        self.update()
        self.name_edit.raise_()

    def deleteLater(self):
        if hasattr(self, "name_edit") and self.name_edit:
            try:
                self.name_edit.deleteLater()
            except Exception:
                pass
        super().deleteLater()

    def _commit_rename(self):
        if not self._is_renaming:
            return
        self._is_renaming = False
        new_name = self.name_edit.text().strip()
        self.name_edit.hide()
        self.update()
        if not new_name:
            return

        # Calculate current grid coordinates and pixel position to preserve across rename
        current_pos = self.pos()
        col = 0
        row = 0
        if self.layer:
            cw = getattr(self.layer, "cell_width", self.layer.GRID_CELL_W)
            ch = getattr(self.layer, "cell_height", self.layer.GRID_CELL_H)
            gy = getattr(self.layer, "grid_start_y", self.layer.GRID_START_Y)
            gx = getattr(self.layer, "GRID_START_X", 16)
            col = max(0, round((self.x() - gx) / cw))
            row = max(0, round((self.y() - gy) / ch))

        is_desktop_file = bool(self.file_path and self.file_path.suffix.lower() == ".desktop")

        if is_desktop_file:
            clean_display_name = new_name[:-8].strip() if new_name.lower().endswith(".desktop") else new_name
            if not clean_display_name:
                return

            self.setText(clean_display_name)
            self.raw_name = clean_display_name

            if self.file_path and self.file_path.exists():
                _update_desktop_file_name(self.file_path, clean_display_name)
                target_filename = f"{clean_display_name}.desktop"
                old_filename = self.file_path.name
                if target_filename != old_filename:
                    from src.vitre_files.core import FileOperations
                    dest_path = self.file_path.parent / target_filename
                    if dest_path.exists() and dest_path != self.file_path:
                        target_filename = FileOperations.get_unique_name(self.file_path.parent, target_filename).name
                        dest_path = self.file_path.parent / target_filename

                    # 1. Update config positions immediately for target_filename
                    try:
                        from src.vitre_shell.core.config import config
                        positions = dict(config.get("desktop.shortcut_positions", {}) or {})
                        positions.pop(old_filename, None)
                        positions[target_filename] = {"col": col, "row": row}
                        config.set("desktop.shortcut_positions", positions)
                        config.save()
                    except Exception:
                        pass

                    # 2. Register pending position in layer
                    if self.layer and hasattr(self.layer, "set_pending_position"):
                        self.layer.set_pending_position(target_filename, current_pos, exclude_btn=self)
                        self.layer.set_pending_position(dest_path, current_pos, exclude_btn=self)

                    # 3. Rename file on disk
                    ok = FileOperations.rename_item(self.file_path, target_filename)
                    if ok:
                        self.file_path = dest_path

                if self.layer:
                    self.layer.load_desktop_items()
            return

        # Regular file or folder rename
        if self.file_path and self.file_path.exists():
            if new_name != self.file_path.name:
                old_name = self.file_path.name
                dest_path = self.file_path.parent / new_name
                if dest_path.exists() and dest_path != self.file_path:
                    from src.vitre_files.core import FileOperations
                    new_name = FileOperations.get_unique_name(self.file_path.parent, new_name).name
                    dest_path = self.file_path.parent / new_name

                # 1. Update config positions immediately for new_name
                try:
                    from src.vitre_shell.core.config import config
                    positions = dict(config.get("desktop.shortcut_positions", {}) or {})
                    positions.pop(old_name, None)
                    positions[new_name] = {"col": col, "row": row}
                    config.set("desktop.shortcut_positions", positions)
                    config.save()
                except Exception:
                    pass

                # 2. Register pending position in layer
                if self.layer and hasattr(self.layer, "set_pending_position"):
                    self.layer.set_pending_position(new_name, current_pos, exclude_btn=self)
                    self.layer.set_pending_position(dest_path, current_pos, exclude_btn=self)

                # 3. Rename file on disk
                from src.vitre_files.core import FileOperations
                ok = FileOperations.rename_item(self.file_path, new_name)
                if ok:
                    self.file_path = dest_path
                    self.setText(new_name)
                    self.raw_name = new_name
                if self.layer:
                    self.layer.load_desktop_items()
        else:
            self.setText(new_name)
            self.raw_name = new_name

    def _cancel_rename(self):
        self._is_renaming = False
        self.name_edit.hide()
        self.update()

    def eventFilter(self, watched, event):
        if watched == self.name_edit:
            et = event.type()
            if et == QEvent.MouseButtonPress:
                self.name_edit.raise_()
            elif et == QEvent.KeyPress:
                if event.key() == Qt.Key_Escape:
                    self._cancel_rename()
                    return True
                elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
                    self._commit_rename()
                    return True
            elif et == QEvent.FocusOut:
                self._commit_rename()
                return False
        return super().eventFilter(watched, event)

    def _rename_item(self):
        self.start_rename()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._launch_item()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _empty_trash(self):
        if not self.file_path or not self.file_path.exists():
            return
        import shutil
        cleared = 0
        try:
            for item in list(self.file_path.iterdir()):
                try:
                    if item.is_dir() and not item.is_symlink():
                        shutil.rmtree(item, ignore_errors=True)
                    else:
                        item.unlink(missing_ok=True)
                    cleared += 1
                except Exception:
                    pass
            if self.bridge:
                try:
                    self.bridge.play_sound("trash")
                except Exception:
                    pass
                from src.vitre_shell.core.config import config
                if config.get("notifications.allEvents", False) and hasattr(self.bridge, "show_notification"):
                    self.bridge.show_notification({
                        "app_name": "ArtanOS",
                        "summary": _("Trash Emptied"),
                        "body": _("Trash emptied") if cleared > 0 else _("Trash is empty"),
                        "timeout_ms": 10000,
                    })
        except Exception:
            pass

    def create_context_menu(self):
        from src.vitre_ui import VitreMenu
        menu = VitreMenu(theme=self.theme, parent=self)

        menu.add_action(_("Open"), self._launch_item, icon_name="play")
        if self.file_path and self.file_path.is_file() and self.file_path.suffix.lower() != ".desktop":
            menu.add_action(_("Open With..."), self._action_open_with, icon_name="grid")
        # Vitre Archive Manager: archives + compress actions for desktop shortcuts, files, and folders
        try:
            from src.vitre_archive.core.integration import is_archive_file as _is_arch
            _fp = self.file_path
            if _fp is not None and _fp.exists() and not getattr(self, "is_special", False):
                targets = self._archive_targets()
                # 1) If single archive or all selected are archives -> Extract / Open actions
                if _is_arch(_fp) and len(targets) <= 1:
                    menu.add_action(_("Open with Archive Manager"),
                                    lambda: self._archive_open(), icon_name="package")
                    menu.add_action(_("Extract Here"),
                                    lambda: self._archive_extract_here(), icon_name="paste")
                    menu.add_action(_("Extract to Folder..."),
                                    lambda: self._archive_extract_to_folder(), icon_name="copy")
                    menu.addSeparator()
                elif targets and all(_is_arch(t) for t in targets):
                    menu.add_action(_("Extract Here"),
                                    lambda: self._archive_extract_here(), icon_name="paste")
                    menu.add_action(_("Extract to Folder..."),
                                    lambda: self._archive_extract_to_folder(), icon_name="copy")
                    menu.addSeparator()

                # 2) Compress submenu: integrated for desktop shortcuts (.desktop), files, and folders
                if not _is_arch(_fp) or len(targets) > 1:
                    try:
                        sub = menu.addMenu(_("Compress"))
                        sub.add_action(_("Compress to ZIP"),
                                       lambda: self._archive_compress("zip"), icon_name="package")
                        sub.add_action(_("Compress to TAR.GZ"),
                                       lambda: self._archive_compress("tar.gz"), icon_name="package")
                        sub.add_action(_("Compress to RAR"),
                                       lambda: self._archive_compress("rar"), icon_name="package")
                        sub.addSeparator()
                        sub.add_action(_("Compress..."),
                                       lambda: self._archive_compress_custom(), icon_name="plus")
                    except Exception:
                        menu.add_action(_("Compress to ZIP"),
                                        lambda: self._archive_compress("zip"), icon_name="package")
                        menu.add_action(_("Compress to TAR.GZ"),
                                        lambda: self._archive_compress("tar.gz"), icon_name="package")
                        menu.add_action(_("Compress to RAR"),
                                        lambda: self._archive_compress("rar"), icon_name="package")
                        menu.add_action(_("Compress..."),
                                        lambda: self._archive_compress_custom(), icon_name="plus")
                    menu.addSeparator()
        except Exception:
            pass
        if getattr(self, "is_special", False):
            if getattr(self, "special_id", None) == "trash":
                menu.add_action(_("Empty Trash"), self._empty_trash, icon_name="trash")
            menu.addSeparator()
            menu.add_action(_("Remove"), lambda: self.layer.remove_shortcut(self), icon_name="trash")
        else:
            # Admin launch for app shortcuts (.desktop) — Terminal and Files will be elevated
            if self.file_path and self.file_path.suffix.lower() == ".desktop":
                menu.add_action(_("Open as Administrator"), self._launch_item_as_admin, icon_name="shield")
            menu.addSeparator()
            if self.file_path and self.file_path.is_dir():
                menu.add_action(_("Open as Administrator"), self._launch_item_as_admin, icon_name="shield")
                menu.addSeparator()
            if self.file_path and hasattr(self.layer, "_action_copy"):
                menu.add_action(_("Copy (Ctrl+C)"), lambda: self.layer._action_copy(self), icon_name="copy")
                menu.add_action(_("Cut (Ctrl+X)"), lambda: self.layer._action_cut(self), icon_name="split_horizontal")
                try:
                    from src.vitre_files.core import clipboard
                    if self.file_path.is_dir() and clipboard.has_items():
                        menu.add_action(_("Paste into Folder"), self._paste_into_folder, icon_name="clipboard")
                except Exception:
                    pass
                menu.addSeparator()
            menu.add_action(_("Rename"), self._rename_item, icon_name="file_plus")
            menu.add_action(_("Remove"), lambda: self.layer.remove_shortcut(self), icon_name="trash")

        menu.addSeparator()
        menu.add_action(_("Properties"), self._show_properties, icon_name="info")
        return menu

    def contextMenuEvent(self, event):
        menu = self.create_context_menu()
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        menu.exec(gpos)

    def _paste_into_folder(self):
        if not self.file_path or not self.file_path.is_dir():
            return
        try:
            from src.vitre_files.core import FileOperations, clipboard
            if not clipboard.has_items():
                return
            ok = FileOperations.paste_from_clipboard(self.file_path, is_async=True)
            if hasattr(self.layer, "_update_cut_state"):
                self.layer._update_cut_state(notify_bus=True)
            if ok and self.layer:
                self.layer.load_desktop_items()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Vitre Archive Manager quick actions (desktop icons)
    # ------------------------------------------------------------------
    def _archive_targets(self):
        try:
            if self.layer and hasattr(self.layer, "selected_buttons"):
                btns = self.layer.selected_buttons()
                if btns and self in btns:
                    return [b.file_path for b in btns
                            if getattr(b, "file_path", None) and b.file_path.exists()]
        except Exception:
            pass
        if self.file_path and self.file_path.exists():
            return [self.file_path]
        return []

    def _archive_refresh(self):
        try:
            if self.layer and hasattr(self.layer, "load_desktop_items"):
                self.layer.load_desktop_items()
        except Exception:
            pass

    def _archive_open(self):
        try:
            from src.vitre_archive.core.integration import open_archive
            targets = self._archive_targets()
            if targets:
                open_archive(targets[0])
        except Exception:
            pass

    def _archive_extract_here(self, password: Optional[str] = None):
        try:
            from src.vitre_archive.core.integration import quick_extract_here, is_archive_password_protected
            from src.vitre_archive.dialogs import VitreArchiveMessageBox, ArchiveProgressDialog, VitrePasswordDialog
            from src.vitre_archive.core.engine import is_password_error
            targets = self._archive_targets()
            if not targets:
                return

            if password is None and is_archive_password_protected(targets[0]):
                pwd, ok = VitrePasswordDialog.getPassword(self.window() or None, _("Password Required"),
                                                           _("Archive password:"))
                if not ok or not pwd:
                    return
                password = pwd

            def task(prog):
                return quick_extract_here(targets[0], password=password, progress=prog)

            def on_done(dest):
                self._archive_refresh()
                if dest is not None:
                    try:
                        from src.vitre_shell.services.notifications import notification_service
                        notification_service.notify(
                            app_name=_("Archive Manager"),
                            summary=_("Extracted to: {p}").format(p=dest.name if dest else ""),
                            body=str(dest) if dest else "",
                            icon="package",
                        )
                    except Exception:
                        pass

            def on_fail(err_msg: str):
                if is_password_error(err_msg):
                    pwd, ok = VitrePasswordDialog.getPassword(self.window() or None, _("Password Required"),
                                                               _("Archive password:"))
                    if ok and pwd:
                        self._archive_extract_here(password=pwd)
                        return
                VitreArchiveMessageBox.warning(self.window() or None, _("Archive Manager"), err_msg)

            ArchiveProgressDialog.run_task(
                parent=self.window() or None,
                title=_("Extracting..."),
                action_text=_("Extracting archive..."),
                icon_name="archive",
                task_fn=task,
                on_done=on_done,
                on_fail=on_fail,
            )
        except Exception as e:
            logger.debug(f"Archive extract-here failed: {e}")
            try:
                from src.vitre_archive.dialogs import VitreArchiveMessageBox
                VitreArchiveMessageBox.warning(self.window() or None, _("Archive Manager"), str(e))
            except Exception:
                pass

    def _archive_extract_to_folder(self, password: Optional[str] = None):
        try:
            from src.vitre_archive.core.integration import quick_extract_to_folder, is_archive_password_protected
            from src.vitre_archive.dialogs import VitreArchiveMessageBox, ArchiveProgressDialog, VitrePasswordDialog
            from src.vitre_archive.core.engine import is_password_error
            targets = self._archive_targets()
            if not targets:
                return

            if password is None and is_archive_password_protected(targets[0]):
                pwd, ok = VitrePasswordDialog.getPassword(self.window() or None, _("Password Required"),
                                                           _("Archive password:"))
                if not ok or not pwd:
                    return
                password = pwd

            def task(prog):
                return quick_extract_to_folder(targets[0], password=password, progress=prog)

            def on_done(dest):
                self._archive_refresh()
                if dest is not None:
                    try:
                        from src.vitre_shell.services.notifications import notification_service
                        notification_service.notify(
                            app_name=_("Archive Manager"),
                            summary=_("Extracted to: {p}").format(p=dest.name if dest else ""),
                            body=str(dest) if dest else "",
                            icon="package",
                        )
                    except Exception:
                        pass

            def on_fail(err_msg: str):
                if is_password_error(err_msg):
                    pwd, ok = VitrePasswordDialog.getPassword(self.window() or None, _("Password Required"),
                                                               _("Archive password:"))
                    if ok and pwd:
                        self._archive_extract_to_folder(password=pwd)
                        return
                VitreArchiveMessageBox.warning(self.window() or None, _("Archive Manager"), err_msg)

            ArchiveProgressDialog.run_task(
                parent=self.window() or None,
                title=_("Extracting..."),
                action_text=_("Extracting archive..."),
                icon_name="archive",
                task_fn=task,
                on_done=on_done,
                on_fail=on_fail,
            )
        except Exception as e:
            logger.debug(f"Archive extract-to-folder failed: {e}")
            try:
                from src.vitre_archive.dialogs import VitreArchiveMessageBox
                VitreArchiveMessageBox.warning(self.window() or None, _("Archive Manager"), str(e))
            except Exception:
                pass

    def _archive_compress(self, fmt: str):
        try:
            from src.vitre_archive.core.integration import is_archive_file, quick_compress
            from src.vitre_archive.dialogs import VitreArchiveMessageBox, ArchiveProgressDialog
            targets = [p for p in self._archive_targets() if not is_archive_file(p)]
            if not targets:
                targets = [p for p in self._archive_targets()]
            if not targets:
                return

            def task(prog):
                return quick_compress(targets, fmt=fmt, progress=prog)

            def on_done(dest):
                self._archive_refresh()
                if dest is not None:
                    try:
                        from src.vitre_shell.services.notifications import notification_service
                        notification_service.notify(
                            app_name=_("Archive Manager"),
                            summary=_("Archive created: {p}").format(p=dest.name),
                            body=str(dest),
                            icon="package",
                        )
                    except Exception:
                        pass

            ArchiveProgressDialog.run_task(
                parent=self.window() or None,
                title=_("Creating archive..."),
                action_text=_("Compressing files..."),
                icon_name="package",
                task_fn=task,
                on_done=on_done,
            )
        except Exception as e:
            logger.debug(f"Archive compress failed: {e}")
            try:
                from src.vitre_archive.dialogs import VitreArchiveMessageBox
                VitreArchiveMessageBox.warning(self.window() or None, _("Archive Manager"), str(e))
            except Exception:
                pass

    def _archive_compress_custom(self):
        try:
            from src.vitre_archive.core.integration import is_archive_file, launch_manager
            targets = [Path(p) for p in self._archive_targets() if not is_archive_file(p)]
            if not targets:
                targets = [Path(p) for p in self._archive_targets()]
            if not targets:
                launch_manager()
                return
            from src.vitre_archive.dialogs import NewArchiveDialog, VitreArchiveMessageBox, ArchiveProgressDialog
            from src.vitre_archive.core.engine import create_archive
            from PySide6.QtWidgets import QDialog
            dlg = NewArchiveDialog(targets, self.window() or None)
            if dlg.exec() != QDialog.Accepted:
                return
            name, fmt, level, pwd = dlg.values()
            if not name:
                return
            parent_dir = targets[0].parent
            dest = parent_dir / name

            def task(prog):
                return create_archive(dest, targets, fmt=fmt, password=pwd, level=level, progress=prog)

            def on_done(res):
                self._archive_refresh()
                try:
                    from src.vitre_shell.services.notifications import notification_service
                    notification_service.notify(
                        app_name=_("Archive Manager"),
                        summary=_("Archive created: {p}").format(p=dest.name),
                        body=str(dest),
                        icon="package",
                    )
                except Exception:
                    pass

            ArchiveProgressDialog.run_task(
                parent=self.window() or None,
                title=_("Creating archive..."),
                action_text=_("Compressing files..."),
                icon_name="package",
                task_fn=task,
                on_done=on_done,
            )
        except Exception as e:
            try:
                from src.vitre_archive.dialogs import VitreArchiveMessageBox
                VitreArchiveMessageBox.warning(self.window() or None, _("Archive Manager"), str(e))
            except Exception:
                pass

    def _show_properties(self):
        try:
            from src.vitre_ui import VitrePropertiesDialog
            from src.vitre_files.core import FileInfo
            selected_btns = self.layer.selected_buttons() if self.layer and hasattr(self.layer, "selected_buttons") else []
            if len(selected_btns) > 1 and self in selected_btns:
                items = []
                for b in selected_btns:
                    target_path = b.file_path
                    if not target_path or not target_path.exists():
                        if getattr(b, "is_special", False):
                            if b.special_id == "home":
                                target_path = Path.home()
                            elif b.special_id == "trash":
                                target_path = Path.home() / ".local" / "share" / "Trash"
                            else:
                                target_path = Path.home() / "Desktop"
                        else:
                            target_path = Path.home() / "Desktop"
                    items.append(FileInfo(target_path))
                dlg = VitrePropertiesDialog(items, theme=self.theme, parent=self.window())
                dlg.exec()
                return

            target_path = self.file_path
            if not target_path or not target_path.exists():
                if getattr(self, "is_special", False):
                    if self.special_id == "home":
                        target_path = Path.home()
                    elif self.special_id == "trash":
                        target_path = Path.home() / ".local" / "share" / "Trash"
                        target_path.mkdir(parents=True, exist_ok=True)
                    else:
                        target_path = Path.home() / "Desktop"
                else:
                    target_path = Path.home() / "Desktop"
            info = FileInfo(target_path)
            dlg = VitrePropertiesDialog(info, theme=self.theme, parent=self.window())
            dlg.exec()
        except Exception as e:
            logger.warning(f"Error opening shortcut properties: {e}", exc_info=True)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._launch_item()
            event.accept()
            return
        elif event.key() == Qt.Key_F2:
            self._rename_item()
            event.accept()
            return
        elif event.key() == Qt.Key_F5:
            if not getattr(self, "_is_renaming", False):
                self.layer.load_desktop_items()
                event.accept()
                return
        elif event.key() in (Qt.Key_Delete, Qt.Key_Back):
            if not getattr(self, "_is_renaming", False):
                self.layer.remove_shortcut(self)
                event.accept()
                return
        if not getattr(self, "_is_renaming", False):
            if (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_X:
                if self.layer and hasattr(self.layer, "_action_cut"):
                    self.layer._action_cut(self)
                    event.accept()
                    return
            elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_C:
                if self.layer and hasattr(self.layer, "_action_copy"):
                    self.layer._action_copy(self)
                    event.accept()
                    return
            elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_V:
                if self.layer and hasattr(self.layer, "_action_paste"):
                    self.layer._action_paste()
                    event.accept()
                    return
            elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_A:
                if self.layer:
                    for b in self.layer.buttons:
                        self.layer.select_button(b)
                    event.accept()
                    return
            elif event.key() == Qt.Key_Escape:
                if self.layer:
                    if hasattr(self.layer, "_action_cancel_cut"):
                        self.layer._action_cancel_cut()
                    self.layer.clear_selection()
                    event.accept()
                    return
        super().keyPressEvent(event)


class DesktopShortcutsLayer(VitreDesktopSurface):
    GRID_START_X = 16
    GRID_START_Y = 60
    GRID_CELL_W = 96
    GRID_CELL_H = 92

    @property
    def current_icon_size(self) -> int:
        from src.vitre_shell.core.config import config
        return int(config.get("desktop.iconSize", 44))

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
        # Auto-detect panel mode: single/bottom mode starts at 16px; dual mode reserves 60px for top bar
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
                self.snap_buttons_to_grid()

    def set_bottom_reserve(self, reserve: int):
        if reserve != self._bottom_reserve:
            self._bottom_reserve = reserve
            if self._initial_placed:
                self.snap_buttons_to_grid()

    def __init__(self, bridge, theme, parent=None, desktop_dir: Optional[Path] = None):
        super().__init__(theme=theme, parent=parent)
        self.bridge = bridge
        self.theme = theme
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)
        self.setObjectName("desktop_shortcuts_layer")
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass
        self.buttons: List[DesktopShortcutItem] = []
        self._pending_drop_positions: Dict[Path, QPoint] = {}
        self._initial_placed = False
        self._top_reserve = None
        self._bottom_reserve = 64

        # Vitre UI Rubber Band selection rectangle
        self.rubber_band = VitreRubberBand(parent=self, theme=self.theme)
        self._rubber_origin = None

        if desktop_dir:
            self.desktop_dir = Path(desktop_dir).resolve()
        else:
            d = Path.home() / "Desktop"
            if not d.exists() and (Path.home() / "Masaüstü").exists():
                d = Path.home() / "Masaüstü"
            self.desktop_dir = d.resolve()
        try:
            self.desktop_dir.mkdir(parents=True, exist_ok=True)
        except PermissionError:
            # Fallback for privileged /root without permission (non-root watching /root)
            try:
                import logging as _lg
                _lg.getLogger("ArtanOS.Desktop").debug(f"Desktop dir not creatable {self.desktop_dir}")
            except Exception:
                pass

        self.watcher = QFileSystemWatcher(self)
        if self.desktop_dir.exists():
            try:
                import os as _os
                p_str = str(self.desktop_dir)
                # Skip privileged unreadable dirs
                if _os.access(p_str, _os.R_OK | _os.X_OK):
                    ok = False
                    try:
                        ok = self.watcher.addPath(p_str)
                    except Exception:
                        ok = False
                    if not ok:
                        try:
                            import logging as _lg2
                            _lg2.getLogger("ArtanOS.Desktop").debug(f"Watcher skip {p_str}")
                        except Exception:
                            pass
                else:
                    try:
                        import logging as _lg3
                        _lg3.getLogger("ArtanOS.Desktop").debug(f"Watcher skipped unreadable {p_str}")
                    except Exception:
                        pass
            except Exception:
                pass
        try:
            self.watcher.directoryChanged.connect(self._on_desktop_dir_changed)
        except Exception:
            pass

        self.ensure_default_shortcuts()
        self.load_desktop_items()

        # Subscribe to icon theme and desktop config changes for live reactivity
        self._bus_callbacks = {}
        try:
            from src.vitre_shell.core.event_bus import bus
            self._bus_callbacks["icon_theme_changed"] = self._on_icon_theme_changed
            self._bus_callbacks["desktop_icon_size_changed"] = self._on_desktop_icon_size_changed
            self._bus_callbacks["desktop_show_home_changed"] = self._on_show_home_changed
            self._bus_callbacks["desktop_show_trash_changed"] = self._on_show_trash_changed
            self._bus_callbacks["language_changed"] = self._on_language_changed
            self._bus_callbacks["clipboard_changed"] = lambda data=None: self._update_cut_state(notify_bus=False)
            self._bus_callbacks["files_changed"] = lambda data=None: self.load_desktop_items()
            for evt, cb in self._bus_callbacks.items():
                bus.subscribe(evt, cb)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.i18n import subscribe as vl_subscribe
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.config import config
            config.subscribe(self._on_config_changed)
        except Exception:
            pass

    def cleanup(self):
        """Releases filesystem watchers and resources on layer destruction."""
        try:
            from src.vitre_shell.core.i18n import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            for evt, cb in getattr(self, "_bus_callbacks", {}).items():
                bus.unsubscribe(evt, cb)
            self._bus_callbacks.clear()
        except Exception:
            pass
        if hasattr(self, "watcher") and self.watcher:
            try:
                paths = self.watcher.directories() + self.watcher.files()
                if paths:
                    self.watcher.removePaths(paths)
                self.watcher.deleteLater()
                self.watcher = None
            except Exception:
                pass

    def _get_live_system_app_name(self, app_id: str) -> str:
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
            "vitre-sysman": _("System Manager"),
            "vitre-diskman": _("Disk Manager"),
            "vitre-videos": _("Videos"),
            "vitre-photos": _("Photos"),
            "vitre-drivers": _("Driver Manager"),
            "vitre-mail": _("Mail"),
            "vitre-quickstart": _("Quick Start"),
            "vitre-screcorder": _("Screen Recorder"),
            "vitre-scsaver": _("Screen Recorder"),
            "vitre-notepad": _("Notepad"),
            "vitre-calculator": _("Calculator"),
            "vitre-archive": _("Archive Manager"),
            "vitre-clock": _("Clock"),
            "vitre-camera": _("Camera"),
        }
        return system_app_names.get(app_id, "")

    def _on_icon_theme_changed(self, theme_id=None):
        """Live updates all desktop shortcuts when icon theme changes."""
        for btn in self.buttons:
            if hasattr(btn, "update_icon"):
                btn.update_icon()

    def _on_language_changed(self, lang_code=None):
        """Retranslates virtual shortcuts (Home, Trash), standard folders, and desktop app icons."""
        for btn in self.buttons:
            if getattr(btn, "is_special", False):
                if btn.special_id == "home":
                    btn.setText(_("Home Folder"))
                    btn.setToolTip(_("Home Folder"))
                elif btn.special_id == "trash":
                    btn.setText(_("Trash"))
                    btn.setToolTip(_("Trash"))
                elif btn.special_id == "install_artanos":
                    btn.setText(_("Install ArtanOS"))
                    btn.setToolTip(_("Install ArtanOS"))
            elif btn.file_path and btn.file_path.suffix.lower() == ".desktop":
                name, icon, exec_cmd = self._parse_desktop_file(btn.file_path)
                btn.setText(name)
                btn.setToolTip(name)
            elif btn.file_path and btn.file_path.is_dir():
                stem_lower = btn.file_path.name.lower()
                canonical = STANDARD_XDG_NAMES.get(stem_lower)
                if canonical:
                    translated_dir = _(canonical)
                    btn.setText(translated_dir)
                    btn.setToolTip(translated_dir)
                else:
                    btn.setToolTip(btn.file_path.name)
            elif getattr(btn, "exec_cmd", None):
                exec_first = btn.exec_cmd.split()[0].replace("'", "").replace('"', "")
                exec_stem = Path(exec_first).stem.lower()
                live_name = self._get_live_system_app_name(exec_stem)
                if live_name:
                    btn.setText(live_name)
                    btn.setToolTip(live_name)
        self.update()

    def _on_desktop_icon_size_changed(self, size: int):
        for btn in self.buttons:
            if hasattr(btn, "set_icon_size"):
                btn.set_icon_size(size)
        self.snap_buttons_to_grid()
        self.update()

    def _on_show_home_changed(self, show: bool):
        self.sync_special_shortcuts()

    def _on_show_trash_changed(self, show: bool):
        self.sync_special_shortcuts()

    def _on_config_changed(self, key_path: str, value: Any):
        if key_path == "desktop.iconSize":
            try:
                self._on_desktop_icon_size_changed(int(value))
            except Exception:
                pass
        elif key_path in ("desktop.showHome", "desktop.showTrash"):
            self.sync_special_shortcuts()
        elif key_path == "panel.mode":
            self._top_reserve = None
            self.snap_buttons_to_grid()

    def sync_special_shortcuts(self):
        """Synchronizes virtual system desktop shortcuts (Home, Trash) with config."""
        from src.vitre_shell.core.config import config
        show_home = bool(config.get("desktop.showHome", True))
        show_trash = bool(config.get("desktop.showTrash", True))
        needs_layout = False

        # --- 1. Home Folder ---
        home_btn = next((b for b in self.buttons if getattr(b, "special_id", None) == "home"), None)
        if show_home:
            if not home_btn:
                home_path = Path.home()
                home_btn = DesktopShortcutItem(
                    name=_("Home Folder"),
                    icon_name="home",
                    exec_cmd=f"vitre-files '{home_path}'",
                    bridge=self.bridge,
                    theme=self.theme,
                    layer=self,
                    file_path=home_path,
                    parent=self,
                    is_special=True,
                    special_id="home",
                )
                home_btn.show()
                self.buttons.insert(0, home_btn)
                needs_layout = True
            else:
                if not home_btn.isVisible():
                    home_btn.show()
        else:
            if home_btn:
                self.buttons.remove(home_btn)
                home_btn.hide()
                home_btn.deleteLater()
                needs_layout = True

        # --- 2. Trash ---
        trash_btn = next((b for b in self.buttons if getattr(b, "special_id", None) == "trash"), None)
        if show_trash:
            if not trash_btn:
                import os
                trash_path = Path(os.path.expanduser("~/.local/share/Trash/files"))
                try:
                    trash_path.mkdir(parents=True, exist_ok=True)
                except Exception:
                    pass
                trash_btn = DesktopShortcutItem(
                    name=_("Trash"),
                    icon_name="trash",
                    exec_cmd=f"vitre-files '{trash_path}'",
                    bridge=self.bridge,
                    theme=self.theme,
                    layer=self,
                    file_path=trash_path,
                    parent=self,
                    is_special=True,
                    special_id="trash",
                )
                trash_btn.show()
                idx = 1 if (show_home and any(getattr(b, "special_id", None) == "home" for b in self.buttons)) else 0
                self.buttons.insert(idx, trash_btn)
                needs_layout = True
            else:
                if not trash_btn.isVisible():
                    trash_btn.show()
        else:
            if trash_btn:
                self.buttons.remove(trash_btn)
                trash_btn.hide()
                trash_btn.deleteLater()
                needs_layout = True

        # --- 3. Install ArtanOS (Shown only on Live ISO / USB sessions) ---
        try:
            from src.vitre_installer.core.engine import is_live_system
            show_installer = is_live_system()
        except Exception:
            show_installer = False

        inst_btn = next((b for b in self.buttons if getattr(b, "special_id", None) == "install_artanos"), None)
        if show_installer:
            if not inst_btn:
                inst_btn = DesktopShortcutItem(
                    name=_("Install ArtanOS"),
                    icon_name="artan",
                    exec_cmd="vitre-installer",
                    bridge=self.bridge,
                    theme=self.theme,
                    layer=self,
                    file_path=None,
                    parent=self,
                    is_special=True,
                    special_id="install_artanos",
                )
                inst_btn.show()
                insert_idx = sum(
                    1 for b in self.buttons if getattr(b, "special_id", None) in ("home", "trash")
                )
                self.buttons.insert(insert_idx, inst_btn)
                needs_layout = True
            else:
                if not inst_btn.isVisible():
                    inst_btn.show()
        else:
            if inst_btn:
                self.buttons.remove(inst_btn)
                inst_btn.hide()
                inst_btn.deleteLater()
                needs_layout = True

        if needs_layout:
            if self._initial_placed:
                self.snap_buttons_to_grid()
        self.update()

    def _handle_delete_key(self):
        """Global DEL handler for desktop — shows confirmation for selected shortcuts."""
        try:
            sel = self.selected_buttons()
            if not sel:
                return
            # Check if any rename edit is active — don't delete while editing
            for b in sel:
                if getattr(b, "_is_renaming", False):
                    return
            # Trigger confirmation for first selected (handles multi internally)
            self.remove_shortcut(sel[0])
        except Exception:
            pass

    def _update_cut_state(self, notify_bus: bool = False):
        """Synchronizes visual cut state (darkening + opacity) on desktop shortcut buttons."""
        app = QApplication.instance()
        if app and QThread.currentThread() != app.thread():
            QTimer.singleShot(0, self, lambda: self._update_cut_state(notify_bus=notify_bus))
            return
        try:
            from src.vitre_files.core import clipboard
            cut_paths = {p.resolve() for p in clipboard.items} if (clipboard.is_cut and clipboard.has_items()) else set()
        except Exception:
            cut_paths = set()

        for btn in self.buttons:
            if getattr(btn, "is_special", False) or not btn.file_path:
                if hasattr(btn, "set_cut") and btn.is_cut():
                    btn.set_cut(False)
                continue
            is_cut = btn.file_path.resolve() in cut_paths
            if hasattr(btn, "set_cut"):
                btn.set_cut(is_cut)

        if notify_bus:
            try:
                from src.vitre_shell.core.event_bus import bus
                from src.vitre_files.core import clipboard
                bus.emit("clipboard_changed", {"is_cut": clipboard.is_cut, "items": list(cut_paths)})
            except Exception:
                pass

    def _action_cut(self, target_btn=None):
        sel = self.selected_buttons()
        if not sel and target_btn:
            sel = [target_btn]
        paths = [b.file_path for b in sel if b.file_path and b.file_path.exists() and not getattr(b, "is_special", False)]
        if paths:
            try:
                from src.vitre_files.core import clipboard
                clipboard.set_cut(paths)
                self._update_cut_state(notify_bus=True)
            except Exception:
                pass

    def _action_copy(self, target_btn=None):
        sel = self.selected_buttons()
        if not sel and target_btn:
            sel = [target_btn]
        paths = [b.file_path for b in sel if b.file_path and b.file_path.exists() and not getattr(b, "is_special", False)]
        if paths:
            try:
                from src.vitre_files.core import clipboard
                clipboard.set_copy(paths)
                self._update_cut_state(notify_bus=True)
            except Exception:
                pass

    def _action_paste(self, target_pos: Optional[QPoint] = None):
        try:
            from src.vitre_files.core import FileOperations, clipboard
            if not clipboard.has_items():
                return
            pos = target_pos or getattr(self, "_last_context_pos", None)
            if not pos:
                try:
                    pos = self.mapFromGlobal(QCursor.pos())
                except Exception:
                    pos = None
            if pos:
                self.set_next_created_item_position(pos)
                for item in getattr(clipboard, "items", []):
                    p = Path(item)
                    self.set_pending_position(p.name, pos)
            ok = FileOperations.paste_from_clipboard(self.desktop_dir, is_async=True)
            self._update_cut_state(notify_bus=True)
            if ok:
                self.load_desktop_items()
        except Exception:
            pass

    def _action_cancel_cut(self):
        try:
            from src.vitre_files.core import clipboard
            if clipboard.is_cut:
                clipboard.clear()
                self._update_cut_state(notify_bus=True)
        except Exception:
            pass

    def keyPressEvent(self, event):
        # Don't interfere with inline rename
        if any(getattr(b, "_is_renaming", False) for b in self.buttons):
            super().keyPressEvent(event)
            return

        if event.key() == Qt.Key_F5:
            self.load_desktop_items()
            event.accept()
            return

        if (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_X:
            self._action_cut()
            event.accept()
            return
        elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_C:
            self._action_copy()
            event.accept()
            return
        elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_V:
            self._action_paste()
            event.accept()
            return
        elif (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_A:
            for b in self.buttons:
                self.select_button(b)
            event.accept()
            return
        elif event.key() == Qt.Key_Escape:
            self._action_cancel_cut()
            self.clear_selection()
            event.accept()
            return
        elif event.key() in (Qt.Key_Delete, Qt.Key_Back):
            sel = self.selected_buttons()
            if sel:
                self._handle_delete_key()
                event.accept()
                return
        super().keyPressEvent(event)

    def _on_desktop_dir_changed(self, path_str: str):
        self.load_desktop_items()

    # Canonical English names for built-in apps (stable `Name=` fallback).
    SYSTEM_DESKTOP_NAMES_EN = {
        "vitre-store": "Vitre Store",
        "vitre-files": "Vitre Files",
        "vitre-terminal": "Vitre Terminal",
        "vitre-settings": "Settings",
        "vitre-sysman": "System Manager",
        "vitre-diskman": "Disk Manager",
        "vitre-videos": "Videos",
        "vitre-photos": "Photos",
        "vitre-drivers": "Driver Manager",
        "vitre-mail": "Mail",
        "vitre-quickstart": "Quick Start",
        "vitre-screcorder": "Screen Recorder",
        "vitre-scsaver": "Screen Recorder",
        "vitre-notepad": "Notepad",
        "vitre-calculator": "Calculator",
        "vitre-archive": "Archive Manager",
        "vitre-clock": "Clock",
        "vitre-camera": "Camera",
    }

    def ensure_default_shortcuts(self):
        """Ensures essential system .desktop entries exist in ~/Desktop.

        Writes a stable English `Name=` plus a `Name[<lang>]=` entry for the
        current language (when not English), so desktop shortcuts keep working
        and re-localize after a language switch instead of freezing the name
        that was active at creation time.
        """
        from src.vitre_shell.core.config import config
        if config.get("desktop.initialized_defaults", False):
            return

        try:
            try:
                from src.vitre_shell.core.i18n import get_current_language
                curr_lang = (get_current_language() or "en").split("_")[0].split("-")[0].lower()
            except Exception:
                curr_lang = "en"
            defaults = [
                ("vitre-store.desktop", "vitre-store", "store", "vitre-store"),
                ("vitre-files.desktop", "vitre-files", "folder", "vitre-files"),
                ("vitre-terminal.desktop", "vitre-terminal", "terminal", "vitre-terminal"),
                ("vitre-settings.desktop", "vitre-settings", "settings", "vitre-settings"),
                ("vitre-sysman.desktop", "vitre-sysman", "sysman", "vitre-sysman"),
            ]
            live_names = {
                "vitre-store": _("Vitre Store"),
                "vitre-files": _("Vitre Files"),
                "vitre-terminal": _("Vitre Terminal"),
                "vitre-settings": _("Settings"),
                "vitre-sysman": _("System Manager"),
            }
            try:
                entries = [e for e in self.desktop_dir.iterdir() if not e.name.startswith(".")]
            except Exception:
                entries = []

            existing_filenames = {e.name.lower() for e in entries}

            for filename, app_id, icon, exec_cmd in defaults:
                if filename.lower() not in existing_filenames:
                    fpath = self.desktop_dir / filename
                    name_en = self.SYSTEM_DESKTOP_NAMES_EN[app_id]
                    name_live = live_names[app_id]
                    lines = [
                        "[Desktop Entry]",
                        "Type=Application",
                        f"Name={name_en}",
                    ]
                    if curr_lang not in ("en", "") and name_live and name_live != name_en:
                        lines.append(f"Name[{curr_lang}]={name_live}")
                    lines += [
                        f"Exec={exec_cmd}",
                        f"Icon={icon}",
                        "Terminal=false",
                    ]
                    fpath.write_text("\n".join(lines) + "\n", encoding="utf-8")

            config.set("desktop.initialized_defaults", True)
            config.save()
        except Exception:
            pass

    def _parse_desktop_file(self, path: Path) -> Tuple[str, str, str]:
        import re
        from src.vitre_ui.core.svgicons import get_icon_for_file
        from src.vitre_shell.core.i18n import get_current_language
        stem = path.stem.lower()
        # Yinelenen kısayolların `_1`, `_2` ekini yoksay (örn. `vitre-terminal_1`).
        norm_stem = re.sub(r'_\d+$', '', stem)
        system_app_names = {
            "vitre-files": _("Vitre Files"),
            "vitre-terminal": _("Vitre Terminal"),
            "vitre-settings": _("Settings"),
            "vitre-store": _("Vitre Store"),
            "vitre-sysman": _("System Manager"),
            "vitre-diskman": _("Disk Manager"),
            "vitre-videos": _("Videos"),
            "vitre-photos": _("Photos"),
            "vitre-drivers": _("Driver Manager"),
            "vitre-mail": _("Mail"),
            "vitre-quickstart": _("Quick Start"),
            "vitre-screcorder": _("Screen Recorder"),
            "vitre-scsaver": _("Screen Recorder"),
            "vitre-notepad": _("Notepad"),
            "vitre-calculator": _("Calculator"),
            "vitre-archive": _("Archive Manager"),
            "vitre-clock": _("Clock"),
            "vitre-camera": _("Camera"),
            "vitre-debinstaller": _("Package Installer"),
        }
        stem_aliases = {
            "package installer": "vitre-debinstaller",
            "package-installer": "vitre-debinstaller",
            "debinstaller": "vitre-debinstaller",
            "paket yükleyici": "vitre-debinstaller",
            "paket yukleyici": "vitre-debinstaller",
            "paket-yukleyici": "vitre-debinstaller",
            "camera": "vitre-camera",
            "kamera": "vitre-camera",
            "clock": "vitre-clock",
            "saat": "vitre-clock",
            "calculator": "vitre-calculator",
            "hesap makinesi": "vitre-calculator",
            "hesap-makinesi": "vitre-calculator",
            "archive": "vitre-archive",
            "archive manager": "vitre-archive",
            "archive-manager": "vitre-archive",
            "arşiv": "vitre-archive",
            "arsiv": "vitre-archive",
            "arşiv yöneticisi": "vitre-archive",
            "arsiv yoneticisi": "vitre-archive",
            "notepad": "vitre-notepad",
            "not defteri": "vitre-notepad",
            "not-defteri": "vitre-notepad",
            "videos": "vitre-videos",
            "videolar": "vitre-videos",
            "photos": "vitre-photos",
            "fotograflar": "vitre-photos",
            "fotoğraflar": "vitre-photos",
            "driver manager": "vitre-drivers",
            "surucu yoneticisi": "vitre-drivers",
            "sürücü yöneticisi": "vitre-drivers",
            "mail": "vitre-mail",
            "e-posta": "vitre-mail",
            "eposta": "vitre-mail",
            "quickstart": "vitre-quickstart",
            "quick start": "vitre-quickstart",
            "hızlı başlangıç": "vitre-quickstart",
            "hizli baslangic": "vitre-quickstart",
            "kılavuz": "vitre-quickstart",
            "kilavuz": "vitre-quickstart",
            "guide": "vitre-quickstart",
            "help": "vitre-quickstart",
            "screen recorder": "vitre-screcorder",
            "ekran kaydedici": "vitre-screcorder",
            "disk manager": "vitre-diskman",
            "disk yoneticisi": "vitre-diskman",
            "disk yöneticisi": "vitre-diskman",
            "settings": "vitre-settings",
            "ayarlar": "vitre-settings",
            "terminal": "vitre-terminal",
            "files": "vitre-files",
            "dosyalar": "vitre-files",
            "store": "vitre-store",
            "magaza": "vitre-store",
            "mağaza": "vitre-store",
        }

        icon = get_icon_for_file(path)
        exec_cmd = path.stem
        name_generic = None
        name_localized = None
        raw_lang = (get_current_language() or "en").lower()
        curr_lang = raw_lang.split("_")[0].split("-")[0]

        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            in_desktop_entry = False
            for line in content.splitlines():
                line = line.strip()
                if line.startswith("["):
                    # Only parse entries in the primary [Desktop Entry] section
                    # Sub-actions like [Desktop Action new-private-window] must not overwrite the main app
                    in_desktop_entry = (line.lower() == "[desktop entry]")
                    continue
                if not in_desktop_entry:
                    continue
                if line.startswith(f"Name[{raw_lang}]=") or line.startswith(f"Name[{curr_lang}]="):
                    name_localized = line.split("=", 1)[1].strip()
                elif line.startswith("Name=") and not line.startswith("Name["):
                    name_generic = line.split("=", 1)[1].strip()
                elif line.startswith("Icon="):
                    icon = line.split("=", 1)[1].strip()
                elif line.startswith("Exec="):
                    raw_exec = line.split("=", 1)[1].strip()
                    exec_cmd = re.sub(r"%[a-zA-Z]", "", raw_exec).strip()
        except Exception:
            pass

        # Identify if this shortcut corresponds to an internal/system app
        exec_first = exec_cmd.split()[0].replace("'", "").replace('"', "") if exec_cmd else ""
        exec_stem = Path(exec_first).stem.lower() if exec_first else ""
        native_key = None
        if norm_stem in system_app_names:
            native_key = norm_stem
        elif norm_stem in stem_aliases:
            native_key = stem_aliases[norm_stem]
        elif exec_stem in system_app_names:
            native_key = exec_stem
        elif exec_stem in stem_aliases:
            native_key = stem_aliases[exec_stem]

        if native_key:
            # If the desktop file contains an explicit translation for the active language,
            # use it; otherwise evaluate the live reactive system_app_names translation!
            name = name_localized or system_app_names[native_key]
        else:
            name = name_localized or name_generic or path.stem

        return name, icon, exec_cmd

    def load_desktop_items(self):
        """Scans ~/Desktop directory and creates/synchronizes desktop icon items."""
        app = QApplication.instance()
        if app and QThread.currentThread() != app.thread():
            QTimer.singleShot(0, self, self.load_desktop_items)
            return
        if not self.desktop_dir.exists():
            return

        try:
            raw_entries = [p for p in self.desktop_dir.iterdir() if not p.name.startswith(".")]
        except Exception:
            raw_entries = []

        current_paths = set()
        for p in raw_entries:
            current_paths.add(p)
            try:
                current_paths.add(p.resolve())
            except Exception:
                pass

        # 1. Deduplicate buttons: ensure at most ONE button exists per special_id or filename
        seen_specials = set()
        seen_names = set()
        for btn in list(self.buttons):
            if getattr(btn, "is_special", False):
                sid = getattr(btn, "special_id", None)
                if sid in seen_specials:
                    self.buttons.remove(btn)
                    btn.hide()
                    btn.deleteLater()
                else:
                    seen_specials.add(sid)
                continue

            if not btn.file_path:
                self.buttons.remove(btn)
                btn.hide()
                btn.deleteLater()
                continue

            fname = btn.file_path.name
            if fname in seen_names:
                # Remove duplicate button immediately
                self.buttons.remove(btn)
                btn.hide()
                btn.deleteLater()
                continue

            # Verify the item actually exists in desktop folder
            desk_target = self.desktop_dir / fname
            is_present = (
                btn.file_path in current_paths or
                desk_target in current_paths or
                btn.file_path.exists() or
                os.path.lexists(btn.file_path) or
                desk_target.exists() or
                os.path.lexists(desk_target)
            )
            if not is_present:
                self.buttons.remove(btn)
                btn.hide()
                btn.deleteLater()
                continue

            seen_names.add(fname)

        # 2. Add buttons for newly appeared entries
        new_buttons = []
        for p in raw_entries:
            if p.name in seen_names:
                # Button already exists on desktop! Update attributes if needed
                for btn in self.buttons:
                    if btn.file_path and btn.file_path.name == p.name:
                        if p.suffix.lower() == ".desktop":
                            name, icon, exec_cmd = self._parse_desktop_file(p)
                        else:
                            name = p.name
                            icon = _get_icon_for_desktop_file(p)
                            exec_cmd = f"vitre-files '{p}'" if p.is_dir() else str(p)
                        if btn.text() != name:
                            btn.setText(name)
                        if btn.exec_cmd != exec_cmd:
                            btn.exec_cmd = exec_cmd
                        if getattr(btn, "icon_name", None) != icon:
                            btn.icon_name = icon
                        btn.update_icon()
                continue

            if p.suffix.lower() == ".desktop":
                name, icon, exec_cmd = self._parse_desktop_file(p)
            elif p.is_dir():
                name = p.name
                icon = "folder"
                exec_cmd = f"vitre-files '{p}'"
            else:
                name = p.name
                icon = _get_icon_for_desktop_file(p)
                exec_cmd = str(p)

            btn = DesktopShortcutItem(
                name=name,
                icon_name=icon,
                exec_cmd=exec_cmd,
                bridge=self.bridge,
                theme=self.theme,
                layer=self,
                file_path=p,
                parent=self
            )
            seen_names.add(p.name)
            dpos = None
            if hasattr(self, "_pending_drop_positions"):
                for candidate in (p, getattr(p, "resolve", lambda: None)(), p.name, str(p)):
                    if candidate and candidate in self._pending_drop_positions:
                        dpos = self._pending_drop_positions.pop(candidate)
                        break
            if dpos is None and getattr(self, "_next_created_item_position", None):
                dpos = self._next_created_item_position
                self._next_created_item_position = None

            if dpos is not None:
                col, row = self.get_grid_cell_for_point(dpos)
                free_col, free_row = self.find_free_grid_cell(col, row, exclude_btn=btn, exclude_sid=p.name)
                target_x = self.GRID_START_X + free_col * self.cell_width
                target_y = self.grid_start_y + free_row * self.cell_height
                btn.move(target_x, target_y)
                from src.vitre_shell.core.config import config
                positions = dict(config.get("desktop.shortcut_positions", {}) or {})
                positions[p.name] = {"col": free_col, "row": free_row}
                config.set("desktop.shortcut_positions", positions)
                config.save()
            else:
                from src.vitre_shell.core.config import config
                saved_positions = config.get("desktop.shortcut_positions", {}) or {}
                pos_info = saved_positions.get(p.name)
                if pos_info and "col" in pos_info and "row" in pos_info:
                    c = int(pos_info["col"])
                    r = int(pos_info["row"])
                    target_x = self.GRID_START_X + c * self.cell_width
                    target_y = self.grid_start_y + r * self.cell_height
                    btn.move(target_x, target_y)

            btn.show()
            self.buttons.append(btn)
            new_buttons.append(btn)

        self.sync_special_shortcuts()

        if not self._initial_placed:
            self.arrange_default_grid()
        elif new_buttons:
            self.snap_buttons_to_grid(new_buttons)

        self._update_cut_state(notify_bus=False)
        self.update()

    def _get_shortcut_id(self, btn: DesktopShortcutItem) -> str:
        if getattr(btn, "is_special", False) and getattr(btn, "special_id", None):
            return f"special:{btn.special_id}"
        if btn.file_path:
            return btn.file_path.name
        return btn.text()

    def save_shortcut_positions(self):
        """Saves current grid coordinates of all desktop shortcuts to config."""
        from src.vitre_shell.core.config import config
        cw = self.cell_width
        ch = self.cell_height
        gy = self.grid_start_y
        positions = dict(config.get("desktop.shortcut_positions", {}) or {})
        for btn in self.buttons:
            sid = self._get_shortcut_id(btn)
            col = max(0, round((btn.x() - self.GRID_START_X) / cw))
            row = max(0, round((btn.y() - gy) / ch))
            positions[sid] = {"col": col, "row": row}
        config.set("desktop.shortcut_positions", positions)
        config.save()
        return

    def get_grid_cell_for_point(self, pt: QPoint) -> Tuple[int, int]:
        """
        Calculates grid cell (col, row) corresponding to a point in DesktopShortcutsLayer coordinates.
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
        exclude_btn: Optional[DesktopShortcutItem] = None,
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

    def set_pending_position(self, path_or_name, pos: QPoint, exclude_btn: Optional[DesktopShortcutItem] = None):
        """
        Assigns a target desktop position (e.g. mouse click position) for a newly created or dropped item.
        Calculates the grid cell (col, row), ensures it doesn't conflict with occupied cells,
        and saves it immediately to config so it persists across reboots.
        """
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
            self._pending_drop_positions[self.desktop_dir / name] = pos

        col, row = self.get_grid_cell_for_point(pos)
        free_col, free_row = self.find_free_grid_cell(col, row, exclude_btn=exclude_btn, exclude_sid=name)

        from src.vitre_shell.core.config import config
        positions = dict(config.get("desktop.shortcut_positions", {}) or {})
        positions[name] = {"col": free_col, "row": free_row}
        config.set("desktop.shortcut_positions", positions)
        config.save()

    def set_next_created_item_position(self, pos: QPoint):
        """Pre-stages mouse position for the next folder or file created on the desktop."""
        self._next_created_item_position = pos

    def select_and_edit_item(self, target: Path):
        """Finds newly created shortcut item and opens inline rename editor."""
        target_name = target.name if isinstance(target, Path) else str(target)
        for btn in self.buttons:
            if (btn.file_path and btn.file_path.name == target_name) or btn.text() == target_name:
                self.clear_selection()
                self.select_button(btn)
                if hasattr(btn, "start_rename"):
                    QTimer.singleShot(100, btn.start_rename)
                break

    def reset_desktop(self, remove_broken_links: bool = True):
        """Resets desktop shortcuts layout, cleans up broken links / orphan buttons, and reloads defaults."""
        from src.vitre_shell.core.config import config
        # 1. Reset saved shortcut positions
        config.set("desktop.shortcut_positions", {})
        config.set("desktop.initialized_defaults", False)
        config.save()

        # 2. Clean up broken symlinks in desktop directories
        if remove_broken_links:
            folders = [self.desktop_dir, Path.home() / "Desktop", Path.home() / "Masaüstü"]
            seen_folders = set()
            for desk_folder in folders:
                if desk_folder in seen_folders or not desk_folder.exists():
                    continue
                seen_folders.add(desk_folder)
                try:
                    for entry in desk_folder.iterdir():
                        if (os.path.islink(entry) or entry.is_symlink()) and not entry.exists():
                            try:
                                entry.unlink(missing_ok=True)
                            except Exception:
                                try:
                                    os.remove(entry)
                                except Exception:
                                    pass
                except Exception:
                    pass

        # 3. Ensure defaults and reload
        self.ensure_default_shortcuts()
        self.load_desktop_items()
        self.arrange_default_grid(reset_to_default=True)
        self.update()

    def arrange_default_grid(self, reset_to_default: bool = False):
        """
        Positions all desktop shortcuts according to saved grid positions,
        or default vertical column layout (alt alta: top-to-bottom, left-to-right)
        for any shortcuts that don't have saved positions.
        """
        from src.vitre_shell.core.config import config
        saved_positions = {} if reset_to_default else (config.get("desktop.shortcut_positions", {}) or {})

        cw = self.cell_width
        ch = self.cell_height
        gy = self.grid_start_y

        btn_w = 76 if self.current_icon_size <= 36 else (104 if self.current_icon_size >= 56 else 88)
        btn_h = 72 if self.current_icon_size <= 36 else (96 if self.current_icon_size >= 56 else 82)

        # Determine realistic available vertical height (avoid premature clamping on unlaid-out widget)
        avail_h = 0
        if self.height() > 200:
            avail_h = self.height()
        elif self.parentWidget() and self.parentWidget().height() > 200:
            avail_h = self.parentWidget().height()

        if avail_h <= 200:
            screen = self.screen() or (QGuiApplication.primaryScreen() if QGuiApplication.instance() else None)
            if screen:
                avail_h = screen.geometry().height()
            else:
                avail_h = 768

        usable_h = max(100, avail_h - self._bottom_reserve)
        max_rows = max(1, int((usable_h - gy - btn_h) // ch) + 1) if usable_h - gy >= btn_h else 1

        occupied = {}
        unpositioned = []

        if not reset_to_default and saved_positions:
            for btn in self.buttons:
                sid = self._get_shortcut_id(btn)
                pos_info = saved_positions.get(sid)
                if pos_info and "col" in pos_info and "row" in pos_info:
                    c = int(pos_info["col"])
                    r = int(pos_info["row"])
                    if (c, r) not in occupied:
                        occupied[(c, r)] = btn
                        target_x = self.GRID_START_X + c * cw
                        target_y = gy + r * ch
                        btn.move(target_x, target_y)
                    else:
                        unpositioned.append(btn)
                else:
                    unpositioned.append(btn)
        else:
            unpositioned = list(self.buttons)

        # Place remaining/unpositioned items vertically (alt alta: top-to-bottom, column 0 first, then column 1...)
        cur_col = 0
        cur_row = 0
        for btn in unpositioned:
            while (cur_col, cur_row) in occupied or cur_row >= max_rows:
                if cur_row >= max_rows:
                    cur_row = 0
                    cur_col += 1
                else:
                    cur_row += 1
            occupied[(cur_col, cur_row)] = btn
            target_x = self.GRID_START_X + cur_col * cw
            target_y = gy + cur_row * ch
            btn.move(target_x, target_y)
            cur_row += 1

        self._initial_placed = True
        if (reset_to_default or unpositioned) and avail_h >= 400 and self.width() >= 400:
            self.save_shortcut_positions()

    def snap_buttons_to_grid(self, moved_buttons=None):
        """
        Snaps buttons to nearest grid cells avoiding collisions and clamping
        strictly within the visible desktop bounds (avoiding panels/dock overlap).
        """
        is_all_snap = (moved_buttons is None)
        if not moved_buttons:
            moved_buttons = self.buttons

        cw = self.cell_width
        ch = self.cell_height
        gy = self.grid_start_y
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

        avail_w = 0
        if self.width() > 200:
            avail_w = self.width()
        elif self.parentWidget() and self.parentWidget().width() > 200:
            avail_w = self.parentWidget().width()

        if avail_w <= 200:
            screen = self.screen() or (QGuiApplication.primaryScreen() if QGuiApplication.instance() else None)
            avail_w = screen.geometry().width() if screen else 1024

        usable_h = max(100, avail_h - self._bottom_reserve)
        max_cols = max(1, (avail_w - self.GRID_START_X - btn_w) // cw + 1)
        max_rows = max(1, int((usable_h - gy - btn_h) // ch) + 1) if usable_h - gy >= btn_h else 1

        occupied = {}
        for btn in self.buttons:
            if btn not in moved_buttons:
                col = max(0, min(max_cols - 1, round((btn.x() - self.GRID_START_X) / cw)))
                row = max(0, min(max_rows - 1, round((btn.y() - gy) / ch)))
                occupied[(col, row)] = btn

        from src.vitre_shell.core.config import config
        saved_positions = config.get("desktop.shortcut_positions", {}) or {}

        for btn in moved_buttons:
            sid = self._get_shortcut_id(btn)
            pos_info = saved_positions.get(sid)

            if is_all_snap and pos_info and "col" in pos_info and "row" in pos_info:
                ideal_col = max(0, min(max_cols - 1, int(pos_info["col"])))
                ideal_row = max(0, min(max_rows - 1, int(pos_info["row"])))
            else:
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

        self.save_shortcut_positions()
        self.update()

    def sort_shortcuts(self, mode: str = "name"):
        """
        Sorts desktop shortcuts by 'name' (alphabetical), 'size' (file size),
        or 'date' (modification time), and arranges them sequentially in columns.
        """
        from src.vitre_shell.core.config import config
        config.set("desktop.sort_mode", mode)
        config.save()

        def _turkish_sort_key(s: str) -> str:
            tr_map = {
                'a': 'a', 'b': 'b', 'c': 'c', 'ç': 'c\uffff',
                'd': 'd', 'e': 'e', 'f': 'f', 'g': 'g', 'ğ': 'g\uffff',
                'h': 'h', 'ı': 'h\uffff', 'i': 'i', 'j': 'j', 'k': 'k',
                'l': 'l', 'm': 'm', 'n': 'n', 'o': 'o', 'ö': 'o\uffff',
                'p': 'p', 'r': 'r', 's': 's', 'ş': 's\uffff',
                't': 't', 'u': 'u', 'ü': 'u\uffff', 'v': 'v', 'y': 'y', 'z': 'z'
            }
            s_clean = (s or "").replace("İ", "i").replace("I", "ı").lower()
            return "".join(tr_map.get(ch, ch) for ch in s_clean)

        def _sort_key(btn):
            is_special = getattr(btn, "is_special", False)
            special_id = getattr(btn, "special_id", "")
            special_order = 0 if special_id == "home" else (1 if special_id == "trash" else 2)
            name_key = _turkish_sort_key(btn.text())
            fp = getattr(btn, "file_path", None)

            if mode == "name":
                return (0 if is_special else 1, special_order if is_special else 0, name_key)

            elif mode == "size":
                size_val = -1
                is_dir = False
                if fp and fp.exists():
                    try:
                        if fp.is_file():
                            size_val = fp.stat().st_size
                        elif fp.is_dir():
                            is_dir = True
                    except Exception:
                        pass
                if is_special:
                    return (0, special_order, name_key)
                if is_dir:
                    return (1, 0, name_key)
                return (2, -size_val, name_key)

            elif mode == "date":
                mtime_val = 0.0
                if fp and fp.exists():
                    try:
                        mtime_val = fp.stat().st_mtime
                    except Exception:
                        pass
                if is_special:
                    return (0, special_order, name_key)
                return (1, -mtime_val, name_key)

            return (0 if is_special else 1, name_key)

        self.buttons.sort(key=_sort_key)

        cw = self.cell_width
        ch = self.cell_height
        gy = self.grid_start_y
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

        usable_h = max(100, avail_h - self._bottom_reserve)
        max_rows = max(1, int((usable_h - gy - btn_h) // ch) + 1) if usable_h - gy >= btn_h else 1

        cur_col = 0
        cur_row = 0
        positions = {}
        for btn in self.buttons:
            target_x = self.GRID_START_X + cur_col * cw
            target_y = gy + cur_row * ch
            btn.move(target_x, target_y)
            sid = self._get_shortcut_id(btn)
            positions[sid] = {"col": cur_col, "row": cur_row}
            cur_row += 1
            if cur_row >= max_rows:
                cur_row = 0
                cur_col += 1

        config.set("desktop.shortcut_positions", positions)
        config.save()
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._initial_placed and self.width() > 200 and self.height() > 200:
            self.arrange_default_grid()
        elif self._initial_placed:
            screen = self.screen() or (QGuiApplication.primaryScreen() if QGuiApplication.instance() else None)
            screen_w = screen.geometry().width() if screen else 1024
            screen_h = screen.geometry().height() if screen else 768
            # Only pull back offscreen icons when desktop layer is at or near full display resolution
            if self.width() >= (screen_w - 60) and self.height() >= (screen_h - 100):
                usable_h = self.height() - self._bottom_reserve
                offscreen = [
                    b for b in self.buttons
                    if (b.x() + b.width() > self.width()) or (b.y() + b.height() > usable_h)
                ]
                if offscreen:
                    self.snap_buttons_to_grid(offscreen)

    def mousePressEvent(self, event):
        desktop = self.window()
        if desktop and hasattr(desktop, "_hide_flyouts_and_launcher"):
            desktop._hide_flyouts_and_launcher()
        elif desktop and hasattr(desktop, "_hide_flyouts"):
            desktop._hide_flyouts()
            if hasattr(desktop, "launcher") and desktop.launcher and desktop.launcher.isVisible():
                desktop.launcher.animate_close()
        if event.button() == Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            over_button = False
            for btn in self.buttons:
                if btn.geometry().contains(pos):
                    over_button = True
                    break
            if not over_button:
                if not (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
                    self.clear_selection()
                    self.setFocus()
                self._rubber_origin = pos
                self._rubber_modifiers = event.modifiers()
                if hasattr(self, "rubber_band") and self.rubber_band:
                    self.rubber_band.setGeometry(QRect(self._rubber_origin, QSize()))
                    self.rubber_band.show()
                try:
                    self.grabMouse()
                except Exception:
                    pass
                self._start_rubber_drag_timer()
                event.accept()
                return
            else:
                event.ignore()
                return
        elif event.button() == Qt.RightButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            self._last_context_pos = pos
        super().mousePressEvent(event)

    def _start_rubber_drag_timer(self):
        timer = getattr(self, "_rubber_drag_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setInterval(25)
            timer.timeout.connect(self._on_rubber_drag_tick)
            self._rubber_drag_timer = timer
        if not timer.isActive():
            timer.start()

    def _update_rubber_band_to(self, pos: QPoint, modifiers=None):
        if getattr(self, "_rubber_origin", None) is None:
            return
        if modifiers is None:
            modifiers = getattr(self, "_rubber_modifiers", Qt.NoModifier)
        rect = QRect(self._rubber_origin, pos).normalized()
        if hasattr(self, "rubber_band") and self.rubber_band:
            self.rubber_band.setGeometry(rect)
        for btn in self.buttons:
            if rect.intersects(btn.geometry()):
                self.select_button(btn)
            elif not (modifiers & (Qt.ControlModifier | Qt.ShiftModifier)):
                self.deselect_button(btn)

    def _on_rubber_drag_tick(self):
        if getattr(self, "_rubber_origin", None) is None:
            self._end_rubber_band()
            return
        buttons = QGuiApplication.mouseButtons()
        if not (buttons & Qt.LeftButton):
            self._end_rubber_band()
            return
        try:
            local_pos = self.mapFromGlobal(QCursor.pos())
            self._update_rubber_band_to(local_pos, QGuiApplication.keyboardModifiers())
        except Exception:
            pass

    def _end_rubber_band(self):
        timer = getattr(self, "_rubber_drag_timer", None)
        if timer is not None and timer.isActive():
            timer.stop()
        if getattr(self, "_rubber_origin", None) is not None:
            try:
                self.releaseMouse()
            except Exception:
                pass
        if hasattr(self, "rubber_band") and self.rubber_band:
            self.rubber_band.hide()
        self._rubber_origin = None

    def mouseMoveEvent(self, event):
        if getattr(self, "_rubber_origin", None) is not None:
            if not (event.buttons() & Qt.LeftButton):
                self._end_rubber_band()
                event.accept()
                return
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            self._rubber_modifiers = event.modifiers()
            self._update_rubber_band_to(pos, event.modifiers())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if getattr(self, "_rubber_origin", None) is not None:
            self._end_rubber_band()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def focusOutEvent(self, event):
        if getattr(self, "_rubber_origin", None) is not None:
            if not (QGuiApplication.mouseButtons() & Qt.LeftButton):
                self._end_rubber_band()
        super().focusOutEvent(event)

    def hideEvent(self, event):
        if getattr(self, "_rubber_origin", None) is not None:
            self._end_rubber_band()
        super().hideEvent(event)

    def contextMenuEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        self._last_context_pos = pos
        desktop = self.window()
        if desktop and hasattr(desktop, "show_desktop_context_menu"):
            if hasattr(desktop, "_is_pos_over_window_or_panel"):
                desktop_local = desktop.mapFromGlobal(gpos)
                if desktop._is_pos_over_window_or_panel(desktop_local):
                    event.accept()
                    return
            desktop.show_desktop_context_menu(gpos, target_pos=pos)
            event.accept()
            return
        super().contextMenuEvent(event)

    def selected_buttons(self):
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

    def select_button(self, btn):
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

    def deselect_button(self, btn):
        if hasattr(btn, "set_selected"):
            btn.set_selected(False)
        elif btn.property("selected"):
            btn.setProperty("selected", False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            btn.update()
        btn.clearFocus()

    def toggle_button(self, btn):
        if btn.property("selected"):
            self.deselect_button(btn)
        else:
            self.select_button(btn)

    def is_button_selected(self, btn):
        return btn.property("selected") is True

    def _is_pos_over_window_or_panel(self, pos: QPoint) -> bool:
        desktop = self.window()
        if desktop and desktop is not self and hasattr(desktop, "_is_pos_over_window_or_panel"):
            gpos = self.mapToGlobal(pos)
            desktop_pos = desktop.mapFromGlobal(gpos)
            return desktop._is_pos_over_window_or_panel(desktop_pos)
        return False

    def dragEnterEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self._is_pos_over_window_or_panel(pos):
            event.ignore()
            return
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-shortcut-item") or mime.hasFormat("application/x-vitre-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self._is_pos_over_window_or_panel(pos):
            event.ignore()
            return
        mime = event.mimeData()
        if mime.hasFormat("application/x-vitre-shortcut-item") or mime.hasFormat("application/x-vitre-shortcut") or bool(_extract_drag_paths(mime)):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if self._is_pos_over_window_or_panel(pos):
            event.ignore()
            return
        mime = event.mimeData()

        if mime.hasFormat("application/x-vitre-shortcut-item"):
            try:
                raw_ids = json.loads(mime.data("application/x-vitre-shortcut-item").data().decode("utf-8"))
            except Exception:
                raw_ids = []
            if raw_ids:
                moved_buttons = [b for b in self.buttons if self._get_shortcut_id(b) in raw_ids]
                if moved_buttons:
                    base_btn = moved_buttons[0]
                    base_offset = pos - QPoint(base_btn.width() // 2, base_btn.height() // 2)
                    orig_base_pos = base_btn.pos()
                    for btn in moved_buttons:
                        delta = btn.pos() - orig_base_pos
                        new_x = max(8, min(self.width() - btn.width() - 8, base_offset.x() + delta.x()))
                        new_y = max(8, min(self.height() - btn.height() - 8, base_offset.y() + delta.y()))
                        btn.move(new_x, new_y)
                    self.snap_buttons_to_grid(moved_buttons)
                    event.acceptProposedAction()
                    return

        if mime.hasFormat("application/x-vitre-shortcut"):
            raw = mime.data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            if app_info:
                self.add_shortcut_at(app_info, pos)
                event.acceptProposedAction()
                return

        sources = _extract_drag_paths(mime)
        if sources:
            desktop_res = self.desktop_dir.resolve()
            source_set = {s.resolve() for s in sources}
            existing_btn_paths = {b.file_path.resolve() for b in self.buttons if b.file_path}
            all_internal = all(s.resolve() in existing_btn_paths for s in sources)

            if all_internal:
                moved_buttons = [b for b in self.buttons if b.file_path and b.file_path.resolve() in source_set]
                if moved_buttons:
                    base_btn = moved_buttons[0]
                    base_offset = pos - QPoint(base_btn.width() // 2, base_btn.height() // 2)
                    orig_base_pos = base_btn.pos()
                    for btn in moved_buttons:
                        delta = btn.pos() - orig_base_pos
                        new_x = max(8, min(self.width() - btn.width() - 8, base_offset.x() + delta.x()))
                        new_y = max(8, min(self.height() - btn.height() - 8, base_offset.y() + delta.y()))
                        btn.move(new_x, new_y)
                    self.snap_buttons_to_grid(moved_buttons)
                event.acceptProposedAction()
                return
            else:
                valid_sources = [
                    s for s in sources
                    if s.resolve() != desktop_res
                    and not desktop_res.is_relative_to(s.resolve())
                    and s.resolve().parent != desktop_res
                    and s.resolve() not in existing_btn_paths
                ]
                if valid_sources:
                    if not hasattr(self, "_pending_drop_positions"):
                        self._pending_drop_positions = {}
                    for s in valid_sources:
                        target = (self.desktop_dir / s.name).resolve()
                        self.set_pending_position(target, pos)
                    from src.vitre_files.core import FileOperations
                    ok = FileOperations.move_items(valid_sources, self.desktop_dir, is_async=True)
                    if ok:
                        self.load_desktop_items()
                    event.acceptProposedAction()
                    return

        super().dropEvent(event)

    def add_shortcut_at(self, app_info: dict, drop_pos: QPoint):
        base_name = app_info.get("name", "App")
        icon = app_info.get("icon", "application-x-executable")
        exec_cmd = app_info.get("exec", "") or app_info.get("id", "") or base_name.lower()
        if not exec_cmd:
            return

        import re
        # Dosya adını yerelleşmiş görünen addan değil, gerçek paket/uygulama
        # kimliğinden üret (örn. "vitre-terminal.desktop"). Böylece dil
        # değişiminde `_parse_desktop_file` doğru paketi bulur.
        app_id = (app_info.get("id") or "").strip()
        if app_id.endswith(".desktop"):
            app_id = app_id[:-8]
        if app_id:
            slug = re.sub(r'[^a-zA-Z0-9_.\-]', '_', app_id)
        else:
            slug = re.sub(r'[^a-zA-Z0-9_\-]', '_', base_name.lower())
        desktop_file = self.desktop_dir / f"{slug}.desktop"
        idx = 1
        while desktop_file.exists():
            desktop_file = self.desktop_dir / f"{slug}_{idx}.desktop"
            idx += 1

        # Register pending position BEFORE file writing so that when QFileSystemWatcher fires load_desktop_items,
        # it knows exactly where the shortcut was dropped!
        self.set_pending_position(desktop_file.resolve(), drop_pos)
        self.set_pending_position(desktop_file.name, drop_pos)

        # Check if an existing source desktop file exists
        src_path = app_info.get("path")
        copied = False
        if src_path and Path(src_path).is_file():
            try:
                content = Path(src_path).read_text(encoding="utf-8", errors="ignore")
                desktop_file.write_text(content, encoding="utf-8")
                copied = True
            except Exception:
                pass
        if not copied:
            xdg_candidate = Path("config/xdg") / f"{slug}.desktop"
            if xdg_candidate.is_file():
                try:
                    content = xdg_candidate.read_text(encoding="utf-8", errors="ignore")
                    desktop_file.write_text(content, encoding="utf-8")
                    copied = True
                except Exception:
                    pass

        if not copied:
            from src.vitre_shell.core.i18n import get_current_language
            curr_lang = (get_current_language() or "en").split("_")[0].split("-")[0].lower()
            name_en = self.SYSTEM_DESKTOP_NAMES_EN.get(slug, self.SYSTEM_DESKTOP_NAMES_EN.get(app_id, base_name))
            lines = [
                "[Desktop Entry]",
                "Type=Application",
                f"Name={name_en}",
            ]
            if curr_lang not in ("en", "") and base_name and base_name != name_en:
                lines.append(f"Name[{curr_lang}]={base_name}")
            lines += [
                f"Exec={exec_cmd}",
                f"Icon={icon}",
                "Terminal=false",
            ]
            try:
                desktop_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            except Exception:
                pass

        try:
            import os
            os.chmod(desktop_file, 0o755)
        except Exception:
            pass

        btn = DesktopShortcutItem(
            name=base_name,
            icon_name=icon,
            exec_cmd=exec_cmd,
            bridge=self.bridge,
            theme=self.theme,
            layer=self,
            file_path=desktop_file,
            parent=self,
        )
        col, row = self.get_grid_cell_for_point(drop_pos)
        free_col, free_row = self.find_free_grid_cell(col, row, exclude_btn=btn, exclude_sid=desktop_file.name)
        target_x = self.GRID_START_X + free_col * self.cell_width
        target_y = self.grid_start_y + free_row * self.cell_height
        btn.move(target_x, target_y)
        btn.show()
        btn.raise_()
        self.buttons.append(btn)
        self.snap_buttons_to_grid([btn])
        self.save_shortcut_positions()
        self.clear_selection()
        self.select_button(btn)

        from src.vitre_shell.core.config import config
        if config.get("notifications.allEvents", False) and self.bridge and hasattr(self.bridge, "show_notification"):
            self.bridge.show_notification({
                "app_name": "ArtanOS",
                "summary": _("Shortcut Created"),
                "body": base_name,
                "timeout_ms": 10000,
            })

    def remove_shortcut(self, btn: Optional[DesktopShortcutItem] = None):
        selected = self.selected_buttons()
        if btn is None and selected:
            btn = selected[0]

        # Safety check: if removing a special shortcut, toggle setting off instead of trashing path!
        if btn and getattr(btn, "is_special", False):
            from src.vitre_shell.core.config import config
            from src.vitre_shell.core.event_bus import bus
            if btn.special_id == "home":
                config.set("desktop.showHome", False)
                bus.emit("desktop_show_home_changed", False)
            elif btn.special_id == "trash":
                config.set("desktop.showTrash", False)
                bus.emit("desktop_show_trash_changed", False)
            return

        if not btn and not selected:
            return

        # Collect target buttons to remove and any physical file targets to delete
        buttons_to_remove = []
        target_names = set()
        if btn in selected and len(selected) > 1:
            for b in selected:
                if getattr(b, "is_special", False):
                    continue
                buttons_to_remove.append(b)
                if b.file_path:
                    target_names.add(b.file_path.name)
        elif btn and not getattr(btn, "is_special", False):
            buttons_to_remove.append(btn)
            if btn.file_path:
                target_names.add(btn.file_path.name)

        # Also find all other buttons with matching names (in case of duplicates)
        for b in list(self.buttons):
            if b.file_path and b.file_path.name in target_names and b not in buttons_to_remove:
                buttons_to_remove.append(b)

        # Locate physical files or symlinks across desktop directories
        targets = []
        seen_targets = set()
        for fname in target_names:
            for desk_folder in [self.desktop_dir, Path.home() / "Desktop", Path.home() / "Masaüstü"]:
                try:
                    cand = (desk_folder / fname)
                    if cand not in seen_targets and (cand.exists() or os.path.lexists(cand)):
                        seen_targets.add(cand)
                        targets.append(cand)
                except Exception:
                    pass

        # If physical files/symlinks exist, prompt confirmation and execute deletion
        if targets:
            try:
                from PySide6.QtWidgets import QDialog as _QDialog
                from src.vitre_ui.dialogs import DeleteConfirmDialog, ProtectedFolderDialog
                from src.vitre_files.core import FileOperations

                protected_items = [t for t in targets if FileOperations.is_protected_folder(t)]
                if len(protected_items) == len(targets):
                    dlg = ProtectedFolderDialog(protected_items, theme=self.theme, parent=self.window() or self)
                    dlg.exec()
                    return
                elif protected_items:
                    targets = [t for t in targets if not FileOperations.is_protected_folder(t)]
                    if not targets:
                        return

                dlg = DeleteConfirmDialog(targets, theme=self.theme, parent=self.window() or self, is_desktop=True)
                if dlg.exec() != _QDialog.Accepted:
                    return

                # Delete targets (synchronous for reliable fallback)
                ok = FileOperations.trash_or_delete_items(targets, is_async=False)
                if not ok:
                    # Fallback force unlink for stubborn files / broken links
                    for t in targets:
                        try:
                            if os.path.islink(t) or not t.is_dir():
                                t.unlink(missing_ok=True)
                            else:
                                shutil.rmtree(t, ignore_errors=True)
                        except Exception:
                            if sys.platform != "win32":
                                try:
                                    subprocess.run(["pkexec", "rm", "-rf", str(t)], check=False)
                                except Exception:
                                    pass

                if hasattr(self, "bridge") and self.bridge:
                    try:
                        self.bridge.play_sound("trash")
                    except Exception:
                        pass
            except Exception:
                # Direct force unlink if dialog or operation failed
                for t in targets:
                    try:
                        if os.path.islink(t) or not t.is_dir():
                            t.unlink(missing_ok=True)
                        else:
                            shutil.rmtree(t, ignore_errors=True)
                    except Exception:
                        if sys.platform != "win32":
                            try:
                                subprocess.run(["pkexec", "rm", "-rf", str(t)], check=False)
                            except Exception:
                                pass

        # Clean up widget instances from desktop
        for b in buttons_to_remove:
            if b in self.buttons:
                self.buttons.remove(b)
            b.hide()
            b.deleteLater()

        self.save_shortcut_positions()
        self.snap_buttons_to_grid()
        self.update()

    def update_theme(self):
        if hasattr(self, "rubber_band") and self.rubber_band:
            self.rubber_band.theme = self.theme
            self.rubber_band.update_style()
        for btn in self.buttons:
            btn.theme = self.theme
            btn.update_theme()

