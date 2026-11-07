# -*- coding: utf-8 -*-
"""
Vitre UI - Standard Design Tokens & Unified Theme System (VitreTheme & VitrePalette)
Provides official light and dark color palettes, ArtanOS brand tokens,
theme event listeners, proxy helper (theme.<NAME>), and semantic styles for native applications.
"""

from typing import Callable, List, Optional, Union
from enum import Enum
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal, QPoint
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.constants.theme import RADIUS_SM, RADIUS_MD, RADIUS_LG, RADIUS_XL


class ThemeMode(str, Enum):
    DARK = "dark"
    LIGHT = "light"


@dataclass
class VitrePalette:
    """Semantic tokens for a specific theme mode (Dark or Light)."""
    mode: ThemeMode

    # Backgrounds & Acrylic Surfaces
    bg_base: str
    bg_surface: str
    bg_surface_solid: str
    bg_surface_hover: str
    bg_surface_active: str
    bg_card: str
    bg_input: str

    # Window & Header Bar Elements
    bg_header: str
    border_header: str
    border: str
    border_bright: str
    border_focus: str

    # Typography & Foreground
    text_primary: str
    text_secondary: str
    text_muted: str
    text_inverse: str

    # Tabs
    tab_active_bg: str
    tab_inactive_bg: str
    tab_active_border: str
    tab_active_text: str
    tab_inactive_text: str

    # Window Controls (Min / Max / Close)
    ctrl_btn_hover: str
    ctrl_btn_pressed: str
    ctrl_close_hover: str
    ctrl_close_pressed: str

    # Brand & Functional
    accent: str
    accent_hover: str
    accent_secondary: str
    danger: str
    warning: str
    success: str
    info: str

    # Extended semantic tokens (with safe backward-compatible defaults)
    border_muted: str = ""
    scrollbar_thumb: str = ""
    scrollbar_thumb_hover: str = ""
    scrollbar_thumb_pressed: str = ""
    scrollbar_track: str = "transparent"
    text_accent: str = ""
    text_danger: str = ""
    text_warning: str = ""
    text_success: str = ""
    text_info: str = ""
    radius_sm: int = RADIUS_SM
    radius_md: int = RADIUS_MD
    radius_lg: int = RADIUS_LG
    radius_xl: int = RADIUS_XL

    # Shell Semantic Tokens
    shell_panel_bg: str = ""
    shell_panel_border: str = ""
    shell_pill_bg: str = ""
    shell_pill_hover: str = ""
    shell_pill_border: str = ""
    shell_dock_bg: str = ""
    shell_dock_hover: str = ""
    shell_dock_indicator: str = ""
    shell_badge_bg: str = ""
    shell_badge_text: str = ""
    shell_flyout_bg: str = ""
    shell_text: str = ""
    shell_text_secondary: str = ""

    def __post_init__(self):
        """Populates extended tokens if not explicitly initialized."""
        if not self.border_muted:
            self.border_muted = Colors.rgba(self.border, 0.5) if self.border else "transparent"
        if not self.scrollbar_thumb:
            self.scrollbar_thumb = Colors.rgba(self.text_secondary, 0.3)
        if not self.scrollbar_thumb_hover:
            self.scrollbar_thumb_hover = Colors.rgba(self.text_primary, 0.5)
        if not self.scrollbar_thumb_pressed:
            self.scrollbar_thumb_pressed = self.accent
        if not self.text_accent:
            self.text_accent = self.accent
        if not self.text_danger:
            self.text_danger = self.danger
        if not self.text_warning:
            self.text_warning = self.warning
        if not self.text_success:
            self.text_success = self.success
        if not self.text_info:
            self.text_info = self.info

        # Auto-populate Shell Tokens
        is_dark = (self.mode == ThemeMode.DARK)
        if not self.shell_panel_bg:
            self.shell_panel_bg = Colors.SHELL_PANEL_BG_DARK if is_dark else Colors.SHELL_PANEL_BG_LIGHT
        if not self.shell_panel_border:
            self.shell_panel_border = Colors.SHELL_PANEL_BORDER_DARK if is_dark else Colors.SHELL_PANEL_BORDER_LIGHT
        if not self.shell_pill_bg:
            self.shell_pill_bg = Colors.SHELL_PILL_BG_DARK if is_dark else Colors.SHELL_PILL_BG_LIGHT
        if not self.shell_pill_hover:
            self.shell_pill_hover = Colors.SHELL_PILL_HOVER_DARK if is_dark else Colors.SHELL_PILL_HOVER_LIGHT
        if not self.shell_pill_border:
            self.shell_pill_border = Colors.SHELL_PILL_BORDER_DARK if is_dark else Colors.SHELL_PILL_BORDER_LIGHT
        if not self.shell_dock_bg:
            self.shell_dock_bg = Colors.SHELL_DOCK_BG_DARK if is_dark else Colors.SHELL_DOCK_BG_LIGHT
        if not self.shell_dock_hover:
            self.shell_dock_hover = Colors.SHELL_DOCK_APP_HOVER_DARK if is_dark else Colors.SHELL_DOCK_APP_HOVER_LIGHT
        if not self.shell_dock_indicator:
            self.shell_dock_indicator = Colors.SHELL_DOCK_INDICATOR
        if not self.shell_badge_bg:
            self.shell_badge_bg = Colors.SHELL_BADGE_BG
        if not self.shell_badge_text:
            self.shell_badge_text = Colors.SHELL_BADGE_TEXT
        if not self.shell_flyout_bg:
            self.shell_flyout_bg = Colors.SHELL_FLYOUT_BG_DARK if is_dark else Colors.SHELL_FLYOUT_BG_LIGHT
        if not self.shell_text:
            self.shell_text = Colors.SHELL_TEXT_PRIMARY_DARK if is_dark else Colors.SHELL_TEXT_PRIMARY_LIGHT
        if not self.shell_text_secondary:
            self.shell_text_secondary = Colors.SHELL_TEXT_MUTED_DARK if is_dark else Colors.SHELL_TEXT_MUTED_LIGHT


    @property
    def is_dark(self) -> bool:
        return self.mode == ThemeMode.DARK

    @property
    def is_light(self) -> bool:
        return self.mode == ThemeMode.LIGHT

    @property
    def bg_acrylic(self) -> str:
        return self.bg_surface

    def qcolor(self, token_name: str) -> QColor:
        """Returns QColor instance for a given semantic token."""
        val = getattr(self, token_name, "#ffffff")
        return Colors.to_qcolor(val)

    @staticmethod
    def parse_color(value: str) -> QColor:
        """Safely parses hex, rgb(...) or rgba(...) strings into QColor via Colors engine."""
        return Colors.to_qcolor(value)

    def translucent(self, color_hex: str, alpha: float) -> str:
        """Helper to create an rgba(...) string from color and alpha (0.0 to 1.0)."""
        return Colors.rgba(color_hex, alpha)

    def as_dict(self) -> dict:
        """Returns semantic tokens as a dictionary."""
        return {
            field: getattr(self, field)
            for field in self.__dataclass_fields__
            if not field.startswith("_")
        }

    def to_qss_variables(self) -> str:
        """Generates CSS/QSS custom property definitions."""
        lines = [f"/* Vitre UI - {self.mode.value.upper()} Theme */"]
        for k, v in self.as_dict().items():
            if isinstance(v, str):
                lines.append(f"  --vitre-{k.replace('_', '-')}: {v};")
        return "\n".join(lines)


