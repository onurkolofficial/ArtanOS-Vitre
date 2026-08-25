"""
LinOS Desktop Environment - Native Qt6 Widgets
Panel, Dock, Launcher, Wallpaper, Notification stack, OSD,
System Tray Flyout, Quick Settings Flyout, Calendar Flyout, Notification Center Flyout,
and Desktop Shortcuts Layer.

Synchronized with screenshots and .BackupWeb/src/linos_shell/ui/index.html & css/style.css.
"""

from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLineEdit, QMenu, QToolButton, QFrame, QSlider, QScrollArea, QApplication,
)
from PySide6.QtCore import Qt, QTimer, QSize, Signal, QDateTime, QDate, QRectF, QPoint, QPointF
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont,
    QPen, QBrush, QAction,
)

# Optional QtSvg import with graceful fallback to pure QPainterPath vectors
try:
    from PySide6.QtSvg import QSvgRenderer
    HAS_SVG = True
except ImportError:
    HAS_SVG = False

from src.linos_shell.i18n import _


# --------------------------------------------------------------------------- #
# SVG & Vector Icon Helper
# --------------------------------------------------------------------------- #
class SvgIconHelper:
    """Renders pixel-crisp vector icons dynamically styled with theme colors."""

    SVGS = {
        "linos": '<svg viewBox="0 0 24 24"><path fill="{fill}" d="M12 2L2 19.5h20L12 2zm0 4l6.5 11.5h-13L12 6z"/></svg>',
        "chevron_up": '<svg viewBox="0 0 24 24"><polyline points="18 15 12 9 6 15" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "chevron_down": '<svg viewBox="0 0 24 24"><polyline points="6 9 12 15 18 9" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "bell": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path><path fill="none" stroke="{stroke}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="M13.73 21a2 2 0 0 1-3.46 0"></path></svg>',
        "wifi": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M5 12.55a11 11 0 0 1 14.08 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M1.42 9a16 16 0 0 1 21.16 0"></path><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "wifi_off": '<svg viewBox="0 0 24 24"><line x1="1" y1="1" x2="23" y2="23" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" d="M16.72 11.06A10.94 10.94 0 0 1 19.08 12.55M5 12.55a10.94 10.94 0 0 1 5.17-2.39M10.71 5.05A16 16 0 0 1 22.58 9M1.42 9a15.91 15.91 0 0 1 4.7-2.88M8.53 16.11a6 6 0 0 1 6.95 0"></path><circle cx="12" cy="20" r="1" fill="{stroke}"></circle></svg>',
        "bluetooth": '<svg viewBox="0 0 24 24"><polyline points="6.5 6.5 17.5 17.5 12 23 12 1 17.5 6.5 6.5 17.5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
        "volume_high": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>',
        "volume_low": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><path fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M15.54 8.46a5 5 0 0 1 0 7.07"></path></svg>',
        "volume_mute": '<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="none" stroke="{stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></polygon><line x1="23" y1="9" x2="17" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line><line x1="17" y1="9" x2="23" y2="15" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line></svg>',
        "battery": '<svg viewBox="0 0 24 24"><rect x="2" y="6" width="16" height="12" rx="2" ry="2" fill="none" stroke="{stroke}" stroke-width="2"></rect><line x1="21" y1="10" x2="21" y2="14" stroke="{stroke}" stroke-width="2" stroke-linecap="round"></line></svg>',
        "power": '<svg viewBox="0 0 24 24"><path fill="none" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M18.36 6.64a9 9 0 1 1-12.73 0"></path><line x1="12" y1="2" x2="12" y2="12" stroke="{stroke}" stroke-width="2.2" stroke-linecap="round"></line></svg>',
    }

    @classmethod
    def pixmap(cls, name: str, color: str = "#ffffff", size: int = 16) -> QPixmap:
        if HAS_SVG and name in cls.SVGS:
            raw_svg = cls.SVGS[name]
            svg_content = raw_svg.replace("{fill}", color).replace("{stroke}", color).encode("utf-8")
            renderer = QSvgRenderer(svg_content)
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            renderer.render(painter)
            painter.end()
            return pixmap

        # Pure QPainterPath vector fallback
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = QColor(color)
        scale = size / 24.0

        if name == "linos":
            path = QPainterPath()
            path.moveTo(12 * scale, 2 * scale)
            path.lineTo(2 * scale, 19.5 * scale)
            path.lineTo(22 * scale, 19.5 * scale)
            path.closeSubpath()
            path.moveTo(12 * scale, 6 * scale)
            path.lineTo(18.5 * scale, 17.5 * scale)
            path.lineTo(5.5 * scale, 17.5 * scale)
            path.closeSubpath()
            path.setFillRule(Qt.OddEvenFill)
            p.setBrush(QBrush(c))
            p.setPen(Qt.NoPen)
            p.drawPath(path)
        elif name in ("chevron_up", "chevron_down"):
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            if name == "chevron_up":
                p.drawLine(QPointF(4 * scale, 14 * scale), QPointF(12 * scale, 8 * scale))
                p.drawLine(QPointF(12 * scale, 8 * scale), QPointF(20 * scale, 14 * scale))
            else:
                p.drawLine(QPointF(4 * scale, 10 * scale), QPointF(12 * scale, 16 * scale))
                p.drawLine(QPointF(12 * scale, 16 * scale), QPointF(20 * scale, 10 * scale))
        elif name == "bell":
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(6 * scale, 4 * scale, 12 * scale, 12 * scale), 0, 180 * 16)
            p.drawLine(QPointF(4 * scale, 17 * scale), QPointF(20 * scale, 17 * scale))
            p.drawLine(QPointF(10 * scale, 17 * scale), QPointF(10 * scale, 20 * scale))
        elif name.startswith("volume"):
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            speaker = QPainterPath()
            speaker.moveTo(10 * scale, 6 * scale)
            speaker.lineTo(6 * scale, 9 * scale)
            speaker.lineTo(3 * scale, 9 * scale)
            speaker.lineTo(3 * scale, 15 * scale)
            speaker.lineTo(6 * scale, 15 * scale)
            speaker.lineTo(10 * scale, 18 * scale)
            speaker.closeSubpath()
            p.setBrush(QBrush(c))
            p.drawPath(speaker)
            if name == "volume_high":
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(8 * scale, 6 * scale, 10 * scale, 12 * scale), -45 * 16, 90 * 16)
            elif name == "volume_mute":
                p.drawLine(QPointF(14 * scale, 9 * scale), QPointF(20 * scale, 15 * scale))
                p.drawLine(QPointF(20 * scale, 9 * scale), QPointF(14 * scale, 15 * scale))
        elif name == "battery":
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(QRectF(2 * scale, 6 * scale, 16 * scale, 12 * scale), 2 * scale, 2 * scale)
            p.drawLine(QPointF(20 * scale, 10 * scale), QPointF(20 * scale, 14 * scale))
        elif name == "power":
            p.setPen(QPen(c, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawArc(QRectF(4 * scale, 4 * scale, 16 * scale, 16 * scale), 45 * 16, 270 * 16)
            p.drawLine(QPointF(12 * scale, 2 * scale), QPointF(12 * scale, 11 * scale))
        else:
            p.setPen(QPen(c, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawEllipse(QRectF(4 * scale, 4 * scale, 16 * scale, 16 * scale))

        p.end()
        return pixmap

    @classmethod
    def icon(cls, name: str, color: str = "#ffffff", size: int = 16) -> QIcon:
        return QIcon(cls.pixmap(name, color, size))


# --------------------------------------------------------------------------- #
# Frosted Glass Paint Utility
# --------------------------------------------------------------------------- #
def paint_frosted_glass(widget: QWidget, painter: QPainter, radius: float = 8.0):
    """Paints real-time frosted glass backdrop blur slice + translucent tint + crisp 1px border."""
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)

    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, widget.width(), widget.height()), radius, radius)
    painter.setClipPath(path)

    # 1. Paint blurred crop slice from desktop
    desktop = widget.window()
    if desktop and hasattr(desktop, "blurred_wallpaper") and desktop.blurred_wallpaper:
        bw = desktop.blurred_wallpaper
        if not bw.isNull() and bw.width() > 0:
            pos = widget.mapTo(desktop, QPoint(0, 0))
            crop = bw.copy(pos.x(), pos.y(), widget.width(), widget.height())
            painter.drawPixmap(0, 0, crop)

    # 2. Paint semi-transparent glass surface tint
    theme = getattr(widget, "theme", None)
    surf_color = theme.surface if theme else "rgba(18, 18, 18, 0.72)"
    border_color = theme.border if theme else "rgba(255, 255, 255, 0.12)"
    painter.fillPath(path, QBrush(QColor(surf_color)))

    # 3. Paint 1px highlight border
    painter.setClipping(False)
    painter.setPen(QPen(QColor(border_color), 1.0))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(0.5, 0.5, widget.width() - 1, widget.height() - 1), radius, radius)


