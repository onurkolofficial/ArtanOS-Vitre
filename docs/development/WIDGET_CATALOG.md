# Vitre UI Widget & Design System Catalog

The **Vitre UI (`src.vitre_ui`)** library provides a comprehensive collection of frosted glass components tailored for native Artan OS applications.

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

### `VitreSpinBox` & `VitreDoubleSpinBox`
Modern frosted glass numerical stepper controls supporting leading zero formatting and stepper button toggling:
```python
from src.vitre_ui import VitreSpinBox, VitreDoubleSpinBox

# Integer stepper with 2 leading zeros (e.g. 07, 00 for time/alarm pickers)
spin_hour = VitreSpinBox(min_val=0, max_val=23, value=7, leading_zeros=2, show_buttons=False)

# Floating-point stepper with step increments
spin_scale = VitreDoubleSpinBox(min_val=0.5, max_val=3.0, value=1.0, step=0.1)
```

### `VitreTableWidget`
Translucent data table with hairline borders, kinetic drag scrolling, and integrated Vitre scrollbars:
```python
from src.vitre_ui import VitreTableWidget

table = VitreTableWidget(headers=["Lap", "Lap Time", "Split Time"])
table.setRowCount(5)
```

### `VitreBanner`
In-app alert and status banner with severity styling ('info', 'success', 'warning', 'danger'), action buttons, and dismiss handling:
```python
from src.vitre_ui import VitreBanner

banner = VitreBanner(
    title="Alarm ringing!",
    message="Morning Wakeup · 07:30",
    variant="danger",
    icon="⏰",
    closable=False
)
banner.add_action_button("Snooze", callback=on_snooze, variant="secondary")
banner.add_action_button("Dismiss", callback=on_dismiss, variant="primary")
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

### System Lightbox Dialogs (`VitreSystemDialog` & `VitreSystemDialogs`)
Frameless, fullscreen-dimmed frosted glass (acrylic lightbox) modal dialogs across Artan OS:
- **`DeleteConfirmDialog`**: Item deletion confirmation with red trash badge and file item previews.
- **`AdminAuthDialog`**: "Open as Administrator" elevation with shield badge, local Linux PAM authentication, password eye toggle, and card shake animation.
- **`OpenWithDialog`**: Associates file extensions with desktop applications or custom shell commands.
- **`ProtectedFolderDialog`**: Warning modal preventing accidental deletion of core XDG user folders.

```python
from src.vitre_ui import (
    VitreSystemDialogs,
    DeleteConfirmDialog,
    AdminAuthDialog,
    OpenWithDialog,
)

# File deletion confirmation lightbox
if VitreSystemDialogs.confirm_delete(["note.txt", "report.pdf"], parent=self):
    delete_files()

# Administrator authentication check
if AdminAuthDialog.request_auth(parent=self, action_text="Enter password to run as administrator"):
    launch_app_as_admin()
```

For detailed guides, see: [System Dialogs Reference](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/dialogs.md) and [System Dialogs & Privilege Elevation Architecture](file:///c:/Onur/_ArtanOS_Vitre/docs/development/SYSTEM_DIALOGS_AND_SECURITY.md).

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

---

## 9. Context Menus (`VitreMenu`)

`VitreMenu` provides a modern frosted acrylic popup and context menu adhering to Vitre desktop guidelines:
- **Standard Fixed Width**: Defaults to 250px (customizable via `menu_width` or `set_menu_width`).
- **Dynamic Text Elision**: Overflowing item labels automatically truncate with an ellipsis (`...`).
- **Dual Icon Slots (Left & Right)**: Supports 4 standard architectural patterns with vertical column alignment.

### Structural Patterns:
1. `[BOŞ] [METİN] [BOŞ]`: Plain item without icons
2. `[SİMGE] [METİN] [BOŞ]`: Action with leading/left icon
3. `[SİMGE] [METİN] [SİMGE]`: Action with both leading and trailing icons
4. `[BOŞ] [METİN] [SİMGE]`: Action with trailing icon (navigation, indicator, or settings)

```python
from src.vitre_ui import VitreMenu

menu = VitreMenu(menu_width=250)

# 1: [BOŞ] [METİN] [BOŞ]
menu.add_action("Undo", callback=on_undo)

# 2: [SİMGE] [METİN] [BOŞ]
menu.add_action("Copy", callback=on_copy, left_icon="copy")

# 3: [SİMGE] [METİN] [SİMGE]
menu.add_action("Open in New Tab", callback=on_open_tab, left_icon="file", right_icon="arrow-up-right")

# 4: [BOŞ] [METİN] [SİMGE]
menu.add_action("Settings", callback=on_settings, right_icon="settings")

menu.add_separator()

# Long text with automatic ellipsis elision & keyboard shortcut
menu.add_action(
    "Very Long Action Title That Exceeds Fixed Menu Width",
    callback=on_action,
    left_icon="file-text",
    shortcut="Ctrl+Shift+L"
)

# Submenus automatically render right chevron indicator
submenu = menu.add_submenu("More Options", left_icon="folder")
submenu.add_action("Sub Option 1", callback=on_sub1)

# Display at cursor position
menu.exec(cursor_pos)
```

---

## 10. Wizard, Allocation & Extended Controls

Instead of dropping down to raw PySide6 primitives (`QFrame`, `QLabel`, `QPainter`, `QListWidget`, `QPlainTextEdit`, `QStackedWidget`), Vitre UI provides first-class components for wizards, system tools, and installers (`vitre_installer`):

### `VitreViewStack`
Multi-page view stack container replacing raw `QStackedWidget` with `VitreElementMixin` ID support:
```python
from src.vitre_ui import VitreViewStack

stack = VitreViewStack(id="wizard_stack")
stack.add_page(page_1)
stack.add_page(page_2)
stack.set_current_index(1)
```

### `VitreStepper`
Compact horizontal step progress indicator embeddable inside `VitreHeaderBar`:
```python
from src.vitre_ui import VitreStepper

stepper = VitreStepper(
    steps=["1. Language", "2. Timezone", "3. Disk", "4. User", "5. Install", "6. Finish"],
    active_index=0,
    id="installer_stepper",
)
stepper.set_active_step(2)
```

### `VitreIcon` & `VitreIconBadge`
Theme-reactive vector SVG icon and circular frosted badge widget eliminating raw `QLabel` + `SvgIconHelper.pixmap()` boilerplate:
```python
from src.vitre_ui import VitreIcon, VitreIconBadge

ico = VitreIcon(icon="globe", size=18, variant="accent")
badge = VitreIconBadge(icon="check", size=64, icon_size=34, variant="success")
```

### `VitreOptionList` & `VitreLogView`
- **`VitreOptionList`**: Frosted single-selection option list with kinetic drag scrolling and `VitreScrollBar` (`QListWidget` replacement).
- **`VitreLogView`**: Read-only frosted monospace terminal output viewer (`QPlainTextEdit` replacement).

### `VitreAllocationBar` & `VitreWorldClockBand`
- **`VitreAllocationBar`**: Multi-segment proportional partition/resource allocation bar (`VitreAllocationSegment`).
- **`VitreWorldClockBand`**: 24-meridian visual UTC timezone band with live local digital clock.
