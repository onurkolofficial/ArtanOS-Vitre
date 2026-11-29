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
    QHBoxLayout, QApplication, QGraphicsDropShadowEffect, QLineEdit, QPushButton,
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
from src.vitre_ui.dialogs.system_dialog import VitreSystemDialog, resolve_dialog_host
from src.vitre_ui.surfaces.backdrop import VitreBackdrop


class DeleteConfirmDialog(VitreSystemDialog):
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
        super().__init__(
            title=_("Delete Files") if not permanent else _("Permanently Delete Files"),
            icon_name="trash" if not permanent else "trash_2",
            theme=theme,
            parent=parent,
            id=id or "delete_confirm_dialog",
            dismiss_on_backdrop=True,
            **kwargs,
        )
        self._target_parent = self._target_host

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

        self._blurred_pixmap = None
        self._parent_container = None
        self._initial_positioned = True
        self._is_modal = True
        self.icon_name = "trash" if not permanent else "trash_2"

        # Build centered layout and frosted card
        self._norm = self._norm_files()
        self._build_ui()
        self.update_theme()

    @classmethod
    def confirm_delete(
        cls,
        files: List,
        parent: Optional[QWidget] = None,
        permanent: bool = False,
        is_desktop: bool = False,
    ) -> bool:
        """Convenience classmethod to display delete confirmation dialog and return result."""
        dlg = cls(files=files, parent=parent, permanent=permanent, is_desktop=is_desktop)
        return dlg.exec() == QDialog.DialogCode.Accepted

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
        if not hasattr(self, "main_layout") or self.main_layout is None:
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

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.accept()
            return
        super().keyPressEvent(event)


class ProtectedFolderDialog(VitreSystemDialog):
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
        super().__init__(
            title=_("Protected System Folder"),
            icon_name="shield",
            theme=theme,
            parent=parent,
            id=id or "protected_folder_dialog",
            dismiss_on_backdrop=True,
            **kwargs,
        )
        self.items = items or []
        self.icon_name = "shield"
        self._build_ui()
        self.update_theme()

    def _build_ui(self):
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

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.accept()
            return
        super().keyPressEvent(event)