# --------------------------------------------------------------------------- #
# Wallpaper Layer
# --------------------------------------------------------------------------- #
class WallpaperLayer(QLabel):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._path = ""
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background: #000000;")

    def set_wallpaper(self, path: str):
        if not path:
            return
        self._path = path
        self._rescale()

    def _rescale(self):
        if not self._path:
            return
        pm = QPixmap(self._path)
        if pm.isNull():
            return
        w = max(self.width(), 320)
        h = max(self.height(), 240)
        scaled = pm.scaled(
            QSize(w, h), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
        )
        self.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()

    def contextMenuEvent(self, event):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_desktop_context_menu"):
            desktop.show_desktop_context_menu(event.globalPos())
        else:
            super().contextMenuEvent(event)


# --------------------------------------------------------------------------- #
# Desktop Shortcuts Layer
# --------------------------------------------------------------------------- #
class DesktopShortcutsLayer(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background: transparent;")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(16, 60, 16, 70)
        self.layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.layout.setSpacing(12)

        shortcuts = [
            {"name": _("LinOS Store"), "icon": "system-software-install", "exec": "linos-store"},
            {"name": _("Files"), "icon": "system-file-manager", "exec": "linos-files"},
            {"name": _("Terminal"), "icon": "utilities-terminal", "exec": "linos-terminal"},
            {"name": _("Settings"), "icon": "preferences-system", "exec": "linos-settings"},
        ]

        for sc in shortcuts:
            btn = QToolButton(self)
            btn.setObjectName("desktopShortcut")
            btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            btn.setText(sc["name"])
            icon = QIcon.fromTheme(sc["icon"])
            if icon.isNull():
                icon = QIcon.fromTheme("application-x-executable")
            btn.setIcon(icon)
            btn.setIconSize(QSize(44, 44))
            btn.setFixedSize(86, 80)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _=False, e=sc["exec"]: self.bridge.launch_app(e))
            self.layout.addWidget(btn)


# --------------------------------------------------------------------------- #
# Brand Button
# --------------------------------------------------------------------------- #
class BrandButton(QPushButton):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("brandBtn")
        self.setText("LinOS")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Application Menu (Super)"))
        self.setIcon(SvgIconHelper.icon("linos", theme.text, 16))
        self.setIconSize(QSize(16, 16))


