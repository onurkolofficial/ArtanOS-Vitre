# -*- coding: utf-8 -*-
"""
Vitre System Manager - Main Window & In-Process Embedded Host
Integrates sidebar, application views, hardware dashboards, background collector,
and frosted glass window menu with configurable update intervals (1s, 3s, 5s, 10s).
"""

import os
import sys
from typing import Dict, List, Optional

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QLabel, QPushButton, QFrame, QApplication
)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QColor, QActionGroup, QAction

from src.vitre_shell.core.i18n import _
from src.vitre_ui.dialogs.alert import VitreAlert
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.controls.menu import VitreMenu
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur
from src.vitre_shell.services.cursor_service import cursor_service
from src.vitre_sysman.collector import SystemMetricsCollector
from src.vitre_sysman.widgets.sidebar import SysmanSidebar
from src.vitre_sysman.widgets.apps_view import ApplicationsView
from src.vitre_sysman.widgets.processes_view import ProcessesView
from src.vitre_sysman.widgets.system_view import SystemPerformanceView
from src.vitre_sysman.widgets.services_view import ServicesView
from src.vitre_sysman.widgets.startup_view import StartupView
from src.vitre_ui.core.frosted import FrostedGlassMixin
from src.vitre_shell.core.window_move import install_titlebar_drag


