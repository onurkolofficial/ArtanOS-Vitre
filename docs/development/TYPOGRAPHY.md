# Vitre UI - Typography Architecture & VitreText Component

The **Vitre UI Typography System** provides a standardized, human-scale typography hierarchy for ArtanOS native applications. It eliminates arbitrary font sizes, hardcoded CSS colors, and ad-hoc `QLabel` styling through the **`VitreText`** component.

---

## 1. Typography Scales (`size`)

Vitre UI standardizes font sizes into 7 semantic tiers optimized for desktop displays (DPI-aware and layout-synchronized):

| Size Tier | Pixel Size | Default Weight | Target Usage |
| :--- | :--- | :--- | :--- |
| **`display`** | `28px` | Bold (`700`) | Hero metrics, prominent calculation results, splash banners |
| **`title`** | `20px` | Bold (`700`) | Window headers, top-level section titles |
| **`subtitle`** | `15px` | Semibold (`600`) | Card headings, sidebar group titles, modal headers |
| **`body`** | `13px` | Normal (`400`) | Standard interface text, form labels, list item descriptions |
| **`caption`** | `11px` | Normal (`400`) | Secondary descriptions, timestamps, metadata |
| **`small`** | `10px` | Normal (`400`) | Badges, microcopy, footnotes, tags |
| **`code`** | `12px` | Monospace (`500`)| Calculation expressions, terminal snippets, technical data |

> **Custom Sizes**: If an explicit pixel size is needed, pass an integer directly: `VitreText("Custom", size=18)`.

---

## 2. Font Weights (`weight`)

Weights can be passed as semantic strings or standard numeric values:

| Weight Name | Value | Qt Mapping | Usage |
| :--- | :--- | :--- | :--- |
| **`normal`** / **`regular`** | `400` | `QFont.Weight.Normal` | Default body and descriptions |
| **`medium`** | `500` | `QFont.Weight.Medium` | Emphasized metadata, table headers, buttons |
| **`semibold`** | `600` | `QFont.Weight.DemiBold` | Subheadings, card titles, prominent list items |
| **`bold`** | `700` | `QFont.Weight.Bold` | Window titles, major metrics, hero numbers |

---

## 3. Semantic Color Variants (`variant`)

Instead of hardcoded colors, `VitreText` automatically maps semantic variants to the active theme palette via `theme.<NAME>`:

| Variant | Theme Token | Description |
| :--- | :--- | :--- |
| **`primary`** (default) | `theme.text_primary` | High-contrast main content text (`#f8fafc` dark / `#0f172a` light) |
| **`secondary`** | `theme.text_secondary` | Medium-contrast descriptions and labels (`#94a3b8` dark / `#334155` light) |
| **`muted`** | `theme.text_muted` | Low-contrast metadata, placeholders, hints (`#64748b` dark / `#94a3b8` light) |
| **`accent`** / **`brand`**| `theme.text_accent` | Brand flagship cyan accent text (`#38bdf8` dark / `#0284c7` light) |
| **`danger`** | `theme.text_danger` | Error states and destructive operations (`#ef4444`) |
| **`warning`** | `theme.text_warning` | Warning and caution notes (`#f59e0b`) |
| **`success`** | `theme.text_success` | Positive confirmations, success messages (`#10b981`) |
| **`info`** | `theme.text_info` | Informational notes and hints (`#0ea5e9`) |
| **`inverse`** | `theme.text_inverse` | Contrast text on opposing/inverted surfaces |

> **Explicit Color Overrides**: Pass `color="#10b981"` or a `QColor` to override the variant color: `VitreText("Custom", color="#10b981")`.

---

## 4. `VitreText` API Reference

Defined in [src/vitre_ui/text.py](file:///c:/Onur/_ArtanOS_Vitre/src/vitre_ui/text.py) and exported as both `VitreText` and `QVitreText`:

```python
from src.vitre_ui import VitreText

label = VitreText(
    text="Hello Vitre",
    parent=None,
    variant="primary",          # Semantic color variant
    size="body",                # Semantic tier or exact integer pixel size
    weight="normal",            # normal, medium, semibold, bold, or integer
    align=None,                 # "left", "center", "right", "justify", or Qt flag
    wrap=False,                 # Automatic word wrapping and expansion
    color=None,                 # Optional custom color override (hex, rgba, QColor)
    is_dark=None                # Optional manual theme override
)
```

### Key Methods

- `label.setText("New text")` / `label.set_text("New text")`
- `label.set_variant("secondary")`
- `label.set_size("title")` or `label.set_size(18)`
- `label.set_weight("bold")` or `label.set_weight(700)`
- `label.set_align("center")`
- `label.set_wrap(True)`
- `label.set_color("#38bdf8")`

---

## 5. Live Theme Synchronization

`VitreText` automatically subscribes to `VitreTheme.subscribe` upon instantiation. When the user switches theme modes (e.g., via settings, shortcut, or toggle):
1. The active `VitrePalette` is received.
2. The resolved color is recalculated (`theme.text_primary`, `theme.text_secondary`, etc.).
3. The stylesheet and native font properties are refreshed dynamically.
4. When the widget is closed or deleted, its subscription is automatically removed, preventing memory leaks.

---

## 6. Practical Examples

### Window Title & Subtitle
```python
from src.vitre_ui import VitreText, QVitreCard

card = QVitreCard()
layout = QVitreCard.card_layout(card)

title = VitreText("Storage Overview", size="title", weight="bold")
subtitle = VitreText("Manage your primary NVMe disk and partitions", variant="secondary", size="caption")

layout.addWidget(title)
layout.addWidget(subtitle)
```

### Monospace Formula / Numeric Display
```python
from src.vitre_ui import VitreText

# Calculator big result display
result_lbl = VitreText("1,024.50", variant="primary", size="display", weight="bold")

# Code / formula expression
expr_lbl = VitreText("sin(45) * sqrt(2)", variant="secondary", size="code")
```

### Centered Empty State Message with Wrapping
```python
empty_msg = VitreText(
    "No calculations found in history yet.\nStart calculating to see your past tapes.",
    variant="muted",
    size="body",
    align="center",
    wrap=True
)
```
