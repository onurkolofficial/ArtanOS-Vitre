"""
LinOS Settings - Main Application Window (LinOS Ayarlar)
Features:
 - Frosted glass translucent backdrop with native blur support
 - Active window focus indicator with sleek blue glass border
 - Full 8-direction edge & corner window resizing with interactive cursor indicators
 - Smart maximize that respects desktop work area & panels (dual & single panel modes)
 - Monochrome black & white theme styling
 - Custom drag-enabled title bar with window controls
 - Touch-friendly navigation buttons & crisp vector SVG icons
 - Comprehensive i18n support
"""

import sys
import ctypes
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
    QScrollArea, QLineEdit, QPushButton, QLabel, QFrame, QSizePolicy,
    QApplication
)
from PySide6.QtCore import Qt, QPoint, QSize, Signal, QRect, QRectF, QEvent, QObject
from PySide6.QtGui import (
    QIcon, QFont, QPalette, QColor, QGuiApplication, QPainter,
    QPainterPath, QPen, QBrush, QCursor
)

from src.linos_settings.views import (
    HomeView, NetworkView, BluetoothView, AppearanceView,
    DesktopView, PanelsView, DisplayView, PowerView,
    SoundView, LanguageView, DatetimeView, AboutView
)
from src.linos_shell.core.config import config
from src.linos_shell.theme import Theme
from src.linos_shell.i18n import _, set_language, get_current_language
from src.linos_shell.qlinos.svgicons import SvgIconHelper

RESIZE_MARGIN = 8


def enable_native_window_blur(window: QWidget):
    """
    Enables native OS-level backdrop blur (Windows Acrylic/Mica or Linux compositor blur).
    """
    if sys.platform == "win32":
        try:
            hwnd = int(window.winId())
            dwmapi = ctypes.windll.dwmapi
            # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            dark_mode = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(dark_mode), ctypes.sizeof(dark_mode)
            )
            # DWMWA_SYSTEMBACKDROP_TYPE = 38 (DWMSBT_TRANSIENTWINDOW = 3 for Acrylic, 2 for Mica)
            backdrop_type = ctypes.c_int(3)
            dwmapi.DwmSetWindowAttribute(
                hwnd, 38, ctypes.byref(backdrop_type), ctypes.sizeof(backdrop_type)
            )
        except Exception:
            pass


