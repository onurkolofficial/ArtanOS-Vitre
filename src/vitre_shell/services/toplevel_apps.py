"""
Toplevel Applications — native Vitre apps that run as their own process.

During the embedded → top-level migration the shell hosts some apps as child
widgets (VitreWindowContainer) and runs others as real Wayland toplevels. Only
the compositor can stack the latter independently, so this module owns their
whole lifecycle:

  launch / focus / close  — spawn the app, then drive it through the arvit
                            control socket (FOCUS / CLOSE)
  running detection       — scan /proc for the app's main.py, because
                            AppsManager.get_app_pids() matches on the binary
                            name and these run as `python3 .../main.py`

Apps NOT listed here keep using the embedded window manager.
"""

import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger("Artan Linux.ToplevelApps")

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent

# app_id -> module directory under src/ and a window matcher substring.
# The matcher is deliberately loose: Qt's Wayland QPA derives the xdg app_id
# from desktopFileName/applicationName, and not every app sets a stable one,
# so we also accept a title match.
TOPLEVEL_APPS: Dict[str, Dict[str, str]] = {
    "vitre-calculator": {"module": "vitre_calculator", "match": "calculator"},
    "vitre-terminal": {"module": "vitre_terminal", "match": "terminal"},
    "vitre-files": {"module": "vitre_files", "match": "files"},
    "vitre-archive": {"module": "vitre_archive", "match": "archive"},
    "vitre-camera": {"module": "vitre_camera", "match": "camera"},
    "vitre-clock": {"module": "vitre_clock", "match": "clock"},
    "vitre-debinstaller": {"module": "vitre_debinstaller", "match": "debinstaller"},
    "vitre-diskman": {"module": "vitre_diskman", "match": "diskman"},
    "vitre-drivers": {"module": "vitre_drivers", "match": "drivers"},
    "vitre-mail": {"module": "vitre_mail", "match": "mail"},
    "vitre-notepad": {"module": "vitre_notepad", "match": "notepad"},
    "vitre-photos": {"module": "vitre_photos", "match": "photos"},
    "vitre-quickstart": {"module": "vitre_quickstart", "match": "quickstart"},
    "vitre-screcorder": {"module": "vitre_screcorder", "match": "recorder"},
    # The recorder is registered under two ids; both launch the same binary.
    "vitre-scsaver": {"module": "vitre_screcorder", "match": "recorder"},
    "vitre-settings": {"module": "vitre_settings", "match": "settings"},
    "vitre-store": {"module": "vitre_store", "match": "store"},
    "vitre-sysman": {"module": "vitre_sysman", "match": "sysman"},
    "vitre-videos": {"module": "vitre_videos", "match": "videos"},
}


def _normalize(app_id: str) -> str:
    """Reduces an app id or exec string to its bare command token."""
    if not app_id:
        return ""
    tokens = str(app_id).strip().lower().split()
    return tokens[0] if tokens else ""


def is_toplevel_app(app_id: str) -> bool:
    """True when the app id runs as a separate top-level window process."""
    key = _normalize(app_id)
    if key in TOPLEVEL_APPS:
        return True
    # Accept an exec string like "vitre-terminal --working-directory /tmp".
    for known in TOPLEVEL_APPS:
        if key.startswith(known):
            return True
    return False


def entry_point(app_id: str) -> Optional[Path]:
    """Absolute path to the app's main.py, or None when unavailable."""
    key = _normalize(app_id)
    entry = TOPLEVEL_APPS.get(key)
    if entry is None:
        for known, spec in TOPLEVEL_APPS.items():
            if key.startswith(known):
                entry = spec
                break
    if entry is None:
        return None
    path = PROJECT_ROOT / "src" / entry["module"] / "main.py"
    return path if path.is_file() else None


# ---------------------------------------------------------------- running --

def running_pids(app_id: str) -> List[int]:
    """PIDs of the app's processes, matched on the module path in /proc.

    Matching on `vitre_calculator` (underscores, the src/ directory name) keeps
    this distinct from the `vitre-calculator` desktop entry, and avoids the
    false positives you get from matching bare "python3".
    """
    key = _normalize(app_id)
    entry = TOPLEVEL_APPS.get(key)
    if entry is None:
        return []
    needle = f"src/{entry['module']}/"
    alt = f"\\src\\{entry['module']}\\"

    pids: List[int] = []
    if sys.platform == "win32":
        return pids

    proc_dir = Path("/proc")
    if not proc_dir.exists():
        return pids
    my_pid = os.getpid()
    try:
        my_ppid = os.getppid()
    except Exception:
        my_ppid = 0

    try:
        entries = list(proc_dir.iterdir())
    except Exception:
        return pids

    for p in entries:
        if not p.name.isdigit():
            continue
        try:
            pid = int(p.name)
        except ValueError:
            continue
        if pid == my_pid or pid == my_ppid:
            continue
        try:
            raw = (p / "cmdline").read_bytes()
        except Exception:
            continue
        cmd = raw.replace(b"\x00", b" ").decode("utf-8", errors="ignore")
        if needle in cmd or alt in cmd:
            pids.append(pid)
    return pids


