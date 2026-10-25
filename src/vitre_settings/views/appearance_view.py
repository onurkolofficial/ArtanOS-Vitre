"""
Vitre Settings - Appearance & Wallpaper View (Görünüm & Tema)
"""

from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QPushButton, QFileDialog, QComboBox,
    QGraphicsOpacityEffect
)
from PySide6.QtCore import Qt, QSize, Signal, QPropertyAnimation, QEasingCurve, QTimer, QPoint, QRect, QRectF, Property
from PySide6.QtGui import QPixmap, QCursor, QPainter, QPainterPath, QColor, QBrush
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch
from src.vitre_settings.widgets import VitreSelectBox
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.services.wallpaper_service import wallpaper_service
from src.vitre_shell.services.battery import battery_service
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_shell.core.i18n import _


_WALLPAPER_THUMB_CACHE = {}


def get_wallpaper_thumbnail(path_str: str) -> QPixmap:
    """Fast wallpaper thumbnail decoding and caching."""
    if path_str in _WALLPAPER_THUMB_CACHE and not _WALLPAPER_THUMB_CACHE[path_str].isNull():
        return _WALLPAPER_THUMB_CACHE[path_str]

    p = Path(path_str)
    if not p.exists():
        return SvgIconHelper.fixed_pixmap("image", "#94a3b8", 24)

    try:
        from PySide6.QtGui import QImageReader
        reader = QImageReader(path_str)
        orig_sz = reader.size()
        if orig_sz.isValid() and orig_sz.width() > 0 and orig_sz.height() > 0:
            scale = max(136.0 / orig_sz.width(), 81.0 / orig_sz.height())
            reader.setScaledSize(QSize(max(1, int(orig_sz.width() * scale)), max(1, int(orig_sz.height() * scale))))
            img = reader.read()
            if not img.isNull():
                pm = QPixmap.fromImage(img)
                crop_x = max(0, (pm.width() - 136) // 2)
                crop_y = max(0, (pm.height() - 81) // 2)
                cropped = pm.copy(crop_x, crop_y, 136, 81)
                _WALLPAPER_THUMB_CACHE[path_str] = cropped
                return cropped
    except Exception:
        pass

    try:
        pm = QPixmap(path_str)
        if not pm.isNull():
            pm_scaled = pm.scaled(QSize(136, 81), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            crop_x = max(0, (pm_scaled.width() - 136) // 2)
            crop_y = max(0, (pm_scaled.height() - 81) // 2)
            cropped = pm_scaled.copy(crop_x, crop_y, 136, 81)
            _WALLPAPER_THUMB_CACHE[path_str] = cropped
            return cropped
    except Exception:
        pass

    return SvgIconHelper.fixed_pixmap("image", "#94a3b8", 24)


class WallpaperThumbWidget(QFrame):
    """
    Clickable wallpaper thumbnail box with active border highlight.
    """
    selected = Signal(str)

    def __init__(self, name: str, path: str, is_active: bool = False, parent=None, theme=None):
        super().__init__(parent)
        self.name = name
        self.path = path
        self.is_active = is_active
        self.theme = theme
        self.setFixedSize(140, 85)
        self.setCursor(Qt.PointingHandCursor)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.img_lbl = QLabel()
        self.img_lbl.setAlignment(Qt.AlignCenter)
        self.img_lbl.setStyleSheet("border-radius: 4px; background: transparent; border: none;")

        # Load pixmap using high-speed thumbnail cache
        self.img_lbl.setPixmap(get_wallpaper_thumbnail(self.path))

        layout.addWidget(self.img_lbl)
        self.set_active(self.is_active)

    def set_active(self, active: bool):
        self.is_active = active
        tokens = get_theme_tokens(self.theme)
        if active:
            self.setStyleSheet(f"""
                QFrame {{
                    border: 2.5px solid {tokens['accent']};
                    border-radius: 6px;
                    background: transparent;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame {{
                    border: 1px solid {tokens['card_border']};
                    border-radius: 6px;
                    background: transparent;
                }}
                QFrame:hover {{
                    border: 1.5px solid {tokens['accent_light']};
                }}
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.path)
        super().mousePressEvent(event)


class ThemeTransitionOverlay(QWidget):
    """Modern theme transition overlay — captures old theme pixmap and fades to new theme.
    Prevents perceived freeze by showing smooth 350ms cross-fade while heavy Theme.apply runs.
    """
    def __init__(self, parent, old_pixmap: QPixmap, center: QPoint = None, parent_rect: QRect = None):
        super().__init__(parent)
        self._pixmap = old_pixmap
        self._center = center or QPoint(parent.width() // 2, parent.height() // 2)
        # Map center to overlay coordinates
        try:
            if parent and center:
                # center is global, convert to overlay local
                self._center = parent.mapFromGlobal(center) if hasattr(parent, "mapFromGlobal") else center
        except Exception:
            pass
        self._radius = 0.0
        self._max_radius = 0.0
        try:
            if parent_rect:
                # Max radius to cover entire window from center
                corners = [
                    QPoint(0, 0),
                    QPoint(parent_rect.width(), 0),
                    QPoint(0, parent_rect.height()),
                    QPoint(parent_rect.width(), parent_rect.height()),
                ]
                self._max_radius = max(((self._center - c).manhattanLength() for c in corners))
                # More accurate Euclidean
                import math
                self._max_radius = max(math.hypot(self._center.x() - c.x(), self._center.y() - c.y()) for c in corners)
            else:
                self._max_radius = max(parent.width(), parent.height()) * 1.5 if parent else 800
        except Exception:
            self._max_radius = 1200

        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        # Cover parent
        try:
            self.setGeometry(parent.rect() if parent else QRect(0, 0, 800, 600))
        except Exception:
            pass
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool) if parent is None else self.setWindowFlags(Qt.Widget)
        # Opacity effect for fade
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self._opacity_effect.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity_effect)
        self.show()
        self.raise_()

    def get_radius(self) -> float:
        return self._radius

    def set_radius(self, r: float):
        self._radius = r
        self.update()

    radius = Property(float, get_radius, set_radius)

    def paintEvent(self, event):
        if self._pixmap is None or self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        # Circular reveal: clip to circle expanding from center, outside is transparent (shows new theme underneath)
        # For fade effect, we just draw the old pixmap with opacity; circular clip adds modern feel
        if self._radius > 0 and self._radius < self._max_radius:
            path = QPainterPath()
            path.addEllipse(self._center, self._radius, self._radius)
            painter.setClipPath(path)
        # Draw old pixmap stretched to overlay size
        try:
            painter.drawPixmap(self.rect(), self._pixmap)
        except Exception:
            pass
        painter.end()


class AppearanceView(QWidget):
    """
    Appearance configuration: Dark/Light theme, Blur effects, Shadows, and Wallpaper picker.
    """
    theme_changed = Signal(str)

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._thumb_widgets = []
        self._init_ui()

    def _clear_layout(self, layout):
        """Recursively clears a layout, hiding popups and deleting widgets/layouts."""
        if layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                # Hide any popup (e.g. QComboBox dropdown) before deletion
                try:
                    if hasattr(w, "hidePopup"):
                        w.hidePopup()
                except Exception:
                    pass
                w.setParent(None)
                w.deleteLater()
            else:
                child_layout = item.layout()
                if child_layout is not None:
                    self._clear_layout(child_layout)
                    child_layout.deleteLater()
            # Also handle spacer items (no widget/layout) — just discard
        # Finally delete the layout itself if it's not the view's main layout being replaced
        # (The caller handles deleting the top-level layout)

    def _init_ui(self):
        # FIX: Prevent blue focus overlay (QScrollArea viewport highlight) and orphaned layouts
        try:
            self.setFocusPolicy(Qt.NoFocus)
            # Ensure viewport of parent scroll area (if any) also has NoFocus
            p = self.parentWidget()
            while p is not None:
                try:
                    if hasattr(p, "viewport"):
                        p.viewport().setFocusPolicy(Qt.NoFocus)
                        p.viewport().setAutoFillBackground(False)
                    p.setFocusPolicy(Qt.NoFocus)
                except Exception:
                    pass
                p = p.parentWidget()
        except Exception:
            pass
        # FIX: Properly clear old layout without leaving orphaned nested layouts/widgets (blue overlay bug)
        # Use temp-widget trick to detach old layout from self (required by Qt; setParent(None) alone leaves widget's layout pointer set)
        old_layout = self.layout()
        if old_layout is not None:
            self._clear_layout(old_layout)
            # Detach: reparent old layout to a temporary widget, then delete the temp widget
            # This is the Qt-approved way to remove a layout from a widget
            tmp = QWidget()
            tmp.setLayout(old_layout)
            tmp.deleteLater()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)

        # 1. Blue Header Banner
        self.banner = QFrame()
        self.banner.setObjectName("appBanner")
        self.banner.setStyleSheet(f"""
            QFrame#appBanner {{
                background: {tokens['banner_bg']};
                border: 1px solid {tokens['banner_border']};
                border-radius: 12px;
            }}
        """)
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setStyleSheet(f"""
            QLabel {{
                background: {tokens['banner_icon_bg']};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("palette", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Appearance & Theme"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Dark/light theme, window shadows, blur effects and desktop wallpapers"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)

        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 1. Theme Mode
        self.sec_theme = QLabel(_("Theme Mode"))
        self.sec_theme.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_theme)

        card_theme = SettingCard(theme=self.theme)
        is_dark = (config.get("theme.mode", "dark") == "dark")
        self.sw_dark = ToggleSwitch(is_dark)
        self.sw_dark.toggled.connect(self._on_toggle_theme)
        row_theme = SettingRow(_("Dark Mode"), _("Dark color theme and high-contrast interface"), self.sw_dark, theme=self.theme)
        card_theme.add_widget(row_theme)
        layout.addWidget(card_theme)

        # 2. Visual Effects
        self.sec_fx = QLabel(_("Visual Effects"))
        self.sec_fx.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_fx)

        is_power_saver = (battery_service.power_profile == "power-saver")
        if is_power_saver:
            warn = QFrame()
            warn.setStyleSheet(f"""
                QFrame {{
                    background: {tokens['warning_bg']};
                    border: 1px solid {tokens['warning_border']};
                    border-radius: 6px;
                    padding: 8px 14px;
                }}
            """)
            w_layout = QHBoxLayout(warn)
            w_layout.setContentsMargins(8, 6, 8, 6)
            w_lbl = QLabel(_("Transparency and shadow effects are disabled in Power Saver mode for battery life."))
            w_lbl.setStyleSheet(f"font-size: 12.5px; color: {tokens['warning']}; background: transparent; border: none;")
            w_layout.addWidget(w_lbl)
            layout.addWidget(warn)

        card_fx = SettingCard(theme=self.theme)
        is_blur = bool(config.get("theme.blurEnabled", True))
        self.sw_blur = ToggleSwitch(is_blur)
        self.sw_blur.setEnabled(not is_power_saver)
        self.sw_blur.toggled.connect(self._on_toggle_blur)
        row_blur = SettingRow(_("Transparency & Blur Effects"), _("Real-time background frosted glass blur across windows and panels"), self.sw_blur, theme=self.theme)
        card_fx.add_widget(row_blur)
        card_fx.add_separator()

        intensity_frame = QFrame()
        intensity_frame.setStyleSheet("background: transparent; border: none;")
        int_layout = QHBoxLayout(intensity_frame)
        int_layout.setContentsMargins(0, 0, 0, 0)
        int_layout.setSpacing(10)

        int_desc = QLabel(_("Blur Intensity"))
        int_desc.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        int_desc.setMinimumWidth(180)
        int_layout.addWidget(int_desc, 0, Qt.AlignVCenter)

        self.combo_blur_intensity = VitreSelectBox(theme=self.theme)
        self.combo_blur_intensity.setFixedWidth(200)
        self.combo_blur_intensity.addItems([
            _("Light"),
            _("Strong"),
            _("Ultra")
        ])
        intensity_keys = ["low", "high", "ultra"]
        current_intensity = config.get("wallpaper.blurIntensity", "high")
        if current_intensity in ("very_high", "high"):
            current_idx = 1
        elif current_intensity == "ultra":
            current_idx = 2
        else:
            current_idx = 0
        self.combo_blur_intensity.setCurrentIndex(current_idx)
        self.combo_blur_intensity.setEnabled(is_blur and not is_power_saver)
        self.combo_blur_intensity.currentIndexChanged.connect(self._on_change_blur_intensity)
        int_layout.addWidget(self.combo_blur_intensity, 0, Qt.AlignVCenter)

        card_fx.add_widget(intensity_frame)
        card_fx.add_separator()

        backdrop_frame = QFrame()
        backdrop_frame.setStyleSheet("background: transparent; border: none;")
        bd_layout = QHBoxLayout(backdrop_frame)
        bd_layout.setContentsMargins(0, 0, 0, 0)
        bd_layout.setSpacing(10)

        self.bd_desc = QLabel(_("Desktop Background Highlight"))
        self.bd_desc.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.bd_desc.setMinimumWidth(180)
        bd_layout.addWidget(self.bd_desc, 0, Qt.AlignVCenter)

        self.combo_backdrop_highlight = VitreSelectBox(theme=self.theme)
        self.combo_backdrop_highlight.setFixedWidth(200)
        self.combo_backdrop_highlight.addItems([
            _("Subtle (Default)"),
            _("Prominent"),
            _("None"),
        ])
        current_bd = config.get("theme.backdropHighlight", "subtle")
        if current_bd == "prominent":
            cur_bd_idx = 1
        elif current_bd == "none":
            cur_bd_idx = 2
        else:
            cur_bd_idx = 0
        self.combo_backdrop_highlight.setCurrentIndex(cur_bd_idx)
        self.combo_backdrop_highlight.setEnabled(is_blur and not is_power_saver)
        self.combo_backdrop_highlight.currentIndexChanged.connect(self._on_change_backdrop_highlight)
        bd_layout.addWidget(self.combo_backdrop_highlight, 0, Qt.AlignVCenter)

        card_fx.add_widget(backdrop_frame)

        is_shadows = bool(config.get("theme.shadowsEnabled", True))
        self.sw_shadows = ToggleSwitch(is_shadows)
        self.sw_shadows.setEnabled(not is_power_saver)
        self.sw_shadows.toggled.connect(self._on_toggle_shadows)
        row_shadows = SettingRow(_("Window Shadows"), _("Depth shadows for windows, notifications and pop-up menus"), self.sw_shadows, theme=self.theme)
        card_fx.add_widget(row_shadows)
        layout.addWidget(card_fx)

        # 3. Wallpaper Section
        sec_wp_row = QHBoxLayout()
        self.sec_wp = QLabel(_("Desktop Wallpaper"))
        self.sec_wp.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        sec_wp_row.addWidget(self.sec_wp)
        sec_wp_row.addStretch(1)

        btn_browse = QPushButton(f"  {_('Choose Custom Image…')}")
        btn_browse.setIcon(SvgIconHelper.fixed_icon("image", tokens['btn_text'], 14))
        btn_browse.setIconSize(QSize(14, 14))
        btn_browse.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                min-height: 32px;
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12.5px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self._on_browse_wallpaper)
        sec_wp_row.addWidget(btn_browse)
        layout.addLayout(sec_wp_row)

        card_wp = SettingCard(theme=self.theme)
        wp_grid = QGridLayout()
        wp_grid.setSpacing(10)

        wallpapers = wallpaper_service.wallpapers
        curr_wp = wallpaper_service.current_wallpaper
        self._thumb_widgets.clear()

        seen_keys = set()
        unique_wps = []
        for wp in wallpapers:
            key = wp["name"].lower()
            if key not in seen_keys:
                seen_keys.add(key)
                unique_wps.append(wp)

        for idx, wp in enumerate(unique_wps):
            is_active = (wp["path"] == curr_wp or wp["name"] == Path(curr_wp).name)
            thumb = WallpaperThumbWidget(wp["name"], wp["path"], is_active, theme=self.theme)
            thumb.selected.connect(self._on_select_wallpaper)
            self._thumb_widgets.append(thumb)

            row = idx // 4
            col = idx % 4
            wp_grid.addWidget(thumb, row, col)

        card_wp.add_widget(self._wrap_layout(wp_grid))
        layout.addWidget(card_wp)

        layout.addStretch(1)

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def retranslate_ui(self):
        """Retranslate entire view on dynamic locale change."""
        self._init_ui()

    def _update_theme_inplace(self):
        """Lightweight in-place theme refresh without full rebuild (avoids 5-6s freeze)."""
        try:
            tokens = get_theme_tokens(self.theme)
        except Exception:
            tokens = get_theme_tokens(None)
        # Banner
        try:
            if hasattr(self, "banner"):
                self.banner.setStyleSheet(f"""
                    QFrame#appBanner {{
                        background: {tokens['banner_bg']};
                        border: 1px solid {tokens['banner_border']};
                        border-radius: 12px;
                    }}
                """)
            if hasattr(self, "icon_lbl"):
                self.icon_lbl.setStyleSheet(f"""
                    QLabel {{
                        background: {tokens['banner_icon_bg']};
                        border: none;
                        border-radius: 10px;
                    }}
                """)
                self.icon_lbl.setPixmap(SvgIconHelper.pixmap("palette", tokens['banner_icon_fg'], 26))
            if hasattr(self, "title_lbl"):
                self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            if hasattr(self, "sub_lbl"):
                self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
            if hasattr(self, "sec_theme"):
                self.sec_theme.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
            if hasattr(self, "sec_fx"):
                self.sec_fx.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
            if hasattr(self, "sec_wp"):
                self.sec_wp.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
            if hasattr(self, "bd_desc"):
                self.bd_desc.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        except Exception:
            pass
        # Cards and controls via their own update_theme (fast)
        for child in self.findChildren(QWidget):
            if child is self:
                continue
            if hasattr(child, "update_theme") and callable(getattr(child, "update_theme")):
                try:
                    # Avoid recursing into self
                    if child is not self:
                        child.update_theme(self.theme)
                except Exception:
                    pass
        # Wallpaper thumbs: just refresh border (uses tokens)
        try:
            for thumb in getattr(self, "_thumb_widgets", []):
                thumb.theme = self.theme
                thumb.set_active(thumb.is_active)
        except Exception:
            pass
        self.update()

    def update_theme(self, theme=None):
        # FIX: Normalize theme and avoid full rebuild for theme switches (performance)
        normalized = None
        if theme is not None:
            try:
                from src.vitre_settings.theme_helper import get_theme_mode
                from src.vitre_shell.core.theme import Theme
                new_mode = get_theme_mode(theme)
                cur_mode = get_theme_mode(self.theme)
                if isinstance(theme, str):
                    try:
                        normalized = Theme(config)
                        if getattr(normalized, "mode", "").lower() != new_mode.lower():
                            normalized.mode = new_mode
                    except Exception:
                        normalized = theme
                else:
                    normalized = theme
                # If layout exists, do lightweight in-place update (fast, no 5s freeze)
                if self.layout() is not None and self.layout().count() > 0:
                    self.theme = normalized if normalized is not None else theme
                    self._update_theme_inplace()
                    return
            except Exception:
                pass
            self.theme = normalized if normalized is not None else theme
        self._init_ui()

    def _on_toggle_theme(self, checked: bool):
        # Guard against re-entrancy during animation
        if getattr(self, "_in_transition", False):
            return
        self._in_transition = True
        mode = "dark" if checked else "light"
        # Capture current window for smooth transition (before heavy work)
        win = self.window()
        old_pixmap = None
        center_global = None
        try:
            # Center for circular reveal = toggle switch position
            if hasattr(self, "sw_dark") and self.sw_dark:
                center_global = self.sw_dark.mapToGlobal(QPoint(self.sw_dark.width() // 2, self.sw_dark.height() // 2))
            if win:
                old_pixmap = win.grab()
        except Exception:
            old_pixmap = None
        overlay = None
        if win and old_pixmap and not old_pixmap.isNull():
            try:
                overlay = ThemeTransitionOverlay(win, old_pixmap, center_global, win.rect())
                overlay.show()
                overlay.raise_()
            except Exception:
                overlay = None

        def _do_switch():
            try:
                config.set("theme.mode", mode)
                try:
                    from src.vitre_shell.core.theme import Theme
                    new_theme = Theme(config)
                    self.theme = new_theme
                    try:
                        from PySide6.QtWidgets import QApplication
                        app = QApplication.instance()
                        if app and hasattr(new_theme, "apply"):
                            new_theme.apply(app)
                    except Exception:
                        pass
                except Exception:
                    self.theme = mode
                self.theme_changed.emit(mode)
                from src.vitre_shell.core.event_bus import bus
                bus.emit("theme_changed", mode)
                try:
                    from src.vitre_shell.services.theme_sync import sync_system_theme
                    sync_system_theme(mode)
                except Exception:
                    pass
                # Defer in-place theme update to next event loop to keep UI responsive
                def _apply_inplace():
                    try:
                        self.update_theme(self.theme)
                    except Exception:
                        pass
                    # Animate overlay away (circular reveal + fade)
                    if overlay:
                        try:
                            # Animate radius from 0 to max (reveal new theme underneath)
                            anim_radius = QPropertyAnimation(overlay, b"radius")
                            anim_radius.setDuration(420)
                            anim_radius.setStartValue(0.0)
                            anim_radius.setEndValue(overlay._max_radius if hasattr(overlay, "_max_radius") else 1200)
                            anim_radius.setEasingCurve(QEasingCurve.OutCubic)
                            # Also fade opacity
                            anim_opacity = QPropertyAnimation(overlay._opacity_effect, b"opacity")
                            anim_opacity.setDuration(380)
                            anim_opacity.setStartValue(1.0)
                            anim_opacity.setEndValue(0.0)
                            anim_opacity.setEasingCurve(QEasingCurve.InOutQuad)
                            # Chain finish
                            def _on_finished():
                                try:
                                    overlay.deleteLater()
                                except Exception:
                                    pass
                                self._in_transition = False
                            anim_opacity.finished.connect(_on_finished)
                            anim_radius.start()
                            anim_opacity.start()
                            # Keep refs to prevent GC
                            overlay._anim_radius = anim_radius
                            overlay._anim_opacity = anim_opacity
                        except Exception:
                            try:
                                overlay.deleteLater()
                            except Exception:
                                pass
                            self._in_transition = False
                    else:
                        self._in_transition = False
                QTimer.singleShot(0, _apply_inplace)
            except Exception:
                self._in_transition = False
                try:
                    if overlay:
                        overlay.deleteLater()
                except Exception:
                    pass
        # Defer heavy work to next event loop so overlay can paint first (avoids freeze perception)
        QTimer.singleShot(10, _do_switch)
        # Fallback: ensure flag cleared if something goes wrong
        QTimer.singleShot(2000, lambda: setattr(self, "_in_transition", False) if getattr(self, "_in_transition", False) else None)

    def _on_toggle_blur(self, checked: bool):
        config.set("theme.blurEnabled", checked)
        if hasattr(self, "combo_blur_intensity"):
            self.combo_blur_intensity.setEnabled(checked)
        if hasattr(self, "combo_backdrop_highlight"):
            self.combo_backdrop_highlight.setEnabled(checked)
        from src.vitre_shell.core.event_bus import bus
        bus.emit("blur_enabled_changed", checked)
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            chosen = config.get("wallpaper.blurIntensity", "high")
            r, p = 5.0, 3
            if chosen == "low":
                r, p = 3.0, 2
            elif chosen == "ultra":
                r, p = 8.0, 4
            external_windows_service.set_blur(checked, radius=r, passes=p)
        except Exception:
            pass
        try:
            self.window().update()
        except Exception:
            pass

    def _on_change_blur_intensity(self, index: int):
        intensity_keys = ["low", "high", "ultra"]
        if 0 <= index < len(intensity_keys):
            chosen = intensity_keys[index]
            config.set("wallpaper.blurIntensity", chosen)
            from src.vitre_shell.core.event_bus import bus
            bus.emit("blur_intensity_changed", chosen)
            try:
                from src.vitre_shell.services.external_windows import external_windows_service
                is_blur = bool(config.get("theme.blurEnabled", True))
                r, p = 5.0, 3
                if chosen == "low":
                    r, p = 3.0, 2
                elif chosen == "ultra":
                    r, p = 8.0, 4
                external_windows_service.set_blur(is_blur, radius=r, passes=p)
            except Exception:
                pass
            try:
                from src.vitre_shell.core.blur import SharedBlurProvider
                wp = SharedBlurProvider.get_current_wallpaper_path()
                if wp and wp.exists():
                    from PySide6.QtGui import QPixmap
                    pm = QPixmap(str(wp))
                    if not pm.isNull():
                        SharedBlurProvider.save_blurred_wallpaper(pm, intensity=chosen, wallpaper_path=str(wp.resolve()))
            except Exception:
                pass
            try:
                self.window().update()
            except Exception:
                pass

    def _on_change_backdrop_highlight(self, index: int):
        keys = ["subtle", "prominent", "none"]
        if 0 <= index < len(keys):
            chosen = keys[index]
            config.set("theme.backdropHighlight", chosen)
            from src.vitre_shell.core.event_bus import bus
            bus.emit("backdrop_highlight_changed", chosen)
            try:
                self.window().update()
            except Exception:
                pass

    def _on_toggle_shadows(self, checked: bool):
        config.set("theme.shadowsEnabled", checked)
        from src.vitre_shell.core.event_bus import bus
        bus.emit("shadows_changed", checked)

    def _on_select_wallpaper(self, path: str):
        wallpaper_service.set_wallpaper(path)
        for t in self._thumb_widgets:
            t.set_active(t.path == path)

    def _on_browse_wallpaper(self):
        from src.vitre_ui.dialogs.dialog import VitreFileDialog
        file_path, _filter = VitreFileDialog.getOpenFileName(
            self, _("Select Wallpaper"), "", f"{_('Image Files')} (*.jpg *.jpeg *.png *.webp)"
        )
        if file_path:
            wallpaper_service.set_wallpaper(file_path)
            wallpaper_service.rescan()
            self._init_ui()
