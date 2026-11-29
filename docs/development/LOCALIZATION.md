---
# Application Localization & Internationalization (i18n) Guide

This guide explains how to localize native Artan OS applications using **Vitre UI**, the `VitreApplication` lifecycle, and the modular `locales/` directory standard.

---

## 1. Overview of the Localization Architecture

Artan OS features a modern, real-time multi-lingual architecture supporting 36 system languages with zero desktop restarts.

```
+--------------------------------------------------------------------------+
|                  Vitre Desktop Shell (Language Settings)                 |
|                   (User selects language: e.g. English -> Turkish)       |
+--------------------------------------------------------------------------+
                                     │ (Global locale broadcast)
                                     ▼
+--------------------------------------------------------------------------+
|  VitreApplication Core (on_locale_changed)                               |
|  - CLI override: --locale <code>                                         |
|  - System subscription: VitreTheme & i18n subscribers                    |
+--------------------------------------------------------------------------+
                                     │
                                     ▼
+--------------------------------------------------------------------------+
|  Native Application (VitreWindow / Custom Widgets)                       |
|  - Loads translations from app's locales/ directory                      |
|  - Triggers retranslate_ui() dynamically                                 |
+--------------------------------------------------------------------------+
```

### Cross-Process Locale Propagation

Each Vitre application runs in its own process. When the user changes the language in **Vitre Settings**, the change must propagate to all other running applications:

1. **Vitre Settings** writes `config.set("locale", "<code>")` to the user config file.
2. The config file watcher (`ConfigManager` + `QFileSystemWatcher`) notifies all processes subscribed to config changes.
3. `VitreApplication._on_config_locale_changed()` calls `set_language()` and triggers `on_locale_changed()` → `main_window.retranslate_ui()`.
4. The desktop shell also receives an IPC message (`LANG:<code>` via Unix socket) to update desktop shortcuts and panels.

---

## 2. Directory Structure for App Locales

Following the modular directory layout, each application maintains its own `locales/` folder:

```
src/vitre_<appname>/
├── __init__.py
├── main.py
├── app.py
├── window.py
│
└── locales/
    ├── tr/
    │   ├── LC_MESSAGES/
    │   │   ├── messages.po   # Editable translation source
    │   │   └── messages.mo   # Compiled gettext binary
    │   └── messages.json     # Optional lightweight JSON format
    ├── en/
    │   ├── LC_MESSAGES/
    │   │   ├── messages.po
    │   │   └── messages.mo
    │   └── messages.json
    └── README.md
```

---

## 3. Writing Translatable Code

### 1. Marking Strings for Translation: `_("...")`
Always wrap user-facing UI strings with the gettext translation wrapper `_()`:

```python
from src.vitre_shell.i18n import _

label = QLabel(_("Standard Mode"))
button = QPushButton(_("Calculate"))
```

### 2. Handling Plurals: `ngettext(...)`
When count-dependent text is needed, use `ngettext`:

```python
from src.vitre_shell.i18n import ngettext

msg = ngettext(
    "%d file selected",
    "%d files selected",
    count
) % count
```

### 3. Dynamic Runtime Retranslation (`retranslate_ui`)
To allow the interface to change language without restarting the app, implement a `retranslate_ui()` method:

```python
from src.vitre_ui import VitreWindow
from src.vitre_shell.i18n import _

class MyWindow(VitreWindow):
    def __init__(self):
        super().__init__(title=_("My Application"), app_id="my-app")
        self._init_ui()

    def _init_ui(self):
        self.btn_save = QPushButton(self)
        self.btn_cancel = QPushButton(self)
        self.retranslate_ui()

    def retranslate_ui(self, *args):
        # Update window and header bar title
        super().retranslate_ui()
        # Retranslate child widgets
        self.btn_save.setText(_("Save"))
        self.btn_cancel.setText(_("Cancel"))
        self.btn_save.setToolTip(_("Save document to disk (Ctrl+S)"))
```

### 4. Keyboard Layout Support

Vitre Settings also manages the system keyboard layout. When the user selects a language, the keyboard layout is applied:

- On Linux/X11: via `setxkbmap`
- On Wayland / arvit compositor: via `KEYMAP:<layout>[:variant]` command on the arvit control socket (`$XDG_RUNTIME_DIR/arvit.sock`)

The shell listens to `config.set("keyboard.layout", ...)` changes and applies them live.

---

## 4. Lifecycle Integration (`on_locale_changed`)

`VitreApplication` provides a dedicated lifecycle hook that automatically fires when the user alters system language:

```python
from src.vitre_ui import VitreApplication

class MyApplication(VitreApplication):
    def on_locale_changed(self, locale_code: str) -> None:
        """Invoked when system language switches (e.g., 'en', 'tr', 'de')."""
        print(f"[App] Language switched to: {locale_code}")
        if self.main_window and hasattr(self.main_window, "retranslate_ui"):
            self.main_window.retranslate_ui()
```

### Default `on_locale_changed` Behavior

Since Vitre UI 1.0.0, the base `VitreApplication.on_locale_changed()` automatically calls `main_window.retranslate_ui()` if the main window implements it. Subclasses only need to override it for custom re-translation logic.

---

## 5. Testing Application Locales from Terminal

You can test any application in specific languages instantly using the built-in `--locale` CLI flag:

```bash
# Launch in Turkish
python src/vitre_calculator/main.py --locale tr

# Launch in English
python src/vitre_calculator/main.py --locale en

# CLI Calculation test with locale
python src/vitre_calculator/main.py --locale tr --c "(2x10)/4"
```

---

## 6. Compiling Message Catalogs (`.po` -> `.mo`)

To generate compiled binary catalogs from `.po` source files:

```bash
# Using standard GNU gettext tool:
msgfmt locales/tr/LC_MESSAGES/messages.po -o locales/tr/LC_MESSAGES/messages.mo

# Or using the Vitre automation script:
python scripts/compile_locales.py
```

---

## 7. CJK (Chinese / Japanese / Korean) Font Support

Artan OS bundles `src/vitre_ui/core/font_helper.py` to ensure Unicode fallback coverage for CJK scripts.

### Usage

Call `ensure_unicode_font_support()` at application startup (before creating any widgets):

```python
from src.vitre_ui.core.font_helper import ensure_unicode_font_support

ensure_unicode_font_support()
```

`VitreSettings` already calls this in `LanguageView.__init__`. For other applications, add it to `app.py` or `main.py`.

### System Font Requirements

For CJK characters to render, the host system must have CJK fonts installed:

| Script | Example Fonts |
|--------|--------------|
| Chinese (Simplified) | Noto Sans CJK SC, Microsoft YaHei, SimSun |
| Chinese (Traditional) | Noto Sans CJK TC, MingLiU |
| Japanese | Noto Sans CJK JP, Meiryo, Yu Gothic, MS Gothic |
| Korean | Noto Sans CJK KR, NanumGothic, Malgun Gothic, Gulim |

On Debian/Ubuntu/WSL:

```bash
sudo apt install fonts-noto-cjk
```

After installing fonts, restart the application.
