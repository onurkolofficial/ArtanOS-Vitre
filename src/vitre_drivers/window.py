# -*- coding: utf-8 -*-
"""
Vitre Drivers - Main Window & Embedded Host
Frosted glass window with sidebar, stacked views, live GPU polling,
driver detector + APT operations, and titlebar live pill injection.
"""

import os
import sys
from typing import Dict, List, Optional

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QLabel, QPushButton, QFrame, QApplication, QDialog, QTextEdit, QDialogButtonBox
)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal, QTimer
from PySide6.QtGui import QPainter, QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.menu import QVitreMenu
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur
from src.vitre_shell.services.cursor_service import cursor_service

from .backend.driver_detector import DriverDetector
from .backend.gpu_info import GpuInfoProvider, GpuVendor
from .backend.operations import OperationWorker
from .widgets.sidebar import DriversSidebar
from .widgets.overview_view import OverviewView
from .widgets.driver_list_view import DriverListView
from .widgets.gpu_view import GpuView
from .widgets.gpu_settings_window import GpuSettingsWindow


class DriversContentWidget(QWidget):
    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("driversContent")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.detector = DriverDetector()
        self.gpu_provider = GpuInfoProvider()
        self.entries: List = []
        self._gpu_window: Optional[GpuSettingsWindow] = None
        self._op_worker: Optional[OperationWorker] = None

        self._init_ui()
        self._connect_signals()
        self.update_theme(self.theme)

        # Initial load
        QTimer.singleShot(100, self.refresh_drivers)
        # GPU live poll
        self._gpu_timer = QTimer(self)
        self._gpu_timer.setInterval(1500)
        self._gpu_timer.timeout.connect(self._poll_gpu)
        self._gpu_timer.start()

        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

        # Titlebar injection refs
        self._titlebar = None
        self._tb_gpu_pill = None
        self._tb_menu_btn = None

    def cleanup(self):
        try:
            from src.vitre_locales import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        try:
            self._gpu_timer.stop()
        except Exception:
            pass
        try:
            if self._op_worker and self._op_worker.isRunning():
                self._op_worker.cancel()
                self._op_worker.wait(800)
        except Exception:
            pass
        try:
            if self._gpu_window:
                self._gpu_window.close()
        except Exception:
            pass

    def closeEvent(self, e):
        self.cleanup()
        super().closeEvent(e)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Titlebar injection placeholders (injected into container/standalone titlebar)
        self._tb_gpu_pill = None
        self._tb_menu_btn = None

        body = QWidget(self)
        body.setObjectName("driversBody")
        body.setStyleSheet("QWidget#driversBody { background: transparent; }")
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)

        self.sidebar = DriversSidebar(theme=self.theme, parent=body)
        bl.addWidget(self.sidebar)

        self.stack = QStackedWidget(body)
        self.stack.setObjectName("driversStack")
        self.stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("QStackedWidget#driversStack { background: transparent; }")

        self.view_overview = OverviewView(theme=self.theme, parent=self.stack)
        self.view_graphics = DriverListView(category="graphics", theme=self.theme, parent=self.stack)
        self.view_network = DriverListView(category="network", theme=self.theme, parent=self.stack)
        self.view_audio = DriverListView(category="audio", theme=self.theme, parent=self.stack)
        self.view_other = DriverListView(category="other", theme=self.theme, parent=self.stack)
        self.view_gpu = GpuView(theme=self.theme, parent=self.stack)

        self.stack.addWidget(self.view_overview)  # 0
        self.stack.addWidget(self.view_graphics)  # 1
        self.stack.addWidget(self.view_network)   # 2
        self.stack.addWidget(self.view_audio)     # 3
        self.stack.addWidget(self.view_other)     # 4
        self.stack.addWidget(self.view_gpu)       # 5 (GPU live)

        # For GPU vendor icon tray we also handle via separate stack index mapping
        bl.addWidget(self.stack, 1)
        root.addWidget(body, 1)

    def _connect_signals(self):
        self.sidebar.category_selected.connect(self._on_category)
        self.view_overview.action_requested.connect(self._on_overview_action)
        self.view_gpu.open_settings_requested.connect(self.open_gpu_settings)

        for vw in (self.view_graphics, self.view_network, self.view_audio, self.view_other):
            vw.install_requested.connect(self._on_install)
            vw.remove_requested.connect(self._on_remove)
            vw.update_requested.connect(self._on_update)
            vw.details_requested.connect(self._show_details)

    # ------------------------------------------------------------------ Titlebar injection
    def _inject_into_titlebar(self, titlebar) -> bool:
        try:
            main_layout = getattr(titlebar, "main_layout", None)
            btn_min = getattr(titlebar, "btn_min", None)
            if main_layout is None or btn_min is None:
                return False
            if self._tb_menu_btn is not None and self._titlebar is titlebar:
                try:
                    if self._tb_menu_btn.parent() is titlebar:
                        return True
                except Exception:
                    pass
            self._titlebar = titlebar
            idx = -1
            try:
                idx = main_layout.indexOf(btn_min)
            except Exception:
                idx = -1
            from PySide6.QtWidgets import QSizePolicy as _SP
            self._tb_gpu_pill = QLabel("GPU: —", titlebar)
            self._tb_gpu_pill.setObjectName("driversTitlePill")
            self._tb_gpu_pill.setFixedHeight(22)
            self._tb_gpu_pill.setAlignment(Qt.AlignCenter)
            self._tb_gpu_pill.setSizePolicy(_SP.Maximum, _SP.Fixed)

            btn = QPushButton(titlebar)
            btn.setObjectName("storeToolbarBtn")
            btn.setFixedSize(28, 28)
            btn.setIcon(SvgIconHelper.icon("menu", "#38bdf8", 14))
            btn.setIconSize(QSize(14, 14))
            btn.setToolTip(_("Menü"))
            btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn.clicked.connect(self._show_window_menu)
            try:
                btn.setStyleSheet(btn_min.styleSheet())
            except Exception:
                pass
            self._tb_menu_btn = btn
            widgets = [self._tb_gpu_pill, self._tb_menu_btn]
            if idx >= 0:
                for i, w in enumerate(widgets):
                    try:
                        main_layout.insertWidget(idx + i, w, 0, Qt.AlignVCenter)
                    except Exception:
                        main_layout.insertWidget(idx + i, w)
            else:
                for w in widgets:
                    try:
                        main_layout.addWidget(w, 0, Qt.AlignVCenter)
                    except Exception:
                        main_layout.addWidget(w)
            self._apply_titlebar_theme()
            return True
        except Exception:
            return False

    def attach_to_titlebar(self, titlebar):
        self._inject_into_titlebar(titlebar)

    # ------------------------------------------------------------------ Category
    def _on_category(self, cat: str):
        mapping = {"overview": 0, "graphics": 1, "network": 2, "audio": 3, "other": 4}
        # GPU live view is accessed via overview's "Grafik Ayarları" or via separate signal
        # For sidebar "graphics", show list; overview handles summary.
        # We expose GPU live via a synthetic cat "gpu"
        if cat == "gpu":
            self.stack.setCurrentIndex(5)
            return
        idx = mapping.get(cat, 0)
        self.stack.setCurrentIndex(idx)

    def _on_overview_action(self, act: str):
        if act == "scan":
            self.refresh_drivers()
        elif act == "update_all":
            self._update_all()
        elif act == "open_gpu":
            # Switch to GPU live view
            self.sidebar.select_tab("graphics")
            # Also open GPU live as overlay? For now show gpu view + settings
            self.stack.setCurrentIndex(5)
            # Ensure live poll
            self._poll_gpu()

    # ------------------------------------------------------------------ Drivers
    def refresh_drivers(self):
        entries = self.detector.detect_all(force=True)
        self.entries = entries
        # Push to views
        self.view_graphics.set_entries(entries)
        self.view_network.set_entries(entries)
        self.view_audio.set_entries(entries)
        self.view_other.set_entries(entries)
        # Stats
        total = len(entries)
        active = sum(1 for e in entries if e.status == "active")
        updates = sum(1 for e in entries if e.status == "update_available")
        missing = sum(1 for e in entries if e.status == "missing")
        self.view_overview.set_stats(total, active, updates, missing)
        # Sidebar counts
        counts = {
            "graphics": sum(1 for e in entries if e.category == "graphics"),
            "network": sum(1 for e in entries if e.category == "network"),
            "audio": sum(1 for e in entries if e.category == "audio"),
            "other": sum(1 for e in entries if e.category == "other"),
            "_updates": updates,
        }
        self.sidebar.set_counts(counts)

    def _update_all(self):
        updatable = [e for e in self.entries if e.status == "update_available" and e.package]
        if not updatable:
            self._show_info(_("Güncelleme yok"), _("Tüm sürücüler güncel."))
            return
        # sequential: pick first
        e = updatable[0]
        self._run_operation(e.package, "update", e.id)

    def _on_install(self, pkg: str, eid: str):
        if pkg == "__refresh__":
            self.refresh_drivers()
            return
        if not pkg:
            self._show_info(_("Paket yok"), _("Bu aygıt için paket eşleşmesi bulunamadı."))
            return
        self._run_operation(pkg, "install", eid)

    def _on_remove(self, pkg: str, eid: str):
        if not pkg:
            return
        # Confirm
        from src.vitre_shell.qvitre.alert import QVitreAlert
        alert = QVitreAlert.question(self, _("Sürücüyü kaldır?"), _(f"{pkg} kaldırılacak. Devam edilsin mi?"), theme=self.theme, movable=True)
        # QVitreAlert returns dialog; we hook buttons manually
        # Simpler: use clicked signal? For now directly run
        self._run_operation(pkg, "remove", eid)

    def _on_update(self, pkg: str, eid: str):
        if not pkg:
            return
        self._run_operation(pkg, "update", eid)

    def _run_operation(self, pkg: str, action: str, eid: str):
        if self._op_worker and self._op_worker.isRunning():
            self._show_info(_("İşlem devam ediyor"), _("Önce mevcut işlemin bitmesi bekleniyor."))
            return
        dlg = _OperationDialog(pkg, action, self.theme, self)
        # Wire worker
        worker = OperationWorker(pkg, action, dlg)
        self._op_worker = worker
        worker.progress.connect(dlg.append_log)
        def on_done(res):
            dlg.set_result(res)
            self.refresh_drivers()
        worker.finished_result.connect(on_done)
        worker.start()
        dlg.exec()
        # cleanup worker after dialog
        try:
            if worker.isRunning():
                worker.wait(500)
        except Exception:
            pass
        self._op_worker = None

    def _show_details(self, eid: str):
        entry = next((e for e in self.entries if e.id == eid), None)
        if not entry:
            return
        dlg = _DetailsDialog(entry, self.theme, self)
        dlg.exec()

    def _show_info(self, title: str, msg: str):
        try:
            from src.vitre_shell.qvitre.alert import QVitreAlert
            QVitreAlert.information(self, title, msg, theme=self.theme, movable=True)
        except Exception:
            pass

    # ------------------------------------------------------------------ GPU live
    def _poll_gpu(self):
        try:
            info = self.gpu_provider.get_live_info()
            self.view_gpu.set_live_info(info)
            # Titlebar pill
            if self._tb_gpu_pill is not None:
                try:
                    vendor_short = {"nvidia": "NVIDIA", "intel": "Intel", "amd": "AMD"}.get(info.vendor.value, "GPU")
                    self._tb_gpu_pill.setText(f"{vendor_short} {info.utilization:.0f}% {info.temperature:.0f}°C")
                except Exception:
                    pass
        except Exception:
            pass

    def open_gpu_settings(self):
        info = None
        try:
            info = self.gpu_provider.get_live_info()
        except Exception:
            pass
        vendor = info.vendor if info else GpuVendor.UNKNOWN
        name = info.name if info else ""
        if self._gpu_window is not None:
            try:
                self._gpu_window.close()
            except Exception:
                pass
            self._gpu_window = None
        self._gpu_window = GpuSettingsWindow(vendor=vendor, gpu_name=name, theme=self.theme, parent=self)
        self._gpu_window.show()
        # Also switch stack to GPU live for context
        self.stack.setCurrentIndex(5)

    # ------------------------------------------------------------------ Menu
    def _show_window_menu(self):
        menu = QVitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        menu.add_action(_("Yeniden Tara"), self.refresh_drivers, icon_name="refresh")
        menu.add_action(_("Grafik Ayarlarını Aç"), self.open_gpu_settings, icon_name="gpu")
        menu.addSeparator()
        def show_about():
            from src.vitre_shell.qvitre.alert import QVitreAlert
            a = QVitreAlert.information(self, _("Hakkında"), f"Artan Linux / Vitre {_('Sürücü Yöneticisi')}\n{_('Sistem sürücülerini yükleme, kaldırma ve güncelleme aracı.')}\n{ _('Sürüm:')} 1.0.0", theme=self.theme, movable=True)
            a.setFixedSize(430, 210)
        menu.add_action(_("Hakkında"), show_about, icon_name="info")
        anchor = None
        try:
            sender = self.sender()
            from PySide6.QtWidgets import QPushButton as _PB
            if isinstance(sender, _PB):
                anchor = sender
        except Exception:
            pass
        if anchor is None:
            anchor = getattr(self, "_tb_menu_btn", None)
        if anchor is None:
            menu.exec(QPoint(0, 0))
            return
        try:
            pos = anchor.mapToGlobal(QPoint(0, anchor.height() + 4))
        except Exception:
            return
        menu.exec(pos)

    def _apply_titlebar_theme(self):
        pill = getattr(self, "_tb_gpu_pill", None)
        if pill is None:
            return
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        border_col = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"
        pill_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.08)"
        accent = "#0284c7" if is_light else "#38bdf8"
        qss = f"background: {pill_bg}; color: {accent}; border: 1px solid {border_col}; border-radius: 6px; padding: 1px 6px; font-size: 10px; font-weight: 700;"
        try:
            pill.setStyleSheet(qss)
        except Exception:
            pass

    def update_theme(self, theme):
        self.theme = theme
        self.setStyleSheet("QWidget#driversContent { background: transparent; }")
        self._apply_titlebar_theme()
        for w in (self.sidebar, self.view_overview, self.view_graphics, self.view_network, self.view_audio, self.view_other, self.view_gpu):
            try:
                w.update_theme(theme)
            except Exception:
                pass
        if self._gpu_window:
            try:
                self._gpu_window.update_theme(theme)
            except Exception:
                pass

    def retranslate_ui(self, *args):
        try:
            if getattr(self, "_tb_menu_btn", None) is not None:
                self._tb_menu_btn.setToolTip(_("Menü"))
        except Exception:
            pass
        try:
            title_lbl = getattr(getattr(self, "_titlebar", None), "title_lbl", None)
            if title_lbl is not None:
                title_lbl.setText(_("Sürücü Yöneticisi"))
        except Exception:
            pass
        for w in (self.sidebar, self.view_overview, self.view_graphics, self.view_network, self.view_audio, self.view_other, self.view_gpu):
            try:
                w.retranslate_ui()
            except Exception:
                pass
        # refresh header counts translation
        try:
            if getattr(self, "detector", None) is not None:
                # re-apply counts to refresh footer text
                pass
        except Exception:
            pass