class SysmanContentWidget(QWidget):
    """
    Core System Manager widget embeddable inside VitreWindowContainer.
    """
    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("sysmanContentWidget")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        # Background collector thread (default 1.0 second update, detached from widget tree)
        self.collector = SystemMetricsCollector(interval_sec=1.0, parent=None)
        self.collector.set_native_app_provider(self._native_apps_provider)

        self._current_interval = 1.0
        self._init_ui()
        self._connect_signals()
        self.update_theme(self.theme)

        # Start collector
        self.collector.start()

        from src.vitre_locales import subscribe
        subscribe(self.retranslate_ui)

    def cleanup(self):
        """Gracefully disconnects listeners and stops the background metrics thread."""
        try:
            from src.vitre_locales import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass

        if hasattr(self, "collector") and self.collector:
            try:
                self.collector.metrics_updated.disconnect()
                self.collector.applications_updated.disconnect()
                self.collector.processes_updated.disconnect()
                self.collector.services_updated.disconnect()
                self.collector.startup_updated.disconnect()
            except Exception:
                pass
            try:
                self.collector.stop()
            except Exception:
                pass
            self.collector = None

    def closeEvent(self, event):
        self.cleanup()
        super().closeEvent(event)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.root_layout = root

        # NOTE: İç başlık çubuğu kaldırıldı. Canlı CPU/RAM pill'leri ve
        # seçenekler (≡) butonu doğrudan pencere başlık çubuğuna
        # (VitreWindowContainer titlebar / standalone titlebar) enjekte edilir.
        # Geriye dönük uyumluluk için eski öznitelikler None tutulur.
        self.header_frame = None
        self.app_ic_lbl = None
        self.app_title_lbl = None
        self.header_cpu_pill = None
        self.header_ram_pill = None
        self.btn_window_menu = None

        # Titlebar enjeksiyon referansları (attach_to_titlebar ile dolar)
        self._titlebar = None
        self._tb_cpu_pill = None
        self._tb_ram_pill = None
        self._tb_menu_btn = None

        # Main Body (Sidebar + View Stack)
        body = QWidget(self)
        body.setObjectName("sysmanBody")
        body.setStyleSheet("QWidget#sysmanBody { background: transparent; }")
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # 2a. Left Sidebar
        self.sidebar = SysmanSidebar(theme=self.theme, parent=body)
        body_layout.addWidget(self.sidebar)

        # 2b. View Stack
        self.stack = QStackedWidget(body)
        self.stack.setObjectName("sysmanStack")
        self.stack.setAttribute(Qt.WA_TranslucentBackground, True)
        self.stack.setStyleSheet("QStackedWidget#sysmanStack { background: transparent; }")

        self.view_apps = ApplicationsView(theme=self.theme, parent=self.stack)
        self.view_processes = ProcessesView(theme=self.theme, parent=self.stack)
        self.view_system = SystemPerformanceView(theme=self.theme, parent=self.stack)
        self.view_services = ServicesView(theme=self.theme, parent=self.stack)
        self.view_startup = StartupView(theme=self.theme, parent=self.stack)

        self.stack.addWidget(self.view_apps)       # Index 0
        self.stack.addWidget(self.view_processes)  # Index 1
        self.stack.addWidget(self.view_system)     # Index 2
        self.stack.addWidget(self.view_services)   # Index 3
        self.stack.addWidget(self.view_startup)    # Index 4

        body_layout.addWidget(self.stack, 1)
        root.addWidget(body, 1)

    def _inject_into_titlebar(self, titlebar):
        """CPU/RAM pill'leri + seçenekler butonunu başlık çubuğuna yerleştirir.

        Hedef düzen (sağdan sola): [CPU] [RAM] [≡] [—] [□] [✕]
        Menü butonunun soluna canlı veriler gelecek şekilde btn_min önüne eklenir.
        Hem VitreWindowContainer titlebar hem de standalone titlebar ile çalışır.
        """
        try:
            main_layout = getattr(titlebar, "main_layout", None)
            btn_min = getattr(titlebar, "btn_min", None)
            if main_layout is None or btn_min is None:
                return False
            # Zaten enjekte edildiyse tekrar ekleme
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
            self._tb_cpu_pill = QLabel("CPU: 0%", titlebar)
            self._tb_cpu_pill.setObjectName("sysmanTitlePill")
            self._tb_cpu_pill.setFixedHeight(22)
            self._tb_cpu_pill.setAlignment(Qt.AlignCenter)
            self._tb_cpu_pill.setSizePolicy(_SP.Maximum, _SP.Fixed)
            self._tb_ram_pill = QLabel("RAM: 0 GB", titlebar)
            self._tb_ram_pill.setObjectName("sysmanTitlePill")
            self._tb_ram_pill.setFixedHeight(22)
            self._tb_ram_pill.setAlignment(Qt.AlignCenter)
            self._tb_ram_pill.setSizePolicy(_SP.Maximum, _SP.Fixed)

            btn = QPushButton(titlebar)
            btn.setObjectName("storeToolbarBtn")
            btn.setFixedSize(28, 28)
            btn.setIcon(SvgIconHelper.icon("menu", "#ffffff", 14))
            btn.setIconSize(QSize(14, 14))
            btn.setToolTip(_("Update Interval") + " / " + _("Menu"))
            btn.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
            btn.clicked.connect(self._show_window_menu)
            btn.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.06);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                    border-radius: 6px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background: rgba(255, 255, 255, 0.18);
                    border-color: rgba(255, 255, 255, 0.30);
                }
            """)
            self._tb_menu_btn = btn
            # Geriye dönük uyumluluk: eski adla da erişilebilsin
            self.btn_window_menu = btn
            self.header_cpu_pill = self._tb_cpu_pill
            self.header_ram_pill = self._tb_ram_pill

            widgets = [self._tb_cpu_pill, self._tb_ram_pill, self._tb_menu_btn]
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
        """Integrates live CPU/RAM pills + options button into container titlebar."""
        self._inject_into_titlebar(titlebar)

    def _connect_signals(self):
        # Sidebar selection
        self.sidebar.category_selected.connect(self._on_category_selected)

        # Collector data updates
        self.collector.metrics_updated.connect(self._on_metrics_updated)
        self.collector.applications_updated.connect(self._on_applications_updated)
        self.collector.processes_updated.connect(self._on_processes_updated)
        self.collector.services_updated.connect(self._on_services_updated)
        self.collector.startup_updated.connect(self._on_startup_updated)

        # Termination actions
        self.view_apps.terminate_requested.connect(self.collector.kill_process)
        self.view_apps.terminate_native_requested.connect(self._on_terminate_native_app)
        self.view_processes.terminate_requested.connect(self.collector.kill_process)
        self.view_processes.terminate_native_requested.connect(self._on_terminate_native_app)
        self.view_services.service_action_requested.connect(self.collector.toggle_service)
        self.view_startup.startup_action_requested.connect(self._on_startup_action)

    def _action_delete(self):
        """Pencere kapsayıcısının DEL iletimi: aktif sekmedeki diyaloğu açar.

        VitreWindowContainer.keyPressEvent DEL'i içerik widget'a iletir;
        arama kutusunda yazı yazılıyorsa metin silme korunur.
        """
        try:
            from PySide6.QtWidgets import QApplication as _QApp, QLineEdit as _LE
            fw = _QApp.focusWidget()
            if fw is not None and isinstance(fw, _LE) and fw.hasFocus() and not fw.isReadOnly():
                return
        except Exception:
            pass
        try:
            idx = self.stack.currentIndex()
        except Exception:
            return
        try:
            if idx == 0 and hasattr(self.view_apps, "_action_delete"):
                self.view_apps._action_delete()
            elif idx == 1 and hasattr(self.view_processes, "_action_delete"):
                self.view_processes._action_delete()
            elif idx == 3 and hasattr(self.view_services, "_action_delete"):
                self.view_services._action_delete()
        except Exception:
            pass

    def keyPressEvent(self, event):
        """Standalone modda DEL kabarcıklanması: odakta tablo yoksa da çalışır."""
        try:
            if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace, Qt.Key.Key_Back):
                from PySide6.QtWidgets import QApplication as _QApp, QLineEdit as _LE
                fw = _QApp.focusWidget()
                if fw is not None and isinstance(fw, _LE) and fw.hasFocus() and not fw.isReadOnly():
                    super().keyPressEvent(event)
                    return
                # Görünüm kendi tablosunda seçim varsa zaten işlemiştir;
                # burada yalnızca olay kabardıysa (başka odakta) ele al.
                before = event.isAccepted()
                self._action_delete()
                event.accept()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _on_category_selected(self, category_id: str):
        mapping = {
            "apps": 0,
            "processes": 1,
            "system": 2,
            "services": 3,
            "startup": 4
        }
        idx = mapping.get(category_id, 0)
        self.stack.setCurrentIndex(idx)

    def _on_metrics_updated(self, data: dict):
        self.view_system.set_metrics(data)

        # Titlebar canlı özet pill'leri (seçenekler butonunun solu)
        cpu_pct = data.get("cpu", {}).get("percent", 0.0)
        ram = data.get("ram", {})
        used_gb = ram.get("used_gb", 0.0)
        total_gb = ram.get("total_gb", 0.0)
        cpu_text = f"CPU: {cpu_pct:.1f}%"
        ram_text = f"RAM: {used_gb:.1f}/{total_gb:.1f} GB"
        for pill, text in (
            (getattr(self, "_tb_cpu_pill", None), cpu_text),
            (getattr(self, "_tb_ram_pill", None), ram_text),
            (getattr(self, "header_cpu_pill", None), cpu_text),
            (getattr(self, "header_ram_pill", None), ram_text),
        ):
            try:
                if pill is not None:
                    pill.setText(text)
            except Exception:
                pass

    def _on_applications_updated(self, apps: list):
        self.view_apps.set_applications(apps)

    def _on_processes_updated(self, procs: list):
        self.view_processes.set_processes(procs)

    def _on_services_updated(self, services: list):
        self.view_services.set_services(services)

    def _on_startup_updated(self, entries: list):
        self.view_startup.set_entries(entries or [])

    def _get_window_manager(self):
        """Returns the hosting VitreWindowManager for embedded instances (None standalone).

        The desktop shell exposes it as `window_manager`, while embedded
        containers carry `_window_manager`; both are accepted.
        """
        def _pick(obj):
            try:
                for attr in ("_window_manager", "window_manager"):
                    wm = getattr(obj, attr, None)
                    if wm is not None and hasattr(wm, "containers"):
                        return wm
            except Exception:
                pass
            return None

        try:
            wm = _pick(self.window())
            if wm is not None:
                return wm
        except Exception:
            pass
        # Fallback: walk up the parent chain (container-embedded hosts).
        try:
            obj = self.parent()
            while obj is not None:
                wm = _pick(obj)
                if wm is not None:
                    return wm
                obj = obj.parent() if hasattr(obj, "parent") else None
        except Exception:
            pass
        return None

    def _native_apps_provider(self) -> List[Dict]:
        """Exposes embedded native apps as process-application rows.

        Runs in the collector thread: plain data only, no GUI access.
        Application list shows friendly names, process list keeps OS names.
        """
        try:
            wm = self._get_window_manager()
            if wm is None:
                return []
            containers = list(getattr(wm, "containers", []) or [])
        except Exception:
            return []
        friendly = {
            "vitre-files": (_("Vitre Files"), "folder"),
            "vitre-terminal": (_("Vitre Terminal"), "terminal"),
            "vitre-settings": (_("Settings"), "settings"),
            "vitre-store": (_("Vitre Store"), "store"),
            "vitre-sysman": (_("System Manager"), "sysman"),
        }
        entries = []
        try:
            pid = os.getpid()
        except Exception:
            pid = 0
        for c in containers:
            try:
                app_id = str(getattr(c, "app_id", "") or "")
                if not app_id:
                    continue
                name, icon = friendly.get(
                    app_id,
                    (str(getattr(c, "title", "") or app_id),
                     str(getattr(c, "icon_name", "") or "app")),
                )
                entries.append({
                    "pid": pid,
                    "name": name,
                    "app_id": app_id,
                    "icon": icon,
                })
            except Exception:
                continue
        return entries

    def _on_terminate_native_app(self, app_id: str):
        """Closes a native embedded app's windows; its row vanishes on instant refresh."""
        try:
            wm = self._get_window_manager()
            if wm is not None and app_id:
                wm.close_app(app_id)
        except Exception:
            pass
        try:
            self.collector.refresh_now()
        except Exception:
            pass

    def _on_startup_action(self, entry_id: str, enabled: bool):
        try:
            ok = self.collector.set_autostart_enabled(entry_id, bool(enabled))
            if ok:
                self.collector.trigger_refresh()
        except Exception:
            pass

    def set_update_interval(self, seconds: float):
        """Sets the collector sample interval."""
        self._current_interval = float(seconds)
        self.collector.set_interval(self._current_interval)
        text = f"{int(self._current_interval)}s"
        self.sidebar.set_interval_text(text)

    def _show_window_menu(self):
        """Displays frosted glass VitreMenu with 1s, 3s, 5s, 10s update interval options."""
        menu = VitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)

        # Update Interval Submenu
        interval_submenu = menu.add_submenu(_("Update Interval"), icon_name="clock")

        interval_group = QActionGroup(interval_submenu)
        interval_group.setExclusive(True)

        intervals = [
            (1.0, _("1 second")),
            (3.0, _("3 seconds")),
            (5.0, _("5 seconds")),
            (10.0, _("10 seconds")),
        ]

        for sec, label in intervals:
            act = QAction(label, interval_submenu)
            act.setCheckable(True)
            if abs(self._current_interval - sec) < 0.1:
                act.setChecked(True)
            act.triggered.connect(lambda _, s=sec: self.set_update_interval(s))
            interval_group.addAction(act)
            interval_submenu.addAction(act)

        menu.addSeparator()

        # Refresh Now Action
        act_refresh = menu.add_action(_("Refresh Now") + " (F5)", self.collector.trigger_refresh, icon_name="refresh")

        menu.addSeparator()

        # About Action (paylaşılan masaüstü bilgi penceresi, hareket ettirilebilir)
        def show_about():
            alert = VitreAlert.information(
                parent=self,
                title=_("About"),
                message=f"Artan Linux / Vitre {_('System Manager')}\n"
                f"{_('System processes, hardware resources, active applications and services monitor.')}\n"
                f"{_('Version:')} 1.0.0 (ArtanOS Vitre)",
                theme=self.theme,
                movable=True,
            )
            alert.setFixedSize(430, 210)
        menu.add_action(_("About"), show_about, icon_name="info")

        # Position menu under the clicked options button
        anchor = None
        try:
            sender = self.sender()
            from PySide6.QtWidgets import QPushButton as _PB
            if isinstance(sender, _PB):
                anchor = sender
        except Exception:
            anchor = None
        if anchor is None:
            anchor = getattr(self, "_tb_menu_btn", None) or getattr(self, "btn_window_menu", None)
        if anchor is None:
            menu.exec(QPoint(0, 0))
            return
        try:
            pos = anchor.mapToGlobal(QPoint(0, anchor.height() + 4))
        except Exception:
            return
        menu.exec(pos)

    def _apply_titlebar_theme(self):
        """Başlık çubuğundaki CPU/RAM pill'lerini güncel temaya uydurur."""
        pill = getattr(self, "_tb_cpu_pill", None)
        if pill is None and getattr(self, "_tb_ram_pill", None) is None:
            return
        mode = getattr(self.theme, "mode", "dark") if getattr(self, "theme", None) else "dark"
        is_light = (mode == "light")
        border_col = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.12)"
        pill_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.08)"
        accent = "#0284c7" if is_light else "#38bdf8"
        qss = (
            f"background: {pill_bg}; color: {accent}; "
            f"border: 1px solid {border_col}; border-radius: 6px; "
            "padding: 1px 6px; font-size: 10px; font-weight: 700;"
        )
        for p in (getattr(self, "_tb_cpu_pill", None), getattr(self, "_tb_ram_pill", None)):
            try:
                if p is not None:
                    p.setStyleSheet(qss)
            except Exception:
                pass

    def update_theme(self, theme):
        self.theme = theme
        self.setStyleSheet("""
            QWidget#sysmanContentWidget {
                background: transparent;
            }
        """)
        self._apply_titlebar_theme()

        self.sidebar.update_theme(theme)
        self.view_apps.update_theme(theme)
        self.view_processes.update_theme(theme)
        self.view_system.update_theme(theme)
        self.view_services.update_theme(theme)
        self.view_startup.update_theme(theme)

    def retranslate_ui(self, *args):
        try:
            if getattr(self, "app_title_lbl", None) is not None:
                self.app_title_lbl.setText(_("System Manager"))
        except Exception:
            pass
        try:
            if getattr(self, "_tb_menu_btn", None) is not None:
                self._tb_menu_btn.setToolTip(_("Update Interval") + " / " + _("Menu"))
        except Exception:
            pass
        # Standalone başlık çubuğundaki uygulama adı
        try:
            title_lbl = getattr(getattr(self, "_titlebar", None), "title_lbl", None)
            if title_lbl is not None:
                title_lbl.setText(_("System Manager"))
        except Exception:
            pass
        # Her görünüm ayrı korunur: biri hata verse bile diğerleri çevrilir.
        for view in (
            getattr(self, "sidebar", None),
            getattr(self, "view_apps", None),
            getattr(self, "view_processes", None),
            getattr(self, "view_system", None),
            getattr(self, "view_services", None),
            getattr(self, "view_startup", None),
        ):
            try:
                if view is not None:
                    view.retranslate_ui()
            except Exception:
                pass
        # Tablo içeriklerini (durum, sayaç) yeni dilde anında yenile
        try:
            if getattr(self, "collector", None) is not None:
                self.collector.trigger_refresh()
        except Exception:
            pass


