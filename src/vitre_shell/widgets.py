"""
Vitre Desktop Environment - Native Qt6 Widgets Facade

This module re-exports all widgets and components from the modular `src.vitre_shell.components`
package for 100% backward compatibility with all imports across the codebase.

Modular structure:
- `src.vitre_shell.components.common`: Common utilities, helpers, drag helpers, and paint functions.
- `src.vitre_shell.components.wallpaper`: Wallpaper rendering layer (`WallpaperLayer`).
- `src.vitre_shell.components.desktop_shortcuts`: Desktop items and grid layer (`DesktopShortcutItem`, `DesktopShortcutsLayer`).
- `src.vitre_shell.components.panels`: Top/bottom bar and panel widgets (`BrandButton`, `WorkspaceBar`, `ClockWidget`, `StatusPill`, `TrayToggleButton`, `NotifBadgeButton`, `Panel`, `ShellPanel`, `ShellTopPanel`, `ShellBottomPanel`).
- `src.vitre_shell.components.dock`: Bottom application dock & preview popup (`_PreviewCard`, `WindowPreviewPopup`, `DockAppButton`, `Dock`).
- `src.vitre_shell.components.quick_settings`: System tray and quick settings flyout (`SystemTrayFlyout`, `QuickTile`, `QuickSettingsFlyout`).
- `src.vitre_shell.components.calendar`: Calendar & agenda flyout (`CalendarFlyout`).
- `src.vitre_shell.components.notification_center`: Notification center drawer (`NotifCardItem`, `NotificationCenterFlyout`).
- `src.vitre_shell.components.notifications`: Toast notification stack & cards (`NotificationCard`, `NotificationStack`).
- `src.vitre_shell.components.launcher`: Fullscreen / flyout application search & launcher (`AppPropertiesDialog`, `_AppGridCard`, `_AppListRow`, `_LetterHeader`, `_LauncherContainer`, `FullscreenBlurOverlay`, `Launcher`).
- `src.vitre_shell.components.osd`: On-screen display for volume/brightness (`OSD`).
"""

from src.vitre_shell.components.common import (
    _extract_drag_paths,
    ClickableIconLabel,
    _rgba_to_qcolor,
    paint_frosted_glass,
    _get_icon_for_desktop_file,
    create_app_drag_pixmap,
    _normalize_pin_id,
    _show_app_launcher_menu,
    SvgIconHelper,
    HAS_SVG,
    get_icon_for_file,
)
from src.vitre_shell.components.wallpaper import WallpaperLayer
from src.vitre_shell.components.desktop_shortcuts import (
    DesktopShortcutItem,
    DesktopShortcutsLayer,
)
from src.vitre_shell.components.panels import (
    BrandButton,
    WorkspaceBar,
    ClockWidget,
    StatusPill,
    TrayToggleButton,
    NotifBadgeButton,
    Panel,
    VitrePanel,
    ShellPanel,
    ShellTopPanel,
    ShellBottomPanel,
    GpuPill,
    MailPill,
)
from src.vitre_shell.components.dock import (
    _PreviewCard,
    WindowPreviewPopup,
    DockAppButton,
    Dock,
    is_widget_valid,
)
from src.vitre_shell.components.quick_settings import (
    SystemTrayFlyout,
    VitreTrayTile,
    QuickTile,
    QuickSettingsFlyout,
)
from src.vitre_shell.components.calendar import (
    CalendarFlyout,
    CALENDAR_MONTHS,
    CALENDAR_DAYS,
    CALENDAR_SHORT_WEEKDAYS,
    VIEW_DAYS,
    VIEW_MONTHS,
    VIEW_YEARS,
)
from src.vitre_shell.components.notification_center import (
    NotifCardItem,
    NotificationCenterFlyout,
)
from src.vitre_shell.components.notifications import (
    NotificationCard,
    NotificationStack,
)
from src.vitre_ui import (
    VitreNotifBadgeButton,
    VitreNotificationCard,
    VitreNotificationItem,
    VitreNotificationStack,
    VitreClockWidget,
    VitreCalendarFlyout,
)
from src.vitre_shell.components.launcher import (
    AppPropertiesDialog,
    _AppGridCard,
    _AppListRow,
    _LetterHeader,
    _LauncherContainer,
    FullscreenBlurOverlay,
    Launcher,
)
from src.vitre_shell.components.osd import OSD, VitreOSD
from src.vitre_shell.components.night_light import NightLightOverlay
from src.vitre_ui.dialogs.tooltip import (
    VitreToolTip,
    Tooltip,
    ToolTip,
    VitreToolTipManager,
    ToolTipManager,
    VitreToolTipFilter,
    ToolTipFilter,
    install_vitre_tooltip_filter,
)

__all__ = [
    # Tooltip System
    "VitreToolTip",
    "Tooltip",
    "ToolTip",
    "VitreToolTipManager",
    "ToolTipManager",
    "VitreToolTipFilter",
    "ToolTipFilter",
    "install_vitre_tooltip_filter",
    # Night Light
    "NightLightOverlay",
    # Common & Utilities
    "_extract_drag_paths",
    "ClickableIconLabel",
    "_rgba_to_qcolor",
    "paint_frosted_glass",
    "_get_icon_for_desktop_file",
    "create_app_drag_pixmap",
    "_normalize_pin_id",
    "_show_app_launcher_menu",
    "SvgIconHelper",
    "HAS_SVG",
    "get_icon_for_file",

    # Wallpaper & Desktop
    "WallpaperLayer",
    "DesktopShortcutItem",
    "DesktopShortcutsLayer",

    # Panel
    "BrandButton",
    "WorkspaceBar",
    "ClockWidget",
    "VitreClockWidget",
    "StatusPill",
    "TrayToggleButton",
    "NotifBadgeButton",
    "VitreNotifBadgeButton",
    "Panel",
    "VitrePanel",
    "ShellPanel",
    "ShellTopPanel",
    "ShellBottomPanel",
    "GpuPill",
    "MailPill",

    # Dock & Window Preview
    "_PreviewCard",
    "WindowPreviewPopup",
    "DockAppButton",
    "Dock",
    "is_widget_valid",

    # Flyouts
    "SystemTrayFlyout",
    "VitreTrayTile",
    "QuickTile",
    "QuickSettingsFlyout",
    "CalendarFlyout",
    "VitreCalendarFlyout",
    "CALENDAR_MONTHS",
    "CALENDAR_DAYS",
    "CALENDAR_SHORT_WEEKDAYS",
    "VIEW_DAYS",
    "VIEW_MONTHS",
    "VIEW_YEARS",

    # Notification Center & Notifications
    "NotifCardItem",
    "VitreNotificationItem",
    "NotificationCenterFlyout",
    "NotificationCard",
    "VitreNotificationCard",
    "NotificationStack",
    "VitreNotificationStack",

    # Launcher
    "AppPropertiesDialog",
    "_AppGridCard",
    "_AppListRow",
    "_LetterHeader",
    "_LauncherContainer",
    "FullscreenBlurOverlay",
    "Launcher",

    # OSD
    "OSD",
    "VitreOSD",
]
