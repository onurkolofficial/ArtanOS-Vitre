# -*- coding: utf-8 -*-
"""
Vitre Clock - Time & Formatting Helpers
Pure Python time computation, millisecond formatting, timezone relative calculations.
"""

from datetime import datetime, timezone, timedelta
from typing import Optional

from src.vitre_shell.core.i18n import _


def format_ms(ms: int) -> str:
    """Formats milliseconds into mm:ss.cc or hh:mm:ss.cc."""
    total_seconds = ms // 1000
    centiseconds = (ms % 1000) // 10
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"
    return f"{minutes:02d}:{seconds:02d}.{centiseconds:02d}"


def get_local_utc_offset() -> float:
    """Returns local UTC offset in hours."""
    offset = datetime.now().astimezone().utcoffset()
    if offset is None:
        return 0.0
    return offset.total_seconds() / 3600.0


def get_city_time(offset_hours: float) -> datetime:
    """Returns datetime for a given UTC offset."""
    utc_now = datetime.now(timezone.utc)
    return utc_now + timedelta(hours=offset_hours)


def get_relative_time_diff(offset_hours: float) -> str:
    """Returns relative difference string from local time (e.g. '+3 hours', 'Same time')."""
    local_offset = get_local_utc_offset()
    diff = round(offset_hours - local_offset)
    if diff == 0:
        return _("Same time")
    elif diff > 0:
        return f"+{diff} " + _("hours")
    else:
        return f"{diff} " + _("hours")


def format_clock_date(dt: Optional[datetime] = None) -> str:
    """Returns localized formatted date (e.g. 'Cumartesi, 24 Ekim 2026')."""
    if dt is None:
        dt = datetime.now()
    try:
        from src.vitre_locales import format_localized_date
        return format_localized_date(dt, fmt="%A, %d %B %Y")
    except Exception:
        return dt.strftime("%A, %d %B %Y")
