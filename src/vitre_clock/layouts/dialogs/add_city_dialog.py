# -*- coding: utf-8 -*-
"""
Vitre Clock - Add City Dialog (AddCityDialog)
Frosted acrylic dialog for searching and adding world cities to the World Clock.
"""

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QWidget, QListWidget, QListWidgetItem
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreDialog, VitreSearchInput, VitreButton, VitreTheme, VitrePalette,
    VitreLayout
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_clock.data.models.world_city import WorldCity, POPULAR_CITIES


class AddCityDialog(VitreDialog):
    """
    Frosted glass modal dialog to search and select a world city.
    """

    def __init__(self, existing_ids: List[str], theme=None, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Add City"),
            icon_name="clock",
            theme=theme,
            parent=parent,
            modal=True
        )
        self.setFixedSize(360, 480)
        self.selected_city: Optional[WorldCity] = None
        self.existing_ids = existing_ids

        # 1. VitreSearchInput
        self.txt_search = VitreSearchInput(placeholder=_("Search city or country..."), parent=self)
        self.txt_search.textChanged.connect(self._filter_cities)
        self.content_layout.addWidget(self.txt_search)

        # 2. Cities List
        self.list_widget = QListWidget(self)
        self.list_widget.itemDoubleClicked.connect(self._on_item_accepted)
        self.content_layout.addWidget(self.list_widget, 1)

        # 3. Action Buttons: Cancel, Add
        btn_row = VitreLayout.horizontal(spacing=8)
        btn_row.addStretch(1)

        self.btn_cancel = VitreButton(_("Cancel"), parent=self, variant="secondary", size="sm")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_add = VitreButton(_("Add"), parent=self, variant="primary", size="sm")
        self.btn_add.clicked.connect(self._on_item_accepted)
        btn_row.addWidget(self.btn_add)

        self.content_layout.addLayout(btn_row)

        self._apply_list_style()
        self._populate_list("")

    def _apply_list_style(self):
        pal = getattr(self, "_palette", VitreTheme.current())
        self.list_widget.setStyleSheet(f"""
            QListWidget {{
                background: {pal.bg_surface};
                border: 1px solid {pal.border};
                border-radius: 10px;
                color: {pal.text_primary};
                font-size: 13px;
                padding: 4px;
                outline: none;
            }}
            QListWidget::item {{
                padding: 8px 12px;
                border-radius: 8px;
                margin-bottom: 3px;
            }}
            QListWidget::item:hover {{
                background: {pal.bg_surface_hover};
            }}
            QListWidget::item:selected {{
                background: {pal.accent};
                color: #ffffff;
                font-weight: 700;
            }}
        """)

    def _populate_list(self, query: str):
        self.list_widget.clear()
        q = query.lower().strip()
        for city in POPULAR_CITIES:
            if city.id in self.existing_ids:
                continue
            if q and q not in city.name.lower() and q not in city.country.lower():
                continue
            sign = "+" if city.offset_hours >= 0 else ""
            item = QListWidgetItem(f"{city.name}, {city.country}  (UTC{sign}{int(city.offset_hours)})")
            item.setData(Qt.UserRole, city)
            pm = SvgIconHelper.pixmap(city.icon, None, 18)
            if pm and not pm.isNull():
                item.setIcon(QIcon(pm))
            self.list_widget.addItem(item)

        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _filter_cities(self, text: str):
        self._populate_list(text)

    def _on_item_accepted(self, *args):
        cur_item = self.list_widget.currentItem()
        if cur_item:
            self.selected_city = cur_item.data(Qt.UserRole)
            self.accept()


__all__ = ["AddCityDialog"]
