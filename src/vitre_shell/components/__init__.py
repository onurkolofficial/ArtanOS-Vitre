"""
Vitre Desktop Environment UI Components.
"""
from src.vitre_shell.components.common import (
    _extract_drag_paths, ClickableIconLabel, _rgba_to_qcolor, paint_frosted_glass,
    _get_icon_for_desktop_file, create_app_drag_pixmap, _normalize_pin_id,
    _show_app_launcher_menu, SvgIconHelper, HAS_SVG, get_icon_for_file
)
from src.vitre_shell.components.wallpaper import WallpaperLayer
from src.vitre_shell.components.desktop_shortcuts import (
    DesktopShortcutItem, DesktopShortcutsLayer
)
from src.vitre_shell.components.panels import (
    BrandButton, WorkspaceBar, ClockWidget, StatusPill,
    TrayToggleButton, NotifBadgeButton, Panel, GpuPill, MailPill,
    ShellPanel, ShellTopPanel, ShellBottomPanel
)
from src.vitre_shell.components.dock import (
    _PreviewCard, WindowPreviewPopup, DockAppButton, Dock
)
from src.vitre_shell.components.quick_settings import (
    SystemTrayFlyout, VitreTrayTile, QuickTile, QuickSettingsFlyout
)
from src.vitre_shell.components.calendar import (
    CalendarFlyout, CALENDAR_MONTHS, CALENDAR_DAYS, CALENDAR_SHORT_WEEKDAYS,
    VIEW_DAYS, VIEW_MONTHS, VIEW_YEARS
)
from src.vitre_shell.components.notification_center import (
    NotifCardItem, NotificationCenterFlyout
)
from src.vitre_shell.components.notifications import (
    NotificationCard, NotificationStack
)
from src.vitre_shell.components.launcher import (
    AppPropertiesDialog, _AppGridCard, _AppListRow, _LetterHeader,
    _LauncherContainer, FullscreenBlurOverlay, Launcher
)
from src.vitre_shell.components.osd import OSD, VitreOSD

__all__ = [
    # Common & Utilities
    "_extract_drag_paths", "ClickableIconLabel", "_rgba_to_qcolor", "paint_frosted_glass",
    "_get_icon_for_desktop_file", "create_app_drag_pixmap", "_normalize_pin_id",
    "_show_app_launcher_menu", "SvgIconHelper", "HAS_SVG", "get_icon_for_file",

    # Wallpaper & Desktop
    "WallpaperLayer", "DesktopShortcutItem", "DesktopShortcutsLayer",

    # Panel
    "BrandButton", "WorkspaceBar", "ClockWidget", "StatusPill",
    "TrayToggleButton", "NotifBadgeButton", "Panel", "GpuPill", "MailPill",
    "ShellPanel", "ShellTopPanel", "ShellBottomPanel",

    # Dock & Window Preview
    "_PreviewCard", "WindowPreviewPopup", "DockAppButton", "Dock",

    # Flyouts
    "SystemTrayFlyout", "VitreTrayTile", "QuickTile", "QuickSettingsFlyout",
    "CalendarFlyout", "CALENDAR_MONTHS", "CALENDAR_DAYS", "CALENDAR_SHORT_WEEKDAYS",
    "VIEW_DAYS", "VIEW_MONTHS", "VIEW_YEARS",

    # Notification Center & Notifications
    "NotifCardItem", "NotificationCenterFlyout", "NotificationCard", "NotificationStack",

    # Launcher
    "AppPropertiesDialog", "_AppGridCard", "_AppListRow", "_LetterHeader",
    "_LauncherContainer", "FullscreenBlurOverlay", "Launcher",

    # OSD
    "OSD",
    "VitreOSD",
]
