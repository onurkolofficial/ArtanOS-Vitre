"""
LinOS native shell — internationalization (i18n).

UI strings are written in English as the *source* language. Each other language
provides a translation table; if a key is missing for the active language the
English source string is shown, so the UI never breaks.

Language selection order:
  1. ``config["locale"]``  (e.g. ``"tr"``, ``"de"`` or ``"auto"``)
  2. environment variables ``LANGUAGE`` / ``LC_ALL`` / ``LC_MESSAGES`` / ``LANG``
  3. the system Qt locale

To add a language, append a new ``"<code>": { ... }`` entry to CATALOG below
(keep the same keys). The clock/date and number formatting follow the active
language automatically via QLocale.
"""

from PySide6.QtCore import QLocale

# Active language code (set by set_language()).
_LANG = "en"

# Languages written right-to-left — the shell flips its layout for these.
_RTL = {"ar", "he", "fa", "ur"}

# --------------------------------------------------------------------------- #
# Translation catalog
# --------------------------------------------------------------------------- #
CATALOG = {
    "en": {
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
    },
    "tr": {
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
    },
    "it": {
        "Lock": "Blocca schermo",
        "Suspend": "Sospendi",
        "Restart": "Riavvia",
        "Shut Down": "Spegni",
        "Log Out": "Termina sessione",
        "Power Saver": "Risparmio energetico",
        "Balanced": "Bilanciato",
        "Performance": "Prestazioni",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Disattivato",
        "Volume: {v}%": "Volume: {v}%",
        "Muted": "Disattivato",
        "Battery: {pct}%": "Batteria: {pct}%",
        "No Battery": "Nessuna batteria",
        "Notifications ({n})": "Notifiche ({n})",
        "Do Not Disturb": "Non disturbare",
        "Search applications…": "Cerca applicazioni…",
        "All": "Tutte",
        "Volume: {v}": "Volume: {v}",
        "Volume muted": "Volume: disattivato",
        "Brightness: {v}": "Luminosità: {v}",
        "Desktop ready (native)": "Desktop pronto (nativo)",
        "Running on PySide6.": "In esecuzione su PySide6.",
    },
    "pt": {
        "Lock": "Bloquear tela",
        "Suspend": "Suspender",
        "Restart": "Reiniciar",
        "Shut Down": "Desligar",
        "Log Out": "Encerrar sessão",
        "Power Saver": "Economia de energia",
        "Balanced": "Equilibrado",
        "Performance": "Desempenho",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Desligado",
        "Volume: {v}%": "Volume: {v}%",
        "Muted": "Mudo",
        "Battery: {pct}%": "Bateria: {pct}%",
        "No Battery": "Sem bateria",
        "Notifications ({n})": "Notificações ({n})",
        "Do Not Disturb": "Não perturbar",
        "Search applications…": "Pesquisar aplicativos…",
        "All": "Todas",
        "Volume: {v}": "Volume: {v}",
        "Volume muted": "Volume: mudo",
        "Brightness: {v}": "Brilho: {v}",
        "Desktop ready (native)": "Área de trabalho pronta (nativo)",
        "Running on PySide6.": "Executando em PySide6.",
    },
    "ru": {
        "Lock": "Заблокировать экран",
        "Suspend": "Сон",
        "Restart": "Перезагрузка",
        "Shut Down": "Выключить",
        "Log Out": "Выйти",
        "Power Saver": "Энергосбережение",
        "Balanced": "Сбалансированный",
        "Performance": "Производительность",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Выкл.",
        "Volume: {v}%": "Громкость: {v}%",
        "Muted": "Без звука",
        "Battery: {pct}%": "Батарея: {pct}%",
        "No Battery": "Нет батареи",
        "Notifications ({n})": "Уведомления ({n})",
        "Do Not Disturb": "Не беспокоить",
        "Search applications…": "Поиск приложений…",
        "All": "Все",
        "Volume: {v}": "Громкость: {v}",
        "Volume muted": "Громкость: выкл.",
        "Brightness: {v}": "Яркость: {v}",
        "Desktop ready (native)": "Рабочий стол готов (native)",
        "Running on PySide6.": "Работает на PySide6.",
    },
    "nl": {
        "Lock": "Scherm vergrendelen",
        "Suspend": "Pauzestand",
        "Restart": "Herstarten",
        "Shut Down": "Afsluiten",
        "Log Out": "Afmelden",
        "Power Saver": "Energiebesparing",
        "Balanced": "Gebalanceerd",
        "Performance": "Prestaties",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: Uit",
        "Volume: {v}%": "Volume: {v}%",
        "Muted": "Gedempt",
        "Battery: {pct}%": "Accu: {pct}%",
        "No Battery": "Geen accu",
        "Notifications ({n})": "Meldingen ({n})",
        "Do Not Disturb": "Niet storen",
        "Search applications…": "Toepassingen zoeken…",
        "All": "Alle",
        "Volume: {v}": "Volume: {v}",
        "Volume muted": "Volume: gedempt",
        "Brightness: {v}": "Helderheid: {v}",
        "Desktop ready (native)": "Bureaublad klaar (native)",
        "Running on PySide6.": "Draait op PySide6.",
    },
    "zh": {
        "Lock": "锁定屏幕",
        "Suspend": "挂起",
        "Restart": "重新启动",
        "Shut Down": "关机",
        "Log Out": "注销",
        "Power Saver": "省电模式",
        "Balanced": "均衡",
        "Performance": "性能",
        "Wi-Fi: {ssid}": "Wi-Fi：{ssid}",
        "Wi-Fi: Off": "Wi-Fi：关闭",
        "Volume: {v}%": "音量：{v}%",
        "Muted": "静音",
        "Battery: {pct}%": "电池：{pct}%",
        "No Battery": "无电池",
        "Notifications ({n})": "通知 ({n})",
        "Do Not Disturb": "勿扰",
        "Search applications…": "搜索应用程序…",
        "All": "全部",
        "Volume: {v}": "音量：{v}",
        "Volume muted": "音量：静音",
        "Brightness: {v}": "亮度：{v}",
        "Desktop ready (native)": "桌面就绪（原生）",
        "Running on PySide6.": "运行于 PySide6。",
    },
    "ja": {
        "Lock": "画面をロック",
        "Suspend": "サスペンド",
        "Restart": "再起動",
        "Shut Down": "シャットダウン",
        "Log Out": "ログアウト",
        "Power Saver": "省電力",
        "Balanced": "バランス",
        "Performance": "高パフォーマンス",
        "Wi-Fi: {ssid}": "Wi-Fi: {ssid}",
        "Wi-Fi: Off": "Wi-Fi: オフ",
        "Volume: {v}%": "音量: {v}%",
        "Muted": "ミュート",
        "Battery: {pct}%": "バッテリー: {pct}%",
        "No Battery": "バッテリーなし",
        "Notifications ({n})": "通知 ({n})",
        "Do Not Disturb": "おやすみモード",
        "Search applications…": "アプリを検索…",
        "All": "すべて",
        "Volume: {v}": "音量: {v}",
        "Volume muted": "音量: ミュート",
        "Brightness: {v}": "明るさ: {v}",
        "Desktop ready (native)": "デスクトップ準備完了（ネイティブ）",
        "Running on PySide6.": "PySide6 で動作中。",
    },
    "ar": {
        "Lock": "قفل الشاشة",
        "Suspend": "إسبات",
        "Restart": "إعادة التشغيل",
        "Shut Down": "إيقاف التشغيل",
        "Log Out": "تسجيل الخروج",
        "Power Saver": "توفير الطاقة",
        "Balanced": "متوازن",
        "Performance": "أداء",
        "Wi-Fi: {ssid}": "واي فاي: {ssid}",
        "Wi-Fi: Off": "واي فاي: متوقف",
        "Volume: {v}%": "مستوى الصوت: {v}%",
        "Muted": "كتم",
        "Battery: {pct}%": "البطارية: {pct}%",
        "No Battery": "لا توجد بطارية",
        "Notifications ({n})": "الإشعارات ({n})",
        "Do Not Disturb": "عدم الإزعاج",
        "Search applications…": "ابحث عن التطبيقات…",
        "All": "الكل",
        "Volume: {v}": "مستوى الصوت: {v}",
        "Volume muted": "مستوى الصوت: كتم",
        "Brightness: {v}": "السطوع: {v}",
        "Desktop ready (native)": "سطح المكتب جاهز (أصلي)",
        "Running on PySide6.": "يعمل على PySide6.",
    },
}


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def available_languages() -> list:
    """Return the list of supported language codes (includes 'en')."""
    return sorted(CATALOG.keys())


def current_language() -> str:
    return _LANG


def set_language(code: str = "auto") -> str:
    """Select the active language. Returns the resolved language code."""
    global _LANG
    code = (code or "auto").strip().lower()
    if code in ("auto", ""):
        code = _detect()
    _LANG = code
    try:
        QLocale.setDefault(QLocale(code))
    except Exception:
        # Unknown locale code — keep English wording, system formatting.
        pass
    return _LANG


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
    table = CATALOG.get(_LANG, CATALOG["en"])
    text = table.get(key)
    if text is None:
        text = CATALOG["en"].get(key, key)
    if kwargs:
        try:
            text = text.format(**kwargs)
        except Exception:
            pass
    return text
