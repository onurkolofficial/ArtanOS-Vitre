# Vitre UI Element: Card Architecture (`card.py`)

The **VitreCard** component (`src.vitre_ui.surfaces.card`) is a versatile frosted glass acrylic container for grouping related content, settings rows, and interactive elements.

---

## 1. Overview & Features

- **Frosted Glass Backdrop & Semantic Variants**: Renders with subtle semi-transparent acrylic background, rounded borders, and semantic color variants (`"default"`, `"accent"`, `"info"`, `"success"`, `"warning"`, `"danger"`, `"subtle"`).
- **Built-in `VitreLayout` (`horizontal` / `vertical`)**: Supports `orientation="vertical" | "horizontal"`, `padding`, `spacing`, and direct `add_widget()`, `add_layout()`, `add_spacer()`, and `add_stretch()` calls without requiring raw `QFrame` or manual layout creation.
- **Hover Micro-Animations**: Optional hover brightness and accent border transitions for clickable cards.
- **Dynamic ID Querying**: Identifiable via `VitreCard.getId("card_id")`.

---

## 2. Usage Examples

```python
from src.vitre_ui import VitreCard, VitreText, VitreButton, VitreIcon

# 1. Create Card with Built-in Layout & Semantic Variant
card = VitreCard(
    variant="accent",
    orientation="vertical",
    padding=(16, 12, 16, 12),
    spacing=10,
    id="profile_card",
)

# 2. Add Content Directly
title = VitreText("User Profile", size="title", weight="semibold")
card.add_widget(title)

# 3. Add Inner Controls
btn = VitreButton("Edit", variant="secondary")
card.add_widget(btn)

# 4. Retrieve Card by ID
found_card = VitreCard.getId("profile_card")
assert found_card is card
```

---

## 3. Parameter Reference

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `parent` | `Optional[QWidget]` | `None` | Parent widget container. |
| `hoverable` | `bool` | `False` | Enables interactive hover elevation and border highlight. |
| `variant` | `str` | `"default"` | Visual variant: `"default"`, `"accent"`, `"info"`, `"success"`, `"warning"`, `"danger"`, `"subtle"`. |
| `orientation` | `Optional[str]` | `None` | Internal `VitreLayout` orientation: `"vertical"` or `"horizontal"`. |
| `padding` | `Optional[int \| tuple]` | `None` | Internal content padding in pixels (int or 4-tuple). |
| `spacing` | `Optional[int]` | `None` | Spacing between child items in pixels. |
| `radius` | `float` | `12.0` | Corner border radius in pixels. |
| `id` | `Optional[str]` | `None` | Unique element identifier for `VitreCard.getId()`. |
