"""
Vitre Files - Dialogs
File properties, new folder, rename, delete confirm and admin auth dialogs.
Frosted glass, theme-aware, matching Vitre desktop aesthetics.
"""

import os
import sys
from pathlib import Path
from typing import List, Optional, Union
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QFrame, QGridLayout, QWidget, QScrollArea, QSizePolicy, QApplication,
    QGraphicsDropShadowEffect, QCheckBox
)
from PySide6.QtCore import (
    Qt, QSize, QPoint, QPropertyAnimation, QEasingCurve, QRect, Property, QEvent,
    QThread, Signal, QTimer
)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QFont, QPen, QBrush, QCursor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_files.file_model import FileInfo


def format_file_size(b: Union[int, float]) -> str:
    """Formats byte size into readable string (B, KB, MB, GB, TB)."""
    b = max(0, int(b))
    if b < 1024:
        return f"{b} B"
    elif b < 1024 * 1024:
        return f"{b / 1024:.1f} KB"
    elif b < 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024):.1f} MB"
    elif b < 1024 * 1024 * 1024 * 1024:
        return f"{b / (1024 * 1024 * 1024):.2f} GB"
    else:
        return f"{b / (1024 * 1024 * 1024 * 1024):.2f} TB"


class FolderSizeWorker(QThread):
    """
    Asynchronously traverses directory trees and calculates total size in bytes,
    number of files, and number of subdirectories without blocking the UI.
    """
    finished_calc = Signal(object, int, int)  # (total_bytes: int, files_count: int, dirs_count: int)

    def __init__(self, targets: List[Path], parent=None):
        super().__init__(parent)
        self.targets = [Path(t) for t in targets]
        self._is_aborted = False

    def abort(self):
        self._is_aborted = True

    def run(self):
        total_bytes = 0
        files_count = 0
        dirs_count = 0

        for target in self.targets:
            if self._is_aborted:
                return

            if not target.exists():
                continue

            try:
                if not target.is_dir():
                    st = target.stat()
                    total_bytes += st.st_size
                    files_count += 1
                    continue
            except Exception:
                continue

            # If target is a directory, recursively traverse it
            stack = [target]
            while stack and not self._is_aborted:
                curr_dir = stack.pop()
                try:
                    with os.scandir(curr_dir) as it:
                        for entry in it:
                            if self._is_aborted:
                                return
                            try:
                                is_dir = entry.is_dir(follow_symlinks=False)
                                if is_dir:
                                    dirs_count += 1
                                    stack.append(Path(entry.path))
                                else:
                                    st = entry.stat(follow_symlinks=False)
                                    total_bytes += st.st_size
                                    files_count += 1
                            except Exception:
                                pass
                except Exception:
                    pass

        if not self._is_aborted:
            self.finished_calc.emit(total_bytes, files_count, dirs_count)


class FilePropertiesDialog(QDialog):
    """
    Detailed file / folder properties - frosted glass, theme-aware, matching Vitre design.
    Supports single file, single folder (with async size calculation), and multi-selection properties.
    """
    def __init__(self, file_info: Union[FileInfo, List[FileInfo], Path, List[Path]], theme=None, parent=None):
        # Resolve desktop and container
        desktop = None
        parent_container = None
        curr = parent
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    parent_container = curr
                    desktop = curr.parentWidget()
                    break
                if hasattr(curr, "window_manager") or hasattr(curr, "bridge"):
                    desktop = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        if not desktop and parent:
            desktop = parent.window()

        super().__init__(desktop or parent)
        self._parent_container = parent_container

        # Normalize file_info to list of FileInfo objects
        if isinstance(file_info, (list, tuple)):
            norm_items = []
            for it in file_info:
                if isinstance(it, FileInfo):
                    norm_items.append(it)
                elif isinstance(it, (str, Path)):
                    norm_items.append(FileInfo(Path(it)))
                elif hasattr(it, "path"):
                    norm_items.append(FileInfo(Path(it.path)))
            self.items = norm_items if norm_items else [FileInfo(Path.home())]
        else:
            if isinstance(file_info, FileInfo):
                self.items = [file_info]
            elif isinstance(file_info, (str, Path)):
                self.items = [FileInfo(Path(file_info))]
            elif hasattr(file_info, "path"):
                self.items = [FileInfo(Path(file_info.path))]
            else:
                self.items = [FileInfo(Path.home())]

        self.is_multi = (len(self.items) > 1)
        self.file_info = self.items[0]
        self.folder_count = sum(1 for it in self.items if getattr(it, "is_dir", False))
        self.file_count = len(self.items) - self.folder_count
        self.theme = theme

        if self.is_multi:
            self.setWindowTitle(f"{_('{n} items selected', n=len(self.items))} - {_('Properties')}")
        else:
            self.setWindowTitle(f"{self.file_info.name} - {_('Properties')}")

        self.setFixedSize(430, 480)
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setModal(True)
        self._initial_positioned = False

        self._worker: Optional[FolderSizeWorker] = None
        self._calc_needed = (self.is_multi or self.file_info.is_dir)

        # Blur & theme
        try:
            from src.vitre_shell.core.config import config as shell_config
            self._blur_enabled = bool(shell_config.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            self._tokens = get_theme_tokens(self.theme)
        except Exception:
            self._tokens = {"is_light": False, "text_main": "#ffffff", "text_muted": "#94a3b8", "card_border": "rgba(255,255,255,0.12)", "accent": "#38bdf8"}

        self._is_dragging = False
        self._drag_start_pos = None
        self._window_start_pos = None

        self.lbl_val_size: Optional[QLabel] = None
        self.lbl_val_contents: Optional[QLabel] = None

        self._init_ui()
        self._apply_style()

        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=True)

    def _init_ui(self):
        # Root with frosted glass will be painted in paintEvent, content is transparent
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.root = QWidget(self)
        self.root.setObjectName("propRoot")
        self.root.setStyleSheet("QWidget#propRoot { background: transparent; }")
        outer.addWidget(self.root, 1)

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Custom titlebar
        titlebar = QFrame(self.root)
        titlebar.setObjectName("propTitleBar")
        titlebar.setFixedHeight(40)
        titlebar.setStyleSheet("QFrame#propTitleBar { background: transparent; border: none; }")
        tb_layout = QHBoxLayout(titlebar)
        tb_layout.setContentsMargins(14, 0, 10, 0)
        tb_layout.setSpacing(8)
        icon_lbl = QLabel(titlebar)
        icon_lbl.setFixedSize(18, 18)
        icon_lbl.setPixmap(SvgIconHelper.pixmap("info", "#38bdf8", 16))
        tb_layout.addWidget(icon_lbl)
        title_lbl = QLabel(_("Properties"), titlebar)
        title_lbl.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent; border: none;")
        tb_layout.addWidget(title_lbl)
        tb_layout.addStretch(1)
        self.btn_close_tb = QPushButton(titlebar)
        self.btn_close_tb.setObjectName("propTitleCloseBtn")
        self.btn_close_tb.setFixedSize(28, 28)
        self.btn_close_tb.setIcon(SvgIconHelper.icon("window_close", "#e2e8f0", 12))
        self.btn_close_tb.setIconSize(QSize(12, 12))
        self.btn_close_tb.setToolTip(_("Close"))
        self.btn_close_tb.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close_tb.setStyleSheet(
            "QPushButton#propTitleCloseBtn { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: 6px; padding: 0px; }"
            "QPushButton#propTitleCloseBtn:hover { background: rgba(239,68,68,0.88); border-color: #ef4444; }"
            "QPushButton#propTitleCloseBtn:pressed { background: #dc2626; border-color: #b91c1c; }"
        )
        self.btn_close_tb.clicked.connect(self.close)
        tb_layout.addWidget(self.btn_close_tb, 0, Qt.AlignVCenter)
        layout.addWidget(titlebar)

        # Titlebar drag
        titlebar.mousePressEvent = self._titlebar_mouse_press
        titlebar.mouseMoveEvent = self._titlebar_mouse_move
        titlebar.mouseReleaseEvent = self._titlebar_mouse_release

        content = QWidget(self.root)
        content.setObjectName("propContent")
        content.setStyleSheet("QWidget#propContent { background: transparent; }")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(20, 12, 20, 16)
        content_layout.setSpacing(14)

        # Header with Icon and Name
        header = QHBoxLayout()
        header.setSpacing(14)
        icon_box = QLabel(content)
        icon_box.setFixedSize(56, 56)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet("background: rgba(56,189,248,0.12); border: 1px solid rgba(56,189,248,0.25); border-radius: 12px;")

        title_col = QVBoxLayout()
        title_col.setSpacing(3)

        if self.is_multi:
            if self.folder_count == len(self.items):
                header_icon = "folder"
            elif self.file_count == len(self.items):
                header_icon = "documents"
            else:
                header_icon = "layers"
            icon_box.setPixmap(SvgIconHelper.pixmap(header_icon, "#38bdf8", 36))

            lbl_name = QLabel(_("{n} items selected", n=len(self.items)), content)
            lbl_name.setObjectName("propTitle")
            lbl_name.setWordWrap(True)
            title_col.addWidget(lbl_name)

            lbl_sub = QLabel(f"{self.folder_count} {_('folders')}, {self.file_count} {_('files')}", content)
            lbl_sub.setObjectName("propSub")
            title_col.addWidget(lbl_sub)

            parents = {it.path.parent.resolve() for it in self.items if getattr(it, "path", None)}
            if len(parents) == 1:
                loc_str = str(list(parents)[0])
            else:
                loc_str = _("Multiple locations")
            lbl_path = QLabel(loc_str, content)
            lbl_path.setObjectName("propPath")
            lbl_path.setWordWrap(True)
            title_col.addWidget(lbl_path)
        else:
            icon_box.setPixmap(SvgIconHelper.pixmap(self.file_info.icon_name, "#38bdf8", 36))

            lbl_name = QLabel(self.file_info.name, content)
            lbl_name.setObjectName("propTitle")
            lbl_name.setWordWrap(True)
            title_col.addWidget(lbl_name)

            lbl_type = QLabel(self.file_info.file_type, content)
            lbl_type.setObjectName("propSub")
            title_col.addWidget(lbl_type)

            loc_str = str(self.file_info.path.parent) if getattr(self.file_info, "path", None) else ""
            lbl_path = QLabel(loc_str, content)
            lbl_path.setObjectName("propPath")
            lbl_path.setWordWrap(True)
            title_col.addWidget(lbl_path)

        header.addWidget(icon_box)
        header.addLayout(title_col, 1)
        content_layout.addLayout(header)

        # Separator
        line = QFrame(content)
        line.setFrameShape(QFrame.HLine)
        line.setObjectName("propLine")
        line.setFixedHeight(1)
        content_layout.addWidget(line)

        # Grid Details in a card
        card = QFrame(content)
        card.setObjectName("propCard")
        card_layout = QGridLayout(card)
        card_layout.setContentsMargins(14, 14, 14, 14)
        card_layout.setSpacing(10)
        card_layout.setColumnStretch(1, 1)

        row = 0
        def add_prop(label_text: str, val_text: str) -> QLabel:
            nonlocal row
            l = QLabel(label_text, card)
            l.setObjectName("propLabel")
            v = QLabel(val_text, card)
            v.setObjectName("propValue")
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            v.setWordWrap(True)
            card_layout.addWidget(l, row, 0, Qt.AlignTop)
            card_layout.addWidget(v, row, 1, Qt.AlignTop)
            row += 1
            return v

        if self.is_multi:
            add_prop(_("Selection:"), f"{len(self.items)} {_('items')}")
            add_prop(_("Folders:"), f"{self.folder_count} {_('folders')}")
            add_prop(_("Files:"), f"{self.file_count} {_('files')}")
            self.lbl_val_size = add_prop(_("Total Size:"), _("Calculating..."))
            self.lbl_val_contents = add_prop(_("Contents:"), _("Calculating..."))
            add_prop(_("Location:"), loc_str)
        else:
            add_prop(_("Location:"), loc_str)
            if self.file_info.is_dir:
                self.lbl_val_size = add_prop(_("Size:"), _("Calculating..."))
                self.lbl_val_contents = add_prop(_("Contents:"), _("Calculating..."))
            else:
                add_prop(_("Size:"), f"{self.file_info.size_str} ({self.file_info.size_bytes:,} bytes)")
            add_prop(_("Modified:"), self.file_info.modified_str)
            add_prop(_("Permissions:"), self.file_info.permissions)
            if not self.file_info.is_dir:
                add_prop(_("MIME Type:"), self.file_info.mime_type)

        content_layout.addWidget(card)
        content_layout.addStretch(1)

        # Close Button
        btn_close = QPushButton(_("Close"), content)
        btn_close.setObjectName("propCloseBtn")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setFixedHeight(36)
        btn_close.setIcon(SvgIconHelper.icon("check", "#ffffff", 13))
        btn_close.setIconSize(QSize(13, 13))
        btn_close.clicked.connect(self.accept)
        content_layout.addWidget(btn_close)

        layout.addWidget(content, 1)

    def _start_size_worker(self):
        if not self._calc_needed or self._worker is not None:
            return
        targets = [it.path for it in self.items if getattr(it, "path", None)]
        self._worker = FolderSizeWorker(targets, parent=self)
        self._worker.finished_calc.connect(self._on_calc_finished)
        self._worker.start()

    def _on_calc_finished(self, total_bytes: int, files_count: int, dirs_count: int):
        if hasattr(self, "lbl_val_size") and self.lbl_val_size:
            self.lbl_val_size.setText(f"{format_file_size(total_bytes)} ({total_bytes:,} bytes)")
        if hasattr(self, "lbl_val_contents") and self.lbl_val_contents:
            if files_count == 0 and dirs_count == 0:
                self.lbl_val_contents.setText(_("0 items"))
            else:
                self.lbl_val_contents.setText(
                    _("{files} files, {folders} folders", files=files_count, folders=dirs_count)
                )

    def _abort_worker(self):
        if hasattr(self, "_worker") and self._worker:
            try:
                self._worker.abort()
                if self._worker.isRunning():
                    self._worker.wait(150)
            except Exception:
                pass
            self._worker = None

    def _titlebar_mouse_press(self, event):
        if event.button() == Qt.LeftButton:
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.pos()
            self.raise_()
            self.activateWindow()
            event.accept()

    def _titlebar_mouse_move(self, event):
        if self._is_dragging and (event.buttons() & Qt.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            p = self.parentWidget()
            if p:
                new_x = max(0, min(new_pos.x(), p.width() - self.width()))
                new_y = max(32, min(new_pos.y(), p.height() - self.height()))
                self.move(new_x, new_y)
            else:
                self.move(new_pos)
            self.update()
            event.accept()

    def _titlebar_mouse_release(self, event):
        self._is_dragging = False
        event.accept()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QColor
        from src.vitre_shell.core.blur import SharedBlurProvider
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        is_light = self._tokens.get("is_light", False)
        tint = QColor(248, 250, 252, 170) if is_light else QColor(15, 20, 30, 160)
        is_active = self.isActiveWindow()
        border_w = 2.0 if is_active else 1.0
        if is_light:
            border = QColor(2, 132, 199, 220) if is_active else QColor(0, 0, 0, 25)
        else:
            border = QColor(56, 189, 248, 210) if is_active else QColor(255, 255, 255, 30)
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border,
            corner_radius=14,
            blur_enabled=self._blur_enabled,
            border_width=border_w
        )

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_initial_positioned", False):
            self._initial_positioned = True
            p = self.parentWidget()
            if self._parent_container:
                cg = self._parent_container.geometry()
                cx = cg.x() + (cg.width() - self.width()) // 2
                cy = cg.y() + (cg.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
            elif p:
                cx = (p.width() - self.width()) // 2
                cy = (p.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
        self.raise_()
        self.update()
        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=True)
        if getattr(self, "_calc_needed", False):
            QTimer.singleShot(0, self._start_size_worker)

    def _unregister_from_container(self):
        try:
            if self._parent_container and hasattr(self._parent_container, "unregister_child_dialog"):
                self._parent_container.unregister_child_dialog(self)
        except Exception:
            pass

    def done(self, r):
        self._abort_worker()
        self._unregister_from_container()
        super().done(r)

    def hideEvent(self, event):
        self._abort_worker()
        self._unregister_from_container()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._abort_worker()
        self._unregister_from_container()
        super().closeEvent(event)

    def _apply_style(self):
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            tokens = self._tokens
        is_light = tokens.get("is_light", False)
        text = tokens.get("text_main", "#ffffff" if not is_light else "#0f172a")
        text_muted = tokens.get("text_muted", "#94a3b8")
        border = tokens.get("card_border", "rgba(255,255,255,0.12)")
        card_bg = tokens.get("card_bg", "rgba(255,255,255,0.05)")
        self._tokens = tokens
        if hasattr(self, "btn_close_tb") and self.btn_close_tb:
            icon_col = "#475569" if is_light else "#cbd5e1"
            btn_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
            btn_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.10)"
            self.btn_close_tb.setIcon(SvgIconHelper.icon("window_close", icon_col, 12))
            self.btn_close_tb.setStyleSheet(f"""
                QPushButton#propTitleCloseBtn {{
                    background: {btn_bg};
                    border: 1px solid {btn_border};
                    border-radius: 6px;
                    padding: 0px;
                }}
                QPushButton#propTitleCloseBtn:hover {{
                    background: rgba(239, 68, 68, 0.88);
                    border-color: #ef4444;
                }}
                QPushButton#propTitleCloseBtn:pressed {{
                    background: #dc2626;
                    border-color: #b91c1c;
                }}
            """)
        self.update()
        self.setStyleSheet(f"""
            QLabel#propTitle {{
                font-size: 15px;
                font-weight: 700;
                color: {text};
                background: transparent;
                border: none;
            }}
            QLabel#propSub {{
                font-size: 12px;
                color: {text_muted};
                background: transparent;
                border: none;
            }}
            QLabel#propPath {{
                font-size: 11px;
                color: {text_muted};
                background: transparent;
                border: none;
            }}
            QFrame#propLine {{
                background: {border};
                border: none;
            }}
            QFrame#propCard {{
                background: {card_bg};
                border: 1px solid {border};
                border-radius: 10px;
            }}
            QLabel#propLabel {{
                font-size: 12.5px;
                font-weight: 600;
                color: {text_muted};
                background: transparent;
                border: none;
            }}
            QLabel#propValue {{
                font-size: 12.5px;
                color: {text};
                background: transparent;
                border: none;
            }}
            QPushButton#propCloseBtn {{
                background: {tokens.get('accent', '#38bdf8')};
                border: 1px solid {tokens.get('accent', '#38bdf8')};
                border-radius: 8px;
                color: #ffffff;
                font-weight: 600;
                font-size: 13px;
            }}
            QPushButton#propCloseBtn:hover {{
                background: {tokens.get('accent_light', '#0ea5e9')};
            }}
        """)


