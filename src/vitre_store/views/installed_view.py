"""
Vitre Store - Installed Applications View
List of all installed software packages with launch and removal controls.
"""

from typing import List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
    QPushButton
)
from PySide6.QtCore import Qt, Signal

from src.vitre_shell.core.i18n import _
from src.vitre_store.core.models import AppItem, StoreCatalog, StoreCategory
from src.vitre_store.layouts.cards import AppListRow


class InstalledView(QScrollArea):
    """
    Manages currently installed applications on the system.
    """
    app_selected = Signal(object)          # (AppItem)
    open_requested = Signal(object)        # (AppItem)
    uninstall_requested = Signal(object)   # (AppItem)

    def __init__(self, catalog: StoreCatalog, theme=None, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.theme = theme
        self.setObjectName("installedView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QScrollArea#installedView { background: transparent; border: none; }")
        self.viewport().setAutoFillBackground(False)
        self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.viewport().setStyleSheet("background: transparent;")

        self._rows: List[AppListRow] = []

        self._init_ui()

    def _init_ui(self):
        self.container = QWidget(self)
        self.container.setObjectName("installedContainer")
        self.container.setStyleSheet("QWidget#installedContainer { background: transparent; }")

        self.layout = QVBoxLayout(self.container)
        self.layout.setContentsMargins(18, 16, 18, 20)
        self.layout.setSpacing(10)
        self.layout.setAlignment(Qt.AlignTop)

        self.setWidget(self.container)
        self.refresh_list()

    def refresh_list(self):
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._rows.clear()

        installed_apps = self.catalog.get_by_category(StoreCategory.INSTALLED)

        # Header Info
        hdr = QLabel(f"{len(installed_apps)} {_('Applications Installed')}", self.container)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        col = "#0f172a" if mode == "light" else "#ffffff"
        hdr.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {col}; padding-bottom: 6px;")
        self.layout.addWidget(hdr)

        for app in installed_apps:
            row = AppListRow(app, action_label=_("Uninstall"), is_danger=True, theme=self.theme, parent=self.container)
            row.row_clicked.connect(self.app_selected.emit)
            row.action_clicked.connect(self.uninstall_requested.emit)
            self.layout.addWidget(row)
            self._rows.append(row)

        if not installed_apps:
            empty = QLabel(_("No applications currently installed."), self.container)
            empty.setStyleSheet("color: rgba(255, 255, 255, 0.40); font-size: 13.5px; padding: 40px;")
            empty.setAlignment(Qt.AlignCenter)
            self.layout.addWidget(empty)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        for row in self._rows:
            row.update_theme(self.theme)
