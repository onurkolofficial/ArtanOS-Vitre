"""
Quick Settings Flyout and System Tray Flyout for Vitre Desktop Environment.
"""
import math
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFrame, QSlider, QScrollArea, QApplication, QSizePolicy
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QPoint, QEvent, Property, QEasingCurve, QPropertyAnimation
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush
)

from src.vitre_shell.i18n import _, get_language
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.slider import QVitreSlider
from src.vitre_shell.qvitre.animation import WidgetAnimator
from src.vitre_shell.components.common import paint_frosted_glass, _rgba_to_qcolor, ClickableIconLabel

class SystemTrayFlyout(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("trayPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(340, 190)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(6)

        # Header (subtitle "Running in background" kaldırıldı)
        self.lbl_title = QLabel(_("System Tray"))
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 14px; color: {theme.text};")
        root.addWidget(self.lbl_title)

        # Divider line
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {theme.border}; margin-top: 4px; margin-bottom: 4px;")
        root.addWidget(div)

        # Empty state message
        self.empty_lbl = QLabel(_("No running applications"), alignment=Qt.AlignCenter)
        self.empty_lbl.setStyleSheet(f"color: {theme.text_muted}; font-size: 12.5px; padding: 16px;")
        root.addWidget(self.empty_lbl, 1)

        # Square-grid icon container — sadece simgeler (kare ızgara)
        self.grid_container = QWidget(self)
        self.grid_container.setObjectName("trayGridContainer")
        self.grid_container.setStyleSheet("QWidget#trayGridContainer { background: transparent; }")
        self.grid = QGridLayout(self.grid_container)
        self.grid.setContentsMargins(0, 4, 0, 0)
        self.grid.setSpacing(8)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid_container.hide()
        root.addWidget(self.grid_container, 1)

        # GPU vendor tile (tek kare simge) — grid içinde gösterilir
        self._gpu_tile = None  # QPushButton as square tile
        self._gpu_info = None
        self.gpu_card = self.grid_container  # backward compat alias
        # Keep legacy attrs for external code (title/sub/icon) as hidden no-op labels
        self.gpu_icon = QLabel(self)
        self.gpu_icon.hide()
        self.gpu_title = QLabel(_("Grafik Sürücüsü"), self)
        self.gpu_title.hide()
        self.gpu_sub = QLabel("", self)
        self.gpu_sub.hide()
        self.gpu_btn = QPushButton(self)
        self.gpu_btn.hide()
        self.gpu_btn.clicked.connect(self._open_gpu_settings)

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("gpu_updated", self._on_gpu_updated)
        except Exception:
            pass

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def _vendor_icon_for_tray(self, vendor) -> tuple:
        try:
            v = str(getattr(vendor, "value", vendor or "")).lower()
        except Exception:
            v = ""
        if v == "nvidia":
            return ("gpu_nvidia", "#76B900")
        if v == "intel":
            return ("gpu_intel", "#0071C5")
        if v == "amd":
            return ("gpu_amd", "#ED1C24")
        return ("gpu", self.theme.text if self.theme else "#38bdf8")

    def _ensure_gpu_tile(self, icon_name: str, color: str, tooltip: str):
        """Creates or updates the single square grid tile for GPU vendor."""
        if self._gpu_tile is None:
            btn = QPushButton(self.grid_container)
            btn.setObjectName("trayGridTile")
            btn.setFixedSize(52, 52)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setIcon(SvgIconHelper.icon(icon_name, color, 22))
            btn.setIconSize(QSize(22, 22))
            btn.setToolTip(tooltip)
            btn.setStyleSheet(
                "QPushButton#trayGridTile { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: 10px; }"
                "QPushButton#trayGridTile:hover { background: rgba(56,189,248,0.16); border-color: rgba(56,189,248,0.28); }"
            )
            btn.clicked.connect(self._open_gpu_settings)
            # Right-click opens driver manager via context menu
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.customContextMenuRequested.connect(lambda pos: self._show_gpu_tile_menu(btn.mapToGlobal(pos)))
            self.grid.addWidget(btn, 0, 0)
            self._gpu_tile = btn
        else:
            try:
                self._gpu_tile.setIcon(SvgIconHelper.icon(icon_name, color, 22))
                self._gpu_tile.setToolTip(tooltip)
            except Exception:
                pass

    def _show_gpu_tile_menu(self, global_pos):
        try:
            from src.vitre_shell.qvitre.menu import QVitreMenu
            menu = QVitreMenu(theme=self.theme, parent=self)
            menu.setAttribute(Qt.WA_DeleteOnClose, True)
            menu.add_action(_("Grafik Ayarlarını Aç"), lambda: self._open_gpu_settings(), icon_name="wrench")
            menu.add_action(_("Sürücü Yöneticisini Aç"), lambda: self._open_driver_manager(), icon_name="driver")
            menu.exec(global_pos)
        except Exception:
            pass

    def _find_desktop(self):
        try:
            p = self.parent()
            # Walk up to Desktop (has .bridge and ._hide_flyouts)
            cur = p
            for _ in range(12):
                if cur is None:
                    break
                if hasattr(cur, "_hide_flyouts") and hasattr(cur, "bridge"):
                    return cur
                cur = cur.parent() if hasattr(cur, "parent") else None
            # Fallback: search top-level Desktop
            for w in QApplication.topLevelWidgets():
                if hasattr(w, "_hide_flyouts") and hasattr(w, "tray_flyout"):
                    return w
        except Exception:
            pass
        return None

    def _open_driver_manager(self):
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                # Launch after flyout hide animation so blur fades correctly
                def _launch():
                    try:
                        desk.bridge.launch_app("vitre-drivers")
                    except Exception:
                        try:
                            self.bridge.launch_app("vitre-drivers")
                        except Exception:
                            pass
                QTimer.singleShot(180, _launch)
                return
        except Exception:
            pass
        try:
            parent = self.parent()
            desk = parent
            while desk and not hasattr(desk, "bridge"):
                desk = desk.parent() if hasattr(desk, "parent") else None
            bridge = getattr(desk, "bridge", None) if desk else None
            if bridge and hasattr(bridge, "launch_app"):
                bridge.launch_app("vitre-drivers")
                self.hide()
                return
        except Exception:
            pass
        try:
            self.bridge.launch_app("vitre-drivers")
            self.hide()
        except Exception:
            pass

    def _on_gpu_updated(self, info):
        try:
            vendor = getattr(info, "vendor", None)
            name = getattr(info, "name", _("Grafik Sürücüsü"))
            util = getattr(info, "utilization", 0.0)
            temp = getattr(info, "temperature", 0.0)
            vram_used = getattr(info, "vram_used_mb", 0)
            vram_total = getattr(info, "vram_total_mb", 0)
            icon_name, color = self._vendor_icon_for_tray(vendor)
            self._gpu_info = info
            tooltip = f"{name}\n{util:.0f}% • {temp:.0f}°C • {vram_used}/{vram_total} MB"
            # Backward compat: keep dummy labels updated for external callers
            try:
                self.gpu_icon.setPixmap(SvgIconHelper.pixmap(icon_name, color, 22))
                self.gpu_title.setText(name)
                self.gpu_sub.setText(f"{util:.0f}%  {temp:.0f}°C  •  {vram_used}/{vram_total} MB")
            except Exception:
                pass
            self._ensure_gpu_tile(icon_name, color, tooltip)
            self.empty_lbl.hide()
            self.grid_container.show()
        except Exception:
            pass

    def _open_gpu_settings(self):
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                def _launch():
                    try:
                        desk.bridge.launch_app("vitre-drivers --gpu-settings")
                    except Exception:
                        try:
                            self.bridge.launch_app("vitre-drivers --gpu-settings")
                        except Exception:
                            pass
                QTimer.singleShot(180, _launch)
                return
        except Exception:
            pass
        try:
            parent = self.parent()
            desk = parent
            while desk and not hasattr(desk, "bridge"):
                desk = desk.parent() if hasattr(desk, "parent") else None
            bridge = getattr(desk, "bridge", None) if desk else None
            if bridge and hasattr(bridge, "launch_app"):
                bridge.launch_app("vitre-drivers --gpu-settings")
                self.hide()
                return
        except Exception:
            pass
        try:
            self.bridge.launch_app("vitre-drivers --gpu-settings")
            self.hide()
        except Exception:
            pass

    def retranslate_ui(self, *args):
        try:
            self.lbl_title.setText(_("System Tray"))
            if hasattr(self, "lbl_sub") and self.lbl_sub is not None:
                self.lbl_sub.setText(_("Running in background"))
            self.empty_lbl.setText(_("No running applications"))
            self.gpu_title.setText(_("Grafik Sürücüsü"))
            self.gpu_btn.setToolTip(_("Grafik Ayarlarını Aç"))
            # Update grid tile tooltip if present
            if getattr(self, "_gpu_info", None) is not None and getattr(self, "_gpu_tile", None) is not None:
                try:
                    info = self._gpu_info
                    name = getattr(info, "name", _("Grafik Sürücüsü"))
                    util = getattr(info, "utilization", 0.0)
                    temp = getattr(info, "temperature", 0.0)
                    vram_used = getattr(info, "vram_used_mb", 0)
                    vram_total = getattr(info, "vram_total_mb", 0)
                    self._gpu_tile.setToolTip(f"{name}\n{util:.0f}% • {temp:.0f}°C • {vram_used}/{vram_total} MB")
                except Exception:
                    pass
        except Exception:
            pass

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


class QuickTile(QPushButton):
    def __init__(self, icon_name: str, title: str, subtitle: str, active: bool, theme, parent=None, cols: int = 2):
        super().__init__(parent)
        self.theme = theme
        self.icon_name = icon_name
        self.title = title
        self.subtitle = subtitle
        self.active = active
        self.cols = cols
        self.setCursor(QCursor(Qt.PointingHandCursor))

        self.icon_lbl = QLabel()
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("tileTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setObjectName("tileSub")
        self.sub_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.set_columns(cols)
        self._apply_style()

    def set_columns(self, cols: int):
        self.cols = cols
        old_l = self.layout()
        if old_l is not None:
            def _detach(layout):
                while layout.count():
                    it = layout.takeAt(0)
                    if it.widget():
                        it.widget().setParent(self)
                    elif it.layout():
                        _detach(it.layout())
            _detach(old_l)
            dummy = QWidget()
            dummy.setLayout(old_l)
            del dummy

        self._refresh_icon()

        if cols == 1:
            # 1. Liste Modu: Liste gibi alt alta
            self.setFixedHeight(44)
            self.setMinimumWidth(0)
            self.setMaximumWidth(16777215)
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

            layout = QHBoxLayout(self)
            layout.setContentsMargins(12, 4, 14, 4)
            layout.setSpacing(10)

            self.icon_lbl.setFixedSize(22, 22)
            layout.addWidget(self.icon_lbl)

            self.title_lbl.setMaximumWidth(16777215)
            self.sub_lbl.setMaximumWidth(16777215)
            self.title_lbl.setWordWrap(False)
            self.title_lbl.setStyleSheet("font-size: 12.5px; font-weight: 700; background: transparent;")
            self.title_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            layout.addWidget(self.title_lbl)

            layout.addStretch(1)

            self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent;")
            self.sub_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            layout.addWidget(self.sub_lbl)

        elif cols == 3:
            # 3. Kare Modu: Kare biçiminde ızgarada ayarlar
            self.setFixedSize(112, 84)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            layout = QVBoxLayout(self)
            layout.setContentsMargins(4, 6, 4, 6)
            layout.setSpacing(2)
            layout.setAlignment(Qt.AlignCenter)

            self.icon_lbl.setFixedSize(22, 22)
            layout.addWidget(self.icon_lbl, 0, Qt.AlignCenter)

            self.title_lbl.setMaximumWidth(104)
            self.sub_lbl.setMaximumWidth(104)
            self.title_lbl.setWordWrap(True)
            self.title_lbl.setStyleSheet("font-size: 11px; font-weight: 700; background: transparent;")
            self.title_lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.title_lbl, 0, Qt.AlignCenter)

            self.sub_lbl.setStyleSheet("font-size: 10px; background: transparent;")
            self.sub_lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.sub_lbl, 0, Qt.AlignCenter)

        else:
            # 2. Dikdörtgen Modu (Standart 2 sütunlu ızgara)
            self.setFixedSize(170, 50)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            layout = QHBoxLayout(self)
            layout.setContentsMargins(10, 4, 10, 4)
            layout.setSpacing(8)

            self.icon_lbl.setFixedSize(20, 20)
            layout.addWidget(self.icon_lbl)

            txt_box = QVBoxLayout()
            txt_box.setSpacing(1)
            txt_box.setAlignment(Qt.AlignVCenter)

            self.title_lbl.setMaximumWidth(16777215)
            self.sub_lbl.setMaximumWidth(16777215)
            self.title_lbl.setWordWrap(False)
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; background: transparent;")
            self.title_lbl.setAlignment(Qt.AlignLeft)
            txt_box.addWidget(self.title_lbl)

            self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent;")
            self.sub_lbl.setAlignment(Qt.AlignLeft)
            txt_box.addWidget(self.sub_lbl)

            layout.addLayout(txt_box)

        self._apply_style()

    def _refresh_icon(self):
        icon_color = "#ffffff" if self.active else self.theme.text
        size = 22 if self.cols == 3 else 20
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.icon_name, icon_color, size, fixed=True))

    def set_active(self, active: bool, subtitle: str = None):
        self.active = active
        if subtitle is not None:
            self.subtitle = subtitle
            self.sub_lbl.setText(subtitle)
        self._refresh_icon()
        self._apply_style()

    def update_theme(self):
        self._refresh_icon()
        self._apply_style()

    def _apply_style(self):
        self.setObjectName("quickTileActive" if self.active else "quickTile")
        self.style().unpolish(self)
        self.style().polish(self)
        for w in (getattr(self, "title_lbl", None), getattr(self, "sub_lbl", None), getattr(self, "icon_lbl", None)):
            if w is not None:
                w.style().unpolish(w)
                w.style().polish(w)
        self.update()


