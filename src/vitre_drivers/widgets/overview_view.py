# -*- coding: utf-8 -*-
"""
Vitre Drivers - Overview View
Summary cards: total devices, updates, active, missing + vendor breakdown.
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea, QGridLayout, QPushButton
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


class _StatCard(QFrame):
    def __init__(self, icon_name: str, value: str, title: str, subtitle: str, accent: str, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("statCard")
        self.setFixedHeight(92)
        self.setStyleSheet("QFrame#statCard { border-radius: 12px; }")
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 12, 14, 12)
        h.setSpacing(12)
        self.ic = QLabel(self)
        self.ic.setFixedSize(36, 36)
        self.icon_name = icon_name
        self.accent = accent
        self._refresh_icon()
        h.addWidget(self.ic)

        v = QVBoxLayout()
        v.setSpacing(2)
        self.lbl_val = QLabel(value, self)
        self.lbl_val.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {theme.text if theme else '#fff'};")
        v.addWidget(self.lbl_val)
        self.lbl_title = QLabel(title, self)
        self.lbl_title.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {theme.text if theme else '#fff'};")
        v.addWidget(self.lbl_title)
        self.lbl_sub = QLabel(subtitle, self)
        self.lbl_sub.setStyleSheet(f"font-size: 11px; color: {theme.text_secondary if theme else '#aaa'};")
        v.addWidget(self.lbl_sub)
        h.addLayout(v, 1)
        self.update_theme(theme)

    def _refresh_icon(self):
        try:
            self.ic.setPixmap(SvgIconHelper.pixmap(self.icon_name, self.accent, 20))
        except Exception:
            pass

    def set_value(self, v: str):
        self.lbl_val.setText(str(v))

    def update_theme(self, theme):
        self.theme = theme
        mode = getattr(theme, "mode", "dark") if theme else "dark"
        is_light = (mode == "light")
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.10)"
        self.setStyleSheet(f"QFrame#statCard {{ background: {bg}; border: 1px solid {border}; border-radius: 12px; }}")
        if theme:
            self.lbl_val.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {theme.text};")
            self.lbl_title.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {theme.text};")
            self.lbl_sub.setStyleSheet(f"font-size: 11px; color: {theme.text_secondary};")
            self._refresh_icon()

    def retranslate(self, title, subtitle):
        self.lbl_title.setText(title)
        self.lbl_sub.setText(subtitle)


class OverviewView(QWidget):
    action_requested = Signal(str)  # "scan" / "update_all" / "open_gpu"

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.update_theme(theme)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Header
        title = QLabel(_("Sistem Sürücüleri"), self)
        title.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {self.theme.text if self.theme else '#fff'};")
        self.lbl_title = title
        root.addWidget(title)
        sub = QLabel(_("Donanım sürücülerini görüntüleyin, yükleyin ve güncelleyin"), self)
        sub.setStyleSheet(f"font-size: 12px; color: {self.theme.text_secondary if self.theme else '#aaa'};")
        self.lbl_sub = sub
        root.addWidget(sub)

        # Stats grid
        grid_wrap = QFrame(self)
        grid_wrap.setStyleSheet("background: transparent; border: none;")
        grid = QGridLayout(grid_wrap)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        self.card_total = _StatCard("harddrive", "0", _("Toplam Aygıt"), _("Algılanan donanım"), "#38bdf8", self.theme, grid_wrap)
        self.card_active = _StatCard("check_circle", "0", _("Aktif"), _("Sürücü yüklü"), "#10b981", self.theme, grid_wrap)
        self.card_update = _StatCard("download", "0", _("Güncelleme"), _("Yeni sürüm var"), "#f59e0b", self.theme, grid_wrap)
        self.card_missing = _StatCard("shield", "0", _("Eksik"), _("Sürücü bulunamadı"), "#ef4444", self.theme, grid_wrap)
        grid.addWidget(self.card_total, 0, 0)
        grid.addWidget(self.card_active, 0, 1)
        grid.addWidget(self.card_update, 1, 0)
        grid.addWidget(self.card_missing, 1, 1)
        root.addWidget(grid_wrap)

        # Actions row
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.btn_scan = QPushButton(_("Yeniden Tara"), self)
        self.btn_scan.setFixedHeight(34)
        self.btn_scan.setIcon(SvgIconHelper.icon("refresh", "#ffffff", 14))
        self.btn_scan.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
        self.btn_scan.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_scan.clicked.connect(lambda: self.action_requested.emit("scan"))
        actions.addWidget(self.btn_scan)

        self.btn_update_all = QPushButton(_("Tümünü Güncelle"), self)
        self.btn_update_all.setFixedHeight(34)
        self.btn_update_all.setIcon(SvgIconHelper.icon("download", "#0ea5e9", 14))
        self.btn_update_all.setStyleSheet("QPushButton { background: rgba(56,189,248,0.12); color: #0ea5e9; border: 1px solid rgba(56,189,248,0.25); border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: rgba(56,189,248,0.20); }")
        self.btn_update_all.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_update_all.clicked.connect(lambda: self.action_requested.emit("update_all"))
        actions.addWidget(self.btn_update_all)

        self.btn_gpu = QPushButton(_("Grafik Ayarları"), self)
        self.btn_gpu.setFixedHeight(34)
        self.btn_gpu.setIcon(SvgIconHelper.icon("gpu", "#8b5cf6", 14))
        self.btn_gpu.setStyleSheet("QPushButton { background: rgba(139,92,246,0.12); color: #7c3aed; border: 1px solid rgba(139,92,246,0.25); border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: rgba(139,92,246,0.20); }")
        self.btn_gpu.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_gpu.clicked.connect(lambda: self.action_requested.emit("open_gpu"))
        actions.addWidget(self.btn_gpu)
        actions.addStretch(1)
        root.addLayout(actions)

        # Info banner
        self.banner = QFrame(self)
        self.banner.setObjectName("infoBanner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(12, 10, 12, 10)
        bl.setSpacing(10)
        self.banner_ic = QLabel(self.banner)
        self.banner_ic.setFixedSize(20, 20)
        self.banner_ic.setPixmap(SvgIconHelper.pixmap("info", "#38bdf8", 16))
        bl.addWidget(self.banner_ic)
        self.banner_lbl = QLabel(_("Açık kaynak sürücüler önerilir; özel (proprietary) sürücüler ek özellikler sağlayabilir."), self.banner)
        self.banner_lbl.setWordWrap(True)
        self.banner_lbl.setStyleSheet("font-size: 11.5px;")
        bl.addWidget(self.banner_lbl, 1)
        root.addWidget(self.banner)

        root.addStretch(1)

    def set_stats(self, total: int, active: int, updates: int, missing: int):
        self.card_total.set_value(str(total))
        self.card_active.set_value(str(active))
        self.card_update.set_value(str(updates))
        self.card_missing.set_value(str(missing))

    def update_theme(self, theme):
        self.theme = theme
        if not theme:
            return
        self.lbl_title.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {theme.text};")
        self.lbl_sub.setStyleSheet(f"font-size: 12px; color: {theme.text_secondary};")
        for c in (self.card_total, self.card_active, self.card_update, self.card_missing):
            c.update_theme(theme)
        # banner
        mode = getattr(theme, "mode", "dark")
        is_light = (mode == "light")
        bg = "rgba(56,189,248,0.10)" if is_light else "rgba(56,189,248,0.12)"
        border = "rgba(56,189,248,0.22)" if is_light else "rgba(56,189,248,0.25)"
        self.banner.setStyleSheet(f"QFrame#infoBanner {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}")
        self.banner_lbl.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        try:
            self.banner_ic.setPixmap(SvgIconHelper.pixmap("info", "#38bdf8", 16))
        except Exception:
            pass

    def retranslate_ui(self):
        self.lbl_title.setText(_("Sistem Sürücüleri"))
        self.lbl_sub.setText(_("Donanım sürücülerini görüntüleyin, yükleyin ve güncelleyin"))
        self.card_total.retranslate(_("Toplam Aygıt"), _("Algılanan donanım"))
        self.card_active.retranslate(_("Aktif"), _("Sürücü yüklü"))
        self.card_update.retranslate(_("Güncelleme"), _("Yeni sürüm var"))
        self.card_missing.retranslate(_("Eksik"), _("Sürücü bulunamadı"))
        self.btn_scan.setText(_("Yeniden Tara"))
        self.btn_update_all.setText(_("Tümünü Güncelle"))
        self.btn_gpu.setText(_("Grafik Ayarları"))
        self.banner_lbl.setText(_("Açık kaynak sürücüler önerilir; özel (proprietary) sürücüler ek özellikler sağlayabilir."))