# =============================================================================
# Predefined Palettes: Dark & Light
# =============================================================================

DARK_PALETTE = VitrePalette(
    mode=ThemeMode.DARK,
    # Backgrounds & Acrylic Surfaces
    bg_base="#0b0f19",
    bg_surface=Colors.rgba(Colors.SLATE_900, 0.65),
    bg_surface_solid=Colors.SLATE_900,
    bg_surface_hover=Colors.rgba(Colors.WHITE, 0.08),
    bg_surface_active=Colors.rgba(Colors.WHITE, 0.14),
    bg_card=Colors.rgba(Colors.SLATE_800, 0.60),
    bg_input=Colors.rgba(Colors.SLATE_900, 0.70),

    # Window & Header Bar Elements
    bg_header=Colors.rgba(Colors.SLATE_900, 0.55),
    border_header=Colors.rgba(Colors.WHITE, 0.08),
    border=Colors.rgba(Colors.WHITE, 0.08),
    border_muted=Colors.rgba(Colors.WHITE, 0.04),
    border_bright=Colors.rgba(Colors.WHITE, 0.18),
    border_focus=Colors.VITRE_CYAN,

    # Typography & Foreground
    text_primary=Colors.SLATE_50,        # #f8fafc
    text_secondary=Colors.SLATE_400,      # #94a3b8
    text_muted=Colors.SLATE_500,          # #64748b
    text_inverse=Colors.SLATE_900,        # #0f172a
    text_accent=Colors.VITRE_CYAN,
    text_danger=Colors.DANGER,
    text_warning=Colors.WARNING,
    text_success=Colors.SUCCESS,
    text_info=Colors.INFO,

    # Tabs
    tab_active_bg=Colors.rgba(Colors.WHITE, 0.12),
    tab_inactive_bg=Colors.rgba(Colors.BLACK, 0.14),
    tab_active_border=Colors.VITRE_CYAN,
    tab_active_text=Colors.SLATE_50,
    tab_inactive_text=Colors.SLATE_400,

    # Window Controls
    ctrl_btn_hover=Colors.rgba(Colors.WHITE, 0.16),
    ctrl_btn_pressed=Colors.rgba(Colors.WHITE, 0.26),
    ctrl_close_hover=Colors.rgba(Colors.DANGER, 0.88),
    ctrl_close_pressed=Colors.rgba(Colors.DANGER_DEEP, 0.95),

    # Scrollbars
    scrollbar_thumb=Colors.rgba(Colors.SLATE_400, 0.30),
    scrollbar_thumb_hover=Colors.rgba(Colors.WHITE, 0.50),
    scrollbar_thumb_pressed=Colors.VITRE_CYAN,
    scrollbar_track=Colors.TRANSPARENT,

    # Brand & Functional
    accent=Colors.VITRE_CYAN,
    accent_hover=Colors.VITRE_CYAN_HOVER,
    accent_secondary=Colors.VITRE_INDIGO,
    danger=Colors.DANGER,
    warning=Colors.WARNING,
    success=Colors.SUCCESS,
    info=Colors.INFO
)