def create_sysman_widget(theme=None) -> SysmanContentWidget:
    """Factory creating an embedded System Manager instance."""
    return SysmanContentWidget(theme=theme)


class _SysmanStandaloneTitleBar(QFrame):
    """Standalone pencere için sürüklenebilir başlık çubuğu iskeleti."""
    def __init__(self, window: "VitreSysmanWindow", parent=None):
        super().__init__(parent)
        self.window = window
        self.setFixedHeight(48)
        self.setObjectName("sysmanStandaloneTitleBar")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent; border-bottom: 1px solid rgba(255, 255, 255, 0.08);")
        self.main_layout = QHBoxLayout(self)
        self.main_layout.setContentsMargins(12, 0, 8, 0)
        self.main_layout.setSpacing(6)

        self.icon_lbl = QLabel(self)
        self.icon_lbl.setFixedSize(18, 18)
        self._refresh_icon()
        self.main_layout.addWidget(self.icon_lbl)
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", self._on_icon_theme_changed)
        except Exception:
            pass

        self.title_lbl = QLabel(_("System Manager"), self)
        self.title_lbl.setStyleSheet("font-weight: 700; font-size: 13px;")
        self.main_layout.addWidget(self.title_lbl)

        # Sağ taraftaki pill + menü + pencere butonları için esneme
        self.main_layout.addStretch(1)

        btn_ctrl_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.18);
            }
        """
        btn_close_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.88);
            }
        """

        self.btn_min = QPushButton(self)
        self.btn_min.setFixedSize(28, 28)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#ffffff", 12))
        self.btn_min.setIconSize(QSize(12, 12))
        self.btn_min.setToolTip(_("Minimize"))
        self.btn_min.setStyleSheet(btn_ctrl_style)
        self.btn_min.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_min.clicked.connect(self.window.showMinimized)
        self.main_layout.addWidget(self.btn_min, 0, Qt.AlignVCenter)

        self.btn_max = QPushButton(self)
        self.btn_max.setFixedSize(28, 28)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#ffffff", 12))
        self.btn_max.setIconSize(QSize(12, 12))
        self.btn_max.setStyleSheet(btn_ctrl_style)
        self.btn_max.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_max.clicked.connect(self.window._toggle_maximize)
        self.main_layout.addWidget(self.btn_max, 0, Qt.AlignVCenter)

        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#ffffff", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setStyleSheet(btn_close_style)
        self.btn_close.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_close.clicked.connect(self.window.close)
        self.main_layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        self._drag_pos = None

    def _refresh_icon(self):
        """Simge paketi temasına bağlı sysman simgesini yeniden çizer."""
        try:
            color = SvgIconHelper.get_theme_color("sysman", "#38bdf8")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("sysman", color, 16))
        except Exception:
            pass

    def _on_icon_theme_changed(self, *args):
        self._refresh_icon()

    def handle_titlebar_context_menu(self, global_pos: QPoint):
        if self.window and hasattr(self.window, "show_window_context_menu"):
            self.window.show_window_context_menu(global_pos)

    def contextMenuEvent(self, event):
        gp = event.globalPos() if hasattr(event, "globalPos") else event.globalPosition().toPoint()
        self.handle_titlebar_context_menu(gp)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            event.accept()
        elif event.button() == Qt.RightButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.handle_titlebar_context_menu(gp)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_pos is not None and (event.buttons() & Qt.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_pos
            self.window.move(self.window.pos() + delta)
            self._drag_pos = curr
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_pos = None
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.window._toggle_maximize()
            event.accept()


class VitreSysmanWindow(FrostedGlassMixin, QMainWindow):
    """
    Standalone Application Window for Vitre System Manager with acrylic glass backdrop.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("System Manager") + " - Artan Linux")
        self._is_maximized = False
        self._normal_geometry = QRect()
        self.setMinimumSize(880, 560)
        self.resize(1020, 640)

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        central = QWidget(self)
        central.setObjectName("sysmanStandaloneCentral")
        central.setStyleSheet("QWidget#sysmanStandaloneCentral { background: transparent; }")
        vbox = QVBoxLayout(central)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)
        self.setCentralWidget(central)

        # Üst başlık çubuğu: [ikon] [başlık] [stretch] [CPU] [RAM] [≡] [—][□][✕]
        self.titlebar = _SysmanStandaloneTitleBar(self, central)
        vbox.addWidget(self.titlebar)

        self.content_widget = SysmanContentWidget(parent=self)
        vbox.addWidget(self.content_widget, 1)
        # Canlı pill + menüyü seçenekler butonunun soluna yerleştir
        try:
            self.content_widget._inject_into_titlebar(self.titlebar)
        except Exception:
            pass
        # Shared Vitre frosted backdrop + compositor drag.
        self.init_frosted_glass()
        install_titlebar_drag(getattr(self, "titlebar", None))

    def _toggle_maximize(self):
        FrostedGlassMixin._toggle_maximize(self)
        if hasattr(self, "titlebar") and hasattr(self.titlebar, "set_maximized"):
            self.titlebar.set_maximized(self._frosted_is_maximized())


    def showEvent(self, event):
        super().showEvent(event)
        enable_window_blur(self, "vitre-sysman")

    def closeEvent(self, event):
        if hasattr(self, "content_widget") and self.content_widget:
            try:
                self.content_widget.cleanup()
            except Exception:
                pass
        super().closeEvent(event)
