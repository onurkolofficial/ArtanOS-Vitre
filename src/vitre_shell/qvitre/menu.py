from PySide6.QtWidgets import QMenu, QGraphicsOpacityEffect
from PySide6.QtGui import QAction, QIcon, QColor, QPainter, QPainterPath, QBrush, QPen
from PySide6.QtCore import Qt, QSize, QPropertyAnimation, QParallelAnimationGroup, QEasingCurve, QPoint, QRect, QRectF
from .svgicons import SvgIconHelper

try:
    from ..core.blur import SharedBlurProvider, enable_window_blur, _generate_noise_pixmap
    HAS_BLUR = True
except Exception:
    HAS_BLUR = False
    SharedBlurProvider = None
    enable_window_blur = lambda *a, **k: False
    _generate_noise_pixmap = lambda *a, **k: None


class QVitreMenu(QMenu):
    def __init__(self, title: str = "", theme=None, parent=None):
        if isinstance(title, str) and title:
            super().__init__(title, parent)
        else:
            super().__init__(parent)
            if theme is None and isinstance(title, object) and hasattr(title, "mode"):
                theme = title
        self.theme = theme
        self.setObjectName("linosMenu")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(1.0)
        self._group = None
        # Blur state — read from config
        try:
            from ..core.config import config as _cfg
            self._blur_enabled = bool(_cfg.get("theme.blurEnabled", True))
        except Exception:
            self._blur_enabled = True
        # Apply Vitre themed cursor
        try:
            from src.vitre_shell.services.cursor_service import cursor_service
            self.setCursor(cursor_service.cursor("arrow"))
        except Exception:
            pass

        self._apply_style()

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
        # Refresh blur flag from config (live toggle)
        try:
            from ..core.config import config as _cfg
            new_blur = bool(_cfg.get("theme.blurEnabled", True))
            if new_blur != getattr(self, "_blur_enabled", True):
                self._blur_enabled = new_blur
                self._apply_style()
                self.update()
        except Exception:
            pass
        # Activate native compositor blur (picom / kwin / wayfire / DWM) for menu
        if getattr(self, "_blur_enabled", True) and HAS_BLUR:
            try:
                enable_window_blur(self, "vitre-menu")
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
        opacity_anim.setDuration(150)
        opacity_anim.setStartValue(0.0)
        opacity_anim.setEndValue(1.0)
        opacity_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._group.addAnimation(opacity_anim)

        pos_anim = QPropertyAnimation(self, b"pos", self._group)
        pos_anim.setDuration(150)
        pos_anim.setStartValue(start_pos)
        pos_anim.setEndValue(target_pos)
        pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._group.addAnimation(pos_anim)

        self._group.start()

    def paintEvent(self, event):
        # Frosted fallback when native compositor blur is unavailable (VM / software rendering)
        # If native blur is active, styleSheet semi-transparent bg is sufficient
        is_native = False
        try:
            is_native = bool(self.property("_native_blur_active"))
        except Exception:
            pass
        blur_on = getattr(self, "_blur_enabled", True)
        if blur_on and not is_native and HAS_BLUR and SharedBlurProvider is not None:
            # Try to paint blurred wallpaper slice + tint for true frosted look
            try:
                # Re-use SharedBlurProvider paint helper on this widget
                is_dark = (getattr(self.theme, "mode", "dark") == "dark") if self.theme else True
                # Tint matches styleSheet bg alpha but drawn explicitly for fallback
                if is_dark:
                    tint = QColor(18, 22, 34, 200)  # ~0.78 -> 200/255
                    border_qc = QColor(255, 255, 255, 40)
                else:
                    tint = QColor(255, 255, 255, 210)
                    border_qc = QColor(0, 0, 0, 26)
                # Use SharedBlurProvider.paint_frosted_glass which handles slice fallback
                # Create a temporary painter on the menu
                from PySide6.QtGui import QPainter as _QP
                painter = _QP(self)
                painter.setRenderHint(_QP.Antialiasing, True)
                # Clip to rounded rect
                path = QPainterPath()
                r = 12.0
                path.addRoundedRect(QRectF(0.5, 0.5, self.width()-1, self.height()-1), r, r)
                painter.setClipPath(path)
                # Blurred slice fallback via SharedBlurProvider
                # Try desktop blurred_wallpaper first (if parent is Desktop)
                drew_slice = False
                try:
                    # Walk up to find Desktop with blurred_wallpaper
                    w = self.parent()
                    # QMenu parent may be Desktop or None; also try window()
                    candidates = [self.parent(), self.window()]
                    for cand in candidates:
                        if cand and hasattr(cand, "blurred_wallpaper") and cand.blurred_wallpaper and not cand.blurred_wallpaper.isNull():
                            bw = cand.blurred_wallpaper
                            pos = self.mapTo(cand, QPoint(0, 0)) if hasattr(self, "mapTo") else QPoint(0,0)
                            # Fallback to global if mapTo fails
                            try:
                                gpos = self.mapToGlobal(QPoint(0,0))
                                cpos = cand.mapFromGlobal(gpos)
                                crop = bw.copy(cpos.x(), cpos.y(), self.width(), self.height())
                                if not crop.isNull():
                                    painter.drawPixmap(0, 0, crop)
                                    drew_slice = True
                                    break
                            except Exception:
                                pass
                    if not drew_slice:
                        # Use shared cache
                        gpos = self.mapToGlobal(QPoint(0,0))
                        slice_pm = SharedBlurProvider.get_slice(QRect(gpos, self.size()))
                        if slice_pm and not slice_pm.isNull():
                            painter.drawPixmap(0, 0, slice_pm)
                            drew_slice = True
                except Exception:
                    pass
                if not drew_slice:
                    # Solid fallback dark/light gradient tint already will be painted below
                    pass
                painter.fillPath(path, QBrush(tint))

                # Noise grain overlay (Windows Acrylic style)
                if HAS_BLUR and _generate_noise_pixmap is not None:
                    noise_pm = _generate_noise_pixmap()
                    if noise_pm and not noise_pm.isNull():
                        old_op = painter.compositionMode()
                        painter.setCompositionMode(QPainter.CompositionMode_Overlay)
                        nx = self.width() // noise_pm.width() + 1
                        ny = self.height() // noise_pm.height() + 1
                        painter.setClipPath(path)
                        for ix in range(nx):
                            for iy in range(ny):
                                painter.drawPixmap(ix * noise_pm.width(), iy * noise_pm.height(), noise_pm)
                        painter.setClipping(False)
                        painter.setCompositionMode(old_op)

                painter.setClipping(False)
                painter.setPen(QPen(border_qc, 1.0))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(QRectF(0.5, 0.5, self.width()-1, self.height()-1), r, r)
                painter.end()
                # Let QMenu draw items on top with translucent background
                # Temporarily make background transparent to avoid double fill? Keep as is:
                # Super will draw items with styleSheet semi-transparent bg over our slice,
                # which blends correctly. Call super.
            except Exception:
                pass
        super().paintEvent(event)

    def addMenu(self, title_or_menu):
        if isinstance(title_or_menu, str):
            submenu = QVitreMenu(title_or_menu, theme=self.theme, parent=self)
            super().addMenu(submenu)
            return submenu
        return super().addMenu(title_or_menu)

    def _apply_style(self):
        is_dark = (getattr(self.theme, "mode", "dark") == "dark") if self.theme else True
        accent = getattr(self.theme, "accent", "#38bdf8") if self.theme else "#38bdf8"
        # Frosted: lower opacity when blur is active so blurred backdrop shows through
        blur_on = getattr(self, "_blur_enabled", True)
        if blur_on:
            bg = "rgba(18, 22, 34, 0.78)" if is_dark else "rgba(255, 255, 255, 0.82)"
            border = "rgba(255, 255, 255, 0.16)" if is_dark else "rgba(0, 0, 0, 0.10)"
        else:
            bg = "rgba(15, 23, 42, 0.96)" if is_dark else "rgba(255, 255, 255, 0.96)"
            border = "rgba(255, 255, 255, 0.14)" if is_dark else "rgba(0, 0, 0, 0.12)"
        text = "#ffffff" if is_dark else "#0f172a"
        text_muted = "rgba(255, 255, 255, 0.40)" if is_dark else "rgba(15, 23, 42, 0.40)"
        hover_bg = "rgba(56, 189, 248, 0.18)" if is_dark else "rgba(2, 132, 199, 0.12)"
        hover_border = "rgba(56, 189, 248, 0.38)" if is_dark else "rgba(2, 132, 199, 0.32)"
        sep_color = "rgba(255, 255, 255, 0.08)" if is_dark else "rgba(0, 0, 0, 0.08)"

        self.setStyleSheet(f"""
            QMenu#linosMenu {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 12px;
                padding: 6px;
            }}
            QMenu#linosMenu::item {{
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
            QMenu#linosMenu::item:selected {{
                background-color: {hover_bg};
                border: 1px solid {hover_border};
                color: {text};
            }}
            QMenu#linosMenu::item:checked {{
                font-weight: 600;
                color: {accent};
            }}
            QMenu#linosMenu::item:disabled {{
                color: {text_muted};
            }}
            QMenu#linosMenu::icon {{
                padding-left: 4px;
                padding-right: 8px;
            }}
            QMenu#linosMenu::separator {{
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
            act.triggered.connect(callback)
        return act

    def add_submenu(self, title: str, icon_name: str = None, icon: QIcon = None) -> 'QVitreMenu':
        submenu = QVitreMenu(title, theme=self.theme, parent=self)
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

