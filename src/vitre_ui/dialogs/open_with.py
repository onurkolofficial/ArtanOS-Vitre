# -*- coding: utf-8 -*-
"""
Vitre UI - OpenWithDialog (VitreOpenWithDialog)
Frosted glass application chooser system dialog for Artan Linux.
Allows users to pick an installed application, type custom execution commands,
and optionally remember associations for file types.
Integrated with VitreSystemDialog framework for universal host compatibility.
"""

from __future__ import annotations
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Optional, List, Dict, Any, Union

from PySide6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QCheckBox, QScrollArea, QFrame, QApplication,
    QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QSize, QPoint, QRect, QRectF, QPropertyAnimation, QEasingCurve,
    Property, QEvent
)
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QIcon, QPixmap, QCursor
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.theme import VitreTheme, VitrePalette, theme as current_theme
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.dialogs.properties import format_file_size
from src.vitre_ui.dialogs.system_dialog import VitreSystemDialog


class OpenWithDialog(VitreSystemDialog):
    """
    Frosted glass 'Open With / Choose Application' System Dialog.
    Features:
    - Fullscreen/parent lightbox overlay with wallpaper blur & acrylic noise grain via VitreBackdrop
    - Badged header with icon + 'Open With...'
    - Filename, detected MIME / extension info, and size
    - Real-time search/filter input to quickly find any installed application
    - Scrollable list of installed system applications (with icons, titles, categories)
    - Custom command section: allows entering custom command (e.g. 'nano %f', 'python3', 'vlc')
    - 'Always use this application for this file type' checkbox option
    - Action buttons: Cancel (ghost/secondary VitreButton) + Open (accent VitreButton)
    - Double click on any app opens immediately
    - Dismissable on empty space/backdrop click and ESC key
    """

    def __init__(
        self,
        file_path: Union[Path, str, Any],
        theme=None,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(
            title=_("Open With..."),
            icon_name="grid",
            theme=theme,
            parent=parent,
            id=id or "open_with_dialog",
            dismiss_on_backdrop=True,
            **kwargs,
        )
        if hasattr(file_path, "path"):
            self.file_path = Path(file_path.path)
        else:
            self.file_path = Path(file_path)

        self._all_apps: List[Dict[str, Any]] = []
        self._app_items: List[QWidget] = []
        self._selected_app: Optional[Dict[str, Any]] = None
        self._chosen_command: str = ""

        self._load_system_apps()
        self._init_ui()
        self.update_theme()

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
            {"id": "vitre-notepad", "name": _("Vitre Notepad"), "exec": "vitre-notepad %f", "icon": "notepad", "comment": _("Text Editor"), "category_key": "Utilities"},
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

        unique_apps.sort(key=lambda x: x.get("name", "").lower())
        self._all_apps = unique_apps

    def _init_ui(self):
        # 1. Centered Frosted Acrylic Card
        self.card = QFrame(self)
        self.card.setObjectName("openWithCard")
        self.card.setFixedSize(540, 580)

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(36)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.card.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        # 2. Header: Badge Icon + Title / Subtitle
        header = QHBoxLayout()
        header.setSpacing(14)
        header.setAlignment(Qt.AlignTop)

        icon_box = QLabel(self.card)
        icon_box.setFixedSize(46, 46)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(
            "background: rgba(14,165,233,0.14);"
            "border: 1.2px solid rgba(14,165,233,0.32);"
            "border-radius: 12px;"
        )
        icon_box.setPixmap(SvgIconHelper.pixmap("grid", "#38bdf8", 22))
        header.addWidget(icon_box, 0, Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        text_col.setContentsMargins(0, 0, 0, 0)

        self.lbl_title = QLabel(_("Open With..."), self.card)
        self.lbl_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #ffffff;")
        text_col.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(_("Choose an application to open this file"), self.card)
        self.lbl_desc.setStyleSheet("font-size: 12px; color: #94a3b8;")
        text_col.addWidget(self.lbl_desc)

        header.addLayout(text_col, 1)
        layout.addLayout(header)

        # 3. File Preview Chip
        file_chip = QFrame(self.card)
        file_chip.setObjectName("openWithFileChip")
        chip_layout = QHBoxLayout(file_chip)
        chip_layout.setContentsMargins(12, 8, 12, 8)
        chip_layout.setSpacing(10)

        # File icon
        file_icon_lbl = QLabel(file_chip)
        file_icon_lbl.setFixedSize(28, 28)
        file_icon_lbl.setAlignment(Qt.AlignCenter)
        ext = self.file_path.suffix.lower().lstrip(".")
        f_icon_name = "file_code" if ext in ("py", "js", "html", "css", "json", "c", "cpp") else (
            "file_image" if ext in ("png", "jpg", "jpeg", "svg", "gif") else "file_text"
        )
        file_icon_lbl.setPixmap(SvgIconHelper.pixmap(f_icon_name, "#38bdf8", 20))
        chip_layout.addWidget(file_icon_lbl)

        # File details
        file_details = QVBoxLayout()
        file_details.setSpacing(2)
        lbl_fname = QLabel(self.file_path.name or _("Selected File"), file_chip)
        lbl_fname.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        file_details.addWidget(lbl_fname)

        f_size_str = ""
        try:
            if self.file_path.exists():
                f_size_str = format_file_size(self.file_path.stat().st_size)
        except Exception:
            pass
        ext_str = f".{ext}" if ext else _("File")
        sub_info = f"{ext_str} · {f_size_str}" if f_size_str else ext_str
        lbl_fsub = QLabel(sub_info, file_chip)
        lbl_fsub.setStyleSheet("font-size: 11px; color: #94a3b8;")
        file_details.addWidget(lbl_fsub)

        chip_layout.addLayout(file_details, 1)
        layout.addWidget(file_chip)

        # 4. Search Filter Input
        self.search_input = QLineEdit(self.card)
        self.search_input.setObjectName("openWithSearch")
        self.search_input.setFixedHeight(36)
        self.search_input.setPlaceholderText(_("Search applications..."))
        self.search_input.textChanged.connect(self._filter_apps)
        layout.addWidget(self.search_input)

        # 5. Apps Scroll Area
        self.scroll = QScrollArea(self.card)
        self.scroll.setObjectName("openWithScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFixedHeight(210)

        self.apps_container = QWidget()
        self.apps_container.setObjectName("openWithAppsContainer")
        self.apps_layout = QVBoxLayout(self.apps_container)
        self.apps_layout.setContentsMargins(4, 4, 4, 4)
        self.apps_layout.setSpacing(4)
        self.apps_layout.setAlignment(Qt.AlignTop)

        self._populate_app_items(self._all_apps)
        self.scroll.setWidget(self.apps_container)
        layout.addWidget(self.scroll)

        # 6. Custom Command Section
        cmd_box = QHBoxLayout()
        cmd_box.setSpacing(8)
        self.cmd_input = QLineEdit(self.card)
        self.cmd_input.setObjectName("openWithCmdInput")
        self.cmd_input.setFixedHeight(34)
        self.cmd_input.setPlaceholderText(_("Or enter custom command (e.g. gimp %f, vlc %f)..."))
        self.cmd_input.textChanged.connect(self._on_cmd_changed)
        cmd_box.addWidget(self.cmd_input)
        layout.addLayout(cmd_box)

        # 7. Remember association checkbox
        self.chk_always = QCheckBox(_("Always use this application for this file type"), self.card)
        self.chk_always.setObjectName("openWithAlwaysChk")
        self.chk_always.setCursor(Qt.PointingHandCursor)
        layout.addWidget(self.chk_always)

        layout.addStretch(1)

        # 8. Action Buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch(1)

        self.btn_cancel = VitreButton(_("Cancel"), variant="secondary", size="normal", parent=self.card)
        self.btn_cancel.clicked.connect(self.reject)
        footer.addWidget(self.btn_cancel)

        self.btn_ok = VitreButton(_("Open"), variant="accent", size="normal", parent=self.card)
        self.btn_ok.setEnabled(False)
        self.btn_ok.clicked.connect(self._on_accept)
        footer.addWidget(self.btn_ok)

        layout.addLayout(footer)
        self.main_layout.addWidget(self.card, 0, Qt.AlignCenter)

    def _populate_app_items(self, apps: List[Dict[str, Any]]):
        # Clear existing
        while self.apps_layout.count():
            item = self.apps_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._app_items.clear()

        if not apps:
            empty_lbl = QLabel(_("No applications found"), self.apps_container)
            empty_lbl.setAlignment(Qt.AlignCenter)
            empty_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; padding: 20px;")
            self.apps_layout.addWidget(empty_lbl)
            return

        for app in apps:
            item_w = self._build_app_item(app)
            self.apps_layout.addWidget(item_w)
            self._app_items.append(item_w)

    def _build_app_item(self, app: dict) -> QWidget:
        w = QFrame(self.apps_container)
        w.setObjectName("openWithAppItem")
        w.setFixedHeight(48)
        w.setCursor(Qt.PointingHandCursor)
        w.setProperty("selected", False)
        w.app_data = app

        row = QHBoxLayout(w)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(12)

        icon_lbl = QLabel(w)
        icon_lbl.setFixedSize(30, 30)
        icon_lbl.setAlignment(Qt.AlignCenter)
        app_icon = app.get("icon", "application-x-executable")
        icon_lbl.setPixmap(SvgIconHelper.pixmap(app_icon, "#38bdf8", 22))
        row.addWidget(icon_lbl)

        info_col = QVBoxLayout()
        info_col.setSpacing(1)
        name_lbl = QLabel(app.get("name", ""), w)
        name_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        info_col.addWidget(name_lbl)

        desc = app.get("comment", "") or app.get("category_key", "")
        if desc:
            desc_lbl = QLabel(desc, w)
            desc_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
            info_col.addWidget(desc_lbl)
        row.addLayout(info_col, 1)

        def _on_mouse_press(e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._select_app(app, w)
                e.accept()

        def _on_double_click(e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._select_app(app, w)
                self._on_accept()
                e.accept()

        w.mousePressEvent = _on_mouse_press
        w.mouseDoubleClickEvent = _on_double_click
        return w

    def _select_app(self, app: dict, item_widget: QWidget):
        self._selected_app = app
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        unsel_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.04)"
        unsel_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.06)"
        hover_bg = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"

        for iw in self._app_items:
            is_cur = (iw is item_widget)
            iw.setProperty("selected", is_cur)
            iw.setStyleSheet(
                "QFrame#openWithAppItem {"
                "background: rgba(56,189,248,0.20);"
                "border: 1.2px solid rgba(56,189,248,0.55);"
                "border-radius: 8px;"
                "}" if is_cur else
                f"QFrame#openWithAppItem {{"
                f"background: {unsel_bg};"
                f"border: 1px solid {unsel_border};"
                f"border-radius: 8px;"
                f"}}"
                f"QFrame#openWithAppItem:hover {{"
                f"background: {hover_bg};"
                f"}}"
            )
        self.cmd_input.clear()
        self.btn_ok.setEnabled(True)

    def _filter_apps(self, query: str):
        q = (query or "").strip().lower()
        if not q:
            self._populate_app_items(self._all_apps)
            return
        filtered = [
            a for a in self._all_apps
            if q in a.get("name", "").lower()
            or q in a.get("comment", "").lower()
            or q in a.get("exec", "").lower()
        ]
        self._populate_app_items(filtered)

    def _on_cmd_changed(self, text: str):
        val = (text or "").strip()
        if val:
            self._selected_app = None
            for iw in self._app_items:
                iw.setProperty("selected", False)
                iw.setStyleSheet(
                    "QFrame#openWithAppItem {"
                    "background: rgba(255,255,255,0.03);"
                    "border: 1px solid rgba(255,255,255,0.06);"
                    "border-radius: 8px;"
                    "}"
                    "QFrame#openWithAppItem:hover {"
                    "background: rgba(255,255,255,0.08);"
                    "}"
                )
            self.btn_ok.setEnabled(True)
        else:
            self.btn_ok.setEnabled(bool(self._selected_app))

    def update_theme(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        text_main = getattr(self.theme, "text", "#0f172a" if is_light else "#ffffff")
        text_sec = getattr(self.theme, "text_secondary", "#475569" if is_light else "#94a3b8")
        card_bg = "rgba(255, 255, 255, 0.65)" if is_light else "rgba(15, 23, 42, 0.78)"
        card_border = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.12)"
        chip_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.05)"
        chip_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        input_bg = "rgba(0, 0, 0, 0.04)" if is_light else "rgba(255, 255, 255, 0.06)"
        input_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"

        self.card.setStyleSheet(f"""
            QFrame#openWithCard {{
                background: {card_bg};
                border: 1px solid {card_border};
                border-radius: 14px;
            }}
            QFrame#openWithFileChip {{
                background: {chip_bg};
                border: 1px solid {chip_border};
                border-radius: 10px;
            }}
            QLineEdit#openWithSearch, QLineEdit#openWithCmdInput {{
                background: {input_bg};
                border: 1px solid {input_border};
                border-radius: 8px;
                color: {text_main};
                padding: 0 10px;
                font-size: 13px;
            }}
            QLineEdit#openWithSearch:focus, QLineEdit#openWithCmdInput:focus {{
                border: 1px solid #38bdf8;
                background: {"rgba(0, 0, 0, 0.07)" if is_light else "rgba(255, 255, 255, 0.09)"};
            }}
            QScrollArea#openWithScroll {{
                background: transparent;
                border: 1px solid {chip_border};
                border-radius: 10px;
            }}
            QWidget#openWithAppsContainer {{
                background: transparent;
            }}
            QFrame#openWithAppItem {{
                background: {chip_bg};
                border: 1px solid {chip_border};
                border-radius: 8px;
            }}
            QFrame#openWithAppItem:hover {{
                background: {"rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"};
            }}
            QCheckBox#openWithAlwaysChk {{
                color: {text_sec};
                font-size: 12px;
                spacing: 8px;
            }}
            QCheckBox#openWithAlwaysChk:checked {{
                color: {text_main};
            }}
        """)
        self.lbl_title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {text_main}; background: transparent; border: none;")
        self.lbl_desc.setStyleSheet(f"font-size: 12px; color: {text_sec}; background: transparent; border: none;")
        if hasattr(self, "btn_cancel"):
            self.btn_cancel.theme = self.theme
        if hasattr(self, "btn_ok"):
            self.btn_ok.theme = self.theme
        self.update()

    def _apply_style(self):
        self.update_theme()

    def get_command(self) -> str:
        """Returns executable command string formatted for execution."""
        custom_cmd = self.cmd_input.text().strip()
        p_str = str(self.file_path.resolve())
        if custom_cmd:
            if "%f" in custom_cmd or "%F" in custom_cmd or "%u" in custom_cmd or "%U" in custom_cmd:
                cmd = custom_cmd.replace("%f", f'"{p_str}"').replace("%F", f'"{p_str}"').replace("%u", f'"{p_str}"').replace("%U", f'"{p_str}"')
            else:
                cmd = f'{custom_cmd} "{p_str}"'
            return cmd
        if self._selected_app:
            exec_template = self._selected_app.get("exec", "")
            if "%f" in exec_template or "%F" in exec_template or "%u" in exec_template or "%U" in exec_template:
                cmd = exec_template.replace("%f", f'"{p_str}"').replace("%F", f'"{p_str}"').replace("%u", f'"{p_str}"').replace("%U", f'"{p_str}"')
            else:
                cmd = f'{exec_template} "{p_str}"'
            return cmd
        return ""

    def get_association_target(self) -> str:
        """Returns .desktop app ID or custom command for association saving."""
        if self._selected_app:
            return self._selected_app.get("id", "")
        return self.cmd_input.text().strip()

    def _on_accept(self):
        cmd = self.get_command()
        if not cmd:
            return
        self._chosen_command = cmd

        # Save association if checked
        if self.chk_always.isChecked():
            try:
                target = self.get_association_target()
                if target:
                    from src.vitre_shell.services.mime_service import mime_service
                    mime_service.set_default_app_for_file(self.file_path, target)
            except Exception:
                pass

        self.accept()

    def launch(self, bridge=None, as_admin: Optional[bool] = None) -> bool:
        """Executes the chosen application or custom command with the file."""
        if as_admin is None:
            parent = self.parent()
            win = parent.window() if (parent and hasattr(parent, "window")) else parent
            if win and getattr(win, "is_admin", False):
                as_admin = True
            elif hasattr(parent, "is_admin") and parent.is_admin:
                as_admin = True
            else:
                try:
                    from src.vitre_shell.services.auth_service import is_running_as_admin
                    as_admin = bool(is_running_as_admin())
                except Exception:
                    as_admin = bool(os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1")

        cmd = getattr(self, "_chosen_command", None) or self.get_command()
        if not cmd:
            return False
        try:
            if bridge and hasattr(bridge, "launch_app"):
                bridge.launch_app(cmd, as_admin=as_admin)
                return True
        except Exception:
            pass
        try:
            from src.vitre_shell.services.apps_manager import apps_manager
            return apps_manager.launch(cmd, as_admin=as_admin)
        except Exception:
            try:
                subprocess.Popen(cmd, shell=True, start_new_session=True)
                return True
            except Exception:
                return False

    @classmethod
    def choose_and_open(cls, path: Union[Path, str], parent: Optional[QWidget] = None, bridge=None, as_admin: Optional[bool] = None) -> bool:
        """Convenience method to show dialog and launch file in one call."""
        dlg = cls(file_path=path, parent=parent)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.launch(bridge=bridge, as_admin=as_admin)
        return False


# Aliases
VitreOpenWithDialog = OpenWithDialog

__all__ = [
    "OpenWithDialog",
    "VitreOpenWithDialog",
]
