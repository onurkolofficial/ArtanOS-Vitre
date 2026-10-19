# Vitre UI Element: Text Input Architecture (`input.py`)

The **VitreInput** and **VitreSearchInput** components (`src.vitre_ui.controls.input`) provide modern text fields with frosted glass styling, focus glow rings, leading/trailing icon slots, clear buttons, and dynamic ID querying.

---

## 1. Classes & Variants

```python
from src.vitre_ui import VitreInput, VitreSearchInput

# 1. Standard Input
name_input = VitreInput(placeholder="Enter username...", id="username_field")

# 2. Password Input
pass_input = VitreInput(placeholder="Password", password=True, id="password_field")

# 3. Search Input with built-in search icon & clear button
search_box = VitreSearchInput(placeholder="Search files...", id="global_search")
```

---

## 2. Dynamic ID Querying

Input fields are fully registered in `VitreRegistry` and accessible via `VitreInput.getId(id)`:

```python
# Read entered text by ID:
field = VitreInput.getId("username_field")
if field:
    user_text = field.text()
    print("User entered:", user_text)

# Listen to text changes:
search = VitreSearchInput.getId("global_search")
if search:
    search.textChanged.connect(self.filter_results)
```

---

## 3. Parameter Reference

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `text` | `str` | `""` | Initial string value. |
| `placeholder` | `str` | `""` | Hint text displayed when field is empty. |
| `icon` | `Optional[str]` | `None` | Leading SVG icon name. |
| `password` | `bool` | `False` | Masks input text if True. |
| `clear_button`| `bool` | `True` | Displays trailing clear button when text is present. |
| `id` | `Optional[str]` | `None` | Unique element identifier for `VitreInput.getId()`. |
