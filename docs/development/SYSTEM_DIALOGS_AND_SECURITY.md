# System Dialogs & Administrator Privilege Elevation Architecture

This document details the architecture of system dialogs (lightbox overlays), window layering, and the Administrator Privilege Elevation workflow in **Artan OS** and **Vitre UI**.

---

## 1. System Lightbox Architecture

Artan OS presents modal dialogs as frosted acrylic lightbox overlays covering the screen or host window, rather than using native X11/Wayland window manager title bars and borders.

### 1.1 Layer and Geometry Management

System dialogs dynamically select the optimal window type based on their invocation context:

```
┌─────────────────────────────────────────────────────────────┐
│ Arvit Wayland Compositor (arvit/core.c & arvit/xdg.c)       │
│                                                             │
│  - server->layer_top Elevation:                             │
│    System dialogs (is_system_dialog) attach directly to     │
│    server->layer_top scene tree, strictly above all client  │
│    application windows (views_tree).                        │
│  - Fullscreen & Zero-Offset Alignment:                      │
│    view_set_position(view, 0, 0);                           │
│  - Focus Guarantee:                                         │
│    Client application windows cannot steal focus or cover   │
│    system dialogs while mapped.                             │
└──────────────────────────────┬──────────────────────────────┘
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                     ▼
┌──────────────────────────────┐    ┌──────────────────────────────┐
│ Desktop Shell Context        │    │ Standalone Application       │
│ (Desktop Surface)            │    │ (Wayland Toplevel)           │
│                              │    │                              │
│ - Qt.WindowType.Dialog       │    │ - Qt.WindowType.Dialog       │
│ - WindowStaysOnTopHint       │    │ - WindowStaysOnTopHint       │
│ - FramelessWindowHint        │    │ - FramelessWindowHint        │
│ - _q_waylandAppId applied    │    │ - _q_waylandAppId applied    │
│ - Elevated to layer_top      │    │ - Elevated to layer_top      │
└──────────────────────────────┘    └──────────────────────────────┘
```

1. **Universal Top Layer (`server->layer_top`)**:
   - `VitreSystemDialog` is instantiated as a standalone Wayland surface with `Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint`.
   - The Arvit compositor identifies system dialogs (`is_system_dialog_identifier()`) by `app_id` (`vitre-system-dialog`) or title prefix and attaches their scene tree directly to `server->layer_top`.
   - Because standard application windows live in `server->views_tree`, no client application (terminal, browser, file manager) can ever be drawn on top of or obscure a system dialog.
2. **Focus and Input Security**:
   - When a system dialog is active, compositor-level `focus_view()` protection prevents background windows from stealing focus.
3. **Compositor Alignment (`arvit/xdg.c`)**:
   - Arvit sets system dialog coordinates to `(0, 0)`, allowing full-screen lightbox coverage over both desktop and application surfaces.

---

## 2. Administrator Privilege Elevation Workflow

When a user selects "Open as Administrator", the following security pipeline executes:

```
[User triggers "Open as Administrator"]
                │
                ▼
      ┌───────────────────┐
      │  AdminAuthDialog  │ ──► Password entry (Local Linux PAM verification)
      └─────────┬─────────┘
                │ Success (ReturnCode == Accepted)
                ▼
      ┌───────────────────────────────┐
      │ Desktop._smart_launch_app()   │
      │ bridge.launch_app(..., admin) │
      └─────────┬─────────────────────┘
                │
                ▼
      ┌───────────────────────────────┐
      │ toplevel_apps.launch()        │
      │ - Argument: --as-admin        │
      │ - Env: VITRE_ADMIN=1          │
      │ - Socket: app_id_admin        │
      └─────────┬─────────────────────┘
                │
                ▼
      ┌───────────────────────────────┐
      │ VitreApplication              │
      │ - Red Administrator badge     │
      │ - Isolated SingleInstanceGuard│
      └───────────────────────────────┘
```

### 2.1 Local PAM Authentication (`auth_service.py`)

