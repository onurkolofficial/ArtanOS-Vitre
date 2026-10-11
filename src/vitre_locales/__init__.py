"""
Vitre Locales - Unified Localization Package for ArtanOS Vitre Ecosystem
Provides standard gettext-based internationalization, Debian system locale detection,
plural support, and backwards-compatible translation helpers for all built-in apps.
"""

__version__ = "1.0.0.202610"

from src.vitre_locales.catalogs import CATALOG

from src.vitre_locales.detector import (
    detect_locale,
    normalize_locale_code,
    read_debian_default_locale,
    apply_debian_system_locale,
    get_canonical_debian_locale,
)
from src.vitre_locales.core import (
    LocaleManager,
    get_default_manager,
    RTL_LANGUAGES,
    DEFAULT_DOMAIN,
)


def _(key: str, **kwargs) -> str:
    """Translates key into active language, applying kwargs formatting."""
    return get_default_manager().translate(key, **kwargs)


def ngettext(singular: str, plural: str, n: int, **kwargs) -> str:
    """Plural-aware translation based on n."""
    return get_default_manager().ngettext(singular, plural, n, **kwargs)


def set_language(code: str = None) -> str:
    """Sets active language and updates Qt locale. If code is None/'auto', auto-detects."""
    return get_default_manager().set_language(code)


def get_language() -> str:
    """Returns active language code, e.g. 'tr' or 'en'."""
    return get_default_manager().get_language()


def get_current_language() -> str:
    """Returns active language code, e.g. 'tr' or 'en'."""
    return get_default_manager().get_current_language()


def available_languages() -> list:
    """Returns list of available language codes."""
    return get_default_manager().available_languages()


def is_rtl(code: str = None) -> bool:
    """Checks if language is written right-to-left."""
    return get_default_manager().is_rtl(code)


def _detect() -> str:
    """Alias for detect_locale for backward compatibility with vitre_shell.i18n."""
    return detect_locale()


def subscribe(callback) -> None:
    """Subscribes a callback to language change events."""
    get_default_manager().subscribe(callback)


def unsubscribe(callback) -> None:
    """Unsubscribes a callback from language change events."""
    get_default_manager().unsubscribe(callback)


def format_localized_date(dt=None, fmt=None, lang=None) -> str:
    """Formats a date/time using the active or specified Vitre locale."""
    from src.vitre_locales.core import format_localized_date as _fld
    return _fld(dt, fmt, lang)


def format_localized_time(dt=None, fmt=None, lang=None) -> str:
    """Formats a time using the active or specified Vitre locale."""
    from src.vitre_locales.core import format_localized_time as _flt
    return _flt(dt, fmt, lang)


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
    "format_localized_date",
    "format_localized_time",
    "LocaleManager",
    "get_default_manager",
    "CATALOG",
    "detect_locale",
    "_detect",
    "apply_debian_system_locale",
    "get_canonical_debian_locale",
]
