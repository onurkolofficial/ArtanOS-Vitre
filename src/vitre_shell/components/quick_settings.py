"""
Quick Settings Flyout and System Tray Flyout for Vitre Desktop Environment.
"""
import math
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QScrollArea, QApplication, QSizePolicy, QStackedWidget, QLineEdit
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QRectF, QPoint, QEvent, Property, QEasingCurve, QPropertyAnimation
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush
)

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui import (
    VitreSlider,
    VitreSurface,
    VitreButton,
    VitreSwitch,
    VitreTheme,
    VitrePalette,
    Colors,
    SvgIconHelper,
    WidgetAnimator,
    VitreLayout,
    VitreCard,
    VitreLabel,
    VitreText,
    VitreInput,
)
ToggleSwitch = VitreSwitch
from src.vitre_shell.components.common import paint_frosted_glass, _rgba_to_qcolor, ClickableIconLabel


class VitreTrayTile(VitreButton):
    """
    Square acrylic frosted glass tile for System Tray running applications.
    Uses variant='secondary' with rounded corners (radius=12), theme-responsive styling,
    and integrated notification badge support.
    """
    def __init__(self, icon_name: str, color: str, tooltip: str = "", parent=None):
        super().__init__(variant="secondary", size="icon", parent=parent)
        self.setObjectName("trayGridTile")
        self.setFixedSize(54, 54)
        self.set_radius(12)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._icon_name = icon_name
        self._icon_color = color
        self.setIcon(SvgIconHelper.icon(icon_name, color, 24))
        self.setIconSize(QSize(24, 24))
        if tooltip:
            self.setToolTip(tooltip)
        self.setContextMenuPolicy(Qt.CustomContextMenu)

    def update_tile_icon(self, icon_name: str, color: str):
        self._icon_name = icon_name
        self._icon_color = color
        self.setIcon(SvgIconHelper.icon(icon_name, color, 24))
        self.setIconSize(QSize(24, 24))


class SystemTrayFlyout(VitreSurface):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(theme=theme, radius=getattr(theme, "radius_lg", 16), parent=parent, id="trayPanel")
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("trayPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(340, 190)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = VitreLayout.vertical(parent=self, spacing=6, margins=14)

        # Header with title
        header_lay = VitreLayout.horizontal(spacing=8, margins=2)

        self.lbl_title = VitreText(_("System Tray"), parent=self)
        self.lbl_title.setStyleSheet("font-weight: 700; font-size: 13.5px; background: transparent;")
        header_lay.addWidget(self.lbl_title)
        header_lay.addStretch(1)
        root.addLayout(header_lay)

        # Hairline divider
        self.divider = VitreCard(parent=self)
        self.divider.setFixedHeight(1)
        root.addWidget(self.divider)

        # Empty state container
        self.empty_container = QWidget(self)
        self.empty_container.setStyleSheet("background: transparent;")
        empty_lay = VitreLayout.vertical(parent=self.empty_container, spacing=6, margins=(0, 14, 0, 14))
        empty_lay.setAlignment(Qt.AlignCenter)

        self.empty_icon = VitreLabel(parent=self.empty_container)
        self.empty_icon.setAlignment(Qt.AlignCenter)
        empty_lay.addWidget(self.empty_icon)

        self.empty_lbl = VitreText(_("No running applications"), parent=self.empty_container)
        self.empty_lbl.setAlignment(Qt.AlignCenter)
        self.empty_lbl.setStyleSheet("font-size: 12px; font-weight: 500; background: transparent;")
        empty_lay.addWidget(self.empty_lbl)
        root.addWidget(self.empty_container, 1)

        # Square-grid icon container — sadece simgeler (kare ızgara)
        self.grid_container = QWidget(self)
        self.grid_container.setObjectName("trayGridContainer")
        self.grid_container.setStyleSheet("QWidget#trayGridContainer { background: transparent; }")
        self.grid = VitreLayout.grid(parent=self.grid_container, spacing=10, margins=(0, 6, 0, 0))
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid_container.hide()
        root.addWidget(self.grid_container, 1)

        # GPU vendor tile & Mail tile
        self._gpu_tile: Optional[VitreTrayTile] = None
        self._gpu_info = None
        self._mail_tile: Optional[VitreTrayTile] = None
        self.gpu_card = self.grid_container  # backward compat alias

        # Keep legacy attrs for external code (title/sub/icon) as hidden no-op labels
        self.gpu_icon = VitreLabel(parent=self)
        self.gpu_icon.hide()
        self.gpu_title = VitreText(_("Graphics Driver"), parent=self)
        self.gpu_title.hide()
        self.gpu_sub = VitreText("", parent=self)
        self.gpu_sub.hide()
        self.gpu_btn = VitreButton(parent=self, variant="ghost")
        self.gpu_btn.hide()
        self.gpu_btn.clicked.connect(self._open_gpu_settings)

        # Initial theme sync
        self.apply_palette(VitreTheme.current())
        try:
            VitreTheme.subscribe(self.apply_palette)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("gpu_updated", self._on_gpu_updated)
            bus.subscribe("mail_tray_updated", self._on_mail_tray_updated)
        except Exception:
            pass

        # Query initial mail status if service is already running
        try:
            from src.vitre_shell.services.mail_tray_service import get_mail_tray_service
            _ms = get_mail_tray_service()
            if _ms and _ms.is_available():
                self._on_mail_tray_updated(_ms.get_status())
        except Exception:
            pass

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("language_changed", self.retranslate_ui)
        except Exception:
            pass

    def apply_palette(self, palette: VitrePalette):
        pal = palette or VitreTheme.current()
        self._palette = pal

        # Update header
        title_col = getattr(pal, "text_primary", getattr(self.theme, "text", "#ffffff"))
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 13.5px; color: {title_col}; background: transparent;")

        # Update divider
        border_col = getattr(pal, "border", getattr(self.theme, "border", "rgba(255,255,255,0.08)"))
        self.divider.setStyleSheet(f"background: {border_col}; margin-top: 4px; margin-bottom: 4px;")

        # Update empty state
        muted_col = getattr(pal, "text_muted", getattr(self.theme, "text_muted", "#64748b"))
        self.empty_lbl.setStyleSheet(f"color: {muted_col}; font-size: 12px; font-weight: 500; background: transparent;")
        self.empty_icon.setPixmap(SvgIconHelper.pixmap("inbox", muted_col, 28))

        # Update tiles
        if self._gpu_tile is not None and hasattr(self._gpu_tile, "apply_palette"):
            self._gpu_tile.apply_palette(pal)
        if self._mail_tile is not None and hasattr(self._mail_tile, "apply_palette"):
            self._mail_tile.apply_palette(pal)

        self.update()

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
        super().closeEvent(event)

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
            tile = VitreTrayTile(icon_name, color, tooltip, parent=self.grid_container)
            tile.clicked.connect(self._open_gpu_settings)
            tile.customContextMenuRequested.connect(lambda pos: self._show_gpu_tile_menu(tile.mapToGlobal(pos)))
            self._gpu_tile = tile
            self._reposition_tray_tiles()
        else:
            try:
                self._gpu_tile.update_tile_icon(icon_name, color)
                self._gpu_tile.setToolTip(tooltip)
            except Exception:
                pass
        if hasattr(self, "empty_container"):
            self.empty_container.hide()
        self.empty_lbl.hide()
        self.grid_container.show()

    def _show_gpu_tile_menu(self, global_pos):
        try:
            from src.vitre_ui import VitreMenu
            menu = VitreMenu(theme=self.theme, parent=self)
            menu.setAttribute(Qt.WA_DeleteOnClose, True)
            menu.add_action(_("Open Graphics Settings"), lambda: self._open_gpu_settings(), icon_name="wrench")
            menu.add_action(_("Open Driver Manager"), lambda: self._open_driver_manager(), icon_name="driver")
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
            name = getattr(info, "name", _("Graphics Driver"))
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

    def _reposition_tray_tiles(self):
        tiles = [t for t in [self._gpu_tile, self._mail_tile] if t is not None]
        for idx, tile in enumerate(tiles):
            try:
                self.grid.removeWidget(tile)
            except Exception:
                pass
            r = idx // 4
            c = idx % 4
            self.grid.addWidget(tile, r, c)
        if tiles:
            if hasattr(self, "empty_container"):
                self.empty_container.hide()
            self.empty_lbl.hide()
            self.grid_container.show()
        else:
            self.grid_container.hide()
            if hasattr(self, "empty_container"):
                self.empty_container.show()
            self.empty_lbl.show()

    def _ensure_mail_tile(self, unread_count: int, tooltip: str):
        """Creates or updates the single square grid tile for Vitre Mail."""
        if self._mail_tile is None:
            tile = VitreTrayTile("mail", "#38bdf8", tooltip or _("Vitre Mail"), parent=self.grid_container)
            tile.clicked.connect(self._open_mail_app)
            tile.customContextMenuRequested.connect(lambda pos: self._show_mail_tile_menu(tile.mapToGlobal(pos)))
            self._mail_tile = tile
            self._reposition_tray_tiles()
        else:
            try:
                self._mail_tile.setToolTip(tooltip or _("Vitre Mail"))
            except Exception:
                pass

        if self._mail_tile is not None:
            self._mail_tile.set_badge(unread_count if unread_count > 0 else None)

        if hasattr(self, "empty_container"):
            self.empty_container.hide()
        self.empty_lbl.hide()
        self.grid_container.show()

    def _show_mail_tile_menu(self, global_pos):
        try:
            from src.vitre_ui import VitreMenu
            menu = VitreMenu(theme=self.theme, parent=self)
            menu.setAttribute(Qt.WA_DeleteOnClose, True)
            menu.add_action(_("Open Vitre Mail"), lambda: self._open_mail_app(), icon_name="mail")
            menu.add_action(_("Compose New Message"), lambda: self._open_mail_compose(), icon_name="edit")
            menu.add_action(_("Check Mail"), lambda: self._trigger_check_mail(), icon_name="refresh")
            menu.exec(global_pos)
        except Exception:
            pass

    def _open_mail_compose(self):
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                def _launch():
                    try:
                        desk.bridge.launch_app("vitre-mail --compose")
                    except Exception:
                        pass
                QTimer.singleShot(180, _launch)
                return
        except Exception:
            pass
        try:
            self.bridge.launch_app("vitre-mail --compose")
            self.hide()
        except Exception:
            pass

    def _trigger_check_mail(self):
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.emit("check_mail_requested")
        except Exception:
            pass

    def _open_mail_app(self):
        try:
            desk = self._find_desktop()
            if desk is not None:
                desk._hide_flyouts(animated=True)
                def _launch():
                    try:
                        desk.bridge.launch_app("vitre-mail")
                    except Exception:
                        pass
                QTimer.singleShot(180, _launch)
                return
        except Exception:
            pass
        try:
            self.bridge.launch_app("vitre-mail")
            self.hide()
        except Exception:
            pass

    def _on_mail_tray_updated(self, data):
        try:
            unread = data.get("unread", 0) if isinstance(data, dict) else 0
            tip = data.get("tooltip", "Vitre Mail") if isinstance(data, dict) else "Vitre Mail"
            self._ensure_mail_tile(unread, tip)
        except Exception:
            pass

    def retranslate_ui(self, *args):
        try:
            self.lbl_title.setText(_("System Tray"))
            if hasattr(self, "lbl_sub") and self.lbl_sub is not None:
                self.lbl_sub.setText(_("Running in background"))
            self.empty_lbl.setText(_("No running applications"))
            self.gpu_title.setText(_("Graphics Driver"))
            self.gpu_btn.setToolTip(_("Open Graphics Settings"))
            # Update grid tile tooltip if present
            if getattr(self, "_gpu_info", None) is not None and getattr(self, "_gpu_tile", None) is not None:
                try:
                    info = self._gpu_info
                    name = getattr(info, "name", _("Graphics Driver"))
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
        super().paintEvent(event)


class QuickTile(VitreButton):
    long_pressed = Signal()

    def __init__(self, icon_name: str, title: str, subtitle: str, active: bool, theme, parent=None, cols: int = 2):
        self.theme = theme
        self.icon_name = icon_name
        self.title = title
        self.subtitle = subtitle
        self.active = active
        self.cols = cols
        self.icon_lbl = None
        self.title_lbl = None
        self.sub_lbl = None
        super().__init__(text="", parent=parent, variant="primary" if active else "secondary")
        self.set_radius(10.0)
        self.setCursor(QCursor(Qt.PointingHandCursor))

        # Long-press detection setup (450ms hold)
        self._long_press_timer = QTimer(self)
        self._long_press_timer.setSingleShot(True)
        self._long_press_timer.setInterval(450)
        self._long_press_timer.timeout.connect(self._on_long_press_timeout)
        self._press_pos = QPoint()
        self._long_press_triggered = False

        self.icon_lbl = VitreLabel(parent=self)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.title_lbl = VitreText(title, parent=self)
        self.title_lbl.setObjectName("tileTitle")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.sub_lbl = VitreText(subtitle, parent=self)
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

            layout = VitreLayout.horizontal(parent=self, spacing=10, margins=(12, 4, 14, 4))

            self.icon_lbl.setFixedSize(22, 22)
            self.icon_lbl.setStyleSheet("background: transparent; border: none;")
            layout.addWidget(self.icon_lbl)

            self.title_lbl.setMaximumWidth(16777215)
            self.sub_lbl.setMaximumWidth(16777215)
            self.title_lbl.setWordWrap(False)
            self.title_lbl.setStyleSheet("font-size: 12.5px; font-weight: 700; background: transparent; border: none;")
            self.title_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            layout.addWidget(self.title_lbl)

            layout.addStretch(1)

            self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent; border: none;")
            self.sub_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            layout.addWidget(self.sub_lbl)

        elif cols == 3:
            # 3. Kare Modu: Kare biçiminde ızgarada ayarlar
            self.setFixedSize(112, 88)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            layout = VitreLayout.vertical(parent=self, spacing=2, margins=(4, 6, 4, 6))
            layout.setAlignment(Qt.AlignCenter)

            self.icon_lbl.setFixedSize(22, 22)
            self.icon_lbl.setStyleSheet("background: transparent; border: none;")
            layout.addWidget(self.icon_lbl, 0, Qt.AlignCenter)

            self.title_lbl.setFixedWidth(104)
            self.title_lbl.setFixedHeight(18)
            self.title_lbl.setWordWrap(False)
            self.title_lbl.setStyleSheet("font-size: 11px; font-weight: 700; background: transparent; border: none;")
            self.title_lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.title_lbl, 0, Qt.AlignCenter)

            self.sub_lbl.setFixedWidth(104)
            self.sub_lbl.setFixedHeight(15)
            self.sub_lbl.setWordWrap(False)
            self.sub_lbl.setStyleSheet("font-size: 10px; background: transparent; border: none;")
            self.sub_lbl.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.sub_lbl, 0, Qt.AlignCenter)

            if getattr(self, "subtitle", None):
                fm = self.sub_lbl.fontMetrics()
                elided = fm.elidedText(self.subtitle, Qt.ElideRight, 100)
                self.sub_lbl.setText(elided)
                self.sub_lbl.setToolTip(self.subtitle if elided != self.subtitle else "")

        else:
            # 2. Dikdörtgen Modu (Standart 2 sütunlu ızgara)
            self.setFixedSize(170, 50)
            self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

            layout = VitreLayout.horizontal(parent=self, spacing=8, margins=(10, 4, 10, 4))

            self.icon_lbl.setFixedSize(20, 20)
            self.icon_lbl.setStyleSheet("background: transparent; border: none;")
            layout.addWidget(self.icon_lbl)

            txt_box = VitreLayout.vertical(spacing=1)
            txt_box.setAlignment(Qt.AlignVCenter)

            self.title_lbl.setMaximumWidth(16777215)
            self.sub_lbl.setMaximumWidth(16777215)
            self.title_lbl.setWordWrap(False)
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; background: transparent; border: none;")
            self.title_lbl.setAlignment(Qt.AlignLeft)
            txt_box.addWidget(self.title_lbl)

            self.sub_lbl.setStyleSheet("font-size: 11px; background: transparent; border: none;")
            self.sub_lbl.setAlignment(Qt.AlignLeft)
            txt_box.addWidget(self.sub_lbl)

            layout.addLayout(txt_box)

        self._apply_style()

    def _refresh_icon(self):
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        default_col = getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff"))
        icon_color = "#ffffff" if self.active else default_col
        size = 22 if self.cols == 3 else 20
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap(self.icon_name, icon_color, size, fixed=True))

    def set_icon(self, icon_name: str):
        if getattr(self, "icon_name", None) != icon_name:
            self.icon_name = icon_name
            self._refresh_icon()

    def set_active(self, active: bool, subtitle: str = None):
        self.active = active
        self.variant = "primary" if active else "secondary"
        self.set_radius(10.0)
        if subtitle is not None:
            self.subtitle = subtitle
            if self.cols == 3:
                fm = self.sub_lbl.fontMetrics()
                elided = fm.elidedText(subtitle, Qt.ElideRight, 100)
                self.sub_lbl.setText(elided)
                self.sub_lbl.setToolTip(subtitle if elided != subtitle else "")
            else:
                self.sub_lbl.setText(subtitle)
                self.sub_lbl.setToolTip("")
        self._refresh_icon()
        self._apply_style()

    def apply_palette(self, pal: VitrePalette):
        self._palette = pal
        if not hasattr(self, "active") or getattr(self, "icon_lbl", None) is None:
            return
        self._refresh_icon()
        self._apply_style()

    def update_theme(self):
        self.apply_palette(VitreTheme.current())

    def _apply_style(self):
        self.setObjectName("quickTileActive" if self.active else "quickTile")
        self.variant = "primary" if self.active else "secondary"
        self.set_radius(10.0)
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        if self.active:
            title_col = "#ffffff"
            sub_col = "rgba(255, 255, 255, 0.90)"
        else:
            title_col = getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff"))
            sub_col = getattr(pal, "text_secondary", getattr(self.theme, "text_secondary", "#94a3b8"))
        if self.title_lbl is not None:
            self.title_lbl.setStyleSheet(f"background: transparent; border: none; color: {title_col}; font-weight: 700;")
        if self.sub_lbl is not None:
            self.sub_lbl.setStyleSheet(f"background: transparent; border: none; color: {sub_col};")
        self.style().unpolish(self)
        self.style().polish(self)
        for w in (getattr(self, "title_lbl", None), getattr(self, "sub_lbl", None), getattr(self, "icon_lbl", None)):
            if w is not None:
                w.style().unpolish(w)
                w.style().polish(w)
        self.update()

    def _has_long_press_listener(self) -> bool:
        if getattr(self, "_force_long_press", False):
            return True
        try:
            mo = self.metaObject()
            idx = mo.indexOfSignal("long_pressed()")
            if idx >= 0 and self.isSignalConnected(mo.method(idx)):
                return True
        except Exception:
            pass
        return False

    def _on_long_press_timeout(self):
        self._long_press_triggered = True
        self.setDown(False)
        try:
            from src.vitre_shell.services.audio import audio_service
            audio_service.play_sound("click")
        except Exception:
            pass
        self.long_pressed.emit()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self._has_long_press_listener():
            self._long_press_triggered = False
            self._press_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            self._long_press_timer.start(450)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._long_press_timer.isActive():
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._press_pos).manhattanLength() > 10:
                self._long_press_timer.stop()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._long_press_timer.isActive():
            self._long_press_timer.stop()
        if self._long_press_triggered:
            self._long_press_triggered = False
            self.setDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        if self._long_press_timer.isActive():
            self._long_press_timer.stop()
        super().leaveEvent(event)



