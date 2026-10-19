# Vitre UI Element: Text & Typography Architecture (`text.py`)

The **VitreText** component (`src.vitre_ui.controls.text`) provides semantic, theme-aware typography with predefined scale presets, font weight mapping, word-wrap support, and dynamic ID querying.

---

## 1. Typography Presets

```python
from src.vitre_ui import VitreText

# 1. Headings
h1 = VitreText("Page Heading", size="h1", weight="bold", id="header_title")
h2 = VitreText("Section Title", size="h2", weight="semibold")

# 2. Body Text
body = VitreText("Standard paragraph content.", size="body", variant="primary")
body_sec = VitreText("Secondary description text.", size="body", variant="secondary")

# 3. Small & Muted Text
caption = VitreText("Last updated 5 mins ago", size="caption", variant="muted")

# 4. Word Wrapping & Centered
desc = VitreText(
    "Long description text that wraps automatically across multiple lines.",
    size="body",
    wrap=True,
    align="center",
    id="desc_text"
)
```

---

## 2. Size & Weight Token Scale

| Preset | Font Size | Default Weight | Typical Usage |
| :--- | :--- | :--- | :--- |
| `h1` | `24px` | `Bold (700)` | Primary window title or hero text. |
| `h2` | `20px` | `SemiBold (600)` | Section headers. |
| `title` | `16px` | `SemiBold (600)` | Card titles, modal headers. |
| `subtitle` | `14px` | `Medium (500)` | Subheaders, grouped control labels. |
| `body` | `13px` | `Normal (400)` | Standard interface text. |
| `caption` | `11px` | `Normal (400)` | Footnotes, timestamps, metadata. |

---

## 3. Dynamic ID Querying

```python
# Update text dynamically anywhere:
title_label = VitreText.getId("header_title")
if title_label:
    title_label.setText("New Document Title")
```

---

## 4. Parameter Reference

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `text` | `str` | `""` | String content to display. |
| `variant` | `str` | `"primary"` | Color variant: `primary`, `secondary`, `muted`, `accent`. |
| `size` | `Union[str, int]` | `"body"` | Preset (`h1`, `h2`, `title`, `body`, `caption`) or pixel integer. |
| `weight` | `Union[str, int]` | `"normal"` | Font weight: `normal`, `medium`, `semibold`, `bold`. |
| `wrap` | `bool` | `False` | Enables automatic word-wrapping if True. |
| `align` | `Optional[str]` | `None` | Text alignment: `"left"`, `"center"`, `"right"`. |
| `id` | `Optional[str]` | `None` | Unique element identifier for `VitreText.getId()`. |
