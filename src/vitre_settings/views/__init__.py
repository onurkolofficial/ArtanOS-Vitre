"""
Vitre Settings - Tab Views Package
"""

from .home_view import HomeView
from .network_view import NetworkView
from .bluetooth_view import BluetoothView
from .appearance_view import AppearanceView
from .apps_view import AppsView
from .icons_view import IconsView
from .desktop_view import DesktopView
from .panels_view import PanelsView
from .display_view import DisplayView
from .mouse_view import MouseView
from .power_view import PowerView
from .sound_view import SoundView
from .language_view import LanguageView
from .datetime_view import DatetimeView
from .users_view import UsersView
from .about_view import AboutView
from .shortcuts_view import ShortcutsView
from .app_notifications_view import AppNotificationsView
from .app_permissions_view import AppPermissionsView
from .storage_view import StorageView

__all__ = [
    "HomeView",
    "NetworkView",
    "BluetoothView",
    "AppearanceView",
    "AppsView",
    "AppNotificationsView",
    "AppPermissionsView",
    "IconsView",
    "DesktopView",
    "PanelsView",
    "DisplayView",
    "MouseView",
    "PowerView",
    "SoundView",
    "StorageView",
    "LanguageView",
    "DatetimeView",
    "UsersView",
    "AboutView",
    "ShortcutsView",
]
