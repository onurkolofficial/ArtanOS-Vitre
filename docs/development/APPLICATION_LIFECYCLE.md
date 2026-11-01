# Vitre Application Lifecycle Guide

This document details the **Application Lifecycle (Yaşam Döngüsü)** model provided by `VitreApplication` in **Artan OS / Vitre UI**.

---

## 1. Lifecycle State Machine

Every Vitre application transitions through a structured sequence of lifecycle states:

```
[ UNINITIALIZED ]
       │
       ▼ (Instantiation)
[ INITIALIZING ]  ──► on_init()
       │
       ▼ (Settings loaded, Services bound)
   [ READY ]      ──► Window created & state restored
       │
       ▼ (Event loop entered)
  [ RUNNING ]     ──► on_start()
    │      ▲
    │      │
    ▼      │  (System sleep or window hidden / restored)
[ SUSPENDED ]     ──► on_pause() / on_resume()
       │
       ▼ (Quit signal or window closed)
[ TERMINATING ]   ──► on_save_state() & on_terminate()
       │
       ▼
 [ TERMINATED ]
```

### State Enum (`LifecycleState`)
- `UNINITIALIZED`: Object allocated before construction completes.
- `INITIALIZING`: App settings and core integrations are being configured.
- `READY`: Window instantiated, state restored, ready to enter the main event loop.
- `RUNNING`: Main event loop is active and processing user interactions.
- `SUSPENDED`: Application or system is idle, minimized, or in sleep mode.
- `TERMINATING`: Application is performing teardown, state persistence, and socket cleanup.
- `TERMINATED`: Process has released resources and exited.

---

## 2. Lifecycle Hooks & Methods

Subclass `VitreApplication` to intercept application lifecycle events:

### `on_init(self) -> None`
Invoked immediately after `AppSettings` are loaded and single-instance verification passes.
```python
def on_init(self):
    # Initialize databases, cache directories, or background service handles
    self.db_conn = sqlite3.connect(self.settings.config_path.parent / "data.db")
```

### `create_main_window(self) -> Optional[QWidget]`
Factory method called during startup to instantiate the primary top-level window.
```python
def create_main_window(self):
    return VitreCalculatorWindow()
```

### `on_window_created(self, window: QWidget) -> None`
Invoked immediately after the main window is created and registered with the application.
```python
def on_window_created(self, window):
    window.setObjectName("myAppMainWindow")
```

### `on_start(self) -> None`
Invoked right after the main window is displayed and the Qt event loop becomes active.
```python
def on_start(self):
    # Start periodic background timers or trigger network checks
    self.sync_timer.start(30000)
```

### `on_pause(self) -> None` & `on_resume(self) -> None`
Invoked when the application or operating system is suspended, or when all windows are minimized.
```python
def on_pause(self):
    # Throttle rendering and stop expensive CPU animation timers
    self.animator.pause()

def on_resume(self):
    # Resume normal animation framerate and refresh stale data
    self.animator.resume()
```

### `on_theme_changed(self, theme_mode: ThemeMode, palette: VitrePalette) -> None`
Invoked dynamically whenever the user switches between Dark and Light mode or changes the system accent color.
```python
def on_theme_changed(self, theme_mode, palette):
    is_dark = (theme_mode == ThemeMode.DARK)
    self.custom_canvas.update_colors(palette.accent, is_dark)
```

### `on_locale_changed(self, locale_code: str) -> None`
Invoked when the system language changes (e.g. from English `en` to Turkish `tr`).
```python
def on_locale_changed(self, locale_code):
    self.retranslate_ui()
```

### `on_new_instance(self, args: List[str], cwd: str) -> None`
In single-instance mode (`single_instance=True`), this method is invoked when a user launches a second instance. The primary instance intercepts the CLI arguments, raises its window to the foreground, and processes the new arguments.
```python
def on_new_instance(self, args, cwd):
    super().on_new_instance(args, cwd)  # Automatically calls activate_main_window()
    if args:
        self.process_cli_args(args)
```

### `on_open_file(self, file_path: str) -> None`
Invoked when a file path is passed to the application via command line or file manager double-click.
```python
def on_open_file(self, file_path):
    self.main_window.open_document(file_path)
```

### `on_save_state(self, state_dict: Dict[str, Any]) -> None`
Invoked right before termination. Populate `state_dict` with custom session data to be persisted to disk.
```python
def on_save_state(self, state_dict):
    state_dict["last_active_tab"] = self.main_window.get_current_tab()
    state_dict["recent_files"] = self.recent_files_list
```

### `on_restore_state(self, state_dict: Dict[str, Any]) -> None`
Invoked during startup if a previous session state dictionary was saved.
```python
def on_restore_state(self, state_dict):
    tab_idx = state_dict.get("last_active_tab", 0)
    self.main_window.set_current_tab(tab_idx)
```

### `on_terminate(self) -> None`
The final teardown hook before process shutdown. Flush buffers and close threads.
```python
def on_terminate(self):
    self.worker_thread.stop()
```

---

## 3. Persistent App Settings (`AppSettings`)

Every application automatically receives an instance of `AppSettings` keyed by its `app_id`.

```python
# Access settings via the application instance
settings = app.settings

# Reading settings
theme_mode = settings.get("ui.theme", default="dark")
volume = settings.get("sound.volume", default=80)

# Writing settings (auto-saved to ~/.config/artan/apps/<app_id>/settings.json)
settings.set("ui.theme", "light")
settings.set("sound.volume", 90)

# Reactive notification
settings.setting_changed.connect(lambda key, val: print(f"Setting updated: {key} -> {val}"))
```

---

## 4. Window Geometry Persistence (`WindowStateManager`)

`WindowStateManager` automatically preserves window size, position, and maximized state across sessions:
- Position coordinates (`x`, `y`) are validated against active display monitors (`QGuiApplication.screens()`) to prevent off-screen window placement.
- When `VitreWindow` closes or the app terminates, window geometry is flushed to `settings.json`.

---

## 5. Command-Line Interface (CLI) Parameters & Subcommands

Every `VitreApplication` supports the following standard parameters:
- `-v`, `--version`: Prints application version.
- `--theme <dark|light>`: Forces specific UI theme mode.
- `--locale <code>`: Sets language code (e.g. `tr`, `en`).
- `--debug`: Enables verbose logging output.
- `--as-admin`, `--admin`: Launches application with elevated administrator session and badge.

To define custom arguments, handle incoming CLI commands in single-instance mode, or build headless terminal commands:
👉 See the comprehensive [CLI Parameters & Commands Guide](CLI_COMMANDS.md).

---

## 6. Single-Instance Management & Admin Isolation (`SingleInstanceGuard`)

Applications configured with `single_instance=True` serialize multiple process invocations via local domain sockets:
- The standard user process listens on `artan_app_<app_id>`. Secondary process launches forward arguments to the primary instance (`on_handle_arguments`).
- **Administrator Elevation Isolation (`--as-admin` / `VITRE_ADMIN=1`)**: When launched elevated, the socket name is isolated as `artan_app_<app_id>_admin`. This ensures that an administrator instance opens a dedicated elevated window rather than forwarding to an unprivileged window.
- In-app elevation check:
  ```python
  from src.vitre_shell.services.auth_service import is_running_as_admin

  if is_running_as_admin():
      # Elevated UI state and privileged file operations
      pass
  ```