class _OperationDialog(QDialog):
    def __init__(self, package: str, action: str, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setWindowTitle(f"{action} — {package}")
        self.setModal(True)
        self.resize(560, 380)
        self.setStyleSheet("QDialog { background: #0f172a; border-radius: 12px; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(8)
        title = QLabel(f"{action} — {package}", self)
        title.setStyleSheet("font-size: 13px; font-weight: 700; color: #38bdf8;")
        lay.addWidget(title)
        self.log = QTextEdit(self)
        self.log.setReadOnly(True)
        self.log.setStyleSheet("QTextEdit { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: 8px; color: #e2e8f0; font-family: monospace; font-size: 11px; }")
        lay.addWidget(self.log, 1)
        btns = QDialogButtonBox(QDialogButtonBox.Close, self)
        btns.rejected.connect(self.reject)
        btns.accepted.connect(self.accept)
        # Close button text
        try:
            btns.button(QDialogButtonBox.Close).setText(_("Kapat"))
        except Exception:
            pass
        lay.addWidget(btns)
        self._result = None
        # Frameless? Keep native for simplicity

    def append_log(self, text: str):
        self.log.append(text)

    def set_result(self, res):
        self._result = res
        if res.success:
            self.log.append(f"\n[✓] {res.message}")
        else:
            self.log.append(f"\n[✗] {res.message}")


class _DetailsDialog(QDialog):
    def __init__(self, entry, theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle(entry.name)
        self.setModal(True)
        self.resize(520, 380)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(8)
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        ic = QLabel(self)
        ic.setFixedSize(24, 24)
        try:
            ic.setPixmap(SvgIconHelper.pixmap(entry.icon or "driver", "#38bdf8", 20))
        except Exception:
            pass
        hdr.addWidget(ic)
        title = QLabel(entry.name, self)
        title.setStyleSheet("font-size: 14px; font-weight: 700;")
        hdr.addWidget(title, 1)
        lay.addLayout(hdr)
        def row(k, v):
            h = QHBoxLayout()
            h.setSpacing(8)
            lk = QLabel(k, self)
            lk.setFixedWidth(120)
            lk.setStyleSheet("color: #94a3b8; font-size: 11.5px;")
            lv = QLabel(v or "—", self)
            lv.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lv.setWordWrap(True)
            lv.setStyleSheet("font-size: 11.5px;")
            h.addWidget(lk)
            h.addWidget(lv, 1)
            lay.addLayout(h)
        row(_("Aygıt"), entry.name)
        row(_("Satıcı"), entry.vendor)
        row(_("Kategori"), entry.category)
        row("PCI", entry.pci_addr or "—")
        row(_("Cihaz ID"), entry.device_id or "—")
        row(_("Sürücü"), entry.current_driver or "—")
        row(_("Paket"), entry.package or "—")
        row(_("Mevcut Sürüm"), entry.version_current or "—")
        row(_("Uygun Sürüm"), entry.version_available or "—")
        row(_("Durum"), entry.status)
        row(_("Açık Kaynak"), _("Evet") if entry.is_open_source else _("Hayır"))
        row(_("Açıklama"), entry.description or "—")
        btns = QDialogButtonBox(QDialogButtonBox.Close, self)
        try:
            btns.button(QDialogButtonBox.Close).setText(_("Kapat"))
        except Exception:
            pass
        btns.rejected.connect(self.reject)
        btns.accepted.connect(self.accept)
        lay.addStretch(1)
        lay.addWidget(btns)


def create_drivers_widget(theme=None) -> DriversContentWidget:
    return DriversContentWidget(theme=theme)


class _DriversStandaloneTitleBar(QFrame):
    def __init__(self, window: "VitreDriversWindow", parent=None):
        super().__init__(parent)
        self.window = window
        self.setFixedHeight(40)
        self.setObjectName("driversStandaloneTitleBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(12, 0, 8, 0)
        self.main_layout.setSpacing(8)
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(18, 18)
        self._refresh_icon()
        self.main_layout.addWidget(self.icon_lbl)
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
        except Exception:
            pass
        self.title_lbl = QLabel(_("Sürücü Yöneticisi"), self)
        self.title_lbl.setStyleSheet("font-weight: 700; font-size: 13px;")
        self.main_layout.addWidget(self.title_lbl)
        self.main_layout.addStretch(1)
        for name, tip, cb in [
            ("window_minimize", _("Küçült"), self.window.showMinimized),
            ("window_maximize", _("Büyüt"), self.window._toggle_maximize),
            ("window_close", _("Kapat"), self.window.close),
        ]:
            btn = QPushButton(self)
            btn.setFixedSize(28, 28)
            btn.setIcon(SvgIconHelper.icon(name, "#e2e8f0", 12))
            btn.setIconSize(QSize(12, 12))
            btn.setToolTip(tip)
            btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn.clicked.connect(cb)
            self.main_layout.addWidget(btn, 0, Qt.AlignVCenter)
            if name == "window_minimize":
                self.btn_min = btn
            elif name == "window_maximize":
                self.btn_max = btn
            elif name == "window_close":
                self.btn_close = btn
        self._drag_pos = None

    def _refresh_icon(self):
        try:
            # Vendor-specific icon for window title (nvidia/intel/amd)
            icon_name = "driver"
            color = SvgIconHelper.get_theme_color("driver", "#38bdf8")
            try:
                from src.vitre_shell.services.gpu_tray_service import get_drivers_icon_name, get_drivers_icon_color
                icon_name = get_drivers_icon_name()
                if icon_name != "driver":
                    color = get_drivers_icon_color()
            except Exception:
                pass
            if icon_name in ("gpu_nvidia", "gpu_intel", "gpu_amd"):
                self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color, 16))
            else:
                self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color, 16))
        except Exception:
            pass

    def _on_icon_theme_changed(self, *a):
        self._refresh_icon()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            cur = e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos()
            self.window.move(self.window.pos() + (cur - self._drag_pos))
            self._drag_pos = cur
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        e.accept()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.window._toggle_maximize()
            e.accept()