def is_running(app_id: str) -> bool:
    return bool(running_pids(app_id))


# ---------------------------------------------------------------- windows --

def _matches(window, app_id: str) -> bool:
    entry = TOPLEVEL_APPS.get(_normalize(app_id))
    if entry is None:
        for spec in TOPLEVEL_APPS.values():
            if _normalize(app_id).startswith(spec["module"].replace("_", "-")):
                entry = spec
                break
    if entry is None:
        return False
    needle = entry["match"]
    app_id_attr = (getattr(window, "app_id", "") or "").lower()
    title = (getattr(window, "title", "") or "").lower()
    win_title = ""
    try:
        win_title = (window.windowTitle() or "").lower()
    except Exception:
        pass
    return needle in app_id_attr or needle in title or needle in win_title


def windows(app_id: str, candidates=None):
    """Top-level windows currently owned by the app (enumerated via arvit).

    `candidates` lets a caller that already queried the compositor hand its
    list in, so one shell tick costs a single socket round-trip instead of one
    per app.
    """
    try:
        if candidates is None:
            from src.vitre_shell.services.external_windows import external_windows_service
            candidates = external_windows_service.get_windows()
    except Exception:
        return []
    return [w for w in candidates if _matches(w, app_id)]


def window_count(app_id: str, candidates=None) -> int:
    """Number of visible top-level windows, for the dock running indicator."""
    return len(windows(app_id, candidates=candidates))


def window_counts(candidates=None) -> Dict[str, int]:
    """Window count per known top-level app, for the dock in one pass."""
    found: Dict[str, int] = {}
    if candidates is None:
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            candidates = external_windows_service.snapshot()
        except Exception:
            return found
    for w in candidates:
        for known, spec in TOPLEVEL_APPS.items():
            if _matches(w, known):
                found[known] = found.get(known, 0) + 1
    return found


def focused_window(candidates=None):
    """The focused top-level window, or None when the shell has focus."""
    try:
        if candidates is None:
            from src.vitre_shell.services.external_windows import external_windows_service
            candidates = external_windows_service.get_windows()
    except Exception:
        return None
    for w in candidates:
        if getattr(w, "focused", False):
            for known, spec in TOPLEVEL_APPS.items():
                if _matches(w, known):
                    return w
    return None


def active_app_id(candidates=None) -> str:
    """App id of the focused top-level window, or "" when none has focus."""
    w = focused_window(candidates)
    if w is None:
        return ""
    aid = (getattr(w, "app_id", "") or "").lower()
    for known in TOPLEVEL_APPS:
        if known in aid:
            return known
    return ""


# ---------------------------------------------------------------- actions --

TOKEN_ENV_VAR = "VITRE_WINDOW_TOKEN"


def _new_token() -> str:
    """Short unique token identifying one launched app process."""
    import uuid
    return uuid.uuid4().hex[:16]


def _bind_token(token: str, win_id: str) -> bool:
    """Tells arvit which window belongs to this launch token."""
    if not token or not win_id:
        return False
    try:
        from src.vitre_shell.services.external_windows import external_windows_service
        return external_windows_service._send_arvit(f"BIND:{token}:{win_id}\n") == "OK"
    except Exception:
        return False


def launch(app_id: str, args: Optional[List[str]] = None, as_admin: bool = False) -> bool:
    """Spawns the app as its own process, inheriting the compositor env.

    Each launch gets a unique token so the new window can be told apart from
    an already-running instance. The app quotes it when the user drags its
    title bar, because Wayland clients cannot move themselves.
    """
    key = _normalize(app_id)
    if not as_admin and (key in ("vitre-settings", "vitre-store", "vitre-sysman", "settings", "store", "sysman") or any(key.startswith(s) for s in ("vitre-settings", "vitre-store", "vitre-sysman"))):
        if focus(key):
            logger.info("toplevel: focused existing single-instance app %s", app_id)
            return True

    script = entry_point(app_id)
    if not script:
        logger.warning("toplevel: no entry point for %s", app_id)
        return False

    try:
        from src.vitre_shell.services.cursor_service import cursor_service
        cursor_service.start_app_launch_animation(duration_ms=6000, app_name=app_id)
    except Exception:
        pass

    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    root = str(PROJECT_ROOT)
    if root not in existing.split(os.pathsep):
        env["PYTHONPATH"] = f"{root}{os.pathsep}{existing}" if existing else root

    if as_admin:
        env["VITRE_ADMIN"] = "1"
        env["ARTAN_ADMIN"] = "1"

    token = _new_token()
    env[TOKEN_ENV_VAR] = token

    if args is None:
        import shlex
        try:
            tokens = shlex.split(str(app_id), posix=(sys.platform != "win32"))
        except Exception:
            tokens = str(app_id).split()
        if len(tokens) > 1:
            args = [t.strip("'\"") for t in tokens[1:] if not t.startswith("%")]

    cmd_args = [str(a).strip("'\"") for a in (args or [])]
    if as_admin and "--as-admin" not in cmd_args and "--admin" not in cmd_args:
        cmd_args.append("--as-admin")

    cmd = [sys.executable, str(script)] + cmd_args
    try:
        proc = subprocess.Popen(cmd, env=env, start_new_session=True)
        logger.info("toplevel: launched %s (token %s, as_admin=%s)", app_id, token, as_admin)
        _bind_when_mapped(token, app_id, proc)
        return True
    except Exception as exc:
        logger.error("toplevel: failed to launch %s: %s", app_id, exc)
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            cursor_service.stop_app_launch_animation()
        except Exception:
            pass
        return False