class QuickSettingsSubPage(QWidget):
    """Base class for Quick Settings drill-down sub-pages with header, back button and toggle."""
    back_requested = Signal()

    def __init__(self, title: str, theme, parent=None, has_refresh: bool = False):
        super().__init__(parent)
        self.theme = theme
        self.title_text = title
        self.has_refresh = has_refresh

        c_text = getattr(theme, "text", "#ffffff")
        c_border = getattr(theme, "border", "rgba(255, 255, 255, 0.12)")

        layout = VitreLayout.vertical(parent=self, spacing=8, margins=0)

        # Header bar
        header = VitreLayout.horizontal(spacing=8, margins=(4, 2, 4, 2))

        # Back button
        self.btn_back = VitreButton(variant="ghost", size="icon", parent=self)
        self.btn_back.setObjectName("subpageBackBtn")
        self.btn_back.setFixedSize(30, 30)
        self.btn_back.setCursor(Qt.PointingHandCursor)
        self.btn_back.setIcon(SvgIconHelper.icon("arrow_left", c_text, 16))
        self.btn_back.setIconSize(QSize(16, 16))
        self.btn_back.setToolTip(_("Back"))
        self.btn_back.clicked.connect(self.back_requested.emit)
        header.addWidget(self.btn_back)

        # Title
        self.lbl_title = VitreText(title, parent=self)
        self.lbl_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        header.addWidget(self.lbl_title)

        header.addStretch(1)

        # Refresh button (for Wi-Fi / BT)
        if has_refresh:
            self.btn_refresh = VitreButton(variant="ghost", size="icon", parent=self)
            self.btn_refresh.setObjectName("subpageRefreshBtn")
            self.btn_refresh.setFixedSize(30, 30)
            self.btn_refresh.setCursor(Qt.PointingHandCursor)
            self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", c_text, 14))
            self.btn_refresh.setIconSize(QSize(14, 14))
            self.btn_refresh.setToolTip(_("Refresh"))
            header.addWidget(self.btn_refresh)
        else:
            self.btn_refresh = None

        # On / Off Toggle switch (VitreSwitch)
        self.toggle = ToggleSwitch(checked=False, parent=self, theme=theme)
        header.addWidget(self.toggle)

        layout.addLayout(header)

        # Divider line
        self.div = VitreCard(parent=self)
        self.div.setFixedHeight(1)
        self.div.setStyleSheet(f"background: {c_border}; margin-top: 2px; margin-bottom: 2px;")
        layout.addWidget(self.div)

        # Scroll Area for page content
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background: transparent; QLabel { background: transparent; border: none; }")
        self.content_layout = VitreLayout.vertical(parent=self.content_widget, spacing=8, margins=(2, 4, 2, 4))

        self.scroll.setWidget(self.content_widget)
        layout.addWidget(self.scroll, 1)

        self.setStyleSheet("QLabel { background: transparent; border: none; }")

    def apply_palette(self, pal: VitrePalette):
        self._palette = pal
        c_text = getattr(pal, "text_primary", getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff")))
        c_border = getattr(pal, "border", getattr(self.theme, "border", "rgba(255, 255, 255, 0.12)"))
        self.lbl_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "btn_back") and self.btn_back:
            self.btn_back.setIcon(SvgIconHelper.icon("arrow_left", c_text, 16))
            if hasattr(self.btn_back, "apply_palette"):
                self.btn_back.apply_palette(pal)
        if hasattr(self, "btn_refresh") and self.btn_refresh:
            self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", c_text, 14))
            if hasattr(self.btn_refresh, "apply_palette"):
                self.btn_refresh.apply_palette(pal)
        if hasattr(self, "toggle") and self.toggle and hasattr(self.toggle, "apply_palette"):
            self.toggle.apply_palette(pal)
        if hasattr(self, "div") and self.div:
            self.div.setStyleSheet(f"background: {c_border}; margin-top: 2px; margin-bottom: 2px;")
        self.update()

    def update_theme(self, theme):
        self.theme = theme
        self.apply_palette(VitreTheme.current())


class _WifiSpinner(QWidget):
    """Smooth rotating circular arc indicator shown while connecting to a Wi-Fi network."""

    def __init__(self, size: int = 18, parent=None):
        super().__init__(parent)
        self._size = int(size)
        self._angle = 0
        self._spinning = False
        self._accent_color = QColor("#38bdf8")
        self._track_color = QColor(255, 255, 255, 45)
        self.setFixedSize(self._size, self._size)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setStyleSheet("background: transparent; border: none;")

        self._timer = QTimer(self)
        self._timer.setInterval(20)
        self._timer.timeout.connect(self._on_tick)

    def _on_tick(self):
        self._angle = (self._angle + 10) % 360
        self.update()

    def start(self):
        if not self._spinning:
            self._spinning = True
            self._timer.start()
            self.update()

    def stop(self):
        self._spinning = False
        if self._timer.isActive():
            self._timer.stop()
        self.update()

    def is_spinning(self) -> bool:
        return self._spinning

    def set_colors(self, accent: str, is_dark: bool = True):
        self._accent_color = Colors.to_qcolor(accent or "#38bdf8")
        self._track_color = QColor(255, 255, 255, 45) if is_dark else QColor(0, 0, 0, 32)
        self.update()

    def hideEvent(self, event):
        if self._timer.isActive():
            self._timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self._spinning and not self._timer.isActive():
            self._timer.start()

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pad = 2.2
        arc_rect = QRectF(pad, pad, self.width() - 2 * pad, self.height() - 2 * pad)

        track_pen = QPen(self._track_color, 2.0)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawEllipse(arc_rect)

        arc_pen = QPen(self._accent_color, 2.2)
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arc_pen)
        # Qt angles are in 1/16th degrees; negative span rotates clockwise cleanly
        start_angle = int((90 - self._angle) * 16)
        span_angle = int(-240 * 16)
        painter.drawArc(arc_rect, start_angle, span_angle)


def _is_open_security(security: str) -> bool:
    sec = str(security or "").strip().lower()
    return sec in ("", "--", "none", "open", "açık")


