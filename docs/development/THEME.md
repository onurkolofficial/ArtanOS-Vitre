# Vitre UI - Theme System & Colors Architecture

The **Vitre UI Theming Architecture** provides a unified design token pipeline, a centralized color manipulation engine (`Colors`), semantic palettes (`VitrePalette`), and direct property access via the `theme.<NAME>` proxy.

This architecture ensures that individual widgets never perform ad-hoc color parsing, manual RGBA calculations, or hardcoded hex string interpolation.

---

## 1. Architecture Overview

The system consists of three interconnected layers:

```
┌────────────────────────────────────────────────────────┐
│               Colors Engine (colors.py)                │
│ Master tokens (Accents, Slate scale, Statuses)         │
│ Operations: rgba(), to_qcolor(), lighten(), darken()   │
└───────────────────────────┬────────────────────────────┘
                            │ feeds tokens & processors
┌───────────────────────────▼────────────────────────────┐
│              Theme Palettes (theme.py)                 │
│ DARK_PALETTE & LIGHT_PALETTE (VitrePalette instances)  │
│ Semantic tokens: bg_card, text_primary, accent, etc.   │
└───────────────────────────┬────────────────────────────┘
                            │ exposed dynamically
┌───────────────────────────▼────────────────────────────┐
│             Dynamic Proxy: theme.<NAME>                │
│ Direct, ergonomic access in any widget or view        │
│ theme.text_primary, theme.is_dark, theme.rgba()        │
└────────────────────────────────────────────────────────┘
```

---

## 2. Colors Engine (`src.vitre_ui.Colors`)