# --------------------------------------------------------------------------- #
# Workspace Capsule Bar
# --------------------------------------------------------------------------- #
class WorkspaceBar(QFrame):
    workspace_changed = Signal(int)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("workspaceBar")
        self._active_ws = 0
        self.buttons = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(4)

        for i in range(4):
            btn = QPushButton(str(i + 1))
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _=False, idx=i: self.set_workspace(idx))
            layout.addWidget(btn)
            self.buttons.append(btn)

        self._refresh()

    def set_workspace(self, idx: int):
        if self._active_ws != idx:
            self._active_ws = idx
            self._refresh()
            self.workspace_changed.emit(idx)

    def _refresh(self):
        for i, btn in enumerate(self.buttons):
            if i == self._active_ws:
                btn.setObjectName("wsBtnActive")
                btn.setFixedSize(28, 20)
            else:
                btn.setObjectName("wsBtn")
                btn.setFixedSize(20, 20)
            btn.style().unpolish(btn)
            btn.style().polish(btn)


# --------------------------------------------------------------------------- #
# Center Clock Capsule
# --------------------------------------------------------------------------- #
class ClockWidget(QPushButton):
    clicked = Signal()

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("clockWidget")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Calendar & Clock"))

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()

    def _tick(self):
        now = QDateTime.currentDateTime()
        time_str = now.toString("HH:mm")
        date_str = now.toString("dd.MM.yyyy")
        self.setText(f"{time_str}  |  {date_str}")


# --------------------------------------------------------------------------- #
# Status Pill Capsule
# --------------------------------------------------------------------------- #
class StatusPill(QFrame):
    clicked = Signal()

    def __init__(self, theme, bridge, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.bridge = bridge
        self.setObjectName("statusPill")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Quick Settings & Control Center"))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 3, 8, 3)
        layout.setSpacing(8)

        # Wi-Fi icon
        self.wifi_icon = QLabel()
        self.wifi_icon.setPixmap(SvgIconHelper.pixmap("wifi", theme.text, 14))
        layout.addWidget(self.wifi_icon)

        # Bluetooth icon
        self.bt_icon = QLabel()
        self.bt_icon.setPixmap(SvgIconHelper.pixmap("bluetooth", theme.text, 14))
        layout.addWidget(self.bt_icon)

        # Volume icon
        self.vol_icon = QLabel()
        self.vol_icon.setPixmap(SvgIconHelper.pixmap("volume_high", theme.text, 14))
        layout.addWidget(self.vol_icon)

        # Battery icon + percentage text
        self.bat_icon = QLabel()
        self.bat_icon.setPixmap(SvgIconHelper.pixmap("battery", theme.text, 14))
        layout.addWidget(self.bat_icon)

        self.bat_label = QLabel("%88")
        layout.addWidget(self.bat_label)

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)

    def update_state(self, state: dict):
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)
        self.wifi_icon.setPixmap(
            SvgIconHelper.pixmap("wifi" if wifi_on else "wifi_off",
                                self.theme.text if wifi_on else self.theme.text_secondary, 14)
        )

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)
        self.bt_icon.setPixmap(
            SvgIconHelper.pixmap("bluetooth", self.theme.text if bt_on else self.theme.text_secondary, 14)
        )

        aud = state.get("audio", {})
        muted = aud.get("muted", False)
        vol = aud.get("volume", 65)
        if muted or vol == 0:
            vol_name = "volume_mute"
        elif vol < 40:
            vol_name = "volume_low"
        else:
            vol_name = "volume_high"
        self.vol_icon.setPixmap(SvgIconHelper.pixmap(vol_name, self.theme.text, 14))

        bat = state.get("battery", {})
        if bat.get("present", True):
            pct = bat.get("percentage", 88)
            charging = bat.get("charging", False)
            ch_suffix = " ⚡" if charging else ""
            self.bat_label.setText(f"%{pct}{ch_suffix}")
            self.bat_label.show()
            self.bat_icon.show()
        else:
            self.bat_icon.hide()
            self.bat_label.hide()


# --------------------------------------------------------------------------- #
# Tray Toggle Button (Chevron with open/close state icon)
# --------------------------------------------------------------------------- #
class TrayToggleButton(QPushButton):
    clicked = Signal()

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("trayBtn")
        self.is_open = False
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("System Tray"))
        self.setIcon(SvgIconHelper.icon("chevron_up", theme.text, 14))
        self.setIconSize(QSize(14, 14))

    def set_open(self, is_open: bool):
        self.is_open = is_open
        icon_name = "chevron_down" if is_open else "chevron_up"
        self.setIcon(SvgIconHelper.icon(icon_name, self.theme.text, 14))

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


# --------------------------------------------------------------------------- #
# Notification Badge Button
# --------------------------------------------------------------------------- #
class NotifBadgeButton(QPushButton):
    clicked = Signal()

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("notifBtn")
        self._unread_count = 2
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(_("Notification Center"))

    def set_unread(self, count: int):
        if self._unread_count != count:
            self._unread_count = count
            self.update()

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw Bell SVG
        bell_pm = SvgIconHelper.pixmap("bell", self.theme.text, 15)
        x = (self.width() - bell_pm.width()) // 2
        y = (self.height() - bell_pm.height()) // 2
        painter.drawPixmap(x, y, bell_pm)

        # Draw red dot if unread notifications exist
        if self._unread_count > 0:
            painter.setPen(QPen(QColor(self.theme.bg), 1.5))
            painter.setBrush(QBrush(QColor(self.theme.danger)))
            painter.drawEllipse(QRectF(self.width() - 8, 3, 6, 6))

        painter.end()


