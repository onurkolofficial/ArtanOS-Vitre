# Vitre UI Element: Button Architecture (`button.py`)

The **VitreButton** component (`src.vitre_ui.controls.button`) is the primary interactive button element in Vitre UI, providing theme-synchronized acrylic materials, smooth micro-animations, accent glow effects, and dynamic element ID tracking.

---

## 1. Button Variants

```python
from src.vitre_ui import VitreButton

# 1. Primary (Solid accent background with glow)
btn_primary = VitreButton("Save Changes", variant="primary", id="btn_save")

# 2. Secondary (Subtle acrylic background with border)
btn_secondary = VitreButton("Cancel", variant="secondary", id="btn_cancel")

# 3. Outline (Transparent with subtle acrylic border)
btn_outline = VitreButton("Export", variant="outline")

# 4. Ghost (Transparent until hovered)
btn_ghost = VitreButton("Options", variant="ghost")

# 5. Danger / Destructive (Red accent for destructive actions)
btn_danger = VitreButton("Delete Account", variant="danger", id="btn_delete")

# 6. Icon Button (Compact square or round icon trigger)
btn_icon = VitreButton(icon="settings", variant="ghost")
```

---

## 2. Icon & Glow Support

- **Integrated Vector Icons**: Specify SVG icon names directly (e.g. `icon="folder"`, `icon="search"`, `icon="refresh"`). Icons are dynamically color-tinted according to theme and button state.
- **Accent Glow**: Primary buttons render a delicate luminous blur aura matching the user's active desktop accent color on hover and focus.

---

## 3. Dynamic ID Querying

Buttons can be queried and modified anywhere in your codebase using `VitreButton.getId(id)`:

```python
# 1. Connect signals by ID:
save_btn = VitreButton.getId("btn_save")
if save_btn:
    save_btn.clicked.connect(self.save_data)

# 2. Change state by ID:
del_btn = VitreButton.getId("btn_delete")
if del_btn:
    del_btn.setEnabled(False)
```

---

## 4. Parameter Reference

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `text` | `str` | `""` | Button display text label. |
| `parent` | `Optional[QWidget]` | `None` | Parent widget container. |
| `variant` | `str` | `"secondary"` | Visual style: `primary`, `secondary`, `outline`, `ghost`, `danger`. |
| `icon` | `Optional[Union[str, QIcon]]` | `None` | SVG icon name or QIcon instance. |
| `id` | `Optional[str]` | `None` | Unique element identifier for `VitreButton.getId()`. |