class _WifiNetworkRow(VitreCard):
    """Interactive Wi-Fi network row supporting inline password entry, spinner, and connected feedback."""

    expand_requested = Signal(str)
    collapse_requested = Signal(str)
    connect_submitted = Signal(str, str)
    draft_changed = Signal(str, str)

    def __init__(self, net: Dict[str, Any], theme, parent=None):
        super().__init__(parent=parent, hoverable=True, variant="default", radius=10.0)
        self.setObjectName("wifiRowCard")
        self.theme = theme
        self.ssid = str(net.get("ssid", ""))
        self.signal = int(net.get("signal", 50))
        self.security = str(net.get("security", "WPA2"))
        self.band = str(net.get("band", "5 GHz"))
        self.is_open = _is_open_security(self.security)
        self.is_saved = bool(net.get("saved", False))

        self._expanded = False
        self._connecting = False
        self._connected_feedback = False
        self._error_msg = ""
        self._pwd_visible = False

        root = VitreLayout.vertical(parent=self, spacing=8, margins=(10, 8, 10, 8))

        # Top header row
        self.header_widget = QWidget(self)
        self.header_widget.setStyleSheet("background: transparent; border: none;")
        rl = VitreLayout.horizontal(parent=self.header_widget, spacing=8, margins=0)

        self.icon = VitreLabel(parent=self.header_widget)
        self.icon.setStyleSheet("background: transparent; border: none;")
        self.icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        rl.addWidget(self.icon)

        info_col = VitreLayout.vertical(spacing=2)
        title_row = VitreLayout.horizontal(spacing=5, margins=0)
        self.lbl_name = VitreText(self.ssid, parent=self.header_widget)
        self.lbl_name.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        title_row.addWidget(self.lbl_name)

        self.lock_icon = VitreLabel(parent=self.header_widget)
        self.lock_icon.setStyleSheet("background: transparent; border: none;")
        self.lock_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        if self.is_open:
            self.lock_icon.hide()
        title_row.addWidget(self.lock_icon)
        title_row.addStretch(1)
        info_col.addLayout(title_row)

        self.lbl_sub = VitreText("", parent=self.header_widget)
        self.lbl_sub.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        info_col.addWidget(self.lbl_sub)
        rl.addLayout(info_col, 1)

        # Spinning circle animation (shown during connecting)
        self.spinner = _WifiSpinner(size=18, parent=self.header_widget)
        self.spinner.hide()
        rl.addWidget(self.spinner)

        self.lbl_connecting = VitreText(_("Connecting..."), parent=self.header_widget)
        self.lbl_connecting.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.lbl_connecting.hide()
        rl.addWidget(self.lbl_connecting)

        # Connected feedback pill (shown after successful connection before moving to top card)
        self.connected_badge = QWidget(self.header_widget)
        self.connected_badge.setObjectName("wifiConnectedBadge")
        self.connected_badge.setStyleSheet("background: transparent; border: none;")
        cb_lay = VitreLayout.horizontal(parent=self.connected_badge, spacing=4, margins=(6, 2, 6, 2))
        self.connected_check_icon = VitreLabel(parent=self.connected_badge)
        self.connected_check_icon.setStyleSheet("background: transparent; border: none;")
        cb_lay.addWidget(self.connected_check_icon)
        self.lbl_connected_badge = VitreText(_("Connected"), parent=self.connected_badge)
        cb_lay.addWidget(self.lbl_connected_badge)
        self.connected_badge.hide()
        rl.addWidget(self.connected_badge)

        # Connect action button (collapsed state)
        self.btn_conn = VitreButton(_("Connect"), parent=self.header_widget, variant="primary", size="sm")
        self.btn_conn.set_radius(6.0)
        self.btn_conn.setCursor(Qt.PointingHandCursor)
        self.btn_conn.clicked.connect(self._on_connect_btn_clicked)
        rl.addWidget(self.btn_conn)

        root.addWidget(self.header_widget)

        # Expandable inline password panel inside this network card
        self.password_panel = QWidget(self)
        self.password_panel.setObjectName("wifiPasswordPanel")
        self.password_panel.setStyleSheet("QWidget#wifiPasswordPanel { background: transparent; border: none; }")
        pwd_vbox = VitreLayout.vertical(parent=self.password_panel, spacing=6, margins=(0, 2, 0, 0))

        self.txt_password = VitreInput(
            placeholder=_("Enter password..."),
            parent=self.password_panel,
            theme=theme,
            clear_button=False,
        )
        self.txt_password.setObjectName("wifiPasswordInput")
        self.txt_password.setFixedHeight(32)
        self.txt_password.set_radius(7.0)
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_password.set_leading_icon("lock", size=14)
        self._eye_action = self.txt_password.addAction(
            SvgIconHelper.icon("eye", "#94a3b8", 15),
            QLineEdit.ActionPosition.TrailingPosition,
        )
        self._eye_action.setToolTip(_("Show / Hide Password"))
        self._eye_action.triggered.connect(self._toggle_password_visibility)
        self.txt_password.returnPressed.connect(self._on_submit_clicked)
        self.txt_password.textChanged.connect(self._on_password_text_changed)
        self.txt_password.installEventFilter(self)
        pwd_vbox.addWidget(self.txt_password)

        self.lbl_error = VitreText("", parent=self.password_panel, wrap=True)
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setStyleSheet("font-size: 11px; font-weight: 500; color: #ef4444; background: transparent; border: none;")
        self.lbl_error.hide()
        pwd_vbox.addWidget(self.lbl_error)

        btn_row = VitreLayout.horizontal(spacing=6, margins=0)
        btn_row.addStretch(1)

        self.btn_cancel = VitreButton(_("Cancel"), parent=self.password_panel, variant="secondary", size="sm")
        self.btn_cancel.set_radius(6.0)
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(self._on_cancel_clicked)
        btn_row.addWidget(self.btn_cancel)

        self.btn_submit = VitreButton(_("Connect"), parent=self.password_panel, variant="primary", size="sm")
        self.btn_submit.set_radius(6.0)
        self.btn_submit.setCursor(Qt.PointingHandCursor)
        self.btn_submit.clicked.connect(self._on_submit_clicked)
        btn_row.addWidget(self.btn_submit)

        pwd_vbox.addLayout(btn_row)
        self.password_panel.hide()
        root.addWidget(self.password_panel)

        self._refresh_visuals()

    def eventFilter(self, obj, event):
        if obj is self.txt_password and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key_Escape and not self._connecting:
                self._on_cancel_clicked()
                return True
        return super().eventFilter(obj, event)

    def mouseReleaseEvent(self, event):
        if self._hoverable and self._pressed and event.button() == Qt.LeftButton:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            in_pwd_panel = self.password_panel.isVisible() and self.password_panel.geometry().contains(pos)
            self._pressed = False
            self.update()
            if not in_pwd_panel:
                self._on_row_clicked()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _on_row_clicked(self):
        if self._connecting or self._connected_feedback:
            return
        if self.is_open or (self.is_saved and not self._expanded and not self._error_msg):
            self.connect_submitted.emit(self.ssid, "")
        elif self._expanded:
            self.collapse_requested.emit(self.ssid)
        else:
            self.expand_requested.emit(self.ssid)

    def _on_connect_btn_clicked(self):
        if self._connecting or self._connected_feedback:
            return
        if self.is_open or (self.is_saved and not self._expanded and not self._error_msg):
            self.connect_submitted.emit(self.ssid, "")
        else:
            self.expand_requested.emit(self.ssid)

    def _on_cancel_clicked(self):
        if self._connecting:
            return
        self.txt_password.clear()
        self.set_error("")
        self.collapse_requested.emit(self.ssid)

    def _on_submit_clicked(self):
        if self._connecting or self._connected_feedback:
            return
        pwd = self.txt_password.text()
        if not self.is_open and not pwd:
            self.set_error(_("Password cannot be empty."))
            self.txt_password.setFocus()
            return
        self.set_error("")
        self.connect_submitted.emit(self.ssid, pwd)

    def _on_password_text_changed(self, text: str):
        if self._error_msg:
            self.set_error("")
        self.draft_changed.emit(self.ssid, text)

    def _toggle_password_visibility(self):
        self._pwd_visible = not self._pwd_visible
        mode = QLineEdit.EchoMode.Normal if self._pwd_visible else QLineEdit.EchoMode.Password
        self.txt_password.setEchoMode(mode)
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        c_sec = getattr(pal, "text_secondary", "#94a3b8")
        icon_name = "eye_off" if self._pwd_visible else "eye"
        self._eye_action.setIcon(SvgIconHelper.icon(icon_name, c_sec, 15))

    def set_expanded(self, expanded: bool, focus_input: bool = True, draft_text: Optional[str] = None):
        self._expanded = bool(expanded) and not self.is_open
        if draft_text is not None and self.txt_password.text() != draft_text:
            self.txt_password.blockSignals(True)
            self.txt_password.setText(draft_text)
            self.txt_password.blockSignals(False)
        self.password_panel.setVisible(self._expanded)
        self._refresh_visuals()
        if self._expanded and focus_input:
            self.txt_password.setFocus()

    def set_connecting(self, connecting: bool):
        self._connecting = bool(connecting)
        if connecting:
            self._connected_feedback = False
            self.spinner.show()
            self.spinner.start()
            self.lbl_connecting.show()
        else:
            self.spinner.stop()
            self.spinner.hide()
            self.lbl_connecting.hide()
        self.txt_password.setEnabled(not self._connecting)
        self.btn_cancel.setEnabled(not self._connecting)
        self.btn_submit.set_loading(self._connecting)
        self._refresh_visuals()

    def set_connected_feedback(self, connected: bool):
        self._connected_feedback = bool(connected)
        if connected:
            self._connecting = False
            self._expanded = False
            self._error_msg = ""
            self.spinner.stop()
            self.spinner.hide()
            self.lbl_connecting.hide()
            self.password_panel.hide()
            self.lbl_error.hide()
            self.btn_submit.set_loading(False)
            self.connected_badge.show()
        else:
            self.connected_badge.hide()
        self._refresh_visuals()

    def set_error(self, message: str):
        self._error_msg = str(message or "")
        has_err = bool(self._error_msg)
        self.txt_password.set_error(has_err, self._error_msg)
        if has_err:
            self.lbl_error.setText(self._error_msg)
            self.lbl_error.show()
        else:
            self.lbl_error.clear()
            self.lbl_error.hide()
        self._refresh_visuals()

    def update_metadata(self, net: Dict[str, Any]):
        self.signal = int(net.get("signal", self.signal))
        self.security = str(net.get("security", self.security))
        self.band = str(net.get("band", self.band))
        self.is_open = _is_open_security(self.security)
        self.is_saved = bool(net.get("saved", self.is_saved))
        self.lock_icon.setVisible(not self.is_open)
        self._refresh_visuals()

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        if hasattr(self, "lbl_name"):
            self._refresh_visuals()

    def retranslate_ui(self):
        self.btn_conn.setText(_("Connect"))
        self.btn_submit.setText(_("Connect"))
        self.btn_cancel.setText(_("Cancel"))
        self.lbl_connecting.setText(_("Connecting..."))
        self.lbl_connected_badge.setText(_("Connected"))
        self.txt_password.setPlaceholderText(_("Enter password..."))
        self._eye_action.setToolTip(_("Show / Hide Password"))
        self._refresh_visuals()

    def _refresh_visuals(self):
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        is_dark = getattr(pal, "is_dark", True)
        c_text = getattr(pal, "text_primary", getattr(pal, "text_main", "#ffffff"))
        c_sec = getattr(pal, "text_secondary", "#94a3b8")
        c_acc = getattr(pal, "accent_primary", getattr(pal, "accent", "#38bdf8"))
        c_succ = getattr(pal, "success", "#10b981")
        c_err = getattr(pal, "danger", "#ef4444")

        sec_disp = _("Open") if self.is_open else self.security
        self.lbl_name.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {c_text}; background: transparent; border: none;")

        self.spinner.set_colors(c_acc, is_dark=is_dark)
        self.lbl_connecting.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {c_acc}; background: transparent; border: none;")
        self.connected_check_icon.setPixmap(SvgIconHelper.pixmap("check_circle", c_succ, 14, fixed=True))
        self.lbl_connected_badge.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {c_succ}; background: transparent; border: none;")
        self.lock_icon.setPixmap(SvgIconHelper.pixmap("lock", c_sec, 11, fixed=True))
        eye_name = "eye_off" if self._pwd_visible else "eye"
        self._eye_action.setIcon(SvgIconHelper.icon(eye_name, c_sec, 15))

        if self._connected_feedback:
            self.set_variant("success")
            self.icon.setPixmap(SvgIconHelper.pixmap("check_circle", c_succ, 18, fixed=True))
            self.lbl_sub.setText(_("Connected"))
            self.lbl_sub.setStyleSheet(f"font-size: 10.5px; font-weight: 600; color: {c_succ}; background: transparent; border: none;")
            self.btn_conn.hide()
            self.connected_badge.show()
        elif self._connecting:
            self.set_variant("accent")
            self.icon.setPixmap(SvgIconHelper.pixmap("wifi", c_acc, 16, fixed=True))
            self.lbl_sub.setText(_("Connecting..."))
            self.lbl_sub.setStyleSheet(f"font-size: 10.5px; font-weight: 600; color: {c_acc}; background: transparent; border: none;")
            self.btn_conn.hide()
            self.connected_badge.hide()
        elif self._error_msg:
            self.set_variant("danger")
            self.icon.setPixmap(SvgIconHelper.pixmap("wifi", c_err, 16, fixed=True))
            self.lbl_sub.setText(f"{sec_disp} • %{self.signal} • {self.band}")
            self.lbl_sub.setStyleSheet(f"font-size: 10.5px; color: {c_sec}; background: transparent; border: none;")
            self.btn_conn.setVisible(not self._expanded)
            self.connected_badge.hide()
        elif self._expanded:
            self.set_variant("accent")
            self.icon.setPixmap(SvgIconHelper.pixmap("wifi", c_acc, 16, fixed=True))
            self.lbl_sub.setText(f"{sec_disp} • %{self.signal} • {self.band}")
            self.lbl_sub.setStyleSheet(f"font-size: 10.5px; color: {c_sec}; background: transparent; border: none;")
            self.btn_conn.hide()
            self.connected_badge.hide()
        else:
            self.set_variant("default")
            self.icon.setPixmap(SvgIconHelper.pixmap("wifi", c_text, 16, fixed=True))
            self.lbl_sub.setText(f"{sec_disp} • %{self.signal} • {self.band}")
            self.lbl_sub.setStyleSheet(f"font-size: 10.5px; color: {c_sec}; background: transparent; border: none;")
            self.btn_conn.show()
            self.connected_badge.hide()


