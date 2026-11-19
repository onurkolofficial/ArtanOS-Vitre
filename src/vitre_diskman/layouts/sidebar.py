# -*- coding: utf-8 -*-
"""
Vitre Disk Manager - Drives Sidebar Layout
Renders physical disks and removable drives using Vitre UI components.
"""

from typing import List, Optional
from PySide6.QtWidgets import QWidget, QScrollArea, QFrame, QSizePolicy
from PySide6.QtCore import Qt, Signal, QSize

from src.vitre_ui import (
    VitreLayout,
    VitreText,
    VitreLabel,
    VitreCard,
    VitreBadge,
    VitreButton,
    VitreProgressBar,
    VitreTheme,
    VitrePalette,
    apply_vitre_scrollbar_style,
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _
from src.vitre_diskman.core.models import DiskDrive


class DiskmanElidedText(VitreText):
    """Text label that elides instead of demanding its full text width as minimum width."""
    def __init__(self, text: str = "", parent: Optional[QWidget] = None, **kwargs):
        super().__init__(text, parent, **kwargs)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def minimumSizeHint(self) -> QSize:
        return QSize(20, self.fontMetrics().height())


class DriveItemCard(VitreCard):
    """Interactive drive card in the sidebar."""
    clicked = Signal(object)

    def __init__(self, drive: DiskDrive, is_selected: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent=parent)
        self.drive = drive
        self._is_selected = is_selected
        self.setObjectName("driveItemCard")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(74)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._init_ui()
        self._apply_style()

    def set_selected(self, selected: bool):
        self._is_selected = selected
        self._apply_style()

    def _init_ui(self):
        layout = VitreLayout.vertical(parent=self, spacing=6, margins=(12, 10, 12, 10))

        # Top row: Icon + Model/Path + Size badge
        top_row = VitreLayout.horizontal(spacing=8)

        icon_name = "usb" if self.drive.is_removable else "harddrive"
        icon_color = "#10b981" if self.drive.is_removable else "#38bdf8"
        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setFixedSize(22, 22)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, icon_color, 20))
        self.icon_lbl.setStyleSheet("background: transparent; border: none;")
        top_row.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_box = VitreLayout.vertical(spacing=2)
        self.model_lbl = DiskmanElidedText(self.drive.model, parent=self)
        self.model_lbl.setStyleSheet("font-weight: 600; font-size: 13px; background: transparent; border: none;")
        info_box.addWidget(self.model_lbl)

        self.path_lbl = DiskmanElidedText(f"{self.drive.path} • {self.drive.drive_type}", parent=self)
        self.path_lbl.setStyleSheet("font-size: 11px; opacity: 0.7; background: transparent; border: none;")
        info_box.addWidget(self.path_lbl)
        top_row.addLayout(info_box, 1)

        self.size_badge = VitreBadge(text=self.drive.display_size, variant="neutral", parent=self)
        self.size_badge.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        top_row.addWidget(self.size_badge, 0, Qt.AlignVCenter)

        layout.addLayout(top_row)

        # Bottom row: Usage progress bar
        self.prog = VitreProgressBar(parent=self)
        self.prog.setFixedHeight(4)
        self.prog.set_range(0, 100)
        self.prog.set_value(int(self.drive.usage_percent))
        self.prog.set_variant("danger" if self.drive.usage_percent >= 90 else "accent")
        layout.addWidget(self.prog)

    def _apply_style(self):
        bg = "rgba(56, 189, 248, 0.16)" if self._is_selected else "transparent"
        border = "1px solid rgba(56, 189, 248, 0.35)" if self._is_selected else "1px solid transparent"
        hover_bg = "rgba(255, 255, 255, 0.06)" if not self._is_selected else bg
        self.setStyleSheet(f"""
            QFrame#driveItemCard {{
                background: {bg};
                border: {border};
                border-radius: 10px;
            }}
            QFrame#driveItemCard:hover {{
                background: {hover_bg};
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.drive)
        super().mousePressEvent(event)


class DiskmanSidebar(QFrame):
    """
    Sidebar presenting categorized physical drives and USB media.
    """
    drive_selected = Signal(object)
    refresh_requested = Signal()
    flash_iso_requested = Signal()

    def __init__(self, theme=None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("diskmanSidebar")
        self.setFixedWidth(280)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._drives: List[DiskDrive] = []
        self._selected_drive: Optional[DiskDrive] = None
        self._item_cards: List[DriveItemCard] = []

        self._init_ui()
        self.apply_palette(VitreTheme.current())
        try:
            VitreTheme.subscribe(self.apply_palette)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
        super().closeEvent(event)

    def apply_palette(self, palette: Optional[VitrePalette] = None):
        if palette is None:
            palette = VitreTheme.current()
        is_light = (getattr(palette, "mode", "dark") == "light") or (hasattr(palette, "is_light") and palette.is_light)
        bg_sb = "rgba(248, 250, 252, 0.60)" if is_light else "rgba(15, 23, 42, 0.45)"
        border_sb = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hdr_col = getattr(palette, "text_muted", "#64748b")

        self.setStyleSheet(f"""
            QFrame#diskmanSidebar {{
                background: {bg_sb};
                border-right: 1px solid {border_sb};
            }}
            QLabel#diskmanHeader {{
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 0.5px;
                color: {hdr_col};
                padding-left: 4px;
                background: transparent;
                border: none;
            }}
        """)

    def _init_ui(self):
        root = VitreLayout.vertical(parent=self, spacing=8, margins=(12, 14, 12, 14))

        # Title row with Refresh action button
        hdr_row = VitreLayout.horizontal(spacing=4)
        self.lbl_header = VitreText(_("STORAGE DEVICES").upper(), parent=self)
        self.lbl_header.setObjectName("diskmanHeader")
        self.lbl_header.setStyleSheet("font-size: 11px; font-weight: 800; letter-spacing: 0.5px; opacity: 0.65; padding-left: 4px; background: transparent; border: none;")
        hdr_row.addWidget(self.lbl_header, 1, Qt.AlignVCenter)

        self.btn_refresh = VitreButton(icon_name="refresh", variant="ghost", parent=self)
        self.btn_refresh.setFixedSize(26, 26)
        self.btn_refresh.setToolTip(_("Rescan drives"))
        self.btn_refresh.clicked.connect(self.refresh_requested.emit)
        hdr_row.addWidget(self.btn_refresh, 0, Qt.AlignVCenter)
        root.addLayout(hdr_row)

        # Scroll Area for Drives
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        apply_vitre_scrollbar_style(self.scroll)

        self.inner = QWidget(self.scroll)
        self.inner.setAttribute(Qt.WA_TranslucentBackground, True)
        self.inner.setStyleSheet("background: transparent; border: none;")
        self.inner_lay = VitreLayout.vertical(parent=self.inner, spacing=6, margins=(0, 0, 4, 0))

        self.scroll.setWidget(self.inner)
        root.addWidget(self.scroll, 1)

    def retranslate_ui(self):
        self.lbl_header.setText(_("STORAGE DEVICES").upper())
        self.btn_refresh.setToolTip(_("Rescan drives"))

    def set_drives(self, drives: List[DiskDrive], select_drive_name: Optional[str] = None, selected_drive: Optional[DiskDrive] = None):
        self._drives = drives

        # Clear old items
        for card in self._item_cards:
            card.setParent(None)
        self._item_cards.clear()

        # Target selection name
        target_name = None
        if selected_drive:
            target_name = selected_drive.name
        elif select_drive_name:
            target_name = select_drive_name
        elif self._selected_drive:
            target_name = self._selected_drive.name
        elif drives:
            target_name = drives[0].name

        # Re-populate
        for d in drives:
            is_sel = (target_name is not None and d.name == target_name)
            card = DriveItemCard(d, is_selected=is_sel, parent=self.inner)
            card.clicked.connect(self._on_card_clicked)
            self.inner_lay.addWidget(card)
            self._item_cards.append(card)
            if is_sel:
                self._selected_drive = d

        self.inner_lay.addStretch(1)

    def select_drive(self, drive: Optional[DiskDrive]):
        self._selected_drive = drive
        for card in self._item_cards:
            is_sel = bool(drive and card.drive.name == drive.name)
            card.set_selected(is_sel)

    def _on_card_clicked(self, drive: DiskDrive):
        self.select_drive(drive)
        self.drive_selected.emit(drive)
