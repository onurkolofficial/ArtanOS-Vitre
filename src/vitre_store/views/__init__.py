# -*- coding: utf-8 -*-
"""
Vitre Store - Views Package
"""

from src.vitre_store.views.discover_view import DiscoverView
from src.vitre_store.views.category_view import CategoryView
from src.vitre_store.views.installed_view import InstalledView
from src.vitre_store.views.updates_view import UpdatesView
from src.vitre_store.views.detail_view import AppDetailView
from src.vitre_store.views.main_window import (
    VitreStoreWindow,
    StoreContentWidget,
    create_store_widget,
)

__all__ = [
    "DiscoverView",
    "CategoryView",
    "InstalledView",
    "UpdatesView",
    "AppDetailView",
    "VitreStoreWindow",
    "StoreContentWidget",
    "create_store_widget",
]
