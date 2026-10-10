"""
Vitre Locales - Core Internationalization (i18n) Engine
Integrates Python GNU gettext with Debian /usr/share/locale, local development directories,
and pure-Python catalog fallback with kwargs formatting and ngettext support.
"""

import os
import gettext
from pathlib import Path
from typing import Optional, List, Dict, Callable, Any

from src.vitre_locales.catalogs import CATALOG
from src.vitre_locales.detector import detect_locale, normalize_locale_code


# Default domain for Vitre ecosystem
DEFAULT_DOMAIN = "vitre"

# Languages written right-to-left
RTL_LANGUAGES = {"ar", "he", "fa", "ur"}

# Backward compatibility: legacy Turkish keys mapped to standard English keys
_LEGACY_KEY_ALIASES = {
    "Ekran Kaydedici": "Screen Recorder",
    "Gecikme:": "Delay:",
    "Hafif": "Light",
    "Yeni Cihaz Ara": "Search for Devices",
    "Depolama": "Storage",
    "Disk Yöneticisi": "Disk Manager",
    "Yeni Birim": "New Partition",
    "Bölümü Sil": "Delete Partition",
    "Biçimlendir": "Format",
    "Boyutlandır": "Resize",
    "Bağla / Ayır": "Mount / Unmount",
    "ISO Yazdır": "Flash ISO",
    "Önyükleme Diski Oluştur": "Create Bootable USB",
    # Vitre Mail Turkish keys
    "Gelen Kutusu": "Inbox",
    "Yıldızlı": "Starred",
    "Gönderilenler": "Sent",
    "Taslaklar": "Drafts",
    "Arşiv": "Archive",
    "İstenmeyen": "Spam",
    "Çöp Kutusu": "Trash",
    "Tüm Gelen Kutuları": "All Inboxes",
    "Yeni E-posta": "New Mail",
    "Yeni İleti": "New Message",
    "Hesap ekle": "Add Account",
    "Hesap Ekle": "Add Account",
    "Hesabı Kaldır": "Remove Account",
    "Hesapları Yönet": "Manage Accounts",
    "Hesapları Yönet...": "Manage Accounts...",
    "Hesap Seçenekleri": "Account Options",
    "Yeni Hesap Ekle": "Add New Account",
    "Kayıtlı E-posta Hesapları": "Registered Email Accounts",
    "Yapılandırılmış e-posta hesaplarınızı görüntüleyin ve yönetin.": "View and manage your configured email accounts.",
    "Kayıtlı hesap bulunamadı": "No registered accounts found",
    "Tüm Klasörleri Yenile": "Refresh All Folders",
    "'{email}' hesabını kaldırmak istediğinize emin misiniz?\nBu hesaba ait tüm yerel e-postalar kalıcı olarak silinecektir.": "Are you sure you want to remove '{email}'?\nAll local emails belonging to this account will be permanently deleted.",
    "ileti": "messages",
    "Kaldır": "Remove",
    "Senkronize edildi": "Synced",
    "Yenile (F5)": "Refresh (F5)",
    "Postaları Kontrol Et": "Check Mail",
    "E-postalarda ara...": "Search emails...",
    "Tümü": "All",
    "Okunmamış": "Unread",
    "Ekli": "Has Attachment",
    "Tümünü Okundu İşaretle": "Mark All as Read",
    "Bu klasörde ileti yok": "No messages in this folder",
    "Okunmadı Olarak İşaretle": "Mark as Unread",
    "Okundu Olarak İşaretle": "Mark as Read",
    "Yıldız Ekle": "Add Star",
    "Yıldızı Kaldır": "Remove Star",
    "Çöp Kutusuna Taşı": "Move to Trash",
    "İstenmeyen Olarak İşaretle": "Report Spam",
    "İş": "Work",
    "Okul": "School",
    "Dün": "Yesterday",
    "Bugün": "Today",
    "Bir E-posta Seçin": "Select an Email",
    "Yeni E-posta Yaz": "Write New Email",
    "Yanıtla": "Reply",
    "Tümünü Yanıtla": "Reply All",
    "İlet": "Forward",
    "Yıldızla": "Star",
    "Sil": "Delete",
    "Daha Fazla": "More Actions",
    "Hızlı yanıt yaz...": "Quick reply...",
    "(Konu yok)": "(No Subject)",
    "(Taslak)": "(Draft)",
    "Kime": "To",
    "Kime:": "To:",
    "Kimden": "From",
    "Kimden:": "From:",
    "Tarih": "Date",
    "Konu": "Subject",
    "Konu:": "Subject:",
    "Ekler": "Attachments",
    "İndir": "Download",
    "Eki Kaydet": "Save Attachment",
    "İstenmeyen (Spam) Bildir": "Report as Spam",
    "Orijinal İleti": "Original Message",
    "Ben": "Me",
    "Eksik Bilgi": "Missing Information",
    "Lütfen en az bir alıcı e-posta adresi girin.": "Please enter at least one recipient email address.",
    "Hesap Bulunamadı": "No Account Found",
    "E-posta göndermek için lütfen önce bir hesap ekleyin.": "Please add an email account first to send emails.",
    "Başarılı": "Success",
    "başarıyla kaydedildi.": "successfully saved.",
    "Hata": "Error",
    "Vazgeç": "Discard",
    "İptal": "Cancel",
    "Taslak Olarak Kaydet": "Save as Draft",
    "Gönder": "Send",
    "Yeni E-posta - Vitre Mail": "New Email - Vitre Mail",
    "Yeni E-posta Hesabı Ekle": "Add New Email Account",
    "Kurmak istediğiniz posta sağlayıcısını seçin veya özel IMAP/SMTP yapılandırın.": "Select an email provider or configure custom IMAP/SMTP settings.",
    "Görünen Ad (örn. Onur Kol)": "Display Name (e.g. Onur Kol)",
    "E-posta Adresi (örn. adiniz@outlook.com)": "Email Address (e.g. yourname@outlook.com)",
    "E-posta Adresi": "Email Address",
    "Parola veya Uygulama Şifresi": "Password or App Password",
    "▼ Gelişmiş Sunucu Ayarları (IMAP / SMTP)": "▼ Advanced Server Settings (IMAP / SMTP)",
    "▲ Gelişmiş Sunucu Ayarları (IMAP / SMTP)": "▲ Advanced Server Settings (IMAP / SMTP)",
    "Gelişmiş Sunucu Ayarları (IMAP / SMTP)": "Advanced Server Settings (IMAP / SMTP)",
    "Gelen IMAP Sunucusu": "Incoming IMAP Server",
    "Giden SMTP Sunucusu": "Outgoing SMTP Server",
    "SSL / TLS Şifreleme Kullan": "Use SSL / TLS Encryption",
    "Hesabı Ekle": "Add Account",
    "Geçersiz E-posta": "Invalid Email",
    "Lütfen geçerli bir e-posta adresi girin.": "Please enter a valid email address.",
    "Hesap Eklendi": "Account Added",
    "hesabı başarıyla eklendi ve senkronize edildi.": "account was successfully added and synchronized.",
    "İş / Kurumsal": "Work / Corporate",
    "Exchange / Kurumsal IMAP": "Exchange / Corporate IMAP",
    "Okul / Üniversite": "School / University",
    ".edu / .edu.tr Öğrenci & Akademik": ".edu / Academic Email",
    "Diğer / Özel": "Other / Custom",
    "Standart IMAP & SMTP": "Standard IMAP & SMTP",
    "İş (Kurumsal)": "Work (Corporate)",
    "Okul (Üniversite)": "School (University)",
    "Diğer (IMAP/SMTP)": "Other (IMAP/SMTP)",
    "E-posta": "Email",
    "okunmamış ileti": "unread message",
    "yeni": "new",
    "Tüm iletiler okundu": "All messages read",
    "Vitre Mail — Tüm iletiler okundu": "Vitre Mail — All messages read",
    "Bilinmeyen Gönderen": "Unknown Sender",
    "Sunucudan senkronize edilen ileti.": "Message synchronized from server.",
    "Vitre Mail'e Hoş Geldiniz": "Welcome to Vitre Mail",
    "Başlamak için lütfen bir e-posta hesabı ekleyin.": "Please add an email account to get started.",
    "Henüz hesap eklenmedi": "No accounts added yet",
    "Vitre Mail'i Aç": "Open Vitre Mail",
    "İzinler": "Permissions",
    "Uygulama İzinleri": "App Permissions",
    "Uygulama Bildirimleri": "App Notifications",
    "Uygulamaların masaüstü bildirimleri göndermesini yönetin": "Manage which applications are allowed to send desktop notifications",
    "Yüklü uygulamaların sistem kaynaklarına ve donanımlara erişim izinlerini denetleyin": "Control access permissions for system resources and hardware per application",
    "Donanım ve Gizlilik İzinleri": "Hardware & Privacy Permissions",
    "Sistem ve Kaynak İzinleri": "System & Resource Permissions",
    "Kamera": "Camera",
    "Mikrofon": "Microphone",
    "Konum": "Location",
    "Dosyalar ve Depolama": "Files & Storage",
    "Ağ ve İnternet": "Network & Internet",
    "Arka Plan ve Sistem Tepsisi": "Background Execution & Tray",
    "Ses Çalma": "Audio Playback",
    "Tümüne İzin Ver": "Allow All",
    "Tümünü Engelle": "Block All",
    "Varsayılanlara Sıfırla": "Reset to Defaults",
    "Özel İzinliler": "Special Permissions",
    "Genel Masaüstü Bildirimleri": "Global Desktop Notifications",
    "Sistem genelinde tüm masaüstü bildirim açılır pencerelerini açın veya kapatın": "Enable or disable all desktop notification popups system-wide",
    "İzinler ve Bildirimler": "Permissions & Notifications",
    "Bu uygulamanın masaüstü bildirim ayarlarını yapılandırın": "Configure desktop notification settings for this application",
    "Donanım, depolama ve gizlilik erişim izinlerini yönetin": "Manage hardware, storage, and privacy access permissions",
}


