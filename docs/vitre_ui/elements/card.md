# Vitre UI Element: Card Architecture (`card.py`)

The **VitreCard** component (`src.vitre_ui.surfaces.card`) is a versatile frosted glass acrylic container for grouping related content, settings rows, and interactive elements.

---

## 1. Overview & Features

- **Frosted Glass Backdrop**: Renders with subtle semi-transparent acrylic background and delicate rounded borders.
- **Built-in Vitre Layout**: Contains a native `VitreColumn` accessible via `card.card_layout` or direct `add_widget()` calls.
- **Hover Micro-Animations**: Optional hover brightness and accent border transitions for clickable cards.
- **Dynamic ID Querying**: Identifiable via `VitreCard.getId("card_id")`.

---

## 2. Usage Examples

```python
from src.vitre_ui import VitreCard, VitreText, VitreButton, VitreRow

# 1. Create Card with ID
card = VitreCard(id="profile_card")
card.set_padding(16)

# 2. Add Content
title = VitreText("User Profile", size="title", weight="semibold")
card.add_widget(title)

# 3. Add inner controls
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
| `padding` | `Optional[int]` | `None` | Internal content padding in pixels. |
| `id` | `Optional[str]` | `None` | Unique element identifier for `VitreCard.getId()`. |
