# -*- coding: utf-8 -*-
"""
Vitre UI - Standard Window Controls Component
Provides universal Minimize, Maximize/Restore, and Close buttons for native Vitre applications.
"""

from typing import Optional
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import QWidget, QPushButton
from PySide6.QtGui import QCursor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.surfaces.layout import VitreRow


class VitreWindowControls(QWidget, VitreElementMixin):
    """
    Universal window action controls (Minimize, Maximize/Restore, Close).
    Follows the Artan Linux Vitre UI design language with subtle frosted accents.
    Supports unique ID registration and querying via VitreWindowControls.getId("element_id").
    """
    minimize_clicked = Signal()
    maximize_clicked = Signal()
    close_clicked = Signal()

    def __init__(
        self,
        window: Optional[QWidget] = None,
        show_minimize: bool = True,
        show_maximize: bool = True,
        show_close: bool = True,
        maximizable: bool = True,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.window = window
        self._is_maximized = False
        self._show_minimize = show_minimize
        self._show_maximize = show_maximize
        self._show_close = show_close
        self._maximizable = maximizable

        if not self._id:
            self.setObjectName("vitreWindowControls")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()
        self.set_maximizable(self._maximizable)
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _init_ui(self):
        self.lay = VitreRow(self)
        self.lay.set_margins(0)
        self.lay.set_spacing(6)

        # 1. Minimize Button
        self.btn_min = QPushButton(self)
        self.btn_min.setObjectName("vitreBtnMin")
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#ffffff", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(self._on_min_clicked)
        self.lay.addWidget(self.btn_min)
        self.btn_min.setVisible(self._show_minimize)

        # 2. Maximize / Restore Button
        self.btn_max = QPushButton(self)
        self.btn_max.setObjectName("vitreBtnMax")
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#ffffff", 12))
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setToolTip(_("Maximize"))
        self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_max.clicked.connect(self._on_max_clicked)
        self.lay.addWidget(self.btn_max)
        self.btn_max.setVisible(self._show_maximize)

        # 3. Close Button
        self.btn_close = QPushButton(self)
        self.btn_close.setObjectName("vitreBtnClose")
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self._on_close_clicked)
        self.lay.addWidget(self.btn_close)
        self.btn_close.setVisible(self._show_close)

    def is_maximizable(self) -> bool:
        """Returns True if the window supports maximization."""
        return getattr(self, "_maximizable", True)

    def set_maximizable(self, maximizable: bool):
        """Enables or disables maximization for the host window."""
        self._maximizable = bool(maximizable)
        self.btn_max.setEnabled(self._maximizable)
        if not self._maximizable:
            self.btn_max.setCursor(cursor_service.cursor(Qt.ArrowCursor))
            self.btn_max.setToolTip("")
        else:
            self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            self.btn_max.setToolTip(_("Restore") if self._is_maximized else _("Maximize"))

        pal = getattr(self, "_palette", VitreTheme.current())
        if pal:
            self._update_max_button_icon(pal)

    def _update_max_button_icon(self, palette: VitrePalette):
        max_icon_name = "window_restore" if self._is_maximized else "window_maximize"
        if not self.is_maximizable():
            dim_color = "rgba(148, 163, 184, 0.35)" if palette.mode.value == "dark" else "rgba(100, 116, 139, 0.35)"
            self.btn_max.setIcon(SvgIconHelper.icon(max_icon_name, dim_color, 12))
        else:
            icon_color = palette.text_primary if palette.mode.value == "dark" else palette.text_secondary
            self.btn_max.setIcon(SvgIconHelper.icon(max_icon_name, icon_color, 12))

    def set_maximized(self, maximized: bool):
        """Updates the maximize/restore button icon and tooltip according to window state."""
        self._is_maximized = maximized
        pal = getattr(self, "_palette", VitreTheme.current())
        if pal:
            self._update_max_button_icon(pal)
        if self.is_maximizable():
            self.btn_max.setToolTip(_("Restore") if maximized else _("Maximize"))
        else:
            self.btn_max.setToolTip("")

    def _on_min_clicked(self):
        self.minimize_clicked.emit()
        win = self._resolve_window()
        if win:
            win.showMinimized()

    def _on_max_clicked(self):
        if not self.is_maximizable():
            return
        self.maximize_clicked.emit()
        win = self._resolve_window()
        if win:
            if hasattr(win, "_toggle_maximize"):
                win._toggle_maximize()
            elif win.isMaximized():
                win.showNormal()
                self.set_maximized(False)
            else:
                win.showMaximized()
                self.set_maximized(True)

    def _on_close_clicked(self):
        self.close_clicked.emit()
        win = self._resolve_window()
        if win:
            win.close()

    def _resolve_window(self) -> Optional[QWidget]:
        if self.window is not None:
            return self.window
        return self.window() if callable(getattr(self, "window", None)) else super().window()

    def retranslate_ui(self):
        self.btn_min.setToolTip(_("Minimize"))
        if self.is_maximizable():
            self.btn_max.setToolTip(_("Restore") if self._is_maximized else _("Maximize"))
        else:
            self.btn_max.setToolTip("")
        self.btn_close.setToolTip(f"{_('Close')} (Alt+F4)")

    def apply_palette(self, palette: VitrePalette):
        """Applies theme colors to window control buttons and icons."""
        self._palette = palette
        icon_color = palette.text_primary if palette.mode.value == "dark" else palette.text_secondary

        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", icon_color, 12))
        self._update_max_button_icon(palette)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", icon_color, 12))

        self.setStyleSheet(f"""
            QWidget#vitreWindowControls {{
                background: transparent;
            }}
            QPushButton#vitreBtnMin, QPushButton#vitreBtnMax, QPushButton#vitreBtnClose {{
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
                margin: 0px;
            }}
            QPushButton#vitreBtnMin:hover, QPushButton#vitreBtnMax:hover:enabled {{
                background: {palette.ctrl_btn_hover};
            }}
            QPushButton#vitreBtnMin:pressed, QPushButton#vitreBtnMax:pressed:enabled {{
                background: {palette.ctrl_btn_pressed};
            }}
            QPushButton#vitreBtnMax:disabled {{
                background: transparent;
                opacity: 0.35;
            }}
            QPushButton#vitreBtnClose:hover {{
                background: {palette.ctrl_close_hover};
            }}
            QPushButton#vitreBtnClose:pressed {{
                background: {palette.ctrl_close_pressed};
            }}
        """)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)


__all__ = ["VitreWindowControls"]
