# Vitre UI Toolkit Reference Manual

**Vitre UI** is the official acrylic design system and GUI component library for **Artan OS** native desktop applications, built on top of **PySide6 (Qt 6)**.

---

## 1. Overview & Architecture

Vitre UI delivers an ultra-modern frosted glass aesthetic combined with high-performance desktop primitives, hardware-accelerated compositor blur shaders, dynamic element ID querying, and fluent layout managers.

```
src/vitre_ui/
├── core/                   # Foundation abstractions
│   ├── element.py          # Dynamic ID Registry (Vitre<ELEMENT>.getId), Mixins
│   ├── theme.py            # VitreTheme, VitrePalette, Mode (Dark/Light), Accent Glow
│   ├── colors.py           # Colors token engine, HSL/RGB/Hex conversion
│   ├── responsive.py       # Breakpoints (Compact, Medium, Expanded, Large), AdaptiveContainer
│   └── svgicons.py         # Vector icon loading and tinting
│
├── surfaces/               # Structural windows, layouts, and panels
│   ├── layout.py           # VitreLayout (.horizontal / .vertical), VitreRow, VitreColumn, VitreGrid, VitreStack, VitreViewStack
│   ├── window.py           # Frameless acrylic window scaffold (movable, resizable, centered_on_screen), FrostedGlassMixin
│   ├── headerbar.py        # Modern Title Bar / Navigation header
│   ├── tabbar.py           # Tab navigation bar and QStackedWidget host
│   ├── card.py             # Frosted acrylic container cards (default, accent, warning, success, danger, subtle variants)
│   ├── window_controls.py  # Universal window buttons (Min, Max, Close)
│   └── panel.py            # Desktop panel container and Dock support
│
├── controls/               # Interactive input and display elements
│   ├── spacer.py           # VitreSpacer (stretching, fixed gaps, hairline lines)
│   ├── button.py           # VitreButton (primary, secondary, ghost, danger, glow)
│   ├── input.py            # VitreInput, VitreSearchInput
│   ├── text.py             # VitreText (semantic typography, size, weight, wrap)
│   ├── icon_badge.py       # VitreIcon, VitreIconBadge (vector SVG icon and circular frosted badge)
│   ├── stepper.py          # VitreStepper (horizontal wizard step indicator)
│   ├── option_list.py      # VitreOptionList (kinetic-scrollable frosted single-selection list)
│   ├── log_view.py         # VitreLogView (read-only monospace terminal/command log viewer)
│   ├── allocation_bar.py   # VitreAllocationBar, VitreAllocationSegment (multi-segment partition/resource bar)
│   ├── timezone_band.py    # VitreWorldClockBand (24-meridian visual UTC timezone & live clock strip)
│   ├── progressbar.py      # VitreProgressBar (theme-reactive frosted progress bar)
│   ├── table.py            # VitreTableWidget (kinetic-scrollable frosted data table)
│   ├── banner.py           # VitreBanner (in-app alert/status banner)
│   ├── checkbox.py         # VitreCheckbox
│   ├── switch.py           # VitreSwitch (iOS-style fluid toggle switch)
│   ├── slider.py           # VitreSlider (custom acrylic groove and thumb)
│   ├── segmented.py        # VitreSegmentedControl (pill switcher)
│   ├── selectbox.py        # VitreSelectBox (acrylic dropdown)
│   ├── badge.py            # VitreBadge (status and counter tags)
│   ├── list.py             # VitreList, VitreListItem (kinetic drag scrolling)
│   └── menu.py             # VitreMenu (frosted acrylic context menus)
│
└── dialogs/                # Modals, sheets, and alerts
    ├── system_dialog.py    # VitreSystemDialog, VitreSystemDialogs, DeleteConfirmDialog, ProtectedFolderDialog
    ├── dialog_auth.py      # AdminAuthDialog, AppActionConfirmDialog, PAM verification
    ├── open_with.py        # OpenWithDialog (Application associations and custom exec)
    ├── dialog.py           # VitreDialog, VitreFileDialog, VitreColorDialog
    ├── alert.py            # VitreAlert (information, warning, error, confirmation)
    ├── notification.py     # In-app acrylic toast notification banners
    ├── popup.py            # Positioned acrylic popups and flyouts
    └── tooltip.py          # Acrylic hover tooltips
```

---

## 2. Quick Installation & Imports

Vitre UI is available directly in the Artan OS development environment or installable via `.deb` (`vitre-ui_<version>_all.deb`).

```python
from src.vitre_ui import (
    # Windows & Surfaces
    VitreWindow,
    VitreCard,
    VitreLayout,
    VitreRow,
    VitreColumn,
    VitreGrid,
    VitreStack,
    # Controls
    VitreButton,
    VitreInput,
    VitreText,
    VitreSpacer,
    # Theme & Core
    theme,
    VitreTheme,
    Colors,
    VitreElement,
)
```

---

## 3. Hello World Application

```python
import sys
from PySide6.QtWidgets import QApplication
from src.vitre_ui import (
    VitreWindow,
    VitreColumn,
    VitreText,
    VitreButton,
    VitreSpacer,
)

app = QApplication.instance() or QApplication(sys.argv)

# 1. Create Acrylic Window
win = VitreWindow(title="My First Vitre App", width=480, height=360)

# 2. Setup Layout
layout = VitreColumn(win.content_area())
layout.set_margins(24)
layout.set_spacing(16)

# 3. Add Components with IDs
header = VitreText("Welcome to Vitre UI", size="h1", weight="bold", id="heading_text")
desc = VitreText("Native frosted glass user interfaces for Artan OS.", size="body", variant="secondary")
btn = VitreButton("Get Started", variant="primary", id="start_btn")

layout.add_widget(header)
layout.add_widget(desc)
layout.add_spacer(stretch=1)  # Push button to bottom
layout.add_widget(btn)

# 4. Access elements dynamically via ID
VitreButton.getId("start_btn").clicked.connect(lambda: print("Started!"))

win.show()
sys.exit(app.exec())
```

---

## 4. Documentation Index

- [Core Subsystem Documentation](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/element.md)
  - [Element Registry & ID System](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/element.md)
  - [Theme & Dark/Light System](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/theme.md)
  - [Color Tokens & Palettes](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/colors.md)
  - [Responsive Breakpoints & Layouts](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/core/responsive.md)
- [Element Reference Documentation](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/layout.md)
  - [VitreLayout & Box Layouts](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/layout.md)
  - [VitreSpacer (Spacing & Gaps)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/spacer.md)
  - [VitreButton](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/button.md)
  - [VitreInput & Search](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/input.md)
  - [VitreText (Typography)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/text.md)
  - [VitreCard (Frosted Container)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/card.md)
  - [Controls & Form Elements](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/controls.md)
  - [System Dialogs & Lightbox (dialogs.md)](file:///c:/Onur/_ArtanOS_Vitre/docs/vitre_ui/elements/dialogs.md)
