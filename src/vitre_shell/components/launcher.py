"""
Application Launcher and Search Overlay for Vitre Desktop Environment.
"""
import json
import math
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLineEdit, QFrame, QScrollArea, QApplication, QSizePolicy, QToolTip,
    QGraphicsOpacityEffect, QToolButton, QMenu, QStackedWidget
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QRectF, QPoint, QPointF, QEvent,
    Property, QEasingCurve, QPropertyAnimation, QMimeData
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush, QDrag, QKeyEvent
)

from src.vitre_shell.i18n import _, get_language
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.dialog import QVitreDialog
from src.vitre_shell.qvitre.animation import WidgetAnimator
from src.vitre_shell.qvitre.scroll import enable_drag_scroll
from src.vitre_shell.core.blur import SharedBlurProvider, _generate_noise_pixmap
from src.vitre_shell.components.common import (
    paint_frosted_glass, _rgba_to_qcolor, create_app_drag_pixmap, _show_app_launcher_menu
)

class AppPropertiesDialog(QVitreDialog):
    """Sleek frosted-glass properties dialog for applications in launcher."""
    def __init__(self, app: dict, theme, parent: Optional[QWidget] = None):
        super().__init__(
            title=_("Application Properties"),
            icon_name="info",
            theme=theme,
            parent=parent,
            modal=True
        )
        self.setFixedSize(440, 360)
        self.setAttribute(Qt.WA_DeleteOnClose, True)

        app_name = app.get("name", _("Application"))
        icon_src = app.get("icon", "") or app.get("exec", "") or "application-x-executable"
        comment = app.get("comment", "")
        category = app.get("category_display", app.get("category_key", _("Utilities")))
        exec_cmd = app.get("exec", "")
        path_str = app.get("path", "")
        app_id = app.get("id", "")
        is_system = app_id.lower() in ("vitre-files", "vitre-terminal", "vitre-settings", "vitre-store", "vitre-sysman", "vitre-photos", "vitre-notepad", "vitre-clock", "vitre-camera")

        # Header with App Icon, Name, and Comment
        header = QHBoxLayout()
        header.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(54, 54)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_src, "#38bdf8", 48))
        header.addWidget(icon_lbl)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(3)
        lbl_title = QLabel(app_name)
        lbl_title.setStyleSheet(f"color: {theme.text}; font-size: 16px; font-weight: 700; background: transparent;")
        txt_col.addWidget(lbl_title)

        if comment:
            lbl_desc = QLabel(comment)
            lbl_desc.setWordWrap(True)
            lbl_desc.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12px; background: transparent;")
            txt_col.addWidget(lbl_desc)

        header.addLayout(txt_col, 1)
        self.content_layout.addLayout(header)

        # Separator line
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        border_col = getattr(theme, "border", "rgba(255, 255, 255, 0.12)")
        sep.setStyleSheet(f"background: {border_col}; max-height: 1px;")
        self.content_layout.addWidget(sep)

        # Details list
        details_layout = QVBoxLayout()
        details_layout.setSpacing(8)

        def _make_row(key_text: str, val_text: str):
            row = QHBoxLayout()
            row.setSpacing(8)
            k = QLabel(key_text)
            k.setFixedWidth(120)
            k.setStyleSheet(f"color: {theme.text_secondary}; font-size: 12px; font-weight: 600; background: transparent;")
            v = QLabel(val_text)
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            v.setStyleSheet(f"color: {theme.text}; font-size: 12px; background: transparent;")
            row.addWidget(k)
            row.addWidget(v, 1)
            return row

        details_layout.addLayout(_make_row(_("Category:"), category))
        details_layout.addLayout(_make_row(_("Executable:"), exec_cmd))
        if path_str:
            details_layout.addLayout(_make_row(_("Desktop Entry:"), path_str))
        app_type = _("System Application") if is_system else _("Application")
        details_layout.addLayout(_make_row(_("Type:"), app_type))

        self.content_layout.addLayout(details_layout)
        self.content_layout.addStretch(1)

        # Footer close button
        btn_bar = QHBoxLayout()
        btn_bar.addStretch(1)
        btn_close = QPushButton(_("Close"), self)
        btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        btn_close.setFixedHeight(32)
        btn_close.setMinimumWidth(90)
        btn_bg = getattr(theme, "surface_hover", "rgba(255, 255, 255, 0.10)")
        btn_border = getattr(theme, "border", "rgba(255, 255, 255, 0.15)")
        btn_close.setStyleSheet(f"""
            QPushButton {{
                background: {btn_bg};
                color: {theme.text};
                border: 1px solid {btn_border};
                border-radius: 8px;
                font-size: 12.5px;
                font-weight: 600;
                padding: 0 14px;
            }}
            QPushButton:hover {{
                background: {theme.accent};
                color: #ffffff;
                border-color: {theme.accent};
            }}
        """)
        btn_close.clicked.connect(self.accept)
        btn_bar.addWidget(btn_close)
        self.content_layout.addLayout(btn_bar)


