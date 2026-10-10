# -*- coding: utf-8 -*-
"""
Vitre Clock - Clock & World Clock View
Contains local analog/digital clock presentation and customizable world clock cards.
"""

from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

from PySide6.QtCore import Qt, QTimer, Signal, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QDialog, QLineEdit, QListWidget, QListWidgetItem
)
from PySide6.QtGui import QCursor, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.dialog import QVitreDialog
from src.vitre_clock.models import WorldCity, POPULAR_CITIES, ClockStorage
from .clock_face import AnalogClockWidget, DigitalClockWidget


class WorldCityCard(QFrame):
    """Card representing a single world city time in the list."""

    removed = Signal(str)  # city_id

    def __init__(self, city: WorldCity, theme=None, parent=None):
        super().__init__(parent)
        self.city = city
        self.theme = theme
        self.setObjectName("worldCityCard")

        self.setStyleSheet("""
            QFrame#worldCityCard {
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 10px;
                padding: 4px;
            }
            QFrame#worldCityCard:hover {
                background: rgba(255, 255, 255, 0.08);
                border-color: rgba(56, 189, 248, 0.35);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        # Left Info: City name & Country & diff
        left_box = QVBoxLayout()
        left_box.setSpacing(2)

        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        lbl_icon = QLabel(city.icon)
        lbl_icon.setStyleSheet("font-size: 14px; background: transparent;")
        name_row.addWidget(lbl_icon)

        self.lbl_name = QLabel(city.name)
        self.lbl_name.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #f1f5f9; background: transparent;")
        name_row.addWidget(self.lbl_name)
        name_row.addStretch(1)
        left_box.addLayout(name_row)

        self.lbl_sub = QLabel(f"{city.country}  ·  {city.get_diff_str()}")
        self.lbl_sub.setStyleSheet("font-size: 11px; color: #94a3b8; background: transparent;")
        left_box.addWidget(self.lbl_sub)
        layout.addLayout(left_box, 1)

        # Right Info: Time and Day/Night
        right_box = QHBoxLayout()
        right_box.setSpacing(8)

        self.lbl_dn = QLabel("☀️")
        self.lbl_dn.setStyleSheet("font-size: 15px; background: transparent;")
        right_box.addWidget(self.lbl_dn)

        self.lbl_time = QLabel("00:00")
        self.lbl_time.setStyleSheet("font-size: 20px; font-weight: 800; color: #38bdf8; font-family: 'Inter', monospace; background: transparent;")
        right_box.addWidget(self.lbl_time)

        # Remove button
        self.btn_del = QPushButton()
        self.btn_del.setFixedSize(22, 22)
        self.btn_del.setIcon(SvgIconHelper.icon("window_close", "#94a3b8", 10))
        self.btn_del.setIconSize(QSize(10, 10))
        self.btn_del.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_del.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 11px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.8);
            }
        """)
        self.btn_del.clicked.connect(lambda: self.removed.emit(self.city.id))
        right_box.addWidget(self.btn_del)

        layout.addLayout(right_box)

        self._refresh()

    def _refresh(self):
        city_time = self.city.get_time()
        self.lbl_time.setText(city_time.strftime("%H:%M"))
        # Day or night emoji
        h = city_time.hour
        is_day = (6 <= h < 19)
        self.lbl_dn.setText("☀️" if is_day else "🌙")
        self.lbl_sub.setText(f"{self.city.country}  ·  {self.city.get_diff_str()}")


