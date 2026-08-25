"""
LinOS Desktop Environment - Native Qt6 Widgets
Panel, Dock, Launcher, Wallpaper, Notification stack and OSD. All widgets
are pure PySide6 and talk to the system exclusively through ServiceBridge,
so they remain fully decoupled from the web shell.
"""

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLineEdit, QMenu, QToolButton, QFrame, QSizePolicy, QApplication,
)
from PySide6.QtCore import Qt, QTimer, QSize, Signal, QDateTime
from PySide6.QtGui import QPixmap, QIcon, QCursor

from src.linos_shell.i18n import _


# --------------------------------------------------------------------------- #
# Wallpaper
# --------------------------------------------------------------------------- #
class WallpaperLayer(QLabel):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self._path = ""
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background: #000;")

    def set_wallpaper(self, path: str):
        if not path or path == self._path:
            return
        self._path = path
        self._rescale()

    def _rescale(self):
        if not self._path:
            return
        pm = QPixmap(self._path)
        if pm.isNull():
            return
        scaled = pm.scaled(
            self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
        )
        self.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()


# --------------------------------------------------------------------------- #
# Panel
# --------------------------------------------------------------------------- #
class Panel(QWidget):
    """LinOS top/bottom panel.

    Variants:
      - "single_bottom": classic one-bar shell (launcher + tray + clock + power)
      - "top":           upper bar used in dual mode (launcher + workspaces +
                         center clock + status pill + notifications)
      - "dual_bottom":   lower bar used in dual mode (apps live in the dock
                         above; only the power button is shown here)
    """

    open_launcher = Signal()

    def __init__(self, bridge, theme, variant="single_bottom", parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.variant = variant
        self._vol = None
        self._clock_state = None
        self.height_hint = int(theme.config.get("panel.height", 50))
        self.setFixedHeight(self.height_hint)
        self.setStyleSheet(
            f"background: {theme.surface}; border-top: 1px solid {theme.border};"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        # ---- LEFT ----
        if variant in ("single_bottom", "top"):
            self.launcher_btn = QPushButton("LinOS")
            self.launcher_btn.setStyleSheet(
                f"font-weight: bold; color: {theme.accent}; font-size: 15px;"
            )
            self.launcher_btn.setCursor(QCursor(Qt.PointingHandCursor))
            self.launcher_btn.clicked.connect(self.open_launcher)
            layout.addWidget(self.launcher_btn)

        if variant == "top":
            self._add_workspaces(layout)

        layout.addStretch(1)

        # ---- CENTER (dual-mode top panel clock/date) ----
        if variant == "top":
            self.clock = QLabel()
            self.clock.setAlignment(Qt.AlignCenter)
            layout.addWidget(self.clock, 1)

        layout.addStretch(1)

        # ---- RIGHT ----
        if variant in ("single_bottom", "top"):
            self.net_btn = QPushButton()
            self.vol_btn = QPushButton()
            self.bat_btn = QPushButton()
            self.notif_btn = QPushButton()
            for b in (self.net_btn, self.vol_btn, self.bat_btn, self.notif_btn):
                b.setFixedHeight(self.height_hint - 12)
                b.setCursor(QCursor(Qt.PointingHandCursor))
                layout.addWidget(b)
            self.net_btn.clicked.connect(lambda: self.bridge.toggle_wifi())
            self.notif_btn.clicked.connect(lambda: self.bridge.toggle_dnd())
            self.bat_btn.clicked.connect(self._battery_menu)
            if variant == "single_bottom":
                self.clock = QLabel()
                layout.addWidget(self.clock)

        if variant in ("single_bottom", "dual_bottom"):
            self.power_btn = QPushButton("⏻")
            self.power_btn.setFixedHeight(self.height_hint - 12)
            self.power_btn.setStyleSheet(f"color: {theme.accent}; font-size: 16px;")
            self.power_btn.setCursor(QCursor(Qt.PointingHandCursor))
            self.power_btn.clicked.connect(self._power_menu)
            layout.addWidget(self.power_btn)

        # live clock
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._tick_clock)
        self._clock_timer.start()
        self._tick_clock()

    # ---- workspace dots (decorative, dual-mode top panel) ----
    def _add_workspaces(self, layout):
        self.ws_btns = []
        for i in range(4):
            b = QPushButton("•")
            b.setFixedSize(20, 20)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.clicked.connect(lambda _=False, idx=i: self._set_workspace(idx))
            layout.addWidget(b)
            self.ws_btns.append(b)
        self._active_ws = 0
        self._refresh_ws()

    def _set_workspace(self, idx):
        self._active_ws = idx
        self._refresh_ws()

    def _refresh_ws(self):
        for i, b in enumerate(self.ws_btns):
            b.setStyleSheet(
                f"color: {self.theme.accent if i == self._active_ws else self.theme.text_secondary};"
                f"font-size: 14px;"
            )

    def _tick_clock(self):
        if not hasattr(self, "clock"):
            return
        now = QDateTime.currentDateTime()
        self.clock.setText(now.toString("dddd, d MMMM • HH:mm"))

    def _battery_menu(self):
        menu = QMenu(self)
        for prof, label in (
            ("power-saver", _("Power Saver")),
            ("balanced", _("Balanced")),
            ("performance", _("Performance")),
        ):
            act = menu.addAction(label)
            act.triggered.connect(lambda _=False, p=prof: self.bridge.set_battery_profile(p))
        menu.exec(self.bat_btn.mapToGlobal(self.bat_btn.rect().bottomLeft()))

    def _power_menu(self):
        menu = QMenu(self)
        for label, action in (
            (_("Lock"), "lock"),
            (_("Suspend"), "suspend"),
            (_("Restart"), "reboot"),
            (_("Shut Down"), "poweroff"),
            (_("Log Out"), "logout"),
        ):
            act = menu.addAction(label)
            act.triggered.connect(lambda _=False, a=action: self.bridge.power_action(a))
        menu.exec(self.power_btn.mapToGlobal(self.power_btn.rect().bottomRight()))

    def wheelEvent(self, event):
        if not hasattr(self, "vol_btn"):
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        cur = self._vol or 50
        new = max(0, min(150, cur + (5 if delta > 0 else -5)))
        self.bridge.set_volume(new)

    def update_state(self, state: dict):
        self._clock_state = state
        if hasattr(self, "net_btn"):
            net = state.get("network", {})
            enabled = net.get("wifi_enabled")
            self.net_btn.setText(
                _("Wi-Fi: {ssid}", ssid=net.get("ssid", "-")) if enabled else _("Wi-Fi: Off")
            )
            self.net_btn.setStyleSheet(
                f"color: {self.theme.text if enabled else self.theme.text_secondary};"
            )
        if hasattr(self, "vol_btn"):
            aud = state.get("audio", {})
            self._vol = aud.get("volume", 50)
            self.vol_btn.setText(
                _("Muted") if aud.get("muted") else _("Volume: {v}%", v=self._vol)
            )
        if hasattr(self, "bat_btn"):
            bat = state.get("battery", {})
            if bat.get("present"):
                ch = "⚡" if bat.get("charging") else ""
                self.bat_btn.setText(_("Battery: {pct}%", pct=bat.get("percentage", 0)) + ch)
            else:
                self.bat_btn.setText(_("No Battery"))
        if hasattr(self, "notif_btn"):
            notif = state.get("notifications", {})
            self.notif_btn.setText(
                _("Notifications ({n})", n=notif.get("count", 0))
                + (" " + _("Do Not Disturb") if notif.get("dnd") else "")
            )


# --------------------------------------------------------------------------- #
# Dock
# --------------------------------------------------------------------------- #
class Dock(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.size_hint = int(theme.config.get("dock.size", 52))
        self.position = theme.config.get("dock.position", "bottom")
        vertical = self.position in ("left", "right")

        self.setStyleSheet(
            f"background: {theme.surface}; border: 1px solid {theme.border};"
            f"border-radius: {theme.radius}px;"
        )
        if vertical:
            self.setFixedWidth(self.size_hint)
            layout = QVBoxLayout(self)
        else:
            self.setFixedHeight(self.size_hint)
            layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        pinned = theme.config.get("dock.pinnedApps", [])
        apps = {a["id"]: a for a in self._all_apps()}
        for pid in pinned:
            app = apps.get(pid)
            if not app:
                continue
            btn = QToolButton()
            btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon if not vertical else Qt.ToolButtonIconOnly)
            btn.setIcon(self._icon(app.get("icon", ""), app.get("name", "?")))
            btn.setText(app.get("name", "") if not vertical else "")
            btn.setToolTip(app.get("name", ""))
            btn.setAutoRaise(True)
            btn.setIconSize(QSize(self.size_hint - 18, self.size_hint - 18))
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _=False, e=app.get("exec", ""): self.bridge.launch_app(e))
            layout.addWidget(btn)
        layout.addStretch(1)

    def _all_apps(self):
        from src.linos_shell.services.apps_manager import apps_manager
        return apps_manager.apps

    def _icon(self, name: str, fallback: str):
        icon = QIcon.fromTheme(name)
        if icon.isNull():
            return QIcon.fromTheme("application-x-executable")
        return icon


