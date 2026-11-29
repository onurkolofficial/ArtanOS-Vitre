# -*- coding: utf-8 -*-
"""
Vitre Installer - Data Models & Static Catalogs (Languages, Keyboards, Timezones)
"""

import os
import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class LanguageOption:
    code: str           # e.g. "tr", "en"
    locale: str         # e.g. "tr_TR.UTF-8", "en_US.UTF-8"
    name_native: str    # e.g. "Türkçe", "English"
    name_en: str        # e.g. "Turkish", "English (US)"
    default_kb: str     # e.g. "tr", "us"
    default_tz: str     # e.g. "Europe/Istanbul", "UTC"


@dataclass
class KeyboardLayoutOption:
    layout: str         # e.g. "tr", "us", "de"
    variant: str        # e.g. "", "f", "nodeadkeys"
    display_name: str   # e.g. "Türkçe (Q - Standart)"


@dataclass
class TimezoneOption:
    region: str         # e.g. "Europe", "America", "Asia"
    city: str           # e.g. "Istanbul", "Berlin", "London"
    tz_id: str          # e.g. "Europe/Istanbul"
    utc_offset: str     # e.g. "UTC+03:00"


SUPPORTED_LANGUAGES: List[LanguageOption] = [
    LanguageOption("tr", "tr_TR.UTF-8", "Türkçe", "Turkish", "tr", "Europe/Istanbul"),
    LanguageOption("en", "en_US.UTF-8", "English", "English (United States)", "us", "America/New_York"),
    LanguageOption("de", "de_DE.UTF-8", "Deutsch", "German", "de", "Europe/Berlin"),
    LanguageOption("fr", "fr_FR.UTF-8", "Français", "French", "fr", "Europe/Paris"),
    LanguageOption("es", "es_ES.UTF-8", "Español", "Spanish", "es", "Europe/Madrid"),
    LanguageOption("ru", "ru_RU.UTF-8", "Русский", "Russian", "ru", "Europe/Moscow"),
    LanguageOption("pt", "pt_PT.UTF-8", "Português", "Portuguese", "pt", "Europe/Lisbon"),
    LanguageOption("pl", "pl_PL.UTF-8", "Polski", "Polish", "pl", "Europe/Warsaw"),
    LanguageOption("ar", "ar_SA.UTF-8", "العربية", "Arabic", "ara", "Asia/Riyadh"),
    LanguageOption("fa", "fa_IR.UTF-8", "فارسی", "Persian", "ir", "Asia/Tehran"),
    LanguageOption("zh", "zh_CN.UTF-8", "简体中文", "Chinese (Simplified)", "cn", "Asia/Shanghai"),
    LanguageOption("ja", "ja_JP.UTF-8", "日本語", "Japanese", "jp", "Asia/Tokyo"),
]


SUPPORTED_KEYBOARDS: List[KeyboardLayoutOption] = [
    KeyboardLayoutOption("tr", "", "Türkçe (Q - Standart)"),
    KeyboardLayoutOption("tr", "f", "Türkçe (F Klavye)"),
    KeyboardLayoutOption("us", "", "English (US - QWERTY)"),
    KeyboardLayoutOption("us", "intl", "English (US - International)"),
    KeyboardLayoutOption("gb", "", "English (UK)"),
    KeyboardLayoutOption("de", "", "Deutsch (QWERTZ)"),
    KeyboardLayoutOption("fr", "", "Français (AZERTY)"),
    KeyboardLayoutOption("es", "", "Español (QWERTY)"),
    KeyboardLayoutOption("ru", "", "Русский (ЙЦУКЕН)"),
    KeyboardLayoutOption("pt", "", "Português"),
    KeyboardLayoutOption("pl", "", "Polski (Programisty)"),
    KeyboardLayoutOption("ara", "", "العربية (Arabic)"),
    KeyboardLayoutOption("ir", "", "فارسی (Persian)"),
    KeyboardLayoutOption("cn", "", "中文 (Pinyin)"),
    KeyboardLayoutOption("jp", "", "日本語 (OADG 109A)"),
]