Defined in [src/vitre_ui/colors.py](file:///c:/Onur/_ArtanOS_Vitre/src/vitre_ui/colors.py), `Colors` is the master color palette and mathematical transformation engine.

### Master Tokens

| Group | Token | Value | Description |
| :--- | :--- | :--- | :--- |
| **Brand Accents** | `Colors.VITRE_CYAN` | `#38bdf8` | Vitre Flagship Cyan (Sky 400) |
| | `Colors.VITRE_CYAN_HOVER` | `#7dd3fc` | Sky 300 |
| | `Colors.VITRE_CYAN_ACTIVE` | `#0ea5e9` | Sky 500 |
| | `Colors.VITRE_CYAN_DEEP` | `#0284c7` | Sky 600 |
| | `Colors.VITRE_INDIGO` | `#6366f1` | Indigo 500 |
| | `Colors.VITRE_VIOLET` | `#8b5cf6` | Violet 500 |
| **Functional** | `Colors.SUCCESS` | `#10b981` | Emerald 500 |
| | `Colors.WARNING` | `#f59e0b` | Amber 500 |
| | `Colors.DANGER` | `#ef4444` | Rose 500 |
| | `Colors.INFO` | `#0ea5e9` | Sky 500 |
| **Neutrals (Slate)** | `Colors.SLATE_950` | `#020617` | Deep Void |
| | `Colors.SLATE_900` | `#0f172a` | Obsidian Dark |
| | `Colors.SLATE_800` | `#1e293b` | Deep Surface / Card |
| | `Colors.SLATE_700` | `#334155` | Elevated Element |
| | `Colors.SLATE_500` | `#64748b` | Muted Text / Placeholder |
| | `Colors.SLATE_400` | `#94a3b8` | Secondary Text |
| | `Colors.SLATE_100` | `#f1f5f9` | Light Surface |
| | `Colors.SLATE_50` | `#f8fafc` | Pure White Tint |

### Color Processing Utilities

```python
from src.vitre_ui import Colors

# 1. Opacity and RGBA Generation
css_rgba = Colors.rgba("#38bdf8", 0.5)         # -> "rgba(56, 189, 248, 0.50)"
css_from_rgb = Colors.rgba(15, 23, 42, a=0.75) # -> "rgba(15, 23, 42, 0.75)"
translucent = Colors.with_alpha("#ffffff", 0.1) # -> "rgba(255, 255, 255, 0.10)"

# 2. Universal PySide6 QColor Conversion (supports hex, rgb, rgba, QColor)
qcolor_obj = Colors.to_qcolor("#38bdf8")
qcolor_alpha = Colors.to_qcolor("#38bdf8", alpha=0.5)
qcolor_from_rgba = Colors.to_qcolor("rgba(15, 23, 42, 0.65)")

# 3. Hex Conversion
hex_str = Colors.to_hex(qcolor_obj)            # -> "#38bdf8"
hex_with_alpha = Colors.to_hex(qcolor_alpha, with_alpha=True)

# 4. Color Adjustments & Blending
brighter = Colors.lighten("#0f172a", factor=0.2)
darker = Colors.darken("#38bdf8", factor=0.15)
blended = Colors.blend("#000000", "#ffffff", ratio=0.5)

# 5. Luminance Query
if Colors.is_dark(background_color):
    ...
```

---

## 3. Semantic Theme Palettes (`VitrePalette`)

Each theme mode (`dark` and `light`) provides a complete set of semantic tokens:

### Token Categories

1. **Surfaces & Acrylic Backgrounds**:
   - `bg_base`: Application window background.
   - `bg_surface`: Acrylic translucent backdrop (`rgba(...)`).
   - `bg_surface_solid`: Opaque fallback when blur compositor is disabled.
   - `bg_surface_hover` & `bg_surface_active`: Interaction surface overlays.
   - `bg_card`: Frosted card container background.
   - `bg_input`: Text field & input container background.

2. **Borders**:
   - `border`: Standard hairline glass border (`rgba(...)`).
   - `border_bright`: Elevated/hover hairline border.
   - `border_muted`: Subtle segment/divider border.
   - `border_focus`: Focus ring color (matches accent).

3. **Typography**:
   - `text_primary`: Main contrast text.
   - `text_secondary`: Secondary descriptions & subtitles.
   - `text_muted`: Placeholder, hints, timestamps.
   - `text_inverse`: Contrast text for reverse surfaces.
   - `text_accent`: Brand cyan accent text.

4. **Scrollbars**:
   - `scrollbar_thumb`: Default pill handle color.
   - `scrollbar_thumb_hover`: Hovered pill handle color.
   - `scrollbar_thumb_pressed`: Active dragged handle color.
   - `scrollbar_track`: Scrollbar track (`transparent`).

---

## 4. The Dynamic `theme.<NAME>` Proxy

Instead of passing palettes across constructors or calling `VitreTheme.current().text_primary`, components import the singleton `theme` proxy:

```python
from src.vitre_ui import theme

# Direct token access
primary_text = theme.text_primary
card_background = theme.bg_card
brand_accent = theme.accent
scroll_handle = theme.scrollbar_thumb

# Theme state checks (works both as property and callable)
if theme.is_dark:
    print("Dark mode active")

if theme.is_light():
    print("Light mode active")

# Direct Color processing via theme proxy
card_glow = theme.rgba(theme.bg_card, 0.80)
accent_qcol = theme.to_qcolor(theme.accent)

# Theme switching & event subscriptions
theme.set_mode("light")   # Switches mode and notifies listeners
theme.toggle_mode()       # Toggles between dark and light
theme.subscribe(self.apply_palette) # Subscribes to live theme events
```

---

## 5. Practical Implementation Pattern in Components

When writing custom Vitre UI components:

```python
from PySide6.QtWidgets import QFrame
from PySide6.QtGui import QPainter, QBrush, QPen
from PySide6.QtCore import QRectF
from src.vitre_ui import theme, Colors, VitreTheme, VitrePalette

class MyCustomWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        
        # Use Colors.to_qcolor with theme.<NAME> or palette.<NAME>
        bg = Colors.to_qcolor(theme.bg_card)
        border = Colors.to_qcolor(theme.border)
        
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)
```

---

## 6. Centralized UI Constants (`src.vitre_ui.constants`)

All design tokens, sizing metrics, animations, and theme fallback values are centralized under `src/vitre_ui/constants/`:

```
src/vitre_ui/constants/
├── __init__.py       # Clean re-export of all constants and tokens
├── colors.py         # Master color tokens (Accents, Status, Slates, Shell)
├── typography.py     # Font families, sizes (display to small), weights, scale maps
├── animations.py     # Durations (instant to splash), delays, timers, easing curves
└── theme.py          # Radii (XS to XL), spacings, widget metrics, LIGHT_THEME_DEFAULTS & DARK_THEME_DEFAULTS
```

### Usage Pattern for Theme Helpers & Views

Instead of hardcoding fallback strings in `getattr(pal, "...", "#0f172a")`:

```python
from src.vitre_ui.constants import LIGHT_THEME_DEFAULTS, DARK_THEME_DEFAULTS

defaults = LIGHT_THEME_DEFAULTS if is_light else DARK_THEME_DEFAULTS
text_primary = getattr(pal, "text_primary", defaults["text_primary"])
card_bg = getattr(pal, "bg_card", defaults["bg_card"])
```

### Direct Access to Constants

```python
from src.vitre_ui import constants

# Radii and sizing
radius = constants.RADIUS_MD          # 10px
dock_btn_sz = constants.DOCK_BUTTON_SIZE  # 42px

# Typography
title_sz = constants.TYPOGRAPHY_SIZES["title"] # 20px
font_fam = constants.FONT_FAMILY_DEFAULT       # "Inter"

# Animations
anim_dur = constants.DURATION_NORMAL  # 130ms
```

