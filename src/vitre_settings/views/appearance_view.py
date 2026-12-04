"""
Vitre Settings - Appearance & Wallpaper View (Görünüm & Tema)
"""

from pathlib import Path
from PySide6.QtWidgets import (
    QPushButton, QWidget, QLabel, QFrame, QFileDialog, QGraphicsOpacityEffect
)
from PySide6.QtCore import Qt, QSize, Signal, QPropertyAnimation, QEasingCurve, QTimer, QPoint, QRect, QRectF, Property
from PySide6.QtGui import QPixmap, QCursor, QPainter, QPainterPath, QColor, QBrush, QGuiApplication
from src.vitre_ui import (
    VitreLayout, VitreRow, VitreColumn, VitreGrid, VitreSelectBox, VitreButton, VitreText, VitreTheme, ThemeMode
)
from src.vitre_settings.layouts.cards import SettingCard, SettingRow
from src.vitre_settings.layouts.switches import ToggleSwitch
from src.vitre_settings.core.theme_helper import get_theme_tokens, format_btn_text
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
        layout = VitreLayout.vertical(self, margins=(0, 0, 0, 0))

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


from src.vitre_ui.animations import ThemeTransitionOverlay, start_theme_transition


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

        layout = VitreLayout.vertical(self, spacing=12, margins=(0, 0, 0, 0))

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
        b_layout = VitreLayout.horizontal(self.banner, spacing=16, margins=(18, 18, 18, 18))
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

        info_col = VitreLayout.vertical(spacing=2)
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
            w_layout = VitreLayout.horizontal(warn, margins=(8, 6, 8, 6))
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
        int_layout = VitreLayout.horizontal(intensity_frame, spacing=10, margins=(0, 0, 0, 0))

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
        bd_layout = VitreLayout.horizontal(backdrop_frame, spacing=10, margins=(0, 0, 0, 0))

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
        sec_wp_row = VitreLayout.horizontal()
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
        wp_grid = VitreLayout.grid(spacing=10)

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
                from src.vitre_settings.core.theme_helper import get_theme_mode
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
        try:
            mode = "dark" if checked else "light"
            target_mode = ThemeMode.DARK if checked else ThemeMode.LIGHT
            center_global = None
            try:
                if hasattr(self, "sw_dark") and self.sw_dark:
                    center_global = self.sw_dark.mapToGlobal(QPoint(self.sw_dark.width() // 2, self.sw_dark.height() // 2))
            except Exception:
                center_global = None

            # 1. Oncelikle vitre_shell'e tam ekran dalga animasyonunu tetiklemesi icin IPC gonder
            sent_to_shell = False
            try:
                from src.vitre_shell.services.theme_sync import request_shell_theme_transition
                sent_to_shell = request_shell_theme_transition(mode, center_global)
            except Exception:
                sent_to_shell = False

            # 2. Ayarlar penceresi icindeki renkleri aninda guncelle
            # Eger shell calisiyorsa tam ekran dalgayi shell cizer; Ayarlar icinde kucuk kutu cizilmez.
            # Eger shell calismiyorsa (tek basina test ediliyorsa) lokal animasyonu oynat.
            from src.vitre_ui import VitreTheme
            VitreTheme.set_mode(
                target_mode,
                trigger_pos=center_global,
                animated=(not sent_to_shell),
                source_widget=self.window() if not sent_to_shell else None,
                sync_config=True
            )

            try:
                from src.vitre_shell.core.theme import Theme
                self.theme = Theme(config)
            except Exception:
                self.theme = mode

            self.theme_changed.emit(mode)
            try:
                self.update_theme(self.theme)
            except Exception:
                pass
            try:
                if hasattr(self.window(), "apply_theme"):
                    self.window().apply_theme()
            except Exception:
                pass
        finally:
            self._in_transition = False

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
                        # Match the Shell's cache geometry (aspect-cover +
                        # center-crop to the screen) so both processes publish
                        # the same image instead of fighting over the aspect
                        # ratio of the shared cache.
                        scr = QGuiApplication.primaryScreen()
                        if scr is not None:
                            geo = scr.geometry()
                            w = max(geo.width(), 320)
                            h = max(geo.height(), 240)
                            scaled = pm.scaled(
                                QSize(w, h),
                                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                Qt.TransformationMode.SmoothTransformation,
                            )
                            cx = max(0, (scaled.width() - w) // 2)
                            cy = max(0, (scaled.height() - h) // 2)
                            pm = scaled.copy(cx, cy, w, h)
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