class QuickSettingsFlyout(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("quickSettingsPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(380)
        self.setFixedHeight(460)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # 1. Scroll area containing the grid of tiles
        self.scroll = QScrollArea()
        self.scroll.setObjectName("quickScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignBottom)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet("QScrollArea#quickScroll { background: transparent; border: none; }")

        self.tiles_container = QWidget()
        self.tiles_container.setObjectName("tilesContainer")
        self.tiles_container.setStyleSheet("QWidget#tilesContainer { background: transparent; }")

        # Container vertical layout: stretch at top pushes grid to the bottom (alt kısıma yaslı)
        container_vbox = QVBoxLayout(self.tiles_container)
        container_vbox.setContentsMargins(0, 0, 0, 0)
        container_vbox.setSpacing(0)
        self.top_spacer = container_vbox.addStretch(1)

        self.grid_widget = QWidget()
        self.grid_widget.setObjectName("gridWidget")
        self.grid_widget.setStyleSheet("QWidget#gridWidget { background: transparent; }")
        self.grid = QGridLayout(self.grid_widget)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        container_vbox.addWidget(self.grid_widget, 0)

        self.scroll.setWidget(self.tiles_container)
        root.addWidget(self.scroll, 1)

        # Initialize the 10 quick tiles
        self.tile_wifi = QuickTile("wifi", _("Wi-Fi"), "Artan Linux-Secure-5G", True, theme, self)
        self.tile_wifi.clicked.connect(self._toggle_wifi)

        self.tile_bt = QuickTile("bluetooth", _("Bluetooth"), _("On (2 Devices)"), True, theme, self)
        self.tile_bt.clicked.connect(self._toggle_bt)

        self.tile_airplane = QuickTile("airplane", _("Airplane Mode"), _("Off"), False, theme, self)
        self.tile_airplane.clicked.connect(self._toggle_airplane)

        from src.vitre_shell.services.brightness import brightness_service
        is_night = getattr(brightness_service, "night_light_enabled", False)
        self.tile_night = QuickTile("moon", _("Night Light"), _("On") if is_night else _("Off"), is_night, theme, self)
        self.tile_night.clicked.connect(self._toggle_night)

        self.tile_power = QuickTile("leaf", _("Power Saver"), _("Off"), False, theme, self)
        self.tile_power.clicked.connect(self._toggle_power_saver)

        self.tile_dark = QuickTile("dark_mode", _("Dark Mode"), _("Dark") if theme.mode == "dark" else _("Light"), theme.mode == "dark", theme, self)
        self.tile_dark.clicked.connect(self._toggle_dark_mode)

        self.tile_hotspot = QuickTile("hotspot", _("Hotspot"), _("Off"), False, theme, self)
        self.tile_hotspot.clicked.connect(self._toggle_hotspot)

        self.tile_mirror = QuickTile("screen_mirror", _("Screen Mirroring"), _("Off"), False, theme, self)
        self.tile_mirror.clicked.connect(self._toggle_mirror)

        self.tile_rec = QuickTile("record", _("Screen Recording"), _("Off"), False, theme, self)
        self.tile_rec.clicked.connect(self._toggle_rec)

        self.tile_shot = QuickTile("screenshot", _("Screenshot"), _("Capture"), False, theme, self)
        self.tile_shot.clicked.connect(self._take_screenshot)

        self.tiles = [
            self.tile_wifi,
            self.tile_bt,
            self.tile_airplane,
            self.tile_night,
            self.tile_power,
            self.tile_dark,
            self.tile_hotspot,
            self.tile_mirror,
            self.tile_rec,
            self.tile_shot
        ]

        from src.vitre_shell.core.config import config
        init_cols = int(config.get("quickSettings.columns", 2))
        self.set_columns(init_cols)

        # 2. Volume & Brightness Sliders Capsule (Alt kısımdaki ses ve parlaklık kaydırmalarını bir kapsül içine aldık)
        self.sliders_capsule = QFrame()
        self.sliders_capsule.setObjectName("slidersCapsule")
        capsule_layout = QVBoxLayout(self.sliders_capsule)
        capsule_layout.setContentsMargins(10, 8, 12, 8)
        capsule_layout.setSpacing(4)  # Mesafeyi düşürdük

        self._muted = False

        # Volume row
        vol_box = QHBoxLayout()
        vol_box.setSpacing(8)
        self.vol_icon = ClickableIconLabel()
        self.vol_icon.setObjectName("volMuteBtn")
        self.vol_icon.setFixedSize(26, 26)
        self.vol_icon.setAlignment(Qt.AlignCenter)
        self.vol_icon.setCursor(Qt.PointingHandCursor)
        self.vol_icon.setToolTip(_("Mute"))
        self.vol_icon.setStyleSheet("""
            QLabel#volMuteBtn {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
            }
            QLabel#volMuteBtn:hover {
                background: rgba(128, 128, 128, 0.20);
                border: 1px solid rgba(128, 128, 128, 0.25);
            }
        """)
        self.vol_icon.clicked.connect(self._toggle_mute)
        self.vol_slider = QVitreSlider(Qt.Horizontal, theme=theme)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(65)
        self.vol_label = QLabel("%65")
        self.vol_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.vol_slider.valueChanged.connect(self._on_vol_changed)
        vol_box.addWidget(self.vol_icon)
        vol_box.addWidget(self.vol_slider)
        vol_box.addWidget(self.vol_label)
        capsule_layout.addLayout(vol_box)

        # Brightness row
        bright_box = QHBoxLayout()
        bright_box.setSpacing(8)
        self.bright_icon = QLabel()
        self.bright_icon.setFixedSize(26, 26)
        self.bright_icon.setAlignment(Qt.AlignCenter)
        self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", theme.text, 16, fixed=True))
        self.bright_slider = QVitreSlider(Qt.Horizontal, theme=theme)
        self.bright_slider.setRange(10, 100)
        self.bright_slider.setValue(80)
        self.bright_label = QLabel("%80")
        self.bright_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.bright_slider.valueChanged.connect(self._on_bright_changed)
        bright_box.addWidget(self.bright_icon)
        bright_box.addWidget(self.bright_slider)
        bright_box.addWidget(self.bright_label)
        capsule_layout.addLayout(bright_box)

        root.addWidget(self.sliders_capsule, 0)
        self._update_volume_display(65)
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            from src.vitre_locales import unsubscribe as vl_unsubscribe
            vl_unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        super().closeEvent(event)

    def retranslate_ui(self, lang_code: str = None):
        """Dynamically retranslates QuickSettingsFlyout tiles, statuses, and tooltips."""
        if hasattr(self, "tile_wifi"):
            self.tile_wifi.title_lbl.setText(_("Wi-Fi"))
        if hasattr(self, "tile_bt"):
            self.tile_bt.title_lbl.setText(_("Bluetooth"))
            if getattr(self.tile_bt, "active", False):
                self.tile_bt.sub_lbl.setText(_("On (2 Devices)"))
            else:
                self.tile_bt.sub_lbl.setText(_("Off"))
        if hasattr(self, "tile_airplane"):
            self.tile_airplane.title_lbl.setText(_("Airplane Mode"))
            self.tile_airplane.sub_lbl.setText(_("On") if self.tile_airplane.active else _("Off"))
        if hasattr(self, "tile_night"):
            self.tile_night.title_lbl.setText(_("Night Light"))
            self.tile_night.sub_lbl.setText(_("On") if self.tile_night.active else _("Off"))
        if hasattr(self, "tile_power"):
            self.tile_power.title_lbl.setText(_("Power Saver"))
            self.tile_power.sub_lbl.setText(_("On") if self.tile_power.active else _("Off"))
        if hasattr(self, "tile_dark"):
            self.tile_dark.title_lbl.setText(_("Dark Mode"))
            self.tile_dark.sub_lbl.setText(_("Dark") if self.theme.mode == "dark" else _("Light"))
        if hasattr(self, "tile_hotspot"):
            self.tile_hotspot.title_lbl.setText(_("Hotspot"))
            self.tile_hotspot.sub_lbl.setText(_("On") if self.tile_hotspot.active else _("Off"))
        if hasattr(self, "tile_mirror"):
            self.tile_mirror.title_lbl.setText(_("Screen Mirroring"))
            self.tile_mirror.sub_lbl.setText(_("On") if self.tile_mirror.active else _("Off"))
        if hasattr(self, "tile_rec"):
            self.tile_rec.title_lbl.setText(_("Screen Recording"))
            self.tile_rec.sub_lbl.setText(_("Recording") if self.tile_rec.active else _("Off"))
        if hasattr(self, "tile_shot"):
            self.tile_shot.title_lbl.setText(_("Screenshot"))
            self.tile_shot.sub_lbl.setText(_("Capture"))
        self._update_volume_display()

    def _ensure_bottom_anchored(self):
        """Ensures grid tiles stay strictly anchored at the bottom right above sliders capsule."""
        vp_w = self.scroll.viewport().width() if self.scroll.viewport().width() > 0 else (self.width() - 28)
        vp_h = self.scroll.viewport().height() if self.scroll.viewport().height() > 0 else max(200, self.height() - 110)
        if vp_w <= 0 or vp_h <= 0:
            return
        content_h = self.grid_widget.sizeHint().height()
        target_h = max(vp_h, content_h)
        self.tiles_container.resize(vp_w, target_h)
        if self.tiles_container.layout():
            self.tiles_container.layout().invalidate()
            self.tiles_container.layout().activate()
        vbar = self.scroll.verticalScrollBar()
        if vbar and vbar.maximum() > 0:
            vbar.setValue(vbar.maximum())

    def showEvent(self, event):
        super().showEvent(event)
        self._ensure_bottom_anchored()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._ensure_bottom_anchored()

    def set_columns(self, cols: int, force: bool = False):
        cols = max(1, min(3, int(cols)))
        if getattr(self, "current_cols", None) == cols and not force and getattr(self, "grid", None) and self.grid.count() > 0:
            self._ensure_bottom_anchored()
            return
        self.current_cols = cols

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().setParent(self.grid_widget)

        dummy = QWidget()
        dummy.setLayout(self.grid_widget.layout())
        del dummy

        self.grid = QGridLayout(self.grid_widget)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)

        for idx, tile in enumerate(self.tiles):
            tile.set_columns(cols)
            if cols == 1:
                self.grid.addWidget(tile, idx, 0)
            elif cols == 3:
                self.grid.addWidget(tile, idx // 3, idx % 3)
            else:
                self.grid.addWidget(tile, idx // 2, idx % 2)

        self.grid_widget.adjustSize()
        self._ensure_bottom_anchored()

    def calculate_height(self, max_height: int = 1000) -> int:
        cols = getattr(self, "current_cols", 2)
        if cols == 1:
            tiles_h = 10 * 52 - 8
        elif cols == 3:
            tiles_h = 4 * 92 - 8
        else:
            tiles_h = 5 * 58 - 8

        capsule_h = 80
        chrome_h = 34
        needed = tiles_h + capsule_h + chrome_h
        return max(240, min(max_height, needed))

    def _toggle_mute(self):
        self.bridge.toggle_mute(show_osd=False)
        self._muted = not getattr(self, "_muted", False)
        self._update_volume_display()

    def _update_volume_display(self, val: int = None):
        if val is None:
            val = self.vol_slider.value()
        muted = getattr(self, "_muted", False)
        if muted or val == 0:
            vol_name = "volume_mute"
            self.vol_label.setText(f"%0" if val == 0 else _("Muted"))
            self.vol_icon.setToolTip(_("Unmute"))
        elif val < 40:
            vol_name = "volume_low"
            self.vol_label.setText(f"%{val}")
            self.vol_icon.setToolTip(_("Mute"))
        else:
            vol_name = "volume_high"
            self.vol_label.setText(f"%{val}")
            self.vol_icon.setToolTip(_("Mute"))
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, self.theme.text, 16, fixed=True))

    def update_theme(self):
        for tile in (self.tile_wifi, self.tile_bt, self.tile_airplane, self.tile_night,
                     self.tile_power, self.tile_dark, self.tile_hotspot, self.tile_mirror,
                     self.tile_rec, self.tile_shot):
            tile.update_theme()
        self.tile_dark.set_active(self.theme.mode == "dark", _("Dark") if self.theme.mode == "dark" else _("Light"))
        self._update_volume_display()
        self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", self.theme.text, 16, fixed=True))
        self.update()

    def _toggle_wifi(self):
        self.bridge.toggle_wifi()

    def _toggle_bt(self):
        self.bridge.toggle_bluetooth()

    def _toggle_airplane(self):
        self.tile_airplane.set_active(not self.tile_airplane.active, _("On") if not self.tile_airplane.active else _("Off"))

    def _toggle_night(self):
        new_state = self.bridge.toggle_night_light()
        self.tile_night.set_active(new_state, _("On") if new_state else _("Off"))

    def _toggle_power_saver(self):
        new_act = not self.tile_power.active
        self.tile_power.set_active(new_act, _("On") if new_act else _("Off"))
        self.bridge.set_battery_profile("power-saver" if new_act else "balanced")

    def _toggle_dark_mode(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "toggle_theme"):
            desktop.toggle_theme()

    def _toggle_hotspot(self):
        self.tile_hotspot.set_active(not self.tile_hotspot.active, _("On") if not self.tile_hotspot.active else _("Off"))

    def _toggle_mirror(self):
        self.tile_mirror.set_active(not self.tile_mirror.active, _("On") if not self.tile_mirror.active else _("Off"))

    def _toggle_rec(self):
        self.hide()
        QTimer.singleShot(150, lambda: self.bridge.launch_app("vitre-screcorder --mode record"))

    def _take_screenshot(self):
        self.hide()
        QTimer.singleShot(150, lambda: self.bridge.launch_app("vitre-screcorder --mode screenshot"))

    def _on_vol_changed(self, val):
        self.bridge.set_volume(val)
        if getattr(self, "_muted", False) and val > 0:
            self._muted = False
        self._update_volume_display(val)

    def _on_bright_changed(self, val):
        self.bright_label.setText(f"%{val}")
        self.bridge.set_brightness(val)

    def update_state(self, state: dict):
        # Faz 1: değişmeyen bölümleri atla (stylesheet re-polish + ikon
        # render + slider/layout maliyetini her snapshot'ta ödeme).
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)
        ssid = net.get("ssid", "Artan Linux-Secure-5G")

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)

        aud = state.get("audio", {})
        vol = aud.get("volume", 65)
        muted = aud.get("muted", False)

        bright_data = state.get("brightness", {})
        bright = bright_data.get("value", bright_data.get("brightness", 80))
        night_on = bright_data.get("night_light", False)

        sig = (wifi_on, ssid, bt_on, vol, muted, bright, night_on)
        if sig == getattr(self, "_last_state_sig", None):
            return
        self._last_state_sig = sig

        self.tile_wifi.set_active(wifi_on, ssid if wifi_on else _("Off"))

        self.tile_bt.set_active(bt_on, _("On (2 Devices)") if bt_on else _("Off"))

        self.tile_night.set_active(night_on, _("On") if night_on else _("Off"))

        self._muted = muted
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(vol)
        self.vol_slider.blockSignals(False)
        self._update_volume_display(vol)

        self.bright_slider.blockSignals(True)
        self.bright_slider.setValue(bright)
        self.bright_label.setText(f"%{bright}")
        self.bright_slider.blockSignals(False)

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)
        QTimer.singleShot(10, lambda: self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum()))

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