SUPPORTED_TIMEZONES: List[TimezoneOption] = [
    TimezoneOption("Europe", "Istanbul", "Europe/Istanbul", "UTC+03:00"),
    TimezoneOption("Europe", "Berlin", "Europe/Berlin", "UTC+01:00"),
    TimezoneOption("Europe", "London", "Europe/London", "UTC+00:00"),
    TimezoneOption("Europe", "Paris", "Europe/Paris", "UTC+01:00"),
    TimezoneOption("Europe", "Madrid", "Europe/Madrid", "UTC+01:00"),
    TimezoneOption("Europe", "Rome", "Europe/Rome", "UTC+01:00"),
    TimezoneOption("Europe", "Amsterdam", "Europe/Amsterdam", "UTC+01:00"),
    TimezoneOption("Europe", "Warsaw", "Europe/Warsaw", "UTC+01:00"),
    TimezoneOption("Europe", "Vienna", "Europe/Vienna", "UTC+01:00"),
    TimezoneOption("Europe", "Athens", "Europe/Athens", "UTC+02:00"),
    TimezoneOption("Europe", "Moscow", "Europe/Moscow", "UTC+03:00"),
    TimezoneOption("Asia", "Baku", "Asia/Baku", "UTC+04:00"),
    TimezoneOption("Asia", "Tehran", "Asia/Tehran", "UTC+03:30"),
    TimezoneOption("Asia", "Riyadh", "Asia/Riyadh", "UTC+03:00"),
    TimezoneOption("Asia", "Dubai", "Asia/Dubai", "UTC+04:00"),
    TimezoneOption("Asia", "Tashkent", "Asia/Tashkent", "UTC+05:00"),
    TimezoneOption("Asia", "Almaty", "Asia/Almaty", "UTC+05:00"),
    TimezoneOption("Asia", "Bishkek", "Asia/Bishkek", "UTC+06:00"),
    TimezoneOption("Asia", "Shanghai", "Asia/Shanghai", "UTC+08:00"),
    TimezoneOption("Asia", "Tokyo", "Asia/Tokyo", "UTC+09:00"),
    TimezoneOption("Asia", "Seoul", "Asia/Seoul", "UTC+09:00"),
    TimezoneOption("America", "New_York", "America/New_York", "UTC-05:00"),
    TimezoneOption("America", "Chicago", "America/Chicago", "UTC-06:00"),
    TimezoneOption("America", "Denver", "America/Denver", "UTC-07:00"),
    TimezoneOption("America", "Los_Angeles", "America/Los_Angeles", "UTC-08:00"),
    TimezoneOption("America", "Toronto", "America/Toronto", "UTC-05:00"),
    TimezoneOption("America", "Sao_Paulo", "America/Sao_Paulo", "UTC-03:00"),
    TimezoneOption("UTC", "UTC", "Etc/UTC", "UTC+00:00"),
]


def current_utc_offset(tz_id: str, fallback: str = "UTC+00:00") -> str:
    """Returns the current (DST-aware) UTC offset label for a timezone ID."""
    try:
        from zoneinfo import ZoneInfo

        now = datetime.datetime.now(ZoneInfo(tz_id))
        minutes = int((now.utcoffset() or datetime.timedelta()).total_seconds() // 60)
        sign = "+" if minutes >= 0 else "-"
        hours, mins = divmod(abs(minutes), 60)
        return f"UTC{sign}{hours:02d}:{mins:02d}"
    except Exception:
        return fallback


@dataclass
class InstallConfig:
    """Holds all user selections across the 8-step installation wizard."""
    # Step 1: Welcome
    # Step 2: License Agreement
    license_accepted: bool = False

    # Step 3: Language & Keyboard
    lang_code: str = "tr"
    locale: str = "tr_TR.UTF-8"
    kb_layout: str = "tr"
    kb_variant: str = ""
    kb_display: str = "Türkçe (Q - Standart)"

    # Step 4: Timezone & Region
    timezone: str = "Europe/Istanbul"
    region: str = "Europe"
    city: str = "Istanbul"

    # Step 5: Disk & Partitioning
    partition_mode: str = "auto"            # "auto" (Erase disk & install) or "manual"
    target_disk_path: str = ""              # e.g. "/dev/nvme0n1" or "/dev/sda"
    target_disk_model: str = ""             # e.g. "Samsung SSD 980 PRO 500GB"
    target_disk_size_bytes: int = 0
    filesystem: str = "btrfs"               # "btrfs" (default with @, @home, @snapshots) or "ext4"
    create_initial_snapshot: bool = True    # Automatically take initial factory Btrfs snapshot
    is_uefi: bool = field(default_factory=lambda: os.path.exists("/sys/firmware/efi"))

    # Manual mode partition assignments
    manual_root_part: str = ""              # e.g. "/dev/sda2"
    manual_root_format: bool = True
    manual_efi_part: str = ""               # e.g. "/dev/sda1"
    manual_efi_format: bool = False
    manual_home_part: str = ""              # Optional "/dev/sda3"
    manual_swap_part: str = ""              # Optional "/dev/sda4"

    # Step 6: User Account & Hostname
    full_name: str = ""
    username: str = ""
    hostname: str = "artan-pc"
    password: str = ""
    autologin: bool = True
