# Artan Linux & Vitre DE Internationalization (i18n) & Languages Guide

Artan Linux and the Vitre Desktop Environment feature comprehensive, global multi-language localization powered by the industry-standard **GNU gettext** architecture.

---

## 1. Supported Languages (36 Locales)

The system ships with 36 complete translation catalogs located in `po/` and compiled into `src/vitre_locales/`:

| Code | Language (Native Name) | Language (English Name) |
| :--- | :--- | :--- |
| **`tr`** | Türkçe | Turkish (Primary / Native) |
| **`en`** | English | English (Universal Base) |
| **`ar`** | العربية | Arabic |
| **`az`** | Azərbaycan dili | Azerbaijani |
| **`bs`** | Bosanski | Bosnian |
| **`cs`** | Čeština | Czech |
| **`da`** | Dansk | Danish |
| **`de`** | Deutsch | German |
| **`el`** | Ελληνικά | Greek |
| **`es`** | Español | Spanish |
| **`fa`** | فارسی | Persian |
| **`fil`**| Filipino | Filipino |
| **`fr`** | Français | French |
| **`hi`** | हिन्दी | Hindi |
| **`hr`** | Hrvatski | Croatian |
| **`hu`** | Magyar | Hungarian |
| **`id`** | Bahasa Indonesia | Indonesian |
| **`ja`** | 日本語 | Japanese |
| **`ko`** | 한국어 | Korean |
| **`ky`** | Кыргызча | Kyrgyz |
| **`la`** | Latina | Latin |
| **`nl`** | Nederlands | Dutch |
| **`no`** | Norsk | Norwegian |
| **`pl`** | Polski | Polish |
| **`pt`** | Português | Portuguese |
| **`ro`** | Română | Romanian |
| **`ru`** | Русский | Russian |
| **`sk`** | Slovenčina | Slovak |
| **`sl`** | Slovenščina | Slovenian |
| **`sq`** | Shqip | Albanian |
| **`sr`** | Српски | Serbian |
| **`sv`** | Svenska | Swedish |
| **`th`** | ไทย | Thai |
| **`ur`** | اردو | Urdu |
| **`uz`** | Oʻzbekcha | Uzbek |
| **`zh`** | 简体中文 | Simplified Chinese |

---

## 2. Localization Architecture

```
Source Code (Python)
    |
    v (xgettext extraction)
po/vitre.pot (Portable Object Template)
    |
    +---> po/tr.po  (Turkish translation)
    +---> po/de.po  (German translation)
    +---> po/fr.po  (French translation)
    |
    v (python3 scripts/compile_locales.py / msgfmt)
src/vitre_locales/languages/<lang>.mo
    |
    v (Runtime gettext lookup)
Vitre Shell & Application UI
```

1. **`po/vitre.pot`**: The master template containing all translatable user-facing strings across all Vitre applications and shell components.
2. **`po/<lang>.po`**: Language-specific editable PO catalogs containing msgid and msgstr pairs.
3. **`src/vitre_locales/languages/<lang>.mo`**: High-performance binary catalogs loaded at runtime.

---

## 3. Developer Workflow: Adding & Using Translatable Strings

### Using `_()` in Python Code:
```python
from src.vitre_shell.core.i18n import _

# Static user-facing text:
title = _("Settings")
status = _("Ready")

# Text with format variables (always use named parameters):
message = _("Found {count} files in '{folder}'").format(count=total_files, folder=dir_name)
```

> [!IMPORTANT]
> Never format strings inside the `_()` call (`_("Found %d" % n)`). Always pass the static string literal to `_()` and format the result afterward.

---

## 4. Translating & Compiling Catalogs

### Editing Translations:
Translators can use dedicated visual editors like **POEdit**, **Lokalize**, or a standard text editor to edit `po/<lang>.po`:

```po
msgid "Cancel"
msgstr "İptal"

msgid "Save As..."
msgstr "Farklı Kaydet..."
```

### Compiling into Binary Catalogs:
Run the compiler script to update binary `.mo` files:

```bash
# Using Python:
python3 scripts/compile_locales.py

# Or via Makefile:
make locales
```

---

## 5. Runtime Language Switching

- **System-wide Switching**: Set via `vitre_settings` under the **Language & Region** view. The preference is written to `~/.config/artan/settings.json` and immediately broadcasts a change event to all active client windows.
- **CLI Override**: Individual applications can be launched in any specific locale:
  ```bash
  vitre-files --locale de
  vitre-calculator --locale ja
  ```
