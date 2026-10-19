# Vitre UI Widget & Design System Catalog

The **Vitre UI (`src.vitre_ui`)** library provides a comprehensive collection of frosted glass components tailored for native Artan Linux applications.

---

## 1. Design System & Theme Tokens

Vitre UI enforces a cohesive, modern glassmorphism aesthetic inspired by acrylic translucency and crisp typography.

### Design Principles:
- **Hairline Borders**: `1px solid rgba(255, 255, 255, 0.10)` on dark surfaces.
- **Translucent Acrylic**: Translucent background fills coupled with hardware-accelerated Gaussian blur from the Arvit compositor.
- **Vibrant Accent Palette**: Default sky cyan (`#0ea5e9` / `#38bdf8`), dynamically re-colorable by user preferences.
- **Subtle Micro-Animations**: Smooth 180ms cubic bezier transitions for toggle switches, tabs, and hover elevations.

```python
from src.vitre_ui import theme, Colors, VitreTheme

# Direct property access to active tokens
primary_text = theme.text_primary
card_bg = theme.bg_card
accent = theme.accent

# State checks
if theme.is_dark:
    print("Dark theme active")

# Colors processing utilities
glow = theme.rgba(theme.accent, 0.40)
qcolor_obj = theme.to_qcolor(theme.accent)

# Live theme subscription
theme.subscribe(lambda palette: print(f"New accent: {palette.accent}"))
```

---

## 2. Windows & Scaffolding

### `VitreWindow`
The flagship top-level window featuring an acrylic backdrop, Wayland compositor drag hooks, dynamic language subscriptions, and an integrated `VitreHeaderBar`.
```python
from src.vitre_ui import VitreWindow

window = VitreWindow(
    title="My Document",
    app_id="vitre-notepad",
    icon="document-edit",
    width=900,
    height=600,
    min_width=400,
    min_height=300
)
window.show()
```

### `VitreTabWidget` & `VitreTabBar`
Enables one-line tabbed document interfaces docked seamlessly to the window header bar:
```python
# Transform window into a tabbed document interface
tab_widget = window.enable_tabs(show_new_button=True)
tab_widget.add_tab(my_view_widget, "Tab 1", icon_name="file")
```

---

## 3. Interactive Controls & Typography

### `VitreText` / `VitreText`
Universal typography component with standardized scales and semantic theme colors:
```python
from src.vitre_ui import VitreText

# Headers and descriptions
title = VitreText("Application Title", size="title", weight="bold")
subtitle = VitreText("Secondary description text", variant="secondary", size="caption")
code_text = VitreText("sin(45) * 2", variant="accent", size="code")

# Automatic wrapping and alignment
empty_msg = VitreText("No records found", variant="muted", align="center", wrap=True)
```

### `VitreButton` / `VitreButton`
Modern acrylic button supporting standard variants and sizes:
```python
from src.vitre_ui import VitreButton

btn_primary = VitreButton("Save Changes", variant="accent")
btn_default = VitreButton("Cancel", variant="default")
btn_danger  = VitreButton("Delete", variant="danger")
btn_ghost   = VitreButton("Options", variant="ghost")

# Sizes: "small", "normal", "large"
btn_small = VitreButton("Compact", size="small")
```

### `VitreSwitch` / `VitreSwitch`
Pill-shaped, animated toggle switch with clickable labels:
```python
from src.vitre_ui import VitreSwitch

switch = VitreSwitch("Dark Mode Integration", checked=True)
switch.toggled.connect(lambda is_on: print(f"Switch state: {is_on}"))
```

### `VitreCheckbox` & `VitreRadioButton`
Frosted translucent checkboxes with crisp vector checkmarks and grouped radio selectors:
```python
from src.vitre_ui import VitreCheckbox, VitreRadioButton

checkbox = VitreCheckbox("Enable Hardware Acceleration", checked=True)
radio_1 = VitreRadioButton("Option A")
radio_2 = VitreRadioButton("Option B")
```

### `VitreSlider` / `VitreSlider`
Smooth horizontal slider with acrylic track styling:
```python
from src.vitre_ui import VitreSlider
from PySide6.QtCore import Qt

slider = VitreSlider(Qt.Horizontal)
slider.setRange(0, 100)
slider.setValue(75)
```

### `VitreSegmentedControl` / `VitreSegmentedControl`
Modern pill-style segmented control for switching views, filters, or application modes:
```python
from src.vitre_ui import VitreSegmentedControl

segmented = VitreSegmentedControl(
    segments=[
        ("normal", "Standard"),
        ("advanced", "Scientific")
    ],
    default_key="normal",
    radius=8.0
)
segmented.current_changed.connect(lambda key: print(f"Active mode: {key}"))
```

