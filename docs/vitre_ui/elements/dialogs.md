# Vitre UI System Dialogs & Lightbox Architecture

**Vitre UI** provides frameless, hardware-accelerated frosted glass (acrylic) lightbox dialogs across Artan OS for modal interactions, file management operations, administrator privilege elevation, and application association.

All system dialogs eliminate native window manager title bars, borders, and OS decorations entirely; they render centered frosted acrylic cards over a dimmed, blurred full-screen backdrop.

---

## 1. Core Architecture (`VitreSystemDialog`)

`VitreSystemDialog` inherits from `PySide6.QtWidgets.QDialog` and incorporates `VitreElementMixin` and `FrostedGlassMixin`.

```
┌────────────────────────────────────────────────────────────────────────┐
│ Fullscreen Acrylic Lightbox (rgba(10, 15, 29, 0.70) + GPU Blur)        │
│                                                                        │
│                    ┌────────────────────────────┐                      │
│                    │  [Icon] Title              │                      │
│                    │  Description / Content     │                      │
│                    │                            │                      │
│                    │  [Cancel]        [Confirm] │                      │
│                    └────────────────────────────┘                      │
│                     Centered Acrylic Card                              │
└────────────────────────────────────────────────────────────────────────┘
```

### Architectural Guarantees
1. **Universal Top Layer (`server->layer_top`)**:
   - `VitreSystemDialog` is instantiated with `Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint` as an independent toplevel surface.
   - The Arvit compositor elevates system dialogs to `server->layer_top`, strictly above all client application windows (`server->views_tree`), dockbars, and desktop layers.
2. **Arvit Compositor Alignment**:
   - The `arvit/xdg.c` engine identifies system dialogs and stacks them at `(0, 0)`, preventing top-panel or left-padding gaps.
3. **No Native Decorations**:
   - Standard X11/Wayland title bars, minimize/maximize/close buttons, and outer frames are suppressed.
4. **Focus & Modality Protection**:
   - Dialogs capture keyboard and pointer events. Application windows are barred from stealing focus or covering the dialog while mapped. Background dismiss is disabled for security-critical actions (admin credentials and permanent deletion).

---

## 2. Dialog Catalog

### 2.1 File Deletion Confirmation (`DeleteConfirmDialog` / `VitreDeleteConfirmDialog`)

Triggered when deleting items from the desktop or `vitre-files`.

```python
from src.vitre_ui import DeleteConfirmDialog, VitreDeleteConfirmDialog

dlg = DeleteConfirmDialog(
    item_names=["project_report.pdf", "screenshot.png"],
    parent=host_window,
    theme=current_theme,
)
if dlg.exec() == QDialog.DialogCode.Accepted:
    # User confirmed deletion
    perform_delete()
```

- **Red Trash Can Badge**: Danger visual cue.
- **Dynamic Title**: Formats item name or batch count (`Delete 3 Items`).
- **Item Preview List**: Displays target files with file sizes and file-type icons.
- **Actions**: `Cancel` (secondary) and `Delete` (danger red accent `VitreButton`).

---

### 2.2 Administrator Authentication Dialog (`AdminAuthDialog` / `VitreAdminAuthDialog`)

Used for "Open as Administrator" and root privilege operations.

```python
from src.vitre_ui import AdminAuthDialog

# Quick check (returns boolean)
if AdminAuthDialog.request_auth(parent=host_window, action_text="Enter password to run as administrator"):
    launch_app_as_admin()

# Explicit dialog instantiation:
dlg = AdminAuthDialog(parent=host_window, username="onurkol4161")
if dlg.exec() == QDialog.DialogCode.Accepted and dlg.is_authenticated():
    password = dlg.get_password()
```

- **Amber Shield Badge**: Security prompt indicator.
- **User Identity Row**: Avatar, display name, and system username (`@username`).
- **Password Input**:
  - Lock prefix icon.
  - SVG eye button to toggle password reveal.
  - Submits via `Enter` key or primary "Authenticate" (`Doğrula`) action button.
- **Validation & Animation**:
  - Authenticates via Linux PAM (`libpam.so.0`) through ctypes.
  - Card shakes for 260 ms on invalid password with red error label.
  - Displays Caps Lock warning indicator when active.

---

### 2.3 Open With Application Dialog (`OpenWithDialog` / `VitreOpenWithDialog`)

Associates files with installed desktop applications or custom terminal commands.

```python
from src.vitre_ui import OpenWithDialog

dlg = OpenWithDialog(
    file_path=Path("/home/artan/Documents/report.pdf"),
    parent=host_window,
    theme=current_theme,
)
if dlg.exec() == QDialog.DialogCode.Accepted:
    app_info = dlg.get_selected_app()
    # app_info: {'name': 'Vitre PDF', 'exec': 'vitre-pdf %U', 'custom_command': ''}
```

- **File Header Card**: File name, extension, and formatted size.
- **Live Search**: Instant substring filtering of desktop apps.
- **Application List**: Scrollable frosted list with system app icons.
- **Custom Command**: Optional shell execution syntax (e.g., `vlc %f`).
- **Default Association**: "Always use this application for this file type" checkbox.

---

### 2.4 Protected System Folder Warning (`ProtectedFolderDialog`)

Prevents accidental deletion of essential user directories (`Desktop`, `Downloads`, `Documents`, `Music`, `Pictures`).

```python
from src.vitre_ui.dialogs.system_dialog import ProtectedFolderDialog

dlg = ProtectedFolderDialog(folder_name="Documents", parent=host_window)
dlg.exec()
```

- Amber warning shield and localized explanation card.
- Dismissed via a single primary "Understood" button.

---

## 3. High-Level Facade (`VitreSystemDialogs`)

Static convenience functions for single-line invocations:

```python
from src.vitre_ui import VitreSystemDialogs

confirmed = VitreSystemDialogs.confirm_delete(["file.txt"], parent=self)
authorized = VitreSystemDialogs.request_admin(parent=self, action_text="Elevate privilege?")
chosen_app = VitreSystemDialogs.open_with(Path("audio.mp3"), parent=self)
VitreSystemDialogs.protected_folder_warning("Desktop", parent=self)
```

