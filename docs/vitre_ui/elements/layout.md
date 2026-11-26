# Vitre UI Element: Layout Architecture (`layout.py`)

The **VitreLayout** subsystem (`src.vitre_ui.surfaces.layout`) provides unified, modern container layout managers that replace legacy Qt layouts (`QHBoxLayout`, `QVBoxLayout`, `QGridLayout`, `QStackedLayout`) with modern semantic primitives (`VitreRow`, `VitreColumn`, `VitreGrid`, `VitreStack`), rich padding helpers, integrated spacers, recursive lifecycle cleanup, and dynamic element ID tracking.

---

## 1. Layout Classes Overview

| Class | Native Qt Base | Description |
| :--- | :--- | :--- |
| **`VitreLayout`** | `QBoxLayout` | Unified layout manager accepting `orientation="horizontal" \| "vertical"`. |
| **`VitreRow`** | `VitreLayout` (LeftToRight) | Dedicated horizontal row layout (replaces legacy `QHBoxLayout`). |
| **`VitreColumn`** | `VitreLayout` (TopToBottom) | Dedicated vertical column layout (replaces legacy `QVBoxLayout`). |
| **`VitreGrid`** | `QGridLayout` | 2D grid matrix layout with row/column spans. |
| **`VitreStack`** | `QStackedLayout` | Card deck layout showing one child page at a time. |
| **`VitreViewStack`** | `QStackedWidget` | Multi-page view container widget (`add_page`, `set_current_index`, `current_index`) replacing raw `QStackedWidget`. |

> [!NOTE]
> Aliases `VitreGridLayout = VitreGrid` and `VitreStackedLayout = VitreStack` are provided for compatibility.

All Vitre layouts inherit `_VitreLayoutMixin` and `VitreElementMixin`, making them queryable via `VitreRow.getId("id")`, `VitreColumn.getId("id")`, or base `VitreLayout.getId("id")`.

---

## 2. Instantiation Styles

### A. Modern Semantic Classes (Recommended)
```python
from src.vitre_ui import VitreRow, VitreColumn, VitreGrid, VitreStack

# Horizontal row:
row = VitreRow(parent, spacing=12, id="toolbar_row")

# Vertical column:
col = VitreColumn(parent, spacing=16, id="content_col")

# Grid & Stack:
grid = VitreGrid(parent, spacing=8)
stack = VitreStack(parent)
```

### B. Unified `VitreLayout` with Orientation Parameter
```python
from src.vitre_ui import VitreLayout

# Horizontal orientation:
row = VitreLayout(parent, orientation="horizontal", spacing=10)

# Vertical orientation (default):
col = VitreLayout(parent, orientation="vertical", spacing=12)

# Convenient factory methods:
row = VitreLayout.horizontal(parent, spacing=8)
col = VitreLayout.vertical(parent, spacing=12)
grid = VitreLayout.grid(parent, spacing=10)
stack = VitreLayout.stacked(parent)
```

---

## 3. Fluent Margins & Spacing

VitreLayout eliminates verbose `setContentsMargins(l, t, r, b)` calls with flexible signatures:

```python
lay = VitreRow(parent)

# 1. Single integer: 16px on all 4 edges (Left, Top, Right, Bottom)
lay.set_margins(16)

# 2. Two integers: 20px horizontal (Left & Right), 12px vertical (Top & Bottom)
lay.set_margins(20, 12)

# 3. Four integers: Left, Top, Right, Bottom
lay.set_margins(16, 12, 16, 12)

# 4. 4-Tuple:
lay.set_margins((16, 12, 16, 12))

# Spacing:
lay.set_spacing(10)
```

---

## 4. Element Composition & Spacers

Layouts provide built-in methods to compose widgets and spacers fluently:

```python
from src.vitre_ui import (
    VitreRow,
    VitreButton,
    VitreInput,
    VitreText,
    VitreSpacer,
)

lay = VitreRow(container)
lay.set_margins(16, 10).set_spacing(12)

# 1. Add Widgets
title = VitreText("Dashboard", size="title", weight="bold")
search = VitreInput(placeholder="Search...", id="dash_search")
btn_add = VitreButton("New Item", variant="primary", id="btn_new")

lay.add_widget(title)

# 2. Add Fixed Spacer (24px horizontal gap)
lay.add_spacer(width=24)

lay.add_widget(search)

# 3. Add Expanding Spacer (Pushes following items to the right)
# Pattern: [TITLE] --24px-- [SEARCH] ------[EXPANDING SPACER]------ [BUTTON]
lay.add_spacer(stretch=1, id="nav_spacer")

lay.add_widget(btn_add)
```

---

## 5. Helper APIs & Child Management

- **`lay.widgets -> List[QWidget]`**: Returns a clean list of all live child widgets currently hosted inside this layout.
- **`lay.clear_widgets() -> None`**: Recursively removes and schedules `deleteLater()` on all child widgets, safely clearing the container without layout corruption.

---

## 6. Dynamic ID Querying

Layouts can be retrieved dynamically anywhere in your application:

```python
# Query specific horizontal layout:
row = VitreRow.getId("toolbar_row")
if row:
    row.set_margins(0)

# Query any layout by base class:
main_col = VitreLayout.getId("content_col")
if main_col:
    main_col.clear_widgets()
```