class AddCityDialog(QVitreDialog):
    """
    System acrylic frosted-glass dialog to choose and add a world city.
    Features modern drag-enabled titlebar, live Gaussian blur, rounded glass corners,
    search input, and keyboard/mouse interaction.
    """

    def __init__(self, existing_ids: List[str], theme=None, parent=None):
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

        # Search Bar
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText(_("Search city or country..."))
        self.txt_search.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 9px;
                padding: 7px 12px;
                color: #f8fafc;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #38bdf8;
                background: rgba(255, 255, 255, 0.12);
            }
        """)
        self.txt_search.textChanged.connect(self._filter_cities)
        self.content_layout.addWidget(self.txt_search)

        # Cities List
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 10px;
                color: #f1f5f9;
                font-size: 13px;
                padding: 4px;
            }
            QListWidget::item {
                padding: 8px 12px;
                border-radius: 8px;
                margin-bottom: 3px;
            }
            QListWidget::item:hover {
                background: rgba(56, 189, 248, 0.15);
            }
            QListWidget::item:selected {
                background: #0284c7;
                color: #ffffff;
                font-weight: 700;
            }
        """)
        self.list_widget.itemDoubleClicked.connect(self._on_item_accepted)
        self.content_layout.addWidget(self.list_widget, 1)

        # Action Buttons: Cancel, Add
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch(1)

        btn_cancel = QPushButton(_("Cancel"))
        btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        btn_cancel.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 7px;
                padding: 6px 16px;
                color: #94a3b8;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.15);
                color: #ffffff;
            }
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_add = QPushButton(_("Add"))
        btn_add.setCursor(QCursor(Qt.PointingHandCursor))
        btn_add.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                border: none;
                border-radius: 7px;
                padding: 6px 18px;
                color: #ffffff;
                font-weight: 700;
                font-size: 12px;
            }
            QPushButton:hover {
                background: #0369a1;
            }
        """)
        btn_add.clicked.connect(self._on_item_accepted)
        btn_row.addWidget(btn_add)

        self.content_layout.addLayout(btn_row)

        self._populate_list("")

    def _populate_list(self, query: str):
        self.list_widget.clear()
        q = query.lower().strip()
        for city in POPULAR_CITIES:
            if city.id in self.existing_ids:
                continue
            if q and q not in city.name.lower() and q not in city.country.lower():
                continue
            sign = "+" if city.offset_hours >= 0 else ""
            item = QListWidgetItem(f"{city.icon}  {city.name}, {city.country}  (UTC{sign}{int(city.offset_hours)})")
            item.setData(Qt.UserRole, city)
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


class ClockViewWidget(QWidget):
    """Main Clock & World Clock tab view."""

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("clockViewWidget")

        self.storage_data = ClockStorage.load()
        self.world_cities: List[WorldCity] = []
        self._load_cities()

        self._init_ui()

        # Update timer for world clock cards every 10 seconds
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_world_cards)
        self._timer.start(10000)

    def _load_cities(self):
        city_ids = self.storage_data.get("world_cities", ["istanbul", "london", "new_york", "tokyo"])
        all_dict = {c.id: c for c in POPULAR_CITIES}
        self.world_cities = [all_dict[cid] for cid in city_ids if cid in all_dict]

    def _init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 10, 14, 10)
        root_layout.setSpacing(10)

        # Mode Selector: [Her İkisi | Analog | Dijital]
        mode_row = QHBoxLayout()
        mode_row.setContentsMargins(0, 0, 0, 0)
        mode_row.addStretch(1)

        self.mode_container = QFrame()
        self.mode_container.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 8px;
                padding: 2px;
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 3px 10px;
                color: #94a3b8;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                color: #f1f5f9;
            }
            QPushButton:checked {
                background: rgba(56, 189, 248, 0.25);
                color: #38bdf8;
                font-weight: 700;
            }
        """)
        mode_layout = QHBoxLayout(self.mode_container)
        mode_layout.setContentsMargins(2, 2, 2, 2)
        mode_layout.setSpacing(2)

        self.btn_both = QPushButton(_("Both"))
        self.btn_both.setCheckable(True)
        self.btn_both.clicked.connect(lambda: self._set_display_mode("both"))
        mode_layout.addWidget(self.btn_both)

        self.btn_analog = QPushButton(_("Analog"))
        self.btn_analog.setCheckable(True)
        self.btn_analog.clicked.connect(lambda: self._set_display_mode("analog"))
        mode_layout.addWidget(self.btn_analog)

        self.btn_digital = QPushButton(_("Digital"))
        self.btn_digital.setCheckable(True)
        self.btn_digital.clicked.connect(lambda: self._set_display_mode("digital"))
        mode_layout.addWidget(self.btn_digital)

        mode_row.addWidget(self.mode_container)
        mode_row.addStretch(1)
        root_layout.addLayout(mode_row)

        # Primary Clock Container (Center)
        self.primary_container = QWidget()
        primary_layout = QVBoxLayout(self.primary_container)
        primary_layout.setContentsMargins(0, 0, 0, 0)
        primary_layout.setSpacing(6)
        primary_layout.setAlignment(Qt.AlignCenter)

        self.analog_clock = AnalogClockWidget(theme=self.theme, parent=self)
        self.analog_clock.setFixedSize(180, 180)
        primary_layout.addWidget(self.analog_clock, 0, Qt.AlignCenter)

        self.digital_clock = DigitalClockWidget(theme=self.theme, parent=self)
        primary_layout.addWidget(self.digital_clock, 0, Qt.AlignCenter)

        root_layout.addWidget(self.primary_container, 0, Qt.AlignCenter)

        cur_mode = self.storage_data.get("clock_display_mode", "both")
        self._set_display_mode(cur_mode)

        # Divider line
        div = QFrame()
        div.setFrameShape(QFrame.HLine)
        div.setStyleSheet("background: rgba(255, 255, 255, 0.08); max-height: 1px;")
        root_layout.addWidget(div)

        # World Clocks Section
        world_hdr = QHBoxLayout()
        world_hdr.setContentsMargins(2, 0, 2, 0)

        lbl_world = QLabel(_("World Clock"))
        lbl_world.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #f8fafc;")
        world_hdr.addWidget(lbl_world)
        world_hdr.addStretch(1)

        self.btn_add_city = QPushButton("+ " + _("Add City"))
        self.btn_add_city.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_add_city.setStyleSheet("""
            QPushButton {
                background: rgba(56, 189, 248, 0.15);
                border: 1px solid rgba(56, 189, 248, 0.35);
                border-radius: 6px;
                padding: 3px 10px;
                color: #38bdf8;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.30);
            }
        """)
        self.btn_add_city.clicked.connect(self._on_add_city)
        world_hdr.addWidget(self.btn_add_city)
        root_layout.addLayout(world_hdr)

        # World Cities Scroll Area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 6px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.18);
                border-radius: 3px;
            }
        """)
        self.scroll_content = QWidget()
        self.cards_layout = QVBoxLayout(self.scroll_content)
        self.cards_layout.setContentsMargins(0, 2, 0, 2)
        self.cards_layout.setSpacing(6)
        self.scroll.setWidget(self.scroll_content)
        root_layout.addWidget(self.scroll, 1)

        self._render_world_cards()

    @property
    def display_mode(self) -> str:
        return self.storage_data.get("clock_display_mode", "both")

    def _set_display_mode(self, mode: str):
        self.storage_data["clock_display_mode"] = mode
        ClockStorage.save(self.storage_data)

        self.btn_both.setChecked(mode == "both")
        self.btn_analog.setChecked(mode == "analog")
        self.btn_digital.setChecked(mode == "digital")

        if mode == "both":
            self.analog_clock.show()
            self.digital_clock.show()
        elif mode == "analog":
            self.analog_clock.show()
            self.digital_clock.hide()
        elif mode == "digital":
            self.analog_clock.hide()
            self.digital_clock.show()

    def _render_world_cards(self):
        # Clear existing
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        for city in self.world_cities:
            card = WorldCityCard(city, theme=self.theme, parent=self)
            card.removed.connect(self._on_remove_city)
            self.cards_layout.addWidget(card)

        self.cards_layout.addStretch(1)

    def _refresh_world_cards(self):
        for i in range(self.cards_layout.count()):
            item = self.cards_layout.itemAt(i)
            if item and item.widget() and isinstance(item.widget(), WorldCityCard):
                item.widget()._refresh()

    def _on_add_city(self):
        existing_ids = [c.id for c in self.world_cities]
        dlg = AddCityDialog(existing_ids, theme=self.theme, parent=self)
        if dlg.exec() and dlg.selected_city:
            self.world_cities.append(dlg.selected_city)
            self.storage_data["world_cities"] = [c.id for c in self.world_cities]
            ClockStorage.save(self.storage_data)
            self._render_world_cards()

    def _on_remove_city(self, city_id: str):
        self.world_cities = [c for c in self.world_cities if c.id != city_id]
        self.storage_data["world_cities"] = [c.id for c in self.world_cities]
        ClockStorage.save(self.storage_data)
        self._render_world_cards()

    def retranslate_ui(self):
        self.btn_both.setText(_("Both"))
        self.btn_analog.setText(_("Analog"))
        self.btn_digital.setText(_("Digital"))
        self.btn_add_city.setText("+ " + _("Add City"))
        self.digital_clock.retranslate_ui()
        self._refresh_world_cards()
