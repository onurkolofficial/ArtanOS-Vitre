# -*- coding: utf-8 -*-
"""
Vitre Settings - Core Constants and Navigation Definitions
Artan Linux Control Center & Settings Application.
"""

from src.vitre_shell.core.i18n import _

APP_ID = "vitre-settings"
APP_NAME = "vitre-settings"
APP_VERSION = "1.0.0.202611"
APP_TITLE = _("Settings")

# Tab Keys
TAB_HOME = "home"
TAB_NETWORK = "network"
TAB_BLUETOOTH = "bluetooth"
TAB_DISPLAY = "display"
TAB_SOUND = "sound"
TAB_MOUSE = "mouse"
TAB_POWER = "power"
TAB_STORAGE = "storage"
TAB_APPEARANCE = "appearance"
TAB_DESKTOP = "desktop"
TAB_PANELS = "panels"
TAB_ICONS = "icons"
TAB_APPS = "apps"
TAB_APP_NOTIFICATIONS = "app_notifications"
TAB_APP_PERMISSIONS = "app_permissions"
TAB_SHORTCUTS = "shortcuts"
TAB_USERS = "users"
TAB_LANGUAGE = "language"
TAB_DATETIME = "datetime"
TAB_ABOUT = "about"

TAB_INDEX_MAP = {
    TAB_HOME: 0,
    TAB_NETWORK: 1,
    TAB_BLUETOOTH: 2,
    TAB_DISPLAY: 3,
    TAB_SOUND: 4,
    TAB_MOUSE: 5,
    TAB_POWER: 6,
    TAB_STORAGE: 7,
    TAB_APPEARANCE: 8,
    TAB_DESKTOP: 9,
    TAB_PANELS: 10,
    TAB_ICONS: 11,
    TAB_APPS: 12,
    TAB_APP_NOTIFICATIONS: 13,
    TAB_APP_PERMISSIONS: 14,
    TAB_SHORTCUTS: 15,
    TAB_USERS: 16,
    TAB_LANGUAGE: 17,
    TAB_DATETIME: 18,
    TAB_ABOUT: 19,
}

ALL_TABS = list(TAB_INDEX_MAP.keys())

# Hierarchical Navigation Structure
# Format: ("item" | "category", tab_id_or_cat_id, icon_name, localized_title)
NAV_STRUCTURE = [
    # Ana Sayfa / Home
    ("item", TAB_HOME, "home", _("Home Page")),

    # Kategori: Bağlantılar / Connections
    ("category", "connections", "", _("Connections")),
    ("item", TAB_NETWORK, "wifi", _("Network & Internet")),
    ("item", TAB_BLUETOOTH, "bluetooth", _("Bluetooth")),

    # Kategori: Cihazlar / Devices
    ("category", "devices", "", _("Devices")),
    ("item", TAB_DISPLAY, "display", _("Display")),
    ("item", TAB_SOUND, "volume_high", _("Sound & PipeWire")),
    ("item", TAB_MOUSE, "mouse", _("Mouse & Touchpad")),
    ("item", TAB_POWER, "battery", _("Power Settings")),
    ("item", TAB_STORAGE, "harddrive", _("Storage")),

    # Kategori: Kişiselleştirme / Personalization
    ("category", "personalization", "", _("Personalization")),
    ("item", TAB_APPEARANCE, "palette", _("Appearance & Theme")),
    ("item", TAB_DESKTOP, "layout", _("Desktop & Panel")),
    ("item", TAB_PANELS, "sliders", _("Quick Settings & Notifications")),
    ("item", TAB_ICONS, "app", _("Icons")),

    # Kategori: Uygulamalar / Applications
    ("category", "applications", "", _("Applications")),
    ("item", TAB_APPS, "grid", _("Applications")),
    ("item", TAB_APP_NOTIFICATIONS, "bell", _("Notifications")),
    ("item", TAB_APP_PERMISSIONS, "shield", _("Permissions")),
    ("item", TAB_SHORTCUTS, "keyboard", _("Shortcuts")),

    # Kategori: Hesap / Account
    ("category", "account", "", _("Account")),
    ("item", TAB_USERS, "user", _("User Accounts")),

    # Kategori: Yerelleştirme / Localization
    ("category", "localization", "", _("Localization")),
    ("item", TAB_LANGUAGE, "language", _("Language & Input")),
    ("item", TAB_DATETIME, "clock", _("Date & Time")),

    # Kategori: Sistem / System
    ("category", "system", "", _("System")),
    ("item", TAB_ABOUT, "info", _("About Artan Linux")),
]

