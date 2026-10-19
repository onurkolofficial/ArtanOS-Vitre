"""
Artan Linux native shell & settings — internationalization (i18n).
Compatibility and proxy layer delegating to the unified vitre_locales package.
"""

from src.vitre_locales import (
    _,
    ngettext,
    set_language as _core_set_language,
    get_language,
    get_current_language,
    available_languages,
    is_rtl,
    subscribe,
    unsubscribe,
    _detect,
    detect_locale,
    apply_debian_system_locale,
    get_canonical_debian_locale,
    CATALOG,
    LocaleManager,
    get_default_manager,
)
from src.vitre_locales.core import RTL_LANGUAGES as _RTL

# Active language code maintained for backward compatibility
_LANG = get_language()


def set_language(code: str = None) -> str:
    """Sets active language across all Vitre components and synchronizes _LANG."""
    global _LANG
    res = _core_set_language(code)
    _LANG = res
    return res


__all__ = [
    "_",
    "ngettext",
    "set_language",
    "get_language",
    "get_current_language",
    "available_languages",
    "is_rtl",
    "subscribe",
    "unsubscribe",
    "_detect",
    "detect_locale",
    "apply_debian_system_locale",
    "get_canonical_debian_locale",
    "CATALOG",
    "LocaleManager",
    "get_default_manager",
    "_LANG",
    "_RTL",
]