class LocaleManager:
    """
    Central manager for localization in the Vitre desktop ecosystem.
    Supports GNU gettext binary catalogs (.mo) with multi-directory discovery
    and robust fallback to built-in Python dictionaries.
    """

    def __init__(self, domain: str = DEFAULT_DOMAIN):
        self.domain = domain
        self._lang: str = "tr"
        self._translations: Dict[str, gettext.NullTranslations] = {}
        self._subscribers: List[Callable[[str], None]] = []
        self._search_paths: List[Path] = []
        self._init_search_paths()
        # Initialize default language
        self.set_language("auto")

    def _init_search_paths(self):
        """Builds search path list for .mo files in priority order."""
        # 1. Debian system standard
        self._search_paths.append(Path("/usr/share/locale"))

        # 2. Project root / repository paths (development mode)
        root = Path(__file__).resolve().parent.parent.parent
        self._search_paths.append(root / "usr" / "share" / "locale")
        self._search_paths.append(root / "po")
        self._search_paths.append(Path(__file__).resolve().parent / "data")

    def add_search_path(self, path: str):
        """Adds a custom directory path for finding locale files."""
        p = Path(path)
        if p not in self._search_paths:
            self._search_paths.insert(0, p)
            self._translations.clear()

    def _find_translation(self, lang: str) -> gettext.NullTranslations:
        """Attempts to find and load a GNU gettext translation for the given language."""
        if lang in self._translations:
            return self._translations[lang]

        # Try each search path
        for p in self._search_paths:
            if not p.is_dir():
                continue
            # Try gettext standard hierarchy: <path>/<lang>/LC_MESSAGES/<domain>.mo
            mo_path = p / lang / "LC_MESSAGES" / f"{self.domain}.mo"
            if mo_path.is_file():
                try:
                    with open(mo_path, "rb") as fp:
                        trans = gettext.GNUTranslations(fp)
                        self._translations[lang] = trans
                        return trans
                except Exception:
                    pass

            # Also try flat hierarchy: <path>/<lang>.mo
            flat_mo = p / f"{lang}.mo"
            if flat_mo.is_file():
                try:
                    with open(flat_mo, "rb") as fp:
                        trans = gettext.GNUTranslations(fp)
                        self._translations[lang] = trans
                        return trans
                except Exception:
                    pass

        # Fallback to NullTranslations
        fallback = gettext.NullTranslations()
        self._translations[lang] = fallback
        return fallback

    def set_language(self, code: Optional[str] = None) -> str:
        """
        Sets the active language code.
        If code is None or 'auto', automatically detects from Debian system / environment.
        """
        prev_lang = getattr(self, "_lang", None)
        resolved = detect_locale(code)
        self._lang = resolved

        # Update Qt default locale and layout direction if Qt is running
        try:
            from PySide6.QtCore import QLocale, Qt, QLoggingCategory
            from PySide6.QtWidgets import QApplication
            QLoggingCategory.setFilterRules("qt.text.font.db=false\nqt.text.font.db.warning=false")
            QLocale.setDefault(QLocale(resolved))
            app = QApplication.instance()
            if app:
                if self.is_rtl(resolved):
                    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
                else:
                    app.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        except Exception:
            pass

        # Pre-load translation
        self._find_translation(resolved)

        # Notify subscribers
        for sub in list(self._subscribers):
            try:
                try:
                    sub(resolved)
                except TypeError:
                    sub()
            except Exception:
                pass

        # Emit to shell event bus if available and language actually changed
        if resolved != prev_lang:
            try:
                from src.vitre_shell.core.event_bus import bus
                bus.emit("language_changed", resolved)
            except Exception:
                pass

        return self._lang

    def get_language(self) -> str:
        """Returns the current active 2-letter language code."""
        return self._lang

    def get_current_language(self) -> str:
        """Alias for get_language()."""
        return self._lang

    def available_languages(self) -> List[str]:
        """Returns sorted list of available language codes."""
        langs = set(CATALOG.keys())
        # Also inspect .mo files in search paths
        for p in self._search_paths:
            if p.is_dir():
                for item in p.iterdir():
                    if item.is_dir() and (item / "LC_MESSAGES" / f"{self.domain}.mo").is_file():
                        langs.add(item.name)
                    elif item.is_file() and item.suffix == ".mo":
                        langs.add(item.stem)
        return sorted(list(langs))

    def is_rtl(self, code: Optional[str] = None) -> bool:
        """Returns True if the language is written right-to-left."""
        target = normalize_locale_code(code) if code else self._lang
        return target in RTL_LANGUAGES

    def subscribe(self, callback: Callable[[str], None]):
        """Subscribes to language change events."""
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[str], None]):
        """Unsubscribes from language change events."""
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    def translate(self, key: str, **kwargs: Any) -> str:
        """
        Translates a message string into the active language.
        Search order:
        1. GNU gettext binary translation (.mo)
        2. Built-in Python catalog for active language
        3. Built-in Python catalog for English
        4. Key itself
        Applies kwargs substitution if provided.
        """
        if not key:
            return ""

        # Map legacy Turkish keys to standard English keys
        key = _LEGACY_KEY_ALIASES.get(key, key)

        trans = self._find_translation(self._lang)
        result = trans.gettext(key)

        # If gettext did not translate (returned original key), check built-in catalog
        if result == key:
            table = CATALOG.get(self._lang, {})
            text = table.get(key)
            if text is None:
                text = CATALOG.get("en", {}).get(key, key)
            result = text

        if kwargs:
            try:
                result = result.format(**kwargs)
            except Exception:
                pass

        return result

    def ngettext(self, singular: str, plural: str, n: int, **kwargs: Any) -> str:
        """
        Translates plural forms based on quantity n.
        """
        trans = self._find_translation(self._lang)
        result = trans.ngettext(singular, plural, n)
        if result == singular or result == plural:
            result = singular if n == 1 else plural

        if kwargs or "{n}" in result or "%d" in result:
            k = dict(kwargs)
            k.setdefault("n", n)
            try:
                result = result.format(**k)
            except Exception:
                pass

        return result


