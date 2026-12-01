# -*- coding: utf-8 -*-
"""
Vitre UI - Core Application Framework & Lifecycle Architecture (VitreApplication)
Unified foundation for ArtanOS native and third-party desktop applications.

Features:
- Structured Application Lifecycle (State Machine: INIT -> READY -> RUNNING -> SUSPENDED -> TERMINATED)
- Single-instance enforcement with cross-process argument forwarding (IPC via QLocalServer)
- Automatic persistent AppSettings management (~/.config/artan/apps/<app_id>/settings.json)
- Window geometry & maximize state persistence
- Reactive system theme & localization (i18n) propagation
- Standard CLI argument parsing (--theme, --locale, --version, --debug, and file paths)
- Unhandled exception crash handler with graceful recovery hooks
"""

import sys
import os
import json
import argparse
import traceback
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any, Union

from PySide6.QtCore import QObject, Signal, QTimer, Qt, QByteArray, QDataStream, QIODevice
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QWidget, QMessageBox
from PySide6.QtGui import QIcon, QGuiApplication

from src.vitre_ui.core.theme import VitreTheme, VitrePalette, ThemeMode
from src.vitre_ui.core.app_settings import AppSettings


# =============================================================================
# Lifecycle State Enumeration
# =============================================================================
class LifecycleState(str, Enum):
    """Execution states representing the application lifecycle."""
    UNINITIALIZED = "uninitialized"
    INITIALIZING = "initializing"
    READY = "ready"
    RUNNING = "running"
    SUSPENDED = "suspended"
    TERMINATING = "terminating"
    TERMINATED = "terminated"


# =============================================================================
# Single-Instance IPC Guard (QLocalServer / QLocalSocket)
# =============================================================================
class SingleInstanceGuard(QObject):
    """
    Guarantees single running instance per app_id.
    When a second instance is started, its arguments and working directory
    are forwarded to the primary instance over a local domain socket.
    """
    message_received = Signal(list, str)  # (arguments, working_directory)

    def __init__(self, app_id: str, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.app_id = app_id
        # Normalize socket name for platform compatibility
        is_admin_mode = (
            os.environ.get("VITRE_ADMIN") == "1"
            or os.environ.get("ARTAN_ADMIN") == "1"
            or any(a in sys.argv for a in ("--as-admin", "--admin"))
        )
        safe_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in app_id)
        suffix = "_admin" if is_admin_mode else ""
        self.server_name = f"artan_app_{safe_id}{suffix}"
        self._server: Optional[QLocalServer] = None
        self._is_primary: bool = False

    def check_and_bind(self, argv: List[str], cwd: str) -> bool:
        """
        Attempts to become primary instance. If another instance is running,
        sends command-line arguments to it and returns False.
        Returns True if this instance became the primary server.
        """
        # Test if an active server already exists
        test_socket = QLocalSocket()
        test_socket.connectToServer(self.server_name)
        if test_socket.waitForConnected(400):
            # Another instance is already alive -> Forward payload
            payload = {
                "argv": argv[1:] if len(argv) > 1 else [],
                "cwd": cwd,
                "pid": os.getpid()
            }
            raw_bytes = json.dumps(payload).encode("utf-8")
            test_socket.write(raw_bytes)
            test_socket.waitForBytesWritten(1000)
            test_socket.disconnectFromServer()
            self._is_primary = False
            return False

        # No server responds -> Cleanup any stale socket file and listen
        QLocalServer.removeServer(self.server_name)
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._handle_incoming_connection)

        if not self._server.listen(self.server_name):
            print(f"[SingleInstance] Warning: Unable to listen on socket '{self.server_name}': {self._server.errorString()}", file=sys.stderr)
            self._is_primary = True
            return True

        self._is_primary = True
        return True

    def _handle_incoming_connection(self):
        """Accepts incoming socket connection from secondary instance."""
        if not self._server:
            return
        socket = self._server.nextPendingConnection()
        if not socket:
            return

        def read_data():
            try:
                data = socket.readAll().data()
                if data:
                    payload = json.loads(data.decode("utf-8"))
                    args = payload.get("argv", [])
                    cwd = payload.get("cwd", os.getcwd())
                    self.message_received.emit(args, cwd)
            except Exception as e:
                print(f"[SingleInstance] Error parsing forwarded arguments: {e}", file=sys.stderr)
            finally:
                socket.disconnectFromServer()

        socket.readyRead.connect(read_data)

    def close(self):
        """Closes the server and releases socket."""
        if self._server:
            self._server.close()
            QLocalServer.removeServer(self.server_name)
            self._server = None


