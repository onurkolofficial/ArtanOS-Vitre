"""
Artan Linux native shell & settings — internationalization (i18n).

UI strings are written in English as the *source* language. Each other language
provides a translation table; if a key is missing for the active language the
English source string is shown, so the UI never breaks.

Language selection order:
  1. ``config["locale"]``  (e.g. ``"tr"``, ``"de"`` or ``"auto"``)
  2. environment variables ``LANGUAGE`` / ``LC_ALL`` / ``LC_MESSAGES`` / ``LANG``
  3. the system Qt locale
"""

from PySide6.QtCore import QLocale

# Active language code (set by set_language()).
_LANG = "tr"

# Languages written right-to-left — the shell flips its layout for these.
_RTL = {"ar", "he", "fa", "ur"}

# --------------------------------------------------------------------------- #
# Translation catalog
# --------------------------------------------------------------------------- #
CATALOG = {
    "en": {
        # Shell Actions & Power
        "Lock": "Lock",
        "Suspend": "Suspend",
        "Restart": "Restart",
        "Shut Down": "Shut Down",
        "Log Out": "Log Out",
        "Power Saver": "Power Saver",
        "Balanced": "Balanced",
        "Performance": "Performance",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Off",
        "Volume: {v}%": "Volume: {v}%",
        "Muted": "Muted",
        "Battery: {pct}%": "Battery: {pct}%",
        "No Battery": "No Battery",
        "Notifications ({n})": "Notifications ({n})",
        "Do Not Disturb": "DND",
        "Search applications…": "Search applications…",
        "All": "All",
        "Volume: {v}": "Volume: {v}",
        "Volume muted": "Volume muted",
        "Brightness: {v}": "Brightness: {v}",
        "Desktop ready (native)": "Desktop ready (native)",
        "Running on PySide6.": "Running on PySide6.",
        "System Tray": "System Tray",
        "Notification Center": "Notification Center",
        "Vitre Store": "Vitre Store",
        "Files": "Files",
        "Terminal": "Terminal",
        "Settings": "Settings",

        # App Categories
        "Development": "Development",
        "Office": "Office & Documents",
        "Graphics": "Graphics & Design",
        "Multimedia": "Media & Audio",
        "Network": "Internet & Network",
        "System": "System Tools",
        "Utility": "Utilities",
        "Games": "Games",

        # Settings Navigation & Titles
        "Vitre Settings": "Vitre Settings",
        "Control Center": "Control Center",
        "Home": "Home",
        "Network & Internet": "Network & Internet",
        "Bluetooth": "Bluetooth",
        "Appearance & Theme": "Appearance & Theme",
        "Desktop & Panel": "Desktop & Panel",
        "Quick Settings & Notifications": "Quick Settings & Notifications",
        "Display & Resolution": "Display & Resolution",
        "Power Settings": "Power Settings",
        "Sound & PipeWire": "Sound & PipeWire",
        "Language & Input": "Language & Input",
        "Date & Time": "Date & Time",
        "About Artan Linux": "About Artan Linux",

        # General Settings Strings
        "Search settings…": "Search settings (e.g. Wi-Fi, Display, Sound, Battery, Theme)…",
        "Search in settings": "Search in settings",
        "Results for '{query}':": "Results for '{query}':",
        "No matching settings found.": "No matching settings found.",
        "Open →": "Open →",
        "Enabled": "Enabled",
        "Disabled": "Disabled",
        "Connected": "Connected",
        "Disconnected": "Disconnected",
        "Primary": "Primary",
        "Default": "Default",
        "Set as Default": "Set as Default",
        "Apply": "Apply",
        "Save": "Save",
        "Cancel": "Cancel",
        "Clear": "Clear",
        "Detect": "Detect",
        "Test": "Test",
        "Check for Updates": "Check for Updates",
        "Create System Report": "Create System Report",
        "Developer": "Developer",
        "Operating System": "Operating System",
        "Kernel": "Kernel",
        "Uptime": "Uptime",
        "Hardware": "Hardware Specifications",
        "Memory": "Memory (RAM)",
        "Storage": "Storage",
        "Graphics": "Graphics (GPU)",
        "Dark Theme": "Dark Theme",
        "Light Theme": "Light Theme",
        "Wallpaper": "Wallpaper",
        "Choose Custom Wallpaper…": "Choose Custom Wallpaper…",
        "Single Panel (Bottom)": "Single Panel (Bottom)",
        "Dual Panel (Top & Bottom)": "Dual Panel (Top & Bottom)",
        "Dock Size": "Dock Size",
        "Full Width": "Full Width",
        "Fit Content": "Fit Content",
        "Floating Dock": "Floating Bottom Dock",
        "Floating Top Panel": "Floating Top Panel",
        "Show seconds on panel clock": "Show seconds on panel clock",
        "Fullscreen Panel": "Fullscreen Panel",
        "Tile Columns": "Tile Columns",
        "Multi-Monitor Arrangement": "Multi-Monitor Arrangement",
        "Refresh Rate": "Refresh Rate",
        "Resolution": "Resolution",
        "Scale (DPI)": "Scale (DPI)",
        "Orientation": "Orientation",
        "Landscape": "Landscape",
        "Portrait": "Portrait",
        "Night Light": "Night Light",
        "Color Temperature": "Color Temperature",
        "HDR": "HDR (High Dynamic Range)",
        "Battery Usage": "Battery Usage",
        "Charging": "Charging",
        "On Battery": "On Battery",
        "Power Mode": "Power Mode",
        "Auto Power Saver": "Auto Power Saver",
        "Output Device": "Output Device",
        "Input Device": "Input Device",
        "Master Volume": "Master Volume",
        "Microphone Input Level": "Microphone Input Level",
        "App Volume Mixer": "App Volume Mixer",
        "System Sounds": "System Sounds",
        "Spatial Audio": "Spatial 3D Audio",
        "Restart PipeWire": "Restart PipeWire",
        "Primary Display Language": "Primary Display Language",
        "Regional Formats": "Regional Formats",
        "Keyboard Layout": "Keyboard Layout",
        "Automatic Date & Time": "Automatic Date & Time (NTP)",
        "Time Zone": "Time Zone",
        "24-Hour Time": "24-Hour Format",
        "Date Format": "Date Format",
        "User Accounts": "User Accounts",
    },
    "tr": {
        # Shell Actions & Power
        "Lock": "Kilit Ekranı",
        "Suspend": "Bekleme",
        "Restart": "Yeniden Başlat",
        "Shut Down": "Kapat",
        "Log Out": "Oturumu Kapat",
        "Power Saver": "Tasarruf",
        "Balanced": "Dengeli",
        "Performance": "Performans",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Kapalı",
        "Volume: {v}%": "Ses: {v}%",
        "Muted": "Sessiz",
        "Battery: {pct}%": "Pil: {pct}%",
        "No Battery": "Pil: Yok",
        "Notifications ({n})": "Bildirim ({n})",
        "Do Not Disturb": "Rahatsız Etme",
        "Search applications…": "Uygulama ara…",
        "All": "Tümü",
        "Volume: {v}": "Ses: {v}",
        "Volume muted": "Ses: 0 (sessiz)",
        "Brightness: {v}": "Parlaklık: {v}",
        "Desktop ready (native)": "Masaüstü (native) hazır",
        "Running on PySide6.": "PySide6 ile çalışıyor.",
        "System Tray": "Sistem Tepsisi",
        "Notification Center": "Bildirim Merkezi",
        "Vitre Store": "Vitre Mağaza",
        "Files": "Dosyalar",
        "Terminal": "Terminal",
        "Settings": "Ayarlar",

        # App Categories
        "Development": "Geliştirme",
        "Office": "Ofis ve Belgeler",
        "Graphics": "Grafik ve Tasarım",
        "Multimedia": "Medya ve Ses",
        "Network": "İnternet ve Ağ",
        "System": "Sistem Araçları",
        "Utility": "Yardımcı Programlar",
        "Games": "Oyunlar",

        # Settings Navigation & Titles
        "Vitre Settings": "Vitre Ayarlar",
        "Control Center": "Kontrol Merkezi",
        "Home": "Giriş",
        "Network & Internet": "Ağ ve İnternet",
        "Bluetooth": "Bluetooth",
        "Appearance & Theme": "Görünüm ve Tema",
        "Desktop & Panel": "Masaüstü ve Panel",
        "Quick Settings & Notifications": "Hızlı Ayarlar ve Bildirim",
        "Display & Resolution": "Ekran",
        "Power Settings": "Güç Ayarları",
        "Sound & PipeWire": "Ses ve PipeWire",
        "Language & Input": "Dil ve Giriş",
        "Date & Time": "Tarih ve Saat",
        "About Artan Linux": "Artan Linux Hakkında",

        # General Settings Strings
        "Search settings…": "Ayarlarda ara (Örn: Wi-Fi, Monitör, Ses, Pil, Tema, Klavye)…",
        "Search in settings": "Ayarlarda Ara",
        "Results for '{query}':": "'{query}' için Arama Sonuçları:",
        "No matching settings found.": "Eşleşen herhangi bir ayar bulunamadı.",
        "Open →": "Aç →",
        "Enabled": "Açık",
        "Disabled": "Kapalı",
        "Connected": "Bağlandı",
        "Disconnected": "Bağlantı Kesildi",
        "Primary": "Birincil",
        "Default": "Varsayılan",
        "Set as Default": "Varsayılan Yap",
        "Apply": "Uygula",
        "Save": "Kaydet",
        "Cancel": "İptal",
        "Clear": "Temizle",
        "Detect": "Algıla",
        "Test": "Sına",
        "Check for Updates": "Güncellemeleri Denetle",
        "Create System Report": "Sistem Raporu Oluştur",
        "Developer": "Geliştirici",
        "Operating System": "İşletim Sistemi",
        "Kernel": "Linux Çekirdeği",
        "Uptime": "Çalışma Süresi",
        "Hardware": "Donanım Özellikleri",
        "Memory": "Bellek (RAM)",
        "Storage": "Depolama Alanı",
        "Graphics": "Grafik Kartı (GPU)",
        "Dark Theme": "Koyu Tema",
        "Light Theme": "Açık Tema",
        "Wallpaper": "Duvar Kağıdı",
        "Choose Custom Wallpaper…": "Özel Duvar Kağıdı Seç…",
        "Single Panel (Bottom)": "Alt Çubuk (Tek Panel)",
        "Dual Panel (Top & Bottom)": "Alt ve Üst Çubuk (Çift Panel)",
        "Dock Size": "Alt Çubuk Boyutu",
        "Full Width": "Tam Genişlik",
        "Fit Content": "İçerik",
        "Floating Dock": "Yüzen Alt Panel",
        "Floating Top Panel": "Yüzen Üst Panel",
        "Show seconds on panel clock": "Panel saatinde saniyeyi göster",
        "Fullscreen Panel": "Tam Ekran Panel",
        "Tile Columns": "Buton Sütun Sayısı",
        "Multi-Monitor Arrangement": "Monitör Düzeni ve Yerleşimi",
        "Refresh Rate": "Ekran Yenileme Hızı (Hz)",
        "Resolution": "Ekran Çözünürlüğü",
        "Scale (DPI)": "Ekran Ölçekleme (DPI)",
        "Orientation": "Ekran Yönlendirmesi",
        "Landscape": "Yatay",
        "Portrait": "Dikey",
        "Night Light": "Gece Işığı (Mavi Işık Filtresi)",
        "Color Temperature": "Renk Sıcaklığı",
        "HDR": "HDR (Yüksek Dinamik Aralık)",
        "Battery Usage": "Batarya Kullanımı",
        "Charging": "Şarj Oluyor",
        "On Battery": "Pilde",
        "Power Mode": "Güç Modu",
        "Auto Power Saver": "Otomatik Güç Tasarrufu",
        "Output Device": "Varsayılan Çıkış Aygıtı",
        "Input Device": "Giriş Aygıtı (Mikrofon)",
        "Master Volume": "Ana Ses Düzeyi",
        "Microphone Input Level": "Mikrofon Giriş Seviyesi",
        "App Volume Mixer": "Aktif Uygulamaların Ses Seviyeleri",
        "System Sounds": "Sistem Sesleri ve Bildirim Efektleri",
        "Spatial Audio": "Uzamsal 3D Ses (Spatial Audio)",
        "Restart PipeWire": "PipeWire Yeniden Başlat",
        "Primary Display Language": "Birincil Görüntü Dili",
        "Regional Formats": "Bölgesel Standartlar ve Biçimler",
        "Keyboard Layout": "Etkin Klavye Düzeni",
        "Automatic Date & Time": "Otomatik Tarih ve Saat",
        "Time Zone": "Saat Dilimi",
        "24-Hour Time": "24 Saat Biçimini Kullan",
        "Date Format": "Tarih Gösterim Biçimi",
        "User Accounts": "Kullanıcı Hesapları",
    },
    "de": {
        "Lock": "Bildschirm sperren",
        "Suspend": "Bereitschaft",
        "Restart": "Neustart",
        "Shut Down": "Herunterfahren",
        "Log Out": "Abmelden",
        "Power Saver": "Energiesparen",
        "Balanced": "Ausgeglichen",
        "Performance": "Leistung",
        "Wi-Fi: {ssid}": "WLAN: {ssid}",
        "Wi-Fi: Off": "WLAN: Aus",
        "Volume: {v}%": "Lautstärke: {v}%",
        "Muted": "Stumm",
        "Battery: {pct}%": "Akku: {pct}%",
        "No Battery": "Kein Akku",
        "Notifications ({n})": "Benachrichtigungen ({n})",
        "Do Not Disturb": "Nicht stören",
        "Search applications…": "Anwendungen suchen…",
        "All": "Alle",
        "Volume: {v}": "Lautstärke: {v}",
        "Volume muted": "Lautstärke: stumm",
        "Brightness: {v}": "Helligkeit: {v}",
        "Desktop ready (native)": "Desktop bereit (native)",
        "Running on PySide6.": "Läuft auf PySide6.",
        "System Tray": "Systemleiste",
        "Notification Center": "Benachrichtigungszentrum",
        "Vitre Store": "Vitre Store",
        "Files": "Dateien",
        "Terminal": "Terminal",
        "Settings": "Einstellungen",
        "Vitre Settings": "Artan Linux Einstellungen",
        "Control Center": "Kontrollzentrum",
        "Home": "Startseite",
        "Network & Internet": "Netzwerk & Internet",
        "Bluetooth": "Bluetooth",
        "Appearance & Theme": "Erscheinungsbild & Theme",
        "Desktop & Panel": "Desktop & Leiste",
        "Quick Settings & Notifications": "Schnelleinstellungen",
        "Display & Resolution": "Anzeige & Auflösung",
        "Power Settings": "Energieverwaltung",
        "Sound & PipeWire": "Ton & PipeWire",
        "Language & Input": "Sprache & Eingabe",
        "Date & Time": "Datum & Uhrzeit",
        "About Artan Linux": "Über Artan Linux",
        "Search settings…": "Einstellungen durchsuchen…",
        "Apply": "Anwenden",
        "Default": "Standard",
        "Set as Default": "Als Standard festlegen",
        "Clear": "Löschen",
    },
    "fr": {
        "Lock": "Verrouiller",
        "Suspend": "Mise en veille",
        "Restart": "Redémarrer",
        "Shut Down": "Éteindre",
        "Log Out": "Déconnexion",
        "Power Saver": "Économie d'énergie",
        "Balanced": "Équilibré",
        "Performance": "Performance",
        "Wi-Fi: {ssid}": "Wi-Fi : {ssid}",
        "Wi-Fi: Off": "Wi-Fi : Arrêté",
        "Volume: {v}%": "Volume : {v} %",
        "Muted": "Muet",
        "Battery: {pct}%": "Batterie : {pct} %",
        "No Battery": "Pas de batterie",
        "Notifications ({n})": "Notifications ({n})",
        "Do Not Disturb": "Ne pas déranger",
        "Search applications…": "Rechercher des applications…",
        "All": "Tout",
        "Volume: {v}": "Volume : {v}",
        "Volume muted": "Volume : coupé",
        "Brightness: {v}": "Luminosité : {v}",
        "Desktop ready (native)": "Bureau prêt (natif)",
        "Running on PySide6.": "Fonctionne avec PySide6.",
        "System Tray": "Zone de notification",
        "Notification Center": "Centre de notifications",
        "Vitre Store": "Boutique Artan Linux",
        "Files": "Fichiers",
        "Terminal": "Terminal",
        "Settings": "Paramètres",
        "Vitre Settings": "Paramètres Artan Linux",
        "Control Center": "Centre de contrôle",
        "Home": "Accueil",
        "Network & Internet": "Réseau & Internet",
        "Bluetooth": "Bluetooth",
        "Appearance & Theme": "Apparence & Thème",
        "Desktop & Panel": "Bureau & Panneau",
        "Quick Settings & Notifications": "Paramètres rapides",
        "Display & Resolution": "Affichage & Résolution",
        "Power Settings": "Alimentation",
        "Sound & PipeWire": "Son & PipeWire",
        "Language & Input": "Langue & Saisie",
        "Date & Time": "Date & Heure",
        "About Artan Linux": "À propos de Artan Linux",
        "Search settings…": "Rechercher dans les paramètres…",
        "Apply": "Appliquer",
        "Default": "Par défaut",
        "Set as Default": "Définir par défaut",
        "Clear": "Effacer",
    },
    "es": {
        "Lock": "Bloquear",
        "Suspend": "Suspender",
        "Restart": "Reiniciar",
        "Shut Down": "Apagar",
        "Log Out": "Cerrar sesión",
        "Power Saver": "Ahorro de energía",
        "Balanced": "Equilibrado",
        "Performance": "Rendimiento",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Apagado",
        "Volume: {v}%": "Volumen: {v}%",
        "Muted": "Silenciado",
        "Battery: {pct}%": "Batería: {pct}%",
        "No Battery": "Sin batería",
        "Notifications ({n})": "Notificaciones ({n})",
        "Do Not Disturb": "No molestar",
        "Search applications…": "Buscar aplicaciones…",
        "All": "Todas",
        "Volume: {v}": "Volumen: {v}",
        "Volume muted": "Volumen: silencio",
        "Brightness: {v}": "Brillo: {v}",
        "Desktop ready (native)": "Escritorio listo (nativo)",
        "Running on PySide6.": "Ejecutándose en PySide6.",
        "System Tray": "Bandeja del sistema",
        "Notification Center": "Centro de notificaciones",
        "Vitre Store": "Tienda Artan Linux",
        "Files": "Archivos",
        "Terminal": "Terminal",
        "Settings": "Configuración",
        "Vitre Settings": "Configuración de Artan Linux",
        "Control Center": "Centro de control",
        "Home": "Inicio",
        "Network & Internet": "Red e Internet",
        "Bluetooth": "Bluetooth",
        "Appearance & Theme": "Apariencia y Tema",
        "Desktop & Panel": "Escritorio y Panel",
        "Quick Settings & Notifications": "Ajustes rápidos",
        "Display & Resolution": "Pantalla y Resolución",
        "Power Settings": "Energía",
        "Sound & PipeWire": "Sonido y PipeWire",
        "Language & Input": "Idioma y Entrada",
        "Date & Time": "Fecha y Hora",
        "About Artan Linux": "Acerca de Artan Linux",
        "Search settings…": "Buscar en configuración…",
        "Apply": "Aplicar",
        "Default": "Predeterminado",
        "Set as Default": "Establecer como predeterminado",
        "Clear": "Limpiar",
    },
    "az": {
        "Lock": "Kilidlə",
        "Suspend": "Gözləmə",
        "Restart": "Yenidən Başlat",
        "Shut Down": "Söndür",
        "Log Out": "Çıxış",
        "Power Saver": "Enerjiyə Qənaət",
        "Balanced": "Balanslaşdırılmış",
        "Performance": "Performans",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Söndürülüb",
        "Volume: {v}%": "Səs: {v}%",
        "Muted": "Səssiz",
        "Battery: {pct}%": "Batareya: {pct}%",
        "No Battery": "Batareya Yoxdur",
        "Notifications ({n})": "Bildirişlər ({n})",
        "Do Not Disturb": "Narahat Etməyin",
        "Search applications…": "Tətbiqləri axtarın…",
        "All": "Hamısı",
        "Volume: {v}": "Səs: {v}",
        "Volume muted": "Səssiz rejim",
        "Brightness: {v}": "Parlaqlıq: {v}",
        "Desktop ready (native)": "İş masası hazırdır",
        "Running on PySide6.": "PySide6 ilə işləyir.",
        "System Tray": "Sistem Paneli",
        "Notification Center": "Bildiriş Mərkəzi",
        "Vitre Store": "Vitre Mağaza",
        "Files": "Fayllar",
        "Terminal": "Terminal",
        "Settings": "Tənzimləmələr",
        "Vitre Settings": "Artan Linux Tənzimləmələri",
        "Control Center": "İdarəetmə Mərkəzi",
        "Home": "Əsas Səhifə",
        "Network & Internet": "Şəbəkə və İnternet",
        "Bluetooth": "Bluetooth",
        "Appearance & Theme": "Görünüş və Mövzu",
        "Desktop & Panel": "İş Masası və Panel",
        "Quick Settings & Notifications": "Sürətli Tənzimləmələr",
        "Display & Resolution": "Ekran və Qətnamə",
        "Power Settings": "Enerji Tənzimləmələri",
        "Sound & PipeWire": "Səs və PipeWire",
        "Language & Input": "Dil və Giriş",
        "Date & Time": "Tarix və Saat",
        "About Artan Linux": "Artan Linux Haqqında",
        "Search settings…": "Tənzimləmələrdə axtarın…",
        "Apply": "Tətbiq et",
        "Default": "Defolt",
        "Set as Default": "Defolt təyin et",
        "Clear": "Təmizlə",
    }
}


