"""
Vitre Store - Updates View
Displays pending software updates with single and batch update actions.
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


class UpdatesView(QScrollArea):
    """
    Manages pending updates for installed applications.
    """
    app_selected = Signal(object)          # (AppItem)
    update_requested = Signal(object)      # (AppItem)
    update_all_requested = Signal()

    def __init__(self, catalog: StoreCatalog, theme=None, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.theme = theme
        self.setObjectName("updatesView")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("QScrollArea#updatesView { background: transparent; border: none; }")
        self.viewport().setAutoFillBackground(False)
        self.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.viewport().setStyleSheet("background: transparent;")

        self._rows: List[AppListRow] = []

        self._init_ui()

    def _init_ui(self):
        self.container = QWidget(self)
        self.container.setObjectName("updatesContainer")
        self.container.setStyleSheet("QWidget#updatesContainer { background: transparent; }")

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

        pending_updates = self.catalog.get_by_category(StoreCategory.UPDATES)

        # Header Row
        hdr_box = QHBoxLayout()
        hdr = QLabel(f"{len(pending_updates)} {_('Updates Available')}", self.container)
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        col = "#0f172a" if mode == "light" else "#ffffff"
        hdr.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {col};")
        hdr_box.addWidget(hdr)
        hdr_box.addStretch(1)

        if pending_updates:
            btn_upd_all = QPushButton(f"⚡ {_('Update All')}", self.container)
            btn_upd_all.setCursor(Qt.PointingHandCursor)
            btn_upd_all.setStyleSheet("""
                QPushButton {
                    background: #0284c7;
                    color: #ffffff;
                    border: none;
                    border-radius: 6px;
                    padding: 5px 14px;
                    font-weight: 700;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background: #38bdf8;
                }
            """)
            btn_upd_all.clicked.connect(self.update_all_requested.emit)
            hdr_box.addWidget(btn_upd_all)

        self.layout.addLayout(hdr_box)

        for app in pending_updates:
            row = AppListRow(app, action_label=_("Update"), is_danger=False, theme=self.theme, parent=self.container)
            row.row_clicked.connect(self.app_selected.emit)
            row.action_clicked.connect(self.update_requested.emit)
            self.layout.addWidget(row)
            self._rows.append(row)

        if not pending_updates:
            empty = QLabel(f"✓ {_('All applications and system packages are up to date.')}", self.container)
            empty.setStyleSheet("color: #10b981; font-size: 14px; font-weight: 600; padding: 40px;")
            empty.setAlignment(Qt.AlignCenter)
            self.layout.addWidget(empty)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        for row in self._rows:
            row.update_theme(self.theme)