# =============================================================================
# Window State Manager (Geometry & Screen Boundary Safe)
# =============================================================================
class WindowStateManager:
    """Safely saves and restores top-level window geometry to AppSettings."""

    @staticmethod
    def save_window(window: QWidget, settings: AppSettings, key: str = "window_state") -> None:
        if not window or not settings:
            return
        try:
            is_max = window.isMaximized()
            if not is_max:
                geo = window.geometry()
                data = {
                    "x": geo.x(),
                    "y": geo.y(),
                    "width": geo.width(),
                    "height": geo.height(),
                    "maximized": False
                }
            else:
                data = {
                    "maximized": True
                }
            settings.set(key, data, auto_save=True)
        except Exception as e:
            print(f"[WindowStateManager] Failed to save window state: {e}", file=sys.stderr)

    @staticmethod
    def restore_window(window: QWidget, settings: AppSettings, key: str = "window_state") -> None:
        if not window or not settings:
            return
        try:
            data = settings.get(key)
            if not data or not isinstance(data, dict):
                return

            if data.get("maximized"):
                window.showMaximized()
                return

            x = data.get("x")
            y = data.get("y")
            w = data.get("width")
            h = data.get("height")

            if w and h:
                window.resize(max(int(w), window.minimumWidth()), max(int(h), window.minimumHeight()))

            if x is not None and y is not None:
                # Ensure window is inside an available screen
                screens = QGuiApplication.screens()
                window_rect = window.geometry()
                window_rect.moveTo(int(x), int(y))
                visible = any(s.geometry().intersects(window_rect) for s in screens)
                if visible:
                    window.move(int(x), int(y))
        except Exception as e:
            print(f"[WindowStateManager] Failed to restore window state: {e}", file=sys.stderr)