# --------------------------------------------------------------------------- #
# Dock App Icon Button (42x42px with active running indicator dot)
# --------------------------------------------------------------------------- #
class DockAppButton(QPushButton):
    def __init__(self, app: dict, theme, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("dockAppBtn")
        self.running = False
        self.setFixedSize(42, 42)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip(app.get("name", ""))

        icon_name = app.get("icon", "")
        self.qicon = QIcon.fromTheme(icon_name)
        if self.qicon.isNull():
            self.qicon = QIcon.fromTheme("application-x-executable")

    def set_running(self, is_running: bool):
        if self.running != is_running:
            self.running = is_running
            self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        icon_size = 26
        pixmap = self.qicon.pixmap(icon_size, icon_size)
        x = (self.width() - icon_size) // 2
        y = (self.height() - icon_size) // 2 - (2 if self.running else 0)
        painter.drawPixmap(x, y, pixmap)

        if self.running:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(self.theme.accent)))
            dot_w = 4
            dot_h = 4
            dot_x = (self.width() - dot_w) / 2
            dot_y = self.height() - dot_h - 2
            painter.drawEllipse(QRectF(dot_x, dot_y, dot_w, dot_h))

        painter.end()


# --------------------------------------------------------------------------- #
# Dock (Centered Floating App Dock)
# --------------------------------------------------------------------------- #
class Dock(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("bottomDock")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.size_hint = theme.dock_height
        self.setFixedHeight(self.size_hint)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        self.app_buttons = {}
        for app in self._all_apps():
            btn = DockAppButton(app, theme, self)
            btn.clicked.connect(lambda _=False, e=app.get("exec", ""): self.bridge.launch_app(e))
            layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

        self.power_btn = QPushButton(self)
        self.power_btn.setObjectName("powerBtn")
        self.power_btn.setFixedSize(36, 36)
        self.power_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.power_btn.setToolTip(_("Power Options"))
        self.power_btn.setIcon(SvgIconHelper.icon("power", theme.accent, 16))
        self.power_btn.setIconSize(QSize(16, 16))
        self.power_btn.clicked.connect(self._power_menu)
        layout.addWidget(self.power_btn)

    def sizeHint(self):
        count = len(self.app_buttons) + 1
        w = 16 + (count * 42) + ((count - 1) * 6)
        return QSize(max(w, 120), self.size_hint)

    def _all_apps(self):
        from src.linos_shell.services.apps_manager import apps_manager
        pinned = self.theme.config.get("dock.pinnedApps", [])
        app_map = {a["id"]: a for a in apps_manager.apps}
        matched = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("linos-", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched.append(app_map[pid])
            elif cleaned in app_map:
                matched.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if (cleaned in aid or cleaned in aname or
                        (cleaned == "nautilus" and "files" in aid) or
                        (cleaned == "systemmonitor" and "sysmon" in aid) or
                        (cleaned == "firefox" and "browser" in aid)):
                        if a not in matched:
                            matched.append(a)
                            break
        return matched or apps_manager.apps

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Panel (Top Floating Bar & Unified Single Bottom Bar)
# --------------------------------------------------------------------------- #
class Panel(QFrame):
    open_launcher = Signal()
    toggle_tray = Signal()
    toggle_quick_settings = Signal()
    toggle_calendar = Signal()
    toggle_notifications = Signal()

    def __init__(self, bridge, theme, variant="single_bottom", parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.variant = variant
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._vol = None

        if variant == "top":
            self.setObjectName("topPanel")
            self.height_hint = theme.panel_height
            self.setFixedHeight(self.height_hint)
        else:
            self.setObjectName("singleBottomPanel")
            self.height_hint = theme.dock_height
            self.setFixedHeight(self.height_hint)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)

        # ==================== LEFT SECTION ====================
        self.brand_btn = BrandButton(theme, self)
        self.brand_btn.clicked.connect(self.open_launcher)
        layout.addWidget(self.brand_btn)

        if variant == "top":
            self.workspaces = WorkspaceBar(theme, self)
            layout.addWidget(self.workspaces)

        # ==================== CENTER SECTION ====================
        layout.addStretch(1)

        if variant == "top":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)
        else:
            self.dock_container = QWidget(self)
            self.dock_layout = QHBoxLayout(self.dock_container)
            self.dock_layout.setContentsMargins(0, 0, 0, 0)
            self.dock_layout.setSpacing(6)
            self._build_dock_apps()
            layout.addWidget(self.dock_container)

        layout.addStretch(1)

        # ==================== RIGHT SECTION ====================
        # System Tray Chevron
        self.tray_btn = TrayToggleButton(theme, self)
        self.tray_btn.clicked.connect(self.toggle_tray)
        layout.addWidget(self.tray_btn)

        # Quick Status Pill
        self.status_pill = StatusPill(theme, bridge, self)
        self.status_pill.clicked.connect(self.toggle_quick_settings)
        layout.addWidget(self.status_pill)

        # Notification Bell
        self.notif_btn = NotifBadgeButton(theme, self)
        self.notif_btn.clicked.connect(self.toggle_notifications)
        layout.addWidget(self.notif_btn)

        if variant == "single_bottom":
            self.clock = ClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)

            self.power_btn = QPushButton()
            self.power_btn.setObjectName("powerBtn")
            self.power_btn.setFixedSize(28, 28)
            self.power_btn.setCursor(QCursor(Qt.PointingHandCursor))
            self.power_btn.setToolTip(_("Power Options"))
            self.power_btn.setIcon(SvgIconHelper.icon("power", theme.accent, 16))
            self.power_btn.setIconSize(QSize(16, 16))
            self.power_btn.clicked.connect(self._power_menu)
            layout.addWidget(self.power_btn)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

    def _build_dock_apps(self):
        from src.linos_shell.services.apps_manager import apps_manager
        pinned = self.theme.config.get("dock.pinnedApps", [])
        
        app_map = {}
        for a in apps_manager.apps:
            app_map[a["id"]] = a
            app_map[f"{a['id']}.desktop"] = a

        matched_apps = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("linos-", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched_apps.append(app_map[pid])
            elif cleaned in app_map:
                matched_apps.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if (cleaned in aid or cleaned in aname or
                        (cleaned == "nautilus" and "files" in aid) or
                        (cleaned == "systemmonitor" and "sysmon" in aid) or
                        (cleaned == "firefox" and "browser" in aid)):
                        if a not in matched_apps:
                            matched_apps.append(a)
                            break

        if not matched_apps:
            matched_apps = apps_manager.apps

        self.app_buttons = {}
        for app in matched_apps:
            btn = DockAppButton(app, self.theme, self)
            btn.clicked.connect(lambda _=False, e=app.get("exec", ""): self.bridge.launch_app(e))
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))

    def update_state(self, state: dict):
        if hasattr(self, "status_pill"):
            self.status_pill.update_state(state)
        if hasattr(self, "notif_btn"):
            notif = state.get("notifications", {})
            self.notif_btn.set_unread(notif.get("count", 2))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return
        cur = self._vol or 65
        new = max(0, min(150, cur + (5 if delta > 0 else -5)))
        self._vol = new
        self.bridge.set_volume(new)


