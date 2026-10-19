# -*- coding: utf-8 -*-
"""
Vitre UI - Dialogs & Overlays Subsystem
Modal dialogs, file pickers, color pickers, font selectors, alert sheets, notifications, and tooltips.
"""
from src.vitre_ui.dialogs.dialog import (
    VitreDialog,
    VitreFileDialog,
    VitreColorDialog,
    VitreFontDialog,
    VitreDialogTitleBar,
)
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_ui.dialogs.popup import VitrePopup
from src.vitre_ui.dialogs.notification import VitreNotification
from src.vitre_ui.dialogs.tooltip import VitreToolTip, install_vitre_tooltip_filter
from src.vitre_ui.dialogs.dialog_auth import (
    DeleteConfirmDialog,
    VitreDeleteConfirmDialog,
    ProtectedFolderDialog,
    VitreProtectedFolderDialog,
)


def __getattr__(name):
    if name in ("AdminAuthDialog", "AppActionConfirmDialog", "OpenWithDialog"):
        import src.vitre_ui.dialogs.dialog_auth as _ca
        return getattr(_ca, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "VitreDialog",
    "VitreFileDialog",
    "VitreColorDialog",
    "VitreFontDialog",
    "VitreDialogTitleBar",
    "VitreAlert",
    "VitrePopup",
    "VitreNotification",
    "VitreToolTip",
    "install_vitre_tooltip_filter",
    "DeleteConfirmDialog",
    "VitreDeleteConfirmDialog",
    "ProtectedFolderDialog",
    "VitreProtectedFolderDialog",
    "AdminAuthDialog",
    "AppActionConfirmDialog",
    "OpenWithDialog",
]
