# Vitre UI Element: Controls & Form Elements Reference (`controls/`)

This reference document covers the complete set of interactive controls and form inputs provided by Vitre UI, each supporting native theme styling and dynamic ID querying.

---

## 1. `VitreSwitch` (Toggle Switch)

An iOS-style fluid toggle switch with smooth animated pill sliding and theme-aware accent track fill:

```python
from src.vitre_ui import VitreSwitch

switch = VitreSwitch(checked=True, id="dark_mode_switch")
switch.toggled.connect(lambda on: print("Switch state:", on))

# Lookup by ID:
sw = VitreSwitch.getId("dark_mode_switch")
```

---

## 2. `VitreCheckbox` (Checkbox)

Custom acrylic checkbox with accent checkmark and smooth hover states:

```python
from src.vitre_ui import VitreCheckbox

chk = VitreCheckbox("Enable Hardware Acceleration", checked=True, id="chk_hw_accel")
chk.stateChanged.connect(self.on_chk_changed)

# Lookup by ID:
c = VitreCheckbox.getId("chk_hw_accel")
```

---

## 3. `VitreRadioButton` (Radio Button)

Exclusive option selector with accent indicator:

```python
from src.vitre_ui import VitreRadioButton

radio1 = VitreRadioButton("Single Panel Mode", id="radio_single")
radio2 = VitreRadioButton("Dual Panel Mode", id="radio_dual")
```

---

## 4. `VitreSlider` (Value Slider)

Custom acrylic track slider with circular handle and active fill:

```python
from src.vitre_ui import VitreSlider

slider = VitreSlider(min_val=0, max_val=100, value=75, id="volume_slider")
slider.valueChanged.connect(lambda val: print("Volume:", val))

# Lookup by ID:
s = VitreSlider.getId("volume_slider")
```

---

## 5. `VitreSegmentedControl` (Pill Switcher)

Horizontal pill segmented container for switching views or filter modes:

```python
from src.vitre_ui import VitreSegmentedControl

segmented = VitreSegmentedControl(
    items=["Daily", "Weekly", "Monthly", "Yearly"],
    initial_index=0,
    id="time_range_segmented"
)
segmented.current_changed.connect(lambda label: print("Selected:", label))
```

---

## 6. `VitreSelectBox` (Dropdown Combo Box)

Acrylic styled dropdown combobox with custom popup list:

```python
from src.vitre_ui import VitreSelectBox

select = VitreSelectBox(items=["Turkish", "English", "German", "French"], id="lang_select")
select.currentTextChanged.connect(lambda text: print("Language:", text))
```

---

## 7. `VitreBadge` (Status & Tag Badge)

Small pill badge for notification counters, tags, and status indicators:

```python
from src.vitre_ui import VitreBadge

badge_new = VitreBadge("NEW", variant="accent", id="badge_new_feature")
badge_count = VitreBadge("5", variant="primary", id="badge_unread_count")
```

---

## 8. `VitreList` (Kinetic Scrollable List)

Card-based list container supporting kinetic drag-scrolling, customizable item rows, and empty-state placeholders:

```python
from src.vitre_ui import VitreList, VitreListItem

list_view = VitreList(id="downloads_list")

# Add items:
item1 = VitreListItem(title="Ubuntu 24.04 ISO", subtitle="4.2 GB - Completed", icon="file")
item2 = VitreListItem(title="Artan OS Wallpaper", subtitle="12 MB - Completed", icon="image")

list_view.add_item(item1)
list_view.add_item(item2)

list_view.item_clicked.connect(lambda item, idx: print("Clicked item:", item.title))
```

---

## 9. `VitreIcon` & `VitreIconBadge` (Vector Icon & Frosted Badge)

Theme-reactive vector SVG icon and circular/rounded frosted badge container that replaces raw `QLabel` + `SvgIconHelper.pixmap()` calls:

```python
from src.vitre_ui import VitreIcon, VitreIconBadge

# Inline vector icon:
ico = VitreIcon(icon="globe", size=18, variant="accent", id="lang_icon")

# Circular frosted badge with vector icon inside:
badge = VitreIconBadge(icon="check", size=64, icon_size=34, variant="success", id="finish_badge")
```

---

## 10. `VitreStepper` (Horizontal Wizard Stepper)

Compact horizontal step progress indicator for multi-step wizards and installers:

```python
from src.vitre_ui import VitreStepper

stepper = VitreStepper(
    steps=["1. Language", "2. Timezone", "3. Disk", "4. User", "5. Install", "6. Finish"],
    active_index=0,
    id="wizard_stepper",
)
stepper.set_active_step(2)
```

---

## 11. `VitreOptionList` (Single-Selection Option List)

Frosted-glass single-selection list control with kinetic drag scrolling and `VitreScrollBar` integration (replaces raw `QListWidget`):

```python
from src.vitre_ui import VitreOptionList

opt_list = VitreOptionList(id="language_option_list")
opt_list.add_option("Türkçe — Turkish", data="tr")
opt_list.add_option("English — United States", data="en")
opt_list.set_current_index(0)
opt_list.current_changed.connect(lambda row, code: print("Selected:", row, code))
```

---

## 12. `VitreLogView` (Monospace Terminal Log Viewer)

Read-only frosted monospace terminal output viewer with auto-scroll (replaces raw `QPlainTextEdit`):

```python
from src.vitre_ui import VitreLogView

log = VitreLogView(max_lines=2000, id="install_log")
log.append_line("[14:30:01] $ mkfs.btrfs -f -L ArtanOS /dev/nvme0n1p2")
```

---

## 13. `VitreAllocationBar` & `VitreWorldClockBand`

- **`VitreAllocationBar`**: Multi-segment proportional partition/resource allocation bar with labels and legend (`VitreAllocationSegment`).
- **`VitreWorldClockBand`**: 24-meridian visual UTC timezone band with live local digital clock.

```python
from src.vitre_ui import VitreAllocationBar, VitreAllocationSegment, VitreWorldClockBand

alloc = VitreAllocationBar(
    segments=[
        VitreAllocationSegment("EFI 512M", weight=0.15, variant="success"),
        VitreAllocationSegment("ArtanOS Root — Btrfs (@, @home, @snapshots)", weight=0.85, variant="accent"),
    ],
    legend="GPT • /boot/efi (FAT32) + / (BTRFS)",
    id="disk_alloc_bar",
)

tz_band = VitreWorldClockBand(tz_id="Europe/Istanbul", utc_offset="UTC+03:00", id="tz_band")
```