Credentials are authenticated directly via Linux PAM (`libpam.so.0`) using Python's `ctypes` bindings.
- Password verification is local, secure, and never written to disk or sent over network.
- Upon correct entry, PAM returns `PAM_SUCCESS (0)`.

### 2.2 Why `--as-admin` and `VITRE_ADMIN=1` are Used Instead of Headless `sudo -H`

Launching GUI applications directly via headless background `sudo -H` causes critical failures in Linux/Wayland:
1. Headless background processes lack an interactive terminal (tty); `sudo` terminates with `sudo: a terminal is required to read the password`.
2. The `root` user does not have permission to access the unprivileged user's `WAYLAND_DISPLAY` socket or `XDG_RUNTIME_DIR`.
3. The user has already authenticated in `AdminAuthDialog`.

Therefore, in Vitre architecture:
- Applications run under the graphical session user with valid Wayland socket access.
- `--as-admin` is appended to CLI arguments.
- `VITRE_ADMIN="1"` and `ARTAN_ADMIN="1"` environment variables are set.
- Privileged operations (package management, root disk operations) use authenticated sudo helpers when required.

### 2.3 Single Instance Guard Isolation (`SingleInstanceGuard`)

For single-instance applications like `vitre-files` or `vitre-settings`:
- Unprivileged instances listen on domain socket `artan_app_<app_id>`.
- Elevated instances listen on domain socket `artan_app_<app_id>_admin`.
- This ensures that launching an admin instance opens a separate, elevated window rather than forwarding arguments to an existing unprivileged window.

### 2.4 Visual Indicators

Applications running elevated display prominent visual cues:
1. **Window Title**: Suffixed with `[Administrator]` or `[Yönetici]`.
2. **HeaderBar Badge**: Red dotted `VitreBadge(variant="danger", text="Administrator")` on the top bar.
3. **Terminal Banner**: `vitre-terminal` displays a red top warning banner.

### 2.5 Vitre Terminal Elevated Root Shell Integration (`PtySession`)

When `vitre-terminal` is launched elevated (`--as-admin` or `VITRE_ADMIN=1`):
- The PTY session layer (`pty_session.py`) checks `is_running_as_admin()` during `os.fork()`.
- Spawns `/usr/bin/sudo -s` instead of the standard user shell, attaching directly to a root shell (`root@Onur-PC:#`).
- Users can execute administrative commands without needing to manually run `sudo su`.

### 2.6 External (.deb / System) Applications and Terminals (Foot, etc.)

When external packages and binary executables outside the Vitre core are launched with administrative elevation, `AppsManager._launch_elevated()` handles execution:
- **Terminal Emulators**: Applications like `foot`, `alacritty`, `xterm`, `kitty`, and `gnome-terminal` are identified and executed with `-e sudo -s` or `-- sudo -s`, spawning an interactive root prompt.
- **Graphical & General Applications**: Executed with `sudo -E <command>`, preserving `WAYLAND_DISPLAY`, `XDG_RUNTIME_DIR`, and session environment variables to maintain Wayland/X11 compositor connectivity.

### 2.7 Administrator Authentication Dialog (`AdminAuthDialog`)

`AdminAuthDialog` provides a cohesive frosted acrylic lightbox interface:
- **Frosted Acrylic Card**: Centered 420px container with backdrop blur and drop shadow.
- **User Identity Row**: Displays active user avatar, real name, and username.
- **Password Input**: Rounded container with lock icon, password eye visibility toggle, and Enter key submission.
- **Action Buttons**: Uses standard `VitreButton` components for Cancel and localized Authenticate actions.

---

## 3. Code Examples

### 3.1 Launching an Elevated Application

```python
from src.vitre_shell.services.apps_manager import apps_manager
from src.vitre_shell.services import toplevel_apps

# Via Toplevel Service
toplevel_apps.launch("vitre-files", as_admin=True)

# Via AppsManager
apps_manager.launch("vitre-terminal", as_admin=True)
```

### 3.2 Checking Elevation Status

```python
from src.vitre_shell.services.auth_service import is_running_as_admin

if is_running_as_admin():
    print("Application is running with administrative privileges.")
```