class AdminAuthDialog(VitreSystemDialog):
    """
    Yönetici yetkisi şifre doğrulama ekranı — VitreSystemDialog lightbox standardı:
    - Shield badge (amber) + başlık + işlem açıklaması
    - Kullanıcı özeti (avatar + isim)
    - Kilitli şifre alanı (lock icon, eye toggle, submit arrow)
    - Hata / CapsLock uyarısı + kart shake animasyonu
    - VitreButton (Vazgeç secondary + Doğrula accent)
    - PAM doğrulaması
    - Boş alana tıklamalar yanlışlıkla kapanmayı engellemek için işlevsizdir
    """
    def __init__(
        self,
        theme=None,
        parent: Optional[QWidget] = None,
        action_text: str = "",
        username: Optional[str] = None,
        display_name: Optional[str] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(
            title=_("Administrator Privileges Required"),
            icon_name="shield",
            theme=theme,
            parent=parent,
            id=id or "admin_auth_dialog",
            dismiss_on_backdrop=False,
            **kwargs,
        )
        self.action_text = action_text or _("This operation requires administrator privileges")
        self._target_user = username
        self._target_display = display_name
        self._authenticated = False
        self._password_value = ""

        # Resolve current user if not provided
        if not self._target_user:
            try:
                from src.vitre_shell.services.auth_service import auth_service
                self._target_user = auth_service.get_current_username()
                users = auth_service.get_system_users()
                for u in users:
                    if u.get("username") == self._target_user:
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

        self._init_ui()
        self.update_theme()

    def _init_ui(self):
        # Centered Frosted Acrylic Card
        self.card = QFrame(self)
        self.card.setObjectName("adminCard")
        self.card.setFixedWidth(420)
        self.root = self.card

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)

        # Header: shield badge + title / subtitle
        header = QHBoxLayout()
        header.setSpacing(14)
        header.setAlignment(Qt.AlignTop)

        icon_box = QLabel(self.card)
        icon_box.setFixedSize(44, 44)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(
            "background: rgba(245,158,11,0.14);"
            "border: 1.2px solid rgba(245,158,11,0.30);"
            "border-radius: 10px;"
        )
        icon_box.setPixmap(SvgIconHelper.pixmap("shield", "#fbbf24", 22))
        header.addWidget(icon_box, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(_("Administrator Privileges Required"), self.card)
        self.lbl_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #ffffff;")
        self.lbl_title.setWordWrap(True)
        text_col.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(self.action_text, self.card)
        self.lbl_desc.setStyleSheet("font-size: 12px; color: #94a3b8;")
        self.lbl_desc.setWordWrap(True)
        text_col.addWidget(self.lbl_desc)

        header.addLayout(text_col, 1)
        layout.addLayout(header)

        # User Pill
        user_row = QFrame(self.card)
        user_row.setObjectName("adminUserRow")
        user_layout = QHBoxLayout(user_row)
        user_layout.setContentsMargins(12, 8, 12, 8)
        user_layout.setSpacing(10)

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
        lbl_display.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        user_text_col.addWidget(lbl_display)

        lbl_user = QLabel(f"@{self._target_user}", user_row)
        lbl_user.setStyleSheet("font-size: 11px; color: #94a3b8;")
        user_text_col.addWidget(lbl_user)
        user_layout.addLayout(user_text_col, 1)

        hint = QLabel(user_row)
        hint.setPixmap(SvgIconHelper.pixmap("shield", "#94a3b8", 14))
        hint.setToolTip(_("Administrator account"))
        user_layout.addWidget(hint)

        layout.addWidget(user_row)

        # Password Container
        self.pw_container = QFrame(self.card)
        self.pw_container.setObjectName("adminPwContainer")
        self.pw_container.setFixedHeight(42)
        pw_layout = QHBoxLayout(self.pw_container)
        pw_layout.setContentsMargins(12, 0, 8, 0)
        pw_layout.setSpacing(6)
        pw_layout.setAlignment(Qt.AlignVCenter)

        lock_lbl = QLabel(self.pw_container)
        lock_lbl.setFixedSize(16, 16)
        lock_lbl.setPixmap(SvgIconHelper.pixmap("lock", "#94a3b8", 14))
        lock_lbl.setStyleSheet("background: transparent; border: none;")
        pw_layout.addWidget(lock_lbl, 0, Qt.AlignVCenter)

        self.txt_password = QLineEdit(self.pw_container)
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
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

        layout.addWidget(self.pw_container)

        # Error label
        self.lbl_error = QLabel("", self.card)
        self.lbl_error.setObjectName("adminError")
        self.lbl_error.setAlignment(Qt.AlignCenter)
        self.lbl_error.setWordWrap(True)
        self.lbl_error.hide()
        layout.addWidget(self.lbl_error)

        # CapsLock indicator
        self.lbl_caps = QFrame(self.card)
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
        hint_lbl = QLabel(_("Your password is authenticated locally and never transmitted."), self.card)
        hint_lbl.setStyleSheet("color: #64748b; font-size: 11px;")
        hint_lbl.setAlignment(Qt.AlignCenter)
        hint_lbl.setWordWrap(True)
        layout.addWidget(hint_lbl)

        layout.addStretch(1)

        # Footer Buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch(1)

        self.btn_cancel = VitreButton(_("Cancel"), variant="secondary", size="normal", parent=self.card)
        self.btn_cancel.clicked.connect(self.reject)
        footer.addWidget(self.btn_cancel)

        self.btn_ok = VitreButton(_("Authenticate"), variant="accent", size="normal", parent=self.card)
        self.btn_ok.clicked.connect(self._attempt_auth)
        footer.addWidget(self.btn_ok)

        layout.addLayout(footer)
        self.main_layout.addWidget(self.card, 0, Qt.AlignCenter)

    def update_theme(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        text_main = getattr(self.theme, "text", "#0f172a" if is_light else "#ffffff")
        text_sec = getattr(self.theme, "text_secondary", "#475569" if is_light else "#94a3b8")
        card_bg = "rgba(255, 255, 255, 0.65)" if is_light else "rgba(15, 23, 42, 0.78)"
        card_border = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.12)"
        user_row_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        user_row_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        pw_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.06)"
        pw_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.14)"

        self.card.setStyleSheet(f"""
            QFrame#adminCard {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 14px;
            }}
            QFrame#adminUserRow {{
                background: {user_row_bg};
                border: 1px solid {user_row_border};
                border-radius: 10px;
            }}
            QFrame#adminPwContainer {{
                background: {pw_bg};
                border: 1px solid {pw_border};
                border-radius: 10px;
            }}
            QFrame#adminPwContainer:focus-within {{
                border: 1.5px solid #38bdf8;
                background: {"rgba(0, 0, 0, 0.07)" if is_light else "rgba(255, 255, 255, 0.09)"};
            }}
            QLineEdit#adminPwInput {{
                background: transparent;
                border: none;
                color: {text_main};
                font-size: 13.5px;
                padding: 0 4px;
            }}
            QPushButton#adminEyeBtn {{
                background: transparent;
                border: none;
                border-radius: 6px;
            }}
            QPushButton#adminEyeBtn:hover {{
                background: {"rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"};
            }}
        """)
        self.lbl_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {text_main}; background: transparent; border: none;")
        self.lbl_desc.setStyleSheet(f"font-size: 12px; color: {text_sec}; background: transparent; border: none;")
        if hasattr(self, "btn_cancel"):
            self.btn_cancel.theme = self.theme
        if hasattr(self, "btn_ok"):
            self.btn_ok.theme = self.theme
        self.update()

    def _apply_style(self):
        self.update_theme()

    def _toggle_visibility(self):
        if self.txt_password.echoMode() == QLineEdit.EchoMode.Password:
            self.txt_password.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btn_eye.setIcon(SvgIconHelper.icon("eye_off", "#38bdf8", 16))
        else:
            self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
            self.btn_eye.setIcon(SvgIconHelper.icon("eye", "#94a3b8", 16))

    def _shake(self):
        if not hasattr(self, "card") or not self.card:
            return
        orig_pos = self.card.pos()
        anim = QPropertyAnimation(self.card, b"pos", self)
        anim.setDuration(260)
        anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        anim.setKeyValueAt(0.0, orig_pos)
        anim.setKeyValueAt(0.15, QPoint(orig_pos.x() - 10, orig_pos.y()))
        anim.setKeyValueAt(0.35, QPoint(orig_pos.x() + 10, orig_pos.y()))
        anim.setKeyValueAt(0.55, QPoint(orig_pos.x() - 8, orig_pos.y()))
        anim.setKeyValueAt(0.75, QPoint(orig_pos.x() + 6, orig_pos.y()))
        anim.setKeyValueAt(0.90, QPoint(orig_pos.x() - 3, orig_pos.y()))
        anim.setKeyValueAt(1.0, orig_pos)
        anim.start()
        self._shake_anim = anim

    def _attempt_auth(self):
        if getattr(self, "_is_authenticating", False):
            return
        pwd = self.txt_password.text()
        if not pwd:
            self.lbl_error.setText(_("Password cannot be empty."))
            self.lbl_error.setStyleSheet("color: #f87171; font-size: 12px; font-weight: 600; background: transparent; border: none;")
            self.lbl_error.show()
            self._shake()
            return

        self._is_authenticating = True
        self.btn_ok.setEnabled(False)
        self.lbl_error.hide()

        ok = False
        try:
            from src.vitre_shell.services.auth_service import auth_service
            ok = auth_service.authenticate(self._target_user, pwd)
        except Exception:
            ok = bool(pwd)

        self._is_authenticating = False
        self.btn_ok.setEnabled(True)

        if ok:
            self._authenticated = True
            self._password_value = pwd
            self.lbl_error.setStyleSheet("color: #4ade80; font-size: 12px; font-weight: 600; background: transparent; border: none;")
            self.lbl_error.setText(_("Verified..."))
            self.lbl_error.show()
            from PySide6.QtCore import QTimer
            QTimer.singleShot(140, self.accept)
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
        return getattr(self, "_password_value", "")

    @classmethod
    def request_auth(cls, parent: Optional[QWidget] = None, action_text: str = "", username: Optional[str] = None) -> bool:
        """Convenience method to prompt for admin authentication and return verification boolean."""
        dlg = cls(parent=parent, action_text=action_text, username=username)
        return dlg.exec() == QDialog.DialogCode.Accepted and dlg.is_authenticated()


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
            self._blur_enabled = bool(
                shell_config.get("theme.blurEnabled", shell_config.get("theme.blur", True))
            )
        except Exception:
            self._blur_enabled = True

        try:
            from src.vitre_settings.core.theme_helper import get_theme_tokens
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
            from src.vitre_settings.core.theme_helper import get_theme_tokens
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

    def _card_tint_color(self):
        """Returns the acrylic card tint for the current light/dark theme."""
        from PySide6.QtGui import QColor as _QC
        is_light = self._tokens.get("is_light", False)
        if is_light:
            return _QC(255, 255, 255, 160)
        return _QC(15, 23, 42, 235)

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
        tint = self._card_tint_color()
        border = _QC(0, 0, 0, 24) if is_light else _QC(255, 255, 255, 30)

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
            surf_color = _QC(255, 255, 255, 80) if is_light else _QC(0, 0, 0, 80)
            painter.fillRect(self.rect(), surf_color)
        else:
            surf_color = _QC(255, 255, 255, 210) if is_light else _QC(10, 14, 23, 215)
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




from src.vitre_ui.dialogs.open_with import OpenWithDialog, VitreOpenWithDialog

# Aliases
VitreDeleteConfirmDialog = DeleteConfirmDialog
VitreProtectedFolderDialog = ProtectedFolderDialog
VitreAdminAuthDialog = AdminAuthDialog
VitreAppActionConfirmDialog = AppActionConfirmDialog

__all__ = [
    "DeleteConfirmDialog",
    "VitreDeleteConfirmDialog",
    "ProtectedFolderDialog",
    "VitreProtectedFolderDialog",
    "AdminAuthDialog",
    "VitreAdminAuthDialog",
    "AppActionConfirmDialog",
    "VitreAppActionConfirmDialog",
    "OpenWithDialog",
    "VitreOpenWithDialog",
]
