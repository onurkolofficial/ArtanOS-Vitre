# -*- coding: utf-8 -*-
"""
Vitre UI - Confirm & Authentication Dialogs
Modern, theme-reactive, frosted-glass acrylic dialogs for file deletion,
protected system folder warnings, and administrative privilege confirmation.
Built with VitreButton, centered lightbox layout, and blurred desktop backdrop.
"""

import os
from pathlib import Path
from typing import Optional, List, Any, Tuple

from PySide6.QtWidgets import (
    QDialog, QWidget, QLabel, QScrollArea, QFrame, QVBoxLayout,
    QHBoxLayout, QApplication, QGraphicsDropShadowEffect,
)
from PySide6.QtCore import (
    Qt, QSize, QRect, QPoint, Property, QPropertyAnimation, QEasingCurve, QEvent,
)
from PySide6.QtGui import (
    QCursor, QFont, QFontMetrics, QPainter, QColor, QPen, QBrush,
)

from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.surfaces.layout import VitreRow, VitreColumn
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.theme import theme as current_theme, VitreTheme
from src.vitre_shell.core.blur import SharedBlurProvider
from src.vitre_shell.core.i18n import _
from src.vitre_ui.dialogs.dialog import VitreDialog


class DeleteConfirmDialog(VitreDialog):
    """
    Modern frosted glass delete confirmation lightbox dialog.
    Features:
    - Fullscreen blurred background overlay with smooth fade-in
    - Perfectly centered frosted acrylic card (14px radius, specular border, drop shadow)
    - Fully interactive VitreButtons ('secondary' ghost cancel + 'danger' red action)
    - Dynamic file preview chips with icons and human-readable sizes
    - Dismissable on backdrop click outside card, keyboard Escape/Enter support
    - Decoupled from desktop window hierarchy (never hides behind desktop on click)
    """

    def __init__(
        self,
        files: List,
        theme=None,
        parent: Optional[QWidget] = None,
        is_desktop: bool = False,
        permanent: bool = False,
        id: Optional[str] = None,
        **kwargs,
    ):
        # Resolve target host window (Desktop or Host Window)
        target_parent = None
        curr = parent
        while curr:
            if hasattr(curr, "window_manager") or hasattr(curr, "shortcuts") or getattr(curr, "objectName", lambda: "")() == "desktop":
                target_parent = curr
                break
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        if not target_parent and parent:
            target_parent = parent.window() if hasattr(parent, "window") else parent

        if not target_parent and parent is not None and QApplication.instance():
            for w in QApplication.topLevelWidgets():
                if w.isVisible() and (getattr(w, "objectName", lambda: "")() == "desktop" or hasattr(w, "window_manager") or hasattr(w, "shortcuts")):
                    target_parent = w
                    break

        QDialog.__init__(self, target_parent)
        self.init_element(id or "delete_confirm_dialog")
        self._target_parent = target_parent

        # Resolve clean file list
        try:
            from src.vitre_files.operations import FileOperations
            clean_files = [
                f for f in (files or [])
                if not FileOperations.is_protected_folder(getattr(f, "path", f))
            ]
        except Exception:
            clean_files = list(files or [])

        self.files = clean_files
        self.is_desktop = is_desktop
        self.permanent = permanent

        # Fallback theme resolution
        if theme is None and parent is not None:
            theme = getattr(parent, "theme", None)
            if theme is None:
                p_win = parent.window() if hasattr(parent, "window") else None
                theme = getattr(p_win, "theme", None)
        if theme is None and target_parent is not None:
            theme = getattr(target_parent, "theme", None)
        if theme is None:
            try:
                from src.vitre_shell.core.theme import Theme
                from src.vitre_shell.core.config import config
                theme = Theme(config)
            except Exception:
                pass
        self.theme = theme

        # Stacking and flags: In Vitre Desktop Shell, use SubWindow so the dialog
        # is rendered directly into Desktop's surface without spawning an xdg_toplevel
        # Wayland view that conflicts with Arvit z-order.
        if target_parent is not None:
            self.setWindowFlags(
                Qt.WindowType.SubWindow
                | Qt.WindowType.FramelessWindowHint
            )
        else:
            self.setWindowFlags(
                Qt.WindowType.Dialog
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
            )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setModal(True)
        if target_parent is not None:
            try:
                target_parent.installEventFilter(self)
            except Exception:
                pass

        self._backdrop_opacity = 0.0
        self._blurred_pixmap = None
        self._parent_container = None
        self._initial_positioned = True
        self._is_modal = True
        self.icon_name = "trash" if not permanent else "trash_2"

        # Build centered layout and frosted card
        self._norm = self._norm_files()
        self._build_ui()
        self.update_theme()

    def get_backdrop_opacity(self) -> float:
        return self._backdrop_opacity

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _norm_files(self) -> List[Tuple[str, Path]]:
        out = []
        for f in self.files:
            if isinstance(f, Path):
                p = f
                name = p.name or str(p)
                out.append((name, p))
            elif hasattr(f, "name") and hasattr(f, "path"):
                p = Path(f.path) if not isinstance(f.path, Path) else f.path
                out.append((str(f.name), p))
            elif isinstance(f, str):
                p = Path(f)
                out.append((p.name or f, p))
            else:
                p = Path(str(f))
                out.append((str(f), p))
        return out

    def _build_ui(self):
        # 1. Main full-screen centering layout
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setAlignment(Qt.AlignCenter)

        # 2. Centered Frosted Acrylic Card
        self.card = QFrame(self)
        self.card.setObjectName("deleteCard")
        self.card.setFixedWidth(482)

        # Card drop shadow
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.card.setGraphicsEffect(shadow)

        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(22, 20, 22, 18)
        self.card_layout.setSpacing(14)

        # Titles and descriptions
        count = len(self.files)
        if self.permanent:
            if count == 1:
                title_text = _("Permanently Delete 1 item")
                desc_text = _("Are you sure you want to permanently delete this item? This action cannot be undone.")
            else:
                title_text = _("Permanently Delete {n} items").format(n=count)
                desc_text = _("Are you sure you want to permanently delete these {n} items? This action cannot be undone.").format(n=count)
        elif self.is_desktop:
            if count == 1:
                title_text = _("Delete 1 Shortcut")
                desc_text = _("Are you sure you want to remove the selected shortcut from the desktop?")
            else:
                title_text = _("Delete {n} Shortcuts").format(n=count)
                desc_text = _("Are you sure you want to remove {n} selected shortcuts from the desktop?").format(n=count)
        else:
            if count == 1:
                title_text = _("Delete 1 item")
                desc_text = _("Are you sure you want to move this item to the trash?")
            else:
                title_text = _("Delete {n} items").format(n=count)
                desc_text = _("Are you sure you want to move these {n} items to the trash?").format(n=count)

        # Header row: Red Badge + Title & Description
        header_row = VitreRow()
        header_row.setSpacing(14)
        header_row.setAlignment(Qt.AlignTop)

        self.icon_badge = QLabel(self.card)
        self.icon_badge.setFixedSize(46, 46)
        self.icon_badge.setAlignment(Qt.AlignCenter)
        self.icon_badge.setStyleSheet("""
            background: rgba(239, 68, 68, 0.16);
            border: 1.2px solid rgba(239, 68, 68, 0.35);
            border-radius: 12px;
        """)
        self.icon_badge.setPixmap(SvgIconHelper.pixmap("trash", "#f87171", 22))
        header_row.addWidget(self.icon_badge, 0, Qt.AlignTop)

        text_col = VitreColumn()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(title_text, self.card)
        self.lbl_title.setObjectName("deleteTitle")
        self.lbl_title.setWordWrap(True)
        text_col.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(desc_text, self.card)
        self.lbl_desc.setObjectName("deleteDesc")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header_row.addLayout(text_col, 1)
        self.card_layout.addLayout(header_row)

        # File preview chips (if files exist)
        if self._norm:
            self.chips_wrap = QFrame(self.card)
            self.chips_wrap.setObjectName("chipsWrap")
            self.chips_wrap.setFixedHeight(58)
            wrap_layout = VitreColumn(self.chips_wrap)
            wrap_layout.setContentsMargins(8, 6, 8, 6)
            wrap_layout.setSpacing(2)

            self.scroll = QScrollArea(self.chips_wrap)
            self.scroll.setObjectName("chipsScroll")
            self.scroll.setWidgetResizable(True)
            self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
            self.scroll.setFrameShape(QFrame.NoFrame)

            container = QWidget()
            container.setStyleSheet("background: transparent;")
            hbox = VitreRow(container)
            hbox.setContentsMargins(2, 2, 2, 2)
            hbox.setSpacing(6)

            for name, path in self._norm:
                chip = QWidget(container)
                chip.setObjectName("fileChip")
                chip.setFixedHeight(32)
                chip_layout = VitreRow(chip)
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
            self.card_layout.addWidget(self.chips_wrap)

        # Footer action buttons row
        footer_row = VitreRow()
        footer_row.setSpacing(10)
        footer_row.addStretch(1)

        self.btn_cancel = VitreButton(_("Cancel"), variant="secondary", size="md", parent=self.card)
        self.btn_cancel.setObjectName("deleteCancelBtn")
        self.btn_cancel.setMinimumWidth(88)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_cancel.setAutoDefault(False)
        footer_row.addWidget(self.btn_cancel)

        del_btn_text = _("Permanently Delete") if self.permanent else _("Delete")
        self.btn_delete = VitreButton(del_btn_text, variant="danger", size="md", parent=self.card)
        self.btn_delete.setObjectName("deleteActionBtn")
        self.btn_delete.setMinimumWidth(110)
        self.btn_delete.setDefault(True)
        self.btn_delete.clicked.connect(self.accept)
        footer_row.addWidget(self.btn_delete)

        self.card_layout.addLayout(footer_row)
        self.main_layout.addWidget(self.card, 0, Qt.AlignCenter)

    def _capture_blurred_backdrop(self):
        blurred = None
        if getattr(self, "_target_parent", None) is not None and hasattr(self._target_parent, "blurred_wallpaper"):
            bw = getattr(self._target_parent, "blurred_wallpaper", None)
            if bw and not bw.isNull():
                blurred = bw
        if blurred is None or blurred.isNull():
            for w in QApplication.topLevelWidgets():
                if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper", None) is not None:
                    bw = w.blurred_wallpaper
                    if bw and not bw.isNull():
                        blurred = bw
                        break
        if blurred is None or blurred.isNull():
            try:
                blurred = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if blurred and not blurred.isNull() and blurred.width() > 0:
            if blurred.size() != self.size():
                _cover = blurred.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                _cx = max(0, (_cover.width() - self.width()) // 2)
                _cy = max(0, (_cover.height() - self.height()) // 2)
                self._blurred_pixmap = _cover.copy(_cx, _cy, self.width(), self.height())
            else:
                self._blurred_pixmap = blurred
        else:
            self._blurred_pixmap = None

    def update_theme(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        text_main = getattr(self.theme, "text", "#0f172a" if is_light else "#ffffff")
        text_sec = getattr(self.theme, "text_secondary", "#475569" if is_light else "#94a3b8")
        chips_bg = "rgba(0,0,0,0.04)" if is_light else "rgba(0,0,0,0.22)"
        chip_bg = "rgba(255,255,255,0.70)" if is_light else "rgba(255,255,255,0.07)"
        chip_border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.10)"
        card_bg = "rgba(255, 255, 255, 0.65)" if is_light else "rgba(15, 23, 42, 0.78)"
        card_border = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.12)"

        self.card.setStyleSheet(f"""
            QFrame#deleteCard {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 14px;
            }}
        """)
        self.lbl_title.setStyleSheet(f"""
            QLabel#deleteTitle {{
                font-size: 15px;
                font-weight: 700;
                color: {text_main};
                background: transparent;
                border: none;
            }}
        """)
        self.lbl_desc.setStyleSheet(f"""
            QLabel#deleteDesc {{
                font-size: 12.5px;
                color: {text_sec};
                background: transparent;
                border: none;
                line-height: 1.4;
            }}
        """)
        if hasattr(self, "chips_wrap"):
            self.chips_wrap.setStyleSheet(f"""
                QFrame#chipsWrap {{
                    background: {chips_bg};
                    border: 1px solid {chip_border};
                    border-radius: 8px;
                }}
                QScrollArea#chipsScroll {{
                    background: transparent;
                    border: none;
                }}
                QWidget#fileChip {{
                    background: {chip_bg};
                    border: 1px solid {chip_border};
                    border-radius: 6px;
                }}
                QLabel#chipName {{
                    color: {text_main};
                    font-size: 12px;
                    font-weight: 500;
                    background: transparent;
                }}
                QLabel#chipSize {{
                    color: {text_sec};
                    font-size: 11px;
                    background: transparent;
                }}
                QScrollBar:horizontal {{
                    height: 4px;
                    background: transparent;
                    margin: 0px 4px;
                    border: none;
                }}
                QScrollBar::handle:horizontal {{
                    background: rgba(148, 163, 184, 0.45);
                    border-radius: 2px;
                    min-width: 20px;
                }}
                QScrollBar::handle:horizontal:hover {{
                    background: rgba(148, 163, 184, 0.75);
                }}
                QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                    width: 0px; height: 0px; border: none; background: none;
                }}
            """)
        if hasattr(self, "btn_cancel"):
            self.btn_cancel.theme = self.theme
        if hasattr(self, "btn_delete"):
            self.btn_delete.theme = self.theme
        self.update()

    def showEvent(self, event):
        if self._target_parent is not None and self._target_parent.isVisible() and self._target_parent.width() > 0:
            self.setGeometry(self._target_parent.rect())
        else:
            screen = (
                (QApplication.screenAt(QCursor.pos()) if QApplication.instance() else None)
                or (QApplication.primaryScreen() if QApplication.instance() else None)
            )
            if screen:
                self.setGeometry(screen.geometry())
            else:
                self.setGeometry(0, 0, 1920, 1080)

        self._capture_blurred_backdrop()
        QDialog.showEvent(self, event)

        # Smooth fade-in animation
        self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
        self._anim.setDuration(160)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

        self.raise_()
        self.setFocus()
        if hasattr(self, "activateWindow"):
            self.activateWindow()

        # If hosted inside Desktop, ask Arvit to push shell overlay so desktop is above external windows
        if self._target_parent is not None and hasattr(self._target_parent, "push_shell_overlay"):
            try:
                from src.vitre_shell.main import OVERLAY_MENU
                self._target_parent.push_shell_overlay("delete-dialog", OVERLAY_MENU)
            except Exception:
                pass

    def done(self, r):
        if self._target_parent is not None and hasattr(self._target_parent, "release_shell_overlay"):
            try:
                self._target_parent.release_shell_overlay("delete-dialog")
            except Exception:
                pass
        super().done(r)

    def hideEvent(self, event):
        if self._target_parent is not None and hasattr(self._target_parent, "release_shell_overlay"):
            try:
                self._target_parent.release_shell_overlay("delete-dialog")
            except Exception:
                pass
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        if watched == self._target_parent and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._target_parent.rect())
            if self._blurred_pixmap:
                self._capture_blurred_backdrop()
        return super().eventFilter(watched, event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setOpacity(self._backdrop_opacity)

        # 1. Background blur from wallpaper/compositor
        if self._blurred_pixmap and not self._blurred_pixmap.isNull():
            painter.drawPixmap(self.rect(), self._blurred_pixmap)

        # 2. Acrylic noise grain overlay (matching shell aesthetics)
        try:
            from src.vitre_shell.core.blur import _generate_noise_pixmap
            noise_pm = _generate_noise_pixmap()
            if noise_pm and not noise_pm.isNull():
                old_comp = painter.compositionMode()
                painter.setCompositionMode(QPainter.CompositionMode_Overlay)
                nw = noise_pm.width()
                nh = noise_pm.height()
                for x in range(0, self.width(), nw):
                    for y in range(0, self.height(), nh):
                        painter.drawPixmap(x, y, noise_pm)
                painter.setCompositionMode(old_comp)
        except Exception:
            pass

        # 3. Translucent frosted glass scrim tint (standardized with shell overlay)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        scrim_color = QColor(255, 255, 255, 80) if is_light else QColor(0, 0, 0, 80)
        painter.fillRect(self.rect(), scrim_color)

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if hasattr(self, "card") and self.card:
            if not self.card.geometry().contains(pos):
                # Click outside the card on the blurred backdrop -> dismiss dialog!
                self.reject()
                event.accept()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        elif event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.accept()
            return
        super().keyPressEvent(event)


class ProtectedFolderDialog(VitreDialog):
    """
    Modern frosted glass warning dialog shown when attempting to delete core system folders
    such as Desktop, Documents, or Downloads. Built with VitreButton and centered lightbox layout.
    """

    def __init__(
        self,
        items: List,
        theme=None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        target_parent = None
        curr = parent
        while curr:
            if hasattr(curr, "window_manager") or hasattr(curr, "shortcuts") or getattr(curr, "objectName", lambda: "")() == "desktop":
                target_parent = curr
                break
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None

        if not target_parent and parent:
            target_parent = parent.window() if hasattr(parent, "window") else parent

        if not target_parent and parent is not None and QApplication.instance():
            for w in QApplication.topLevelWidgets():
                if w.isVisible() and (getattr(w, "objectName", lambda: "")() == "desktop" or hasattr(w, "window_manager") or hasattr(w, "shortcuts")):
                    target_parent = w
                    break

        QDialog.__init__(self, target_parent)
        self.init_element(id or "protected_folder_dialog")
        self._target_parent = target_parent
        self.items = items or []

        # Fallback theme if not passed
        if theme is None and parent is not None:
            theme = getattr(parent, "theme", None)
            if theme is None:
                p_win = parent.window() if hasattr(parent, "window") else None
                theme = getattr(p_win, "theme", None)
        if theme is None and target_parent is not None:
            theme = getattr(target_parent, "theme", None)
        if theme is None:
            try:
                from src.vitre_shell.core.theme import Theme
                from src.vitre_shell.core.config import config
                theme = Theme(config)
            except Exception:
                pass
        self.theme = theme

        if target_parent is not None:
            self.setWindowFlags(
                Qt.WindowType.SubWindow
                | Qt.WindowType.FramelessWindowHint
            )
        else:
            self.setWindowFlags(
                Qt.WindowType.Dialog
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
            )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setModal(True)
        if target_parent is not None:
            try:
                target_parent.installEventFilter(self)
            except Exception:
                pass

        self._backdrop_opacity = 0.0
        self._blurred_pixmap = None
        self._parent_container = None
        self._initial_positioned = True
        self._is_modal = True
        self.icon_name = "shield"

        self._build_ui()
        self.update_theme()

    def get_backdrop_opacity(self) -> float:
        return self._backdrop_opacity

    def set_backdrop_opacity(self, val: float):
        self._backdrop_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    backdrop_opacity = Property(float, get_backdrop_opacity, set_backdrop_opacity)

    def _build_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setAlignment(Qt.AlignCenter)

        self.card = QFrame(self)
        self.card.setObjectName("protectCard")
        self.card.setFixedWidth(482)

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.card.setGraphicsEffect(shadow)

        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(22, 20, 22, 18)
        self.card_layout.setSpacing(14)

        header_row = VitreRow()
        header_row.setSpacing(14)
        header_row.setAlignment(Qt.AlignTop)

        self.icon_badge = QLabel(self.card)
        self.icon_badge.setFixedSize(46, 46)
        self.icon_badge.setAlignment(Qt.AlignCenter)
        self.icon_badge.setStyleSheet("""
            background: rgba(245, 158, 11, 0.16);
            border: 1.2px solid rgba(245, 158, 11, 0.35);
            border-radius: 12px;
        """)
        self.icon_badge.setPixmap(SvgIconHelper.pixmap("shield", "#f59e0b", 24))
        header_row.addWidget(self.icon_badge, 0, Qt.AlignTop)

        text_col = VitreColumn()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(_("Protected System Folder"), self.card)
        self.lbl_title.setObjectName("protectTitle")
        self.lbl_title.setWordWrap(True)
        text_col.addWidget(self.lbl_title)

        names = [getattr(it, "name", str(it)) for it in self.items]
        folder_names_str = ", ".join(f"'{n}'" for n in names) if names else _("this folder")
        self.lbl_desc = QLabel(
            _("Cannot delete {folder}: core system folders are protected to prevent accidental data loss.").format(folder=folder_names_str),
            self.card
        )
        self.lbl_desc.setObjectName("protectDesc")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header_row.addLayout(text_col, 1)
        self.card_layout.addLayout(header_row)

        # Informational explanation card
        self.info_box = QFrame(self.card)
        self.info_box.setObjectName("protectInfoBox")
        info_layout = VitreRow(self.info_box)
        info_layout.setContentsMargins(10, 8, 10, 8)
        info_layout.setSpacing(8)

        info_icon = QLabel(self.info_box)
        info_icon.setFixedSize(16, 16)
        info_icon.setPixmap(SvgIconHelper.pixmap("info", "#38bdf8", 16))
        info_layout.addWidget(info_icon, 0, Qt.AlignTop)

        info_lbl = QLabel(
            _("To preserve system stability and data safety, core user directories such as Desktop, Documents, and Downloads cannot be deleted or moved to Trash."),
            self.info_box
        )
        info_lbl.setObjectName("protectInfoText")
        info_lbl.setWordWrap(True)
        info_layout.addWidget(info_lbl, 1)
        self.card_layout.addWidget(self.info_box)

        # Footer button
        footer_row = VitreRow()
        footer_row.addStretch(1)

        self.btn_ok = VitreButton(_("Understood"), variant="primary", size="md", parent=self.card)
        self.btn_ok.setObjectName("protectOkBtn")
        self.btn_ok.setMinimumWidth(110)
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self.accept)
        footer_row.addWidget(self.btn_ok)

        self.card_layout.addLayout(footer_row)
        self.main_layout.addWidget(self.card, 0, Qt.AlignCenter)

    def _capture_blurred_backdrop(self):
        blurred = None
        if getattr(self, "_target_parent", None) is not None and hasattr(self._target_parent, "blurred_wallpaper"):
            bw = getattr(self._target_parent, "blurred_wallpaper", None)
            if bw and not bw.isNull():
                blurred = bw
        if blurred is None or blurred.isNull():
            for w in QApplication.topLevelWidgets():
                if hasattr(w, "blurred_wallpaper") and getattr(w, "blurred_wallpaper", None) is not None:
                    bw = w.blurred_wallpaper
                    if bw and not bw.isNull():
                        blurred = bw
                        break
        if blurred is None or blurred.isNull():
            try:
                blurred = SharedBlurProvider.get_blurred_pixmap()
            except Exception:
                pass

        if blurred and not blurred.isNull() and blurred.width() > 0:
            if blurred.size() != self.size():
                _cover = blurred.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                _cx = max(0, (_cover.width() - self.width()) // 2)
                _cy = max(0, (_cover.height() - self.height()) // 2)
                self._blurred_pixmap = _cover.copy(_cx, _cy, self.width(), self.height())
            else:
                self._blurred_pixmap = blurred
        else:
            self._blurred_pixmap = None

    def update_theme(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        text_main = getattr(self.theme, "text", "#0f172a" if is_light else "#ffffff")
        text_sec = getattr(self.theme, "text_secondary", "#475569" if is_light else "#94a3b8")
        info_bg = "rgba(0,0,0,0.04)" if is_light else "rgba(0,0,0,0.20)"
        info_border = "rgba(245, 158, 11, 0.20)"
        card_bg = "rgba(255, 255, 255, 0.65)" if is_light else "rgba(15, 23, 42, 0.78)"
        card_border = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.12)"

        self.card.setStyleSheet(f"""
            QFrame#protectCard {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 14px;
            }}
        """)
        self.lbl_title.setStyleSheet(f"""
            QLabel#protectTitle {{
                font-size: 15px;
                font-weight: 700;
                color: {text_main};
                background: transparent;
                border: none;
            }}
        """)
        self.lbl_desc.setStyleSheet(f"""
            QLabel#protectDesc {{
                font-size: 12.5px;
                color: {text_sec};
                background: transparent;
                border: none;
                line-height: 1.4;
            }}
        """)
        if hasattr(self, "info_box"):
            self.info_box.setStyleSheet(f"""
                QFrame#protectInfoBox {{
                    background: {info_bg};
                    border: 1px solid {info_border};
                    border-radius: 8px;
                }}
                QLabel#protectInfoText {{
                    color: {text_sec};
                    font-size: 11.5px;
                    line-height: 1.4;
                    background: transparent;
                }}
            """)
        if hasattr(self, "btn_ok"):
            self.btn_ok.theme = self.theme
        self.update()

    def showEvent(self, event):
        if self._target_parent is not None and self._target_parent.isVisible() and self._target_parent.width() > 0:
            self.setGeometry(self._target_parent.rect())
        else:
            screen = (
                (QApplication.screenAt(QCursor.pos()) if QApplication.instance() else None)
                or (QApplication.primaryScreen() if QApplication.instance() else None)
            )
            if screen:
                self.setGeometry(screen.geometry())
            else:
                self.setGeometry(0, 0, 1920, 1080)

        self._capture_blurred_backdrop()
        QDialog.showEvent(self, event)

        self._anim = QPropertyAnimation(self, b"backdrop_opacity", self)
        self._anim.setDuration(160)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

        self.raise_()
        self.setFocus()
        if hasattr(self, "activateWindow"):
            self.activateWindow()

        if self._target_parent is not None and hasattr(self._target_parent, "push_shell_overlay"):
            try:
                from src.vitre_shell.main import OVERLAY_MENU
                self._target_parent.push_shell_overlay("protected-dialog", OVERLAY_MENU)
            except Exception:
                pass

    def done(self, r):
        if self._target_parent is not None and hasattr(self._target_parent, "release_shell_overlay"):
            try:
                self._target_parent.release_shell_overlay("protected-dialog")
            except Exception:
                pass
        super().done(r)

    def hideEvent(self, event):
        if self._target_parent is not None and hasattr(self._target_parent, "release_shell_overlay"):
            try:
                self._target_parent.release_shell_overlay("protected-dialog")
            except Exception:
                pass
        super().hideEvent(event)

    def eventFilter(self, watched, event):
        if watched == self._target_parent and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._target_parent.rect())
            if self._blurred_pixmap:
                self._capture_blurred_backdrop()
        return super().eventFilter(watched, event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setOpacity(self._backdrop_opacity)

        if self._blurred_pixmap and not self._blurred_pixmap.isNull():
            painter.drawPixmap(self.rect(), self._blurred_pixmap)

        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        scrim_color = QColor(255, 255, 255, 80) if is_light else QColor(0, 0, 0, 80)
        painter.fillRect(self.rect(), scrim_color)

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        if hasattr(self, "card") and self.card:
            if not self.card.geometry().contains(pos):
                self.reject()
                event.accept()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.accept()
            return
        super().keyPressEvent(event)


# Lazy-load other dialogs without triggering circular import on module import
def __getattr__(name):
    if name in ("AdminAuthDialog", "AppActionConfirmDialog", "OpenWithDialog"):
        from src.vitre_files.dialogs import (
            AdminAuthDialog as _AdminAuthDialog,
            AppActionConfirmDialog as _AppActionConfirmDialog,
            OpenWithDialog as _OpenWithDialog,
        )
        registry = {
            "AdminAuthDialog": _AdminAuthDialog,
            "AppActionConfirmDialog": _AppActionConfirmDialog,
            "OpenWithDialog": _OpenWithDialog,
        }
        return registry[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# Aliases
VitreDeleteConfirmDialog = DeleteConfirmDialog
VitreProtectedFolderDialog = ProtectedFolderDialog

__all__ = [
    "DeleteConfirmDialog",
    "VitreDeleteConfirmDialog",
    "ProtectedFolderDialog",
    "VitreProtectedFolderDialog",
    "AdminAuthDialog",
    "AppActionConfirmDialog",
    "OpenWithDialog",
]