# =============================================================================
# Core VitreApplication Class
# =============================================================================
class VitreApplication(QObject):
    """
    Standard Application Framework & Lifecycle Manager for ArtanOS / Vitre Desktop.

    Subclass this to create native desktop apps with standard life-cycle hooks,
    acrylic aesthetics, single instance control, settings, and CLI arguments.
    """
    _singleton_instance: Optional["VitreApplication"] = None

    # Lifecycle & System Signals
    state_changed = Signal(str)                  # (LifecycleState value)
    theme_changed = Signal(str, object)         # (theme_mode, palette)
    locale_changed = Signal(str)                # (locale_code)
    new_instance_invoked = Signal(list, str)    # (arguments, cwd)
    open_file_requested = Signal(str)           # (filepath)
    window_created = Signal(object)             # (VitreWindow)

    def __init__(
        self,
        app_id: str,
        app_title: str,
        icon: str = "app",
        version: str = "1.0.0.202612",
        single_instance: bool = False,
        default_settings: Optional[Dict[str, Any]] = None,
        parent: Optional[QObject] = None
    ):
        super().__init__(parent)
        VitreApplication._singleton_instance = self

        self.app_id = app_id
        self.app_title = app_title
        self.icon_name = icon
        self.version = version
        # Settings, Store, and System Manager are strictly single-instance; others default to multi-instance
        is_hardcoded_single = self.app_id in ("vitre-settings", "vitre-store", "vitre-sysman", "settings", "store", "sysman")
        self.single_instance_enabled = single_instance or is_hardcoded_single
        self._default_settings = default_settings or {}

        self._state: LifecycleState = LifecycleState.UNINITIALIZED
        self._main_window: Optional[QWidget] = None
        self._single_instance_guard: Optional[SingleInstanceGuard] = None
        self._parsed_args: Optional[argparse.Namespace] = None

        # Ensure QApplication exists
        self.qapp = QApplication.instance() or QApplication(sys.argv)
        self.qapp.setApplicationName(self.app_id)
        self.qapp.setApplicationDisplayName(self.app_title)
        self.qapp.setApplicationVersion(self.version)
        self.qapp.setDesktopFileName(f"{self.app_id}.desktop")

        # Persistent Settings
        self.settings = AppSettings(self.app_id, default_values=self._default_settings, parent=self)

        # Connect application state signals
        self.qapp.aboutToQuit.connect(self._handle_about_to_quit)

        self._set_state(LifecycleState.INITIALIZING)

    @classmethod
    def instance(cls) -> Optional["VitreApplication"]:
        """Returns the active global VitreApplication instance."""
        return cls._singleton_instance

    @classmethod
    def launch(cls, *args, **kwargs) -> int:
        """
        Convenience classmethod to instantiate and run the application.
        Accepts argv either as positional argument or keyword argument.
        Handles both cls.launch(argv) and legacy/defensive cls.launch(cls, argv).
        """
        argv = kwargs.get("argv", None)
        if args:
            if isinstance(args[0], type) and issubclass(args[0], VitreApplication):
                # Handles Cls.launch(Cls, argv)
                if len(args) > 1 and isinstance(args[1], (list, tuple)):
                    argv = list(args[1])
            elif isinstance(args[0], (list, tuple)):
                argv = list(args[0])
        app = cls()
        return app.run(argv)

    @property
    def state(self) -> LifecycleState:
        """Returns current lifecycle state."""
        return self._state

    @property
    def main_window(self) -> Optional[QWidget]:
        """Returns primary application window."""
        return self._main_window

    @property
    def parsed_args(self) -> argparse.Namespace:
        """Returns the parsed command-line arguments namespace."""
        if getattr(self, "_parsed_args", None) is None:
            self._parsed_args = argparse.Namespace()
        return self._parsed_args

    @property
    def args(self) -> argparse.Namespace:
        """Alias for parsed_args."""
        return self.parsed_args

    def set_main_window(self, window: QWidget) -> None:
        """Assigns the primary top-level window for this application."""
        self._main_window = window
        self.window_created.emit(window)
        self.on_window_created(window)

    def _set_state(self, new_state: LifecycleState) -> None:
        if self._state != new_state:
            self._state = new_state
            self.state_changed.emit(new_state.value)

    # =========================================================================
    # Lifecycle Hooks (Override in subclasses)
    # =========================================================================
    def on_init(self) -> None:
        """
        Invoked immediately after construction and settings initialization.
        Override to load core services, databases, or configuration overrides.
        """
        pass

    def on_start(self) -> None:
        """
        Invoked right after the main window is shown and the event loop starts.
        Override to start background tasks, timers, or initial network sync.
        """
        pass

    def create_main_window(self) -> Optional[QWidget]:
        """
        Factory method to instantiate the primary VitreWindow.
        Subclasses should implement this method or call set_main_window().
        """
        return None

    def on_window_created(self, window: QWidget) -> None:
        """Invoked when the primary application window is instantiated."""
        pass

    def on_pause(self) -> None:
        """
        Invoked when the application or system is suspended or minimized.
        Override to pause animations or background resource polling.
        """
        pass

    def on_resume(self) -> None:
        """
        Invoked when application becomes active or foregrounded again.
        Override to resume polling or refresh UI state.
        """
        pass

    def on_theme_changed(self, theme_mode: ThemeMode, palette: VitrePalette) -> None:
        """
        Invoked when system theme changes (Light/Dark or Accent color).
        Override to update custom widgets or canvas graphics.
        """
        pass

    def on_locale_changed(self, locale_code: str) -> None:
        """
        Invoked when the system language changes.
        Override to retranslate views or formatters.
        Default implementation re-translates the main window if available.
        """
        if self.main_window and hasattr(self.main_window, "retranslate_ui"):
            self.main_window.retranslate_ui()

    def on_new_instance(self, args: List[str], cwd: str) -> None:
        """
        Invoked when a secondary instance tries to run (in single-instance mode).
        Brings window to foreground and processes new command arguments.
        """
        self.activate_main_window()
        # If files were passed in new instance, trigger on_open_file
        for arg in args:
            if not arg.startswith("-") and Path(cwd, arg).exists():
                self.on_open_file(str(Path(cwd, arg).resolve()))

    def on_open_file(self, file_path: str) -> None:
        """Invoked when a file is opened via CLI or file manager association."""
        pass

    def on_save_state(self, state_dict: Dict[str, Any]) -> None:
        """
        Invoked before termination to persist application state.
        Subclasses can populate state_dict with custom session values.
        """
        pass

    def on_restore_state(self, state_dict: Dict[str, Any]) -> None:
        """
        Invoked during startup if previous saved session state is present.
        Override to restore open documents, active tabs, or draft text.
        """
        pass

    def on_terminate(self) -> None:
        """
        Invoked when the application is shutting down.
        Override to safely close threads, flush buffers, or disconnect sockets.
        """
        pass

    # =========================================================================
    # Window Activation & Helpers
    # =========================================================================
    def activate_main_window(self) -> None:
        """Safely raises and brings the main window to the front."""
        if not self._main_window:
            return
        if self._main_window.isMinimized():
            self._main_window.showNormal()
        self._main_window.show()
        self._main_window.raise_()
        self._main_window.activateWindow()

    # =========================================================================
    # CLI Argument Parsing
    # =========================================================================
    def _create_arg_parser(self) -> argparse.ArgumentParser:
        """Constructs standard argument parser for Vitre applications."""
        parser = argparse.ArgumentParser(
            prog=self.app_id,
            description=f"{self.app_title} - Native ArtanOS Application"
        )
        parser.add_argument(
            "-v", "--version",
            action="version",
            version=f"{self.app_title} {self.version}"
        )
        parser.add_argument(
            "--theme",
            choices=["dark", "light", "system"],
            default=None,
            help="Force specific UI theme (dark, light)"
        )
        parser.add_argument(
            "--locale",
            type=str,
            default=None,
            help="Force language/locale code (e.g. 'tr', 'en')"
        )
        parser.add_argument(
            "--debug",
            action="store_true",
            help="Enable verbose debug logging"
        )
        parser.add_argument(
            "--admin", "--as-admin",
            dest="as_admin",
            action="store_true",
            default=False,
            help="Run application with administrative privileges"
        )
        parser.add_argument(
            "files",
            nargs="*",
            default=[],
            help="File paths to open"
        )
        return parser

    def parse_arguments(self, argv: Optional[List[str]] = None) -> argparse.Namespace:
        """Parses CLI arguments and stores them in self._parsed_args."""
        parser = self._create_arg_parser()
        # Parse known args to permit custom application extra arguments
        args, extra = parser.parse_known_args(argv[1:] if argv is not None else sys.argv[1:])
        self._parsed_args = args
        return args

    # =========================================================================
    # Internal Handlers & System Subscriptions
    # =========================================================================
    def _setup_system_integrations(self):
        """Subscribes to shell theme, i18n, and cursor filters."""
        # 1. Cursor Filter
        try:
            from src.vitre_shell.services.cursor_service import install_global_cursor_filter
            install_global_cursor_filter(self.qapp)
        except Exception:
            pass

        # 2. i18n Language Subscription
        try:
            from src.vitre_shell.core.i18n import subscribe as subscribe_i18n, set_language
            if self._parsed_args and self._parsed_args.locale:
                set_language(self._parsed_args.locale)
            subscribe_i18n(self._handle_locale_change)
        except Exception:
            pass

        # 2b. Universal Unicode / CJK font fallback support.
        #    Ensures Chinese, Japanese, Korean, and other complex scripts
        #    render correctly across all Vitre applications.
        try:
            from src.vitre_ui.core.font_helper import ensure_unicode_font_support
            ensure_unicode_font_support()
        except Exception:
            pass

        # 3. Cross-process locale changes via ConfigManager file watcher.
        #    When Settings writes config.set("locale", ...), other Vitre app
        #    processes pick it up here and re-translate their UI live.
        try:
            from src.vitre_shell.core.config import config
            config.subscribe(self._on_config_locale_changed)
        except Exception:
            pass

        # 3. Vitre Theme Subscription
        try:
            VitreTheme.subscribe(self._handle_theme_change)
            if self._parsed_args and self._parsed_args.theme:
                mode = ThemeMode.LIGHT if self._parsed_args.theme == "light" else ThemeMode.DARK
                VitreTheme.set_mode(mode)
        except Exception:
            pass

        # 4. Vitre Tooltips Integration
        try:
            from src.vitre_ui.dialogs.tooltip import install_vitre_tooltip_filter
            install_vitre_tooltip_filter(self.qapp)
        except Exception:
            pass

    def _handle_theme_change(self, palette: VitrePalette):
        self.theme_changed.emit(palette.mode.value, palette)
        self.on_theme_changed(palette.mode, palette)

    def _handle_locale_change(self, *args):
        try:
            from src.vitre_shell.core.i18n import get_language
            current_lang = get_language()
        except Exception:
            current_lang = "auto"
        self.locale_changed.emit(current_lang)
        self.on_locale_changed(current_lang)

    def _on_config_locale_changed(self, key_path: str, value: Any) -> None:
        """Handles cross-process locale changes written to the config file (e.g. from Settings)."""
        if key_path == "locale":
            from src.vitre_shell.core.i18n import set_language
            set_language(str(value))

    def _handle_incoming_instance(self, args: List[str], cwd: str):
        """Triggered when another process runs with same app_id."""
        self.new_instance_invoked.emit(args, cwd)
        self.on_new_instance(args, cwd)

    def _handle_about_to_quit(self):
        """Called automatically by QApplication.aboutToQuit."""
        if self._state == LifecycleState.TERMINATED:
            return

        self._set_state(LifecycleState.TERMINATING)

        # 1. Trigger custom application on_save_state
        state_dict: Dict[str, Any] = {}
        try:
            self.on_save_state(state_dict)
            if state_dict:
                self.settings.set("app_session_state", state_dict, auto_save=True)
        except Exception as e:
            print(f"[VitreApp] Error in on_save_state: {e}", file=sys.stderr)

        # 2. Save window geometry
        if self._main_window:
            WindowStateManager.save_window(self._main_window, self.settings)

        # 3. Clean up single instance guard
        if self._single_instance_guard:
            self._single_instance_guard.close()

        # 4. Trigger on_terminate hook
        try:
            self.on_terminate()
        except Exception as e:
            print(f"[VitreApp] Error in on_terminate: {e}", file=sys.stderr)

        self._set_state(LifecycleState.TERMINATED)

    # =========================================================================
    # Main Execution Runner
    # =========================================================================
    def run(self, argv: Optional[List[str]] = None) -> int:
        """
        Executes the application lifecycle:
        1. Parse arguments
        2. Enforce single-instance (if enabled)
        3. on_init()
        4. Setup system services (Theme, i18n)
        5. Restore state & create main window
        6. on_start()
        7. qapp.exec()
        """
        args = self.parse_arguments(argv)
        if getattr(args, "as_admin", False) or os.environ.get("VITRE_ADMIN") == "1" or os.environ.get("ARTAN_ADMIN") == "1":
            os.environ["VITRE_ADMIN"] = "1"
            os.environ["ARTAN_ADMIN"] = "1"

        # Check Single Instance
        if self.single_instance_enabled:
            self._single_instance_guard = SingleInstanceGuard(self.app_id, self)
            self._single_instance_guard.message_received.connect(self._handle_incoming_instance)
            is_primary = self._single_instance_guard.check_and_bind(argv or sys.argv, os.getcwd())
            if not is_primary:
                # Successfully handed off arguments to existing instance
                return 0

        # Run on_init hook
        try:
            self.on_init()
        except Exception as e:
            print(f"[VitreApp] Critical error in on_init: {e}", file=sys.stderr)
            traceback.print_exc()

        # Connect system theming & i18n
        self._setup_system_integrations()

        self._set_state(LifecycleState.READY)

        # Create or verify Main Window
        if not self._main_window:
            self._main_window = self.create_main_window()
            if self._main_window:
                self.window_created.emit(self._main_window)
                self.on_window_created(self._main_window)

        if self._main_window:
            # Restore window state & session
            WindowStateManager.restore_window(self._main_window, self.settings)

            saved_session = self.settings.get("app_session_state")
            if saved_session and isinstance(saved_session, dict):
                try:
                    self.on_restore_state(saved_session)
                except Exception as e:
                    print(f"[VitreApp] Error restoring state: {e}", file=sys.stderr)

            # Process initial file arguments
            if args and args.files:
                for file_arg in args.files:
                    resolved = Path(str(file_arg).strip("'\"")).resolve()
                    if resolved.exists():
                        try:
                            self.on_open_file(str(resolved))
                        except Exception as e:
                            print(f"[VitreApp] Error in on_open_file: {e}", file=sys.stderr)

            self._main_window.show()

        self._set_state(LifecycleState.RUNNING)

        # Run on_start hook
        try:
            self.on_start()
        except Exception as e:
            print(f"[VitreApp] Error in on_start: {e}", file=sys.stderr)

        # Enter Qt Event Loop
        exit_code = self.qapp.exec()
        return exit_code


# Shorthand alias
VitreApp = VitreApplication