### `VitreBadge` / `VitreBadge`
Rounded pill badges for status indicators and interactive clickable filter pills:
```python
from src.vitre_ui import VitreBadge

badge_info    = VitreBadge("v1.0.0", variant="secondary")
badge_success = VitreBadge("Active", variant="success")
badge_warning = VitreBadge("Beta", variant="warning")
badge_danger  = VitreBadge("Critical", variant="danger")

# Interactive clickable badge (e.g. unit/angle toggle or filter tag)
badge_clickable = VitreBadge("DEG", variant="primary", clickable=True)
badge_clickable.clicked.connect(lambda: print("Badge clicked!"))
```

---

## 4. Surfaces & Layout Containers

### `VitreCard` / `VitreCard`
Rounded container card with frosted glass backdrop and optional hover/click animations:
```python
from src.vitre_ui import VitreCard
from PySide6.QtWidgets import QLabel

card = VitreCard(hoverable=True, radius=12.0)
layout = VitreCard.card_layout(card, margin=14, spacing=10)
layout.addWidget(QLabel("Card Content"))
```

---

## 5. Inputs & Dropdowns

### `VitreInput` & `VitreSearchInput`
Frosted input fields with focus rings, clear buttons, and live filter signals:
```python
from src.vitre_ui import VitreInput, VitreSearchInput

text_input = VitreInput(placeholder="Enter username...")
search_box = VitreSearchInput(placeholder="Search apps...")
search_box.textChanged.connect(on_search_query_changed)
```

### `VitreSelectBox` / `VitreSelectBox`
Translucent dropdown selector with rounded popup menus:
```python
from src.vitre_ui import VitreSelectBox

combo = VitreSelectBox()
combo.addItem("Wayland Native GPU")
combo.addItem("Software Fallback")
```

---

## 6. Dialogs & Notifications

### `VitreAlert`
Modal frosted dialogs for informational prompts, confirmations, and warnings:
```python
from src.vitre_ui import VitreAlert

# Information Dialog
VitreAlert.show_alert(parent_window, "Notice", "Configuration updated successfully.")

# Yes / No Confirmation Dialog
confirmed = VitreAlert.ask_yes_no(parent_window, "Confirm", "Do you want to discard changes?")
```

### `VitreNotification`
Desktop toast popups that slide in gracefully without interrupting user workflow:
```python
from src.vitre_ui import VitreNotification

toast = VitreNotification(
    title="Download Finished",
    message="System update archive has been downloaded.",
    duration_ms=4000,
    parent=window
)
toast.show_toast()
```

### System Dialogs (`VitreFileDialog`, `VitreColorDialog`, `VitreFontDialog`)
Modern frosted dialogs replacing legacy desktop choosers.

---

## 7. Vector Icons (`SvgIconHelper`)

Universal vector icon resolver with built-in theme caching, SVG rendering, and fallback glyphs:
```python
from src.vitre_ui import SvgIconHelper

# Returns a QPixmap or QIcon
pixmap = SvgIconHelper.pixmap("settings", color="#38bdf8", size=24)
icon   = SvgIconHelper.icon("document-save", color="#ffffff", size=16)
```

---

## 8. Responsive Layout Architecture

Vitre UI provides a first-class adaptive layout and breakpoint management system for desktop applications across varying screen resolutions and tiling sizes.

### Standard Breakpoints (`Breakpoint`)
- **`Breakpoint.COMPACT`**: Width `< 480px` (single-column narrow view, overlay drawers)
- **`Breakpoint.MEDIUM`**: `480px <= Width < 768px` (standard desktop window)
- **`Breakpoint.EXPANDED`**: `768px <= Width < 1024px` (wide layout, visible sidebars)
- **`Breakpoint.LARGE`**: Width `>= 1024px` (expansive views, multi-pane layouts)

### `VitreResponsiveMixin` & `VitreWindow`
`VitreWindow` natively monitors window width and emits `breakpoint_changed(old_bp, new_bp)`. Applications can override `on_breakpoint_changed` or connect to the signal:

```python
from src.vitre_ui import VitreWindow, Breakpoint

class MyAppWindow(VitreWindow):
    def on_breakpoint_changed(self, old_bp: Breakpoint, new_bp: Breakpoint):
        if new_bp == Breakpoint.COMPACT:
            self.sidebar.hide()
        else:
            self.sidebar.show()
```

### `VitreAdaptiveContainer`
A container widget that automatically toggles child widget visibility and flips between horizontal and vertical layouts based on the current breakpoint:

```python
from src.vitre_ui import VitreAdaptiveContainer, Breakpoint

container = VitreAdaptiveContainer(auto_orientation=True, threshold_breakpoint=Breakpoint.MEDIUM)

# Always visible
container.add_widget(main_editor, stretch=1)

# Automatically hides in compact views
container.add_widget(sidebar, stretch=0, min_breakpoint=Breakpoint.EXPANDED)
```