LIGHT_PALETTE = VitrePalette(
    mode=ThemeMode.LIGHT,
    # Backgrounds & Acrylic Surfaces
    bg_base=Colors.SLATE_50,
    bg_surface=Colors.rgba(Colors.WHITE, 0.58),
    bg_surface_solid=Colors.WHITE,
    bg_surface_hover=Colors.rgba(Colors.BLACK, 0.05),
    bg_surface_active=Colors.rgba(Colors.BLACK, 0.09),
    bg_card=Colors.rgba(Colors.WHITE, 0.72),
    bg_input=Colors.rgba(Colors.WHITE, 0.88),

    # Window & Header Bar Elements
    bg_header=Colors.rgba(Colors.SLATE_50, 0.65),
    border_header=Colors.rgba(Colors.BLACK, 0.09),
    border=Colors.rgba(Colors.BLACK, 0.09),
    border_muted=Colors.rgba(Colors.BLACK, 0.04),
    border_bright=Colors.rgba(Colors.BLACK, 0.16),
    border_focus=Colors.VITRE_CYAN_DEEP,

    # Typography & Foreground
    text_primary=Colors.SLATE_900,        # #0f172a
    text_secondary=Colors.SLATE_700,      # #334155
    text_muted=Colors.SLATE_400,          # #94a3b8
    text_inverse=Colors.SLATE_50,         # #f8fafc
    text_accent=Colors.VITRE_CYAN_DEEP,
    text_danger=Colors.DANGER,
    text_warning=Colors.WARNING,
    text_success=Colors.SUCCESS,
    text_info=Colors.INFO,

    # Tabs
    tab_active_bg=Colors.rgba(Colors.WHITE, 0.92),
    tab_inactive_bg=Colors.rgba(Colors.BLACK, 0.04),
    tab_active_border=Colors.VITRE_CYAN_DEEP,
    tab_active_text=Colors.SLATE_900,
    tab_inactive_text=Colors.SLATE_500,

    # Window Controls
    ctrl_btn_hover=Colors.rgba(Colors.BLACK, 0.08),
    ctrl_btn_pressed=Colors.rgba(Colors.BLACK, 0.14),
    ctrl_close_hover=Colors.rgba(Colors.DANGER, 0.88),
    ctrl_close_pressed=Colors.rgba(Colors.DANGER_DEEP, 0.95),

    # Scrollbars
    scrollbar_thumb=Colors.rgba(Colors.SLATE_900, 0.22),
    scrollbar_thumb_hover=Colors.rgba(Colors.SLATE_900, 0.40),
    scrollbar_thumb_pressed=Colors.VITRE_CYAN_ACTIVE,
    scrollbar_track=Colors.TRANSPARENT,

    # Brand & Functional
    accent=Colors.VITRE_CYAN_DEEP,
    accent_hover=Colors.VITRE_CYAN,
    accent_secondary=Colors.VITRE_INDIGO,
    danger=Colors.DANGER,
    warning=Colors.WARNING,
    success=Colors.SUCCESS,
    info=Colors.INFO
)


class _ThemeNotifier(QObject):
    """Internal signal dispatcher for Qt-safe theme change notifications."""
    theme_changed = Signal(object)  # (VitrePalette)