def _bind_when_mapped(token: str, app_id: str, proc, timeout: float = 12.0) -> None:
    """Waits for the freshly opened window and binds the token to it.

    Runs on a daemon thread so the shell stays responsive; the window may
    take a moment to appear because the app has to start Python and Qt.
    """
    import threading
    import time

    def worker():
        from src.vitre_shell.core.event_bus import bus
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
        except Exception:
            cursor_service = None

        deadline = time.time() + timeout
        seen = {w.win_id for w in _safe_windows(app_id)}
        while time.time() < deadline:
            if proc.poll() is not None:
                bus.emit("app_launch_failed", app_id)
                if cursor_service:
                    cursor_service.stop_app_launch_animation()
                return
            current = _safe_windows(app_id)
            for w in current:
                if w.win_id not in seen:
                    if _bind_token(token, w.win_id):
                        logger.debug("toplevel: bound %s -> %s",
                                     token, w.win_id)
                    bus.emit("window_opened", {"app_id": app_id, "win_id": w.win_id})
                    bus.emit("toplevel_window_mapped", {"app_id": app_id, "win_id": w.win_id})
                    if cursor_service:
                        cursor_service.stop_app_launch_animation()
                    return
            seen = {w.win_id for w in current}
            time.sleep(0.2)

        bus.emit("app_launch_timeout", app_id)
        if cursor_service:
            cursor_service.stop_app_launch_animation()

    threading.Thread(target=worker, daemon=True).start()


def _safe_windows(app_id: str):
    try:
        return windows(app_id)
    except Exception:
        return []


def focus(app_id: str) -> bool:
    """Focuses the app's front-most window. Returns False when it has none.

    A minimized window is restored first: focusing it directly would leave it
    hidden, since arvit skips non-visible views when resolving focus.
    """
    found = windows(app_id)
    if not found:
        return False

    target = found[0]
    if getattr(target, "minimized", False):
        try:
            target.restore()
        except Exception as exc:
            logger.debug("toplevel: restore failed for %s: %s", app_id, exc)
            return False
        return True

    try:
        target.activate()
        return True
    except Exception as exc:
        logger.debug("toplevel: focus failed for %s: %s", app_id, exc)
        return False


def minimize(app_id: str) -> bool:
    """Minimizes every window the app owns."""
    found = windows(app_id)
    if not found:
        return False
    ok = False
    for w in found:
        try:
            ok = w.minimize() or ok
        except Exception:
            pass
    return ok


def close_all(app_id: str) -> int:
    """Asks the compositor to close every window of the app."""
    found = windows(app_id)
    for w in found:
        try:
            w.close()
        except Exception:
            pass
    return len(found)


def toggle(app_id: str, args: Optional[List[str]] = None, was_active: Optional[bool] = None) -> bool:
    """Dock/launcher behaviour:
    - 2 or more windows: cycle through them in order.
    - 1 window: if active -> minimize; if in background/minimized -> activate.
    - 0 windows: launch new instance.
    """
    found = windows(app_id)
    if found:
        if len(found) >= 2:
            focused_idx = -1
            for i, w in enumerate(found):
                if getattr(w, "focused", False):
                    focused_idx = i
                    break
            if was_active and focused_idx != -1:
                next_target = found[(focused_idx + 1) % len(found)]
            elif focused_idx != -1:
                next_target = found[(focused_idx + 1) % len(found)]
            else:
                next_target = found[0]
            try:
                if getattr(next_target, "minimized", False):
                    next_target.restore()
                next_target.activate()
                return True
            except Exception as exc:
                logger.debug("toplevel: cycle failed for %s: %s", app_id, exc)
                return True
        else:
            target = found[0]
            try:
                if getattr(target, "minimized", False):
                    target.restore()
                    if hasattr(target, "activate"):
                        target.activate()
                    return True
                else:
                    all_ext = [w for w in windows("") if not getattr(w, "minimized", False)]
                    is_only = (len(all_ext) <= 1)
                    if was_active or getattr(target, "focused", False) or is_only or not hasattr(target, "focused"):
                        return target.minimize()
                    else:
                        target.activate()
                        return True
            except Exception as exc:
                logger.debug("toplevel: toggle failed for %s: %s", app_id, exc)
                return True
    return launch(app_id, args)