def get_current_language() -> str:
    """Return the active 2-letter language code (e.g. 'en', 'tr', 'de')."""
    return _LANG


def set_language(code: str = None) -> str:
    """Set the active language.

    When *code* is ``None`` or ``"auto"``, the language is detected from the
    environment / system locale. Returns the active code.
    """
    global _LANG
    if not code or code == "auto":
        code = _detect()
    # Normalize 'tr_TR' -> 'tr'
    if "_" in code:
        code = code.split("_")[0].lower()
    _LANG = code
    try:
        QLocale.setDefault(QLocale(code))
    except Exception:
        pass
    return _LANG


def available_languages() -> list:
    """Return the list of all language codes defined in CATALOG."""
    return sorted(list(CATALOG.keys()))


def is_rtl(code: str = None) -> bool:
    return (code or _LANG) in _RTL


def _detect() -> str:
    import os
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "")
        if val:
            first = val.split(":")[0].split(".")[0]
            lang = first.split("_")[0].lower()
            if lang:
                return lang
    return QLocale().name().split("_")[0].lower()


def _(key: str, **kwargs) -> str:
    """Translate *key* into the active language.

    Falls back to the English source string (and finally to *key* itself) when
    no translation exists. ``kwargs`` are substituted into the result.
    """
    table = CATALOG.get(_LANG, CATALOG.get("en", {}))
    text = table.get(key)
    if text is None:
        text = CATALOG.get("en", {}).get(key, key)
    if kwargs:
        try:
            text = text.format(**kwargs)
        except Exception:
            pass
    return text
