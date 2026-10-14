"""
Workspace Service — bridges the Vitre shell to Arvit's compositor workspaces.

Ownership model:
  * The COMPOSITOR (arvit) is authoritative for the active workspace and for
    the workspace tag of every real top-level window.
  * The shell keeps its own `VitreWindowManager.active_workspace` mirror,
    because in-process embedded windows are child widgets that arvit cannot
    tag or hide — those still need the show/hide model.

This module is the single place that talks to `arvit.sock` about workspaces,
so the shell never has to know the protocol details.
"""

from typing import Optional

DEFAULT_WORKSPACE_COUNT = 4

try:
    from src.vitre_shell.services.external_windows import external_windows_service
except Exception:  # pragma: no cover - import guard for headless/unit contexts
    external_windows_service = None


class WorkspaceService:
    """Thin, failure-tolerant wrapper over the compositor workspace API."""

    def __init__(self):
        self._count: Optional[int] = None
        self._active: Optional[int] = None

    # --- capability ------------------------------------------------

    def available(self) -> bool:
        """True when a workspace-aware compositor socket is reachable."""
        if external_windows_service is None:
            return False
        try:
            return external_windows_service._get_arvit_sock() is not None
        except Exception:
            return False

    def count(self) -> int:
        """Number of workspaces, queried once from the compositor."""
        if self._count is None:
            self._count = self._query_count()
        return self._count

    def _query_count(self) -> int:
        # Only trust the compositor's count when a socket is actually
        # reachable: get_workspace_state() returns a single-workspace
        # fallback dict when it is not, and that must not shrink the UI.
        if not self.available():
            return DEFAULT_WORKSPACE_COUNT
        try:
            state = external_windows_service.get_workspace_state()
            n = int(state.get("count", 0))
            if n > 0:
                return n
        except Exception:
            pass
        return DEFAULT_WORKSPACE_COUNT

    def clamp(self, index: int) -> int:
        """Wraps an index into the valid range (wraps, matching Meta+N)."""
        try:
            index = int(index)
        except (TypeError, ValueError):
            return 0
        n = max(1, self.count())
        return index % n

    def indices(self):
        """All valid workspace indices — replaces hard-coded range(4)."""
        return range(max(1, self.count()))

    # --- active workspace -----------------------------------------

    def active(self) -> Optional[int]:
        """Last known active workspace index, or None when unknown."""
        if self._active is not None:
            return self._active
        if external_windows_service is None:
            return None
        try:
            return int(external_windows_service.get_workspace_state().get("active", 0))
        except Exception:
            return None

    def set_active(self, index: int) -> bool:
        """Asks the compositor to switch workspaces.

        Returns True when the request was accepted. Always updates the local
        mirror so the shell UI stays consistent even if the socket is absent.
        """
        index = self.clamp(index)
        self._active = index
        if external_windows_service is None:
            return False
        try:
            return bool(external_windows_service.set_active_workspace(index))
        except Exception:
            return False

    def step(self, delta: int) -> int:
        """Computes the workspace index `delta` steps away, wrapping."""
        curr = self._active if self._active is not None else 0
        return self.clamp(curr + delta)

    def poll(self) -> Optional[int]:
        """Re-reads the active workspace from the compositor.

        Returns the new index when it changed, else None. Used to follow
        workspace switches that did not originate in the shell (e.g. the
        compositor's own keybindings or a TAG request).
        """
        if external_windows_service is None:
            return None
        try:
            idx = int(external_windows_service.get_workspace_state().get("active", 0))
        except Exception:
            return None
        changed = self._active is not None and idx != self._active
        self._active = idx
        return idx if changed else None

    def sync_to(self, index: int):
        """Mirrors an externally-known index without contacting the compositor."""
        self._active = int(index)

    def invalidate(self):
        """Drops cached values so the next call re-queries the compositor."""
        self._count = None
        self._active = None

    # --- work area (panel / dock struts) -----------------------

    def set_work_area(self, x: int, y: int, width: int, height: int) -> bool:
        """Publishes the usable area (screen minus panels and dock) to arvit.

        Maximized windows must not sit under the shell's panels. Those panels
        are child widgets of the shell's own desktop surface, so they are
        completely invisible to the compositor and it cannot infer them.
        """
        if width <= 0 or height <= 0:
            return False
        if external_windows_service is None:
            return False
        try:
            return external_windows_service._send_arvit(
                f"WORKAREA:{int(x)},{int(y)},{int(width)},{int(height)}\n"
            ) == "OK"
        except Exception:
            return False

    # --- window tagging -------------------------------------------

    def move_window(self, win_id: str, index: int) -> bool:
        """Tags a compositor-managed window onto another workspace."""
        if external_windows_service is None or not win_id:
            return False
        try:
            return bool(
                external_windows_service.move_window_to_workspace(
                    win_id, self.clamp(index)
                )
            )
        except Exception:
            return False

    def window_counts(self):
        """Per-workspace window counts as reported by the compositor."""
        if external_windows_service is None:
            return [0]
        try:
            state = external_windows_service.get_workspace_state()
            counts = state.get("windows", [])
            return [int(c) for c in counts] if counts else [0]
        except Exception:
            return [0]


workspace_service = WorkspaceService()