class WifiSubPage(QuickSettingsSubPage):
    _connect_finished = Signal(str, bool, str)
    _scan_finished = Signal()

    def __init__(self, bridge, theme, flyout):
        super().__init__(_("Wi-Fi"), theme, flyout, has_refresh=True)
        self.bridge = bridge
        self.flyout = flyout
        self._wifi_enabled = True

        self._expanded_ssid: Optional[str] = None
        self._password_draft: str = ""
        self._connecting_ssid: Optional[str] = None
        self._just_connected_ssid: Optional[str] = None
        self._connect_error: str = ""
        self._network_rows: Dict[str, _WifiNetworkRow] = {}
        self._last_wifi_sig = None

        self._connected_transition_timer = QTimer(self)
        self._connected_transition_timer.setSingleShot(True)
        self._connected_transition_timer.timeout.connect(self._on_connected_transition_done)

        self._connect_finished.connect(self._on_connect_finished)
        self._scan_finished.connect(self.refresh_data)

        self.toggle.toggled.connect(self._on_toggle)
        if self.btn_refresh:
            self.btn_refresh.clicked.connect(self._on_refresh)

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        c_text = getattr(self.theme, "text", "#ffffff")
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")
        c_acc = getattr(self.theme, "accent", "#38bdf8")

        # 1. Off state view (Wi-Fi Turned Off)
        self.off_widget = QWidget()
        off_layout = VitreLayout.vertical(parent=self.off_widget, spacing=10, margins=(16, 28, 16, 20))
        off_layout.setAlignment(Qt.AlignCenter)

        self.off_icon = VitreLabel(parent=self.off_widget)
        self.off_icon.setAlignment(Qt.AlignCenter)
        self.off_icon.setStyleSheet("background: transparent; border: none;")
        self.off_icon.setPixmap(SvgIconHelper.pixmap("wifi_off", c_sec, 44, fixed=True))
        off_layout.addWidget(self.off_icon)

        self.off_title = VitreText(_("Wi-Fi Turned Off"), parent=self.off_widget)
        self.off_title.setAlignment(Qt.AlignCenter)
        self.off_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        off_layout.addWidget(self.off_title)

        self.off_desc = VitreText(_("Search for wireless networks and connect automatically"), parent=self.off_widget, wrap=True)
        self.off_desc.setAlignment(Qt.AlignCenter)
        self.off_desc.setWordWrap(True)
        self.off_desc.setStyleSheet(f"font-size: 12px; color: {c_sec}; background: transparent; border: none;")
        off_layout.addWidget(self.off_desc)

        self.content_layout.addWidget(self.off_widget)

        # 2. On state view (Wi-Fi Turned On)
        self.on_widget = QWidget()
        self.on_layout = VitreLayout.vertical(parent=self.on_widget, spacing=10, margins=0)

        # Connected Wi-Fi network card
        self.connected_card = VitreCard(parent=self.on_widget, variant="success", radius=10.0)
        self.connected_card.setObjectName("activeNetCard")
        c_layout = VitreLayout.vertical(parent=self.connected_card, spacing=6, margins=(10, 8, 10, 8))

        self.c_header = VitreText(_("CONNECTED NETWORK"), parent=self.connected_card)
        self.c_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: #10b981; letter-spacing: 0.5px; background: transparent; border: none;")
        c_layout.addWidget(self.c_header)

        c_row = VitreLayout.horizontal(spacing=8)
        self.active_icon = VitreLabel(parent=self.connected_card)
        self.active_icon.setStyleSheet("background: transparent; border: none;")
        self.active_icon.setPixmap(SvgIconHelper.pixmap("wifi", "#10b981", 20, fixed=True))
        c_row.addWidget(self.active_icon)

        text_box = VitreLayout.vertical(spacing=2)
        self.active_ssid_lbl = VitreText("", parent=self.connected_card)
        self.active_ssid_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        self.active_sub_lbl = VitreText("", parent=self.connected_card)
        self.active_sub_lbl.setStyleSheet(f"font-size: 11px; color: #10b981; font-weight: 600; background: transparent; border: none;")
        text_box.addWidget(self.active_ssid_lbl)
        text_box.addWidget(self.active_sub_lbl)
        c_row.addLayout(text_box, 1)

        self.btn_disconnect = VitreButton(_("Disconnect"), parent=self.connected_card, variant="danger", size="sm")
        self.btn_disconnect.set_radius(6.0)
        self.btn_disconnect.setCursor(Qt.PointingHandCursor)
        self.btn_disconnect.clicked.connect(self._on_disconnect)
        c_row.addWidget(self.btn_disconnect)

        c_layout.addLayout(c_row)
        self.on_layout.addWidget(self.connected_card)

        # Available networks section
        self.avail_header = VitreText(_("AVAILABLE NETWORKS"), parent=self.on_widget)
        self.avail_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_sec}; letter-spacing: 0.5px; margin-top: 6px; background: transparent; border: none;")
        self.on_layout.addWidget(self.avail_header)

        self.nets_list_widget = QWidget()
        self.nets_list_layout = VitreLayout.vertical(parent=self.nets_list_widget, spacing=6, margins=0)
        self.on_layout.addWidget(self.nets_list_widget)

        self.content_layout.addWidget(self.on_widget)

        # Spacer pushing Ethernet card to the bottom
        self.content_layout.addStretch(1)

        # 3. Ethernet Connection Card (Positioned at the very bottom, compact spacing)
        self.ethernet_card = VitreCard(parent=self, radius=10.0)
        self.ethernet_card.setObjectName("ethernetCard")
        self.ethernet_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        eth_vbox = VitreLayout.vertical(parent=self.ethernet_card, spacing=2, margins=(10, 8, 10, 8))  # Metin ile ethernet bilgisi arasındaki boşluk minimuma indirildi

        self.eth_header = VitreText(_("WIRED CONNECTION (ETHERNET)"), parent=self.ethernet_card)
        self.eth_header.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {c_acc}; letter-spacing: 0.5px; background: transparent; border: none;")
        eth_vbox.addWidget(self.eth_header)

        eth_row = VitreLayout.horizontal(spacing=10, margins=0)

        self.eth_icon = VitreLabel(parent=self.ethernet_card)
        self.eth_icon.setStyleSheet("background: transparent; border: none;")
        self.eth_icon.setPixmap(SvgIconHelper.pixmap("ethernet", c_acc, 20, fixed=True))
        eth_row.addWidget(self.eth_icon)

        eth_textbox = VitreLayout.vertical(spacing=1, margins=0)
        self.eth_title_lbl = VitreText(_("Ethernet"), parent=self.ethernet_card)
        self.eth_title_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        self.eth_status_lbl = VitreText(_("Connected"), parent=self.ethernet_card)
        self.eth_status_lbl.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        eth_textbox.addWidget(self.eth_title_lbl)
        eth_textbox.addWidget(self.eth_status_lbl)
        eth_row.addLayout(eth_textbox, 1)

        self.eth_toggle = ToggleSwitch(checked=True, parent=self.ethernet_card, theme=self.theme)
        self.eth_toggle.toggled.connect(self._on_eth_toggle)
        eth_row.addWidget(self.eth_toggle)

        eth_vbox.addLayout(eth_row)
        self.content_layout.addWidget(self.ethernet_card, 0)

    def _active_wifi_info(self, network_service) -> tuple:
        wifi_conn = bool(getattr(network_service, "wifi_connected", False)) or (
            network_service.connection_type == "wifi" and bool(network_service.is_connected)
        )
        wifi_ssid = getattr(network_service, "wifi_ssid", "") or (
            network_service.ssid if network_service.connection_type == "wifi" else ""
        )
        if wifi_ssid in ("Kapalı", "Bağlı Değil", "Bağlantı Yok", "Uçak Modu"):
            wifi_ssid = ""
        return wifi_conn and bool(wifi_ssid), wifi_ssid

    def _clear_transient_state(self):
        if self._connected_transition_timer.isActive():
            self._connected_transition_timer.stop()
        self._expanded_ssid = None
        self._password_draft = ""
        self._just_connected_ssid = None
        self._connect_error = ""

    def refresh_data(self):
        from src.vitre_shell.services.network import network_service
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        c_text = getattr(pal, "text_primary", getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff")))
        c_sec = getattr(pal, "text_secondary", getattr(self.theme, "text_secondary", "#94a3b8"))
        c_acc = getattr(pal, "accent_primary", getattr(self.theme, "accent", "#38bdf8"))
        c_succ = getattr(pal, "success", "#10b981")

        # 1. Update Ethernet Card
        if network_service.has_ethernet_hw or network_service.ethernet_device:
            self.ethernet_card.show()
            eth_on = network_service.ethernet_enabled
            eth_conn = network_service.ethernet_connected
            eth_dev = network_service.ethernet_device
            eth_speed = network_service.ethernet_speed
            eth_ip = network_service.ethernet_ip

            dev_title = _("Ethernet") + (f" ({eth_dev})" if eth_dev else "")
            self.eth_title_lbl.setText(dev_title)

            if eth_on and eth_conn:
                parts = [_("Connected")]
                if eth_speed:
                    parts.append(eth_speed)
                if eth_ip:
                    parts.append(eth_ip)
                self.eth_status_lbl.setText(" • ".join(parts))
                self.eth_icon.setPixmap(SvgIconHelper.pixmap("ethernet", c_acc, 22, fixed=True))
            elif eth_on and not eth_conn:
                self.eth_status_lbl.setText(_("Disconnected • Cable unplugged"))
                self.eth_icon.setPixmap(SvgIconHelper.pixmap("ethernet_off", c_sec, 22, fixed=True))
            else:
                self.eth_status_lbl.setText(_("Turned Off"))
                self.eth_icon.setPixmap(SvgIconHelper.pixmap("ethernet_off", c_sec, 22, fixed=True))

            self.eth_toggle.blockSignals(True)
            self.eth_toggle.setChecked(eth_on, animate=False)
            self.eth_toggle.blockSignals(False)
        else:
            self.ethernet_card.hide()

        # 2. Update Wi-Fi Switch & Views
        self._wifi_enabled = network_service.wifi_enabled
        self.toggle.blockSignals(True)
        self.toggle.setChecked(self._wifi_enabled, animate=False)
        self.toggle.blockSignals(False)

        if not self._wifi_enabled:
            self._clear_transient_state()
            self._connecting_ssid = None
            self.off_widget.show()
            self.on_widget.hide()
            return

        self.off_widget.hide()
        self.on_widget.show()

        wifi_conn, wifi_ssid = self._active_wifi_info(network_service)

        # 3. Connected Wi-Fi Card (stay hidden during brief "Connected" row transition for the newly connected SSID)
        show_top_connected = wifi_conn and (wifi_ssid != self._just_connected_ssid)
        if show_top_connected:
            self.connected_card.show()
            self.active_ssid_lbl.setText(wifi_ssid)
            self.active_sub_lbl.setText(f"{_('Connected')} • %{network_service.signal_strength}")
            self.active_icon.setPixmap(SvgIconHelper.pixmap("wifi", c_succ, 20, fixed=True))
            self.btn_disconnect.show()
        else:
            self.connected_card.hide()

        # 4. Available networks list (preserve active inline password / spinner / connected feedback!)
        raw_nets = list(network_service.available_networks or [])
        visible_nets: List[Dict[str, Any]] = []
        for net in raw_nets:
            ssid = net.get("ssid", "")
            if not ssid:
                continue
            if show_top_connected and ssid == wifi_ssid:
                continue
            visible_nets.append(net)

        visible_ssids = [n.get("ssid", "") for n in visible_nets]
        existing_ssids = list(self._network_rows.keys())

        if visible_nets and visible_ssids == existing_ssids and len(existing_ssids) == self.nets_list_layout.count():
            # Update existing rows in-place so password input focus and spinner animation are never interrupted
            for net in visible_nets:
                ssid = net.get("ssid", "")
                row = self._network_rows.get(ssid)
                if row is None:
                    continue
                row.update_metadata(net)
                self._apply_row_state(row, focus_input=False)
            return

        # Rebuild list while preserving transient interaction state
        self._network_rows.clear()
        while self.nets_list_layout.count():
            item = self.nets_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not network_service.has_wifi_hw:
            empty_hw = VitreText(_("No Wi-Fi adapter detected."), align=Qt.AlignCenter, parent=self.nets_list_widget)
            empty_hw.setStyleSheet(f"color: {c_sec}; font-size: 11.5px; padding: 6px 4px; background: transparent; border: none;")
            self.nets_list_layout.addWidget(empty_hw)
        elif not visible_nets:
            empty_nets = VitreText(_("No available Wi-Fi networks found."), align=Qt.AlignCenter, parent=self.nets_list_widget)
            empty_nets.setStyleSheet(f"color: {c_sec}; font-size: 11.5px; padding: 6px 4px; background: transparent; border: none;")
            self.nets_list_layout.addWidget(empty_nets)

        for net in visible_nets:
            ssid = net.get("ssid", "")
            row_card = _WifiNetworkRow(net, self.theme, parent=self.nets_list_widget)
            row_card.expand_requested.connect(self._on_row_expand)
            row_card.collapse_requested.connect(self._on_row_collapse)
            row_card.connect_submitted.connect(self._on_connect)
            row_card.draft_changed.connect(self._on_draft_changed)

            self._apply_row_state(row_card, focus_input=(self._expanded_ssid == ssid))
            self._network_rows[ssid] = row_card
            self.nets_list_layout.addWidget(row_card)

    def _apply_row_state(self, row: _WifiNetworkRow, focus_input: bool = False):
        ssid = row.ssid
        if self._just_connected_ssid == ssid:
            row.set_connected_feedback(True)
        elif self._connecting_ssid == ssid:
            row.set_connected_feedback(False)
            if self._expanded_ssid == ssid:
                row.set_expanded(True, focus_input=False, draft_text=self._password_draft)
            else:
                row.set_expanded(False, focus_input=False)
            row.set_connecting(True)
        elif self._expanded_ssid == ssid:
            row.set_connected_feedback(False)
            row.set_connecting(False)
            row.set_expanded(True, focus_input=focus_input, draft_text=self._password_draft)
            row.set_error(self._connect_error)
        else:
            row.set_connected_feedback(False)
            row.set_connecting(False)
            row.set_expanded(False, focus_input=False)
            row.set_error("")

    def _on_row_expand(self, ssid: str):
        if self._connecting_ssid is not None:
            return
        if self._expanded_ssid != ssid:
            self._password_draft = ""
            self._connect_error = ""
        self._expanded_ssid = ssid
        for row_ssid, row in self._network_rows.items():
            self._apply_row_state(row, focus_input=(row_ssid == ssid))
        target_row = self._network_rows.get(ssid)
        if target_row is not None and hasattr(self, "scroll"):
            QTimer.singleShot(0, lambda r=target_row: self.scroll.ensureWidgetVisible(r, 8, 12))

    def _on_row_collapse(self, ssid: str):
        if self._connecting_ssid is not None:
            return
        if self._expanded_ssid == ssid:
            self._expanded_ssid = None
            self._password_draft = ""
            self._connect_error = ""
        row = self._network_rows.get(ssid)
        if row is not None:
            self._apply_row_state(row, focus_input=False)

    def _on_draft_changed(self, ssid: str, text: str):
        if self._expanded_ssid == ssid:
            self._password_draft = text
            self._connect_error = ""

    def _on_eth_toggle(self, checked):
        from src.vitre_shell.services.network import network_service
        network_service.toggle_ethernet(checked)
        self.refresh_data()

    def _on_toggle(self, checked):
        from src.vitre_shell.services.network import network_service
        self._wifi_enabled = bool(checked)
        if not self._wifi_enabled:
            self._clear_transient_state()
            self._connecting_ssid = None
        self.bridge.toggle_wifi(self._wifi_enabled)
        sub = _("Connecting...") if self._wifi_enabled else _("Off")
        if hasattr(self.flyout, "tile_wifi"):
            self.flyout.tile_wifi.set_active(self._wifi_enabled, sub)
        self.refresh_data()

    def _on_refresh(self):
        from src.vitre_shell.services.network import network_service
        if hasattr(network_service, "scan_wifi_async"):
            network_service.scan_wifi_async(on_done=lambda _res: self._scan_finished.emit())
        else:
            network_service.scan_wifi()
            self.refresh_data()

    def _on_connect(self, ssid: str, password: str = ""):
        from src.vitre_shell.services.network import network_service
        if self._connecting_ssid is not None:
            return
        if self._connected_transition_timer.isActive():
            self._connected_transition_timer.stop()
        self._just_connected_ssid = None
        self._connect_error = ""
        self._connecting_ssid = ssid
        if password:
            self._password_draft = password

        for row_ssid, row in self._network_rows.items():
            self._apply_row_state(row, focus_input=False)

        if hasattr(self.flyout, "tile_wifi"):
            self.flyout.tile_wifi.set_active(True, _("Connecting..."))

        if hasattr(network_service, "connect_wifi_async"):
            network_service.connect_wifi_async(
                ssid,
                password,
                on_done=lambda ok, err, s=ssid: self._connect_finished.emit(s, bool(ok), str(err or "")),
            )
        else:
            ok = bool(network_service.connect_wifi(ssid, password))
            err = "" if ok else getattr(network_service, "last_connect_error", "") or _("Connection failed")
            self._on_connect_finished(ssid, ok, err)

    def _on_connect_finished(self, ssid: str, ok: bool, err: str):
        from src.vitre_shell.services.network import network_service
        self._connecting_ssid = None
        if ok:
            self._expanded_ssid = None
            self._password_draft = ""
            self._connect_error = ""
            self._just_connected_ssid = ssid
            if hasattr(self.flyout, "tile_wifi"):
                self.flyout.tile_wifi.set_active(True, ssid)
            self.refresh_data()
            self._connected_transition_timer.start(1100)
        else:
            err_msg = err or getattr(network_service, "last_connect_error", "") or _("Connection failed")
            row = self._network_rows.get(ssid)
            if row is not None and not row.is_open:
                self._expanded_ssid = ssid
            self._connect_error = err_msg
            if hasattr(self.flyout, "tile_wifi"):
                wifi_conn, wifi_ssid = self._active_wifi_info(network_service)
                self.flyout.tile_wifi.set_active(
                    self._wifi_enabled,
                    wifi_ssid if wifi_conn else _("Disconnected"),
                )
            self.refresh_data()
            target_row = self._network_rows.get(ssid)
            if target_row is not None and not target_row.is_open:
                target_row.txt_password.setFocus()
                target_row.txt_password.selectAll()

    def _on_connected_transition_done(self):
        self._just_connected_ssid = None
        self.refresh_data()

    def _on_disconnect(self):
        from src.vitre_shell.services.network import network_service
        self._clear_transient_state()
        network_service.disconnect_wifi()
        self.refresh_data()

    def reset_transient_state(self):
        """Collapses open password entries when leaving the Wi-Fi page (if not actively connecting)."""
        if self._connecting_ssid is None:
            self._clear_transient_state()
            for row in self._network_rows.values():
                self._apply_row_state(row, focus_input=False)

    def set_state(self, wifi_on: bool, ssid: str):
        from src.vitre_shell.services.network import network_service
        prev_sig = getattr(self, "_last_wifi_sig", None)
        new_sig = (
            bool(wifi_on),
            str(ssid or ""),
            len(network_service.available_networks or []),
            bool(network_service.ethernet_enabled),
            bool(network_service.ethernet_connected),
        )
        self._wifi_enabled = bool(wifi_on)
        self.toggle.blockSignals(True)
        self.toggle.setChecked(self._wifi_enabled, animate=False)
        self.toggle.blockSignals(False)
        if prev_sig != new_sig or not self._network_rows:
            self._last_wifi_sig = new_sig
            self.refresh_data()

    def apply_palette(self, pal: VitrePalette):
        super().apply_palette(pal)
        c_text = getattr(pal, "text_primary", getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff")))
        c_sec = getattr(pal, "text_secondary", getattr(self.theme, "text_secondary", "#94a3b8"))
        c_acc = getattr(pal, "accent_primary", getattr(pal, "accent", getattr(self.theme, "accent", "#38bdf8")))
        c_succ = getattr(pal, "success", "#10b981")
        if hasattr(self, "c_header") and self.c_header:
            self.c_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_succ}; letter-spacing: 0.5px; background: transparent; border: none;")
        if hasattr(self, "connected_card") and hasattr(self.connected_card, "apply_palette"):
            self.connected_card.apply_palette(pal)
        if hasattr(self, "ethernet_card") and hasattr(self.ethernet_card, "apply_palette"):
            self.ethernet_card.apply_palette(pal)
        if hasattr(self, "eth_header") and self.eth_header:
            self.eth_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_acc}; letter-spacing: 0.5px; background: transparent; border: none;")
        if hasattr(self, "eth_title_lbl") and self.eth_title_lbl:
            self.eth_title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "eth_status_lbl") and self.eth_status_lbl:
            self.eth_status_lbl.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "off_icon") and self.off_icon:
            self.off_icon.setPixmap(SvgIconHelper.pixmap("wifi_off", c_sec, 44, fixed=True))
        if hasattr(self, "off_title") and self.off_title:
            self.off_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "off_desc") and self.off_desc:
            self.off_desc.setStyleSheet(f"font-size: 12px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "active_icon") and self.active_icon:
            self.active_icon.setPixmap(SvgIconHelper.pixmap("wifi", c_succ, 20, fixed=True))
        if hasattr(self, "active_ssid_lbl") and self.active_ssid_lbl:
            self.active_ssid_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "active_sub_lbl") and self.active_sub_lbl:
            self.active_sub_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {c_succ}; background: transparent; border: none;")
        if hasattr(self, "avail_header") and self.avail_header:
            self.avail_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_sec}; letter-spacing: 0.5px; margin-top: 6px; background: transparent; border: none;")
        for row in self._network_rows.values():
            if hasattr(row, "apply_palette"):
                row.apply_palette(pal)
        self.refresh_data()

    def retranslate_ui(self):
        self.lbl_title.setText(_("Wi-Fi"))
        if hasattr(self, "c_header") and self.c_header:
            self.c_header.setText(_("CONNECTED NETWORK"))
        if hasattr(self, "eth_header") and self.eth_header:
            self.eth_header.setText(_("WIRED CONNECTION (ETHERNET)"))
        self.btn_back.setToolTip(_("Back"))
        if self.btn_refresh:
            self.btn_refresh.setToolTip(_("Refresh"))
        self.off_title.setText(_("Wi-Fi Turned Off"))
        self.off_desc.setText(_("Search for wireless networks and connect automatically"))
        self.avail_header.setText(_("AVAILABLE NETWORKS"))
        self.btn_disconnect.setText(_("Disconnect"))
        for row in self._network_rows.values():
            row.retranslate_ui()
        self.refresh_data()


