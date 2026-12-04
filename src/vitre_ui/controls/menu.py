from typing import Optional, Union
from PySide6.QtWidgets import (
    QMenu, QGraphicsOpacityEffect, QApplication,
    QLineEdit, QTextEdit, QPlainTextEdit
)
from PySide6.QtGui import (
    QAction, QIcon, QColor, QPainter, QPainterPath,
    QBrush, QPen, QPixmap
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
    Modern frosted glass acrylic popup & context menu for the ArtanOS Vitre Desktop.
    Features:
    - Standard fixed menu width (default 250px, configurable via menu_width / fixed_width)
    - Clean text truncation with ellipsis ('...') when action label exceeds available space
    - Dual icon slot architecture supporting 4 standard structural patterns:
        1: [BOŞ] [METİN] [BOŞ]     (Empty left, text, empty right)
        2: [SİMGE] [METİN] [BOŞ]   (Left icon, text, empty right)
        3: [SİMGE] [METİN] [SİMGE] (Left icon, text, right icon)
        4: [BOŞ] [METİN] [SİMGE]   (Empty left, text, right icon)
    - Real-time wallpaper blur slices, noise grain overlays, smooth opening animation
    - Responsive hover pills, checkable action indicators, and shortcut badges
    - Supports unique ID registration and querying via VitreMenu.getId("element_id").
    """
    DEFAULT_MENU_WIDTH = 250
    DEFAULT_ITEM_HEIGHT = 32

    def __init__(
        self,
        title: str = "",
        theme=None,
        parent=None,
        id: Optional[str] = None,
        menu_width: int = DEFAULT_MENU_WIDTH,
        fixed_width: Optional[int] = None,
        align_icons: bool = True,
        **kwargs
    ):
        if isinstance(title, str) and title:
            super().__init__(title, parent)
        else:
            super().__init__(parent)
            if theme is None and isinstance(title, object) and hasattr(title, "mode"):
                theme = title

        self._explicit_theme = (theme is not None)
        if theme is None:
            try:
                from src.vitre_ui.core.theme import VitreTheme
                theme = VitreTheme.current()
            except Exception:
                pass

        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._menu_width = int(fixed_width or menu_width)
        self._align_icons = align_icons
        self.setFixedWidth(self._menu_width)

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

        # Subscribe to live theme updates
        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self.apply_palette)
        except Exception:
            pass

        # Apply Vitre themed cursor
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass

        self._apply_style()

    def set_menu_width(self, width: int):
        """Sets a fixed menu width and updates layout constraints."""
        self._menu_width = max(100, int(width))
        self.setFixedWidth(self._menu_width)
        self.updateGeometry()
        self.update()

    def menu_width(self) -> int:
        """Returns the current fixed menu width."""
        return self._menu_width

    # Semantic aliases for fixed width configuration
    set_fixed_width = set_menu_width
    fixed_width = menu_width

    def sizeHint(self) -> QSize:
        sh = super().sizeHint()
        return QSize(self._menu_width, max(24, sh.height()))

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

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        has_open_submenu = any(a.menu() and a.menu().isVisible() for a in self.actions())
        if not has_open_submenu:
            self.setActiveAction(None)
            self.update()

    def keyPressEvent(self, event):
        super().keyPressEvent(event)
        self.update()

    def showEvent(self, event):
        self.setFixedWidth(self._menu_width)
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

        # Clamp menu position to screen boundaries so it never goes off-screen.
        # Use global coordinates (mapToGlobal) because self.pos() may be
        # parent-relative depending on how the QMenu was created/shown.
        global_pos = self.mapToGlobal(QPoint(0, 0))
        screen = QApplication.screenAt(global_pos) or QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            m_w = self.width() if self.width() > 0 else self._menu_width
            m_h = self.sizeHint().height() if hasattr(self, 'sizeHint') else self.height()

            # Clamp X: keep menu within left/right screen edges.
            # If menu is wider than the screen, pin to the left edge.
            if m_w > avail.width():
                cx = avail.left()
            else:
                cx = max(avail.left() + 4, min(global_pos.x(), avail.right() - m_w - 4))

            # Clamp Y: keep menu within top/bottom screen edges.
            # If menu is taller than the screen, pin to the top edge.
            if m_h > avail.height():
                cy = avail.top()
            else:
                cy = max(avail.top() + 4, min(global_pos.y(), avail.bottom() - m_h - 4))

            target_pos = QPoint(int(cx), int(cy))
            self.move(target_pos)
        else:
            target_pos = QPoint(int(global_pos.x()), int(global_pos.y()))

        # Animation start offset: slide up slightly from final position.
        # Ensure the start position does not go above the top screen edge.
        start_y = target_pos.y() - 6
        if screen:
            start_y = max(start_y, avail.top())
        start_pos = QPoint(target_pos.x(), start_y)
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

    def _resolve_current_theme(self):
        """Resolves active VitreTheme or explicitly provided theme."""
        if self.theme is not None:
            return self.theme
        try:
            from src.vitre_ui.core.theme import VitreTheme
            return VitreTheme.current()
        except Exception:
            return None

    def closeEvent(self, event):
        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.unsubscribe(self.apply_palette)
        except Exception:
            pass
        super().closeEvent(event)

    def apply_palette(self, palette):
        """Allows dynamic live palette updates on VitreMenu."""
        self.theme = palette
        self._apply_style()
        self.update()

    def _get_theme_icon_color(self) -> str:
        """Safely extracts icon color across VitrePalette, Theme, or fallback."""
        theme_obj = self._resolve_current_theme()

        if theme_obj is not None:
            if callable(getattr(theme_obj, "icon_color", None)):
                try:
                    return str(theme_obj.icon_color())
                except Exception:
                    pass
            for attr in ("text_primary", "text", "foreground"):
                val = getattr(theme_obj, attr, None)
                if val:
                    return str(val)
            if hasattr(theme_obj, "is_dark"):
                is_dark = theme_obj.is_dark() if callable(theme_obj.is_dark) else theme_obj.is_dark
                return "#ffffff" if is_dark else "#0f172a"
            if getattr(theme_obj, "mode", "dark") == "light":
                return "#0f172a"
        return "#ffffff"

    def _resolve_icon(self, icon_val, color: Optional[str] = None, size: int = 18) -> Optional[QIcon]:
        """Resolves icon string, QPixmap, or QIcon into a renderable QIcon."""
        if not icon_val:
            return None
        col = color or self._get_theme_icon_color()
        if isinstance(icon_val, str):
            try:
                return SvgIconHelper.fixed_icon(icon_val, col, size)
            except Exception:
                return None
        elif isinstance(icon_val, QPixmap):
            return QIcon(icon_val)
        elif isinstance(icon_val, QIcon):
            return icon_val
        return None

    def paintEvent(self, event):
        """
        Renders the frosted glass backdrop (or clean solid opaque background when blur is off),
        followed by pixel-perfect rendering of menu items:
        - Fixed menu width with custom item pills
        - Dynamic text elision with '...' for overflowing text
        - Dual icon slots: [Left Icon / Blank] [Text] [Right Icon / Shortcut / Blank]
        - Night light and HDR color warmth overlays
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        theme_obj = self._resolve_current_theme()

        if theme_obj is not None:
            if hasattr(theme_obj, "is_dark"):
                val = theme_obj.is_dark
                is_dark = bool(val() if callable(val) else val)
            else:
                is_dark = (getattr(theme_obj, "mode", "dark") == "dark")
        else:
            is_dark = True

        blur_on = self.is_blur_enabled()
        accent = getattr(theme_obj, "accent", "#38bdf8") if theme_obj else "#38bdf8"
        text_color = QColor(255, 255, 255) if is_dark else QColor(15, 23, 42)
        text_muted = QColor(255, 255, 255, 100) if is_dark else QColor(15, 23, 42, 110)
        hover_bg = QColor(56, 189, 248, 45) if is_dark else QColor(2, 132, 199, 30)
        hover_border = QColor(56, 189, 248, 95) if is_dark else QColor(2, 132, 199, 80)
        sep_color = QColor(255, 255, 255, 20) if is_dark else QColor(0, 0, 0, 20)
        icon_color = self._get_theme_icon_color()

        # 1. Frosted Glass or Solid Flat Background
        if blur_on:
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
            tint = QColor(24, 28, 42, 255) if is_dark else QColor(248, 250, 252, 255)
            border_col = QColor(255, 255, 255, 32) if is_dark else QColor(0, 0, 0, 32)
            path = QPainterPath()
            path.addRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12.0, 12.0)
            painter.fillPath(path, QBrush(tint))
            painter.setPen(QPen(border_col, 1.0))
            painter.drawPath(path)

        # 2. Alignment evaluation: determine if any action in the menu has a left icon or checkmark
        menu_has_left_icons = self._align_icons and any(
            bool(
                a.property("_vitre_left_icon")
                or (not a.icon().isNull())
                or a.isCheckable()
                or (a.property("_vitre_reserve_left") is True)
            )
            for a in self.actions() if a.isVisible() and not a.isSeparator()
        )

        active_act = self.activeAction()
        fm = painter.fontMetrics()

        # 3. Paint menu items
        for act in self.actions():
            if not act.isVisible():
                continue

            geom = self.actionGeometry(act)
            item_rect = QRect(6, geom.y(), self.width() - 12, geom.height())

            if act.isSeparator():
                y = geom.center().y()
                painter.setPen(QPen(sep_color, 1.0))
                painter.drawLine(item_rect.left() + 4, y, item_rect.right() - 4, y)
                continue

            is_hovered = (act == active_act and act.isEnabled())
            is_enabled = act.isEnabled()
            is_checked = act.isChecked()
            is_submenu = (act.menu() is not None)

            # Draw hovered item pill
            if is_hovered:
                painter.setBrush(QBrush(hover_bg))
                painter.setPen(QPen(hover_border, 1.0))
                painter.drawRoundedRect(
                    QRectF(item_rect.left() + 0.5, item_rect.top() + 0.5, item_rect.width() - 1, item_rect.height() - 1),
                    7.0, 7.0
                )

            # Left slot: [SİMGE] or [BOŞ]
            l_val = act.property("_vitre_left_icon") or (act.icon() if not act.icon().isNull() else None)
            l_obj = self._resolve_icon(l_val, icon_color, 18)
            reserve_left = act.property("_vitre_reserve_left")
            should_reserve_left = (reserve_left is True) or (reserve_left is None and menu_has_left_icons)

            if l_obj and not l_obj.isNull():
                box = QRect(item_rect.left() + 7, item_rect.top() + (item_rect.height() - 18) // 2, 18, 18)
                mode = QIcon.Mode.Normal if is_enabled else QIcon.Mode.Disabled
                l_obj.paint(painter, box, Qt.AlignmentFlag.AlignCenter, mode)
                text_left = item_rect.left() + 34
            elif is_checked:
                chk_ic = SvgIconHelper.fixed_icon("check", accent, 16)
                box = QRect(item_rect.left() + 7, item_rect.top() + (item_rect.height() - 16) // 2, 16, 16)
                chk_ic.paint(painter, box, Qt.AlignmentFlag.AlignCenter)
                text_left = item_rect.left() + 34
            elif should_reserve_left:
                text_left = item_rect.left() + 34
            else:
                text_left = item_rect.left() + 12

            # Right slot: [SİMGE], Submenu chevron, Shortcut badge, or [BOŞ]
            r_val = act.property("_vitre_right_icon") or act.property("_vitre_right_icon_name")
            shortcut_str = act.shortcut().toString() if (act.shortcut() and not act.shortcut().isEmpty()) else ""

            if is_submenu:
                chev = SvgIconHelper.fixed_icon("chevron-right", icon_color, 14)
                box = QRect(item_rect.right() - 22, item_rect.top() + (item_rect.height() - 14) // 2, 14, 14)
                mode = QIcon.Mode.Normal if is_enabled else QIcon.Mode.Disabled
                chev.paint(painter, box, Qt.AlignmentFlag.AlignCenter, mode)
                text_right = item_rect.right() - 28
            elif r_val:
                r_obj = self._resolve_icon(r_val, icon_color, 18)
                if r_obj and not r_obj.isNull():
                    box = QRect(item_rect.right() - 25, item_rect.top() + (item_rect.height() - 18) // 2, 18, 18)
                    mode = QIcon.Mode.Normal if is_enabled else QIcon.Mode.Disabled
                    r_obj.paint(painter, box, Qt.AlignmentFlag.AlignCenter, mode)
                text_right = item_rect.right() - 32
            elif shortcut_str:
                sc_w = fm.horizontalAdvance(shortcut_str)
                sc_box = QRect(item_rect.right() - sc_w - 6, item_rect.top(), sc_w, item_rect.height())
                painter.setPen(text_muted)
                painter.drawText(sc_box, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, shortcut_str)
                text_right = item_rect.right() - sc_w - 14
            elif act.property("_vitre_reserve_right"):
                text_right = item_rect.right() - 32
            else:
                text_right = item_rect.right() - 10

            # Middle text slot: elide with '...' when exceeding available width
            avail_w = max(10, text_right - text_left)
            clean_text = act.text().replace("&", "").strip()
            elided = fm.elidedText(clean_text, Qt.TextElideMode.ElideRight, avail_w)

            t_col = text_muted if not is_enabled else (QColor(accent) if is_checked else text_color)
            painter.setPen(t_col)
            t_box = QRect(text_left, item_rect.top(), avail_w, item_rect.height())
            painter.drawText(t_box, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

        painter.end()

        # 4. Night Light & HDR Warm Filter Overlay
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

        except Exception:
            pass

    def addAction(self, *args, left_icon=None, right_icon=None, reserve_left=None, reserve_right=None) -> QAction:
        """
        Extends QMenu.addAction with Vitre dual-icon support:
        - left_icon: SVG icon name, QPixmap, or QIcon for left slot
        - right_icon: SVG icon name, QPixmap, or QIcon for right slot
        - reserve_left: Force left alignment padding even if no icon
        - reserve_right: Force right alignment padding even if no icon
        """
        action = super().addAction(*args)
        if left_icon is not None:
            action.setProperty("_vitre_left_icon", left_icon)
            if isinstance(left_icon, QIcon):
                action.setIcon(left_icon)
        if right_icon is not None:
            action.setProperty("_vitre_right_icon", right_icon)
        if reserve_left is not None:
            action.setProperty("_vitre_reserve_left", reserve_left)
        if reserve_right is not None:
            action.setProperty("_vitre_reserve_right", reserve_right)
        return action

    add_action = addAction

    def addMenu(self, title_or_menu):
        if isinstance(title_or_menu, str):
            submenu = VitreMenu(
                title_or_menu,
                theme=self.theme,
                parent=self,
                menu_width=self._menu_width,
                align_icons=self._align_icons
            )
            super().addMenu(submenu)
            return submenu
        elif isinstance(title_or_menu, QMenu) and not isinstance(title_or_menu, VitreMenu):
            submenu = VitreMenu(
                title_or_menu.title(),
                theme=self.theme,
                parent=self,
                menu_width=self._menu_width,
                align_icons=self._align_icons
            )
            for act in title_or_menu.actions():
                submenu.addAction(act)
            super().addMenu(submenu)
            return submenu
        return super().addMenu(title_or_menu)

    def _apply_style(self):
        self.setStyleSheet("""
            QMenu#vitreMenu {
                background-color: transparent;
                border: none;
                border-radius: 12px;
                padding: 6px;
            }
            QMenu#vitreMenu::item {
                background-color: transparent;
                color: transparent;
                font-size: 12.5px;
                font-weight: 500;
                padding: 5px 10px;
                margin: 1px 2px;
                border: none;
                min-height: 24px;
            }
            QMenu#vitreMenu::separator {
                height: 1px;
                background: transparent;
                margin: 4px 6px;
            }
        """)

    def add_action(
        self,
        text: str,
        callback=None,
        left_icon: Optional[Union[str, QIcon, QPixmap]] = None,
        right_icon: Optional[Union[str, QIcon, QPixmap]] = None,
        icon_name: Optional[str] = None,
        icon: Optional[Union[QIcon, str]] = None,
        right_icon_name: Optional[str] = None,
        shortcut: Optional[str] = None,
        reserve_left_space: Optional[bool] = None,
        reserve_right_space: Optional[bool] = None,
        checkable: bool = False,
        checked: bool = False,
        enabled: bool = True,
    ) -> QAction:
        """
        Adds a standardized Vitre UI action supporting dual icon slots and text elision:
        - Structure 1: [BOŞ] [METİN] [BOŞ]     (left_icon=None, right_icon=None)
        - Structure 2: [SİMGE] [METİN] [BOŞ]   (left_icon=..., right_icon=None)
        - Structure 3: [SİMGE] [METİN] [SİMGE] (left_icon=..., right_icon=...)
        - Structure 4: [BOŞ] [METİN] [SİMGE]   (left_icon=None, right_icon=...)
        """
        act = self.addAction(text)
        l_ic = left_icon or icon_name or icon
        r_ic = right_icon or right_icon_name

        if l_ic is not None:
            act.setProperty("_vitre_left_icon", l_ic)
            if isinstance(l_ic, QIcon) and not l_ic.isNull():
                act.setIcon(l_ic)
        if r_ic is not None:
            act.setProperty("_vitre_right_icon", r_ic)
        if reserve_left_space is not None:
            act.setProperty("_vitre_reserve_left", reserve_left_space)
        if reserve_right_space is not None:
            act.setProperty("_vitre_reserve_right", reserve_right_space)

        act.setCheckable(checkable)
        if checkable and checked:
            act.setChecked(True)
        act.setEnabled(enabled)

        if shortcut:
            act.setShortcut(shortcut)

        if callback:
            def _safe_action_invoker(*args, _act=act, _cb=callback):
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
            act.triggered.connect(_safe_action_invoker)
        return act

    @staticmethod
    def set_action_left_icon(act: QAction, icon: Optional[Union[str, QIcon, QPixmap]], reserve_space: Optional[bool] = None):
        """Attaches or updates the left icon on an existing QAction."""
        act.setProperty("_vitre_left_icon", icon)
        if reserve_space is not None:
            act.setProperty("_vitre_reserve_left", reserve_space)
        if isinstance(icon, QIcon) and not icon.isNull():
            act.setIcon(icon)

    @staticmethod
    def set_action_right_icon(act: QAction, icon: Optional[Union[str, QIcon, QPixmap]], reserve_space: Optional[bool] = None):
        """Attaches or updates the right icon on an existing QAction."""
        act.setProperty("_vitre_right_icon", icon)
        if reserve_space is not None:
            act.setProperty("_vitre_reserve_right", reserve_space)

    @staticmethod
    def set_action_icons(act: QAction, left_icon=None, right_icon=None):
        """Convenience method to set both left and right icons on an action."""
        if left_icon is not None:
            VitreMenu.set_action_left_icon(act, left_icon)
        if right_icon is not None:
            VitreMenu.set_action_right_icon(act, right_icon)

    def add_submenu(
        self,
        title: str,
        icon_name: Optional[str] = None,
        icon: Optional[QIcon] = None,
        left_icon: Optional[Union[str, QIcon, QPixmap]] = None,
        right_icon: Optional[Union[str, QIcon, QPixmap]] = None,
    ) -> 'VitreMenu':
        """Creates and attaches a nested VitreMenu submenu inheriting width and theme."""
        submenu = VitreMenu(
            title,
            theme=self.theme,
            parent=self,
            menu_width=self._menu_width,
            align_icons=self._align_icons
        )
        l_ic = left_icon or icon_name or icon
        r_ic = right_icon
        color = self._get_theme_icon_color()

        if l_ic:
            submenu.menuAction().setProperty("_vitre_left_icon", l_ic)
            resolved = self._resolve_icon(l_ic, color, 18)
            if resolved:
                submenu.setIcon(resolved)
        if r_ic:
            submenu.menuAction().setProperty("_vitre_right_icon", r_ic)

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
                from src.vitre_ui.core.theme import VitreTheme
                theme = VitreTheme.current()
            except Exception:
                try:
                    from src.vitre_shell.core.config import config
                    from src.vitre_shell.core.theme import Theme
                    theme = Theme(config)
                except Exception:
                    theme = None

        vitre_menu = VitreMenu(theme=theme, parent=widget)
        vitre_menu.setAttribute(Qt.WA_DeleteOnClose, True)

        color = vitre_menu._get_theme_icon_color()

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


__all__ = [
    "VitreMenu",
    "VitreContextMenuFilter",
    "install_vitre_context_menu_filter",
]