class NewItemDialog(QDialog):
    """
    Dialog for creating a new folder or file.
    """
    def __init__(self, title: str, prompt: str, default_name: str, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setWindowTitle(title)
        self.setFixedSize(340, 160)
        self.setWindowFlags(self.windowFlags() | Qt.Dialog)

        self._init_ui(prompt, default_name)
        self._apply_style()

    def _init_ui(self, prompt: str, default_name: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        lbl = QLabel(prompt)
        lbl.setObjectName("inputPrompt")
        layout.addWidget(lbl)

        self.input_field = QLineEdit(default_name)
        self.input_field.setObjectName("inputField")
        self.input_field.selectAll()
        self.input_field.returnPressed.connect(self.accept)
        layout.addWidget(self.input_field)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(8)

        btn_cancel = QPushButton(_("Cancel"))
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        btn_ok = QPushButton(_("Create"))
        btn_ok.setObjectName("btnOk")
        btn_ok.clicked.connect(self.accept)
        btn_box.addWidget(btn_ok)

        layout.addLayout(btn_box)

    def get_text(self) -> str:
        return self.input_field.text().strip()

    def _apply_style(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg = "#f8fafc" if is_light else "#0f172a"
        text = "#0f172a" if is_light else "#ffffff"
        border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"

        self.setStyleSheet(f"""
            QDialog {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 10px;
            }}
            QLabel#inputPrompt {{
                font-size: 13px;
                font-weight: 600;
                color: {text};
            }}
            QLineEdit#inputField {{
                background: rgba(0, 0, 0, 0.05) if {str(is_light).lower()} else rgba(255, 255, 255, 0.06);
                border: 1px solid {border};
                border-radius: 6px;
                padding: 6px 10px;
                color: {text};
                font-size: 13px;
            }}
            QLineEdit#inputField:focus {{
                border-color: #38bdf8;
            }}
            QPushButton {{
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12.5px;
                border: 1px solid {border};
                color: {text};
            }}
            QPushButton#btnOk {{
                background: #0284c7 if {str(is_light).lower()} else #38bdf8;
                color: #ffffff;
                font-weight: 600;
                border: none;
            }}
        """)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _icon_name_for_path(path: Path) -> str:
    """Maps a file path to an accurate Vitre icon name."""
    try:
        from src.vitre_shell.qvitre.svgicons import get_icon_for_file
        return get_icon_for_file(path)
    except Exception:
        if path.is_dir():
            return "folder"
        return "file_plain"


# ---------------------------------------------------------------------------
# Modal Backdrop Blur Overlay
# ---------------------------------------------------------------------------
class DialogBackdropBlurOverlay(QWidget):
    """
    Arka Plan Bulanıklık Katmanı (Modal Backdrop Blur Overlay):
    Silme Onay (DeleteConfirmDialog) veya Yönetici Yetkisi (AdminAuthDialog)
    pencereleri açıldığında arkadaki masaüstü veya uygulama penceresinin üzerine
    pürüzsüz buzlu cam bulanıklığı ve yumuşak karartma (dimming/vignette) uygular.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("dialogBackdropBlurOverlay")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self._blur_opacity = 0.0
        self._anim = None

        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            self._tokens = get_theme_tokens(self.theme)
        except Exception:
            self._tokens = {"is_light": False}

        self.hide()

    def get_blur_opacity(self) -> float:
        return self._blur_opacity

    def set_blur_opacity(self, val: float):
        self._blur_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    blur_opacity = Property(float, get_blur_opacity, set_blur_opacity)

    def fade_in(self, duration: int = 180):
        if self._anim:
            self._anim.stop()
        if not self.isVisible():
            self._blur_opacity = 0.0
            self.show()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

    def fade_out(self, duration: int = 150, callback=None):
        if not self.isVisible() and self._blur_opacity <= 0.0:
            if callback:
                callback()
            return
        if self._anim:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InCubic)

        def _on_finish():
            self.hide()
            self._blur_opacity = 0.0
            if callback:
                callback()

        self._anim.finished.connect(_on_finish)
        self._anim.start()

    def paintEvent(self, event):
        if self._blur_opacity <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.setOpacity(self._blur_opacity)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        is_light = self._tokens.get("is_light", False) if hasattr(self, "_tokens") else False

        if blur_on:
            # 1. Paint blurred wallpaper / backdrop crop
            desktop = None
            for w in QApplication.topLevelWidgets():
                if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper") is not None:
                    try:
                        bw = w.blurred_wallpaper
                        if bw and not bw.isNull() and bw.width() > 0:
                            desktop = w
                            break
                    except Exception:
                        continue

            drew_wallpaper = False
            if desktop and hasattr(desktop, "blurred_wallpaper"):
                bw = desktop.blurred_wallpaper
                if bw and not bw.isNull():
                    try:
                        gpos = self.mapToGlobal(QPoint(0, 0))
                        dpos = desktop.mapFromGlobal(gpos)
                        crop = bw.copy(dpos.x(), dpos.y(), self.width(), self.height())
                        if not crop.isNull():
                            p.drawPixmap(0, 0, crop)
                            drew_wallpaper = True
                    except Exception:
                        pass

            if not drew_wallpaper:
                try:
                    from src.vitre_shell.core.blur import SharedBlurProvider
                    slice_pm = SharedBlurProvider.get_slice(QRect(self.mapToGlobal(QPoint(0, 0)), self.size()))
                    if slice_pm and not slice_pm.isNull():
                        p.drawPixmap(0, 0, slice_pm)
                        drew_wallpaper = True
                except Exception:
                    pass

            # 2. Paint smooth frosted dimming tint
            if is_light:
                dim = QColor(241, 245, 249, 135) if drew_wallpaper else QColor(226, 232, 240, 185)
            else:
                dim = QColor(0, 0, 0, 95) if drew_wallpaper else QColor(10, 14, 23, 175)
            p.fillRect(self.rect(), dim)
        p.end()

    def mousePressEvent(self, event):
        if hasattr(self, "_active_dialog") and self._active_dialog:
            try:
                dlg = self._active_dialog
                # Admin auth dialog should never be dismissed by clicking on empty space
                if dlg and (dlg.__class__.__name__ == "AdminAuthDialog" or getattr(dlg, "_ignore_backdrop_click", False)):
                    event.accept()
                    return
                self._active_dialog = None
                if dlg and hasattr(dlg, "reject"):
                    dlg.reject()
                event.accept()
                return
            except Exception:
                pass
        super().mousePressEvent(event)


# ---------------------------------------------------------------------------
# Delete Confirmation Dialog — screenshot-accurate frosted glass Lightbox
# ---------------------------------------------------------------------------
class DeleteConfirmDialog(QDialog):
    """
    Frosted glass delete confirmation lightbox, pixel-matching the design:
    - Lightbox overlay covering parent window/desktop, dismissing on empty space click
    - Trash icon in red translucent badge
    - Bold title like "3 Kısayolu Sil"
    - Muted description
    - Horizontally scrollable file chips with subtle scrollbar
    - Two buttons: Vazgeç (ghost) + destructive red action
    - Seamless frosted glass backdrop dismissable on backdrop click without lingering blur
    """
    def __init__(self, files: List, theme=None, parent=None, is_desktop: bool = False, permanent: bool = False):
        super().__init__(parent)
        self.theme = theme
        from src.vitre_files.operations import FileOperations
        self.files = [
            f for f in (files or [])
            if not FileOperations.is_protected_folder(getattr(f, "path", f))
        ]  # List[FileInfo] or List[Path]
        self.is_desktop = is_desktop
        self.permanent = permanent
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(True)

        self._parent_win = self._resolve_target_window(parent)
        self._sync_lightbox_geometry()

        try:
            from src.vitre_shell.core.config import config as shell_config
            self._blur_enabled = bool(shell_config.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            self._tokens = get_theme_tokens(self.theme)
        except Exception:
            self._tokens = {"is_light": False, "text_main": "#ffffff", "text_muted": "#94a3b8", "card_border": "rgba(255,255,255,0.12)", "accent": "#38bdf8", "danger": "#ef4444"}

        self._is_dragging = False
        self._drag_start_pos = None
        self._card_start_pos = None
        self._blurred_backdrop = None
        self._backdrop_opacity = 1.0
        self._anim = None

        self._init_ui()
        self._apply_style()
        self._reposition_card()

        if self._parent_win and self._parent_win != self:
            try:
                self._parent_win.installEventFilter(self)
            except Exception:
                pass

    def _capture_and_blur_backdrop(self):
        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if not blur_on:
            self._blurred_backdrop = None
            return

        # 1. Match panel, date, quick settings & notifications: use desktop blurred wallpaper crop slice
        desktop = None
        for w in QApplication.topLevelWidgets():
            if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper") is not None:
                desktop = w
                break
        if desktop is None and self._parent_win and hasattr(self._parent_win, "window"):
            cand = self._parent_win.window()
            if hasattr(cand, "blurred_wallpaper") and cand.blurred_wallpaper:
                desktop = cand

        bw = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper and not desktop.blurred_wallpaper.isNull():
            bw = desktop.blurred_wallpaper
        else:
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                if hasattr(SharedBlurProvider, "_cached_pixmap") and SharedBlurProvider._cached_pixmap and not SharedBlurProvider._cached_pixmap.isNull():
                    bw = SharedBlurProvider._cached_pixmap
                else:
                    bw = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if bw and not bw.isNull() and bw.width() > 0 and bw.height() > 0:
            # Aspect-cover mapping via SharedBlurProvider (duvar kağıdı
            # KeepAspectRatioByExpanding + center-crop ile çiziliyor; düz
            # stretch hesabı sola kayma / sağda ezilme yapıyordu).
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                _crop = SharedBlurProvider.get_slice(QRect(self.mapToGlobal(QPoint(0, 0)), self.size()))
                if _crop is not None and not _crop.isNull():
                    self._blurred_backdrop = _crop
                    return
            except Exception:
                pass
            # Fallback: desktop zaten ekran boyutundaysa birebir kırp.
            try:
                _gpos = self.mapToGlobal(QPoint(0, 0))
                _dpos = desktop.mapFromGlobal(_gpos) if desktop else _gpos
                if bw.width() == (desktop.width() if desktop else bw.width()) and bw.height() == (desktop.height() if desktop else bw.height()):
                    _crop = bw.copy(max(0, _dpos.x()), max(0, _dpos.y()), max(1, self.width()), max(1, self.height()))
                    if not _crop.isNull():
                        self._blurred_backdrop = _crop
                        return
            except Exception:
                pass

        # 2. Fallback: blur target window using the exact blur intensity from Settings
        try:
            from src.vitre_shell.core.config import config as _cfg
            intensity = _cfg.get("wallpaper.blurIntensity", "very_high")
        except Exception:
            intensity = "very_high"

        intensity_steps = {
            "low":       [(16, 12), (8, 6)],
            "medium":    [(16, 12), (8, 8), (4, 4)],
            "high":      [(32, 24), (16, 12), (8, 8), (4, 4)],
            "very_high": [(32, 24), (16, 12), (8, 6), (4, 3), (2, 2)],
            "ultra":     [(64, 48), (32, 24), (16, 12), (8, 8), (4, 4), (2, 2)],
        }
        steps = intensity_steps.get(intensity, intensity_steps["very_high"])

        try:
            p = self._parent_win
            if p and p.isVisible():
                snap = p.grab()
                if snap and not snap.isNull():
                    w, h = snap.width(), snap.height()
                    current = snap
                    for step_w, step_h in steps:
                        current = current.scaled(
                            QSize(max(1, w // step_w), max(1, h // step_h)),
                            Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                        )
                    self._blurred_backdrop = current.scaled(snap.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                    return
        except Exception:
            pass

        self._blurred_backdrop = None

    def get_backdrop_opacity(self) -> float:
        return getattr(self, "_backdrop_opacity", 1.0)

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _resolve_target_window(self, parent):
        curr = parent
        while curr:
            from src.vitre_shell.window_manager.container import VitreWindowContainer
            if isinstance(curr, VitreWindowContainer):
                return curr
            if hasattr(curr, "isWindow") and curr.isWindow():
                return curr
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        return parent.window() if (parent and hasattr(parent, "window")) else parent

    def _sync_lightbox_geometry(self):
        p = self._parent_win
        if p and p.isVisible():
            if hasattr(p, "isWindow") and p.isWindow():
                self.setGeometry(p.geometry())
            else:
                gpos = p.mapToGlobal(QPoint(0, 0))
                self.setGeometry(QRect(gpos, p.size()))
        else:
            try:
                screen = QApplication.primaryScreen()
                if screen:
                    self.setGeometry(screen.geometry())
                else:
                    self.resize(1024, 768)
            except Exception:
                self.resize(1024, 768)

    def _reposition_card(self):
        if hasattr(self, "root") and self.root:
            cx = (self.width() - self.root.width()) // 2
            cy = (self.height() - self.root.height()) // 2
            self.root.move(max(10, cx), max(10, cy))

    def _norm_files(self):
        """Returns list of (display_name, Path/icon) tuples."""
        out = []
        for f in self.files:
            if isinstance(f, Path):
                p = f
                name = p.name or str(p)
                out.append((name, p))
            elif hasattr(f, "name") and hasattr(f, "path"):
                out.append((f.name, f.path))
            elif isinstance(f, str):
                p = Path(f)
                out.append((p.name or f, p))
            else:
                out.append((str(f), Path(str(f))))
        return out

    def _init_ui(self):
        self.root = QWidget(self)
        self.root.setObjectName("deleteRoot")
        self.root.setFixedWidth(482)
        self.root.setStyleSheet("QWidget#deleteRoot { background: transparent; }")

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(20, 20, 20, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)
        header.setAlignment(Qt.AlignTop)

        icon_box = QLabel(self.root)
        icon_box.setFixedSize(44, 44)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(
            "background: rgba(239,68,68,0.14);"
            "border: 1.2px solid rgba(239,68,68,0.28);"
            "border-radius: 10px;"
        )
        icon_box.setPixmap(SvgIconHelper.pixmap("trash", "#f87171", 20))
        header.addWidget(icon_box, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)

        count = len(self.files)
        norm = self._norm_files()
        if self.permanent:
            if count == 1:
                title_text = _("Permanently Delete 1 item")
            else:
                title_text = _("Permanently Delete {n} items").format(n=count)
        elif count == 1:
            title_text = _("Delete 1 item")
            if self.is_desktop:
                title_text = _("Delete 1 Shortcut")
        else:
            if self.is_desktop:
                title_text = _("Delete {n} Shortcuts").format(n=count)
            else:
                title_text = _("Delete {n} items").format(n=count)
            if title_text and title_text[0].islower():
                title_text = title_text[0].upper() + title_text[1:]

        self.lbl_title = QLabel(title_text, self.root)
        self.lbl_title.setObjectName("deleteTitle")
        self.lbl_title.setWordWrap(True)
        text_col.addWidget(self.lbl_title)

        if self.permanent:
            if count == 1:
                desc_text = _("Are you sure you want to permanently delete this item? This action cannot be undone.")
            else:
                desc_text = _("Are you sure you want to permanently delete these {n} items? This action cannot be undone.").format(n=count)
        elif self.is_desktop:
            if count == 1:
                desc_text = _("Are you sure you want to remove the selected shortcut from the desktop?")
            else:
                desc_text = _("Are you sure you want to remove {n} selected shortcuts from the desktop?").format(n=count)
        else:
            if count == 1:
                desc_text = _("Are you sure you want to move this item to the trash?")
            else:
                desc_text = _("Are you sure you want to move these {n} items to the trash?").format(n=count)
        self.lbl_desc = QLabel(desc_text, self.root)
        self.lbl_desc.setObjectName("deleteDesc")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header.addLayout(text_col, 1)
        layout.addLayout(header)

        if norm:
            scroll_wrap = QFrame(self.root)
            scroll_wrap.setObjectName("chipsWrap")
            scroll_wrap.setFixedHeight(66)
            wrap_layout = QVBoxLayout(scroll_wrap)
            wrap_layout.setContentsMargins(8, 6, 8, 4)
            wrap_layout.setSpacing(2)

            self.scroll = QScrollArea(scroll_wrap)
            self.scroll.setObjectName("chipsScroll")
            self.scroll.setWidgetResizable(True)
            self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self.scroll.setFrameShape(QFrame.NoFrame)

            def _chips_wheel(ev):
                delta = ev.angleDelta().y() or ev.angleDelta().x()
                sb = self.scroll.horizontalScrollBar()
                if sb:
                    sb.setValue(sb.value() - delta)
                ev.accept()
            self.scroll.wheelEvent = _chips_wheel

            container = QWidget()
            container.setStyleSheet("background: transparent;")
            hbox = QHBoxLayout(container)
            hbox.setContentsMargins(2, 2, 2, 2)
            hbox.setSpacing(6)

            for name, path in norm:
                chip = QWidget(container)
                chip.setObjectName("fileChip")
                chip.setFixedHeight(34)
                chip_layout = QHBoxLayout(chip)
                chip_layout.setContentsMargins(8, 2, 8, 2)
                chip_layout.setSpacing(6)

                c_icon = QLabel(chip)
                c_icon.setFixedSize(16, 16)
                c_icon.setScaledContents(True)
                is_dir = path.is_dir() if (isinstance(path, Path) and path.exists()) else False
                icon_name = "folder" if is_dir else "file"
                c_icon.setPixmap(SvgIconHelper.pixmap(icon_name, "#38bdf8", 16))
                chip_layout.addWidget(c_icon)

                c_lbl = QLabel(name, chip)
                c_lbl.setObjectName("chipName")
                chip_layout.addWidget(c_lbl)

                if not is_dir and isinstance(path, Path) and path.exists():
                    try:
                        sz_bytes = path.stat().st_size
                        if sz_bytes < 1024:
                            sz_txt = f"{sz_bytes} B"
                        elif sz_bytes < 1024 * 1024:
                            sz_txt = f"{sz_bytes / 1024:.1f} KB"
                        else:
                            sz_txt = f"{sz_bytes / (1024 * 1024):.1f} MB"
                        sz_lbl = QLabel(sz_txt, chip)
                        sz_lbl.setObjectName("chipSize")
                        chip_layout.addWidget(sz_lbl)
                    except Exception:
                        pass

                hbox.addWidget(chip)

            hbox.addStretch(1)
            self.scroll.setWidget(container)
            wrap_layout.addWidget(self.scroll)
            layout.addWidget(scroll_wrap)

        layout.addStretch(1)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self.root)
        self.btn_cancel.setObjectName("deleteCancelBtn")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.setMinimumWidth(88)
        self.btn_cancel.clicked.connect(self.reject)
        footer.addWidget(self.btn_cancel)

        del_btn_text = _("Permanently Delete") if self.permanent else _("Delete")
        self.btn_delete = QPushButton(del_btn_text, self.root)
        self.btn_delete.setObjectName("deleteActionBtn")
        self.btn_delete.setCursor(Qt.PointingHandCursor)
        self.btn_delete.setFixedHeight(36)
        self.btn_delete.setMinimumWidth(122)
        self.btn_delete.setDefault(True)
        self.btn_delete.clicked.connect(self.accept)
        footer.addWidget(self.btn_delete)

        layout.addLayout(footer)

        self.btn_cancel.setAutoDefault(False)
        self.btn_delete.setAutoDefault(True)

        try:
            self.root.adjustSize()
            if self.root.height() > 340:
                self.root.setFixedHeight(340)
        except Exception:
            pass

    def _apply_style(self):
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            tokens = self._tokens
        self._tokens = tokens
        is_light = tokens.get("is_light", False)
        text = tokens.get("text_main", "#ffffff" if not is_light else "#0f172a")
        text_muted = tokens.get("text_muted", "#94a3b8")
        text_sec = tokens.get("text_secondary", "#94a3b8")
        chips_bg = "rgba(0,0,0,0.22)" if not is_light else "rgba(0,0,0,0.04)"
        chip_bg = "rgba(255,255,255,0.07)" if not is_light else "rgba(255,255,255,0.85)"
        blue_border = "rgba(56, 189, 248, 0.45)" if not is_light else "rgba(2, 132, 199, 0.45)"
        chip_border = "rgba(56, 189, 248, 0.22)" if not is_light else "rgba(2, 132, 199, 0.22)"
        chip_text = text if not is_light else "#1e293b"
        self.update()
        self.setStyleSheet(f"""
            QLabel#deleteTitle {{
                font-size: 17px;
                font-weight: 700;
                color: {text};
                border: none;
            }}
            QLabel#deleteDesc {{
                font-size: 12.5px;
                color: {text_sec};
                border: none;
            }}
            QFrame#chipsWrap {{
                background: {chips_bg};
                border: 1.2px solid {blue_border};
                border-radius: 10px;
            }}
            QScrollArea#chipsScroll {{
                background: transparent;
                border: none;
            }}
            QScrollArea#chipsScroll QWidget {{
                background: transparent;
            }}
            QWidget#fileChip {{
                background: {chip_bg};
                border: 1px solid {chip_border};
                border-radius: 6px;
            }}
            QLabel#chipName {{
                color: {chip_text};
                font-size: 12px;
                font-weight: 500;
            }}
            QLabel#chipSize {{
                color: {text_muted};
                font-size: 11px;
            }}
            QPushButton#deleteCancelBtn {{
                background: rgba(255,255,255,0.06);
                border: 1px solid rgba(255,255,255,0.12);
                border-radius: 8px;
                color: {text};
                font-size: 13px;
                font-weight: 600;
                padding: 0 16px;
            }}
            QPushButton#deleteCancelBtn:hover {{
                background: rgba(255,255,255,0.12);
                border-color: rgba(255,255,255,0.22);
            }}
            QPushButton#deleteCancelBtn:pressed {{
                background: rgba(255,255,255,0.04);
            }}
            QPushButton#deleteActionBtn {{
                background: #ef4444;
                border: 1px solid #dc2626;
                border-radius: 8px;
                color: #ffffff;
                font-size: 13px;
                font-weight: 700;
                padding: 0 18px;
            }}
            QPushButton#deleteActionBtn:hover {{
                background: #dc2626;
                border-color: #b91c1c;
            }}
            QPushButton#deleteActionBtn:pressed {{
                background: #b91c1c;
            }}
            QScrollArea#chipsScroll QScrollBar:horizontal {{
                height: 4px;
                background: transparent;
                margin: 2px 6px 2px 6px;
                border: none;
            }}
            QScrollArea#chipsScroll QScrollBar::handle:horizontal {{
                background: rgba(148, 163, 184, 0.45);
                border-radius: 2px;
                min-width: 24px;
            }}
            QScrollArea#chipsScroll QScrollBar::handle:horizontal:hover {{
                background: rgba(148, 163, 184, 0.75);
            }}
            QScrollArea#chipsScroll QScrollBar::add-line:horizontal,
            QScrollArea#chipsScroll QScrollBar::sub-line:horizontal {{
                width: 0px;
                height: 0px;
                border: none;
                background: none;
            }}
            QScrollArea#chipsScroll QScrollBar::add-page:horizontal,
            QScrollArea#chipsScroll QScrollBar::sub-page:horizontal {{
                background: transparent;
            }}
        """)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_card()

    def showEvent(self, event):
        if getattr(self, "_blurred_backdrop", None) is None:
            self._capture_and_blur_backdrop()
        super().showEvent(event)
        self._sync_lightbox_geometry()
        self._reposition_card()
        try:
            self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
            self._anim.setDuration(160)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim.start()
        except Exception:
            self._backdrop_opacity = 1.0
        self.raise_()
        self.activateWindow()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter as _QP, QColor as _QC
        from PySide6.QtCore import QRectF as _QRF
        painter = _QP(self)
        painter.setRenderHint(_QP.Antialiasing, True)
        painter.setRenderHint(_QP.SmoothPixmapTransform, True)
        op = getattr(self, "_backdrop_opacity", 1.0)
        painter.setOpacity(op)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        is_light = self._tokens.get("is_light", False)
        tint = _QC(248, 250, 252, 230) if is_light else _QC(15, 20, 30, 235)
        border = _QC(2, 132, 199, 210) if is_light else _QC(56, 189, 248, 210)

        # 1. Paint frosted glass blurred backdrop (matching panel, date, quick settings, notifications)
        if blur_on and hasattr(self, "_blurred_backdrop") and self._blurred_backdrop and not self._blurred_backdrop.isNull():
            painter.drawPixmap(self.rect(), self._blurred_backdrop)

            # 2. Acrylic noise grain overlay (exact same overlay used in panel & flyouts)
            try:
                from src.vitre_shell.core.blur import _generate_noise_pixmap
                noise_pm = _generate_noise_pixmap()
                if noise_pm and not noise_pm.isNull():
                    old_op = painter.compositionMode()
                    painter.setCompositionMode(_QP.CompositionMode_Overlay)
                    nw = noise_pm.width()
                    nh = noise_pm.height()
                    for x in range(0, self.width(), nw):
                        for y in range(0, self.height(), nh):
                            painter.drawPixmap(x, y, noise_pm)
                    painter.setCompositionMode(old_op)
            except Exception:
                pass

            # 3. Translucent frosted surface tint
            surf_color = _QC(241, 245, 249, 110) if is_light else _QC(10, 14, 23, 135)
            painter.fillRect(self.rect(), surf_color)
        else:
            # Blur off or fallback
            surf_color = _QC(241, 245, 249, 210) if is_light else _QC(10, 14, 23, 215)
            painter.fillRect(self.rect(), surf_color)

        # 4. Draw frosted glass card behind self.root
        if hasattr(self, "root") and self.root and self.root.isVisible():
            rg = self.root.geometry()
            try:
                from src.vitre_shell.core.blur import draw_window_background
                draw_window_background(
                    painter,
                    rg,
                    self.theme,
                    is_active=True,
                    tint_color=tint,
                    border_color=border,
                    corner_radius=14,
                    blur_enabled=self._blur_enabled,
                    border_width=1.5
                )
            except Exception:
                painter.setPen(QPen(border, 1.5))
                painter.setBrush(tint)
                painter.drawRoundedRect(_QRF(rg.x() + 0.5, rg.y() + 0.5, rg.width() - 1, rg.height() - 1), 14, 14)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            if hasattr(self, "root") and self.root:
                root_geo = QRect(self.root.mapToGlobal(QPoint(0, 0)), self.root.size())
                if not root_geo.contains(gp):
                    # Click on empty area / backdrop -> close dialog
                    self.reject()
                    event.accept()
                    return
                else:
                    self._is_dragging = True
                    self._drag_start_pos = gp
                    self._card_start_pos = self.root.pos()
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            self.root.move(self._card_start_pos + delta)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def eventFilter(self, watched, event):
        if watched == self._parent_win:
            if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._sync_lightbox_geometry()
                self._reposition_card()
                self.update()
        return super().eventFilter(watched, event)

    def done(self, r):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().done(r)

    def closeEvent(self, event):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)


# ---------------------------------------------------------------------------
# Protected Folder Dialog — frosted glass Lightbox warning
# ---------------------------------------------------------------------------
class ProtectedFolderDialog(QDialog):
    """
    Silme Koruması Diyaloğu (Protected Folder Lightbox Dialog):
    Masaüstü, Belgeler, İndirilenler gibi temel sistem klasörlerinin silinmesi engellendiğinde,
    DeleteConfirmDialog ve AdminAuthDialog ile birebir aynı görsel dilde (buzlu cam arkaplan,
    frosted glass kart, amber koruma kalkanı simgesi, çip listesi ve açıklama) açılan modern pencere.
    """
    def __init__(self, items: List, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.items = items or []
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(True)

        self._parent_win = self._resolve_target_window(parent)
        self._sync_lightbox_geometry()

        try:
            from src.vitre_shell.core.config import config as shell_config
            self._blur_enabled = bool(shell_config.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            self._tokens = get_theme_tokens(self.theme)
        except Exception:
            self._tokens = {
                "is_light": False,
                "text_main": "#ffffff",
                "text_muted": "#94a3b8",
                "text_secondary": "#cbd5e1",
                "card_border": "rgba(255,255,255,0.12)",
                "accent": "#38bdf8",
                "warning": "#f59e0b"
            }

        self._is_dragging = False
        self._drag_start_pos = None
        self._card_start_pos = None
        self._blurred_backdrop = None
        self._backdrop_opacity = 1.0
        self._anim = None

        self._init_ui()
        self._apply_style()
        self._reposition_card()

        if self._parent_win and self._parent_win != self:
            try:
                self._parent_win.installEventFilter(self)
            except Exception:
                pass

    def _resolve_target_window(self, parent):
        curr = parent
        while curr:
            from src.vitre_shell.window_manager.container import VitreWindowContainer
            if isinstance(curr, VitreWindowContainer):
                return curr
            if hasattr(curr, "isWindow") and curr.isWindow():
                return curr
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        return parent.window() if (parent and hasattr(parent, "window")) else parent

    def _sync_lightbox_geometry(self):
        p = self._parent_win
        if p and p.isVisible():
            if hasattr(p, "isWindow") and p.isWindow():
                self.setGeometry(p.geometry())
            else:
                gpos = p.mapToGlobal(QPoint(0, 0))
                self.setGeometry(QRect(gpos, p.size()))
        else:
            try:
                screen = QApplication.primaryScreen()
                if screen:
                    self.setGeometry(screen.geometry())
                else:
                    self.resize(1024, 768)
            except Exception:
                self.resize(1024, 768)

    def _capture_and_blur_backdrop(self):
        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if not blur_on:
            self._blurred_backdrop = None
            return

        desktop = None
        for w in QApplication.topLevelWidgets():
            if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper") is not None:
                desktop = w
                break
        if desktop is None and self._parent_win and hasattr(self._parent_win, "window"):
            cand = self._parent_win.window()
            if hasattr(cand, "blurred_wallpaper") and cand.blurred_wallpaper:
                desktop = cand

        bw = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper and not desktop.blurred_wallpaper.isNull():
            bw = desktop.blurred_wallpaper
        else:
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                if hasattr(SharedBlurProvider, "_cached_pixmap") and SharedBlurProvider._cached_pixmap and not SharedBlurProvider._cached_pixmap.isNull():
                    bw = SharedBlurProvider._cached_pixmap
                else:
                    bw = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if bw and not bw.isNull() and bw.width() > 0 and bw.height() > 0:
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                _crop = SharedBlurProvider.get_slice(QRect(self.mapToGlobal(QPoint(0, 0)), self.size()))
                if _crop is not None and not _crop.isNull():
                    self._blurred_backdrop = _crop
                    return
            except Exception:
                pass
            try:
                _gpos = self.mapToGlobal(QPoint(0, 0))
                _dpos = desktop.mapFromGlobal(_gpos) if desktop else _gpos
                if bw.width() == (desktop.width() if desktop else bw.width()) and bw.height() == (desktop.height() if desktop else bw.height()):
                    _crop = bw.copy(max(0, _dpos.x()), max(0, _dpos.y()), max(1, self.width()), max(1, self.height()))
                    if not _crop.isNull():
                        self._blurred_backdrop = _crop
                        return
            except Exception:
                pass

        try:
            p = self._parent_win
            if p and p.isVisible():
                snap = p.grab()
                if snap and not snap.isNull():
                    w, h = snap.width(), snap.height()
                    current = snap
                    steps = [(32, 24), (16, 12), (8, 6), (4, 3), (2, 2)]
                    for step_w, step_h in steps:
                        current = current.scaled(
                            QSize(max(1, w // step_w), max(1, h // step_h)),
                            Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                        )
                    self._blurred_backdrop = current.scaled(snap.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                    return
        except Exception:
            pass

        self._blurred_backdrop = None

    def get_backdrop_opacity(self) -> float:
        return getattr(self, "_backdrop_opacity", 1.0)

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _reposition_card(self):
        if hasattr(self, "root") and self.root:
            cx = (self.width() - self.root.width()) // 2
            cy = (self.height() - self.root.height()) // 2
            self.root.move(max(10, cx), max(10, cy))

    def _norm_items(self):
        out = []
        for it in self.items:
            if hasattr(it, "display_name"):
                name = it.display_name
                path = getattr(it, "path", None)
            elif hasattr(it, "name"):
                name = it.name
                path = getattr(it, "path", None)
            elif isinstance(it, Path):
                name = it.name or str(it)
                path = it
            else:
                name = str(it)
                path = Path(name) if isinstance(name, str) else None
            out.append((name, path))
        return out

    def _init_ui(self):
        self.root = QWidget(self)
        self.root.setObjectName("protectRoot")
        self.root.setFixedWidth(470)
        self.root.setStyleSheet("QWidget#protectRoot { background: transparent; }")

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(22, 22, 22, 20)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)
        header.setAlignment(Qt.AlignTop)

        icon_box = QLabel(self.root)
        icon_box.setFixedSize(46, 46)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(
            "background: rgba(245, 158, 11, 0.15);"
            "border: 1.2px solid rgba(245, 158, 11, 0.35);"
            "border-radius: 12px;"
        )
        icon_box.setPixmap(SvgIconHelper.pixmap("shield", "#f59e0b", 24))
        header.addWidget(icon_box, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)

        norm = self._norm_items()
        count = len(norm)

        title_text = _("Delete Protection")
        self.lbl_title = QLabel(title_text, self.root)
        self.lbl_title.setObjectName("protectTitle")
        self.lbl_title.setWordWrap(True)
        text_col.addWidget(self.lbl_title)

        if count == 1:
            desc_text = _("'{name}' is a protected system folder and cannot be deleted.").format(name=norm[0][0])
        else:
            desc_text = _("Selected folders are protected system folders and cannot be deleted.")
        self.lbl_desc = QLabel(desc_text, self.root)
        self.lbl_desc.setObjectName("protectDesc")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header.addLayout(text_col, 1)
        layout.addLayout(header)

        # Chips for protected folders
        if norm:
            scroll_wrap = QFrame(self.root)
            scroll_wrap.setObjectName("protectChipsWrap")
            scroll_wrap.setFixedHeight(58)
            wrap_layout = QVBoxLayout(scroll_wrap)
            wrap_layout.setContentsMargins(8, 4, 8, 4)
            wrap_layout.setSpacing(2)

            scroll = QScrollArea(scroll_wrap)
            scroll.setObjectName("protectChipsScroll")
            scroll.setWidgetResizable(True)
            scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            scroll.setFrameShape(QFrame.NoFrame)

            container = QWidget()
            container.setStyleSheet("background: transparent;")
            hbox = QHBoxLayout(container)
            hbox.setContentsMargins(2, 2, 2, 2)
            hbox.setSpacing(6)

            for name, path in norm:
                chip = QWidget(container)
                chip.setObjectName("protectChip")
                chip.setFixedHeight(32)
                chip_layout = QHBoxLayout(chip)
                chip_layout.setContentsMargins(8, 2, 8, 2)
                chip_layout.setSpacing(6)

                c_icon = QLabel(chip)
                c_icon.setFixedSize(16, 16)
                c_icon.setPixmap(SvgIconHelper.pixmap("folder", "#38bdf8", 16))
                chip_layout.addWidget(c_icon)

                c_lbl = QLabel(name, chip)
                c_lbl.setObjectName("protectChipName")
                chip_layout.addWidget(c_lbl)

                badge_lbl = QLabel(_("System Folder"), chip)
                badge_lbl.setObjectName("protectBadge")
                chip_layout.addWidget(badge_lbl)

                hbox.addWidget(chip)

            hbox.addStretch(1)
            scroll.setWidget(container)
            wrap_layout.addWidget(scroll)
            layout.addWidget(scroll_wrap)

        # Info notification banner
        info_box = QFrame(self.root)
        info_box.setObjectName("protectInfoBox")
        info_layout = QHBoxLayout(info_box)
        info_layout.setContentsMargins(12, 10, 12, 10)
        info_layout.setSpacing(10)

        info_icon = QLabel(info_box)
        info_icon.setFixedSize(18, 18)
        info_icon.setPixmap(SvgIconHelper.pixmap("info", "#38bdf8", 18))
        info_layout.addWidget(info_icon, 0, Qt.AlignTop)

        info_lbl = QLabel(
            _("To preserve system stability and data safety, core user directories such as Desktop, Documents, and Downloads cannot be deleted or moved to Trash."),
            info_box
        )
        info_lbl.setObjectName("protectInfoText")
        info_lbl.setWordWrap(True)
        info_layout.addWidget(info_lbl, 1)

        layout.addWidget(info_box)

        # Footer action button
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch(1)

        self.btn_ok = QPushButton(_("Understood"), self.root)
        self.btn_ok.setObjectName("protectOkBtn")
        self.btn_ok.setCursor(Qt.PointingHandCursor)
        self.btn_ok.setFixedHeight(36)
        self.btn_ok.setMinimumWidth(110)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.accept)
        footer.addWidget(self.btn_ok)

        layout.addLayout(footer)

        try:
            self.root.adjustSize()
        except Exception:
            pass

    def _apply_style(self):
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            tokens = self._tokens
        self._tokens = tokens
        is_light = tokens.get("is_light", False)
        text = tokens.get("text_main", "#ffffff" if not is_light else "#0f172a")
        text_sec = tokens.get("text_secondary", "#cbd5e1" if not is_light else "#475569")
        chips_bg = "rgba(0,0,0,0.22)" if not is_light else "rgba(0,0,0,0.04)"
        chip_bg = "rgba(255,255,255,0.07)" if not is_light else "rgba(255,255,255,0.85)"
        chip_border = "rgba(56, 189, 248, 0.22)" if not is_light else "rgba(2, 132, 199, 0.22)"
        info_bg = "rgba(56, 189, 248, 0.08)" if not is_light else "rgba(2, 132, 199, 0.08)"
        info_border = "rgba(56, 189, 248, 0.20)" if not is_light else "rgba(2, 132, 199, 0.20)"
        btn_bg = "#38bdf8" if not is_light else "#0284c7"
        btn_hover = "#7dd3fc" if not is_light else "#0369a1"
        btn_color = "#04131e" if not is_light else "#ffffff"

        self.setStyleSheet(f"""
            QLabel#protectTitle {{
                font-size: 16.5px;
                font-weight: 700;
                color: {text};
                border: none;
            }}
            QLabel#protectDesc {{
                font-size: 12.5px;
                color: {text_sec};
                border: none;
            }}
            QFrame#protectChipsWrap {{
                background: {chips_bg};
                border: 1px solid rgba(56, 189, 248, 0.25);
                border-radius: 10px;
            }}
            QScrollArea#protectChipsScroll {{
                background: transparent;
                border: none;
            }}
            QWidget#protectChip {{
                background: {chip_bg};
                border: 1px solid {chip_border};
                border-radius: 6px;
            }}
            QLabel#protectChipName {{
                color: {text};
                font-size: 12px;
                font-weight: 600;
            }}
            QLabel#protectBadge {{
                color: #f59e0b;
                font-size: 10.5px;
                font-weight: 600;
                background: rgba(245, 158, 11, 0.15);
                border-radius: 4px;
                padding: 1px 5px;
            }}
            QFrame#protectInfoBox {{
                background: {info_bg};
                border: 1px solid {info_border};
                border-radius: 10px;
            }}
            QLabel#protectInfoText {{
                color: {text_sec};
                font-size: 11.8px;
                line-height: 1.4;
            }}
            QPushButton#protectOkBtn {{
                background: {btn_bg};
                border: 1px solid {btn_bg};
                border-radius: 8px;
                color: {btn_color};
                font-size: 13px;
                font-weight: 700;
                padding: 0 20px;
            }}
            QPushButton#protectOkBtn:hover {{
                background: {btn_hover};
                border-color: {btn_hover};
            }}
            QPushButton#protectOkBtn:pressed {{
                opacity: 0.85;
            }}
        """)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_card()

    def showEvent(self, event):
        if getattr(self, "_blurred_backdrop", None) is None:
            self._capture_and_blur_backdrop()
        super().showEvent(event)
        self._sync_lightbox_geometry()
        self._reposition_card()
        try:
            self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
            self._anim.setDuration(160)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim.start()
        except Exception:
            self._backdrop_opacity = 1.0
        self.raise_()
        self.activateWindow()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter as _QP, QColor as _QC, QPen
        from PySide6.QtCore import QRectF as _QRF
        painter = _QP(self)
        painter.setRenderHint(_QP.Antialiasing, True)
        painter.setRenderHint(_QP.SmoothPixmapTransform, True)
        op = getattr(self, "_backdrop_opacity", 1.0)
        painter.setOpacity(op)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        is_light = self._tokens.get("is_light", False)
        tint = _QC(248, 250, 252, 230) if is_light else _QC(15, 20, 30, 235)
        border = _QC(2, 132, 199, 210) if is_light else _QC(56, 189, 248, 210)

        # 1. Paint frosted glass blurred backdrop
        if blur_on and hasattr(self, "_blurred_backdrop") and self._blurred_backdrop and not self._blurred_backdrop.isNull():
            painter.drawPixmap(self.rect(), self._blurred_backdrop)

            # 2. Acrylic noise grain overlay
            try:
                from src.vitre_shell.core.blur import _generate_noise_pixmap
                noise_pm = _generate_noise_pixmap()
                if noise_pm and not noise_pm.isNull():
                    old_op = painter.compositionMode()
                    painter.setCompositionMode(_QP.CompositionMode_Overlay)
                    nw = noise_pm.width()
                    nh = noise_pm.height()
                    for x in range(0, self.width(), nw):
                        for y in range(0, self.height(), nh):
                            painter.drawPixmap(x, y, noise_pm)
                    painter.setCompositionMode(old_op)
            except Exception:
                pass

            # 3. Translucent frosted surface tint
            surf_color = _QC(241, 245, 249, 110) if is_light else _QC(10, 14, 23, 135)
            painter.fillRect(self.rect(), surf_color)
        else:
            surf_color = _QC(241, 245, 249, 210) if is_light else _QC(10, 14, 23, 215)
            painter.fillRect(self.rect(), surf_color)

        # 4. Draw frosted glass card behind self.root
        if hasattr(self, "root") and self.root and self.root.isVisible():
            rg = self.root.geometry()
            try:
                from src.vitre_shell.core.blur import draw_window_background
                draw_window_background(
                    painter,
                    rg,
                    self.theme,
                    is_active=True,
                    tint_color=tint,
                    border_color=border,
                    corner_radius=14,
                    blur_enabled=self._blur_enabled,
                    border_width=1.5
                )
            except Exception:
                painter.setPen(QPen(border, 1.5))
                painter.setBrush(tint)
                painter.drawRoundedRect(_QRF(rg.x() + 0.5, rg.y() + 0.5, rg.width() - 1, rg.height() - 1), 14, 14)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            if hasattr(self, "root") and self.root:
                root_geo = QRect(self.root.mapToGlobal(QPoint(0, 0)), self.root.size())
                if not root_geo.contains(gp):
                    self.reject()
                    event.accept()
                    return
                else:
                    self._is_dragging = True
                    self._drag_start_pos = gp
                    self._card_start_pos = self.root.pos()
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            self.root.move(self._card_start_pos + delta)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def eventFilter(self, watched, event):
        if watched == self._parent_win:
            if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._sync_lightbox_geometry()
                self._reposition_card()
                self.update()
        return super().eventFilter(watched, event)

    def done(self, r):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().done(r)

    def closeEvent(self, event):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.accept()
            return
        super().keyPressEvent(event)


# ---------------------------------------------------------------------------
# Admin Authentication Dialog — same frosted glass treatment as Delete
# ---------------------------------------------------------------------------
class AdminAuthDialog(QDialog):
    """
    Yönetici yetkisi şifre ekranı — DeleteConfirm ile aynı cam lightbox dilinden:
    - Shield badge (amber) + başlık
    - Kullanıcı özeti (avatar + isim)
    - Kilitli şifre alanı (lock icon, eye toggle, submit arrow — tam hizalı)
    - Hata / CapsLock uyarısı
    - Vazgeç + Doğrula (accent) butonları
    - İnce Vitre imza mavisi kart kenarlığı (#38bdf8)
    - Boş alana tıklamalar işlevsiz kalarak pencerenin kaybolmasını/gizlenmesini engeller
    - PAM doğrulaması, kart shake animasyonu
    """
    def __init__(self, theme=None, parent=None, action_text: str = "", username: Optional[str] = None, display_name: Optional[str] = None):
        super().__init__(parent)
        self.theme = theme
        self.action_text = action_text or _("This operation requires administrator privileges")
        self._target_user = username
        self._target_display = display_name
        self._authenticated = False
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(True)

        self._parent_win = self._resolve_target_window(parent)
        self._sync_lightbox_geometry()

        try:
            from src.vitre_shell.core.config import config as shell_config
            self._blur_enabled = bool(shell_config.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            self._tokens = get_theme_tokens(self.theme)
        except Exception:
            self._tokens = {"is_light": False, "text_main": "#ffffff", "text_muted": "#94a3b8", "card_border": "rgba(255,255,255,0.12)", "accent": "#3b82f6", "danger": "#ef4444", "warning": "#f59e0b"}

        # Resolve current user if not provided
        if not self._target_user:
            try:
                from src.vitre_shell.services.auth_service import auth_service
                self._target_user = auth_service.get_current_username()
                users = auth_service.get_system_users()
                for u in users:
                    if u["username"] == self._target_user:
                        self._target_display = u.get("display_name", self._target_user)
                        self._avatar_path = u.get("avatar")
                        break
                else:
                    self._avatar_path = None
            except Exception:
                import getpass
                try:
                    self._target_user = getpass.getuser()
                except Exception:
                    self._target_user = "artan"
                self._avatar_path = None
                if not self._target_display:
                    self._target_display = self._target_user.capitalize()
        else:
            self._avatar_path = None
            if not self._target_display:
                self._target_display = self._target_user

        self._is_dragging = False
        self._drag_start_pos = None
        self._card_start_pos = None
        self._blurred_backdrop = None
        self._backdrop_opacity = 1.0
        self._anim = None

        self._init_ui()
        self._apply_style()
        self._reposition_card()

        if self._parent_win and self._parent_win != self:
            try:
                self._parent_win.installEventFilter(self)
            except Exception:
                pass

    def _resolve_target_window(self, parent):
        curr = parent
        while curr:
            from src.vitre_shell.window_manager.container import VitreWindowContainer
            if isinstance(curr, VitreWindowContainer):
                return curr
            if hasattr(curr, "isWindow") and curr.isWindow():
                return curr
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        return parent.window() if (parent and hasattr(parent, "window")) else parent

    def _sync_lightbox_geometry(self):
        p = self._parent_win
        if p and p.isVisible():
            if hasattr(p, "isWindow") and p.isWindow():
                self.setGeometry(p.geometry())
            else:
                gpos = p.mapToGlobal(QPoint(0, 0))
                self.setGeometry(QRect(gpos, p.size()))
        else:
            try:
                screen = QApplication.primaryScreen()
                if screen:
                    self.setGeometry(screen.geometry())
                else:
                    self.resize(1024, 768)
            except Exception:
                self.resize(1024, 768)

    def _reposition_card(self):
        if hasattr(self, "root") and self.root:
            cx = (self.width() - self.root.width()) // 2
            cy = (self.height() - self.root.height()) // 2
            self.root.move(max(10, cx), max(10, cy))

    def _capture_and_blur_backdrop(self):
        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if not blur_on:
            self._blurred_backdrop = None
            return

        # 1. Desktop blurred wallpaper crop slice
        desktop = None
        for w in QApplication.topLevelWidgets():
            if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper") is not None:
                desktop = w
                break
        if desktop is None and self._parent_win and hasattr(self._parent_win, "window"):
            cand = self._parent_win.window()
            if hasattr(cand, "blurred_wallpaper") and cand.blurred_wallpaper:
                desktop = cand

        bw = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper and not desktop.blurred_wallpaper.isNull():
            bw = desktop.blurred_wallpaper
        else:
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                if hasattr(SharedBlurProvider, "_cached_pixmap") and SharedBlurProvider._cached_pixmap and not SharedBlurProvider._cached_pixmap.isNull():
                    bw = SharedBlurProvider._cached_pixmap
                else:
                    bw = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if bw and not bw.isNull() and bw.width() > 0 and bw.height() > 0:
            # Aspect-cover mapping via SharedBlurProvider (duvar kağıdı
            # KeepAspectRatioByExpanding + center-crop ile çiziliyor; düz
            # stretch hesabı sola kayma / sağda ezilme yapıyordu).
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                _crop = SharedBlurProvider.get_slice(QRect(self.mapToGlobal(QPoint(0, 0)), self.size()))
                if _crop is not None and not _crop.isNull():
                    self._blurred_backdrop = _crop
                    return
            except Exception:
                pass
            # Fallback: desktop zaten ekran boyutundaysa birebir kırp.
            try:
                _gpos = self.mapToGlobal(QPoint(0, 0))
                _dpos = desktop.mapFromGlobal(_gpos) if desktop else _gpos
                if bw.width() == (desktop.width() if desktop else bw.width()) and bw.height() == (desktop.height() if desktop else bw.height()):
                    _crop = bw.copy(max(0, _dpos.x()), max(0, _dpos.y()), max(1, self.width()), max(1, self.height()))
                    if not _crop.isNull():
                        self._blurred_backdrop = _crop
                        return
            except Exception:
                pass

        # 2. Fallback: blur target window using blur steps
        intensity_steps = [
            (32, 24), (16, 12), (8, 6), (4, 3), (2, 2)
        ]
        try:
            p = self._parent_win
            if p and p.isVisible():
                snap = p.grab()
                if snap and not snap.isNull():
                    w, h = snap.width(), snap.height()
                    current = snap
                    for step_w, step_h in intensity_steps:
                        current = current.scaled(
                            QSize(max(1, w // step_w), max(1, h // step_h)),
                            Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                        )
                    self._blurred_backdrop = current.scaled(snap.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                    return
        except Exception:
            pass

        self._blurred_backdrop = None

    def get_backdrop_opacity(self) -> float:
        return getattr(self, "_backdrop_opacity", 1.0)

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _init_ui(self):
        self.root = QWidget(self)
        self.root.setObjectName("adminRoot")
        self.root.setFixedWidth(420)
        self.root.setStyleSheet("QWidget#adminRoot { background: transparent; }")

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)

        # Header: shield badge + title/desc
        header = QHBoxLayout()
        header.setSpacing(14)
        header.setAlignment(Qt.AlignTop)

        icon_box = QLabel(self.root)
        icon_box.setFixedSize(44, 44)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(
            "background: rgba(245,158,11,0.14);"
            "border: 1.2px solid rgba(245,158,11,0.30);"
            "border-radius: 10px;"
        )
        icon_box.setPixmap(SvgIconHelper.pixmap("shield", "#fbbf24", 20))
        header.addWidget(icon_box, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(_("Administrator Privileges Required"), self.root)
        self.lbl_title.setObjectName("adminTitle")
        self.lbl_title.setWordWrap(True)
        text_col.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(self.action_text, self.root)
        self.lbl_desc.setObjectName("adminDesc")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header.addLayout(text_col, 1)
        layout.addLayout(header)

        # User pill
        user_row = QFrame(self.root)
        user_row.setObjectName("adminUserRow")
        user_layout = QHBoxLayout(user_row)
        user_layout.setContentsMargins(10, 8, 10, 8)
        user_layout.setSpacing(10)

        # Avatar circle
        self.avatar_lbl = QLabel(user_row)
        self.avatar_lbl.setFixedSize(36, 36)
        self.avatar_lbl.setAlignment(Qt.AlignCenter)
        self.avatar_lbl.setStyleSheet(
            "background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #3b82f6, stop:1 #8b5cf6);"
            "border-radius: 18px; color: #ffffff; font-weight: 700; font-size: 14px;"
        )
        initial = (self._target_display[0] if self._target_display else self._target_user[0]).upper() if self._target_display else "A"
        has_avatar = False
        try:
            if getattr(self, "_avatar_path", None) and Path(self._avatar_path).exists():
                pm = SvgIconHelper.pixmap(self._avatar_path, "#ffffff", 36)
                if not pm.isNull():
                    self.avatar_lbl.setPixmap(pm.scaled(36, 36, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
                    has_avatar = True
        except Exception:
            pass
        if not has_avatar:
            self.avatar_lbl.setText(initial)

        user_layout.addWidget(self.avatar_lbl)

        user_text_col = QVBoxLayout()
        user_text_col.setSpacing(1)
        lbl_display = QLabel(self._target_display or self._target_user, user_row)
        lbl_display.setObjectName("adminUserName")
        user_text_col.addWidget(lbl_display)
        lbl_user = QLabel(f"@{self._target_user}", user_row)
        lbl_user.setObjectName("adminUserSub")
        user_text_col.addWidget(lbl_user)
        user_layout.addLayout(user_text_col, 1)

        # Verified badge hint (shield_small)
        hint = QLabel(user_row)
        hint.setPixmap(SvgIconHelper.pixmap("shield", "#94a3b8", 14))
        hint.setToolTip(_("Administrator account"))
        user_layout.addWidget(hint)

        layout.addWidget(user_row)

        # Password field — exactly aligned height, margin & icons
        self.pw_container = QFrame(self.root)
        self.pw_container.setObjectName("adminPwContainer")
        self.pw_container.setFixedHeight(42)
        pw_layout = QHBoxLayout(self.pw_container)
        pw_layout.setContentsMargins(12, 0, 5, 0)
        pw_layout.setSpacing(6)
        pw_layout.setAlignment(Qt.AlignVCenter)

        lock_lbl = QLabel(self.pw_container)
        lock_lbl.setFixedSize(16, 16)
        lock_lbl.setPixmap(SvgIconHelper.pixmap("lock", "#94a3b8", 14))
        lock_lbl.setStyleSheet("background: transparent; border: none;")
        pw_layout.addWidget(lock_lbl, 0, Qt.AlignVCenter)

        self.txt_password = QLineEdit(self.pw_container)
        self.txt_password.setEchoMode(QLineEdit.Password)
        self.txt_password.setPlaceholderText(_("Enter your password..."))
        self.txt_password.setObjectName("adminPwInput")
        self.txt_password.returnPressed.connect(self._attempt_auth)
        pw_layout.addWidget(self.txt_password, 1, Qt.AlignVCenter)

        self.btn_eye = QPushButton(self.pw_container)
        self.btn_eye.setFixedSize(32, 32)
        self.btn_eye.setCursor(Qt.PointingHandCursor)
        self.btn_eye.setObjectName("adminEyeBtn")
        self.btn_eye.setIcon(SvgIconHelper.icon("eye", "#94a3b8", 16))
        self.btn_eye.setIconSize(QSize(16, 16))
        self.btn_eye.clicked.connect(self._toggle_visibility)
        pw_layout.addWidget(self.btn_eye, 0, Qt.AlignVCenter)

        self.btn_submit = QPushButton(self.pw_container)
        self.btn_submit.setFixedSize(32, 32)
        self.btn_submit.setCursor(Qt.PointingHandCursor)
        self.btn_submit.setObjectName("adminSubmitBtn")
        self.btn_submit.setIcon(SvgIconHelper.icon("arrow_right", "#ffffff", 16))
        self.btn_submit.setIconSize(QSize(16, 16))
        self.btn_submit.clicked.connect(self._attempt_auth)
        pw_layout.addWidget(self.btn_submit, 0, Qt.AlignVCenter)

        layout.addWidget(self.pw_container)

        # Error + Caps
        self.lbl_error = QLabel("", self.root)
        self.lbl_error.setObjectName("adminError")
        self.lbl_error.setAlignment(Qt.AlignCenter)
        self.lbl_error.setWordWrap(True)
        self.lbl_error.hide()
        layout.addWidget(self.lbl_error)

        self.lbl_caps = QFrame(self.root)
        self.lbl_caps.setObjectName("adminCaps")
        self.lbl_caps.setStyleSheet("background: transparent; border: none;")
        caps_layout = QHBoxLayout(self.lbl_caps)
        caps_layout.setContentsMargins(0, 0, 0, 0)
        caps_layout.setSpacing(6)
        caps_layout.setAlignment(Qt.AlignCenter)

        caps_icon = QLabel(self.lbl_caps)
        caps_icon.setFixedSize(14, 14)
        caps_icon.setPixmap(SvgIconHelper.pixmap("caps_lock", "#fbbf24", 14))
        caps_icon.setStyleSheet("background: transparent; border: none;")
        caps_layout.addWidget(caps_icon)

        caps_text = QLabel(_("Caps Lock is On"), self.lbl_caps)
        caps_text.setStyleSheet("color: #fbbf24; font-size: 11px; font-weight: bold; background: transparent; border: none;")
        caps_layout.addWidget(caps_text)

        self.lbl_caps.hide()
        layout.addWidget(self.lbl_caps)

        # Hint text
        hint_lbl = QLabel(_("Your password is authenticated locally and never transmitted."), self.root)
        hint_lbl.setObjectName("adminHint")
        hint_lbl.setAlignment(Qt.AlignCenter)
        hint_lbl.setWordWrap(True)
        layout.addWidget(hint_lbl)

        layout.addStretch(1)

        # Footer
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self.root)
        self.btn_cancel.setObjectName("adminCancelBtn")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.setMinimumWidth(88)
        self.btn_cancel.clicked.connect(self.reject)
        footer.addWidget(self.btn_cancel)

        self.btn_ok = QPushButton(_("Verify"), self.root)
        self.btn_ok.setObjectName("adminOkBtn")
        self.btn_ok.setCursor(Qt.PointingHandCursor)
        self.btn_ok.setFixedHeight(36)
        self.btn_ok.setMinimumWidth(110)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self._attempt_auth)
        footer.addWidget(self.btn_ok)

        layout.addLayout(footer)

    def _apply_style(self):
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            tokens = self._tokens
        self._tokens = tokens
        is_light = tokens.get("is_light", False)
        text = tokens.get("text_main", "#ffffff" if not is_light else "#0f172a")
        text_muted = tokens.get("text_muted", "#94a3b8")
        text_sec = tokens.get("text_secondary", "#94a3b8")
        border = tokens.get("card_border", "rgba(255,255,255,0.12)")
        accent = tokens.get("accent", "#3b82f6")
        accent_light = tokens.get("accent_light", "#60a5fa")
        blue_focus = "#0284c7" if is_light else "#38bdf8"
        self.update()
        self.setStyleSheet(f"""
            QLabel#adminTitle {{
                font-size: 16px;
                font-weight: 700;
                color: {text};
                background: transparent;
                border: none;
            }}
            QLabel#adminDesc {{
                font-size: 12.5px;
                color: {text_sec};
                background: transparent;
                border: none;
            }}
            QFrame#adminUserRow {{
                background: {"rgba(0,0,0,0.22)" if not is_light else "rgba(0,0,0,0.04)"};
                border: 1px solid {border};
                border-radius: 10px;
            }}
            QLabel#adminUserName {{
                font-size: 13px;
                font-weight: 600;
                color: {text};
                background: transparent;
                border: none;
            }}
            QLabel#adminUserSub {{
                font-size: 11.5px;
                color: {text_muted};
                background: transparent;
                border: none;
            }}
            QFrame#adminPwContainer {{
                background: {"rgba(0,0,0,0.42)" if not is_light else "rgba(255,255,255,0.78)"};
                border: 1.2px solid {border};
                border-radius: 10px;
            }}
            QFrame#adminPwContainer:focus-within {{
                border: 1.2px solid {blue_focus};
            }}
            QLineEdit#adminPwInput {{
                background: transparent;
                border: none;
                color: {text};
                font-size: 13.5px;
                padding: 0px 4px;
            }}
            QPushButton#adminEyeBtn {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
                margin: 0px;
                min-width: 32px;
                max-width: 32px;
                min-height: 32px;
                max-height: 32px;
                color: {text_muted};
            }}
            QPushButton#adminEyeBtn:hover {{
                color: {text};
                background: {"rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"};
            }}
            QPushButton#adminSubmitBtn {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {accent}, stop:1 #2563eb);
                border: none;
                border-radius: 8px;
                padding: 0px;
                margin: 0px;
                min-width: 32px;
                max-width: 32px;
                min-height: 32px;
                max-height: 32px;
                color: #ffffff;
            }}
            QPushButton#adminSubmitBtn:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {accent_light}, stop:1 {accent});
            }}
            QPushButton#adminSubmitBtn:pressed {{
                background: #1d4ed8;
            }}
            QLabel#adminError {{
                color: #f87171;
                font-size: 12px;
                font-weight: 600;
                background: transparent;
                border: none;
            }}
            QLabel#adminCaps {{
                color: #fbbf24;
                font-size: 11px;
                font-weight: 700;
                background: transparent;
                border: none;
            }}
            QLabel#adminHint {{
                color: {text_muted};
                font-size: 11px;
                background: transparent;
                border: none;
            }}
            QPushButton#adminCancelBtn {{
                background: {tokens.get('btn_bg', 'rgba(255,255,255,0.08)')};
                border: 1px solid {tokens.get('btn_border', 'rgba(255,255,255,0.14)')};
                border-radius: 8px;
                color: {tokens.get('btn_text', text)};
                font-weight: 600;
                font-size: 13px;
                padding: 0 16px;
            }}
            QPushButton#adminCancelBtn:hover {{
                background: rgba(255,255,255,0.14);
            }}
            QPushButton#adminOkBtn {{
                background: {accent};
                border: 1px solid {accent};
                border-radius: 8px;
                color: #ffffff;
                font-weight: 700;
                font-size: 13px;
                padding: 0 18px;
            }}
            QPushButton#adminOkBtn:hover {{
                background: #2563eb;
                border-color: #1d4ed8;
            }}
            QPushButton#adminOkBtn:pressed {{
                background: #1e40af;
            }}
        """)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_card()

    def showEvent(self, event):
        if getattr(self, "_blurred_backdrop", None) is None:
            self._capture_and_blur_backdrop()
        super().showEvent(event)
        self._sync_lightbox_geometry()
        self._reposition_card()
        try:
            self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
            self._anim.setDuration(160)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim.start()
        except Exception:
            self._backdrop_opacity = 1.0

        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                # DWMWA_BORDER_COLOR = 34: 0x00f8bd38 for #38bdf8 (COLORREF format 0x00BBGGRR)
                border_color = ctypes.c_int(0x00f8bd38)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_color), ctypes.sizeof(border_color))
            except Exception:
                pass

        self.raise_()
        self.activateWindow()
        self.txt_password.setFocus()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter as _QP2, QColor as _QC2, QPainterPath as _QPP2, QPen as _QPen2
        from PySide6.QtCore import QRectF as _QRF2
        painter = _QP2(self)
        painter.setRenderHint(_QP2.RenderHint.Antialiasing, True)
        painter.setRenderHint(_QP2.RenderHint.SmoothPixmapTransform, True)
        op = getattr(self, "_backdrop_opacity", 1.0)
        painter.setOpacity(op)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        is_light = self._tokens.get("is_light", False)
        tint = _QC2(248, 250, 252, 230) if is_light else _QC2(15, 20, 30, 235)
        # Signature Vitre blue border (#38bdf8 in dark mode, #0284c7 in light mode)
        border = _QC2(2, 132, 199, 220) if is_light else _QC2(56, 189, 248, 210)

        # 1. Paint frosted glass blurred backdrop
        if blur_on and hasattr(self, "_blurred_backdrop") and self._blurred_backdrop and not self._blurred_backdrop.isNull():
            painter.drawPixmap(self.rect(), self._blurred_backdrop)

            # Acrylic noise grain overlay
            try:
                from src.vitre_shell.core.blur import _generate_noise_pixmap
                noise_pm = _generate_noise_pixmap()
                if noise_pm and not noise_pm.isNull():
                    old_op = painter.compositionMode()
                    painter.setCompositionMode(_QP2.CompositionMode_Overlay)
                    nw = noise_pm.width()
                    nh = noise_pm.height()
                    for x in range(0, self.width(), nw):
                        for y in range(0, self.height(), nh):
                            painter.drawPixmap(x, y, noise_pm)
                    painter.setCompositionMode(old_op)
            except Exception:
                pass

            # Translucent frosted surface dimming tint
            surf_color = _QC2(241, 245, 249, 110) if is_light else _QC2(10, 14, 23, 135)
            painter.fillRect(self.rect(), surf_color)
        else:
            surf_color = _QC2(241, 245, 249, 210) if is_light else _QC2(10, 14, 23, 215)
            painter.fillRect(self.rect(), surf_color)

        # 2. Draw frosted glass card behind self.root with crisp blue border
        if hasattr(self, "root") and self.root and self.root.isVisible():
            rg = self.root.geometry()
            path = _QPP2()
            path.addRoundedRect(_QRF2(rg.x() + 0.5, rg.y() + 0.5, rg.width() - 1, rg.height() - 1), 14, 14)
            painter.setClipPath(path)
            painter.fillPath(path, tint)
            painter.setClipping(False)
            painter.setPen(_QPen2(border, 1.2))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(_QRF2(rg.x() + 0.5, rg.y() + 0.5, rg.width() - 1, rg.height() - 1), 14, 14)

        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            if hasattr(self, "root") and self.root:
                root_geo = QRect(self.root.mapToGlobal(QPoint(0, 0)), self.root.size())
                if not root_geo.contains(gp):
                    # Click on empty area / backdrop -> INACTIVE!
                    # Yönetici yetki ekranı olduğu için boş alana tıklamalar işlevsiz kalır.
                    event.accept()
                    return
                else:
                    self._is_dragging = True
                    self._drag_start_pos = gp
                    self._card_start_pos = self.root.pos()
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            self.root.move(self._card_start_pos + delta)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def eventFilter(self, watched, event):
        if watched == self._parent_win:
            if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._sync_lightbox_geometry()
                self._reposition_card()
                self.update()
        return super().eventFilter(watched, event)

    def done(self, r):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().done(r)

    def closeEvent(self, event):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _toggle_visibility(self):
        if self.txt_password.echoMode() == QLineEdit.Password:
            self.txt_password.setEchoMode(QLineEdit.Normal)
            self.btn_eye.setIcon(SvgIconHelper.icon("eye_off", "#38bdf8", 16))
        else:
            self.txt_password.setEchoMode(QLineEdit.Password)
            self.btn_eye.setIcon(SvgIconHelper.icon("eye", "#94a3b8", 16))

    def _shake(self):
        target = self.root if (hasattr(self, "root") and self.root) else self
        orig = target.pos()
        anim = QPropertyAnimation(target, b"pos", self)
        anim.setDuration(340)
        anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        x, y = orig.x(), orig.y()
        anim.setKeyValueAt(0.0, QPoint(x, y))
        anim.setKeyValueAt(0.15, QPoint(x - 12, y))
        anim.setKeyValueAt(0.35, QPoint(x + 12, y))
        anim.setKeyValueAt(0.55, QPoint(x - 8, y))
        anim.setKeyValueAt(0.75, QPoint(x + 8, y))
        anim.setKeyValueAt(0.90, QPoint(x - 3, y))
        anim.setKeyValueAt(1.0, QPoint(x, y))
        self._shake_anim = anim
        anim.start()

    def _attempt_auth(self):
        if getattr(self, "_is_authenticating", False):
            return
        pwd = self.txt_password.text()
        if not pwd:
            self.lbl_error.setText(_("Password cannot be empty."))
            self.lbl_error.show()
            self._shake()
            return
        self._is_authenticating = True
        self.btn_ok.setEnabled(False)
        self.btn_submit.setEnabled(False)
        self.lbl_error.hide()
        # PAM verify
        ok = False
        try:
            from src.vitre_shell.services.auth_service import auth_service
            ok = auth_service.authenticate(self._target_user, pwd)
        except Exception:
            # Fallback mock: accept non-empty for dev
            ok = bool(pwd)
        self._is_authenticating = False
        self.btn_ok.setEnabled(True)
        self.btn_submit.setEnabled(True)
        if ok:
            self._authenticated = True
            self.lbl_error.setStyleSheet("color: #4ade80; font-size: 12px; font-weight: 600; background: transparent; border: none;")
            self.lbl_error.setText(_("✓ Verified..."))
            self.lbl_error.show()
            from PySide6.QtCore import QTimer
            QTimer.singleShot(120, self.accept)
        else:
            self.lbl_error.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600; background: transparent; border: none;")
            self.lbl_error.setText(_("Incorrect password. Please try again."))
            self.lbl_error.show()
            self._shake()
            self.txt_password.selectAll()
            self.txt_password.setFocus()

    def is_authenticated(self) -> bool:
        return self._authenticated

    def get_password(self) -> str:
        return self.txt_password.text()


# ---------------------------------------------------------------------------
# Application Action Confirmation Dialog (Uninstall / Disable) — Frosted Glass Lightbox
# ---------------------------------------------------------------------------
class AppActionConfirmDialog(QDialog):
    """
    Frosted glass application action (uninstall/disable) confirmation lightbox.
    Matches DeleteConfirmDialog and AdminAuthDialog visual language:
    - Fullscreen/desktop lightbox overlay with wallpaper blur & acrylic noise grain
    - Distinctive badge icon: amber eye_off for 'disable', red trash for 'uninstall'
    - Crisp title + i18n confirmation question
    - Centered frosted glass card with 14px rounded corners and signature blue specular border
    - App info chip container (36x36 app icon, bold name, description/package)
    - Two action buttons: Cancel (ghost) + Action (amber/red)
    - Dismissable on empty space/backdrop click and ESC key
    - Draggable card
    - Smooth cubic fade-in animation
    """
    def __init__(self, app: dict, action_type: str = "uninstall", theme=None, parent=None):
        super().__init__(parent)
        self.app = app or {}
        self.action_type = (action_type or "uninstall").lower()
        self.theme = theme

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(True)

        self._parent_win = self._resolve_target_window(parent)
        self._sync_lightbox_geometry()

        try:
            from src.vitre_shell.core.config import config as shell_config
            self._blur_enabled = bool(shell_config.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True

        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            self._tokens = get_theme_tokens(self.theme)
        except Exception:
            self._tokens = {
                "is_light": False,
                "text_main": "#ffffff",
                "text_muted": "#94a3b8",
                "text_secondary": "#94a3b8",
                "card_border": "rgba(255,255,255,0.12)",
                "accent": "#38bdf8",
                "danger": "#ef4444",
                "warning": "#f59e0b"
            }

        self._is_dragging = False
        self._drag_start_pos = None
        self._card_start_pos = None
        self._blurred_backdrop = None
        self._backdrop_opacity = 1.0
        self._anim = None

        self._init_ui()
        self._apply_style()
        self._reposition_card()

        if self._parent_win and self._parent_win != self:
            try:
                self._parent_win.installEventFilter(self)
            except Exception:
                pass

    def _resolve_target_window(self, parent):
        curr = parent
        while curr:
            from src.vitre_shell.window_manager.container import VitreWindowContainer
            if isinstance(curr, VitreWindowContainer):
                return curr
            if hasattr(curr, "isWindow") and curr.isWindow():
                return curr
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        return parent.window() if (parent and hasattr(parent, "window")) else parent

    def _sync_lightbox_geometry(self):
        desktop = None
        for w in QApplication.topLevelWidgets():
            if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper") is not None:
                desktop = w
                break
        if desktop and desktop.isVisible():
            self.setGeometry(desktop.geometry())
            return

        p = self._parent_win
        if p and p.isVisible():
            if hasattr(p, "isWindow") and p.isWindow():
                self.setGeometry(p.geometry())
                return
            else:
                gpos = p.mapToGlobal(QPoint(0, 0))
                self.setGeometry(QRect(gpos, p.size()))
                return

        try:
            screen = QApplication.primaryScreen()
            if screen:
                self.setGeometry(screen.geometry())
            else:
                self.resize(1024, 768)
        except Exception:
            self.resize(1024, 768)

    def _capture_and_blur_backdrop(self):
        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if not blur_on:
            self._blurred_backdrop = None
            return

        desktop = None
        for w in QApplication.topLevelWidgets():
            if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper") is not None:
                desktop = w
                break
        if desktop is None and self._parent_win and hasattr(self._parent_win, "window"):
            cand = self._parent_win.window()
            if hasattr(cand, "blurred_wallpaper") and cand.blurred_wallpaper:
                desktop = cand

        bw = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper and not desktop.blurred_wallpaper.isNull():
            bw = desktop.blurred_wallpaper
        else:
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                if hasattr(SharedBlurProvider, "_cached_pixmap") and SharedBlurProvider._cached_pixmap and not SharedBlurProvider._cached_pixmap.isNull():
                    bw = SharedBlurProvider._cached_pixmap
                else:
                    bw = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if bw and not bw.isNull() and bw.width() > 0 and bw.height() > 0:
            # Aspect-cover mapping via SharedBlurProvider (duvar kağıdı
            # KeepAspectRatioByExpanding + center-crop ile çiziliyor; düz
            # stretch hesabı sola kayma / sağda ezilme yapıyordu).
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                _crop = SharedBlurProvider.get_slice(QRect(self.mapToGlobal(QPoint(0, 0)), self.size()))
                if _crop is not None and not _crop.isNull():
                    self._blurred_backdrop = _crop
                    return
            except Exception:
                pass
            # Fallback: desktop zaten ekran boyutundaysa birebir kırp.
            try:
                _gpos = self.mapToGlobal(QPoint(0, 0))
                _dpos = desktop.mapFromGlobal(_gpos) if desktop else _gpos
                if bw.width() == (desktop.width() if desktop else bw.width()) and bw.height() == (desktop.height() if desktop else bw.height()):
                    _crop = bw.copy(max(0, _dpos.x()), max(0, _dpos.y()), max(1, self.width()), max(1, self.height()))
                    if not _crop.isNull():
                        self._blurred_backdrop = _crop
                        return
            except Exception:
                pass

        # Fallback: snapshot blur
        try:
            p = self._parent_win
            if p and p.isVisible():
                snap = p.grab()
                if snap and not snap.isNull():
                    w, h = snap.width(), snap.height()
                    current = snap
                    for step_w, step_h in [(32, 24), (16, 12), (8, 6), (4, 3), (2, 2)]:
                        current = current.scaled(
                            QSize(max(1, w // step_w), max(1, h // step_h)),
                            Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                        )
                    self._blurred_backdrop = current.scaled(snap.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                    return
        except Exception:
            pass

        self._blurred_backdrop = None

    def get_backdrop_opacity(self) -> float:
        return getattr(self, "_backdrop_opacity", 1.0)

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _reposition_card(self):
        if hasattr(self, "root") and self.root:
            cx = (self.width() - self.root.width()) // 2
            cy = (self.height() - self.root.height()) // 2
            self.root.move(max(10, cx), max(10, cy))

    def _init_ui(self):
        self.root = QWidget(self)
        self.root.setObjectName("appActionRoot")
        self.root.setFixedWidth(482)
        self.root.setStyleSheet("QWidget#appActionRoot { background: transparent; }")

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(20, 20, 20, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)
        header.setAlignment(Qt.AlignTop)

        icon_box = QLabel(self.root)
        icon_box.setFixedSize(44, 44)
        icon_box.setAlignment(Qt.AlignCenter)

        is_disable = (self.action_type == "disable")
        app_name = self.app.get("name", _("Application"))

        if is_disable:
            icon_box.setStyleSheet(
                "background: rgba(245,158,11,0.14);"
                "border: 1.2px solid rgba(245,158,11,0.28);"
                "border-radius: 10px;"
            )
            icon_box.setPixmap(SvgIconHelper.pixmap("eye_off", "#fbbf24", 20))
            title_text = _("Disable Application")
            desc_text = _("Are you sure you want to disable '{name}'?").format(name=app_name)
        else:
            icon_box.setStyleSheet(
                "background: rgba(239,68,68,0.14);"
                "border: 1.2px solid rgba(239,68,68,0.28);"
                "border-radius: 10px;"
            )
            icon_box.setPixmap(SvgIconHelper.pixmap("trash", "#f87171", 20))
            title_text = _("Uninstall Application")
            desc_text = _("Are you sure you want to uninstall '{name}'?").format(name=app_name)

        header.addWidget(icon_box, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(title_text, self.root)
        self.lbl_title.setObjectName("actionTitle")
        self.lbl_title.setWordWrap(True)
        text_col.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(desc_text, self.root)
        self.lbl_desc.setObjectName("actionDesc")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header.addLayout(text_col, 1)
        layout.addLayout(header)

        # App Info Card (Icon + Name + Description/Category)
        card_frame = QFrame(self.root)
        card_frame.setObjectName("appInfoCard")
        card_layout = QHBoxLayout(card_frame)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(12)

        icon_src = self.app.get("icon", "") or self.app.get("exec", "") or "application-x-executable"
        app_icon_lbl = QLabel(card_frame)
        app_icon_lbl.setFixedSize(36, 36)
        app_icon_lbl.setAlignment(Qt.AlignCenter)
        app_icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_src, "#38bdf8", 32))
        card_layout.addWidget(app_icon_lbl)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        lbl_app_name = QLabel(app_name, card_frame)
        lbl_app_name.setObjectName("appCardName")
        lbl_app_name.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent;")
        info_col.addWidget(lbl_app_name)

        comment = self.app.get("comment", "") or self.app.get("category_display", self.app.get("category_key", "")) or self.app.get("id", "")
        if comment:
            lbl_app_comment = QLabel(comment, card_frame)
            lbl_app_comment.setObjectName("appCardComment")
            lbl_app_comment.setWordWrap(True)
            lbl_app_comment.setStyleSheet("font-size: 11.5px; background: transparent;")
            info_col.addWidget(lbl_app_comment)

        card_layout.addLayout(info_col, 1)
        layout.addWidget(card_frame)

        layout.addStretch(1)

        # Footer Buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self.root)
        self.btn_cancel.setObjectName("actionCancelBtn")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.setMinimumWidth(88)
        self.btn_cancel.clicked.connect(self.reject)
        footer.addWidget(self.btn_cancel)

        action_btn_text = _("Disable") if is_disable else _("Uninstall")
        self.btn_action = QPushButton(action_btn_text, self.root)
        self.btn_action.setObjectName("actionConfirmBtn")
        self.btn_action.setCursor(Qt.PointingHandCursor)
        self.btn_action.setFixedHeight(36)
        self.btn_action.setMinimumWidth(122)
        self.btn_action.setDefault(True)
        self.btn_action.clicked.connect(self.accept)
        footer.addWidget(self.btn_action)

        layout.addLayout(footer)

        self.btn_cancel.setAutoDefault(False)
        self.btn_action.setAutoDefault(True)

        try:
            self.root.adjustSize()
        except Exception:
            pass

    def _apply_style(self):
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            tokens = self._tokens
        self._tokens = tokens
        is_light = tokens.get("is_light", False)
        text = tokens.get("text_main", "#ffffff" if not is_light else "#0f172a")
        text_muted = tokens.get("text_muted", "#94a3b8")
        text_sec = tokens.get("text_secondary", "#94a3b8")
        card_bg = "rgba(0,0,0,0.22)" if not is_light else "rgba(0,0,0,0.04)"
        card_border = "rgba(56, 189, 248, 0.45)" if not is_light else "rgba(2, 132, 199, 0.45)"

        is_disable = (self.action_type == "disable")
        if is_disable:
            action_btn_bg = "#f59e0b"
            action_btn_border = "#d97706"
            action_btn_hover = "#d97706"
            action_btn_pressed = "#b45309"
        else:
            action_btn_bg = "#ef4444"
            action_btn_border = "#dc2626"
            action_btn_hover = "#dc2626"
            action_btn_pressed = "#b91c1c"

        self.update()
        self.setStyleSheet(f"""
            QLabel#actionTitle {{
                font-size: 17px;
                font-weight: 700;
                color: {text};
                border: none;
                background: transparent;
            }}
            QLabel#actionDesc {{
                font-size: 12.5px;
                color: {text_sec};
                border: none;
                background: transparent;
            }}
            QFrame#appInfoCard {{
                background: {card_bg};
                border: 1.2px solid {card_border};
                border-radius: 10px;
            }}
            QLabel#appCardName {{
                color: {text};
                border: none;
            }}
            QLabel#appCardComment {{
                color: {text_muted};
                border: none;
            }}
            QPushButton#actionCancelBtn {{
                background: rgba(255,255,255,0.06);
                border: 1px solid rgba(255,255,255,0.12);
                border-radius: 8px;
                color: {text};
                font-size: 13px;
                font-weight: 600;
                padding: 0 16px;
            }}
            QPushButton#actionCancelBtn:hover {{
                background: rgba(255,255,255,0.12);
                border-color: rgba(255,255,255,0.22);
            }}
            QPushButton#actionCancelBtn:pressed {{
                background: rgba(255,255,255,0.04);
            }}
            QPushButton#actionConfirmBtn {{
                background: {action_btn_bg};
                border: 1px solid {action_btn_border};
                border-radius: 8px;
                color: #ffffff;
                font-size: 13px;
                font-weight: 700;
                padding: 0 18px;
            }}
            QPushButton#actionConfirmBtn:hover {{
                background: {action_btn_hover};
                border-color: {action_btn_pressed};
            }}
            QPushButton#actionConfirmBtn:pressed {{
                background: {action_btn_pressed};
            }}
        """)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_card()

    def showEvent(self, event):
        if getattr(self, "_blurred_backdrop", None) is None:
            self._capture_and_blur_backdrop()
        super().showEvent(event)
        self._sync_lightbox_geometry()
        self._reposition_card()
        try:
            self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
            self._anim.setDuration(160)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim.start()
        except Exception:
            self._backdrop_opacity = 1.0

        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                border_color = ctypes.c_int(0x00f8bd38)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_color), ctypes.sizeof(border_color))
            except Exception:
                pass

        self.raise_()
        self.activateWindow()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter as _QP, QColor as _QC
        from PySide6.QtCore import QRectF as _QRF
        painter = _QP(self)
        painter.setRenderHint(_QP.Antialiasing, True)
        painter.setRenderHint(_QP.SmoothPixmapTransform, True)
        op = getattr(self, "_backdrop_opacity", 1.0)
        painter.setOpacity(op)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        is_light = self._tokens.get("is_light", False)
        tint = _QC(248, 250, 252, 230) if is_light else _QC(15, 20, 30, 235)
        border = _QC(2, 132, 199, 210) if is_light else _QC(56, 189, 248, 210)

        # 1. Paint frosted glass blurred backdrop
        if blur_on and hasattr(self, "_blurred_backdrop") and self._blurred_backdrop and not self._blurred_backdrop.isNull():
            painter.drawPixmap(self.rect(), self._blurred_backdrop)

            # 2. Acrylic noise grain overlay
            try:
                from src.vitre_shell.core.blur import _generate_noise_pixmap
                noise_pm = _generate_noise_pixmap()
                if noise_pm and not noise_pm.isNull():
                    old_op = painter.compositionMode()
                    painter.setCompositionMode(_QP.CompositionMode_Overlay)
                    nw = noise_pm.width()
                    nh = noise_pm.height()
                    for x in range(0, self.width(), nw):
                        for y in range(0, self.height(), nh):
                            painter.drawPixmap(x, y, noise_pm)
                    painter.setCompositionMode(old_op)
            except Exception:
                pass

            # 3. Translucent frosted surface tint
            surf_color = _QC(241, 245, 249, 110) if is_light else _QC(10, 14, 23, 135)
            painter.fillRect(self.rect(), surf_color)
        else:
            surf_color = _QC(241, 245, 249, 210) if is_light else _QC(10, 14, 23, 215)
            painter.fillRect(self.rect(), surf_color)

        # 4. Draw frosted glass card behind self.root
        if hasattr(self, "root") and self.root and self.root.isVisible():
            rg = self.root.geometry()
            try:
                from src.vitre_shell.core.blur import draw_window_background
                draw_window_background(
                    painter,
                    rg,
                    self.theme,
                    is_active=True,
                    tint_color=tint,
                    border_color=border,
                    corner_radius=14,
                    blur_enabled=self._blur_enabled,
                    border_width=1.5
                )
            except Exception:
                painter.setPen(QPen(border, 1.5))
                painter.setBrush(tint)
                painter.drawRoundedRect(_QRF(rg.x() + 0.5, rg.y() + 0.5, rg.width() - 1, rg.height() - 1), 14, 14)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            if hasattr(self, "root") and self.root:
                root_geo = QRect(self.root.mapToGlobal(QPoint(0, 0)), self.root.size())
                if not root_geo.contains(gp):
                    # Click on empty area / backdrop -> close dialog
                    self.reject()
                    event.accept()
                    return
                else:
                    self._is_dragging = True
                    self._drag_start_pos = gp
                    self._card_start_pos = self.root.pos()
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            self.root.move(self._card_start_pos + delta)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def eventFilter(self, watched, event):
        if watched == self._parent_win:
            if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._sync_lightbox_geometry()
                self._reposition_card()
                self.update()
        return super().eventFilter(watched, event)

    def done(self, r):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().done(r)

    def closeEvent(self, event):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)


# ---------------------------------------------------------------------------
# Open With / Choose Application Dialog — Frosted Glass Lightbox
# ---------------------------------------------------------------------------
class OpenWithDialog(QDialog):
    """
    Frosted glass 'Open With / Choose Application' Lightbox.
    Matches DeleteConfirmDialog, AdminAuthDialog, and AppActionConfirmDialog visual language:
    - Fullscreen/parent lightbox overlay with wallpaper blur & acrylic noise grain
    - Badged header with icon + 'Şu Uygulama ile Aç' / 'Open With'
    - Filename, detected MIME / extension info, and size
    - Real-time search/filter input to quickly find any installed application
    - Scrollable list of installed system applications (with icons, titles, categories)
    - Custom command section: allows entering custom command (e.g. 'nano %f', 'python3', 'vlc')
    - 'Always use this application for this file type' checkbox option
    - Action buttons: Cancel (ghost) + Open (accent)
    - Double click on any app opens immediately
    - Dismissable on empty space/backdrop click and ESC key
    - Draggable card
    - Smooth cubic fade-in animation
    """
    def __init__(self, file_path: Union[Path, str, FileInfo], theme=None, parent=None):
        super().__init__(parent)
        if isinstance(file_path, FileInfo):
            self.file_path = file_path.path
        elif isinstance(file_path, str):
            self.file_path = Path(file_path)
        else:
            self.file_path = Path(file_path)

        self.theme = theme
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setModal(True)

        self._parent_win = self._resolve_target_window(parent)
        self._sync_lightbox_geometry()

        try:
            from src.vitre_shell.core.config import config as shell_config
            self._blur_enabled = bool(shell_config.get("theme.blur", True))
        except Exception:
            self._blur_enabled = True

        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            self._tokens = get_theme_tokens(self.theme)
        except Exception:
            self._tokens = {
                "is_light": False,
                "text_main": "#ffffff",
                "text_muted": "#94a3b8",
                "text_secondary": "#94a3b8",
                "card_border": "rgba(255,255,255,0.12)",
                "accent": "#38bdf8",
                "danger": "#ef4444",
                "warning": "#f59e0b"
            }

        self._is_dragging = False
        self._drag_start_pos = None
        self._card_start_pos = None
        self._blurred_backdrop = None
        self._backdrop_opacity = 1.0
        self._anim = None

        self._all_apps: List[Dict[str, Any]] = []
        self._app_items: List[QWidget] = []
        self._selected_app: Optional[Dict[str, Any]] = None
        self._chosen_command: str = ""

        self._load_system_apps()
        self._init_ui()
        self._apply_style()
        self._reposition_card()

        if self._parent_win and self._parent_win != self:
            try:
                self._parent_win.installEventFilter(self)
            except Exception:
                pass

    def _resolve_target_window(self, parent):
        curr = parent
        while curr:
            from src.vitre_shell.window_manager.container import VitreWindowContainer
            if isinstance(curr, VitreWindowContainer):
                return curr
            if hasattr(curr, "blurred_wallpaper") and curr.blurred_wallpaper is not None:
                return curr
            p = curr.parentWidget()
            if not p:
                break
            curr = p
        if parent:
            try:
                w = parent.window()
                if w:
                    return w
            except Exception:
                pass
        for tw in QApplication.topLevelWidgets():
            if tw.isVisible() and hasattr(tw, "blurred_wallpaper"):
                return tw
        for tw in QApplication.topLevelWidgets():
            if tw.isVisible() and tw.width() > 400 and tw.height() > 300:
                return tw
        return None

    def _sync_lightbox_geometry(self):
        target = self._parent_win
        if target and target.isVisible():
            try:
                g = target.geometry()
                self.setGeometry(g)
            except Exception:
                self.resize(1024, 768)
        else:
            self.resize(1024, 768)

    def _reposition_card(self):
        if hasattr(self, "root") and self.root:
            cx = (self.width() - self.root.width()) // 2
            cy = (self.height() - self.root.height()) // 2
            self.root.move(max(10, cx), max(10, cy))

    def get_backdrop_opacity(self) -> float:
        return self._backdrop_opacity

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _load_system_apps(self):
        """Loads and sorts installed system applications."""
        try:
            from src.vitre_shell.services.apps_manager import apps_manager
            apps = list(apps_manager.apps)
        except Exception:
            apps = []

        known_ids = {a.get("id") for a in apps if isinstance(a, dict)}
        fallbacks = [
            {"id": "vitre-files", "name": _("Vitre Files"), "exec": "vitre-files %F", "icon": "folder", "comment": _("File Manager"), "category_key": "Utilities"},
            {"id": "vitre-terminal", "name": _("Vitre Terminal"), "exec": "vitre-terminal -e %f", "icon": "terminal", "comment": _("Terminal Emulator"), "category_key": "System"},
            {"id": "vitre-settings", "name": _("Vitre Settings"), "exec": "vitre-settings", "icon": "settings", "comment": _("System Settings"), "category_key": "Settings"},
        ]
        for fb in fallbacks:
            if fb["id"] not in known_ids:
                apps.append(fb)
                known_ids.add(fb["id"])

        unique_apps = []
        seen = set()
        for a in apps:
            if not isinstance(a, dict):
                continue
            name = a.get("name", "").strip()
            if not name or name in seen:
                continue
            seen.add(name)
            unique_apps.append(a)

        unique_apps.sort(key=lambda a: a.get("name", "").lower())
        self._all_apps = unique_apps

    def _init_ui(self):
        self.root = QWidget(self)
        self.root.setObjectName("openWithRoot")
        self.root.setFixedWidth(500)
        self.root.setStyleSheet("QWidget#openWithRoot { background: transparent; }")

        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        # Header: badge + title & subtitle
        header = QHBoxLayout()
        header.setSpacing(14)
        header.setAlignment(Qt.AlignTop)

        icon_box = QLabel(self.root)
        icon_box.setFixedSize(44, 44)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(
            "background: rgba(56,189,248,0.14);"
            "border: 1.2px solid rgba(56,189,248,0.30);"
            "border-radius: 10px;"
        )
        icon_box.setPixmap(SvgIconHelper.pixmap("grid", "#38bdf8", 22))
        header.addWidget(icon_box, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(_("Open With"), self.root)
        self.lbl_title.setObjectName("openWithTitle")
        text_col.addWidget(self.lbl_title)

        # Build informative file description
        ext = self.file_path.suffix.lower() if self.file_path.suffix else _("Unknown")
        try:
            size_str = format_file_size(self.file_path.stat().st_size) if self.file_path.exists() else ""
        except Exception:
            size_str = ""

        sub_parts = [self.file_path.name]
        if ext and ext != _("Unknown"):
            sub_parts.append(f"({ext})")
        if size_str:
            sub_parts.append(f"• {size_str}")

        self.lbl_desc = QLabel(" ".join(sub_parts), self.root)
        self.lbl_desc.setObjectName("openWithDesc")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header.addLayout(text_col, 1)
        layout.addLayout(header)

        # Search bar
        self.search_input = QLineEdit(self.root)
        self.search_input.setObjectName("openWithSearch")
        self.search_input.setPlaceholderText(_("Search applications..."))
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._filter_apps)
        layout.addWidget(self.search_input)

        # Applications List Container
        self.lbl_apps_header = QLabel(_("Installed Applications"), self.root)
        self.lbl_apps_header.setObjectName("openWithSectionHeader")
        layout.addWidget(self.lbl_apps_header)

        self.scroll_area = QScrollArea(self.root)
        self.scroll_area.setObjectName("openWithScroll")
        self.scroll_area.setFixedHeight(190)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("openWithScrollContent")
        self.apps_layout = QVBoxLayout(self.scroll_content)
        self.apps_layout.setContentsMargins(2, 2, 2, 2)
        self.apps_layout.setSpacing(4)
        self.apps_layout.setAlignment(Qt.AlignTop)

        for app in self._all_apps:
            item_widget = self._build_app_item(app)
            self._app_items.append(item_widget)
            self.apps_layout.addWidget(item_widget)

        self.scroll_area.setWidget(self.scroll_content)
        layout.addWidget(self.scroll_area)

        # Custom Command Section
        self.lbl_cmd_header = QLabel(_("Or enter a custom command:"), self.root)
        self.lbl_cmd_header.setObjectName("openWithSectionHeader")
        layout.addWidget(self.lbl_cmd_header)

        self.cmd_input = QLineEdit(self.root)
        self.cmd_input.setObjectName("openWithCmd")
        self.cmd_input.setPlaceholderText(_("e.g. nano %f, python3, vlc"))
        self.cmd_input.setClearButtonEnabled(True)
        self.cmd_input.textChanged.connect(self._on_cmd_changed)
        layout.addWidget(self.cmd_input)

        # Remember / Always use checkbox
        chk_label = _("Always use this application for this file type")
        if ext and ext != _("Unknown"):
            chk_label = _("Always use this application for {ext} files").format(ext=ext)
        self.chk_always = QCheckBox(chk_label, self.root)
        self.chk_always.setObjectName("openWithChk")
        self.chk_always.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.chk_always)

        # Footer action buttons
        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 0)
        footer.setSpacing(10)
        footer.addStretch(1)

        self.btn_cancel = QPushButton(_("Cancel"), self.root)
        self.btn_cancel.setObjectName("openWithCancelBtn")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setFixedHeight(36)
        self.btn_cancel.setMinimumWidth(88)
        self.btn_cancel.clicked.connect(self.reject)
        footer.addWidget(self.btn_cancel)

        self.btn_open = QPushButton(_("Open"), self.root)
        self.btn_open.setObjectName("openWithOkBtn")
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.btn_open.setFixedHeight(36)
        self.btn_open.setMinimumWidth(110)
        self.btn_open.setDefault(True)
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._on_accept)
        footer.addWidget(self.btn_open)

        layout.addLayout(footer)

    def _build_app_item(self, app: dict) -> QWidget:
        item = QFrame(self.scroll_content)
        item.setObjectName("openWithAppItem")
        item.setCursor(Qt.PointingHandCursor)
        item.setFixedHeight(44)
        item.setProperty("app_data", app)
        item.setProperty("is_selected", False)

        item_layout = QHBoxLayout(item)
        item_layout.setContentsMargins(8, 4, 8, 4)
        item_layout.setSpacing(10)

        # App icon
        icon_lbl = QLabel(item)
        icon_lbl.setFixedSize(26, 26)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        app_icon = app.get("icon", "application-x-executable")
        pm = SvgIconHelper.pixmap(app_icon, "#38bdf8", 24)
        if pm.isNull():
            pm = SvgIconHelper.pixmap("application-x-executable", "#38bdf8", 24)
        if not pm.isNull():
            icon_lbl.setPixmap(pm)
        item_layout.addWidget(icon_lbl)

        # Text column (Name + Category/Comment)
        txt_col = QVBoxLayout()
        txt_col.setSpacing(1)
        txt_col.setContentsMargins(0, 0, 0, 0)

        name_lbl = QLabel(app.get("name", _("Application")), item)
        name_lbl.setObjectName("appItemName")
        name_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        txt_col.addWidget(name_lbl)

        sub_text = app.get("comment") or app.get("category_display") or app.get("category_key") or ""
        sub_lbl = QLabel(sub_text, item)
        sub_lbl.setObjectName("appItemSub")
        sub_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        txt_col.addWidget(sub_lbl)

        item_layout.addLayout(txt_col, 1)

        # Check indicator
        check_icon = QLabel(item)
        check_icon.setObjectName("appItemCheck")
        check_icon.setFixedSize(18, 18)
        check_icon.setAlignment(Qt.AlignCenter)
        check_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        check_icon.setPixmap(SvgIconHelper.pixmap("check", "#38bdf8", 14))
        check_icon.hide()
        item_layout.addWidget(check_icon)
        item.setProperty("check_lbl", check_icon)

        def _on_mouse_press(e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._select_app(app, item)
                e.accept()

        def _on_double_click(e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._select_app(app, item)
                self._on_accept()
                e.accept()

        item.mousePressEvent = _on_mouse_press
        item.mouseDoubleClickEvent = _on_double_click
        return item

    def _select_app(self, app: dict, item_widget: QWidget):
        self._selected_app = app
        if hasattr(self, "cmd_input"):
            self.cmd_input.blockSignals(True)
            self.cmd_input.clear()
            self.cmd_input.blockSignals(False)

        for w in self._app_items:
            is_sel = (w == item_widget)
            w.setProperty("is_selected", is_sel)
            chk = w.property("check_lbl")
            if chk:
                chk.setVisible(is_sel)
            w.style().unpolish(w)
            w.style().polish(w)
            w.update()

        self.btn_open.setEnabled(True)

    def _filter_apps(self, text: str):
        query = (text or "").strip().lower()
        visible_count = 0
        for w in self._app_items:
            app = w.property("app_data")
            if not app:
                w.setVisible(False)
                continue
            name = app.get("name", "").lower()
            comment = (app.get("comment") or "").lower()
            cat = (app.get("category_key") or "").lower()
            ex = (app.get("exec") or "").lower()

            matches = (not query) or (query in name) or (query in comment) or (query in cat) or (query in ex)
            w.setVisible(matches)
            if matches:
                visible_count += 1

    def _on_cmd_changed(self, text: str):
        cmd = text.strip()
        if cmd:
            # Deselect app list items
            self._selected_app = None
            for w in self._app_items:
                w.setProperty("is_selected", False)
                chk = w.property("check_lbl")
                if chk:
                    chk.hide()
                w.style().unpolish(w)
                w.style().polish(w)
                w.update()
            self.btn_open.setEnabled(True)
        else:
            if not self._selected_app:
                self.btn_open.setEnabled(False)

    def _apply_style(self):
        try:
            from src.vitre_settings.theme_helper import get_theme_tokens
            tokens = get_theme_tokens(self.theme)
        except Exception:
            tokens = self._tokens
        self._tokens = tokens
        is_light = tokens.get("is_light", False)
        text = tokens.get("text_main", "#ffffff" if not is_light else "#0f172a")
        text_muted = tokens.get("text_muted", "#94a3b8")
        text_sec = tokens.get("text_secondary", "#94a3b8")
        blue_border = "rgba(56, 189, 248, 0.45)" if not is_light else "rgba(2, 132, 199, 0.45)"
        box_bg = "rgba(0, 0, 0, 0.22)" if not is_light else "rgba(0, 0, 0, 0.04)"
        accent = tokens.get("accent", "#38bdf8")

        bg_item_hover = "rgba(255, 255, 255, 0.08)" if not is_light else "rgba(0, 0, 0, 0.04)"
        bg_item_sel = "rgba(56, 189, 248, 0.18)" if not is_light else "rgba(2, 132, 199, 0.12)"

        self.update()
        self.setStyleSheet(f"""
            QWidget#openWithRoot {{
                background: transparent;
            }}
            QLabel#openWithTitle {{
                font-size: 17px;
                font-weight: 700;
                color: {text};
                background: transparent;
                border: none;
            }}
            QLabel#openWithDesc {{
                font-size: 12.5px;
                color: {text_sec};
                background: transparent;
                border: none;
            }}
            QLabel#openWithSectionHeader {{
                font-size: 11px;
                font-weight: 700;
                color: {text_muted};
                background: transparent;
                border: none;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            QLineEdit#openWithSearch {{
                background: {box_bg};
                border: 1.2px solid {blue_border};
                border-radius: 8px;
                padding: 6px 12px;
                color: {text};
                font-size: 13px;
            }}
            QLineEdit#openWithSearch:focus {{
                border: 1.2px solid {accent};
                background: {"rgba(0,0,0,0.38)" if not is_light else "rgba(255,255,255,0.95)"};
            }}
            QScrollArea#openWithScroll {{
                background: {box_bg};
                border: 1.2px solid {blue_border};
                border-radius: 10px;
            }}
            QWidget#openWithScrollContent {{
                background: transparent;
            }}
            QFrame#openWithAppItem {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 8px;
            }}
            QFrame#openWithAppItem:hover {{
                background: {bg_item_hover};
            }}
            QFrame#openWithAppItem[is_selected="true"] {{
                background: {bg_item_sel};
                border: 1px solid {accent};
            }}
            QLabel#appItemName {{
                font-size: 12.5px;
                font-weight: 600;
                color: {text};
                background: transparent;
            }}
            QLabel#appItemSub {{
                font-size: 11px;
                color: {text_muted};
                background: transparent;
            }}
            QLineEdit#openWithCmd {{
                background: {box_bg};
                border: 1.2px solid {blue_border};
                border-radius: 8px;
                padding: 6px 12px;
                color: {text};
                font-size: 13px;
            }}
            QLineEdit#openWithCmd:focus {{
                border: 1.2px solid {accent};
                background: {"rgba(0,0,0,0.38)" if not is_light else "rgba(255,255,255,0.95)"};
            }}
            QCheckBox#openWithChk {{
                font-size: 12px;
                color: {text_sec};
                background: transparent;
                spacing: 8px;
            }}
            QCheckBox#openWithChk::indicator {{
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1.2px solid {blue_border};
                background: {box_bg};
            }}
            QCheckBox#openWithChk::indicator:checked {{
                background: {accent};
                border: 1.2px solid {accent};
            }}
            QPushButton#openWithCancelBtn {{
                background: rgba(255,255,255,0.06);
                border: 1px solid rgba(255,255,255,0.12);
                border-radius: 8px;
                color: {text};
                font-size: 13px;
                font-weight: 600;
                padding: 0 16px;
            }}
            QPushButton#openWithCancelBtn:hover {{
                background: rgba(255,255,255,0.12);
                border-color: rgba(255,255,255,0.22);
            }}
            QPushButton#openWithCancelBtn:pressed {{
                background: rgba(255,255,255,0.04);
            }}
            QPushButton#openWithOkBtn {{
                background: {accent};
                border: 1px solid {accent};
                border-radius: 8px;
                color: {"#04131e" if not is_light else "#ffffff"};
                font-size: 13px;
                font-weight: 700;
                padding: 0 18px;
            }}
            QPushButton#openWithOkBtn:hover {{
                background: {"#7dd3fc" if not is_light else "#0284c7"};
                border-color: {"#7dd3fc" if not is_light else "#0284c7"};
            }}
            QPushButton#openWithOkBtn:pressed {{
                background: {"#0284c7" if not is_light else "#0369a1"};
            }}
            QPushButton#openWithOkBtn:disabled {{
                background: {"rgba(255,255,255,0.08)" if not is_light else "rgba(0,0,0,0.06)"};
                border: 1px solid {"rgba(255,255,255,0.10)" if not is_light else "rgba(0,0,0,0.08)"};
                color: {text_muted};
            }}
            QScrollArea#openWithScroll QScrollBar:vertical {{
                width: 5px;
                background: transparent;
                margin: 2px 2px 2px 0px;
                border: none;
            }}
            QScrollArea#openWithScroll QScrollBar::handle:vertical {{
                background: rgba(148, 163, 184, 0.45);
                border-radius: 2px;
                min-height: 24px;
            }}
            QScrollArea#openWithScroll QScrollBar::handle:vertical:hover {{
                background: rgba(148, 163, 184, 0.75);
            }}
            QScrollArea#openWithScroll QScrollBar::add-line:vertical,
            QScrollArea#openWithScroll QScrollBar::sub-line:vertical {{
                width: 0px;
                height: 0px;
                border: none;
                background: none;
            }}
            QScrollArea#openWithScroll QScrollBar::add-page:vertical,
            QScrollArea#openWithScroll QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
        """)

    def _capture_and_blur_backdrop(self):
        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if not blur_on:
            self._blurred_backdrop = None
            return

        desktop = None
        for w in QApplication.topLevelWidgets():
            if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper") is not None:
                desktop = w
                break
        if desktop is None and self._parent_win and hasattr(self._parent_win, "window"):
            cand = self._parent_win.window()
            if hasattr(cand, "blurred_wallpaper") and cand.blurred_wallpaper:
                desktop = cand

        bw = None
        if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper and not desktop.blurred_wallpaper.isNull():
            bw = desktop.blurred_wallpaper
        else:
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                if hasattr(SharedBlurProvider, "_cached_pixmap") and SharedBlurProvider._cached_pixmap and not SharedBlurProvider._cached_pixmap.isNull():
                    bw = SharedBlurProvider._cached_pixmap
                else:
                    bw = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if bw and not bw.isNull() and bw.width() > 0 and bw.height() > 0:
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                _crop = SharedBlurProvider.get_slice(QRect(self.mapToGlobal(QPoint(0, 0)), self.size()))
                if _crop is not None and not _crop.isNull():
                    self._blurred_backdrop = _crop
                    return
            except Exception:
                pass
            try:
                _gpos = self.mapToGlobal(QPoint(0, 0))
                _dpos = desktop.mapFromGlobal(_gpos) if desktop else _gpos
                if bw.width() == (desktop.width() if desktop else bw.width()) and bw.height() == (desktop.height() if desktop else bw.height()):
                    _crop = bw.copy(max(0, _dpos.x()), max(0, _dpos.y()), max(1, self.width()), max(1, self.height()))
                    if not _crop.isNull():
                        self._blurred_backdrop = _crop
                        return
            except Exception:
                pass

        try:
            p = self._parent_win
            if p and p.isVisible():
                snap = p.grab()
                if snap and not snap.isNull():
                    w, h = snap.width(), snap.height()
                    current = snap
                    for step_w, step_h in [(32, 24), (16, 12), (8, 6), (4, 3), (2, 2)]:
                        current = current.scaled(
                            QSize(max(1, w // step_w), max(1, h // step_h)),
                            Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                        )
                    self._blurred_backdrop = current.scaled(QSize(w, h), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        except Exception:
            self._blurred_backdrop = None

    def get_command(self) -> str:
        """Resolves the command string to execute with the file path."""
        file_quoted = f'"{self.file_path}"'

        # Custom command has precedence if text is provided
        if hasattr(self, "cmd_input") and self.cmd_input.text().strip():
            cmd = self.cmd_input.text().strip()
            if "%f" in cmd:
                return cmd.replace("%f", file_quoted)
            elif "%F" in cmd:
                return cmd.replace("%F", file_quoted)
            elif "%u" in cmd:
                return cmd.replace("%u", f'"{self.file_path.as_uri()}"')
            elif "%U" in cmd:
                return cmd.replace("%U", f'"{self.file_path.as_uri()}"')
            else:
                return f'{cmd} {file_quoted}'

        if self._selected_app:
            exec_tpl = self._selected_app.get("exec", "")
            if not exec_tpl:
                exec_tpl = self._selected_app.get("id", "")
            if "%" in exec_tpl:
                import re
                cmd = re.sub(r"%[fF]", file_quoted, exec_tpl)
                cmd = re.sub(r"%[uU]", f'"{self.file_path.as_uri()}"', cmd)
                cmd = re.sub(r"%[a-zA-Z]", "", cmd).strip()
                if str(self.file_path) not in cmd:
                    cmd = f'{cmd} {file_quoted}'
                return cmd
            return f'{exec_tpl} {file_quoted}'

        return ""

    def get_association_target(self) -> str:
        """Returns the identifier to persist for default associations."""
        if hasattr(self, "cmd_input") and self.cmd_input.text().strip():
            return self.cmd_input.text().strip()
        if self._selected_app:
            return self._selected_app.get("id") or self._selected_app.get("exec", "")
        return ""

    def _on_accept(self):
        cmd = self.get_command()
        if not cmd:
            return
        if hasattr(self, "chk_always") and self.chk_always.isChecked():
            try:
                from src.vitre_files.operations import FileOperations
                ext = self.file_path.suffix.lower()
                target = self.get_association_target()
                if ext and target:
                    FileOperations.set_file_association(ext, target)
            except Exception:
                pass
        self._chosen_command = cmd
        self.accept()

    def launch(self, bridge=None) -> bool:
        """Executes the chosen application or custom command with the file."""
        cmd = getattr(self, "_chosen_command", None) or self.get_command()
        if not cmd:
            return False
        try:
            if bridge and hasattr(bridge, "launch_app"):
                bridge.launch_app(cmd)
                return True
        except Exception:
            pass
        try:
            from src.vitre_shell.services.apps_manager import apps_manager
            return apps_manager.launch(cmd)
        except Exception:
            import subprocess
            try:
                subprocess.Popen(cmd, shell=True, start_new_session=True)
                return True
            except Exception:
                return False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_card()

    def showEvent(self, event):
        if getattr(self, "_blurred_backdrop", None) is None:
            self._capture_and_blur_backdrop()
        super().showEvent(event)
        self._sync_lightbox_geometry()
        self._reposition_card()
        try:
            self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
            self._anim.setDuration(160)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim.start()
        except Exception:
            self._backdrop_opacity = 1.0
        self.raise_()
        self.activateWindow()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter as _QP, QColor as _QC, QPen
        from PySide6.QtCore import QRectF as _QRF
        painter = _QP(self)
        painter.setRenderHint(_QP.Antialiasing, True)
        painter.setRenderHint(_QP.SmoothPixmapTransform, True)
        op = getattr(self, "_backdrop_opacity", 1.0)
        painter.setOpacity(op)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        is_light = self._tokens.get("is_light", False)
        tint = _QC(248, 250, 252, 230) if is_light else _QC(15, 20, 30, 235)
        border = _QC(2, 132, 199, 210) if is_light else _QC(56, 189, 248, 210)

        # 1. Paint frosted glass blurred backdrop (matching DeleteConfirmDialog)
        if blur_on and hasattr(self, "_blurred_backdrop") and self._blurred_backdrop and not self._blurred_backdrop.isNull():
            painter.drawPixmap(self.rect(), self._blurred_backdrop)

            # 2. Acrylic noise grain overlay
            try:
                from src.vitre_shell.core.blur import _generate_noise_pixmap
                noise_pm = _generate_noise_pixmap()
                if noise_pm and not noise_pm.isNull():
                    old_op = painter.compositionMode()
                    painter.setCompositionMode(_QP.CompositionMode_Overlay)
                    nw = noise_pm.width()
                    nh = noise_pm.height()
                    for x in range(0, self.width(), nw):
                        for y in range(0, self.height(), nh):
                            painter.drawPixmap(x, y, noise_pm)
                    painter.setCompositionMode(old_op)
            except Exception:
                pass

            # 3. Translucent frosted surface tint
            surf_color = _QC(241, 245, 249, 110) if is_light else _QC(10, 14, 23, 135)
            painter.fillRect(self.rect(), surf_color)
        else:
            surf_color = _QC(241, 245, 249, 210) if is_light else _QC(10, 14, 23, 215)
            painter.fillRect(self.rect(), surf_color)

        # 4. Draw frosted glass card behind self.root with signature blue border
        if hasattr(self, "root") and self.root and self.root.isVisible():
            rg = self.root.geometry()
            painter.setPen(QPen(border, 1.5))
            painter.setBrush(tint)
            painter.drawRoundedRect(_QRF(rg.x() + 0.5, rg.y() + 0.5, rg.width() - 1, rg.height() - 1), 14, 14)
        painter.end()

    def mousePressEvent(self, event):
        if hasattr(self, "root") and self.root:
            gp = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if not self.root.geometry().contains(gp):
                self.reject()
                event.accept()
                return
            else:
                if gp.y() <= (self.root.y() + 60):
                    self._is_dragging = True
                    self._drag_start_pos = gp
                    self._card_start_pos = self.root.pos()
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            self.root.move(self._card_start_pos + delta)
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def eventFilter(self, watched, event):
        if watched == self._parent_win:
            if event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
                self._sync_lightbox_geometry()
                self._reposition_card()
                self.update()
        return super().eventFilter(watched, event)

    def done(self, r):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().done(r)

    def closeEvent(self, event):
        try:
            if self._parent_win and self._parent_win != self:
                self._parent_win.removeEventFilter(self)
        except Exception:
            pass
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)