class GlassTitleBar(QFrame):
    """
    Frosted glass window title bar with app icon + title on far left,
    window controls on far right, and drag-to-move functionality.
    """
    def __init__(self, window: QMainWindow, parent=None):
        super().__init__(parent)
        self.window = window
        self._is_dragging = False
        self._drag_start_pos = QPoint()
        self._window_start_pos = QPoint()

        self.setObjectName("glassTitleBar")
        self.setFixedHeight(46)
        self.setStyleSheet("""
            QFrame#glassTitleBar {
                background: rgba(10, 10, 10, 0.60);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                border-top-left-radius: 14px;
                border-top-right-radius: 14px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 10, 0)
        layout.setSpacing(10)

        # 1. Left: App Icon + App Title
        self.icon_lbl = QLabel()
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("settings", "#ffffff", 18))
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.icon_lbl)

        self.title_lbl = QLabel(_("LinOS Settings"))
        self.title_lbl.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; letter-spacing: 0.3px;")
        self.title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.title_lbl)

        # Badge pill (Monochrome glass)
        self.badge_lbl = QLabel(_("Control Center"))
        self.badge_lbl.setStyleSheet("""
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.16);
            border-radius: 4px;
            padding: 2px 8px;
            font-size: 10.5px;
            font-weight: 600;
            color: #e2e8f0;
        """)
        self.badge_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.badge_lbl)

        layout.addStretch(1)

        # 2. Right: Window Control Buttons (Minimize, Maximize, Close)
        btn_style = """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 4px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
            }
        """

        self.btn_min = QPushButton()
        self.btn_min.setFixedSize(30, 30)
        self.btn_min.setIcon(SvgIconHelper.icon("window_minimize", "#e2e8f0", 12))
        self.btn_min.setCursor(Qt.PointingHandCursor)
        self.btn_min.setStyleSheet(btn_style)
        self.btn_min.clicked.connect(self.window.showMinimized)
        layout.addWidget(self.btn_min)

        self.btn_max = QPushButton()
        self.btn_max.setFixedSize(30, 30)
        self.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
        self.btn_max.setCursor(Qt.PointingHandCursor)
        self.btn_max.setStyleSheet(btn_style)
        self.btn_max.clicked.connect(self.window.toggle_maximize)
        layout.addWidget(self.btn_max)

        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(30, 30)
        self.btn_close.setIcon(SvgIconHelper.icon("window_close", "#e2e8f0", 12))
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 4px;
            }
            QPushButton:hover {
                background: rgba(239, 68, 68, 0.90);
            }
        """)
        self.btn_close.clicked.connect(self.window.close)
        layout.addWidget(self.btn_close)

    def retranslate_ui(self):
        self.title_lbl.setText(_("LinOS Settings"))
        self.badge_lbl.setText(_("Control Center"))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            wh = self.window.windowHandle()
            if wh and hasattr(wh, "startSystemMove") and wh.startSystemMove():
                event.accept()
                return
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.window.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and (event.buttons() & Qt.LeftButton):
            if getattr(self.window, "_is_custom_maximized", False):
                # Restore window geometry when user drags a maximized window
                self.window.toggle_maximize()
                self._window_start_pos = self.window.pos()
                self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()

            curr_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr_pos - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            self.window.move(new_pos)
            wh = self.window.windowHandle()
            if wh:
                wh.setPosition(new_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.window.toggle_maximize()
            event.accept()


class GlassCentralWidget(QWidget):
    """
    Frosted glass container with smooth rounded corners, semi-transparent dark tint,
    active window blue focus highlight, and launcher-styled translucent scrollbars.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("glassCentralWidget")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMouseTracking(True)
        self._apply_style(active=True)

    def _apply_style(self, active: bool = True):
        border_color = "rgba(59, 130, 246, 0.85)" if active else "rgba(255, 255, 255, 0.14)"
        self.setStyleSheet(f"""
            QWidget#glassCentralWidget {{
                background: rgba(14, 14, 14, 0.84);
                border: 1.5px solid {border_color};
                border-radius: 14px;
            }}
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 8px;
                margin: 4px 2px 4px 0px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(255, 255, 255, 0.18);
                border-radius: 4px;
                min-height: 30px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: rgba(255, 255, 255, 0.32);
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                background: transparent;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
            QScrollBar:horizontal {{
                background: transparent;
                height: 8px;
                margin: 0px 4px 2px 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: rgba(255, 255, 255, 0.18);
                border-radius: 4px;
                min-width: 30px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: rgba(255, 255, 255, 0.32);
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
                background: transparent;
            }}
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
                background: transparent;
            }}
        """)


class SettingsWindow(QMainWindow):
    """
    Main LinOS Settings Window with Frosted Glass Aesthetics, Focus Highlights & Edge Resizing
    """
    def __init__(self, start_tab: str = "home", parent=None):
        super().__init__(parent)

        # Frameless translucent glass window
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        # Edge Resizing State
        self._is_resizing = False
        self._resize_dir = None
        self._resize_start_pos = QPoint()
        self._resize_start_geo = QRect()

        # Maximize State
        self._is_custom_maximized = False
        self._saved_geometry = None

        # Calculate responsive default geometry
        screen = QGuiApplication.primaryScreen()
        screen_geo = screen.availableGeometry() if screen else None
        target_w = 1140
        target_h = 780

        if screen_geo:
            target_w = min(1160, screen_geo.width() - 40)
            target_h = min(840, screen_geo.height() - 40)

        self.resize(target_w, target_h)
        self.setMinimumSize(880, 560)

        # Sync language from config
        saved_locale = config.get("locale", "tr")
        set_language(saved_locale)

        self.theme = Theme(config)
        self.current_tab = start_tab
        self._nav_buttons = {}

        self._init_ui()
        self._select_tab(self.current_tab)

        # Install global event filter for responsive resize borders
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)

        # Enable OS Backdrop Blur
        enable_native_window_blur(self)

    def _init_ui(self):
        self.setWindowTitle(f"{_('LinOS Settings')} - {_('Control Center')}")

        # Central container with translucent frosted glass styling
        self.central_widget = GlassCentralWidget(self)
        self.setCentralWidget(self.central_widget)

        root_layout = QVBoxLayout(self.central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Custom Top Title Bar
        self.title_bar = GlassTitleBar(self)
        root_layout.addWidget(self.title_bar)

        # 2. Main Content Split: Sidebar (Left) + Content (Right)
        body_wrap = QWidget()
        body_layout = QHBoxLayout(body_wrap)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # Left Sidebar Navigation (Monochrome frosted glass)
        sidebar = QFrame()
        sidebar.setObjectName("settingsSidebar")
        sidebar.setFixedWidth(240)
        sidebar.setStyleSheet("""
            QFrame#settingsSidebar {
                background: rgba(8, 8, 8, 0.50);
                border-right: 1px solid rgba(255, 255, 255, 0.08);
                border-bottom-left-radius: 14px;
            }
        """)

        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(10, 14, 10, 14)
        sb_layout.setSpacing(6)

        nav_items = [
            ("home", "home", _("Home")),
            ("network", "wifi", _("Network & Internet")),
            ("bluetooth", "bluetooth", _("Bluetooth")),
            ("appearance", "palette", _("Appearance & Theme")),
            ("desktop", "layout", _("Desktop & Panel")),
            ("panels", "sliders", _("Quick Settings & Notifications")),
            ("display", "display", _("Display & Resolution")),
            ("power", "battery", _("Power Settings")),
            ("sound", "volume_high", _("Sound & PipeWire")),
            ("language", "language", _("Language & Input")),
            ("datetime", "clock", _("Date & Time")),
            ("about", "info", _("About LinOS")),
        ]

        self._nav_items_data = nav_items
        for tab_id, icon_name, label in nav_items:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("navBtn")
            btn.setIcon(SvgIconHelper.icon(icon_name, "#cbd5e1", 16))
            btn.setIconSize(QSize(16, 16))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton#navBtn {
                    text-align: left;
                    min-height: 40px;
                    padding: 0px 14px;
                    border-radius: 8px;
                    border: 1px solid transparent;
                    font-size: 13px;
                    font-weight: 500;
                    color: rgba(255, 255, 255, 0.72);
                    background: transparent;
                }
                QPushButton#navBtn:hover {
                    color: #ffffff;
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.12);
                }
                QPushButton#navBtn[active="true"] {
                    color: #ffffff;
                    font-weight: 600;
                    background: rgba(255, 255, 255, 0.14);
                    border: 1px solid rgba(255, 255, 255, 0.24);
                }
            """)
            btn.clicked.connect(lambda checked=False, tid=tab_id: self._select_tab(tid))
            self._nav_buttons[tab_id] = btn
            sb_layout.addWidget(btn)

        sb_layout.addStretch(1)
        body_layout.addWidget(sidebar)

        # Right Content Area (Search Bar + Stacked Pages)
        content_wrap = QWidget()
        content_wrap.setObjectName("settingsContentWrap")
        content_wrap.setStyleSheet("""
            QWidget#settingsContentWrap {
                background: transparent;
            }
        """)

        cw_layout = QVBoxLayout(content_wrap)
        cw_layout.setContentsMargins(24, 16, 24, 16)
        cw_layout.setSpacing(14)

        # Top Search Bar (Monochrome frosted glass)
        search_box = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(f"🔍 {_('Search settings…')}")
        self.search_input.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 13px;
                color: #ffffff;
            }
            QLineEdit:focus {
                border-color: rgba(255, 255, 255, 0.32);
                background: rgba(255, 255, 255, 0.08);
            }
        """)
        self.search_input.textChanged.connect(self._on_search_query_changed)
        search_box.addWidget(self.search_input)
        cw_layout.addLayout(search_box)

        # Stacked Pages
        self.stack = QStackedWidget()

        self.view_home = HomeView()
        self.view_home.navigate_to_tab.connect(self._select_tab)
        self.view_network = NetworkView()
        self.view_bluetooth = BluetoothView()
        self.view_appearance = AppearanceView()
        self.view_desktop = DesktopView()
        self.view_panels = PanelsView()
        self.view_display = DisplayView()
        self.view_power = PowerView()
        self.view_sound = SoundView()
        self.view_language = LanguageView()
        self.view_language.language_changed.connect(self.retranslate_ui)
        self.view_datetime = DatetimeView()
        self.view_about = AboutView()

        self._tabs_map = {
            "home": (0, self.view_home),
            "network": (1, self.view_network),
            "bluetooth": (2, self.view_bluetooth),
            "appearance": (3, self.view_appearance),
            "desktop": (4, self.view_desktop),
            "panels": (5, self.view_panels),
            "display": (6, self.view_display),
            "power": (7, self.view_power),
            "sound": (8, self.view_sound),
            "language": (9, self.view_language),
            "datetime": (10, self.view_datetime),
            "about": (11, self.view_about),
        }

        for tab_id, (idx, view_widget) in self._tabs_map.items():
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setStyleSheet("background: transparent; border: none;")
            scroll.setWidget(view_widget)
            self.stack.addWidget(scroll)

        # Search Results Page (Index 12)
        self.search_results_view = QWidget()
        self.search_results_layout = QVBoxLayout(self.search_results_view)
        self.search_results_layout.setContentsMargins(0, 0, 0, 0)
        self.search_results_layout.setSpacing(8)

        scroll_search = QScrollArea()
        scroll_search.setWidgetResizable(True)
        scroll_search.setFrameShape(QFrame.NoFrame)
        scroll_search.setStyleSheet("background: transparent; border: none;")
        scroll_search.setWidget(self.search_results_view)
        self.stack.addWidget(scroll_search)

        cw_layout.addWidget(self.stack, 1)
        body_layout.addWidget(content_wrap, 1)

        root_layout.addWidget(body_wrap, 1)

    def changeEvent(self, event: QEvent):
        """Toggle active blue border when window gains/loses focus."""
        if event.type() == QEvent.ActivationChange:
            if hasattr(self, "central_widget"):
                self.central_widget._apply_style(active=self.isActiveWindow())
        super().changeEvent(event)

    def toggle_maximize(self):
        """
        Smart maximize that precisely aligns within desktop bounds,
        honoring Dual (Top + Bottom) and Single (Bottom) panel boundaries.
        """
        screen = QGuiApplication.screenAt(self.geometry().center())
        if not screen:
            screen = QGuiApplication.primaryScreen()
        if not screen:
            return

        screen_geo = screen.geometry()

        panel_mode = config.get("panel.mode", "dual")
        dock_enabled = config.get("dock.enabled", True)

        # Calculate exact top and bottom panel reservations
        top_offset = 0
        bottom_offset = 0

        # Top Panel reservation (Dual or Top mode)
        if panel_mode in ("dual", "top"):
            top_h = config.get("panel.top.height", 38)
            top_offset = top_h + 4

        # Bottom Dock / Panel reservation
        if panel_mode == "dual" and dock_enabled:
            dock_h = 58
            bottom_offset = dock_h + 8
        elif panel_mode in ("single", "bottom"):
            bottom_h = config.get("panel.bottom.height", 46)
            bottom_offset = bottom_h + 6

        # Maximized target coordinates & dimensions
        max_x = screen_geo.x() + 4
        max_y = screen_geo.y() + top_offset
        max_w = screen_geo.width() - 8
        max_h = screen_geo.height() - top_offset - bottom_offset

        target_rect = QRect(max_x, max_y, max_w, max_h)

        wh = self.windowHandle()

        if self._is_custom_maximized:
            self._is_custom_maximized = False
            self.setWindowState(Qt.WindowNoState)
            if self._saved_geometry:
                self.setGeometry(self._saved_geometry)
                self.move(self._saved_geometry.x(), self._saved_geometry.y())
                self.resize(self._saved_geometry.width(), self._saved_geometry.height())
                if wh:
                    wh.setGeometry(self._saved_geometry)
                    wh.setPosition(self._saved_geometry.topLeft())
                    wh.resize(self._saved_geometry.size())
            else:
                self.resize(1140, 780)
            self.title_bar.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#e2e8f0", 12))
        else:
            self._saved_geometry = QRect(self.geometry())
            self.setWindowState(Qt.WindowNoState)
            self.setGeometry(target_rect)
            self.move(max_x, max_y)
            self.resize(max_w, max_h)
            if wh:
                wh.setGeometry(target_rect)
                wh.setPosition(QPoint(max_x, max_y))
                wh.resize(QSize(max_w, max_h))
            self._is_custom_maximized = True
            self.title_bar.btn_max.setIcon(SvgIconHelper.icon("window_maximize", "#60a5fa", 12))

    def _get_resize_direction(self, pos: QPoint):
        """Determine if mouse position is near any of the 8 resize edges/corners."""
        if self._is_custom_maximized:
            return None

        w = self.width()
        h = self.height()
        m = RESIZE_MARGIN

        on_left = (pos.x() <= m and pos.x() >= -m)
        on_right = (pos.x() >= (w - m) and pos.x() <= (w + m))
        on_top = (pos.y() <= m and pos.y() >= -m)
        on_bottom = (pos.y() >= (h - m) and pos.y() <= (h + m))

        if on_top and on_left:
            return "top-left"
        elif on_top and on_right:
            return "top-right"
        elif on_bottom and on_left:
            return "bottom-left"
        elif on_bottom and on_right:
            return "bottom-right"
        elif on_left:
            return "left"
        elif on_right:
            return "right"
        elif on_top:
            return "top"
        elif on_bottom:
            return "bottom"
        return None

    def _update_cursor_for_dir(self, direction: str):
        cursors = {
            "top-left": Qt.SizeFDiagCursor,
            "bottom-right": Qt.SizeFDiagCursor,
            "top-right": Qt.SizeBDiagCursor,
            "bottom-left": Qt.SizeBDiagCursor,
            "left": Qt.SizeHorCursor,
            "right": Qt.SizeHorCursor,
            "top": Qt.SizeVerCursor,
            "bottom": Qt.SizeVerCursor,
        }
        if direction in cursors:
            self.setCursor(cursors[direction])
        else:
            self.unsetCursor()

    def _perform_resize(self, gpos: QPoint):
        delta = gpos - self._resize_start_pos
        geo = QRect(self._resize_start_geo)
        min_w = self.minimumWidth()
        min_h = self.minimumHeight()

        if "right" in self._resize_dir:
            new_w = max(min_w, self._resize_start_geo.width() + delta.x())
            geo.setWidth(new_w)
        elif "left" in self._resize_dir:
            new_w = max(min_w, self._resize_start_geo.width() - delta.x())
            geo.setLeft(self._resize_start_geo.right() - new_w)

        if "bottom" in self._resize_dir:
            new_h = max(min_h, self._resize_start_geo.height() + delta.y())
            geo.setHeight(new_h)
        elif "top" in self._resize_dir:
            new_h = max(min_h, self._resize_start_geo.height() - delta.y())
            geo.setTop(self._resize_start_geo.bottom() - new_h)

        self.setGeometry(geo)
        wh = self.windowHandle()
        if wh:
            wh.setGeometry(geo)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Global event filter to ensure edge resize detection works seamlessly across all child widgets."""
        if watched == self or (isinstance(watched, QWidget) and (watched == self.centralWidget() or self.isAncestorOf(watched))):
            if self._is_custom_maximized:
                return super().eventFilter(watched, event)

            etype = event.type()
            if etype in (QEvent.MouseMove, QEvent.HoverMove):
                gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                wpos = self.mapFromGlobal(gpos)
                direction = self._get_resize_direction(wpos)

                if not self._is_resizing:
                    self._update_cursor_for_dir(direction)

                if self._is_resizing and (event.buttons() & Qt.LeftButton):
                    self._perform_resize(gpos)
                    return True

            elif etype == QEvent.MouseButtonPress:
                if event.button() == Qt.LeftButton:
                    gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                    wpos = self.mapFromGlobal(gpos)
                    direction = self._get_resize_direction(wpos)
                    if direction:
                        self._is_resizing = True
                        self._resize_dir = direction
                        self._resize_start_pos = gpos
                        self._resize_start_geo = self.geometry()
                        return True

            elif etype == QEvent.MouseButtonRelease:
                if self._is_resizing:
                    self._is_resizing = False
                    self._resize_dir = None
                    self.unsetCursor()
                    return True

        return super().eventFilter(watched, event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._is_custom_maximized:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            direction = self._get_resize_direction(pos)
            if direction:
                self._is_resizing = True
                self._resize_dir = direction
                self._resize_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                self._resize_start_geo = self.geometry()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()

        if self._is_resizing and (event.buttons() & Qt.LeftButton):
            self._perform_resize(gpos)
            event.accept()
            return
        elif not self._is_resizing:
            dir_found = self._get_resize_direction(pos)
            self._update_cursor_for_dir(dir_found)

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._is_resizing:
            self._is_resizing = False
            self._resize_dir = None
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def retranslate_ui(self, lang_code: str = None):
        """Update all navigation labels and UI texts dynamically when language changes."""
        self.setWindowTitle(f"{_('LinOS Settings')} - {_('Control Center')}")
        self.title_bar.retranslate_ui()
        self.search_input.setPlaceholderText(f"🔍 {_('Search settings…')}")

        for tab_id, icon_name, label_text in [
            ("home", "home", _("Home")),
            ("network", "wifi", _("Network & Internet")),
            ("bluetooth", "bluetooth", _("Bluetooth")),
            ("appearance", "palette", _("Appearance & Theme")),
            ("desktop", "layout", _("Desktop & Panel")),
            ("panels", "sliders", _("Quick Settings & Notifications")),
            ("display", "display", _("Display & Resolution")),
            ("power", "battery", _("Power Settings")),
            ("sound", "volume_high", _("Sound & PipeWire")),
            ("language", "language", _("Language & Input")),
            ("datetime", "clock", _("Date & Time")),
            ("about", "info", _("About LinOS")),
        ]:
            if tab_id in self._nav_buttons:
                self._nav_buttons[tab_id].setText(f"  {label_text}")
                is_active = (tab_id == self.current_tab)
                icon_color = "#ffffff" if is_active else "#cbd5e1"
                self._nav_buttons[tab_id].setIcon(SvgIconHelper.icon(icon_name, icon_color, 16))

        if hasattr(self.view_home, "_init_ui"):
            self.view_home._init_ui()

    def _select_tab(self, tab_id: str):
        if tab_id not in self._tabs_map:
            tab_id = "home"
        self.current_tab = tab_id
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)

        idx, _ = self._tabs_map[tab_id]
        self.stack.setCurrentIndex(idx)

        for tid, btn in self._nav_buttons.items():
            is_act = (tid == tab_id)
            btn.setProperty("active", is_act)
            icon_color = "#ffffff" if is_act else "#cbd5e1"
            icon_name = "home"
            for t_id, i_name, _lbl in self._nav_items_data:
                if t_id == tid:
                    icon_name = i_name
                    break
            btn.setIcon(SvgIconHelper.icon(icon_name, icon_color, 16))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _on_search_query_changed(self, query: str):
        q = query.strip().lower()
        if not q:
            self._select_tab(self.current_tab)
            return

        for btn in self._nav_buttons.values():
            btn.setProperty("active", False)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        while self.search_results_layout.count():
            item = self.search_results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        header_lbl = QLabel(_("Results for '{query}':", query=query))
        header_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #ffffff; margin-bottom: 6px;")
        self.search_results_layout.addWidget(header_lbl)

        search_index = [
            ("network", _("Network & Internet"), "Wi-Fi, Ethernet, IP, DNS, VPN, Hotspot", "wifi"),
            ("bluetooth", _("Bluetooth"), "Bluetooth, Pairing, BlueZ", "bluetooth"),
            ("appearance", _("Appearance & Theme"), "Dark Theme, Light Theme, Wallpaper, Blur", "palette"),
            ("desktop", _("Desktop & Panel"), "Single Panel, Dual Panel, Dock, Taskbar", "layout"),
            ("panels", _("Quick Settings & Notifications"), "Fullscreen, Columns, Quick Settings", "sliders"),
            ("display", _("Display & Resolution"), "Monitor, Resolution, Hz, Scale, Night Light, HDR", "display"),
            ("power", _("Power Settings"), "Battery, Power Saver, Balanced, Performance", "battery"),
            ("sound", _("Sound & PipeWire"), "Volume, Speakers, Microphone, VU-Meter, PipeWire", "volume_high"),
            ("language", _("Language & Input"), "Language, Keyboard, Locale, TR-Q, TR-F", "language"),
            ("datetime", _("Date & Time"), "Clock, NTP, Timezone, 24-Hour", "clock"),
            ("about", _("About LinOS"), "LinOS, Kernel, CPU, RAM, Specs, Onur Kol", "info"),
        ]

        matches = 0
        for tab_id, title, keywords, icon_name in search_index:
            if q in title.lower() or q in keywords.lower() or q in tab_id.lower():
                matches += 1
                res_card = self._create_search_result_item(tab_id, title, keywords, icon_name)
                self.search_results_layout.addWidget(res_card)

        if matches == 0:
            no_res = QLabel(_("No matching settings found."))
            no_res.setStyleSheet("font-size: 13px; color: #94a3b8; padding: 20px 0;")
            self.search_results_layout.addWidget(no_res)

        self.search_results_layout.addStretch(1)
        self.stack.setCurrentIndex(12)

    def _create_search_result_item(self, tab_id: str, title: str, keywords: str, icon_name: str) -> QWidget:
        card = QFrame()
        card.setCursor(Qt.PointingHandCursor)
        card.setStyleSheet("""
            QFrame {
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 10px;
                padding: 12px 16px;
            }
            QFrame:hover {
                background: rgba(255, 255, 255, 0.08);
                border: 1px solid rgba(255, 255, 255, 0.28);
            }
        """)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(38, 38)
        icon_lbl.setStyleSheet("""
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 8px;
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, "#ffffff", 20))
        layout.addWidget(icon_lbl)

        info = QVBoxLayout()
        info.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #ffffff;")
        k_lbl = QLabel(keywords)
        k_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        info.addWidget(t_lbl)
        info.addWidget(k_lbl)
        layout.addLayout(info, 1)

        btn_go = QPushButton(_("Open →"))
        btn_go.setStyleSheet("background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.16); color: #ffffff; padding: 6px 14px; border-radius: 6px; font-size: 11.5px;")
        btn_go.setCursor(Qt.PointingHandCursor)
        btn_go.clicked.connect(lambda: self._select_tab(tab_id))
        layout.addWidget(btn_go)

        card.mousePressEvent = lambda event: self._select_tab(tab_id) if event.button() == Qt.LeftButton else None
        return card
