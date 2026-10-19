# Vitre UI Core: Element ID & Registry Architecture (`element.py`)

The **Element ID & Registry Architecture** (`src.vitre_ui.core.element`) enables declarative string-based element identifiers across all Vitre UI components and type-safe query lookups via `Vitre<ELEMENT>.getId(id)`.

---

## 1. Architectural Overview

Traditional Qt widget hierarchies often require keeping references across multiple scopes or searching manually using `findChild(QWidget, "objectName")`. Vitre UI simplifies this with a centralized, thread-safe, weak reference-backed registry:

```
[ Widget Instantiation ]
  btn = VitreButton("Save", id="btn_save")
         │
         ▼
  Registers in VitreRegistry (weakref.ref(btn))
  Sets native QObject.setObjectName("btn_save")
  Hooks into QObject.destroyed signal
         │
         ▼
[ Type-Safe Query Anywhere in Codebase ]
  VitreButton.getId("btn_save") ───> Returns VitreButton instance!
  VitreInput.getId("btn_save")  ───> Returns None (Type safety protection!)
  VitreElement.getId("btn_save")───> Returns object regardless of specific class
```

---

## 2. Key Components

### 1. `VitreRegistry`
Global singleton that tracks active Vitre elements by unique string identifier:
- **`register(element_id: str, element: Any) -> None`**: Registers an element using `weakref.ref`.
- **`unregister(element_id: str, element: Optional[Any] = None) -> None`**: Removes an element.
- **`get(element_id: str, expected_type: Optional[Type[T]] = None) -> Optional[T]`**: Fetches the element. If `expected_type` is provided, ensures `isinstance(obj, expected_type)`. If deleted or invalidated, automatically purges the dead reference and returns `None`.
- **`has(element_id: str) -> bool`**: Checks if an active element exists.
- **`all() -> Dict[str, Any]`**: Snapshot dictionary of all live registered elements.
- **`by_type(cls) -> List[T]`**: All active elements matching a specific type.
- **`clear() -> None`**: Flushes the registry (useful in test teardown).

### 2. `_GetIdDescriptor`
A Python descriptor installed on `VitreElementMixin`:
- **When called on a Class**:
  `VitreButton.getId("submit_btn")` -> Queries `VitreRegistry` and verifies `isinstance(obj, VitreButton)`.
- **When called on an Instance**:
  `btn.getId()` -> Returns `btn.id` (its own identifier).
  `btn.getId("other_id")` -> Queries `VitreRegistry` using the parent class type filter.
- **Aliases**: `get_id` and `getById` are provided for snake_case and camelCase compatibility.

### 3. `VitreElementMixin`
The base mixin inherited by all Vitre components (`VitreButton`, `VitreInput`, `VitreLayout`, `VitreCard`, `VitreSpacer`, etc.):
- **`id` Property (Getter & Setter)**:
  ```python
  btn = VitreButton("Action", id="action_btn")
  print(btn.id)  # "action_btn"

  # Dynamic update:
  btn.id = "new_action_btn"  # Unregisters old id, registers new id
  ```
- **Qt CSS Integration**: Setting `id` automatically synchronizes the native Qt `objectName`, allowing targeted styling via QSS:
  ```css
  #btn_save {
      background-color: #2563eb;
  }
  ```

---

## 3. Usage Examples

### Defining and Accessing Elements:
```python
from src.vitre_ui import VitreButton, VitreInput, VitreText, VitreCard, VitreElement

# 1. Instantiate with IDs
save_btn = VitreButton("Save Profile", id="profile_save_btn")
name_input = VitreInput(placeholder="Full Name", id="profile_name_input")
status_label = VitreText("Ready", id="profile_status")

# 2. Type-Safe Querying
btn = VitreButton.getId("profile_save_btn")
if btn:
    btn.setEnabled(False)

inp = VitreInput.getId("profile_name_input")
if inp:
    print("User entered:", inp.text())

# 3. Type Mismatch Protection
# Attempting to fetch a Button as an Input returns None:
bad_query = VitreInput.getId("profile_save_btn")
assert bad_query is None

# 4. Universal Lookup
any_elem = VitreElement.getId("profile_save_btn")
assert any_elem is save_btn
```

---

## 4. Zero Memory Leaks & Lifecycle Safety

1. **Weak References**: Elements are held via `weakref.ref(widget)`. If Python garbage-collects a widget, the registry does not keep it alive.
2. **C++ Qt Destruction Monitoring**: When a widget is destroyed in the Qt C++ runtime (via `deleteLater()` or when its parent QWidget is destroyed), the `destroyed` signal fires:
   ```python
   element.destroyed.connect(lambda: VitreRegistry.unregister(element_id))
   ```
3. **C++ Invalidation Guard (`is_widget_valid`)**: Handles `shiboken6.isValid(widget)` and catches `RuntimeError: Internal C++ object already deleted` before accessing dead pointers.
