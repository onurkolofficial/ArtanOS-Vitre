from typing import Optional
from PySide6.QtWidgets import (
    QMenu, QGraphicsOpacityEffect, QApplication,
    QLineEdit, QTextEdit, QPlainTextEdit
)
from PySide6.QtGui import (
    QAction, QIcon, QColor, QPainter, QPainterPath,
    QBrush, QPen
)
from PySide6.QtCore import (
    Qt, QSize, QPropertyAnimation, QParallelAnimationGroup,
    QEasingCurve, QPoint, QRect, QRectF, QObject, QEvent, QTimer
)
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.element import VitreElementMixin

try:
    from src.vitre_shell.core.blur import (
        SharedBlurProvider, enable_window_blur, disable_window_blur,
        _generate_noise_pixmap
    )
    HAS_BLUR = True
except Exception:
    HAS_BLUR = False
    SharedBlurProvider = None
    enable_window_blur = lambda *a, **k: False
    disable_window_blur = lambda *a, **k: None
    _generate_noise_pixmap = lambda *a, **k: None


class VitreMenu(QMenu, VitreElementMixin):
    """
    Modern frosted glass acrylic popup & context menu for the Artan Linux Vitre Desktop.
    Supports real-time wallpaper blur slices, noise grain overlays, smooth opening animation,
    and instantaneous toggle between frosted glass and clean solid background based on settings.
    Supports unique ID registration and querying via VitreMenu.getId("element_id").
    """
    def __init__(self, title: str = "", theme=None, parent=None, id: Optional[str] = None, **kwargs):
        if isinstance(title, str) and title:
            super().__init__(title, parent)
        else:
            super().__init__(parent)
            if theme is None and isinstance(title, object) and hasattr(title, "mode"):
                theme = title

        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        if not self._id:
            self.setObjectName("vitreMenu")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)

        self._opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(1.0)
        self._group = None

        # Blur state — dynamically evaluated from battery, config, and theme
        self._blur_enabled = self.is_blur_enabled()

        # Apply Vitre themed cursor
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass

        self._apply_style()

    def is_blur_enabled(self) -> bool:
        """
        Dynamically determines whether frosted glass blur is active for menus.
        Returns False if power-saver mode is active, if theme.blurEnabled is False,
        or if theme.blur is False.
        """
        try:
            from src.vitre_shell.services.battery import battery_service
            if getattr(battery_service, "power_profile", "") == "power-saver":
                return False
        except Exception:
            pass

        try:
            from src.vitre_shell.core.config import config as _cfg
            if not bool(_cfg.get("theme.blurEnabled", _cfg.get("theme.blur", True))):
                return False
        except Exception:
            pass

        if self.theme and hasattr(self.theme, "blur"):
            return bool(self.theme.blur)

        return getattr(self, "_blur_enabled", True)

    def enterEvent(self, event):
        super().enterEvent(event)
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass

        # Refresh blur flag live from dynamic checks (power-saver, settings toggle)
        current_blur = self.is_blur_enabled()
        if current_blur != getattr(self, "_blur_enabled", True):
            self._blur_enabled = current_blur
            self._apply_style()
            self.update()
        else:
            self._blur_enabled = current_blur

        # Activate/deactivate native compositor blur (picom / kwin / wayfire / DWM)
        if current_blur and HAS_BLUR:
            try:
                enable_window_blur(self, "vitre-menu")
            except Exception:
                pass
        else:
            try:
                disable_window_blur(self)
            except Exception:
                pass

        # Subscribe to night light and HDR events to update warmth dynamically while open
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.subscribe("night_light_changed", self._on_night_light_updated)
            bus.subscribe("hdr_changed", self._on_night_light_updated)
        except Exception:
            pass

        target_pos = self.pos()
        start_pos = QPoint(target_pos.x(), target_pos.y() - 6)
        self.move(start_pos)
        self._opacity_effect.setOpacity(0.0)

        if self._group is not None:
            self._group.stop()

        self._group = QParallelAnimationGroup(self)

        opacity_anim = QPropertyAnimation(self._opacity_effect, b"opacity", self._group)
        opacity_anim.setDuration(140)
        opacity_anim.setStartValue(0.0)
        opacity_anim.setEndValue(1.0)
        opacity_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._group.addAnimation(opacity_anim)

        pos_anim = QPropertyAnimation(self, b"pos", self._group)
        pos_anim.setDuration(140)
        pos_anim.setStartValue(start_pos)
        pos_anim.setEndValue(target_pos)
        pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._group.addAnimation(pos_anim)

        self._group.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        try:
            from src.vitre_shell.core.event_bus import bus
            bus.unsubscribe("night_light_changed", self._on_night_light_updated)
            bus.unsubscribe("hdr_changed", self._on_night_light_updated)
        except Exception:
            pass
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            if not cursor_service.is_animating:
                while QApplication.overrideCursor() is not None:
                    QApplication.restoreOverrideCursor()
        except Exception:
            pass

    def _on_night_light_updated(self, *args, **kwargs):
        if self.isVisible():
            self.update()

    def paintEvent(self, event):
        """
        Renders the frosted glass backdrop (or clean solid opaque background when blur is off),
        then invokes QMenu::paintEvent to draw items, checkmarks, icons, and shortcuts over it.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        is_dark = (getattr(self.theme, "mode", "dark") == "dark") if self.theme else True
        blur_on = self.is_blur_enabled()

        if blur_on:
            # Translucent tint for acrylic frosted glass
            tint = QColor(18, 22, 34, 195) if is_dark else QColor(255, 255, 255, 205)
            border_col = QColor(255, 255, 255, 38) if is_dark else QColor(0, 0, 0, 24)
            if HAS_BLUR and SharedBlurProvider is not None:
                SharedBlurProvider.paint_frosted_glass(
                    painter=painter,
                    rect=self.rect(),
                    global_pos=self.mapToGlobal(QPoint(0, 0)),
                    tint_color=tint,
                    border_color=border_col,
                    corner_radius=12,
                    blur_enabled=True
                )
            else:
                path = QPainterPath()
                path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12.0, 12.0)
                painter.fillPath(path, QBrush(tint))
                painter.setPen(QPen(border_col, 1.0))
                painter.drawPath(path)
        else:
            # Clean flat solid opaque background (no blur slice, no noise overlay)
            tint = QColor(24, 28, 42, 255) if is_dark else QColor(248, 250, 252, 255)
            border_col = QColor(255, 255, 255, 32) if is_dark else QColor(0, 0, 0, 32)
            path = QPainterPath()
            path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12.0, 12.0)
            painter.fillPath(path, QBrush(tint))
            painter.setPen(QPen(border_col, 1.0))
            painter.drawPath(path)

        painter.end()

        # Let QMenu draw items on top
        super().paintEvent(event)

        # Apply Night Light & HDR warm filter over the entire context menu surface
        try:
            from src.vitre_shell.services.brightness import brightness_service
            nl_on = getattr(brightness_service, "night_light_enabled", False)
            hdr_on = getattr(brightness_service, "hdr_enabled", False)
            if nl_on or hdr_on:
                overlay_p = QPainter(self)
                overlay_p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

                path = QPainterPath()
                path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12.0, 12.0)
                overlay_p.setClipPath(path)

                if nl_on:
                    temp_k = getattr(brightness_service, "night_light_temp", 4500)
                    factor = max(0.0, min(1.0, (6500.0 - float(temp_k)) / 4000.0))
                    if factor > 0.01:
                        r = 255
                        g = max(110, int(195 - factor * 75))
                        b = max(15, int(130 - factor * 105))
                        alpha = max(5, int(factor * 92))
                        amber_tint = QColor(r, g, b, alpha)
                        overlay_p.fillPath(path, QBrush(amber_tint))

                if hdr_on:
                    hdr_tint = QColor(10, 160, 255, 10)
                    overlay_p.fillPath(path, QBrush(hdr_tint))

                overlay_p.end()
        except Exception:
            pass

    def addMenu(self, title_or_menu):
        if isinstance(title_or_menu, str):
            submenu = VitreMenu(title_or_menu, theme=self.theme, parent=self)
            super().addMenu(submenu)
            return submenu
        elif isinstance(title_or_menu, QMenu) and not isinstance(title_or_menu, VitreMenu):
            submenu = VitreMenu(title_or_menu.title(), theme=self.theme, parent=self)
            for act in title_or_menu.actions():
                submenu.addAction(act)
            super().addMenu(submenu)
            return submenu
        return super().addMenu(title_or_menu)

    def _apply_style(self):
        is_dark = (getattr(self.theme, "mode", "dark") == "dark") if self.theme else True
        accent = getattr(self.theme, "accent", "#38bdf8") if self.theme else "#38bdf8"
        text = "#ffffff" if is_dark else "#0f172a"
        text_muted = "rgba(255, 255, 255, 0.40)" if is_dark else "rgba(15, 23, 42, 0.40)"
        hover_bg = "rgba(56, 189, 248, 0.18)" if is_dark else "rgba(2, 132, 199, 0.12)"
        hover_border = "rgba(56, 189, 248, 0.38)" if is_dark else "rgba(2, 132, 199, 0.32)"
        sep_color = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"

        self.setStyleSheet(f"""
            QMenu#vitreMenu {{
                background-color: transparent;
                border: none;
                border-radius: 12px;
                padding: 6px;
            }}
            QMenu#vitreMenu::item {{
                background-color: transparent;
                color: {text};
                font-size: 12.5px;
                font-weight: 500;
                padding: 7px 20px 7px 10px;
                margin: 2px 2px;
                border: 1px solid transparent;
                border-radius: 7px;
                min-height: 22px;
            }}
            QMenu#vitreMenu::item:selected {{
                background-color: {hover_bg};
                border: 1px solid {hover_border};
                color: {text};
            }}
            QMenu#vitreMenu::item:checked {{
                font-weight: 600;
                color: {accent};
            }}
            QMenu#vitreMenu::item:disabled {{
                color: {text_muted};
            }}
            QMenu#vitreMenu::icon {{
                padding-left: 4px;
                padding-right: 8px;
            }}
            QMenu#vitreMenu::separator {{
                height: 1px;
                background: {sep_color};
                margin: 4px 6px;
            }}
        """)

    def add_action(self, text: str, callback=None, icon_name: str = None, icon: QIcon = None) -> QAction:
        act = self.addAction(text)
        color = self.theme.icon_color() if self.theme else "#ffffff"
        if icon_name:
            act.setIcon(SvgIconHelper.fixed_icon(icon_name, color, 18))
        elif icon:
            act.setIcon(icon)
        if callback:
            def _safe_action_invoker(*args, _act=act, _cb=callback):
                def _run():
                    if not callable(_cb):
                        return
                    try:
                        _cb(*args)
                    except TypeError:
                        try:
                            _cb()
                        except TypeError:
                            try:
                                _cb(_act.isChecked() if _act else False)
                            except Exception:
                                pass
                    except Exception:
                        pass
                QTimer.singleShot(0, _run)
            act.triggered.connect(_safe_action_invoker)
        return act

    def add_submenu(self, title: str, icon_name: str = None, icon: QIcon = None) -> 'VitreMenu':
        submenu = VitreMenu(title, theme=self.theme, parent=self)
        color = self.theme.icon_color() if self.theme else "#ffffff"
        if icon_name:
            submenu.setIcon(SvgIconHelper.fixed_icon(icon_name, color, 18))
        elif icon:
            submenu.setIcon(icon)
        super().addMenu(submenu)
        return submenu

    def add_separator(self):
        self.addSeparator()

    def add_separator_line(self):
        self.addSeparator()


class VitreContextMenuFilter(QObject):
    """
    Universal event filter that intercepts context menu requests on
    text inputs (QLineEdit, QTextEdit, QPlainTextEdit) and presents them
    using the frosted glass VitreMenu with styled actions and SVG icons.
    """
    _ICON_KEYWORDS = [
        ("undo", "undo"),
        ("geri al", "undo"),
        ("redo", "redo"),
        ("yinele", "redo"),
        ("cut", "scissors"),
        ("kes", "scissors"),
        ("copy", "copy"),
        ("kopyala", "copy"),
        ("paste", "paste"),
        ("yapıştır", "paste"),
        ("delete", "trash"),
        ("sil", "trash"),
        ("select all", "check"),
        ("tümünü seç", "check"),
    ]

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.ContextMenu:
            target = watched
            if not isinstance(target, (QLineEdit, QTextEdit, QPlainTextEdit)):
                parent = watched.parent() if hasattr(watched, "parent") else None
                if isinstance(parent, (QTextEdit, QPlainTextEdit)):
                    target = parent

            if isinstance(target, (QLineEdit, QTextEdit, QPlainTextEdit)):
                if target.property("_vitre_custom_menu_active") or target.property("_has_custom_context_menu"):
                    return False

                target.setProperty("_vitre_custom_menu_active", True)
                try:
                    handled = self._show_frosted_text_menu(target, event)
                    if handled:
                        event.accept()
                        return True
                finally:
                    target.setProperty("_vitre_custom_menu_active", False)

        return super().eventFilter(watched, event)

    def _show_frosted_text_menu(self, widget, event) -> bool:
        try:
            std_menu = widget.createStandardContextMenu()
        except Exception:
            std_menu = None

        if not std_menu:
            return False

        # Resolve theme
        theme = getattr(widget, "theme", None)
        if not theme:
            curr = widget.parent()
            while curr:
                if hasattr(curr, "theme") and curr.theme:
                    theme = curr.theme
                    break
                curr = curr.parent()

        if not theme:
            try:
                from src.vitre_shell.core.config import config
                from src.vitre_shell.core.theme import Theme
                theme = Theme(config)
            except Exception:
                theme = None

        vitre_menu = VitreMenu(theme=theme, parent=widget)
        vitre_menu.setAttribute(Qt.WA_DeleteOnClose, True)

        color = theme.icon_color() if theme else "#ffffff"

        for act in std_menu.actions():
            if act.isSeparator():
                vitre_menu.addSeparator()
            else:
                raw_txt = act.text()
                clean_txt = raw_txt.replace("&", "")
                if "\t" in clean_txt:
                    parts = clean_txt.split("\t", 1)
                    clean_txt = parts[0]
                    if not act.shortcut() or act.shortcut().isEmpty():
                        act.setShortcut(parts[1])
                act.setText(clean_txt)

                if act.icon().isNull():
                    txt_lower = clean_txt.lower()
                    for kw, icon_name in self._ICON_KEYWORDS:
                        if kw in txt_lower:
                            act.setIcon(SvgIconHelper.fixed_icon(icon_name, color, 16))
                            break
                vitre_menu.addAction(act)

        std_menu.deleteLater()

        gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
        vitre_menu.exec(gp)
        return True


_context_menu_filter_instance: Optional[VitreContextMenuFilter] = None


def install_vitre_context_menu_filter(app: Optional[QApplication] = None) -> Optional[VitreContextMenuFilter]:
    """
    Installs the universal frosted glass text input context menu filter on QApplication.
    Safe to call multiple times (idempotent).
    """
    global _context_menu_filter_instance
    if _context_menu_filter_instance is not None:
        return _context_menu_filter_instance

    qapp = app or QApplication.instance()
    if qapp is not None:
        _context_menu_filter_instance = VitreContextMenuFilter(qapp)
        qapp.installEventFilter(_context_menu_filter_instance)
    return _context_menu_filter_instance


# Standard Vitre UI Component Alias
VitreMenu = VitreMenu

__all__ = [
    "VitreMenu",
    "VitreMenu",
    "VitreContextMenuFilter",
    "install_vitre_context_menu_filter"
]

