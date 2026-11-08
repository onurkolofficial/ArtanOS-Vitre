# -*- coding: utf-8 -*-
"""
Vitre Store (vitre-store) - Package Exports
Adheres to Vitre UI & Artan OS Application Architecture.
"""

from src.vitre_store.core.models import (
    StoreCategory,
    AppItem,
    StoreCatalog,
)
from src.vitre_store.core.backend import PackageManagerService, PackageOperationWorker
from src.vitre_store.controllers.store_controller import StoreController
from src.vitre_store.layouts import (
    StoreSidebar,
    StoreToolbar,
    AppGridCard,
    AppListRow,
    HeroBannerCard,
    FixedSearchHeader,
)
from src.vitre_store.views import (
    DiscoverView,
    CategoryView,
    InstalledView,
    UpdatesView,
    AppDetailView,
    VitreStoreWindow,
    StoreContentWidget,
    create_store_widget,
)

__version__ = "1.0.0.202611"
__app_id__ = "vitre-store"

__all__ = [
    "StoreCategory",
    "AppItem",
    "StoreCatalog",
    "PackageManagerService",
    "PackageOperationWorker",
    "StoreController",
    "StoreSidebar",
    "StoreToolbar",
    "AppGridCard",
    "AppListRow",
    "HeroBannerCard",
    "FixedSearchHeader",
    "DiscoverView",
    "CategoryView",
    "InstalledView",
    "UpdatesView",
    "AppDetailView",
    "VitreStoreWindow",
    "StoreContentWidget",
    "create_store_widget",
]
