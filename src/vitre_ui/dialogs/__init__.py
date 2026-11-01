from src.vitre_ui.dialogs.system_dialog import (
    resolve_dialog_host,
    VitreSystemDialog,
    VitreSystemDialogs,
)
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
from src.vitre_ui.dialogs.message_box import VitreMessageBox
from src.vitre_ui.dialogs.prompt import VitrePromptDialog, VitreInputDialog
from src.vitre_ui.dialogs.progress_dialog import VitreProgressDialog
from src.vitre_ui.dialogs.password_dialog import VitrePasswordDialog
from src.vitre_ui.dialogs.popup import VitrePopup
from src.vitre_ui.dialogs.osd import VitreOSD, VitreLevelBar, OSD
from src.vitre_ui.dialogs.notification import (
    VitreNotification,
    VitreNotificationCard,
    VitreNotificationItem,
    VitreNotificationStack,
    NotificationCard,
    NotifCardItem,
    NotificationStack,
)
from src.vitre_ui.dialogs.calendar import (
    VitreCalendarFlyout,
    CalendarFlyout,
    CALENDAR_MONTHS,
    CALENDAR_DAYS,
    CALENDAR_SHORT_WEEKDAYS,
    VIEW_DAYS,
    VIEW_MONTHS,
    VIEW_YEARS,
)
from src.vitre_ui.dialogs.tooltip import (
    VitreToolTip,
    Tooltip,
    ToolTip,
    VitreToolTipManager,
    ToolTipManager,
    VitreToolTipFilter,
    ToolTipFilter,
    install_vitre_tooltip_filter,
    calculate_tooltip_geometry,
    detect_panel_placement,
    resolve_anchor_widget,
)
from src.vitre_ui.dialogs.dialog_auth import (
    DeleteConfirmDialog,
    VitreDeleteConfirmDialog,
    ProtectedFolderDialog,
    VitreProtectedFolderDialog,
    AdminAuthDialog,
    VitreAdminAuthDialog,
    AppActionConfirmDialog,
    VitreAppActionConfirmDialog,
)
from src.vitre_ui.dialogs.open_with import (
    OpenWithDialog,
    VitreOpenWithDialog,
)
from src.vitre_ui.dialogs.new_item import (
    NewItemDialog,
    VitreNewItemDialog,
)
from src.vitre_ui.dialogs.properties import (
    VitrePropertiesDialog,
    FilePropertiesDialog,
    FolderSizeWorker,
    format_file_size,
)


__all__ = [
    "resolve_dialog_host",
    "VitreSystemDialog",
    "VitreSystemDialogs",
    "VitreDialog",
    "VitreFileDialog",
    "VitreColorDialog",
    "VitreFontDialog",
    "VitreDialogTitleBar",
    "VitreAlert",
    "VitreMessageBox",
    "VitrePromptDialog",
    "VitreInputDialog",
    "VitreProgressDialog",
    "VitrePasswordDialog",
    "VitrePopup",
    "VitreOSD",
    "VitreLevelBar",
    "OSD",
    "VitreCalendarFlyout",
    "CalendarFlyout",
    "CALENDAR_MONTHS",
    "CALENDAR_DAYS",
    "CALENDAR_SHORT_WEEKDAYS",
    "VIEW_DAYS",
    "VIEW_MONTHS",
    "VIEW_YEARS",
    "VitreNotification",
    "VitreNotificationCard",
    "VitreNotificationItem",
    "VitreNotificationStack",
    "NotificationCard",
    "NotifCardItem",
    "NotificationStack",
    "VitreToolTip",
    "Tooltip",
    "ToolTip",
    "VitreToolTipManager",
    "ToolTipManager",
    "VitreToolTipFilter",
    "ToolTipFilter",
    "install_vitre_tooltip_filter",
    "calculate_tooltip_geometry",
    "detect_panel_placement",
    "resolve_anchor_widget",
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
    "NewItemDialog",
    "VitreNewItemDialog",
    "VitrePropertiesDialog",
    "FilePropertiesDialog",
    "FolderSizeWorker",
    "format_file_size",
]
