# Vitre UI Core: Responsive Layout & Breakpoint System (`responsive.py`)

The **Responsive System** (`src.vitre_ui.core.responsive`) enables adaptive UI layouts that automatically respond to window size changes, screen orientation, and dynamic viewport constraints.

---

## 1. Breakpoint Thresholds

```
 0px                   480px                 768px                  1024px                 ∞
 ├──────────────────────┼─────────────────────┼──────────────────────┼─────────────────────┤
 │       COMPACT        │       MEDIUM        │       EXPANDED       │        LARGE        │
 │ (Single Column / OSD)│ (Standard Window)   │ (Dual Pane / Sidebar)│ (Full Persistent UI)│
 └──────────────────────┴─────────────────────┴──────────────────────┴─────────────────────┘
```

| Breakpoint | Pixel Width | Typical Target UI |
| :--- | :--- | :--- |
| **`Breakpoint.COMPACT`** | `< 480px` | Dialogs, floating HUDs, small widgets, single-column stack. |
| **`Breakpoint.MEDIUM`** | `480px - 767px` | Standard utility windows, collapsable overlay drawers. |
| **`Breakpoint.EXPANDED`**| `768px - 1023px` | Multi-pane apps with persistent sidebars. |
| **`Breakpoint.LARGE`** | `>= 1024px` | Fullscreen desktop apps, tri-pane email and media editors. |

---

## 2. `VitreResponsiveMixin`

A mixin class enabling any `QWidget` to receive lifecycle events when the active breakpoint changes:

```python
from PySide6.QtWidgets import QWidget
from src.vitre_ui import Breakpoint, VitreResponsiveMixin

class ResponsiveView(QWidget, VitreResponsiveMixin):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_responsive()

    def on_breakpoint_changed(self, old_bp: Breakpoint, new_bp: Breakpoint):
        print(f"Window transitioned from {old_bp} to {new_bp}")
        if new_bp == Breakpoint.COMPACT:
            self.collapse_sidebar()
        else:
            self.expand_sidebar()
```

---

## 3. `VitreAdaptiveContainer`

A specialized layout container that automatically switches between horizontal and vertical orientations and controls child widget visibility based on active thresholds:

```python
from src.vitre_ui import VitreAdaptiveContainer, Breakpoint, VitreButton, VitreInput

container = VitreAdaptiveContainer(auto_orientation=True, threshold_breakpoint=Breakpoint.MEDIUM)

# Adding widgets with minimum breakpoint visibility:
search_inp = VitreInput(placeholder="Search...")
advanced_filter_btn = VitreButton("Filters")

container.add_widget(search_inp, stretch=1)
# Advanced filter button is automatically hidden if width drops below EXPANDED:
container.add_widget(advanced_filter_btn, min_breakpoint=Breakpoint.EXPANDED)
```
