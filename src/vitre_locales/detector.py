"""
Vitre Locales - System & Debian Locale Detector
Handles locale detection from environment variables, Debian system files (/etc/default/locale),
systemd localectl, Qt QLocale, and provides Debian system-wide locale synchronization helpers.
"""

import os
import re
import subprocess
from typing import Optional, Dict


# Common mapping from 2-letter language code to Debian canonical locale identifier
CANONICAL_DEBIAN_LOCALES: Dict[str, str] = {
    "tr": "tr_TR.UTF-8",
    "en": "en_US.UTF-8",
    "de": "de_DE.UTF-8",
    "fr": "fr_FR.UTF-8",
    "es": "es_ES.UTF-8",
    "az": "az_AZ.UTF-8",
    "ar": "ar_SA.UTF-8",
    "ru": "ru_RU.UTF-8",
    "zh": "zh_CN.UTF-8",
    "ja": "ja_JP.UTF-8",
    "id": "id_ID.UTF-8",
    "fa": "fa_IR.UTF-8",
    "sv": "sv_SE.UTF-8",
    "cs": "cs_CZ.UTF-8",
    "th": "th_TH.UTF-8",
    "ko": "ko_KR.UTF-8",
    "sk": "sk_SK.UTF-8",
    "hr": "hr_HR.UTF-8",
    "sr": "sr_RS.UTF-8",
    "ky": "ky_KG.UTF-8",
    "ro": "ro_RO.UTF-8",
    "pt": "pt_PT.UTF-8",
    "uz": "uz_UZ.UTF-8",
    "no": "nb_NO.UTF-8",
    "nb": "nb_NO.UTF-8",
    "hi": "hi_IN.UTF-8",
    "sq": "sq_AL.UTF-8",
    "bs": "bs_BA.UTF-8",
    "sl": "sl_SI.UTF-8",
    "pl": "pl_PL.UTF-8",
    "nl": "nl_NL.UTF-8",
    "it": "it_IT.UTF-8",
    "el": "el_GR.UTF-8",
    "da": "da_DK.UTF-8",
    "fil": "fil_PH.UTF-8",
    "hu": "hu_HU.UTF-8",
    "ur": "ur_PK.UTF-8",
    "la": "la_VA.UTF-8",
}


def normalize_locale_code(raw_code: Optional[str]) -> str:
    """
    Normalizes a locale string into a standard 2-letter ISO 639-1 code.
    Examples:
        'tr_TR.UTF-8' -> 'tr'
        'en_US' -> 'en'
        'de-DE' -> 'de'
        'FR' -> 'fr'
    """
    if not raw_code:
        return "tr"

    code = str(raw_code).strip()
    if not code or code.lower() == "auto":
        return "tr"

    # Remove quotes
    code = code.strip("\"'")

    # Split by colon, dot, @, underscore, or hyphen
    first_part = code.split(":")[0].split(".")[0].split("@")[0]
    first_token = re.split(r"[-_]", first_part)[0]
    normalized = first_token.lower()
    return normalized if normalized else "tr"


def read_debian_default_locale(file_path: str = "/etc/default/locale") -> Optional[str]:
    """
    Reads Debian system-level locale from /etc/default/locale.
    Returns normalized 2-letter code if found, else None.
    """
    if not os.path.isfile(file_path):
        return None

    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                # Match LANG=... or LC_MESSAGES=... or LC_ALL=...
                if line.startswith("LANG=") or line.startswith("LC_MESSAGES=") or line.startswith("LC_ALL="):
                    _, _, val = line.partition("=")
                    val = val.strip().strip("\"'")
                    if val:
                        return normalize_locale_code(val)
    except Exception:
        pass
    return None


def detect_systemd_localectl() -> Optional[str]:
    """
    Queries systemd localectl status on Linux.
    Returns normalized 2-letter code if found, else None.
    """
    if os.name == "nt":
        return None

    try:
        res = subprocess.run(
            ["localectl", "status"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        if res.returncode == 0 and res.stdout:
            for line in res.stdout.splitlines():
                if "LANG=" in line:
                    match = re.search(r"LANG=([^\s]+)", line)
                    if match:
                        return normalize_locale_code(match.group(1))
    except Exception:
        pass
    return None


def detect_locale(user_preference: Optional[str] = None) -> str:
    """
    Determines the active locale using the Debian & Linux standard precedence order:
    1. User application preference (if specified and not 'auto')
    2. Environment variables: LANGUAGE -> LC_ALL -> LC_MESSAGES -> LANG
    3. Debian system default: /etc/default/locale
    4. Systemd localectl status
    5. Qt QLocale.system().name()
    6. Default fallback: 'tr' (Artan Linux native)
    """
    # 1. User config preference
    if user_preference and user_preference != "auto":
        return normalize_locale_code(user_preference)

    # 2. Vitre Desktop configuration preference (from user config)
    try:
        from src.vitre_shell.core.config import config
        cfg_loc = config.get("locale")
        if cfg_loc and cfg_loc != "auto":
            return normalize_locale_code(cfg_loc)
    except Exception:
        pass

    # 3. Environment variables
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "")
        if val and val.lower() != "c" and val.lower() != "posix":
            return normalize_locale_code(val)

    # 3. Debian /etc/default/locale
    deb_loc = read_debian_default_locale()
    if deb_loc:
        return deb_loc

    # 4. Systemd localectl
    systemd_loc = detect_systemd_localectl()
    if systemd_loc:
        return systemd_loc

    # 5. Qt QLocale
    try:
        from PySide6.QtCore import QLocale
        qt_name = QLocale.system().name()
        if qt_name:
            return normalize_locale_code(qt_name)
    except Exception:
        pass

    # 6. Default Artan Linux locale
    return "tr"


def get_canonical_debian_locale(lang_code: str) -> str:
    """
    Returns the canonical Debian locale string for a given language code.
    Example: 'tr' -> 'tr_TR.UTF-8'
    """
    code = normalize_locale_code(lang_code)
    return CANONICAL_DEBIAN_LOCALES.get(code, f"{code}_{code.upper()}.UTF-8")


def apply_debian_system_locale(lang_code: str, use_pkexec: bool = True) -> bool:
    """
    Applies the specified language as the system-wide default on Debian/ArtanOS.
    Executes 'localectl set-locale' or 'update-locale'.
    """
    if os.name == "nt":
        return False

    canonical = get_canonical_debian_locale(lang_code)
    prefix = ["pkexec"] if (use_pkexec and os.geteuid() != 0) else []

    # Try localectl first (systemd standard)
    try:
        cmd = prefix + ["localectl", "set-locale", f"LANG={canonical}"]
        res = subprocess.run(cmd, capture_output=True, timeout=5, check=False)
        if res.returncode == 0:
            return True
    except Exception:
        pass

    # Fallback to update-locale (Debian standard)
    try:
        cmd = prefix + ["update-locale", f"LANG={canonical}"]
        res = subprocess.run(cmd, capture_output=True, timeout=5, check=False)
        if res.returncode == 0:
            return True
    except Exception:
        pass

    return False
