# -*- coding: utf-8 -*-
"""
Vitre Store - Central Store Controller
Coordinates catalog queries, package management operations, history navigation,
and asynchronous worker state.
"""

from typing import List, Optional, Tuple, Any
from PySide6.QtCore import QObject, Signal

from src.vitre_store.core.models import StoreCatalog, StoreCategory, AppItem
from src.vitre_store.core.backend import PackageManagerService


class StoreController(QObject):
    """
    Decoupled central controller for the Vitre Software Store.
    """
    category_changed = Signal(object)              # (StoreCategory)
    app_selected = Signal(object)                  # (AppItem)
    search_results_ready = Signal(str, list)       # (query, List[AppItem])
    operation_started = Signal(str, str)           # (app_id, action)
    operation_progress = Signal(str, int, str)      # (app_id, percent, status)
    operation_finished = Signal(str, str, bool, str)# (app_id, action, success, msg)
    catalog_reloaded = Signal()
    history_changed = Signal(bool, bool)           # (can_go_back, can_go_forward)

    def __init__(self, catalog: Optional[StoreCatalog] = None, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.catalog = catalog or StoreCatalog()
        self.backend = PackageManagerService(self.catalog, parent=self)

        self.current_category: StoreCategory = StoreCategory.DISCOVER
        self.selected_app: Optional[AppItem] = None

        # History: list of tuples: (kind: "category"|"app", payload: StoreCategory|AppItem, title: str)
        self._history: List[Tuple[str, Any, str]] = []
        self._history_idx = -1
        self._navigating_history = False

        self._connect_backend()
        self.select_category(StoreCategory.DISCOVER, push_history=True)

    def _connect_backend(self):
        self.backend.operation_started.connect(self.operation_started.emit)
        self.backend.operation_progress.connect(self.operation_progress.emit)
        self.backend.operation_finished.connect(self._on_operation_finished)

    def _on_operation_finished(self, app_id: str, action: str, success: bool, message: str):
        self.operation_finished.emit(app_id, action, success, message)
        self.catalog_reloaded.emit()

    # -------------------------------------------------------------------------
    # Catalog Queries
    # -------------------------------------------------------------------------

    def get_apps_by_category(self, category: StoreCategory) -> List[AppItem]:
        return self.catalog.get_apps_by_category(category)

    def get_installed_apps(self) -> List[AppItem]:
        return self.catalog.get_installed_apps()

    def get_updates_available(self) -> List[AppItem]:
        return self.catalog.get_updates_available()

    def get_featured_apps(self) -> List[AppItem]:
        return self.catalog.get_featured_apps()

    def get_trending_apps(self) -> List[AppItem]:
        return self.catalog.get_trending_apps()

    def get_editors_choice_apps(self) -> List[AppItem]:
        return self.catalog.get_editors_choice_apps()

    def search_apps(self, query: str) -> List[AppItem]:
        results = self.catalog.search(query)
        self.search_results_ready.emit(query, results)
        return results

    def reload_catalog(self):
        self.catalog.reload_catalog()
        self.catalog_reloaded.emit()

    # -------------------------------------------------------------------------
    # Navigation & History
    # -------------------------------------------------------------------------

    def select_category(self, category: StoreCategory, push_history: bool = True):
        self.current_category = category
        self.selected_app = None
        if push_history and not self._navigating_history:
            self._push_history("category", category, category.title)
        self.category_changed.emit(category)

    def select_app(self, app: AppItem, push_history: bool = True):
        self.selected_app = app
        if push_history and not self._navigating_history:
            self._push_history("app", app, app.name)
        self.app_selected.emit(app)

    def _push_history(self, kind: str, payload: Any, title: str):
        # Truncate forward history if any
        if self._history_idx < len(self._history) - 1:
            self._history = self._history[:self._history_idx + 1]

        # Avoid pushing exact same entry back-to-back
        if self._history:
            last_kind, last_payload, _ = self._history[-1]
            if last_kind == kind and last_payload == payload:
                return

        self._history.append((kind, payload, title))
        self._history_idx = len(self._history) - 1
        self._emit_history_state()

    def can_go_back(self) -> bool:
        return self._history_idx > 0

    def can_go_forward(self) -> bool:
        return self._history_idx < len(self._history) - 1

    def go_back(self):
        if not self.can_go_back():
            return
        self._history_idx -= 1
        self._navigate_to_history_index(self._history_idx)

    def go_forward(self):
        if not self.can_go_forward():
            return
        self._history_idx += 1
        self._navigate_to_history_index(self._history_idx)

    def _navigate_to_history_index(self, idx: int):
        kind, payload, _ = self._history[idx]
        self._navigating_history = True
        try:
            if kind == "category":
                self.select_category(payload, push_history=False)
            elif kind == "app":
                self.select_app(payload, push_history=False)
        finally:
            self._navigating_history = False
        self._emit_history_state()

    def _emit_history_state(self):
        self.history_changed.emit(self.can_go_back(), self.can_go_forward())

    # -------------------------------------------------------------------------
    # Operations
    # -------------------------------------------------------------------------

    def install_app(self, app_id: str) -> bool:
        return self.backend.install_app(app_id)

    def uninstall_app(self, app_id: str) -> bool:
        return self.backend.uninstall_app(app_id)

    def update_app(self, app_id: str) -> bool:
        return self.backend.update_app(app_id)

    def update_all_apps(self):
        return self.backend.update_all()

    def check_for_updates(self):
        return self.backend.check_for_updates()

    def is_busy(self, app_id: str) -> bool:
        return self.backend.is_busy(app_id)
