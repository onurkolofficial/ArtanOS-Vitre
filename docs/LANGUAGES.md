# 🌐 Artan Linux & Vitre DE Internationalization (i18n) & Localization Guide

This guide describes the architecture, catalog structure, translation workflow, compilation pipeline, and UI best practices for internationalization (i18n) and localization (l10n) in the Vitre Desktop Environment.

[🇹🇷 Türkçe sürüm](LANGUAGES.tr.md)

---

## Table of Contents

- [1. Architecture & Overview](#1-architecture--overview)
- [2. Catalog Structure & Supported Languages](#2-catalog-structure--supported-languages)
- [3. Canonical English Key Standard & Parity](#3-canonical-english-key-standard--parity)
- [4. Adding & Updating Translations](#4-adding--updating-translations)
- [5. Adding a New Language](#5-adding-a-new-language)
- [6. Compilation Pipeline (`compile_locales.py`)](#6-compilation-pipeline-compile_localespy)
- [7. UI Integration & Critical Gotchas](#7-ui-integration--critical-gotchas)
- [8. Testing & Quality Assurance](#8-testing--quality-assurance)

---

## 1. Architecture & Overview

Vitre DE uses a unified, multi-tiered localization engine located in `src/vitre_locales`. The system combines GNU gettext binary catalogs (`.mo`) with a pure-Python dictionary fallback, Debian system locale detection, dynamic RTL layout switching, and live runtime retranslation.

```
┌─────────────────────────────────────────────────────────────┐
│                    Vitre UI Components                      │
│      _("Settings"), _("Wi-Fi: {ssid}", ssid=x), etc.        │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                  src/vitre_locales Engine                   │
│   1. Check GNU gettext .mo (/usr/share/locale, po/)         │
│   2. Fallback to Python Catalog (CATALOG[lang][key])        │
│   3. Fallback to English Catalog (CATALOG["en"][key])       │
│   4. Fallback to Raw msgid Key                              │
└──────────────────────────────┬──────────────────────────────┘
                               │
          ┌────────────────────┴────────────────────┐
          ▼                                         ▼
┌───────────────────────┐                 ┌───────────────────┐
│ System Detection      │                 │ Qt Dynamic Engine │
│ - /etc/default/locale │                 │ - RTL direction   │
│ - LC_ALL / LANG       │                 │ - Subscriber hook │
└───────────────────────┘                 └───────────────────┘
```

### Search and Fallback Hierarchy

When `_("Some Text")` is invoked, the translation resolution order is:

1. **GNU gettext Binary (`.mo`)**:
   - `/usr/share/locale/<lang>/LC_MESSAGES/vitre.mo` (Debian production)
   - `<repo_root>/usr/share/locale/<lang>/LC_MESSAGES/vitre.mo` (Local build)
   - `<repo_root>/po/<lang>.mo` (Local flat development)
2. **Modular Python Catalog**: `src/vitre_locales/languages/<lang>.py`
3. **English Fallback Catalog**: `src/vitre_locales/languages/en.py`
4. **Key Itself**: Original English string.

### RTL (Right-to-Left) Support

Languages such as Arabic (`ar`), Persian (`fa`), and Urdu (`ur`) are automatically identified as RTL. The `RTL_LANGUAGES` set in `core.py` also lists `he` (Hebrew) so that adding a Hebrew catalog later needs no further changes. Calling `set_language("ar")` automatically configures Qt's layout direction:

```python
app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
```

---

## 2. Catalog Structure & Supported Languages

Translations are organized in a modular structure under `src/vitre_locales/languages/`. The monolithic `catalogs.py` file has been refactored into modular per-language files while maintaining a backward-compatible shim.

```
src/vitre_locales/
├── __init__.py           # Public API: _, ngettext, set_language, etc.
├── core.py               # LocaleManager, gettext loader, fallback logic
├── detector.py           # Debian locale detector & normalizer
├── catalogs.py           # Backward compatibility shim (re-exports CATALOG)
└── languages/
    ├── __init__.py       # Aggregates and exports CATALOG dict (all 36 languages)
    ├── en.py             # Canonical English base catalog
    ├── tr.py             # Turkish translations
    ├── de.py             # German translations
    ├── fr.py             # French translations
    ├── es.py             # Spanish translations
    ├── ru.py             # Russian translations
    ├── az.py             # Azerbaijani translations
    └── ... (36 languages in total)
```

### List of 36 Supported Languages

| Code | Language | Native Name | Direction |
| :--- | :--- | :--- | :--- |
| `ar` | Arabic | العربية | RTL |
| `az` | Azerbaijani | Azərbaycan dili | LTR |
| `bs` | Bosnian | Bosanski | LTR |
| `cs` | Czech | Čeština | LTR |
| `da` | Danish | Dansk | LTR |
| `de` | German | Deutsch | LTR |
| `el` | Greek | Ελληνικά | LTR |
| `en` | English (Source) | English | LTR |
| `es` | Spanish | Español | LTR |
| `fa` | Persian / Farsi | فارسی | RTL |
| `fil` | Filipino | Filipino | LTR |
| `fr` | French | Français | LTR |
| `hi` | Hindi | हिन्दी | LTR |
| `hr` | Croatian | Hrvatski | LTR |
| `hu` | Hungarian | Magyar | LTR |
| `id` | Indonesian | Bahasa Indonesia | LTR |
| `ja` | Japanese | 日本語 | LTR |
| `ko` | Korean | 한국어 | LTR |
| `ky` | Kyrgyz | Кыргызча | LTR |
| `la` | Latin | Latina | LTR |
| `nl` | Dutch | Nederlands | LTR |
| `no` | Norwegian | Norsk | LTR |
| `pl` | Polish | Polski | LTR |
| `pt` | Portuguese | Português | LTR |
| `ro` | Romanian | Română | LTR |
| `ru` | Russian | Русский | LTR |
| `sk` | Slovak | Slovenčina | LTR |
| `sl` | Slovenian | Slovenščina | LTR |
| `sq` | Albanian | Shqip | LTR |
| `sr` | Serbian | Српски / Srpski | LTR |
| `sv` | Swedish | Svenska | LTR |
| `th` | Thai | ไทย | LTR |
| `tr` | Turkish | Türkçe | LTR |
| `ur` | Urdu | اردو | RTL |
| `uz` | Uzbek | Oʻzbekcha | LTR |
| `zh` | Simplified Chinese | 简体中文 | LTR |

---

## 3. Canonical English Key Standard & Parity

### Canonical Key Rules

1. **English Only**: All translation keys (`msgid`) **MUST** be written in standard English. Hardcoded non-English keys (e.g. Turkish keys) are prohibited.
2. **Proper Capitalization**: Use standard Title Case or Sentence case matching UI context (e.g., `"Appearance & Theme"`, `"Select File"`, `"This folder is empty"`).
3. **No Trailing Whitespace**: Keep keys clean without trailing spaces.

```python
# ❌ INCORRECT (Non-English or ambiguous keys)
_("Ayarlar")
_("Görünüm ve Tema")
_("open_file_btn")

# ✅ CORRECT (Canonical English keys)
_("Settings")
_("Appearance & Theme")
_("Open")
```

### Strict 100% Key Parity Policy

Every single language catalog in `src/vitre_locales/languages/<lang>.py` **MUST** contain the exact same set and number of keys as `en.py`.

- If a key is added, it must be added to all 36 files.
- If a native translation is not yet available, the English text is used as an interim value until translated.
- Parity is strictly asserted in automated test suites:

```python
en_keys = set(CATALOG["en"].keys())
for lang, table in CATALOG.items():
    assert len(table) == len(en_keys)
    assert set(table.keys()) == en_keys
```

---

## 4. Adding & Updating Translations

### Step 1: Wrap Strings in UI Code

Import the `_` helper from `src.vitre_locales`:

```python
from src.vitre_locales import _

label = QLabel(_("Display Settings"))
button = QPushButton(_("Save Changes"))
```

For dynamic values, use named kwargs formatting:

```python
status_text = _("Connected to {network}", network=ssid)
battery_text = _("Battery: {level}%", level=percent)
```

For plural forms, use `ngettext`:

```python
from src.vitre_locales import ngettext

msg = ngettext("{n} item selected", "{n} items selected", count)
```

### Step 2: Add Keys to Catalogs

1. Add the key and definition to `src/vitre_locales/languages/en.py`:
   ```python
   "Display Settings": "Display Settings",
   ```
2. Add the translation to `src/vitre_locales/languages/tr.py`:
   ```python
   "Display Settings": "Ekran Ayarları",
   ```
3. Propagate the key to the remaining 34 language files in `src/vitre_locales/languages/*.py`.

### Step 3: Compile Locales

Run the pure-Python compiler script:

```bash
python scripts/compile_locales.py
# or using Makefile:
make locales
```

---

## 5. Adding a New Language

To add support for a new language (e.g., Hebrew `he`, which is already declared RTL in `core.py` but has no catalog yet):

1. **Create the Catalog Module**:
   Create `src/vitre_locales/languages/he.py`:
   ```python
   from typing import Dict

   CATALOG: Dict[str, str] = {
       "Settings": "הגדרות",
       # ... copy all canonical keys and translate
   }
   ```

2. **Register in Aggregator**:
   Update `src/vitre_locales/languages/__init__.py`:
   ```python
   from . import (
       ar, az, bs, cs, da, de, el, en, es, ...
   )

   CATALOG: Dict[str, Dict[str, str]] = {
       # ...
       "he": he.CATALOG,
   }
   ```

3. **Check RTL Classification**:
   If the language is written right-to-left, add its code to `RTL_LANGUAGES` in `src/vitre_locales/core.py`.

4. **Compile and Verify**:
   ```bash
   python scripts/compile_locales.py
   python -m unittest tests.test_vitre_locales -v
   ```

---

## 6. Compilation Pipeline (`compile_locales.py`)

The Vitre ecosystem includes a standalone, pure-Python GNU gettext `.po` generator and binary `.mo` compiler (`scripts/compile_locales.py`).

### Zero External Dependencies

Standard Linux distributions typically require `gettext` and `msgfmt` binaries. Vitre's compiler implements the binary `.mo` format specification directly in pure Python using `struct.pack`. This allows compilation to run seamlessly on:
- Debian / Ubuntu build servers
- Windows development environments
- macOS systems
- Bare Python virtual environments without OS package managers

### Output Artifacts

Running `python scripts/compile_locales.py` produces:

| Path | Purpose | Format |
| :--- | :--- | :--- |
| `po/vitre.pot` | Master translation template | Standard GNU gettext POT |
| `po/<lang>.po` | Human-readable PO translation files | Standard GNU gettext PO |
| `po/<lang>.mo` | Flat local development binaries | Standard GNU gettext MO |
| `usr/share/locale/<lang>/LC_MESSAGES/vitre.mo` | System hierarchy packaged into Debian packages | Standard GNU gettext MO |

---

## 7. UI Integration & Critical Gotchas

### ⚠️ Python Variable Shadowing (`UnboundLocalError`)

In Python, assigning to any variable inside a function marks that variable as local to the entire function scope. If you unpack a throwaway variable to `_` in a method that also calls `_("...")`, Python will treat `_` as an unassigned local variable, crashing with:

```text
UnboundLocalError: cannot access local variable '_' where it is not associated with a value
```

#### The Culprit Code
```python
# ❌ DANGEROUS: assigning to _ shadows the gettext _ function!
file_path, _ = QVitreFileDialog.getOpenFileName(self, _("Open File"))

for _, item in enumerate(items):
    print(_("Item: {x}", x=item))
```

#### The Safe Pattern
```python
# ✅ SAFE: use _filter, _unused, _btn, or _idx instead
file_path, _filter = QVitreFileDialog.getOpenFileName(self, _("Open File"))

for _idx, item in enumerate(items):
    print(_("Item: {x}", x=item))
```

---

### ⚠️ Qt Mnemonic Accelerator (`&`) Rendering

Qt widgets (`QPushButton`, `QLabel`, `QAction`, `QCheckBox`, etc.) treat an unescaped single ampersand (`&`) as a keyboard accelerator mnemonic, which renders the next character as an underlined letter and intercepts keyboard shortcuts:

- **Problem**: Translating `"Devices & Printers"` into `"Aygıtlar & Yazıcılar"` in Turkish causes Qt to display `"Aygıtlar _Yazıcılar"` or hide the `&` entirely.
- **Rule for Translations**: Always translate the ampersand into the target language's natural conjunction word (e.g., use `"ve"` in Turkish, `"und"` in German, `"et"` in French).
- **Rule for Literal Ampersands**: If a literal `&` must be displayed in a Qt UI element, escape it as a double ampersand (`&&`).

---

### Dynamic In-Place Retranslation (`retranslate_ui`)

When a user switches languages in Vitre Settings, views should update their text immediately without requiring an application restart.

Implement `retranslate_ui(self)` and subscribe to `vitre_locales`:

```python
import src.vitre_locales as vl

class MySettingsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        vl.subscribe(self._on_language_changed)

    def _on_language_changed(self, lang_code: str):
        self.retranslate_ui()

    def retranslate_ui(self):
        self.title_label.setText(vl._("My View Title"))
        self.save_btn.setText(vl._("Save"))
```

---

### Action Verbs vs Adjectives in Turkish

Take care when translating verbs vs adjectives that share the same English word:

| English Key | Context | Correct Turkish | Incorrect Turkish |
| :--- | :--- | :--- | :--- |
| `"Open"` | Button / Action | `"Aç"` | `"Açık"` (Adjective) |
| `"Close"` | Button / Action | `"Kapat"` | `"Kapalı"` (Adjective) |
| `"Cancel"` | Button / Action | `"İptal"` | `"Vazgeç"` / `"İptal Et"` |
| `"Save"` | Button / Action | `"Kaydet"` | `"Kayıt"` |

---

### Localized Linux User Directories (XDG User Dirs)

On Linux systems, user home subdirectories are translated based on system locale (e.g. `Masaüstü`, `İndirilenler`, `Belgeler` on Turkish installations).

Do not hardcode English path names. In `QVitreFileDialog`, bilingual path resolution is implemented:

```python
home = Path.home()
candidates = [
    home / "Desktop",
    home / "Masaüstü",
]
for p in candidates:
    if p.exists() and p.is_dir():
        # Add to Places sidebar
        break
```

---

## 8. Testing & Quality Assurance

Vitre DE includes automated test coverage for localization:

- **`tests/test_vitre_locales.py`**:
  - Key parity across all 36 languages
  - English source and Turkish translations
  - German formatting with kwargs
  - English fallback hierarchy
  - `ngettext` plural forms
  - RTL language detection
  - Dynamic layout direction switching (`Qt.LayoutDirection`)
  - Debian `/etc/default/locale` detection and normalization
- **`tests/test_file_dialog_i18n.py`**:
  - `QVitreFileDialog` translation keys and places detection
- **`tests/test_icons_view.py`**:
  - `IconsView` dynamic `retranslate_ui` and multi-language support

### Running Localization Tests

```bash
# Run locale unit tests:
python -m unittest tests.test_vitre_locales -v

# Run file dialog i18n tests:
python -m unittest tests.test_file_dialog_i18n -v

# Run full test suite:
make test
# or:
python -m unittest discover -s tests -v
```
