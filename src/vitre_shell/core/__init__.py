# -*- coding: utf-8 -*-
"""
Vitre Desktop Shell - Core Subsystem
Contains fundamental shell services, configuration, event bus, internationalization,
service bridge, theme management, and compositor blur engines.
"""

from src.vitre_shell.core.config import config, ConfigManager
from src.vitre_shell.core.event_bus import bus, EventBus
from src.vitre_shell.core.theme import (
    Theme, DEFAULT_FONT_STACK, load_unicode_fallback_fonts, ensure_unicode_font_support
)
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.core.i18n import (
    _,
    ngettext,
    set_language,
    get_language,
    get_current_language,
    available_languages,
    is_rtl,
    subscribe,
    unsubscribe,
    detect_locale,
    apply_debian_system_locale,
    get_canonical_debian_locale,
    CATALOG,
    LocaleManager,
    get_default_manager,
)

__all__ = [
    # Configuration & Event Bus
    "config",
    "ConfigManager",
    "bus",
    "EventBus",

    # Theme
    "Theme",
    "DEFAULT_FONT_STACK",
    "load_unicode_fallback_fonts",
    "ensure_unicode_font_support",

    # Service Bridge
    "ServiceBridge",

    # Internationalization (i18n)
    "_",
    "ngettext",
    "set_language",
    "get_language",
    "get_current_language",
    "available_languages",
    "is_rtl",
    "subscribe",
    "unsubscribe",
    "detect_locale",
    "apply_debian_system_locale",
    "get_canonical_debian_locale",
    "CATALOG",
    "LocaleManager",
    "get_default_manager",
]