class _AppGridCard(QToolButton):
    def __init__(self, app: dict, icon_size: int, theme, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("appGridCard")
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        
        icon_src = app.get("icon", "") or app.get("exec", "") or app.get("name", "")
        self.setIcon(SvgIconHelper.icon(icon_src, "#38bdf8", icon_size))
        self.setText(app.get("name", ""))
        self.setToolTip(app.get("comment", ""))
        self.setIconSize(QSize(icon_size, icon_size))
        self._icon_sz = icon_size
        self._drag_start_pos = None

    def set_icon_size(self, s: int):
        self.setIconSize(QSize(s, s))
        self._icon_sz = s
        icon_src = self.app.get("icon", "") or self.app.get("exec", "") or self.app.get("name", "")
        self.setIcon(SvgIconHelper.icon(icon_src, "#38bdf8", s))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_pos", None) is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                desktop = self.window()
                drag = QDrag(desktop if desktop else self)
                mime = QMimeData()
                data = json.dumps({
                    "id": self.app.get("id", ""),
                    "name": self.app.get("name", ""),
                    "icon": self.app.get("icon", ""),
                    "exec": self.app.get("exec", ""),
                })
                mime.setData("application/x-vitre-shortcut", data.encode("utf-8"))
                mime.setText(self.app.get("name", ""))
                drag.setMimeData(mime)
                pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
                drag.setPixmap(pix)
                drag.setHotSpot(hotspot)
                self.setDown(False)

                if desktop and hasattr(desktop, "launcher") and desktop.launcher:
                    desktop.launcher.hide()

                drag.exec(Qt.CopyAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start_pos = None
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        _show_app_launcher_menu(self, self.app, self.theme, gpos)
        event.accept()


class _AppListRow(QFrame):
    clicked = Signal(dict)

    def __init__(self, app: dict, theme, icon_size: int = 32, parent=None):
        super().__init__(parent)
        self.app = app
        self.theme = theme
        self.setObjectName("appListRow")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_StyledBackground, True)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(12)

        # Icon — boyuta göre
        icon_box = 36 if icon_size <= 32 else 42
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(icon_box, icon_box)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_src = app.get("icon", "") or app.get("exec", "") or app.get("name", "")
        pm = SvgIconHelper.pixmap(icon_src, "#38bdf8", icon_size)
        icon_lbl.setPixmap(pm)
        lay.addWidget(icon_lbl)

        # Text column
        txt = QVBoxLayout()
        txt.setSpacing(2)
        lbl_name = QLabel(app.get("name", ""))
        lbl_name.setObjectName("appListName")
        lbl_name.setStyleSheet(f"color: {theme.text}; font-weight: 700; font-size: 13px; background: transparent;")
        txt.addWidget(lbl_name)
        comment = app.get("comment", "")
        lbl_comm = QLabel(comment if comment else app.get("category_display", ""))
        lbl_comm.setObjectName("appListComment")
        lbl_comm.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11.5px; background: transparent;")
        lbl_comm.setWordWrap(False)
        txt.addWidget(lbl_comm)
        lay.addLayout(txt, 1)

        # Category pill (right)
        cat = app.get("category_display", "")
        if cat:
            pill = QLabel(cat)
            pill.setObjectName("appListPill")
            pill.setStyleSheet(
                f"background: {theme.btn_bg}; border: 1px solid {theme.border}; "
                f"border-radius: 6px; padding: 4px 10px; color: {theme.text_secondary}; font-size: 11px;"
            )
            pill.setAlignment(Qt.AlignCenter)
            lay.addWidget(pill)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_start_pos = e.position().toPoint() if hasattr(e, "position") else e.pos()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.LeftButton) and getattr(self, "_drag_start_pos", None) is not None:
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            if (pos - self._drag_start_pos).manhattanLength() >= QApplication.startDragDistance():
                desktop = self.window()
                drag = QDrag(desktop if desktop else self)
                mime = QMimeData()
                data = json.dumps({
                    "id": self.app.get("id", ""),
                    "name": self.app.get("name", ""),
                    "icon": self.app.get("icon", ""),
                    "exec": self.app.get("exec", ""),
                })
                mime.setData("application/x-vitre-shortcut", data.encode("utf-8"))
                mime.setText(self.app.get("name", ""))
                drag.setMimeData(mime)
                pix, hotspot = create_app_drag_pixmap(self.app, self.theme)
                drag.setPixmap(pix)
                drag.setHotSpot(hotspot)

                if desktop and hasattr(desktop, "launcher") and desktop.launcher:
                    desktop.launcher.hide()

                drag.exec(Qt.CopyAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and getattr(self, "_drag_start_pos", None) is not None:
            self.clicked.emit(self.app)
        self._drag_start_pos = None
        super().mouseReleaseEvent(e)

    def contextMenuEvent(self, event):
        gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        _show_app_launcher_menu(self, self.app, self.theme, gpos)
        event.accept()


class _LetterHeader(QWidget):
    def __init__(self, letter: str, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 8, 4, 2)
        lay.setSpacing(8)
        lbl = QLabel(letter)
        # Aydınlık temada daha koyu mavi (okunabilirlik), karanlıkta canlı mavi
        blue = "#1e40af" if getattr(theme, "mode", "dark") == "light" else "#3b82f6"
        lbl.setStyleSheet(f"color: {blue}; font-weight: 800; font-size: 13px; background: transparent;")
        lbl.setFixedWidth(18)
        lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(lbl)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {theme.border};")
        lay.addWidget(line, 1)


class _LauncherContainer(QFrame):
    """Frosted container — panel modunda 12px radius, fullscreen'da 0 radius (tam ekran kart)."""
    def __init__(self, launcher, theme, parent=None):
        super().__init__(parent)
        self.launcher = launcher
        self.theme = theme
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.animator = WidgetAnimator(self)

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = self.mapToGlobal(pos)
        if getattr(self.launcher, "_fullscreen", False):
            if hasattr(self.launcher, "_is_empty_space_click") and self.launcher._is_empty_space_click(gpos):
                self.launcher.animate_close()
                event.accept()
                return
        event.accept()

    def contextMenuEvent(self, event):
        event.accept()

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        radius = 0 if getattr(self.launcher, "_fullscreen", False) else 12
        paint_frosted_glass(self, p, radius=radius)
        p.end()


class FullscreenBlurOverlay(QWidget):
    """Tam ekran bulanık arkaplan — paneller hariç, launcher ve flyout'lar için.

    Launcher'daki tam ekran blur ile aynı: Desktop.blurred_wallpaper + hafif tint.
    Paneller bunun üstünde kaldığı için keskin görünür.
    """
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("fullscreenBlurOverlay")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self._blur_opacity = 0.0
        self._anim = None
        self.hide()

    def get_blur_opacity(self) -> float:
        return self._blur_opacity

    def set_blur_opacity(self, val: float):
        self._blur_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    blur_opacity = Property(float, get_blur_opacity, set_blur_opacity)

    def mousePressEvent(self, event):
        if hasattr(self, "_active_dialog") and self._active_dialog:
            try:
                dlg = self._active_dialog
                self._active_dialog = None
                if dlg and hasattr(dlg, "reject"):
                    dlg.reject()
                event.accept()
                return
            except Exception:
                pass
        desktop = self.window()
        if desktop is None:
            desktop = self.parentWidget()
        if desktop and hasattr(desktop, "_hide_flyouts_and_launcher"):
            desktop._hide_flyouts_and_launcher()
        elif desktop and hasattr(desktop, "_hide_flyouts"):
            desktop._hide_flyouts()
            if hasattr(desktop, "launcher") and desktop.launcher and desktop.launcher.isVisible():
                desktop.launcher.animate_close()
        event.accept()

    def fade_in(self, duration: int = 200):
        if self._anim:
            self._anim.stop()
        if not self.isVisible():
            self._blur_opacity = 0.0
            self.show()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

    def fade_out(self, duration: int = 160, callback=None):
        if not self.isVisible() and self._blur_opacity <= 0.0:
            if callback:
                callback()
            return
        if self._anim:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._blur_opacity)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InCubic)

        def _on_finish():
            self.hide()
            self._blur_opacity = 0.0
            if callback:
                callback()

        self._anim.finished.connect(_on_finish)
        self._anim.start()

    def paintEvent(self, event):
        if self._blur_opacity <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self._blur_opacity)

        try:
            from src.vitre_shell.core.config import config as _cfg
            blur_on = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            blur_on = True

        if blur_on:
            desktop = self.window()
            if desktop is None:
                desktop = self.parentWidget()
            blurred = None
            if desktop is not None and hasattr(desktop, "blurred_wallpaper"):
                blurred = getattr(desktop, "blurred_wallpaper", None)
            if blurred is None or blurred.isNull():
                blurred = SharedBlurProvider.get_blurred_pixmap()

            if blurred is not None and not blurred.isNull() and blurred.width() > 0:
                if blurred.size() != self.size():
                    # Aspect-cover + center-crop (duvar kağıdıyla hizalı)
                    _cover = blurred.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                    _cx = max(0, (_cover.width() - self.width()) // 2)
                    _cy = max(0, (_cover.height() - self.height()) // 2)
                    _crop = _cover.copy(_cx, _cy, self.width(), self.height())
                    p.drawPixmap(0, 0, _crop if not _crop.isNull() else _cover)
                else:
                    p.drawPixmap(0, 0, blurred)

            # Noise grain overlay (Windows Acrylic style)
            noise_pm = _generate_noise_pixmap()
            if not noise_pm.isNull():
                old_op = p.compositionMode()
                p.setCompositionMode(QPainter.CompositionMode_Overlay)
                nx = self.width() // noise_pm.width() + 1
                ny = self.height() // noise_pm.height() + 1
                for ix in range(nx):
                    for iy in range(ny):
                        p.drawPixmap(ix * noise_pm.width(), iy * noise_pm.height(), noise_pm)
                p.setCompositionMode(old_op)

            # Subtle contrast veil
            is_light = getattr(self.theme, "mode", "dark") == "light"
            p.fillRect(self.rect(), QColor(255, 255, 255, 25) if is_light else QColor(0, 0, 0, 40))
        else:
            # Blur disabled: semi-transparent dark/light overlay (same as launcher fallback)
            is_light = getattr(self.theme, "mode", "dark") == "light"
            if is_light:
                p.fillRect(self.rect(), QColor(255, 255, 255, 160))
            else:
                p.fillRect(self.rect(), QColor(10, 10, 14, 160))

        p.end()


class Launcher(QWidget):
    """Full application launcher overlay — Panel (frosted floating) / Fullscreen.

    Config keys:
      launcher.view        -> 'grid' | 'list'
      launcher.iconSize    -> 'small' | 'medium' | 'large'
      launcher.listGroup   -> 'alphabet' | 'flat'   (A-Z Harfleri / Düz Sıralı)
      launcher.fullscreen  -> bool
    """

    # Map iconSize -> (icon_px, card_min_w, card_min_h, font_scale)
    SIZE_MAP = {
        "small":  (28,  96, 78, 11.5),
        "medium": (40, 110, 96, 12.5),
        "large":  (52, 126, 112, 13.0),
    }
    # Liste görünümü için boyut eşlemesi (ikon, satır yüksekliği)
    LIST_SIZE_MAP = {
        "small":  (24, 48),
        "medium": (32, 56),
        "large":  (40, 64),
    }
    SIZE_ORDER = ["small", "medium", "large"]

    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("launcher")
        self.setVisible(False)
        self.setAttribute(Qt.WA_StyledBackground, False)

        # State from config
        self._view = self.theme.config.get("launcher.view", "grid")
        if self._view not in ("grid", "list"):
            # legacy 'style' mapping
            legacy = self.theme.config.get("launcher.style", "grid")
            self._view = "list" if legacy == "list" else "grid"
        self._size_key = self.theme.config.get("launcher.iconSize", "large")
        if self._size_key not in self.SIZE_MAP:
            self._size_key = "large"
        self._group = self.theme.config.get("launcher.listGroup", "alphabet")  # alphabet | flat
        self._fullscreen = bool(self.theme.config.get("launcher.fullscreen", False))
        self._category_filter = "all"
        self._search_text = ""
        self._blur_opacity = 0.0
        self._blur_anim = None
        self._is_closing = False
        self._anchored_top = True
        self._target_container_pos = QPoint(16, 54)

        # --- root overlay layout ---
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)

        # Center wrapper that will be stretched / centered (panel mode: anchored to Artan Linux button)
        self._center_wrap = QWidget(self)
        self._center_wrap.setObjectName("launcherWrap")
        self._center_wrap.setStyleSheet("background: transparent;")
        self._center_wrap.mousePressEvent = self.mousePressEvent
        self._wrap_lay = QVBoxLayout(self._center_wrap)
        self._wrap_lay.setContentsMargins(0, 0, 0, 0)
        self._wrap_lay.setAlignment(Qt.AlignCenter)
        wrap_lay = self._wrap_lay

        # Main frosted / solid panel container
        self.container = _LauncherContainer(self, self.theme, self._center_wrap)
        self.container.setObjectName("launcherContainer")
        # shadow-like border will be painted in paintEvent of container
        c_lay = QVBoxLayout(self.container)
        c_lay.setContentsMargins(16, 14, 16, 12)
        c_lay.setSpacing(10)
        self._c_lay = c_lay

        # ---- Search ----
        search_row = QHBoxLayout()
        search_row.setSpacing(0)
        self.search = QLineEdit()
        self.search.setObjectName("launcherSearch")
        self.search.setPlaceholderText(_("Search applications, settings, or commands..."))
        self.search.textChanged.connect(self._on_search)
        self.search.returnPressed.connect(self._on_search_return)
        self.search.setMinimumHeight(40)
        self.search.setClearButtonEnabled(True)
        try:
            mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
            icon_col = "#475569" if mode == "light" else "#94a3b8"
            self.search_action = self.search.addAction(SvgIconHelper.fixed_icon("search", icon_col, 15), QLineEdit.LeadingPosition)
        except Exception:
            self.search_action = None
        c_lay.addWidget(self.search)

        # ---- Control bar ----
        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)
        ctrl.setContentsMargins(0, 2, 0, 2)

        self.btn_fullscreen = QPushButton()
        self.btn_fullscreen.setObjectName("launcherCtrlBtn")
        self.btn_fullscreen.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_fullscreen.clicked.connect(self._toggle_fullscreen)
        ctrl.addWidget(self.btn_fullscreen)

        ctrl.addStretch(1)

        self.btn_sort = QPushButton()
        self.btn_sort.setObjectName("launcherCtrlBtn")
        self.btn_sort.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_sort.clicked.connect(self._toggle_sort)
        ctrl.addWidget(self.btn_sort)

        self.btn_size = QPushButton()
        self.btn_size.setObjectName("launcherCtrlBtn")
        self.btn_size.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_size.clicked.connect(self._cycle_size)
        ctrl.addWidget(self.btn_size)

        self.btn_view = QPushButton()
        self.btn_view.setObjectName("launcherCtrlBtn")
        self.btn_view.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_view.clicked.connect(self._toggle_view)
        ctrl.addWidget(self.btn_view)

        c_lay.addLayout(ctrl)

        # ---- Scroll area (grid or list) ----
        self.scroll = QScrollArea()
        self.scroll.setObjectName("launcherScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } "
                                  "QScrollBar:vertical { background: transparent; width: 8px; margin: 4px 0; }"
                                  "QScrollBar::handle:vertical { background: rgba(255,255,255,0.18); border-radius: 4px; min-height: 30px; }"
                                  "QScrollBar::handle:vertical:hover { background: rgba(255,255,255,0.28); }"
                                  "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }")
        self.scroll.setAlignment(Qt.AlignTop)

        self.content = QWidget()
        self.content.setObjectName("launcherContent")
        self.content.setStyleSheet("background: transparent;")
        self.scroll.setWidget(self.content)
        enable_drag_scroll(self.scroll)

        # Suppress context menu propagation on empty launcher space
        self._center_wrap.contextMenuEvent = lambda event: event.accept()
        self.scroll.contextMenuEvent = lambda event: event.accept()
        if self.scroll.viewport():
            self.scroll.viewport().contextMenuEvent = lambda event: event.accept()
        self.content.contextMenuEvent = lambda event: event.accept()

        # We keep two layouts and swap
        self._grid_layout = None
        self._list_layout = None
        self._current_cards = []  # references to widgets for cleanup

        c_lay.addWidget(self.scroll, 1)

        # ---- Footer (user + power) — büyütüldü
        self.footer = QFrame()
        self.footer.setObjectName("launcherFooter")
        self.footer.setFixedHeight(56)
        fl = QHBoxLayout(self.footer)
        fl.setContentsMargins(4, 8, 4, 4)
        fl.setSpacing(10)

        # Avatar + names
        self.avatar = QLabel("O")
        self.avatar.setFixedSize(30, 30)
        self.avatar.setAlignment(Qt.AlignCenter)
        self.avatar.setStyleSheet("background: #3b3bff; color: white; font-weight: 800; font-size: 13px; border-radius: 6px;")
        fl.addWidget(self.avatar)

        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        # Try to resolve real user name
        try:
            import getpass
            _u = getpass.getuser()
        except Exception:
            _u = "Onur"
        _display = _u.capitalize() if _u else "Onur"
        self.lbl_user = QLabel(_display)
        self.lbl_user.setStyleSheet(f"color: {self.theme.text}; font-weight: 700; font-size: 13px; background: transparent;")
        name_col.addWidget(self.lbl_user)
        self.lbl_role = QLabel(_("Artan Linux Administrator"))
        self.lbl_role.setStyleSheet(f"color: {self.theme.text_secondary}; font-size: 11px; background: transparent;")
        name_col.addWidget(self.lbl_role)
        fl.addLayout(name_col)
        fl.addStretch(1)

        self.power_btn = QPushButton()
        self.power_btn.setObjectName("launcherPowerBtn")
        self.power_btn.setFixedSize(38, 38)
        self.power_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.power_btn.setToolTip(_("Shut Down"))
        self.power_btn.setIcon(SvgIconHelper.icon("power", self.theme.text_secondary, 15))
        self.power_btn.setIconSize(QSize(15, 15))
        self.power_btn.clicked.connect(self._power_menu)
        fl.addWidget(self.power_btn)

        # Divider line above footer is drawn via stylesheet border-top
        c_lay.addWidget(self.footer)

        # Assemble wrap — stretch 0 so fixed size + layout alignment can anchor
        wrap_lay.addWidget(self.container, 0)
        self._wrap_lay = wrap_lay
        self._root.addWidget(self._center_wrap, 1)

        # Initial sync
        self._sync_controls()
        self._apply_mode_geometry()
        self._rebuild()

        # Live updates when icon theme or language changes
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("icon_theme_changed", lambda _: self._rebuild())
            bus.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass

    def _on_language_changed(self, lang_code=None):
        """Retranslates launcher UI controls and app names live when language changes."""
        if hasattr(self, "search"):
            self.search.setPlaceholderText(_("Search applications, settings, or commands..."))
        if hasattr(self, "lbl_role"):
            self.lbl_role.setText(_("Artan Linux Administrator"))
        if hasattr(self, "power_btn"):
            self.power_btn.setToolTip(_("Shut Down"))
        self._sync_controls()
        self._rebuild()
        self.update()

    # -- helpers --
    def _icon_px(self) -> int:
        return self.SIZE_MAP[self._size_key][0]

    def _sync_controls(self):
        icon_color = "#94a3b8"
        # Fullscreen button
        if self._fullscreen:
            # In fullscreen, button shows "Panel Modu" to go back
            self.btn_fullscreen.setIcon(SvgIconHelper.icon("minimize_screen", icon_color, 14))
            self.btn_fullscreen.setText(f" {_('Panel Mode')}")
        else:
            self.btn_fullscreen.setIcon(SvgIconHelper.icon("fullscreen", icon_color, 14))
            self.btn_fullscreen.setText(f" {_('Full Screen')}")
        self.btn_fullscreen.setIconSize(QSize(14, 14))

        # Size button — cycles Küçük/Orta/Büyük
        size_labels = {
            "small": _("Small"),
            "medium": _("Medium"),
            "large": _("Large"),
        }
        label = size_labels.get(self._size_key, _("Medium"))
        self.btn_size.setIcon(SvgIconHelper.icon("icon_size", icon_color, 14))
        self.btn_size.setIconSize(QSize(14, 14))
        self.btn_size.setText(f" {label}")

        # View toggle button
        if self._view == "grid":
            self.btn_view.setIcon(SvgIconHelper.icon("grid", icon_color, 14))
            self.btn_view.setText(f" {_('Grid')}")
        else:
            self.btn_view.setIcon(SvgIconHelper.icon("list", icon_color, 14))
            self.btn_view.setText(f" {_('List')}")
        self.btn_view.setIconSize(QSize(14, 14))

        # Sort button only visible in Liste mode
        if self._view == "list":
            self.btn_sort.show()
            if self._group == "alphabet":
                self.btn_sort.setIcon(SvgIconHelper.icon("sort_alpha", icon_color, 14))
                self.btn_sort.setText(f" {_('A-Z Alphabet')}")
            else:
                self.btn_sort.setIcon(SvgIconHelper.icon("sort_flat", icon_color, 14))
                self.btn_sort.setText(f" {_('Flat List')}")
            self.btn_sort.setIconSize(QSize(14, 14))
        else:
            self.btn_sort.hide()

        # Refresh styles
        for b in (self.btn_fullscreen, self.btn_sort, self.btn_size, self.btn_view):
            b.style().unpolish(b)
            b.style().polish(b)

    def _apply_mode_geometry(self):
        # Adjust container sizing & overlay background hint
        # Called on resize and mode toggle. Actual geometry set via showEvent/resizeEvent.
        self.update()

    # -- signal handlers --
    def _toggle_fullscreen(self):
        self._fullscreen = not self._fullscreen
        self.theme.config.set("launcher.fullscreen", self._fullscreen)
        self._sync_controls()
        # Konum ve boyut anında güncellensin — resize beklenmeden
        if self.isVisible() and self.parentWidget():
            self.setGeometry(self.parentWidget().rect())
        self._update_container_geometry()
        self._rebuild()
        self.update()
        if hasattr(self, "container") and self.container:
            self.container.update()
        # Tam ekranda paneller gizlenir (yükseklik en yukarıdan en aşağıya)
        desktop = self.window()
        if desktop is None:
            desktop = self.parentWidget()
        if desktop and hasattr(desktop, "_sync_launcher_panels"):
            desktop._sync_launcher_panels()
            # Tam ekranda launcher en üstte olmalı (paneller gizli)
            if self._fullscreen and self.isVisible():
                self.raise_()
            elif not self._fullscreen and self.isVisible():
                # Panel moduna dönerken launcher paneller altında kalsın
                self.lower()
                if hasattr(desktop, "wallpaper") and desktop.wallpaper:
                    desktop.wallpaper.lower()
                if hasattr(desktop, "shortcuts") and desktop.shortcuts:
                    desktop.shortcuts.lower()
                    desktop.wallpaper.lower()
                self.raise_()
                for p in getattr(desktop, "panels", []):
                    if p:
                        p.raise_()
                if getattr(desktop, "dock", None) and desktop.dock.isVisible():
                    desktop.dock.raise_()

    def _cycle_size(self):
        idx = self.SIZE_ORDER.index(self._size_key)
        self._size_key = self.SIZE_ORDER[(idx + 1) % len(self.SIZE_ORDER)]
        self.theme.config.set("launcher.iconSize", self._size_key)
        self._sync_controls()
        self._rebuild()

    def _toggle_view(self):
        self._view = "list" if self._view == "grid" else "grid"
        self.theme.config.set("launcher.view", self._view)
        self._sync_controls()
        self._rebuild()

    def _toggle_sort(self):
        self._group = "flat" if self._group == "alphabet" else "alphabet"
        self.theme.config.set("launcher.listGroup", self._group)
        self._sync_controls()
        self._rebuild()

    def _on_search(self, text: str):
        self._search_text = text or ""
        self._rebuild()

    def _on_search_return(self):
        # Launch first visible result on Enter
        if self._current_cards:
            first = self._current_cards[0]
            if isinstance(first, _AppGridCard):
                self._launch(first.app.get("exec", ""))
            elif isinstance(first, _AppListRow):
                self._launch(first.app.get("exec", ""))

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            desktop.show_session_menu(self.power_btn.mapToGlobal(QPoint(0, self.power_btn.height())))

    # -- population --
    def _filtered_apps(self):
        from src.vitre_shell.services.apps_manager import apps_manager
        # Use search + optional category filter (currently always all; could extend)
        apps = apps_manager.search(self._search_text, self._category_filter if hasattr(self, '_category_filter') else apps_manager.ALL)
        return apps

    def _clear_content(self):
        # Remove all children from content — PySide6 safe variant (no sip)
        old = self.content.layout()
        if old is not None:
            while old.count():
                item = old.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
                else:
                    sub = item.layout()
                    if sub is not None:
                        while sub.count():
                            si = sub.takeAt(0)
                            sw = si.widget()
                            if sw is not None:
                                sw.deleteLater()
                        # sub will be deleted with w==None path
            # Detach layout without sip: reparent to a temporary widget then delete
            tmp = QWidget()
            tmp.setLayout(old)
            tmp.deleteLater()
        else:
            for ch in list(self.content.findChildren(QWidget)):
                if ch.parent() is self.content:
                    ch.deleteLater()
        self._current_cards.clear()
        self._grid_layout = None
        self._list_layout = None

    def _rebuild(self):
        apps = self._filtered_apps()
        self._clear_content()

        if self._view == "grid":
            self._build_grid(apps)
        else:
            if self._group == "alphabet":
                self._build_list_grouped(apps)
            else:
                self._build_list_flat(apps)

        # After rebuild, sync scrollbar visibility and ensure container updates
        self.content.update()
        self.scroll.update()
        # Yeni kartlar için sürükle-kaydır filtresini tazele
        try:
            enable_drag_scroll(self.scroll)
        except Exception:
            pass

    def _build_grid(self, apps):
        from PySide6.QtWidgets import QGridLayout as _GL
        lay = _GL(self.content)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(14)
        lay.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self._grid_layout = lay

        icon_px = self._icon_px()
        # columns depend on fullscreen: 6 vs 4, but responsive fallback
        cols = 6 if self._fullscreen else 4
        # Dynamically shrink cols if container too narrow (e.g., small window)
        try:
            cw = max(360, self.container.width() - 40)
            card_w = self.SIZE_MAP[self._size_key][1] + 18
            max_cols = max(2, cw // card_w)
            cols = min(cols, max_cols)
        except Exception:
            pass

        for i, app in enumerate(apps):
            card = _AppGridCard(app, icon_px, self.theme, self.content)
            # Map size -> min card size
            _, cw, ch, _ = self.SIZE_MAP[self._size_key]
            card.setMinimumSize(cw, ch)
            card.setMaximumSize(cw + 12, ch + 8)
            card.clicked.connect(lambda _=False, e=app.get("exec", ""): self._launch(e))
            lay.addWidget(card, i // cols, i % cols, Qt.AlignHCenter | Qt.AlignTop)
            self._current_cards.append(card)

        # Izgara ortalansın — sağda boşluk kalmaması için kolonlar eşit esnesin, grid blok merkezde
        for c in range(cols):
            lay.setColumnStretch(c, 1)
        for c in range(cols, 8):
            lay.setColumnStretch(c, 0)
        lay.setRowStretch((len(apps) // cols) + 1, 1)

        if not apps:
            empty = QLabel(_("No results found"), alignment=Qt.AlignCenter)
            empty.setStyleSheet(f"color: {self.theme.text_muted}; font-size: 13px; padding: 32px; background: transparent;")
            lay.addWidget(empty, 0, 0, 1, cols)

    def _build_list_flat(self, apps):
        lay = QVBoxLayout(self.content)
        lay.setContentsMargins(2, 4, 6, 4)
        lay.setSpacing(2)
        lay.setAlignment(Qt.AlignTop)
        self._list_layout = lay

        icon_px, row_h = self.LIST_SIZE_MAP.get(self._size_key, (32, 56))
        for app in apps:
            row = _AppListRow(app, self.theme, icon_px, self.content)
            row.clicked.connect(lambda a, e=app.get("exec",""): self._launch(e))
            row.setFixedHeight(row_h)
            lay.addWidget(row)
            self._current_cards.append(row)

        if not apps:
            empty = QLabel(_("No results found"), alignment=Qt.AlignCenter)
            empty.setStyleSheet(f"color: {self.theme.text_muted}; font-size: 13px; padding: 32px; background: transparent;")
            lay.addWidget(empty)
        lay.addStretch(1)

    def _build_list_grouped(self, apps):
        lay = QVBoxLayout(self.content)
        lay.setContentsMargins(2, 4, 6, 4)
        lay.setSpacing(0)
        lay.setAlignment(Qt.AlignTop)
        self._list_layout = lay

        # Group by first letter (Turkish-aware upper)
        from collections import OrderedDict
        groups = OrderedDict()
        for app in sorted(apps, key=lambda a: a.get("name","").lower()):
            name = app.get("name", "").strip()
            letter = (name[0].upper() if name else "#")
            # Normalize Turkish chars: keep as-is but upper already
            if letter not in groups:
                groups[letter] = []
            groups[letter].append(app)

        # Sort letters A-Z then others
        icon_px, row_h = self.LIST_SIZE_MAP.get(self._size_key, (32, 56))
        for letter in sorted(groups.keys()):
            hdr = _LetterHeader(letter, self.theme, self.content)
            lay.addWidget(hdr)
            for app in groups[letter]:
                row = _AppListRow(app, self.theme, icon_px, self.content)
                row.clicked.connect(lambda a, e=app.get("exec",""): self._launch(e))
                row.setFixedHeight(row_h)
                lay.addWidget(row)
                self._current_cards.append(row)

        if not groups:
            empty = QLabel(_("No results found"), alignment=Qt.AlignCenter)
            empty.setStyleSheet(f"color: {self.theme.text_muted}; font-size: 13px; padding: 32px; background: transparent;")
            lay.addWidget(empty)
        lay.addStretch(1)

    def get_blur_opacity(self) -> float:
        return self._blur_opacity

    def set_blur_opacity(self, val: float):
        self._blur_opacity = max(0.0, min(1.0, float(val)))
        self.update()

    blur_opacity = Property(float, get_blur_opacity, set_blur_opacity)

    def _launch(self, exec_cmd):
        self.bridge.launch_app(exec_cmd)
        self.animate_close()

    def animate_open(self):
        self._is_closing = False
        if self._blur_anim:
            self._blur_anim.stop()
        self._search_text = ""
        self.search.clear()
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        icon_col = "#475569" if mode == "light" else "#94a3b8"
        if getattr(self, "search_action", None):
            self.search_action.setIcon(SvgIconHelper.fixed_icon("search", icon_col, 15))
        self._rebuild()
        self.search.setFocus()
        if self.parentWidget():
            self.setGeometry(self.parentWidget().rect())
        self._update_container_geometry()
        self.show()
        self.raise_()

        # 1. Animate blur overlay
        self._blur_anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._blur_anim.setDuration(220)
        self._blur_anim.setStartValue(self._blur_opacity)
        self._blur_anim.setEndValue(1.0)
        self._blur_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._blur_anim.start()

        # 2. Animate container card
        target_pos = getattr(self, "_target_container_pos", self.container.pos())
        slide_offset = -14 if getattr(self, "_anchored_top", True) else 14
        start_pos = QPoint(target_pos.x(), target_pos.y() + slide_offset)
        self.container.animator.animate_show(start_pos, target_pos, duration=220, easing=QEasingCurve.Type.OutCubic)

    def animate_close(self, callback=None):
        if not self.isVisible() or self._is_closing:
            if callback:
                callback()
            return
        self._is_closing = True
        if self._blur_anim:
            self._blur_anim.stop()

        # 1. Animate blur overlay
        self._blur_anim = QPropertyAnimation(self, b"blur_opacity", self)
        self._blur_anim.setDuration(160)
        self._blur_anim.setStartValue(self._blur_opacity)
        self._blur_anim.setEndValue(0.0)
        self._blur_anim.setEasingCurve(QEasingCurve.Type.InCubic)

        # 2. Animate container card
        current_pos = self.container.pos()
        slide_offset = -12 if getattr(self, "_anchored_top", True) else 12
        end_pos = QPoint(current_pos.x(), current_pos.y() + slide_offset)
        self.container.animator.animate_hide(end_pos=end_pos, duration=160, easing=QEasingCurve.Type.InCubic)

        def _on_finish():
            self.hide()
            self._is_closing = False
            self._blur_opacity = 0.0
            desktop = self.window() or self.parentWidget()
            if desktop and hasattr(desktop, "_sync_launcher_panels"):
                try:
                    desktop._sync_launcher_panels()
                    if hasattr(desktop, "_update_background_blur"):
                        desktop._update_background_blur()
                except Exception:
                    pass
            if callback:
                callback()

        self._blur_anim.finished.connect(_on_finish)
        self._blur_anim.start()

    def _power_menu(self):
        from src.vitre_shell.qvitre.menu import QVitreMenu
        from src.vitre_shell.services.session import session_service
        menu = QVitreMenu(theme=self.theme, parent=self)
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        a_lock = menu.addAction(SvgIconHelper.icon("lock", "#ffffff", 16), _("Lock Screen (Super+L)"))
        a_switch = menu.addAction(SvgIconHelper.icon("user", "#ffffff", 16), _("Switch User"))
        a_logout = menu.addAction(SvgIconHelper.icon("log_out", "#ffffff", 16), _("Log Out"))
        menu.addSeparator()
        a_suspend = menu.addAction(SvgIconHelper.icon("moon", "#ffffff", 16), _("Sleep (Suspend)"))
        a_reboot = menu.addAction(SvgIconHelper.icon("refresh", "#ffffff", 16), _("Restart"))
        a_power = menu.addAction(SvgIconHelper.icon("power", "#f87171", 16), _("Shut Down"))

        pos = self.power_btn.mapToGlobal(QPoint(0, -180))
        act = menu.exec(pos)
        if act == a_lock:
            self.animate_close(callback=session_service.lock_screen)
        elif act == a_switch:
            self.animate_close(callback=session_service.switch_user)
        elif act == a_logout:
            self.animate_close(callback=session_service.logout)
        elif act == a_suspend:
            session_service.suspend()
        elif act == a_reboot:
            session_service.reboot()
        elif act == a_power:
            session_service.power_off()

    def _is_empty_space_click(self, global_pos: QPoint) -> bool:
        """Checks whether a click at global_pos landed on an empty area of the launcher."""
        local_pos = self.mapFromGlobal(global_pos)
        if not self.rect().contains(local_pos):
            return True
        clicked = self.childAt(local_pos)
        if clicked is None:
            return True

        cur = clicked
        while cur is not None and cur is not self:
            if isinstance(cur, (_AppGridCard, _AppListRow, _LetterHeader)):
                return False
            if isinstance(cur, (QPushButton, QToolButton, QLineEdit)):
                return False
            from PySide6.QtWidgets import QScrollBar
            if isinstance(cur, QScrollBar):
                return False
            if cur is getattr(self, "avatar", None) or cur is getattr(self, "lbl_user", None) or cur is getattr(self, "lbl_role", None):
                return False
            cur = cur.parent() if hasattr(cur, "parent") else None

        return True

    # -- events --
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.animate_close()
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        event.accept()

    def mousePressEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        gpos = self.mapToGlobal(pos)
        if not self._fullscreen:
            c_pos = self.container.mapTo(self, QPoint(0, 0))
            abs_rect = QRect(c_pos, self.container.size())
            if not abs_rect.contains(pos):
                self.animate_close()
                event.accept()
                return
        else:
            if self._is_empty_space_click(gpos):
                self.animate_close()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

    def hideEvent(self, event):
        super().hideEvent(event)
        desktop = self.window() or self.parentWidget()
        if desktop and hasattr(desktop, "_sync_launcher_panels"):
            if getattr(desktop, "launcher", None) is not self:
                return
            try:
                desktop._sync_launcher_panels()
                if hasattr(desktop, "_update_background_blur"):
                    desktop._update_background_blur()
            except Exception:
                pass

    def showEvent(self, event):
        self._search_text = ""
        self.search.clear()
        self._rebuild()
        self.search.setFocus()
        if self.parentWidget():
            self.setGeometry(self.parentWidget().rect())
        self._update_container_geometry()
        super().showEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_container_geometry()
        if self._view == "grid" and self.isVisible():
            self._rebuild()

    def _update_container_geometry(self):
        if self.width() <= 0 or self.height() <= 0:
            return
        avail_w = max(200, self.width())
        avail_h = max(200, self.height())
        wrap = getattr(self, "_wrap_lay", None) or self._center_wrap.layout()
        if self._fullscreen:
            self.container.setMinimumSize(avail_w, avail_h)
            self.container.setMaximumSize(avail_w, avail_h)
            wrap.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            wrap.setContentsMargins(0, 0, 0, 0)
            self._target_container_pos = QPoint(0, 0)
            self._anchored_top = True
            side_pad = max(16, int(avail_w * 0.10))
            if hasattr(self, "_c_lay") and self._c_lay:
                self._c_lay.setContentsMargins(side_pad, 20, side_pad, 24)
        else:
            if hasattr(self, "_c_lay") and self._c_lay:
                self._c_lay.setContentsMargins(16, 14, 16, 12)
            desktop = self.window() or self.parentWidget()
            panel_mode = "dual"
            if desktop is not None and hasattr(desktop, "theme") and hasattr(desktop.theme, "config"):
                panel_mode = desktop.theme.config.get("panel.mode", "dual")
            elif hasattr(self, "theme") and hasattr(self.theme, "config"):
                panel_mode = self.theme.config.get("panel.mode", "dual")

            if panel_mode == "dual":
                # Dual Mode: Her zaman üst panelin altına konumlan
                tp = getattr(desktop, "top_panel", None) if desktop else None
                top_y = (tp.geometry().bottom() + 8) if (tp is not None and tp.geometry().height() > 0) else (self.theme.panel_height + 14)
                left_x = (tp.geometry().left() + 8) if (tp is not None and tp.geometry().width() > 0) else 16

                dlg_w = max(200, min(840, avail_w - 32))
                dlg_h = max(200, min(540, avail_h - top_y - 24))
                self.container.setMinimumSize(dlg_w, dlg_h)
                self.container.setMaximumSize(dlg_w, dlg_h)

                x = max(8, min(left_x, avail_w - dlg_w - 8))
                y = max(8, min(top_y, avail_h - dlg_h - 8))

                wrap.setAlignment(Qt.AlignTop | Qt.AlignLeft)
                wrap.setContentsMargins(
                    max(0, x),
                    max(0, y),
                    max(0, avail_w - x - dlg_w),
                    max(0, avail_h - y - dlg_h)
                )
                self._target_container_pos = QPoint(x, y)
                self._anchored_top = True
            else:
                # Single Bottom Mode: Her zaman alt panelin üstüne temiz boşlukla konumlan
                bp = getattr(desktop, "bottom_panel", None) if desktop else None
                bot_panel_h = (bp.geometry().height()) if (bp is not None and bp.geometry().height() > 0) else self.theme.dock_height
                bot_y_offset = bot_panel_h + 16
                left_x = (bp.geometry().left() + 8) if (bp is not None and bp.geometry().width() > 0) else 16

                dlg_w = max(200, min(840, avail_w - 32))
                dlg_h = max(200, min(540, avail_h - bot_y_offset - 24))
                self.container.setMinimumSize(dlg_w, dlg_h)
                self.container.setMaximumSize(dlg_w, dlg_h)

                x = max(8, min(left_x, avail_w - dlg_w - 8))
                y = avail_h - bot_y_offset - dlg_h
                y = max(8, min(y, avail_h - dlg_h - bot_y_offset))

                wrap.setAlignment(Qt.AlignTop | Qt.AlignLeft)
                wrap.setContentsMargins(
                    max(0, x),
                    max(0, y),
                    max(0, avail_w - x - dlg_w),
                    max(0, avail_h - y - dlg_h)
                )
                self._target_container_pos = QPoint(x, y)
                self._anchored_top = False

    def paintEvent(self, event):
        if self._blur_opacity <= 0.001:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self._blur_opacity)
        desktop = self.window() or self.parentWidget()
        blurred = None
        if desktop is not None and hasattr(desktop, "blurred_wallpaper"):
            blurred = getattr(desktop, "blurred_wallpaper", None)
        if blurred is not None and not blurred.isNull() and blurred.width() > 0:
            if blurred.size() != self.size():
                # Aspect-cover + center-crop (duvar kağıdıyla hizalı)
                _cover = blurred.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                _cx = max(0, (_cover.width() - self.width()) // 2)
                _cy = max(0, (_cover.height() - self.height()) // 2)
                _crop = _cover.copy(_cx, _cy, self.width(), self.height())
                p.drawPixmap(0, 0, _crop if not _crop.isNull() else _cover)
            else:
                p.drawPixmap(0, 0, blurred)

            # Noise grain overlay (Windows Acrylic style)
            noise_pm = _generate_noise_pixmap()
            if not noise_pm.isNull():
                old_op = p.compositionMode()
                p.setCompositionMode(QPainter.CompositionMode_Overlay)
                nx = self.width() // noise_pm.width() + 1
                ny = self.height() // noise_pm.height() + 1
                for ix in range(nx):
                    for iy in range(ny):
                        p.drawPixmap(ix * noise_pm.width(), iy * noise_pm.height(), noise_pm)
                p.setCompositionMode(old_op)

            p.fillRect(self.rect(), QColor(0, 0, 0, 70))
        else:
            p.fillRect(self.rect(), QColor(0, 0, 0, 160))
        p.end()