class VitreTheme:
    """
    Central theme coordinator for Vitre UI.
    Dispatches live theme changes, exposes current palette tokens,
    and bridges configuration updates from ArtanOS config.
    """
    _notifier = _ThemeNotifier()
    _current_mode: ThemeMode = ThemeMode.DARK
    _callbacks: List[Callable[[VitrePalette], None]] = []
    _initialized: bool = False
    _is_switching: bool = False

    @classmethod
    def _ensure_initialized(cls):
        if cls._initialized:
            return
        cls._initialized = True
        try:
            from src.vitre_shell.core.config import config
            mode_str = config.get("theme.mode", "dark")
            cls._current_mode = ThemeMode.LIGHT if mode_str == "light" else ThemeMode.DARK
            config.subscribe(cls._on_config_changed)
        except Exception:
            cls._current_mode = ThemeMode.DARK

    @classmethod
    def _on_config_changed(cls, key: str, value):
        if key == "theme.mode":
            mode_str = str(value).lower()
            new_mode = ThemeMode.LIGHT if mode_str == "light" else ThemeMode.DARK
            if new_mode != cls._current_mode:
                cls.set_mode(new_mode, sync_config=False)

    @classmethod
    def mode(cls) -> ThemeMode:
        cls._ensure_initialized()
        return cls._current_mode

    @classmethod
    def is_dark(cls) -> bool:
        return cls.mode() == ThemeMode.DARK

    @classmethod
    def is_light(cls) -> bool:
        return cls.mode() == ThemeMode.LIGHT

    @classmethod
    def palette(cls, mode: Optional[Union[str, ThemeMode]] = None, is_dark: Optional[bool] = None) -> VitrePalette:
        cls._ensure_initialized()
        if is_dark is not None:
            return DARK_PALETTE if is_dark else LIGHT_PALETTE
        target_mode = mode or cls._current_mode
        if isinstance(target_mode, str):
            target_mode = ThemeMode.LIGHT if target_mode.lower() == "light" else ThemeMode.DARK
        return LIGHT_PALETTE if target_mode == ThemeMode.LIGHT else DARK_PALETTE

    @classmethod
    def current(cls) -> VitrePalette:
        """Returns the active VitrePalette."""
        return cls.palette()

    @classmethod
    def set_mode(
        cls,
        mode: Union[str, ThemeMode],
        trigger_pos: Optional[QPoint] = None,
        animated: bool = False,
        source_widget: Optional[object] = None,
        sync_config: bool = True
    ) -> ThemeMode:
        """Sets the active theme mode, optionally triggers hardware-accelerated transition, and notifies all listeners."""
        cls._ensure_initialized()
        if isinstance(mode, str):
            mode = ThemeMode.LIGHT if mode.lower() == "light" else ThemeMode.DARK

        if cls._is_switching:
            return cls._current_mode

        cls._is_switching = True
        try:
            target_is_light = (mode == ThemeMode.LIGHT)
            overlay = None
            if animated:
                try:
                    from src.vitre_ui.animations import start_theme_transition
                    from PySide6.QtGui import QCursor
                    pos = trigger_pos or QCursor.pos()
                    overlay = start_theme_transition(
                        trigger_pos=pos,
                        source_widget=source_widget,
                        target_is_light=target_is_light
                    )
                except Exception:
                    overlay = None

            cls._current_mode = mode
            pal = cls.palette()

            # 1. Update Qt Application Palette directly
            try:
                cls.apply_application_palette(pal)
            except Exception:
                pass

            # 2. Emit internal Qt signal
            cls._notifier.theme_changed.emit(pal)

            # 3. Notify subscribed Vitre UI callbacks
            for cb in list(cls._callbacks):
                try:
                    cb(pal)
                except Exception:
                    pass

            # 4. Notify Vitre Shell Event Bus
            try:
                from src.vitre_shell.core.event_bus import bus
                bus.emit("theme_changed", pal)
            except Exception:
                pass

            # 5. Sync to central config
            if sync_config:
                try:
                    from src.vitre_shell.core.config import config
                    if config.get("theme.mode") != cls._current_mode.value:
                        config.set("theme.mode", cls._current_mode.value)
                except Exception:
                    pass

            # 6. Sync to external system (GTK / Qt6ct / Portal / Arvit) in background
            try:
                from src.vitre_shell.services.theme_sync import sync_system_theme
                sync_system_theme(cls._current_mode.value, async_exec=True)
            except Exception:
                pass

            return cls._current_mode
        finally:
            cls._is_switching = False

    @classmethod
    def toggle_mode(
        cls,
        trigger_pos: Optional[QPoint] = None,
        animated: bool = True,
        source_widget: Optional[object] = None
    ) -> ThemeMode:
        """Toggles between Dark and Light mode with hardware-accelerated transition animation."""
        if isinstance(trigger_pos, bool):
            trigger_pos = None
        new_mode = ThemeMode.LIGHT if cls.is_dark() else ThemeMode.DARK
        return cls.set_mode(
            new_mode,
            trigger_pos=trigger_pos,
            animated=animated,
            source_widget=source_widget,
            sync_config=True
        )

    @classmethod
    def apply_application_palette(cls, pal: Optional[VitrePalette] = None, app: Optional[QApplication] = None):
        """High-performance standard Qt palette configuration without stylesheet AST parsing overhead."""
        target_app = app or QApplication.instance()
        if not target_app:
            return
        palette_tokens = pal or cls.current()
        from PySide6.QtGui import QPalette, QColor
        qt_pal = QPalette()
        base = QColor(palette_tokens.bg_base)
        surf = QColor(palette_tokens.bg_surface_solid)
        fg = QColor(palette_tokens.text_primary)
        accent = QColor(palette_tokens.accent)

        qt_pal.setColor(QPalette.Window, base)
        qt_pal.setColor(QPalette.WindowText, fg)
        qt_pal.setColor(QPalette.Base, surf)
        qt_pal.setColor(QPalette.Text, fg)
        qt_pal.setColor(QPalette.Button, base)
        qt_pal.setColor(QPalette.ButtonText, fg)
        qt_pal.setColor(QPalette.Highlight, accent)
        qt_pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        qt_pal.setColor(QPalette.PlaceholderText, QColor(palette_tokens.text_muted))
        target_app.setPalette(qt_pal)

    @classmethod
    def subscribe(cls, callback: Callable[[VitrePalette], None]):
        """Subscribes a widget or service to live palette change events."""
        cls._ensure_initialized()
        if callback not in cls._callbacks:
            cls._callbacks.append(callback)

    @classmethod
    def unsubscribe(cls, callback: Callable[[VitrePalette], None]):
        """Removes a registered theme listener."""
        if callback in cls._callbacks:
            cls._callbacks.remove(callback)