# --------------------------------------------------------------------------- #
# Launcher (application grid overlay)
# --------------------------------------------------------------------------- #
class Launcher(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setStyleSheet(f"background: {theme.translucent(theme.bg, 0.92)};")
        self.setVisible(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(40, 30, 40, 30)
        root.setSpacing(16)

        self.search = QLineEdit()
        self.search.setPlaceholderText(_("Search applications…"))
        self.search.textChanged.connect(self._filter)
        self.search.setMinimumHeight(40)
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
            b.clicked.connect(lambda _=False, cat=c: self._filter(self.search.text(), cat))
            self._cat_buttons[c] = b
            self.cat_row.addWidget(b)
        self._populate(apps_manager.apps)

    def _populate(self, apps):
        for card in self._cards:
            card.setParent(None)
        self._cards.clear()
        cols = 5
        for i, app in enumerate(apps):
            card = QToolButton()
            card.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            card.setIcon(self._icon(app.get("icon", "")))
            card.setText(app.get("name", ""))
            card.setToolTip(app.get("comment", ""))
            card.setIconSize(QSize(48, 48))
            card.setCursor(QCursor(Qt.PointingHandCursor))
            card.setMinimumSize(110, 100)
            card.clicked.connect(lambda _=False, e=app.get("exec", ""): self._launch(e))
            self.grid.addWidget(card, i // cols, i % cols)
            self._cards.append(card)

    def _icon(self, name):
        icon = QIcon.fromTheme(name)
        return icon if not icon.isNull() else QIcon.fromTheme("application-x-executable")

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
        self.setStyleSheet(
            f"background: {theme.surface}; border: 1px solid {theme.border};"
            f"border-radius: {theme.radius}px; padding: 8px;"
        )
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
# OSD
# --------------------------------------------------------------------------- #
class OSD(QWidget):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setFixedSize(220, 70)
        self.setStyleSheet(
            f"background: {theme.surface}; border: 1px solid {theme.border};"
            f"border-radius: {theme.radius}px;"
        )
        layout = QVBoxLayout(self)
        self.label = QLabel("", alignment=Qt.AlignCenter)
        self.label.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(self.label)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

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
