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
item2 = VitreListItem(title="Artan Linux Wallpaper", subtitle="12 MB - Completed", icon="image")

list_view.add_item(item1)
list_view.add_item(item2)

list_view.item_clicked.connect(lambda item, idx: print("Clicked item:", item.title))
```