class _BooleanCallable:
    """Helper that evaluates as a boolean in expressions while remaining callable."""
    def __init__(self, func: Callable[[], bool]):
        self._func = func

    def __bool__(self) -> bool:
        return bool(self._func())

    def __call__(self) -> bool:
        return bool(self._func())

    def __eq__(self, other) -> bool:
        return bool(self._func()) == bool(other)

    def __repr__(self) -> str:
        return str(bool(self._func()))


class _ThemeProxy:
    """
    Dynamic theme proxy allowing direct 'theme.<NAME>' access to:
    1. Active semantic tokens (theme.text_primary, theme.bg_card, theme.accent, etc.)
    2. Theme state & queries (theme.is_dark, theme.is_light, theme.mode)
    3. Color processing tools from Colors (theme.rgba, theme.to_qcolor, theme.with_alpha, etc.)
    4. Theme coordination methods (theme.subscribe, theme.set_mode, theme.toggle_mode, theme.current)
    """

    def __getattr__(self, name: str):
        # 1. State queries
        if name == "is_dark":
            return _BooleanCallable(VitreTheme.is_dark)
        if name == "is_light":
            return _BooleanCallable(VitreTheme.is_light)
        if name == "mode":
            return VitreTheme.mode()

        # 2. VitreTheme class methods & attributes
        if hasattr(VitreTheme, name):
            return getattr(VitreTheme, name)

        # 3. Active VitrePalette semantic tokens
        current_pal = VitreTheme.current()
        if hasattr(current_pal, name):
            return getattr(current_pal, name)

        # 4. Master Colors class tokens and utilities
        if hasattr(Colors, name):
            return getattr(Colors, name)

        raise AttributeError(f"'theme' proxy has no attribute or token named '{name}'")

    def __getitem__(self, item: str):
        return getattr(self, item)

    def __call__(self) -> VitrePalette:
        """Calling theme() returns the active VitrePalette."""
        return VitreTheme.current()

    def __repr__(self) -> str:
        return f"<VitreThemeProxy mode={VitreTheme.mode().value}>"


# Global singleton theme proxy for direct 'theme.<NAME>' usage across all components
theme = _ThemeProxy()


__all__ = [
    "ThemeMode",
    "Colors",
    "VitrePalette",
    "VitreTheme",
    "DARK_PALETTE",
    "LIGHT_PALETTE",
    "theme",
]