# --------------------------------------------------------------------------- #
# System Tray Flyout (#tray-panel-top)
# --------------------------------------------------------------------------- #
class SystemTrayFlyout(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("trayPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(300, 160)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(6)

        # Header
        lbl_title = QLabel(_("System Tray"))
        lbl_title.setStyleSheet("font-weight: 700; font-size: 14px; color: #ffffff;")
        root.addWidget(lbl_title)

        lbl_sub = QLabel(_("Running in background"))
        lbl_sub.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        root.addWidget(lbl_sub)

        # Divider line
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {theme.border}; margin-top: 4px; margin-bottom: 4px;")
        root.addWidget(div)

        # Empty state message
        self.empty_lbl = QLabel(_("No running applications"), alignment=Qt.AlignCenter)
        self.empty_lbl.setStyleSheet(f"color: {theme.text_muted}; font-size: 12.5px; padding: 16px;")
        root.addWidget(self.empty_lbl, 1)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Quick Settings Tile Component (Icon + Title + Subtitle)
# --------------------------------------------------------------------------- #
class QuickTile(QFrame):
    clicked = Signal()

    def __init__(self, icon_str: str, title: str, subtitle: str, active: bool, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.active = active
        self.setFixedSize(148, 52)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._apply_style()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)

        self.icon_lbl = QLabel(icon_str)
        self.icon_lbl.setStyleSheet("font-size: 18px; background: transparent;")
        layout.addWidget(self.icon_lbl)

        txt_box = QVBoxLayout()
        txt_box.setSpacing(1)
        txt_box.setAlignment(Qt.AlignVCenter)

        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; background: transparent;")
        txt_box.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(subtitle)
        self.sub_lbl.setStyleSheet("font-size: 11px; color: rgba(255,255,255,0.7); background: transparent;")
        txt_box.addWidget(self.sub_lbl)

        layout.addLayout(txt_box)

    def set_active(self, active: bool, subtitle: str = None):
        self.active = active
        if subtitle is not None:
            self.sub_lbl.setText(subtitle)
        self._apply_style()

    def _apply_style(self):
        self.setObjectName("quickTileActive" if self.active else "quickTile")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


# --------------------------------------------------------------------------- #
# Quick Settings / Control Center Flyout (#quick-settings-panel)
# --------------------------------------------------------------------------- #
class QuickSettingsFlyout(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("quickSettingsPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(336, 380)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # 2-column Grid of 10 Tiles (matching screenshot 3)
        grid = QGridLayout()
        grid.setSpacing(8)
        root.addLayout(grid)

        self.tile_wifi = QuickTile("📶", _("Wi-Fi"), "LinOS-Secure-5G", True, theme, self)
        self.tile_wifi.clicked.connect(self._toggle_wifi)
        grid.addWidget(self.tile_wifi, 0, 0)

        self.tile_bt = QuickTile("ᛒ", _("Bluetooth"), _("On (2 Devices)"), True, theme, self)
        self.tile_bt.clicked.connect(self._toggle_bt)
        grid.addWidget(self.tile_bt, 0, 1)

        self.tile_airplane = QuickTile("✈️", _("Airplane Mode"), _("Off"), False, theme, self)
        self.tile_airplane.clicked.connect(self._toggle_airplane)
        grid.addWidget(self.tile_airplane, 1, 0)

        self.tile_night = QuickTile("🌙", _("Night Light"), _("Off"), False, theme, self)
        self.tile_night.clicked.connect(self._toggle_night)
        grid.addWidget(self.tile_night, 1, 1)

        self.tile_power = QuickTile("🌿", _("Power Saver"), _("Off"), False, theme, self)
        self.tile_power.clicked.connect(self._toggle_power_saver)
        grid.addWidget(self.tile_power, 2, 0)

        self.tile_dark = QuickTile("⚪", _("Dark Mode"), _("Dark"), True, theme, self)
        self.tile_dark.clicked.connect(self._toggle_dark_mode)
        grid.addWidget(self.tile_dark, 2, 1)

        self.tile_hotspot = QuickTile("📡", _("Hotspot"), _("Off"), False, theme, self)
        self.tile_hotspot.clicked.connect(self._toggle_hotspot)
        grid.addWidget(self.tile_hotspot, 3, 0)

        self.tile_mirror = QuickTile("🖥️", _("Screen Mirroring"), _("Off"), False, theme, self)
        self.tile_mirror.clicked.connect(self._toggle_mirror)
        grid.addWidget(self.tile_mirror, 3, 1)

        self.tile_rec = QuickTile("🔴", _("Screen Recording"), _("Off"), False, theme, self)
        self.tile_rec.clicked.connect(self._toggle_rec)
        grid.addWidget(self.tile_rec, 4, 0)

        self.tile_shot = QuickTile("📸", _("Screenshot"), _("Capture"), False, theme, self)
        self.tile_shot.clicked.connect(self._take_screenshot)
        grid.addWidget(self.tile_shot, 4, 1)

        # Volume Slider Row
        vol_box = QHBoxLayout()
        self.vol_icon = QLabel("🔊")
        self.vol_icon.setStyleSheet("font-size: 16px;")
        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(65)
        self.vol_label = QLabel("%65")
        self.vol_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.vol_slider.valueChanged.connect(self._on_vol_changed)
        vol_box.addWidget(self.vol_icon)
        vol_box.addWidget(self.vol_slider)
        vol_box.addWidget(self.vol_label)
        root.addLayout(vol_box)

        # Brightness Slider Row
        bright_box = QHBoxLayout()
        self.bright_icon = QLabel("☀️")
        self.bright_icon.setStyleSheet("font-size: 16px;")
        self.bright_slider = QSlider(Qt.Horizontal)
        self.bright_slider.setRange(10, 100)
        self.bright_slider.setValue(80)
        self.bright_label = QLabel("%80")
        self.bright_label.setStyleSheet("font-weight: 600; min-width: 34px;")
        self.bright_slider.valueChanged.connect(self._on_bright_changed)
        bright_box.addWidget(self.bright_icon)
        bright_box.addWidget(self.bright_slider)
        bright_box.addWidget(self.bright_label)
        root.addLayout(bright_box)

    def _toggle_wifi(self):
        self.bridge.toggle_wifi()

    def _toggle_bt(self):
        self.bridge.toggle_bluetooth()

    def _toggle_airplane(self):
        self.tile_airplane.set_active(not self.tile_airplane.active, _("On") if not self.tile_airplane.active else _("Off"))

    def _toggle_night(self):
        self.tile_night.set_active(not self.tile_night.active, _("On") if not self.tile_night.active else _("Off"))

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
        self.tile_rec.set_active(not self.tile_rec.active, _("Recording") if not self.tile_rec.active else _("Off"))

    def _take_screenshot(self):
        self.hide()
        QTimer.singleShot(200, lambda: self.bridge.launch_app("linos-screenshot"))

    def _on_vol_changed(self, val):
        self.vol_label.setText(f"%{val}")
        self.bridge.set_volume(val)

    def _on_bright_changed(self, val):
        self.bright_label.setText(f"%{val}")
        self.bridge.set_brightness(val)

    def update_state(self, state: dict):
        net = state.get("network", {})
        wifi_on = net.get("wifi_enabled", True)
        ssid = net.get("ssid", "LinOS-Secure-5G")
        self.tile_wifi.set_active(wifi_on, ssid if wifi_on else _("Off"))

        bt = state.get("bluetooth", {})
        bt_on = bt.get("enabled", False)
        self.tile_bt.set_active(bt_on, _("On (2 Devices)") if bt_on else _("Off"))

        aud = state.get("audio", {})
        vol = aud.get("volume", 65)
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(vol)
        self.vol_label.setText(f"%{vol}")
        self.vol_slider.blockSignals(False)

        bright = state.get("brightness", {}).get("value", 80)
        self.bright_slider.blockSignals(True)
        self.bright_slider.setValue(bright)
        self.bright_label.setText(f"%{bright}")
        self.bright_slider.blockSignals(False)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Calendar Flyout (#calendar-panel)
# --------------------------------------------------------------------------- #
class CalendarFlyout(QFrame):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("calendarPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(300, 310)
        self.hide()

        self.current_date = QDate.currentDate()
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # Month / Year header row
        hdr = QHBoxLayout()
        self.btn_prev = QPushButton("‹")
        self.btn_prev.setObjectName("calNavBtn")
        self.btn_prev.setFixedSize(28, 28)
        self.btn_prev.clicked.connect(self._prev_month)
        hdr.addWidget(self.btn_prev)

        self.lbl_month_year = QLabel("", alignment=Qt.AlignCenter)
        self.lbl_month_year.setStyleSheet("font-weight: 700; font-size: 13px;")
        hdr.addWidget(self.lbl_month_year, 1)

        self.btn_next = QPushButton("›")
        self.btn_next.setObjectName("calNavBtn")
        self.btn_next.setFixedSize(28, 28)
        self.btn_next.clicked.connect(self._next_month)
        hdr.addWidget(self.btn_next)
        root.addLayout(hdr)

        # Weekdays row
        weekdays = [_("Mo"), _("Tu"), _("We"), _("Th"), _("Fr"), _("Sa"), _("Su")]
        wd_row = QHBoxLayout()
        for w in weekdays:
            lbl = QLabel(w, alignment=Qt.AlignCenter)
            lbl.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px; font-weight: 600;")
            wd_row.addWidget(lbl)
        root.addLayout(wd_row)

        # 7x6 Day Grid
        self.grid = QGridLayout()
        self.grid.setSpacing(2)
        root.addLayout(self.grid)

        # Footer row with "Bugün" (Today) button
        ftr = QHBoxLayout()
        self.lbl_today = QLabel(self.current_date.toString("d MMMM yyyy"))
        self.lbl_today.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px;")
        ftr.addWidget(self.lbl_today)
        ftr.addStretch(1)

        self.btn_today = QPushButton(_("Today"))
        self.btn_today.setObjectName("calNavBtn")
        self.btn_today.clicked.connect(self._go_today)
        ftr.addWidget(self.btn_today)
        root.addLayout(ftr)

        self._render_grid()

    def _prev_month(self):
        self.view_date = self.view_date.addMonths(-1)
        self._render_grid()

    def _next_month(self):
        self.view_date = self.view_date.addMonths(1)
        self._render_grid()

    def _go_today(self):
        self.current_date = QDate.currentDate()
        self.view_date = QDate(self.current_date.year(), self.current_date.month(), 1)
        self._render_grid()

    def _render_grid(self):
        self.lbl_month_year.setText(self.view_date.toString("MMMM yyyy"))
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        first_day_col = self.view_date.dayOfWeek() - 1
        days_in_month = self.view_date.daysInMonth()
        prev_month = self.view_date.addMonths(-1)
        days_in_prev = prev_month.daysInMonth()

        day_num = 1
        next_day = 1
        for row in range(6):
            for col in range(7):
                btn = QPushButton()
                btn.setFixedSize(36, 26)
                if row == 0 and col < first_day_col:
                    p_day = days_in_prev - (first_day_col - col - 1)
                    btn.setText(str(p_day))
                    btn.setObjectName("calDayOther")
                elif day_num <= days_in_month:
                    btn.setText(str(day_num))
                    if (self.view_date.year() == self.current_date.year() and
                        self.view_date.month() == self.current_date.month() and
                        day_num == self.current_date.day()):
                        btn.setObjectName("calDayActive")
                    else:
                        btn.setObjectName("calDay")
                    day_num += 1
                else:
                    btn.setText(str(next_day))
                    btn.setObjectName("calDayOther")
                    next_day += 1
                self.grid.addWidget(btn, row, col)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Notification Card Item (Matching Screenshot 4)
# --------------------------------------------------------------------------- #
class NotifCardItem(QFrame):
    dismissed = Signal()

    def __init__(self, notif: dict, theme, parent=None):
        super().__init__(parent)
        self.notif = notif
        self.theme = theme
        self.setObjectName("notifCardItem")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # 36x36px Gradient Badge Icon
        icon_box = QLabel()
        icon_box.setFixedSize(36, 36)
        icon_box.setAlignment(Qt.AlignCenter)
        icon_box.setStyleSheet(f"""
            background: {theme.accent_gradient if hasattr(theme, 'accent_gradient') else 'qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5)'};
            border-radius: 6px;
            font-size: 18px;
        """)
        icon_sym = "🚀" if "1.0" in notif.get("summary", "") or "LinOS" in notif.get("app_name", "") else "🛍️"
        icon_box.setText(icon_sym)
        layout.addWidget(icon_box)

        # Text Content
        txt_box = QVBoxLayout()
        txt_box.setSpacing(2)

        hdr_row = QHBoxLayout()
        lbl_title = QLabel(notif.get("summary", _("Notification")))
        lbl_title.setStyleSheet("font-weight: 700; font-size: 12.5px; color: #ffffff;")
        hdr_row.addWidget(lbl_title)
        hdr_row.addStretch(1)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(16, 16)
        btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        btn_close.setStyleSheet(f"background: transparent; border: none; color: {theme.text_secondary}; font-size: 11px;")
        btn_close.clicked.connect(self.dismissed)
        hdr_row.addWidget(btn_close)
        txt_box.addLayout(hdr_row)

        lbl_body = QLabel(notif.get("body", ""))
        lbl_body.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11.5px;")
        lbl_body.setWordWrap(True)
        txt_box.addWidget(lbl_body)

        lbl_time = QLabel(notif.get("time_str", _("Just now")))
        lbl_time.setStyleSheet(f"color: {theme.text_muted}; font-size: 10.5px; margin-top: 2px;")
        txt_box.addWidget(lbl_time)

        layout.addLayout(txt_box, 1)


# --------------------------------------------------------------------------- #
# Notification Center Flyout (#notification-center - Matching Screenshot 4)
# --------------------------------------------------------------------------- #
class NotificationCenterFlyout(QFrame):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("notifCenterPanel")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(360, 360)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        # Header with Clear All button
        hdr = QHBoxLayout()
        lbl_title = QLabel(_("Notifications"))
        lbl_title.setStyleSheet("font-weight: 700; font-size: 14px; color: #ffffff;")
        hdr.addWidget(lbl_title)
        hdr.addStretch(1)

        self.btn_clear = QPushButton(_("Clear All"))
        self.btn_clear.setStyleSheet(f"background: transparent; border: none; color: {theme.accent}; font-weight: 600; font-size: 12px;")
        self.btn_clear.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_clear.clicked.connect(self._clear_all)
        hdr.addWidget(self.btn_clear)
        root.addLayout(hdr)

        # Divider line
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {theme.border}; margin-bottom: 4px;")
        root.addWidget(div)

        # Scroll Area for notifications
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.container)
        root.addWidget(self.scroll, 1)

        self._empty_label = QLabel(_("No new notifications"), alignment=Qt.AlignCenter)
        self._empty_label.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12px; padding: 20px;")
        self.list_layout.insertWidget(0, self._empty_label)

        # Populate default welcome notifications matching Screenshot 4
        self._seed_default_notifications()

    def _seed_default_notifications(self):
        defaults = [
            {
                "app_name": "LinOS",
                "summary": "LinOS 1.0 Başlatıldı",
                "body": "Debian tabanlı LinOS Masaüstü Ortamı hazır.",
                "time_str": _("Just now"),
            },
            {
                "app_name": "Store",
                "summary": "LinOS Mağaza Hazır",
                "body": "Yeni yazılımları keşfedin veya güncellemeleri kontrol edin.",
                "time_str": _("Just now"),
            }
        ]
        for notif in reversed(defaults):
            self.add_notification(notif)

    def _clear_all(self):
        self.bridge.clear_notifications()
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget() and item.widget() != self._empty_label:
                item.widget().deleteLater()
        self._empty_label.show()

    def add_notification(self, notif: dict):
        self._empty_label.hide()
        card = NotifCardItem(notif, self.theme, self)
        card.dismissed.connect(lambda: self._remove_card(card))
        self.list_layout.insertWidget(0, card)

    def _remove_card(self, card):
        card.deleteLater()
        QTimer.singleShot(100, self._check_empty)

    def _check_empty(self):
        if self.list_layout.count() <= 1:
            self._empty_label.show()

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()


# --------------------------------------------------------------------------- #
# Launcher (application grid overlay)
# --------------------------------------------------------------------------- #
class Launcher(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("launcher")
        self.setVisible(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 30, 40, 30)
        root.setSpacing(16)

        self.search = QLineEdit()
        self.search.setObjectName("launcherSearch")
        self.search.setPlaceholderText(_("Search applications…"))
        self.search.textChanged.connect(self._filter)
        self.search.setMinimumHeight(42)
        root.addWidget(self.search)

        self.cat_row = QHBoxLayout()
        root.addLayout(self.cat_row)
        self._cat_buttons = {}

        self.scroll_area = QWidget()
        self.grid = QGridLayout(self.scroll_area)
        self.grid.setSpacing(12)
        root.addWidget(self.scroll_area, 1)

        self._cards = []
        self._build()
        self.search.setFocus()

    def _build(self):
        from src.linos_shell.services.apps_manager import apps_manager
        cats = apps_manager.categories
        for c in cats:
            label = _("All") if c == apps_manager.ALL else c
            b = QPushButton(label)
            b.setObjectName("launcherCatBtn")
            b.clicked.connect(lambda _=False, cat=c: self._filter(self.search.text(), cat))
            self._cat_buttons[c] = b
            self.cat_row.addWidget(b)
        self._populate(apps_manager.apps)

    def _populate(self, apps):
        for card in self._cards:
            card.setParent(None)
        self._cards.clear()
        cols = 6
        for i, app in enumerate(apps):
            card = QToolButton()
            card.setObjectName("appCard")
            card.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            icon = QIcon.fromTheme(app.get("icon", ""))
            if icon.isNull():
                icon = QIcon.fromTheme("application-x-executable")
            card.setIcon(icon)
            card.setText(app.get("name", ""))
            card.setToolTip(app.get("comment", ""))
            card.setIconSize(QSize(48, 48))
            card.setCursor(QCursor(Qt.PointingHandCursor))
            card.setMinimumSize(110, 100)
            card.clicked.connect(lambda _=False, e=app.get("exec", ""): self._launch(e))
            self.grid.addWidget(card, i // cols, i % cols)
            self._cards.append(card)

    def _filter(self, text, category=None):
        from src.linos_shell.services.apps_manager import apps_manager
        results = apps_manager.search(text or "", category or apps_manager.ALL)
        self._populate(results)

    def _launch(self, exec_cmd):
        self.bridge.launch_app(exec_cmd)
        self.hide()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)

    def showEvent(self, event):
        self.search.clear()
        self._filter("")
        self.search.setFocus()
        super().showEvent(event)


# --------------------------------------------------------------------------- #
# Notifications
# --------------------------------------------------------------------------- #
class NotificationCard(QFrame):
    dismissed = Signal(int)

    def __init__(self, notif, theme, parent=None):
        super().__init__(parent)
        self.notif = notif
        self.theme = theme
        self.setObjectName("notifCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)
        title = QLabel(f"<b>{notif.get('app_name','')}</b>  ·  {notif.get('time_str','')}")
        title.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px;")
        body = QLabel(f"<b>{notif.get('summary','')}</b><br>{notif.get('body','')}")
        body.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(body)

        timeout = notif.get("timeout_ms", 5000)
        if timeout and notif.get("urgency", 1) < 2:
            QTimer.singleShot(timeout, lambda: self.dismissed.emit(notif.get("id", -1)))

    def mousePressEvent(self, event):
        self.dismissed.emit(self.notif.get("id", -1))


class NotificationStack(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setWindowFlags(Qt.FramelessWindowHint)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addStretch(1)
        self.cards = {}

    def add(self, notif):
        card = NotificationCard(notif, self.theme, self)
        card.dismissed.connect(self.remove)
        self.layout().insertWidget(0, card)
        self.cards[notif.get("id")] = card

    def remove(self, nid):
        card = self.cards.pop(nid, None)
        if card:
            card.setParent(None)


# --------------------------------------------------------------------------- #
# OSD (On-Screen Display for Volume / Brightness)
# --------------------------------------------------------------------------- #
class OSD(QWidget):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("osd")
        self.setFixedSize(220, 70)

        layout = QVBoxLayout(self)
        self.label = QLabel("", alignment=Qt.AlignCenter)
        self.label.setStyleSheet("font-size: 14px; font-weight: bold;")
        layout.addWidget(self.label)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)
        self.hide()

    def show_osd(self, data: dict):
        if data.get("type") == "volume":
            muted = data.get("muted")
            self.label.setText(
                _("Volume muted") if muted else _("Volume: {v}", v=data.get("value"))
            )
        else:
            self.label.setText(_("Brightness: {v}", v=data.get("value")))
        self._hide_timer.start(1000)
        self.show()