class BluetoothSubPage(QuickSettingsSubPage):
    def __init__(self, bridge, theme, flyout):
        super().__init__(_("Bluetooth"), theme, flyout, has_refresh=True)
        self.bridge = bridge
        self.flyout = flyout
        self._bt_enabled = True

        self.toggle.toggled.connect(self._on_toggle)
        if self.btn_refresh:
            self.btn_refresh.clicked.connect(self._on_refresh)

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        c_text = getattr(self.theme, "text", "#ffffff")
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")
        c_acc = getattr(self.theme, "accent", "#38bdf8")

        # Off state
        self.off_widget = QWidget()
        off_layout = VitreLayout.vertical(parent=self.off_widget, spacing=10, margins=(16, 40, 16, 40))
        off_layout.setAlignment(Qt.AlignCenter)

        self.off_icon = VitreLabel(parent=self.off_widget)
        self.off_icon.setAlignment(Qt.AlignCenter)
        self.off_icon.setStyleSheet("background: transparent; border: none;")
        self.off_icon.setPixmap(SvgIconHelper.pixmap("bluetooth_off", c_sec, 44, fixed=True))
        off_layout.addWidget(self.off_icon)

        self.off_title = VitreText(_("Bluetooth Turned Off"), parent=self.off_widget)
        self.off_title.setAlignment(Qt.AlignCenter)
        self.off_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        off_layout.addWidget(self.off_title)

        self.off_desc = VitreText(_("Wireless device pairing, Bluetooth adapter and peripherals"), parent=self.off_widget, wrap=True)
        self.off_desc.setAlignment(Qt.AlignCenter)
        self.off_desc.setWordWrap(True)
        self.off_desc.setStyleSheet(f"font-size: 12px; color: {c_sec}; background: transparent; border: none;")
        off_layout.addWidget(self.off_desc)

        self.content_layout.addWidget(self.off_widget)

        # On state
        self.on_widget = QWidget()
        self.on_layout = VitreLayout.vertical(parent=self.on_widget, spacing=10, margins=0)

        # Paired devices header
        self.paired_header = VitreText(_("Paired Devices"), parent=self.on_widget)
        self.paired_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_acc}; letter-spacing: 0.5px; background: transparent; border: none;")
        self.on_layout.addWidget(self.paired_header)

        self.paired_container = QWidget()
        self.paired_layout = VitreLayout.vertical(parent=self.paired_container, spacing=6, margins=0)
        self.on_layout.addWidget(self.paired_container)

        # Discovered nearby devices header
        self.nearby_header = VitreText(_("Discovered Nearby Devices"), parent=self.on_widget)
        self.nearby_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_sec}; letter-spacing: 0.5px; margin-top: 6px; background: transparent; border: none;")
        self.on_layout.addWidget(self.nearby_header)

        self.nearby_container = QWidget()
        self.nearby_layout = VitreLayout.vertical(parent=self.nearby_container, spacing=6, margins=0)
        self.on_layout.addWidget(self.nearby_container)

        self.on_layout.addStretch(1)
        self.content_layout.addWidget(self.on_widget)

    def refresh_data(self):
        from src.vitre_shell.services.bluetooth import bluetooth_service
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")

        self._bt_enabled = bluetooth_service.is_enabled
        self.toggle.blockSignals(True)
        self.toggle.setChecked(self._bt_enabled, animate=False)
        self.toggle.blockSignals(False)

        if not self._bt_enabled:
            self.off_widget.show()
            self.on_widget.hide()
            return

        self.off_widget.hide()
        self.on_widget.show()

        while self.paired_layout.count():
            it = self.paired_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        while self.nearby_layout.count():
            it = self.nearby_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if not bluetooth_service.has_hardware:
            empty_hw = VitreText(_("No Bluetooth adapter detected."), align=Qt.AlignCenter, parent=self.on_widget)
            empty_hw.setStyleSheet(f"color: {c_sec}; font-size: 11.5px; padding: 4px; background: transparent; border: none;")
            self.paired_layout.addWidget(empty_hw)
            empty_near = VitreText(_("No nearby Bluetooth devices found."), align=Qt.AlignCenter, parent=self.on_widget)
            empty_near.setStyleSheet(f"color: {c_sec}; font-size: 11.5px; padding: 4px; background: transparent; border: none;")
            self.nearby_layout.addWidget(empty_near)
            return

        devs = bluetooth_service.devices
        if not devs:
            empty_lbl = VitreText(_("No paired or saved Bluetooth devices found."), align=Qt.AlignCenter, parent=self.paired_container)
            empty_lbl.setStyleSheet(f"color: {c_sec}; font-size: 11.5px; padding: 4px; background: transparent; border: none;")
            self.paired_layout.addWidget(empty_lbl)
        else:
            for dev in devs:
                card = self._create_device_card(dev, is_paired=True)
                self.paired_layout.addWidget(card)

        nearby = list(bluetooth_service.nearby_devices or [])
        if not nearby:
            empty_near = VitreText(_("No nearby Bluetooth devices found."), align=Qt.AlignCenter, parent=self.on_widget)
            empty_near.setStyleSheet(f"color: {c_sec}; font-size: 11.5px; padding: 4px; background: transparent; border: none;")
            self.nearby_layout.addWidget(empty_near)
        else:
            for dev in nearby:
                card = self._create_device_card(dev, is_paired=False)
                self.nearby_layout.addWidget(card)

    def _create_device_card(self, dev: dict, is_paired: bool) -> VitreCard:
        c_text = getattr(self.theme, "text", "#ffffff")
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")
        c_acc = getattr(self.theme, "accent", "#38bdf8")
        c_acc_hover = getattr(self.theme, "accent_start", c_acc)

        mac = dev.get("mac", "")
        name = dev.get("name", _("Unknown Device"))
        icon_str = dev.get("icon", "📱")
        is_conn = dev.get("connected", False)
        bat = dev.get("battery", None)

        card = VitreCard()
        card.setObjectName("btDevCard")
        card.setStyleSheet("""
            QFrame#btDevCard {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
            }
            QFrame#btDevCard:hover {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.15);
            }
            QLabel {
                background: transparent;
                border: none;
            }
        """)
        cl = VitreLayout.horizontal(parent=card, spacing=8, margins=(10, 8, 10, 8))

        icon_lbl = VitreLabel(icon_str, parent=card)
        icon_lbl.setStyleSheet("font-size: 16px; background: transparent; border: none;")
        cl.addWidget(icon_lbl)

        info_box = VitreLayout.vertical(spacing=2)
        lbl_name = VitreText(name, parent=card)
        lbl_name.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {c_text}; background: transparent; border: none;")

        status_text = _("Connected") if is_conn else _("Disconnected")
        if bat is not None:
            status_text += f" • %{bat}"
        lbl_status = VitreText(status_text, parent=card)
        lbl_status.setStyleSheet(f"font-size: 10.5px; color: {c_acc if is_conn else c_sec}; background: transparent; border: none;")
        info_box.addWidget(lbl_name)
        info_box.addWidget(lbl_status)
        cl.addLayout(info_box, 1)

        btn_action = VitreButton(_("Disconnect") if is_conn else _("Connect"), parent=card, variant="ghost")
        btn_action.setCursor(Qt.PointingHandCursor)
        if is_conn:
            btn_action.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255, 255, 255, 0.08);
                    color: {c_text};
                    border: 1px solid rgba(255, 255, 255, 0.15);
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11px;
                }}
                QPushButton:hover {{
                    background: rgba(239, 68, 68, 0.20);
                    border-color: rgba(239, 68, 68, 0.40);
                    color: #ef4444;
                }}
            """)
            btn_action.clicked.connect(lambda checked=False, m=mac: self._on_disconnect_dev(m))
        else:
            btn_action.setStyleSheet(f"""
                QPushButton {{
                    background: {c_acc};
                    color: #ffffff;
                    border: none;
                    border-radius: 6px;
                    padding: 4px 10px;
                    font-size: 11px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: {c_acc_hover};
                }}
            """)
            btn_action.clicked.connect(lambda checked=False, m=mac: self._on_connect_dev(m))
        cl.addWidget(btn_action)

        return card

    def _on_toggle(self, checked):
        from src.vitre_shell.services.bluetooth import bluetooth_service
        if checked != bluetooth_service.is_enabled:
            self.flyout._toggle_bt()
        self.refresh_data()

    def _on_refresh(self):
        from src.vitre_shell.services.bluetooth import bluetooth_service
        if hasattr(bluetooth_service, "scan_devices_async"):
            bluetooth_service.scan_devices_async(on_done=lambda _res: QTimer.singleShot(0, self.refresh_data))
        else:
            bluetooth_service.scan_devices()
            self.refresh_data()

    def _on_connect_dev(self, mac):
        from src.vitre_shell.services.bluetooth import bluetooth_service
        bluetooth_service.connect_device(mac)
        self.refresh_data()

    def _on_disconnect_dev(self, mac):
        from src.vitre_shell.services.bluetooth import bluetooth_service
        bluetooth_service.disconnect_device(mac)
        self.refresh_data()

    def set_state(self, bt_on: bool):
        self._bt_enabled = bt_on
        self.toggle.blockSignals(True)
        self.toggle.setChecked(bt_on, animate=False)
        self.toggle.blockSignals(False)
        self.refresh_data()

    def apply_palette(self, pal: VitrePalette):
        super().apply_palette(pal)
        c_text = getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff"))
        c_sec = getattr(pal, "text_secondary", getattr(self.theme, "text_secondary", "#94a3b8"))
        c_acc = getattr(pal, "accent_primary", getattr(self.theme, "accent", "#38bdf8"))
        if hasattr(self, "off_icon") and self.off_icon:
            self.off_icon.setPixmap(SvgIconHelper.pixmap("bluetooth_off", c_sec, 44, fixed=True))
        if hasattr(self, "off_title") and self.off_title:
            self.off_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "off_desc") and self.off_desc:
            self.off_desc.setStyleSheet(f"font-size: 12px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "paired_header") and self.paired_header:
            self.paired_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_acc}; letter-spacing: 0.5px; background: transparent; border: none;")
        if hasattr(self, "nearby_header") and self.nearby_header:
            self.nearby_header.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {c_sec}; letter-spacing: 0.5px; margin-top: 6px; background: transparent; border: none;")
        self.refresh_data()

    def retranslate_ui(self):
        self.lbl_title.setText(_("Bluetooth"))
        self.btn_back.setToolTip(_("Back"))
        if self.btn_refresh:
            self.btn_refresh.setToolTip(_("Refresh"))
        self.off_title.setText(_("Bluetooth Turned Off"))
        self.off_desc.setText(_("Wireless device pairing, Bluetooth adapter and peripherals"))
        self.paired_header.setText(_("Paired Devices"))
        self.nearby_header.setText(_("Discovered Nearby Devices"))


class HotspotSubPage(QuickSettingsSubPage):
    def __init__(self, bridge, theme, flyout):
        super().__init__(_("Hotspot"), theme, flyout, has_refresh=False)
        self.bridge = bridge
        self.flyout = flyout
        self._hotspot_on = False

        self.toggle.toggled.connect(self._on_toggle)

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        c_text = getattr(self.theme, "text", "#ffffff")
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")
        c_muted = getattr(self.theme, "text_muted", "#64748b")
        c_acc = getattr(self.theme, "accent", "#38bdf8")
        c_acc_hover = getattr(self.theme, "accent_start", c_acc)

        # 1. Status card
        self.status_card = VitreCard()
        self.status_card.setObjectName("hotspotStatusCard")
        self.status_card.setStyleSheet(f"""
            QFrame#hotspotStatusCard {{
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 10px;
                padding: 10px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        sc_layout = VitreLayout.vertical(parent=self.status_card, spacing=6, margins=(10, 8, 10, 8))

        sc_row = VitreLayout.horizontal(spacing=8)
        self.status_icon = VitreLabel(parent=self.status_card)
        self.status_icon.setStyleSheet("background: transparent; border: none;")
        self.status_icon.setPixmap(SvgIconHelper.pixmap("hotspot", c_acc, 22, fixed=True))
        sc_row.addWidget(self.status_icon)

        status_text_box = VitreLayout.vertical(spacing=2)
        self.status_title = VitreText(_("Mobile Hotspot"), parent=self.status_card)
        self.status_title.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        self.status_sub = VitreText(_("Off"), parent=self.status_card)
        self.status_sub.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        status_text_box.addWidget(self.status_title)
        status_text_box.addWidget(self.status_sub)
        sc_row.addLayout(status_text_box, 1)

        self.status_badge = VitreText("● " + _("Off"), parent=self.status_card)
        self.status_badge.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {c_muted}; background: transparent; border: none;")
        sc_row.addWidget(self.status_badge)
        sc_layout.addLayout(sc_row)

        self.device_count_lbl = VitreText(f"{_('Total Devices')}: 0  •  2.4 GHz / 5 GHz", parent=self.status_card)
        self.device_count_lbl.setStyleSheet(f"font-size: 11px; color: {c_sec}; padding-top: 2px; background: transparent; border: none;")
        sc_layout.addWidget(self.device_count_lbl)

        self.content_layout.addWidget(self.status_card)

        # 2. Configuration card
        self.config_card = VitreCard()
        self.config_card.setObjectName("hotspotConfigCard")
        self.config_card.setStyleSheet(f"""
            QFrame#hotspotConfigCard {{
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 10px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        cc_layout = VitreLayout.vertical(parent=self.config_card, spacing=8, margins=10)

        self.cfg_header = VitreText(_("Configure Hotspot"), parent=self.config_card)
        self.cfg_header.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        cc_layout.addWidget(self.cfg_header)

        # SSID input
        self.lbl_ssid = VitreText(_("Hotspot Name (SSID)"), parent=self.config_card)
        self.lbl_ssid.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        cc_layout.addWidget(self.lbl_ssid)

        self.txt_ssid = VitreInput(parent=self.config_card)
        self.txt_ssid.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(0, 0, 0, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                padding: 5px 8px;
                color: {c_text};
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {c_acc};
            }}
        """)
        cc_layout.addWidget(self.txt_ssid)

        # Password input
        self.lbl_pwd = VitreText(_("Hotspot Password"), parent=self.config_card)
        self.lbl_pwd.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        cc_layout.addWidget(self.lbl_pwd)

        self.txt_pwd = VitreInput(parent=self.config_card, password=True)
        self.txt_pwd.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(0, 0, 0, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                padding: 5px 8px;
                color: {c_text};
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border: 1px solid {c_acc};
            }}
        """)
        cc_layout.addWidget(self.txt_pwd)

        self.lbl_feedback = VitreText("", parent=self.config_card)
        self.lbl_feedback.setStyleSheet("font-size: 11px; color: #ef4444; background: transparent; border: none;")
        self.lbl_feedback.hide()
        cc_layout.addWidget(self.lbl_feedback)

        btn_row = VitreLayout.horizontal()
        btn_row.addStretch(1)
        self.btn_save = VitreButton(_("Save"), parent=self.config_card)
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setStyleSheet(f"""
            QPushButton {{
                background: {c_acc};
                color: #ffffff;
                font-size: 11.5px;
                font-weight: 600;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background: {c_acc_hover};
            }}
        """)
        self.btn_save.clicked.connect(self._on_save_config)
        btn_row.addWidget(self.btn_save)
        cc_layout.addLayout(btn_row)

        self.content_layout.addWidget(self.config_card)
        self.content_layout.addStretch(1)

    def refresh_data(self):
        from src.vitre_shell.services.network import network_service
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")
        c_muted = getattr(self.theme, "text_muted", "#64748b")
        c_acc = getattr(self.theme, "accent", "#38bdf8")

        self._hotspot_on = network_service.hotspot_enabled
        self.toggle.blockSignals(True)
        self.toggle.setChecked(self._hotspot_on, animate=False)
        self.toggle.blockSignals(False)

        if not self.txt_ssid.hasFocus():
            self.txt_ssid.setText(network_service.hotspot_ssid)
        if not self.txt_pwd.hasFocus():
            self.txt_pwd.setText(network_service.hotspot_password)

        if self._hotspot_on:
            self.status_icon.setPixmap(SvgIconHelper.pixmap("hotspot", c_acc, 22, fixed=True))
            self.status_sub.setText(f"{network_service.hotspot_ssid}  •  {_('On')}")
            self.status_badge.setText("● " + _("On"))
            self.status_badge.setStyleSheet("font-size: 11px; font-weight: 600; color: #10b981; background: transparent; border: none;")
            self.device_count_lbl.setText(f"{_('Total Devices')}: 0  •  2.4 GHz / 5 GHz")
        else:
            self.status_icon.setPixmap(SvgIconHelper.pixmap("hotspot", c_sec, 22, fixed=True))
            self.status_sub.setText(_("Off"))
            self.status_badge.setText("● " + _("Off"))
            self.status_badge.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {c_muted}; background: transparent; border: none;")
            self.device_count_lbl.setText(f"{_('Total Devices')}: 0  •  WPA2-Personal")

    def _on_toggle(self, checked):
        from src.vitre_shell.services.network import network_service
        if checked != network_service.hotspot_enabled:
            self.flyout._toggle_hotspot()
        self.refresh_data()

    def _on_save_config(self):
        s = self.txt_ssid.text().strip()
        p = self.txt_pwd.text().strip()
        if len(p) < 8:
            self.lbl_feedback.setText(_("Password must be at least 8 characters"))
            self.lbl_feedback.setStyleSheet("font-size: 11px; color: #ef4444; background: transparent; border: none;")
            self.lbl_feedback.show()
            return
        if hasattr(self.bridge, "set_hotspot_config"):
            self.bridge.set_hotspot_config(s, p)
        else:
            from src.vitre_shell.services.network import network_service
            network_service.set_hotspot_config(s, p)
        self.lbl_feedback.setText(_("Saved!"))
        self.lbl_feedback.setStyleSheet("font-size: 11px; color: #10b981; background: transparent; border: none;")
        self.lbl_feedback.show()
        QTimer.singleShot(2500, self.lbl_feedback.hide)
        self.refresh_data()

    def set_state(self, hotspot_on: bool, ssid: str, password: str = ""):
        self._hotspot_on = hotspot_on
        self.toggle.blockSignals(True)
        self.toggle.setChecked(hotspot_on, animate=False)
        self.toggle.blockSignals(False)
        if ssid and not self.txt_ssid.hasFocus():
            self.txt_ssid.setText(ssid)
        if password and not self.txt_pwd.hasFocus():
            self.txt_pwd.setText(password)
        self.refresh_data()

    def apply_palette(self, pal: VitrePalette):
        super().apply_palette(pal)
        c_text = getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff"))
        c_sec = getattr(pal, "text_secondary", getattr(self.theme, "text_secondary", "#94a3b8"))
        c_muted = getattr(pal, "text_muted", getattr(self.theme, "text_muted", "#64748b"))
        c_acc = getattr(pal, "accent_primary", getattr(self.theme, "accent", "#38bdf8"))
        if hasattr(self, "status_icon") and self.status_icon:
            self.status_icon.setPixmap(SvgIconHelper.pixmap("hotspot", c_acc if getattr(self, "_hotspot_on", False) else c_sec, 22, fixed=True))
        if hasattr(self, "status_title") and self.status_title:
            self.status_title.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "status_sub") and self.status_sub:
            self.status_sub.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "device_count_lbl") and self.device_count_lbl:
            self.device_count_lbl.setStyleSheet(f"font-size: 11px; color: {c_sec}; padding-top: 2px; background: transparent; border: none;")
        if hasattr(self, "cfg_header") and self.cfg_header:
            self.cfg_header.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "lbl_ssid") and self.lbl_ssid:
            self.lbl_ssid.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "lbl_pwd") and self.lbl_pwd:
            self.lbl_pwd.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        self.refresh_data()

    def retranslate_ui(self):
        self.lbl_title.setText(_("Hotspot"))
        self.btn_back.setToolTip(_("Back"))
        self.status_title.setText(_("Mobile Hotspot"))
        self.cfg_header.setText(_("Configure Hotspot"))
        self.lbl_ssid.setText(_("Hotspot Name (SSID)"))
        self.lbl_pwd.setText(_("Hotspot Password"))
        self.btn_save.setText(_("Save"))


class MirrorSubPage(QuickSettingsSubPage):
    def __init__(self, bridge, theme, flyout):
        super().__init__(_("Screen Mirroring"), theme, flyout, has_refresh=False)
        self.bridge = bridge
        self.flyout = flyout
        self._mirror_on = False

        self.toggle.toggled.connect(self._on_toggle)

        self._build_ui()
        self.refresh_data()

    def _build_ui(self):
        c_text = getattr(self.theme, "text", "#ffffff")
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")
        c_muted = getattr(self.theme, "text_muted", "#64748b")
        c_acc = getattr(self.theme, "accent", "#38bdf8")
        c_acc_hover = getattr(self.theme, "accent_start", c_acc)

        # 1. Status card
        self.status_card = VitreCard()
        self.status_card.setObjectName("mirrorStatusCard")
        self.status_card.setStyleSheet(f"""
            QFrame#mirrorStatusCard {{
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 10px;
                padding: 10px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        sc_layout = VitreLayout.vertical(parent=self.status_card, spacing=6, margins=(10, 8, 10, 8))

        sc_row = VitreLayout.horizontal(spacing=8)
        self.status_icon = VitreLabel(parent=self.status_card)
        self.status_icon.setStyleSheet("background: transparent; border: none;")
        self.status_icon.setPixmap(SvgIconHelper.pixmap("screen_mirror", c_acc, 22, fixed=True))
        sc_row.addWidget(self.status_icon)

        text_box = VitreLayout.vertical(spacing=2)
        self.status_title = VitreText(_("Screen Mirroring"), parent=self.status_card)
        self.status_title.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        self.status_sub = VitreText(_("Off"), parent=self.status_card)
        self.status_sub.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        text_box.addWidget(self.status_title)
        text_box.addWidget(self.status_sub)
        sc_row.addLayout(text_box, 1)

        self.status_badge = VitreText("● " + _("Off"), parent=self.status_card)
        self.status_badge.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {c_muted}; background: transparent; border: none;")
        sc_row.addWidget(self.status_badge)
        sc_layout.addLayout(sc_row)

        self.content_layout.addWidget(self.status_card)

        # Broadcast Stream Details card
        self.stream_card = VitreCard()
        self.stream_card.setObjectName("streamCard")
        self.stream_card.setStyleSheet(f"""
            QFrame#streamCard {{
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 10px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        stream_layout = VitreLayout.vertical(parent=self.stream_card, spacing=8, margins=10)

        self.lbl_url_title = VitreText(_("Name broadcasted to other devices"), parent=self.stream_card)
        self.lbl_url_title.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        stream_layout.addWidget(self.lbl_url_title)

        url_row = VitreLayout.horizontal(spacing=6)
        self.txt_url = VitreInput("http://artan-desktop.local:8080", parent=self.stream_card)
        self.txt_url.setReadOnly(True)
        self.txt_url.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(0, 0, 0, 0.20);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                padding: 5px 8px;
                color: {c_text};
                font-size: 11.5px;
            }}
        """)
        url_row.addWidget(self.txt_url, 1)

        self.btn_copy = VitreButton(_("Copy Output"), parent=self.stream_card, variant="ghost")
        self.btn_copy.setCursor(Qt.PointingHandCursor)
        self.btn_copy.setStyleSheet(f"""
            QPushButton {{
                background: rgba(255, 255, 255, 0.08);
                color: {c_text};
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: rgba(255, 255, 255, 0.16);
            }}
        """)
        self.btn_copy.clicked.connect(self._on_copy_url)
        url_row.addWidget(self.btn_copy)

        self.btn_open = VitreButton(_("Open in Browser"), parent=self.stream_card)
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.btn_open.setStyleSheet(f"""
            QPushButton {{
                background: {c_acc};
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {c_acc_hover};
            }}
        """)
        self.btn_open.clicked.connect(self._on_open_browser)
        url_row.addWidget(self.btn_open)

        stream_layout.addLayout(url_row)

        self.stream_info = VitreText("MJPEG / WebRTC • 30 FPS • 1920x1080", parent=self.stream_card)
        self.stream_info.setStyleSheet(f"font-size: 10.5px; color: {c_sec}; background: transparent; border: none;")
        stream_layout.addWidget(self.stream_info)

        self.content_layout.addWidget(self.stream_card)

        # Receivers card
        self.receivers_card = VitreCard()
        self.receivers_card.setObjectName("receiversCard")
        self.receivers_card.setStyleSheet(f"""
            QFrame#receiversCard {{
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 10px;
                padding: 10px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
        """)
        rec_layout = VitreLayout.vertical(parent=self.receivers_card, spacing=6, margins=10)
        self.rec_header = VitreText(_("Other Devices"), parent=self.receivers_card)
        self.rec_header.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {c_sec}; letter-spacing: 0.5px; background: transparent; border: none;")
        rec_layout.addWidget(self.rec_header)

        from src.vitre_shell.services.mirror_service import mirror_service as _ms
        raw_rec = getattr(_ms, "discovered_receivers", None)
        receivers = list(raw_rec) if isinstance(raw_rec, (list, tuple)) else []
        if not receivers:
            self.rec_empty_lbl = VitreText(
                _("No wireless display receivers detected on the local network."),
                parent=self.receivers_card,
            )
            self.rec_empty_lbl.setWordWrap(True)
            self.rec_empty_lbl.setStyleSheet(
                f"font-size: 11.5px; color: {c_sec}; background: transparent; border: none; padding: 6px 2px;"
            )
            rec_layout.addWidget(self.rec_empty_lbl)
        for name, proto, ic in receivers:
            r_row = VitreCard(parent=self.receivers_card)
            r_row.setObjectName("mirrorDevCard")
            r_row.setStyleSheet("""
                QFrame#mirrorDevCard {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid rgba(255, 255, 255, 0.06);
                    border-radius: 6px;
                }
                QFrame#mirrorDevCard:hover {
                    background: rgba(255, 255, 255, 0.07);
                }
                QLabel {
                    background: transparent;
                    border: none;
                }
            """)
            rl = VitreLayout.horizontal(parent=r_row, spacing=8, margins=(8, 6, 8, 6))

            ricon = VitreLabel(parent=r_row)
            ricon.setStyleSheet("background: transparent; border: none;")
            ricon.setPixmap(SvgIconHelper.pixmap(ic, c_text, 16, fixed=True))
            rl.addWidget(ricon)

            r_info = VitreLayout.vertical(spacing=1)
            r_info.setSpacing(1)
            r_lbl = VitreText(name, parent=r_row)
            r_lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {c_text}; background: transparent; border: none;")
            r_sub = VitreText(proto, parent=r_row)
            r_sub.setStyleSheet(f"font-size: 10px; color: {c_sec}; background: transparent; border: none;")
            r_info.addWidget(r_lbl)
            r_info.addWidget(r_sub)
            rl.addLayout(r_info, 1)

            btn_cast = VitreButton(_("Connect"), parent=r_row, variant="ghost")
            btn_cast.setCursor(Qt.PointingHandCursor)
            btn_cast.setStyleSheet(f"""
                QPushButton {{
                    background: {c_acc};
                    color: #ffffff;
                    border: none;
                    border-radius: 5px;
                    padding: 3px 8px;
                    font-size: 10.5px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: {c_acc_hover};
                }}
            """)
            def _on_cast(btn=btn_cast, n=name):
                from src.vitre_shell.services.mirror_service import mirror_service
                if btn.text() == _("Connect"):
                    if not mirror_service.is_active:
                        self.flyout._toggle_mirror(force_state=True)
                    btn.setText(_("Connected"))
                    btn.setStyleSheet("background: #10b981; color: #ffffff; border-radius: 5px; padding: 3px 8px; font-size: 10.5px;")
                    try:
                        from src.vitre_shell.services.notifications import notification_service
                        notification_service.notify(
                            app_name="ArtanOS",
                            summary=_("Screen Mirroring"),
                            body=f"{n} " + _("connected to stream."),
                            icon="screen_mirror",
                            timeout_ms=3000,
                            is_setting_change=False,
                        )
                    except Exception:
                        pass
                else:
                    btn.setText(_("Connect"))
                    btn.setStyleSheet(f"background: {c_acc}; color: #ffffff; border-radius: 5px; padding: 3px 8px; font-size: 10.5px;")
            btn_cast.clicked.connect(_on_cast)
            rl.addWidget(btn_cast)

            rec_layout.addWidget(r_row)

        self.content_layout.addWidget(self.receivers_card)
        self.content_layout.addStretch(1)

    def refresh_data(self):
        c_sec = getattr(self.theme, "text_secondary", "#94a3b8")
        c_muted = getattr(self.theme, "text_muted", "#64748b")
        c_acc = getattr(self.theme, "accent", "#38bdf8")

        from src.vitre_shell.services.mirror_service import mirror_service
        self._mirror_on = mirror_service.is_active or getattr(self.flyout, "_mirror_enabled", False)
        url = mirror_service.stream_url
        if url:
            self.txt_url.setText(url)
        elif not self.txt_url.text():
            self.txt_url.setText(f"http://{mirror_service.local_ip}:8080")

        self.toggle.blockSignals(True)
        self.toggle.setChecked(self._mirror_on, animate=False)
        self.toggle.blockSignals(False)

        if self._mirror_on:
            self.status_icon.setPixmap(SvgIconHelper.pixmap("screen_mirror", c_acc, 22, fixed=True))
            display_url = mirror_service.stream_url or self.txt_url.text()
            self.status_sub.setText(display_url)
            client_count = mirror_service.client_count
            if client_count > 0:
                self.status_badge.setText(f"● {client_count} " + _("Connected"))
            else:
                self.status_badge.setText("● " + _("On"))
            self.status_badge.setStyleSheet("font-size: 11px; font-weight: 600; color: #10b981; background: transparent; border: none;")
            self.stream_card.show()
            self.receivers_card.show()
            res = mirror_service.resolution
            self.stream_info.setText(f"MJPEG / WebRTC • 30 FPS • {res}")
        else:
            self.status_icon.setPixmap(SvgIconHelper.pixmap("screen_mirror", c_sec, 22, fixed=True))
            self.status_sub.setText(_("Off"))
            self.status_badge.setText("● " + _("Off"))
            self.status_badge.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {c_muted}; background: transparent; border: none;")
            self.stream_card.hide()
            self.receivers_card.show()

    def _on_toggle(self, checked):
        from src.vitre_shell.services.mirror_service import mirror_service
        if checked != mirror_service.is_active:
            self.flyout._toggle_mirror(force_state=checked)
        self.refresh_data()

    def _on_copy_url(self):
        try:
            QApplication.clipboard().setText(self.txt_url.text())
            orig = self.btn_copy.text()
            self.btn_copy.setText(_("Copied!"))
            QTimer.singleShot(1500, lambda: self.btn_copy.setText(orig))
        except Exception:
            pass

    def _on_open_browser(self):
        try:
            import webbrowser
            url = self.txt_url.text()
            if url:
                webbrowser.open(url)
        except Exception:
            pass

    def set_state(self, mirror_on: bool, url: str = ""):
        self._mirror_on = mirror_on
        if url:
            self.txt_url.setText(url)
        self.toggle.blockSignals(True)
        self.toggle.setChecked(mirror_on, animate=False)
        self.toggle.blockSignals(False)
        self.refresh_data()

    def apply_palette(self, pal: VitrePalette):
        super().apply_palette(pal)
        c_text = getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff"))
        c_sec = getattr(pal, "text_secondary", getattr(self.theme, "text_secondary", "#94a3b8"))
        c_muted = getattr(pal, "text_muted", getattr(self.theme, "text_muted", "#64748b"))
        c_acc = getattr(pal, "accent_primary", getattr(self.theme, "accent", "#38bdf8"))
        if hasattr(self, "status_icon") and self.status_icon:
            self.status_icon.setPixmap(SvgIconHelper.pixmap("screen_mirror", c_acc if getattr(self, "_mirror_on", False) else c_sec, 22, fixed=True))
        if hasattr(self, "status_title") and self.status_title:
            self.status_title.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {c_text}; background: transparent; border: none;")
        if hasattr(self, "status_sub") and self.status_sub:
            self.status_sub.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "lbl_url_title") and self.lbl_url_title:
            self.lbl_url_title.setStyleSheet(f"font-size: 11px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "stream_info") and self.stream_info:
            self.stream_info.setStyleSheet(f"font-size: 10.5px; color: {c_sec}; background: transparent; border: none;")
        if hasattr(self, "rec_header") and self.rec_header:
            self.rec_header.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {c_sec}; letter-spacing: 0.5px; background: transparent; border: none;")
        self.refresh_data()

    def retranslate_ui(self):
        self.lbl_title.setText(_("Screen Mirroring"))
        self.btn_back.setToolTip(_("Back"))
        self.status_title.setText(_("Screen Mirroring"))
        self.lbl_url_title.setText(_("Name broadcasted to other devices"))
        self.rec_header.setText(_("Other Devices"))
        if hasattr(self, "btn_open"):
            self.btn_open.setText(_("Open in Browser"))
        if hasattr(self, "btn_copy"):
            self.btn_copy.setText(_("Copy Output"))


class QuickSettingsFlyout(VitreSurface):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(theme=theme, radius=getattr(theme, "radius_lg", 16), parent=parent, id="quickSettingsPanel")
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("quickSettingsPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(380)
        self.setFixedHeight(460)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = VitreLayout.vertical(parent=self, spacing=10, margins=(14, 12, 14, 12))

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
        container_vbox = VitreLayout.vertical(parent=self.tiles_container, spacing=0, margins=0)
        self.top_spacer = container_vbox.addStretch(1)

        self.grid_widget = QWidget()
        self.grid_widget.setObjectName("gridWidget")
        self.grid_widget.setStyleSheet("QWidget#gridWidget { background: transparent; }")
        self.grid = VitreLayout.grid(parent=self.grid_widget, spacing=8, margins=0)
        container_vbox.addWidget(self.grid_widget, 0)

        self.scroll.setWidget(self.tiles_container)

        # Initialize the 10 quick tiles
        self.tile_wifi = QuickTile("wifi", _("Wi-Fi"), _("Off"), False, theme, self)
        self.tile_wifi.clicked.connect(lambda: self.show_subpage("wifi"))
        self.tile_wifi.long_pressed.connect(self._toggle_wifi)

        self.tile_bt = QuickTile("bluetooth", _("Bluetooth"), _("Off"), False, theme, self)
        self.tile_bt.clicked.connect(lambda: self.show_subpage("bt"))
        self.tile_bt.long_pressed.connect(self._toggle_bt)

        self.tile_airplane = QuickTile("airplane", _("Airplane Mode"), _("Off"), False, theme, self)
        self.tile_airplane.clicked.connect(self._toggle_airplane)

        from src.vitre_shell.services.brightness import brightness_service
        is_night = getattr(brightness_service, "night_light_enabled", False)
        self.tile_night = QuickTile("moon", _("Night Light"), _("On") if is_night else _("Off"), is_night, theme, self)
        self.tile_night.clicked.connect(self._toggle_night)

        self.tile_power = QuickTile("leaf", _("Power Saver"), _("Off"), False, theme, self)
        self.tile_power.clicked.connect(self._toggle_power_saver)

        is_dark_mode = getattr(theme, "is_dark", getattr(theme, "mode", "dark") == "dark")
        self.tile_dark = QuickTile("dark_mode", _("Dark Mode"), _("Dark") if is_dark_mode else _("Light"), is_dark_mode, theme, self)
        self.tile_dark.clicked.connect(self._toggle_dark_mode)

        self.tile_hotspot = QuickTile("hotspot", _("Hotspot"), _("Off"), False, theme, self)
        self.tile_hotspot.clicked.connect(lambda: self.show_subpage("hotspot"))
        self.tile_hotspot.long_pressed.connect(self._toggle_hotspot)

        from src.vitre_shell.services.mirror_service import mirror_service
        self._mirror_enabled = mirror_service.is_active
        self.tile_mirror = QuickTile("screen_mirror", _("Screen Mirroring"), _("On") if self._mirror_enabled else _("Off"), self._mirror_enabled, theme, self)
        self.tile_mirror.clicked.connect(lambda: self.show_subpage("mirror"))
        self.tile_mirror.long_pressed.connect(self._toggle_mirror)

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
        self.sliders_capsule = VitreCard()
        self.sliders_capsule.setObjectName("slidersCapsule")
        capsule_layout = VitreLayout.vertical(parent=self.sliders_capsule, spacing=4, margins=(10, 8, 12, 8))  # Mesafeyi düşürdük

        self._muted = False

        # Volume row
        vol_box = VitreLayout.horizontal(spacing=8)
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
        self.vol_slider = VitreSlider(Qt.Horizontal, theme=theme)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(65)
        self.vol_label = VitreText("%65", parent=self.sliders_capsule)
        self.vol_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.vol_slider.valueChanged.connect(self._on_vol_changed)
        vol_box.addWidget(self.vol_icon)
        vol_box.addWidget(self.vol_slider)
        vol_box.addWidget(self.vol_label)
        capsule_layout.addLayout(vol_box)

        # Brightness row
        bright_box = VitreLayout.horizontal(spacing=8)
        self.bright_icon = VitreLabel(parent=self.sliders_capsule)
        self.bright_icon.setFixedSize(26, 26)
        self.bright_icon.setAlignment(Qt.AlignCenter)
        c_theme_text = getattr(theme, "text_primary", getattr(theme, "text", "#ffffff"))
        self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", c_theme_text, 16, fixed=True))
        self.bright_slider = VitreSlider(Qt.Horizontal, theme=theme)
        self.bright_slider.setRange(10, 100)
        self.bright_slider.setValue(80)
        self.bright_label = VitreText("%80", parent=self.sliders_capsule)
        self.bright_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.bright_slider.valueChanged.connect(self._on_bright_changed)
        bright_box.addWidget(self.bright_icon)
        bright_box.addWidget(self.bright_slider)
        bright_box.addWidget(self.bright_label)
        capsule_layout.addLayout(bright_box)

        # 3. Stacked widget for Main Page (tiles + sliders) and Drill-down Subpages
        self.stack = QStackedWidget(self)
        self.stack.setObjectName("qsStack")
        self.stack.setStyleSheet("QStackedWidget#qsStack { background: transparent; }")

        # Page 0: Main Page
        self.main_page = QWidget()
        self.main_page.setObjectName("qsMainPage")
        self.main_page.setStyleSheet("QWidget#qsMainPage { background: transparent; }")
        main_layout = VitreLayout.vertical(parent=self.main_page, spacing=10, margins=0)
        main_layout.addWidget(self.scroll, 1)
        main_layout.addWidget(self.sliders_capsule, 0)
        self.stack.addWidget(self.main_page)

        # Page 1: Wi-Fi Subpage
        self.subpage_wifi = WifiSubPage(self.bridge, theme, self)
        self.subpage_wifi.back_requested.connect(self.go_back)
        self.stack.addWidget(self.subpage_wifi)

        # Page 2: Bluetooth Subpage
        self.subpage_bt = BluetoothSubPage(self.bridge, theme, self)
        self.subpage_bt.back_requested.connect(self.go_back)
        self.stack.addWidget(self.subpage_bt)

        # Page 3: Hotspot Subpage
        self.subpage_hotspot = HotspotSubPage(self.bridge, theme, self)
        self.subpage_hotspot.back_requested.connect(self.go_back)
        self.stack.addWidget(self.subpage_hotspot)

        # Page 4: Screen Mirroring Subpage
        self.subpage_mirror = MirrorSubPage(self.bridge, theme, self)
        self.subpage_mirror.back_requested.connect(self.go_back)
        self.stack.addWidget(self.subpage_mirror)

        root.addWidget(self.stack, 1)
        self.current_subpage = "main"

        self._update_volume_display(65)
        # Initial theme sync & subscription
        self.apply_palette(VitreTheme.current())
        try:
            VitreTheme.subscribe(self.apply_palette)
        except Exception:
            pass
        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("language_changed", self.retranslate_ui)
        except Exception:
            pass

    def show_subpage(self, name: str):
        name = str(name).lower()
        self.current_subpage = name
        if name in ("wifi", "wi-fi"):
            self.subpage_wifi.refresh_data()
            self.stack.setCurrentWidget(self.subpage_wifi)
            from src.vitre_shell.services.network import network_service
            if hasattr(network_service, "scan_wifi_async"):
                network_service.scan_wifi_async(on_done=lambda _res: self.subpage_wifi._scan_finished.emit())
        elif name in ("bt", "bluetooth"):
            self.subpage_bt.refresh_data()
            self.stack.setCurrentWidget(self.subpage_bt)
            from src.vitre_shell.services.bluetooth import bluetooth_service
            if hasattr(bluetooth_service, "scan_devices_async"):
                bluetooth_service.scan_devices_async(on_done=lambda _res: QTimer.singleShot(0, self.subpage_bt.refresh_data))
        elif name in ("hotspot", "mobile_hotspot"):
            self.subpage_hotspot.refresh_data()
            self.stack.setCurrentWidget(self.subpage_hotspot)
        elif name in ("mirror", "screen_mirror"):
            self.subpage_mirror.refresh_data()
            self.stack.setCurrentWidget(self.subpage_mirror)
        else:
            self.go_back()

    def go_back(self):
        if hasattr(self, "subpage_wifi") and hasattr(self.subpage_wifi, "reset_transient_state"):
            self.subpage_wifi.reset_transient_state()
        self.current_subpage = "main"
        self.stack.setCurrentIndex(0)
        self._ensure_bottom_anchored()

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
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
                from src.vitre_shell.services.bluetooth import bluetooth_service
                conn_devs = [d for d in (bluetooth_service.devices or []) if d.get("connected")]
                if len(conn_devs) == 1:
                    self.tile_bt.sub_lbl.setText(conn_devs[0].get("name", _("Connected")))
                elif len(conn_devs) > 1:
                    self.tile_bt.sub_lbl.setText(_("Connected ({})").format(len(conn_devs)))
                else:
                    self.tile_bt.sub_lbl.setText(_("On"))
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
        if hasattr(self, "subpage_wifi"):
            self.subpage_wifi.retranslate_ui()
        if hasattr(self, "subpage_bt"):
            self.subpage_bt.retranslate_ui()
        if hasattr(self, "subpage_hotspot"):
            self.subpage_hotspot.retranslate_ui()
        if hasattr(self, "subpage_mirror"):
            self.subpage_mirror.retranslate_ui()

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

        self.grid = VitreLayout.grid(parent=self.grid_widget, spacing=8, margins=0)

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
            tiles_h = 4 * 96 - 8
        else:
            tiles_h = 5 * 58 - 8

        capsule_h = 80
        chrome_h = 34
        needed = tiles_h + capsule_h + chrome_h
        return max(240, min(max_height, needed))

    def _find_desktop(self):
        try:
            p = self.parent()
            cur = p
            for _ in range(12):
                if cur is None:
                    break
                if hasattr(cur, "_hide_flyouts") and hasattr(cur, "bridge"):
                    return cur
                cur = cur.parent() if hasattr(cur, "parent") else None
            for w in QApplication.topLevelWidgets():
                if hasattr(w, "_hide_flyouts") and (hasattr(w, "quick_settings") or hasattr(w, "tray_flyout")):
                    return w
        except Exception:
            pass
        return None

    def _close_and_clear_blur(self):
        self.hide()
        desktop = self._find_desktop()
        if desktop:
            if hasattr(desktop, "_hide_flyouts"):
                desktop._hide_flyouts(animated=False)
            if hasattr(desktop, "_update_background_blur"):
                desktop._update_background_blur()
            if hasattr(desktop, "blur_overlay") and desktop.blur_overlay:
                desktop.blur_overlay.hide()

    def _toggle_mute(self):
        self.bridge.toggle_mute(show_osd=True)
        # Servis kaynak gerçekliği; komut başarısız olursa is_muted geri döner.
        from src.vitre_shell.services.audio import audio_service

        self._muted = bool(audio_service.is_muted)
        self._update_volume_display()

    def _update_volume_display(self, val: int = None):
        if val is None:
            val = self.vol_slider.value()
        pal = getattr(self, "_palette", None) or VitreTheme.current()
        text_col = getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff"))
        muted = getattr(self, "_muted", False)
        vol_name = SvgIconHelper.volume_icon_name(val, muted)
        if muted or val == 0:
            self.vol_label.setText("%0" if val == 0 else _("Muted"))
            self.vol_icon.setToolTip(_("Unmute"))
        else:
            self.vol_label.setText(f"%{val}")
            self.vol_icon.setToolTip(_("Mute"))
        self.vol_label.setStyleSheet(f"font-weight: 600; min-width: 34px; color: {text_col}; background: transparent; border: none;")
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, text_col, 16, fixed=True))

    def apply_palette(self, pal: VitrePalette):
        self._palette = pal
        text_col = getattr(pal, "text_main", getattr(self.theme, "text", "#ffffff"))

        for tile in getattr(self, "tiles", []):
            if hasattr(tile, "apply_palette"):
                tile.apply_palette(pal)
            elif hasattr(tile, "update_theme"):
                tile.update_theme()

        is_dark = pal.is_dark if hasattr(pal, "is_dark") else (self.theme.mode == "dark")
        self.tile_dark.set_active(is_dark, _("Dark") if is_dark else _("Light"))

        if hasattr(self, "vol_slider") and hasattr(self.vol_slider, "apply_palette"):
            self.vol_slider.apply_palette(pal)
        if hasattr(self, "bright_slider") and hasattr(self.bright_slider, "apply_palette"):
            self.bright_slider.apply_palette(pal)

        self._update_volume_display()
        if hasattr(self, "bright_icon") and self.bright_icon:
            self.bright_icon.setPixmap(SvgIconHelper.pixmap("sun", text_col, 16, fixed=True))
        if hasattr(self, "bright_label") and self.bright_label:
            self.bright_label.setStyleSheet(f"font-weight: 600; min-width: 34px; color: {text_col}; background: transparent; border: none;")

        for subpage_name in ("subpage_wifi", "subpage_bt", "subpage_hotspot", "subpage_mirror"):
            subpage = getattr(self, subpage_name, None)
            if subpage and hasattr(subpage, "apply_palette"):
                subpage.apply_palette(pal)

        self.update()

    def update_theme(self):
        self.apply_palette(VitreTheme.current())

    def _toggle_wifi(self, force_enabled: Optional[bool] = None):
        from src.vitre_shell.services.network import network_service
        target_state = (not network_service.wifi_enabled) if force_enabled is None else bool(force_enabled)
        self.bridge.toggle_wifi(target_state)
        sub = _("Connecting...") if target_state else _("Off")
        self.tile_wifi.set_active(target_state, sub)
        if hasattr(self, "subpage_wifi"):
            self.subpage_wifi.set_state(target_state, network_service.ssid)

    def _toggle_bt(self):
        new_active = not self.tile_bt.active
        self.tile_bt.set_active(new_active, _("On") if new_active else _("Off"))
        self.bridge.toggle_bluetooth()
        if hasattr(self, "subpage_bt"):
            from src.vitre_shell.services.bluetooth import bluetooth_service
            self.subpage_bt.set_state(bluetooth_service.is_enabled)

    def _toggle_airplane(self):
        new_act = not self.tile_airplane.active
        self.tile_airplane.set_active(new_act, _("On") if new_act else _("Off"))
        from src.vitre_shell.services.network import network_service
        network_service.toggle_airplane_mode(new_act)

    def _toggle_night(self):
        new_state = self.bridge.toggle_night_light()
        self.tile_night.set_active(new_state, _("On") if new_state else _("Off"))

    def _toggle_power_saver(self):
        new_act = not self.tile_power.active
        self.tile_power.set_active(new_act, _("On") if new_act else _("Off"))
        self.bridge.set_battery_profile("power-saver" if new_act else "balanced")

    def _toggle_dark_mode(self):
        tile_center = None
        if hasattr(self, "tile_dark") and self.tile_dark:
            tile_center = self.tile_dark.mapToGlobal(self.tile_dark.rect().center())
        win = self.window()
        if win and hasattr(win, "toggle_theme"):
            win.toggle_theme(tile_center)
            is_dark = (getattr(win.theme, "mode", "dark") == "dark")
        else:
            from src.vitre_ui import VitreTheme, ThemeMode
            new_mode = VitreTheme.toggle_mode(trigger_pos=tile_center, animated=True, source_widget=win)
            is_dark = (new_mode == ThemeMode.DARK)
        if hasattr(self, "tile_dark") and self.tile_dark:
            self.tile_dark.set_active(is_dark, _("On") if is_dark else _("Off"))

    def _toggle_hotspot(self, force_state: Optional[bool] = None):
        if force_state is not None:
            new_state = force_state
        else:
            new_state = not self.tile_hotspot.active
        sub_text = _("On") if new_state else _("Off")
        if hasattr(self, "subpage_hotspot"):
            ssid = getattr(self.subpage_hotspot.txt_ssid, "text", lambda: "")()
            self.subpage_hotspot.set_state(new_state, ssid)
            if new_state and ssid:
                sub_text = ssid
                self.tile_hotspot.setToolTip(f"{_('Hotspot')}: {ssid}")
            else:
                self.tile_hotspot.setToolTip("")
        else:
            self.tile_hotspot.setToolTip("")
        self.tile_hotspot.set_active(new_state, sub_text)
        if hasattr(self.bridge, "toggle_hotspot"):
            self.bridge.toggle_hotspot(new_state)
        else:
            from src.vitre_shell.services.network import network_service
            network_service.toggle_hotspot(new_state)

    def _toggle_mirror(self, force_state: Optional[bool] = None):
        if hasattr(self.bridge, "toggle_mirror"):
            new_state = self.bridge.toggle_mirror(force_state)
        else:
            from src.vitre_shell.services.mirror_service import mirror_service
            new_state = mirror_service.toggle(force_state)
        self._mirror_enabled = new_state
        self.tile_mirror.set_active(self._mirror_enabled, _("On") if self._mirror_enabled else _("Off"))
        if hasattr(self, "subpage_mirror"):
            from src.vitre_shell.services.mirror_service import mirror_service
            self.subpage_mirror.set_state(self._mirror_enabled, mirror_service.stream_url)

    def _toggle_rec(self):
        self._close_and_clear_blur()
        QTimer.singleShot(150, lambda: self.bridge.launch_app("vitre-screcorder --mode record"))

    def _take_screenshot(self):
        self._close_and_clear_blur()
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
        wifi_on = net.get("wifi_enabled", False)
        conn_type = net.get("type", "disconnected")
        connected = net.get("connected", False)
        ssid = net.get("ssid", "")
        wifi_connected = bool(net.get("wifi_connected", False)) or (connected and conn_type == "wifi")
        wifi_ssid = net.get("wifi_ssid", "") or (ssid if conn_type == "wifi" else "")
        has_wifi_hw = net.get("has_wifi_hw", False)
        hotspot_on = net.get("hotspot_enabled", False)
        hotspot_ssid = net.get("hotspot_ssid", "Artan-Hotspot")
        airplane_on = net.get("airplane_mode", False)

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)
        bt_devices = bt.get("devices", [])

        mirror_data = state.get("mirror", {})
        mirror_on = mirror_data.get("enabled", getattr(self, "_mirror_enabled", False))
        mirror_url = mirror_data.get("url", "")

        aud = state.get("audio", {})
        vol = aud.get("volume", 65)
        muted = aud.get("muted", False)

        bright_data = state.get("brightness", {})
        bright = bright_data.get("value", bright_data.get("brightness", 80))
        night_on = bright_data.get("night_light", False)

        bat_data = state.get("battery", {})
        power_profile = bat_data.get("profile", "balanced")
        power_saver_on = (power_profile == "power-saver")

        cfg_data = state.get("config", {})
        theme_mode = str(cfg_data.get("theme_mode", getattr(self.theme, "mode", "dark"))).lower()
        is_dark = (theme_mode == "dark")

        sig = (
            wifi_on, conn_type, connected, ssid, wifi_connected, wifi_ssid, bt_on, len(bt_devices),
            vol, muted, bright, night_on, hotspot_on, hotspot_ssid,
            airplane_on, mirror_on, power_saver_on, is_dark,
        )
        if sig == getattr(self, "_last_state_sig", None):
            return
        self._last_state_sig = sig

        # Wi-Fi tile state: ALWAYS remains Wi-Fi button on the main flyout.
        # Connected -> level icon (high/medium/low); enabled but not
        # associated -> slashed wifi icon; disabled -> wifi_off.
        if wifi_on and has_wifi_hw and wifi_connected:
            tile_icon = SvgIconHelper.wifi_icon_name(
                int(net.get("signal", 0) or 0), connected=True, enabled=True
            )
        else:
            tile_icon = "wifi_off"
        self.tile_wifi.set_icon(tile_icon)
        self.tile_wifi.title_lbl.setText(_("Wi-Fi"))
        if wifi_on:
            connecting_ssid = getattr(getattr(self, "subpage_wifi", None), "_connecting_ssid", None)
            if connecting_ssid:
                sub = _("Connecting...")
            elif wifi_connected and wifi_ssid and wifi_ssid not in ("Kapalı", "Bağlı Değil", "Bağlantı Yok", "Uçak Modu"):
                sub = wifi_ssid
            elif wifi_connected:
                sub = _("Connected")
            else:
                sub = _("Disconnected")
            self.tile_wifi.set_active(True, sub)
            self.tile_wifi.setToolTip(f"{_('Wi-Fi')}: {sub}")
        else:
            self.tile_wifi.set_active(False, _("Off"))
            if not has_wifi_hw:
                self.tile_wifi.setToolTip(_("No Wi-Fi adapter detected"))
            else:
                self.tile_wifi.setToolTip("")

        # Bluetooth tile state: reflect actual connected devices count/name
        connected_devs = [d for d in bt_devices if d.get("connected")]
        if bt_on:
            if connected_devs:
                if len(connected_devs) == 1:
                    bt_sub = connected_devs[0].get("name", _("Connected"))
                else:
                    bt_sub = _("Connected ({})").format(len(connected_devs))
            else:
                bt_sub = _("On")
            self.tile_bt.set_active(True, bt_sub)
        else:
            self.tile_bt.set_active(False, _("Off"))

        self.tile_airplane.set_active(airplane_on, _("On") if airplane_on else _("Off"))

        self.tile_night.set_active(night_on, _("On") if night_on else _("Off"))

        if hasattr(self, "tile_power"):
            self.tile_power.set_active(power_saver_on, _("On") if power_saver_on else _("Off"))

        if hasattr(self, "tile_dark"):
            self.tile_dark.set_active(is_dark, _("Dark") if is_dark else _("Light"))

        self._mirror_enabled = mirror_on
        self.tile_mirror.set_active(mirror_on, _("On") if mirror_on else _("Off"))

        if hotspot_on:
            self.tile_hotspot.set_active(True, hotspot_ssid)
            self.tile_hotspot.setToolTip(f"{_('Hotspot')}: {hotspot_ssid}")
        else:
            self.tile_hotspot.set_active(False, _("Off"))
            self.tile_hotspot.setToolTip("")

        self._muted = muted
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(vol)
        self.vol_slider.blockSignals(False)
        self._update_volume_display(vol)

        self.bright_slider.blockSignals(True)
        self.bright_slider.setValue(bright)
        self.bright_label.setText(f"%{bright}")
        self.bright_slider.blockSignals(False)

        if hasattr(self, "subpage_wifi"):
            self.subpage_wifi.set_state(wifi_on, wifi_ssid or ssid)
        if hasattr(self, "subpage_bt"):
            self.subpage_bt.set_state(bt_on)
        if hasattr(self, "subpage_hotspot"):
            self.subpage_hotspot.set_state(hotspot_on, hotspot_ssid, net.get("hotspot_password", ""))
        if hasattr(self, "subpage_mirror"):
            self.subpage_mirror.set_state(mirror_on, mirror_url)

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()
        desk = self._find_desktop()
        if desk and hasattr(desk, "notif_stack") and desk.notif_stack and desk.notif_stack.isVisible():
            desk.notif_stack.stackUnder(self)

    def animate_show(self, start_pos: QPoint, end_pos: QPoint, duration: int = 200, callback=None):
        self.animator.animate_show(start_pos, end_pos, duration=duration, callback=callback)
        self.raise_()
        desk = self._find_desktop()
        if desk and hasattr(desk, "notif_stack") and desk.notif_stack and desk.notif_stack.isVisible():
            desk.notif_stack.stackUnder(self)
        QTimer.singleShot(10, lambda: self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum()))

    def animate_hide(self, end_pos: QPoint = None, duration: int = 160, callback=None):
        self.go_back()
        self.animator.animate_hide(end_pos=end_pos, duration=duration, callback=callback)

    def mousePressEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        super().paintEvent(event)