class VitreDriversWindow(QMainWindow):
    def __init__(self, parent=None, start_gpu_settings: bool = False):
        super().__init__(parent)
        self.setWindowTitle(_("Sürücü Yöneticisi") + " - Artan Linux")
        self._is_maximized = False
        self._normal_geometry = QRect()
        self.setMinimumSize(960, 620)
        self.resize(1120, 680)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        central = QWidget(self)
        central.setObjectName("driversStandaloneCentral")
        central.setStyleSheet("QWidget#driversStandaloneCentral { background: transparent; }")
        vbox = QVBoxLayout(central)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)
        self.setCentralWidget(central)

        self.titlebar = _DriversStandaloneTitleBar(self, central)
        vbox.addWidget(self.titlebar)

        self.content_widget = DriversContentWidget(parent=self)
        vbox.addWidget(self.content_widget, 1)
        try:
            self.content_widget._inject_into_titlebar(self.titlebar)
        except Exception:
            pass

        if start_gpu_settings:
            QTimer.singleShot(400, self.content_widget.open_gpu_settings)

    def _toggle_maximize(self):
        try:
            if self._is_maximized:
                self.showNormal()
                if not self._normal_geometry.isNull():
                    self.setGeometry(self._normal_geometry)
                self._is_maximized = False
            else:
                self._normal_geometry = self.geometry()
                self.showMaximized()
                self._is_maximized = True
        except Exception:
            pass

    def paintEvent(self, e):
        p = QPainter(self)
        corner_r = 0 if self._is_maximized else 12
        border_col = QColor(56, 189, 248, 80) if not self._is_maximized else QColor(0, 0, 0, 0)
        SharedBlurProvider.paint_frosted_glass(p, self.rect(), self.mapToGlobal(QPoint(0, 0)), QColor(15, 23, 42, 230), border_col, corner_r, True)
        p.end()

    def showEvent(self, e):
        super().showEvent(e)
        enable_window_blur(self, "vitre-drivers")

    def closeEvent(self, e):
        if hasattr(self, "content_widget") and self.content_widget:
            try:
                self.content_widget.cleanup()
            except Exception:
                pass
        super().closeEvent(e)
