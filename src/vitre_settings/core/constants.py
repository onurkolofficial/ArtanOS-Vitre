# -*- coding: utf-8 -*-
"""
Vitre Settings - Core Constants and Navigation Definitions
ArtanOS Control Center & Settings Application.
"""

from src.vitre_shell.core.i18n import _

APP_ID = "vitre-settings"
APP_NAME = "vitre-settings"
APP_VERSION = "1.0.0.202612"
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
# Titles are kept in original English and translated at runtime by SettingsSidebar.retranslate_ui().
NAV_STRUCTURE = [
    # Ana Sayfa / Home
    ("item", TAB_HOME, "home", "Home Page"),

    # Kategori: Bağlantılar / Connections
    ("category", "connections", "", "Connections"),
    ("item", TAB_NETWORK, "wifi", "Network & Internet"),
    ("item", TAB_BLUETOOTH, "bluetooth", "Bluetooth"),

    # Kategori: Cihazlar / Devices
    ("category", "devices", "", "Devices"),
    ("item", TAB_DISPLAY, "display", "Display"),
    ("item", TAB_SOUND, "volume_high", "Sound & PipeWire"),
    ("item", TAB_MOUSE, "mouse", "Mouse & Touchpad"),
    ("item", TAB_POWER, "battery", "Power Settings"),
    ("item", TAB_STORAGE, "storage", "Storage"),

    # Kategori: Kişiselleştirme / Personalization
    ("category", "personalization", "", "Personalization"),
    ("item", TAB_APPEARANCE, "palette", "Appearance & Theme"),
    ("item", TAB_DESKTOP, "layout", "Desktop & Panel"),
    ("item", TAB_PANELS, "sliders", "Quick Settings & Notifications"),
    ("item", TAB_ICONS, "app", "Icons"),

    # Kategori: Uygulamalar / Applications
    ("category", "applications", "", "Applications"),
    ("item", TAB_APPS, "grid", "Applications"),
    ("item", TAB_APP_NOTIFICATIONS, "bell", "Notifications"),
    ("item", TAB_APP_PERMISSIONS, "shield", "Permissions"),
    ("item", TAB_SHORTCUTS, "keyboard", "Shortcuts"),

    # Kategori: Hesap / Account
    ("category", "account", "", "Account"),
    ("item", TAB_USERS, "user", "User Accounts"),

    # Kategori: Yerelleştirme / Localization
    ("category", "localization", "", "Localization"),
    ("item", TAB_LANGUAGE, "language", "Language & Input"),
    ("item", TAB_DATETIME, "time", "Date & Time"),

    # Kategori: Sistem / System
    ("category", "system", "", "System"),
    ("item", TAB_ABOUT, "info", "About ArtanOS"),
]

