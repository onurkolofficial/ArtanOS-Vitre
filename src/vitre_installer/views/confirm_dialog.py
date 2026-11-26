# -*- coding: utf-8 -*-
"""
Vitre Installer - Install Mode Session Transition Confirmation Dialog
Built purely with FrostedGlassMixin, VitreLayout.vertical / horizontal,
VitreIconBadge, VitreText, and VitreButton.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    FrostedGlassMixin,
    VitreLayout,
    VitreIconBadge,
    VitreText,
    VitreButton,
)


class InstallModeConfirmDialog(FrostedGlassMixin, QDialog):
    """
    Frosted-glass confirmation dialog shown when the user clicks 'Install ArtanOS'
    inside the Live Desktop session. Confirming closes all desktop apps/panels
    and restarts the session in dedicated standalone Install Mode.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("vitreInstallConfirmDialog")
        self.setWindowTitle(_("Install ArtanOS"))
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(480, 250)
        self._resizable = False
        self._movable = False
        self._maximizable = False
        self._centered_on_screen = True

        self._init_ui()
        self.init_frosted_glass()
        self._center_on_screen()

    def _center_on_screen(self):
        try:
            scr = self.screen() or QApplication.primaryScreen()
            if scr:
                geo = scr.geometry()
                self.move(
                    geo.x() + (geo.width() - self.width()) // 2,
                    geo.y() + (geo.height() - self.height()) // 2,
                )
        except Exception:
            pass

    def _init_ui(self):
        root = VitreLayout.vertical(self, spacing=14, margins=(24, 22, 24, 20))

        hdr = VitreLayout.horizontal(spacing=12)
        ico = VitreIconBadge(icon="artan", size=40, icon_size=24, variant="accent", parent=self)
        hdr.add_widget(ico, 0, Qt.AlignVCenter)

        title = VitreText(
            _("Restart in Installation Mode?"),
            size=16,
            weight="bold",
            variant="primary",
            parent=self,
        )
        hdr.add_widget(title, 1, Qt.AlignVCenter)
        root.add_layout(hdr)

        desc = VitreText(
            _("Do you want to restart this computer in Installation Mode?\n\nAll open applications and the live desktop session will be closed, and ArtanOS Installation Wizard will start in dedicated mode."),
            size="body",
            variant="secondary",
            wrap=True,
            parent=self,
        )
        root.add_widget(desc, 1)

        btn_row = VitreLayout.horizontal(spacing=10)
        btn_row.add_stretch(1)

        btn_cancel = VitreButton(_("Cancel"), variant="secondary", parent=self)
        btn_cancel.setFixedSize(110, 36)
        btn_cancel.clicked.connect(self.reject)
        btn_row.add_widget(btn_cancel)

        btn_confirm = VitreButton(_("Start Install Mode"), icon="artan", variant="primary", parent=self)
        btn_confirm.setFixedSize(190, 36)
        btn_confirm.clicked.connect(self.accept)
        btn_row.add_widget(btn_confirm)

        root.add_layout(btn_row)


__all__ = ["InstallModeConfirmDialog"]
