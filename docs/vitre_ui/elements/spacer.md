# Vitre UI Element: Spacer Architecture (`spacer.py`)

The **VitreSpacer** component (`src.vitre_ui.controls.spacer`) provides flexible layout spacing, expanding stretchers, fixed gaps, and delicate hairline dividers between elements.

---

## 1. Visual Pattern & Use Cases

```
[ELEMENT_1]  [ELEMENT_2]  ----------------[SPACER]----------------  [ELEMENT_3]
   (Left)       (Left)             (Expanding Stretch)                 (Right)
```

Common uses:
1. **Expanding Stretch**: Pushes controls to opposite sides of a header or toolbar (e.g. Navigation items on the left, profile button on the right).
2. **Fixed Padding Gaps**: Inserts exact pixel gaps (e.g. 16px horizontal or 24px vertical) between cards or form fields.
3. **Hairline Dividers**: Inserts subtle, theme-aware separating lines between distinct toolbar action groups.

---

## 2. Instantiation & Factory Constructors

### 1. Expanding Stretch Spacer (Default)
By default, `VitreSpacer()` expands along the layout direction:
```python
from src.vitre_ui import VitreSpacer, VitreRow, VitreButton

lay = VitreRow(container)
lay.add_widget(VitreButton("Left 1"))
lay.add_widget(VitreButton("Left 2"))

# Pushes everything after this to the far right:
lay.add_widget(VitreSpacer())
# or using layout helper:
# lay.add_spacer(stretch=1)

lay.add_widget(VitreButton("Right Profile"))
```

### 2. Fixed Horizontal Spacer
Creates a fixed-width horizontal block:
```python
# 24px fixed horizontal gap:
spacer = VitreSpacer.horizontal(24, id="tab_gap")
lay.add_widget(spacer)
```

### 3. Fixed Vertical Spacer
Creates a fixed-height vertical block:
```python
# 32px fixed vertical gap between form sections:
lay.add_widget(VitreSpacer.vertical(32))
```

### 4. Fixed 2D Dimension Block
Creates a fixed-size spacer block:
```python
lay.add_widget(VitreSpacer.fixed(16, 16))
```

### 5. Delicate Hairline Divider Line (`line=True`)
Renders a subtle, theme-synchronized 1px border line in the center of the spacer:
```python
# 20px wide spacer with vertical divider line:
divider = VitreSpacer.horizontal(20, line=True, id="tool_divider")
lay.add_widget(divider)
```

---

## 3. Dynamic ID Querying

`VitreSpacer` inherits `VitreElementMixin` and can be retrieved and modified at runtime:

```python
# Retrieve spacer by ID:
spacer = VitreSpacer.getId("tab_gap")
if spacer:
    spacer.set_size(width=48)  # Increase gap dynamically
```

---

## 4. Method & Property Reference

| Method / Property | Description |
| :--- | :--- |
| `stretch_factor -> int` | Returns the configured stretch factor. |
| `width_val -> Optional[int]` | Returns fixed width constraint, or None if fluid. |
| `height_val -> Optional[int]` | Returns fixed height constraint, or None if fluid. |
| `has_line -> bool` | Returns True if hairline divider line is active. |
| `set_size(w, h)` | Dynamically updates width and/or height constraints. |
| `horizontal(width, id, line)` | Factory class method creating a fixed-width horizontal spacer. |
| `vertical(height, id, line)` | Factory class method creating a fixed-height vertical spacer. |
| `fixed(width, height, id)` | Factory class method creating a fixed 2D dimension block. |
| `stretch(stretch, id)` | Factory class method creating an expanding stretch spacer. |