# Global default manager instance
_default_manager = LocaleManager()


def get_default_manager() -> LocaleManager:
    return _default_manager


def format_localized_date(dt: Any = None, fmt: Optional[str] = None, lang: Optional[str] = None) -> str:
    """
    Formats a QDateTime, QDate, or datetime object according to the specified
    format template and active Vitre locale.
    """
    if dt is None:
        try:
            from PySide6.QtCore import QDateTime
            dt = QDateTime.currentDateTime()
        except Exception:
            import datetime
            dt = datetime.datetime.now()

    if lang is None:
        lang = _default_manager.get_language()

    if fmt is None:
        try:
            from src.vitre_shell.core.config import config
            fmt = str(config.get("panel.dateFormat", "dd.MM.yyyy"))
        except Exception:
            fmt = "dd.MM.yyyy"

    try:
        from PySide6.QtCore import QLocale, QDateTime, QDate
        loc = QLocale(lang)
        if isinstance(dt, (QDateTime, QDate)):
            res = loc.toString(dt, fmt)
            import re
            # Ensure word/month initial letter is capitalized across all scripts (e.g. september -> September, septembre -> Septembre, rujna -> Rujna)
            return re.sub(r'([^\W\d_]+)', lambda m: m.group(1)[0].upper() + m.group(1)[1:], res)
    except Exception:
        pass

    return str(dt)


def format_localized_time(dt: Any = None, fmt: Optional[str] = None, lang: Optional[str] = None) -> str:
    """
    Formats a QDateTime, QTime, or datetime object according to the specified
    format template and active Vitre locale.
    """
    if dt is None:
        try:
            from PySide6.QtCore import QDateTime
            dt = QDateTime.currentDateTime()
        except Exception:
            import datetime
            dt = datetime.datetime.now()

    if lang is None:
        lang = _default_manager.get_language()

    if fmt is None:
        try:
            from src.vitre_shell.core.config import config
            show_sec = bool(config.get("panel.showSeconds", False))
            clock_fmt = str(config.get("panel.clockFormat", "24h"))
            if clock_fmt == "12h":
                fmt = "hh:mm:ss AP" if show_sec else "hh:mm AP"
            else:
                fmt = "HH:mm:ss" if show_sec else "HH:mm"
        except Exception:
            fmt = "HH:mm"

    try:
        from PySide6.QtCore import QLocale, QDateTime, QTime
        loc = QLocale(lang)
        if isinstance(dt, (QDateTime, QTime)):
            return loc.toString(dt, fmt)
    except Exception:
        pass

    return str(dt)

