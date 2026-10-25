# -*- coding: utf-8 -*-
"""
Vitre UI - VitreWindowSwitcher (Alt+Tab Pencere Değiştirici)
Provides a full-screen frosted glass blur overlay with live window previews,
MRU (Most Recently Used) navigation, and an empty state when no windows are open.

Features:
- Standardized frosted-glass backdrop with unified highlight levels (subtle, medium, prominent, none) via VitreBackdrop & VitreBackdropOverlay
- Acrylic noise grain overlay and dynamic light/dark mode adaptation
- Live window previews for in-process and external top-level Wayland/X11 applications
- Smooth keyboard navigation (Alt+Tab, Ctrl+Tab, Meta+Tab, F6, Ok Tuşları, Enter, Esc)
- Modifier-release commit (releasing Alt, Ctrl, or Meta activates selected window)
- Hardware-accelerated smooth fade animations
"""

from typing import List, Optional, Any
from PySide6.QtCore import (
    Qt, Signal, Property, QPropertyAnimation, QEasingCurve, QTimer, QSize, QPoint
)
from PySide6.QtGui import (
    QPainter, QColor, QCursor, QPixmap, QImage
)
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QHBoxLayout,
    QVBoxLayout, QScrollArea, QGraphicsDropShadowEffect, QApplication
)

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.surfaces.card import VitreCard
from src.vitre_ui.surfaces.backdrop import VitreBackdrop, VitreBackdropOverlay

# Safe i18n helper
try:
    from src.vitre_shell.core.i18n import _
except Exception:
    def _(text: str) -> str:
        return text

# Safe dock thumbnail helper imports
try:
    from src.vitre_shell.components.dock import (
        THUMB_RETRY_DELAYS_MS, thumbnail_loader, _preview_pixmap, _fit_thumbnail
    )
except Exception:
    THUMB_RETRY_DELAYS_MS = (350, 700)

    def thumbnail_loader():
        class _DummyLoader:
            class _DummySignal:
                def connect(self, _fn): pass
                def disconnect(self, _fn): pass
            loaded = _DummySignal()
            def request(self, *_args, **_kwargs): pass
        return _DummyLoader()

    def _preview_pixmap(container):
        try:
            cached = getattr(container, "_cached_preview_pixmap", None)
            if cached is not None and not cached.isNull():
                return cached
            grab = getattr(container, "grab", None)
            if grab:
                return grab()
        except Exception:
            return None
        return None

    def _fit_thumbnail(pixmap, width: int, height: int):
        if pixmap is None:
            return None
        try:
            if isinstance(pixmap, QImage):
                if pixmap.isNull() or pixmap.width() <= 0 or pixmap.height() <= 0:
                    return None
                pixmap = QPixmap.fromImage(pixmap)
            if pixmap.isNull() or pixmap.width() <= 0 or pixmap.height() <= 0:
                return None
            scaled = pixmap.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            crop_w = min(width, scaled.width())
            crop_h = min(height, scaled.height())
            return scaled.copy(
                max(0, (scaled.width() - crop_w) // 2),
                max(0, (scaled.height() - crop_h) // 2),
                crop_w, crop_h,
            )
        except Exception:
            return None


class VitreAltTabCard(VitreCard):
    """
    Card representing a single open window container in the Alt+Tab switcher.
    Shows app icon, window title, optional workspace badge, live thumbnail preview,
    and a quick close button.
    """
    clicked = Signal(object)
    close_requested = Signal(object)

    def __init__(
        self,
        container: Any,
        theme=None,
        current_workspace: int = 0,
        parent: Optional[QWidget] = None,
        grab_live: bool = True,
        id: Optional[str] = None,
        **kwargs
    ):
        super().__init__(parent=parent, hoverable=False, theme=theme, radius=12.0, id=id, **kwargs)
        self.container = container
        self.current_workspace = current_workspace
        self._is_selected = False
        self._thumb_done = False
        self._retries = 0
        self._win_id = str(getattr(container, "win_id", "") or "")
        self.setObjectName("altTabCard")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFixedWidth(236)
        self.setFixedHeight(180)
        self._connected_loader = False

        if self._win_id:
            try:
                thumbnail_loader().loaded.connect(self._on_thumbnail)
                self._connected_loader = True
            except Exception:
                pass

        self._build_ui(grab_live=grab_live)
        self.set_selected(False)

    def cleanup(self):
        """Disconnects loader signals and cancels any pending retry timers."""
        self._thumb_done = True
        if getattr(self, "_connected_loader", False):
            try:
                thumbnail_loader().loaded.disconnect(self._on_thumbnail)
            except Exception:
                pass
            self._connected_loader = False

    def refresh_thumbnail(self, grab_live: bool = True):
        """Re-renders the thumbnail (used for deferred live grabs)."""
        try:
            if self._thumb_done:
                return
            if self._win_id:
                # Top-level window: ask the compositor on a worker thread
                thumbnail_loader().request(self._win_id, 216, 126)
                self._retry_thumbnail()
                return
            self._load_thumbnail(grab_live=grab_live)
            if not self._thumb_done:
                self._retry_thumbnail()
        except RuntimeError:
            pass
        except Exception:
            pass

    def _retry_thumbnail(self):
        """Second chance for a window whose first buffer is not ready yet."""
        if self._thumb_done or self._retries >= len(THUMB_RETRY_DELAYS_MS):
            return
        try:
            QTimer.singleShot(THUMB_RETRY_DELAYS_MS[self._retries], self, self.refresh_thumbnail)
            self._retries += 1
        except Exception:
            pass

    def _on_thumbnail(self, win_id, pixmap):
        try:
            if not self.isVisible() and not self.parent():
                return
        except RuntimeError:
            return
        try:
            if str(win_id) != self._win_id or self._thumb_done or pixmap is None:
                return
            if isinstance(pixmap, QImage):
                pixmap = QPixmap.fromImage(pixmap)
            if not isinstance(pixmap, QPixmap) or pixmap.isNull():
                return
            cropped = _fit_thumbnail(pixmap, 216, 126)
            if cropped is not None and not cropped.isNull():
                self.thumb_lbl.setPixmap(cropped)
                self._thumb_done = True
                try:
                    self.container._cached_preview_pixmap = pixmap
                except Exception:
                    pass
        except Exception:
            pass

    def _build_ui(self, grab_live: bool = True):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(6)

        # 1. Header: Mini App Icon + Window Title + (Optional Workspace Pill) + Close Button
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)

        icon_name = (
            getattr(self.container, "icon_name", "")
            or getattr(self.container, "app_id", "app")
        )
        self.mini_icon = QLabel(self)
        self.mini_icon.setFixedSize(16, 16)
        palette = getattr(self, "_palette", VitreTheme.current())
        accent = palette.accent if hasattr(palette, "accent") else "#38bdf8"
        try:
            self.mini_icon.setPixmap(SvgIconHelper.icon(icon_name, accent, 16).pixmap(16, 16))
        except Exception:
            pass
        header.addWidget(self.mini_icon)

        title_text = (
            getattr(self.container, "title", None)
            or (self.container.windowTitle() if hasattr(self.container, "windowTitle") else "")
            or getattr(self.container, "app_id", "Window")
        )
        self.title_lbl = QLabel(title_text, self)
        self.title_lbl.setObjectName("cardTitle")
        self.title_lbl.setStyleSheet("font-size: 11px; font-weight: 600;")
        fm = self.title_lbl.fontMetrics()
        self.title_lbl.setText(fm.elidedText(title_text, Qt.ElideRight, 110))
        header.addWidget(self.title_lbl, 1)

        win_ws = getattr(self.container, "workspace", 0)
        if win_ws != self.current_workspace:
            ws_badge = QLabel(f"W{win_ws + 1}", self)
            ws_badge.setStyleSheet(f"""
                background: rgba(56, 189, 248, 0.2);
                color: {accent};
                border: 1px solid rgba(56, 189, 248, 0.4);
                border-radius: 4px;
                font-size: 9px;
                font-weight: bold;
                padding: 1px 4px;
            """)
            ws_badge.setToolTip(_("Workspace {num}").format(num=win_ws + 1))
            header.addWidget(ws_badge)

        self.close_btn = QPushButton("✕", self)
        self.close_btn.setFixedSize(18, 18)
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setToolTip(_("Close Window"))
        self.close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #94a3b8;
                border: none;
                border-radius: 9px;
                font-size: 10px;
                font-weight: bold;
                padding: 0px;
            }
            QPushButton:hover {
                background: #ef4444;
                color: #ffffff;
            }
        """)
        self.close_btn.clicked.connect(self._on_close_clicked)
        header.addWidget(self.close_btn)

        lay.addLayout(header)

        # 2. Thumbnail Preview Frame
        self.thumb_lbl = QLabel(self)
        self.thumb_lbl.setFixedSize(216, 126)
        self.thumb_lbl.setAlignment(Qt.AlignCenter)
        self.thumb_lbl.setStyleSheet("""
            background: rgba(0, 0, 0, 0.35);
            border-radius: 8px;
            border: 1px solid rgba(255, 255, 255, 0.06);
        """)

        self._load_thumbnail(grab_live=grab_live)
        lay.addWidget(self.thumb_lbl, 0, Qt.AlignCenter)

    def _load_thumbnail(self, grab_live: bool = True):
        """Loads an embedded or top-level window's preview."""
        palette = getattr(self, "_palette", VitreTheme.current())
        accent = palette.accent if hasattr(palette, "accent") else "#38bdf8"
        try:
            if self._win_id:
                cached = getattr(self.container, "_cached_preview_pixmap", None)
                if cached is not None:
                    if isinstance(cached, QImage):
                        cached = QPixmap.fromImage(cached)
                    if isinstance(cached, QPixmap) and not cached.isNull():
                        cropped = _fit_thumbnail(cached, 216, 126)
                        if cropped is not None and not cropped.isNull():
                            self.thumb_lbl.setPixmap(cropped)
                            self._thumb_done = True
                            return
                # App icon placeholder
                icon_name = getattr(self.container, "icon_name", "app") or "app"
                fallback_icon = SvgIconHelper.icon(icon_name, accent, 44)
                self.thumb_lbl.setPixmap(fallback_icon.pixmap(44, 44))
                self._thumb_done = False
                try:
                    thumbnail_loader().request(self._win_id, 216, 126)
                    self._retry_thumbnail()
                except Exception:
                    pass
                return

            pixmap = getattr(self.container, "_cached_preview_pixmap", None)
            if (pixmap is None or (hasattr(pixmap, "isNull") and pixmap.isNull())) and grab_live:
                pixmap = _preview_pixmap(self.container)

            if isinstance(pixmap, QImage):
                pixmap = QPixmap.fromImage(pixmap)

            cropped = _fit_thumbnail(pixmap, 216, 126)
            if cropped is not None and not cropped.isNull():
                self.thumb_lbl.setPixmap(cropped)
                self._thumb_done = True
            else:
                icon_name = getattr(self.container, "icon_name", "app") or "app"
                fallback_icon = SvgIconHelper.icon(icon_name, accent, 44)
                self.thumb_lbl.setPixmap(fallback_icon.pixmap(44, 44))
                self._thumb_done = False
        except Exception:
            pass

    def apply_palette(self, palette: Optional[VitrePalette] = None):
        """Applies dynamic theme palette to card border, background, typography, and controls."""
        if palette is None:
            palette = getattr(self, "_palette", VitreTheme.current())
        self._palette = palette

        if not hasattr(self, "_is_selected") or not hasattr(self, "close_btn"):
            try:
                super().apply_palette(palette)
            except Exception:
                pass
            return

        self.set_selected(self._is_selected)

        accent = palette.accent if hasattr(palette, "accent") else "#38bdf8"
        icon_name = (
            getattr(self.container, "icon_name", "")
            or getattr(self.container, "app_id", "app")
        )
        try:
            self.mini_icon.setPixmap(SvgIconHelper.icon(icon_name, accent, 16).pixmap(16, 16))
        except Exception:
            pass

        is_light = (palette.mode.value == "light") if hasattr(palette, "mode") else False
        close_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(255, 255, 255, 0.08)"
        close_color = "#64748b" if is_light else "#94a3b8"
        self.close_btn.setStyleSheet(f"""
            QPushButton {{
                background: {close_bg};
                color: {close_color};
                border: none;
                border-radius: 9px;
                font-size: 10px;
                font-weight: bold;
                padding: 0px;
            }}
            QPushButton:hover {{
                background: #ef4444;
                color: #ffffff;
            }}
        """)

        thumb_bg = "rgba(0, 0, 0, 0.06)" if is_light else "rgba(0, 0, 0, 0.35)"
        thumb_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.06)"
        self.thumb_lbl.setStyleSheet(f"""
            background: {thumb_bg};
            border-radius: 8px;
            border: 1px solid {thumb_border};
        """)
        try:
            super().apply_palette(palette)
        except Exception:
            self.update()

    def set_selected(self, selected: bool):
        self._is_selected = selected
        palette = getattr(self, "_palette", VitreTheme.current())
        accent = palette.accent if hasattr(palette, "accent") else "#38bdf8"
        is_light = (palette.mode.value == "light") if hasattr(palette, "mode") else False

        if selected:
            self.setStyleSheet(f"""
                #altTabCard {{
                    background: rgba(56, 189, 248, 0.18);
                    border: 2px solid {accent};
                    border-radius: 12px;
                }}
                #cardTitle {{
                    color: {"#0f172a" if is_light else "#ffffff"};
                }}
            """)
        else:
            self.setStyleSheet(f"""
                #altTabCard {{
                    background: {"rgba(255, 255, 255, 0.70)" if is_light else "rgba(255, 255, 255, 0.05)"};
                    border: 1px solid {"rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.09)"};
                    border-radius: 12px;
                }}
                #cardTitle {{
                    color: {"#334155" if is_light else "#cbd5e1"};
                }}
            """)

    def _on_close_clicked(self):
        self.close_requested.emit(self.container)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.container)
            event.accept()
            return
        super().mousePressEvent(event)

    def enterEvent(self, event):
        if not self._is_selected:
            palette = getattr(self, "_palette", VitreTheme.current())
            accent = palette.accent if hasattr(palette, "accent") else "#38bdf8"
            is_light = (palette.mode.value == "light") if hasattr(palette, "mode") else False
            self.setStyleSheet(f"""
                #altTabCard {{
                    background: {"rgba(255, 255, 255, 0.90)" if is_light else "rgba(255, 255, 255, 0.10)"};
                    border: 1px solid rgba(56, 189, 248, 0.5);
                    border-radius: 12px;
                }}
                #cardTitle {{
                    color: {"#0f172a" if is_light else "#ffffff"};
                }}
            """)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self._is_selected:
            self.set_selected(False)
        super().leaveEvent(event)


class VitreAltTabEmptyState(VitreCard):
    """
    Elegantly displayed centered empty state when no applications are open:
    'Aktif bir işlem yok' / 'No active tasks'
    """
    def __init__(self, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent=parent, hoverable=False, theme=theme, radius=16.0, id=id, **kwargs)
        self.setObjectName("emptyStateCard")
        self.setFixedWidth(380)
        self.setFixedHeight(180)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 14, 20, 14)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignCenter)

        # 1. Large glowing icon
        self.icon_lbl = QLabel(self)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.icon_lbl)

        # 2. Main title: "Aktif bir işlem yok"
        self.title_lbl = QLabel(_("No active tasks"), self)
        self.title_lbl.setObjectName("emptyTitle")
        self.title_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.title_lbl)

        # 3. Subtitle / Hint
        self.sub_lbl = QLabel(_("No open windows or background applications"), self)
        self.sub_lbl.setObjectName("emptySub")
        self.sub_lbl.setAlignment(Qt.AlignCenter)
        self.sub_lbl.setWordWrap(True)
        lay.addWidget(self.sub_lbl)

        self.apply_palette(getattr(self, "_palette", VitreTheme.current()))

    def apply_palette(self, palette: Optional[VitrePalette] = None):
        """Dynamically applies active theme palette to empty state icon and typography."""
        if palette is None:
            palette = getattr(self, "_palette", VitreTheme.current())
        self._palette = palette

        if not hasattr(self, "icon_lbl") or not hasattr(self, "title_lbl"):
            try:
                super().apply_palette(palette)
            except Exception:
                pass
            return

        accent = palette.accent if hasattr(palette, "accent") else "#38bdf8"
        is_light = (palette.mode.value == "light") if hasattr(palette, "mode") else False

        try:
            self.icon_lbl.setPixmap(SvgIconHelper.icon("layers", accent, 48).pixmap(48, 48))
        except Exception:
            self.icon_lbl.setText("📁")
            self.icon_lbl.setStyleSheet(f"font-size: 36px; color: {accent};")

        self.title_lbl.setStyleSheet(f"color: {'#0f172a' if is_light else '#f8fafc'}; font-size: 15px; font-weight: bold;")
        self.sub_lbl.setStyleSheet(f"color: {'#64748b' if is_light else '#94a3b8'}; font-size: 12px;")

        # When embedded inside window switcher, blend transparently with parent container
        if self.parent() is not None:
            self.setStyleSheet("""
                #emptyStateCard {
                    background: transparent;
                    border: none;
                }
            """)
        else:
            card_bg = "rgba(255, 255, 255, 0.90)" if is_light else "rgba(15, 23, 42, 0.86)"
            card_border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.12)"
            self.setStyleSheet(f"""
                #emptyStateCard {{
                    background: {card_bg};
                    border: 1px solid {card_border};
                    border-radius: 16px;
                }}
            """)
        self.update()

    def paintEvent(self, event):
        # When embedded, let the container frame provide the backdrop to avoid nested borders
        if self.parent() is not None:
            return
        super().paintEvent(event)


class VitreWindowSwitcher(VitreBackdropOverlay):
    """
    Standardized Vitre UI Alt+Tab Window Switcher Overlay.
    Inherits from VitreBackdropOverlay to use the unified frosted glass blur,
    noise grain texture, and standard background highlight scrim system (subtle, medium, prominent).

    Presents open applications ordered by MRU (Most Recently Used).
    If no apps are open, presents an 'Aktif bir işlem yok' empty state card.
    """
    switcher_closed = Signal()
    window_activated = Signal(object)

    def __init__(
        self,
        theme=None,
        window_manager=None,
        parent: Optional[QWidget] = None,
        level: Optional[str] = None,
        id: Optional[str] = None,
        **kwargs
    ):
        super().__init__(
            theme=theme,
            level=level or VitreBackdrop.LEVEL_SUBTLE,
            parent=parent,
            id=id or "vitreWindowSwitcher",
            dismiss_on_click=False,
            **kwargs
        )
        self.window_manager = window_manager
        self.setFocusPolicy(Qt.StrongFocus)

        self._windows: List[Any] = []
        self._cards: List[VitreAltTabCard] = []
        self._selected_index: int = 0

        self._build_ui()

        # Dynamic theme synchronization
        try:
            VitreTheme.subscribe(self._on_palette_changed)
        except Exception:
            pass

        try:
            from src.vitre_shell.core.event_bus import bus
            if bus is not None:
                bus.subscribe("theme_changed", self._on_bus_theme_changed)
                bus.subscribe("theme_mode_changed", self._on_bus_theme_changed)
        except Exception:
            pass

        self.apply_palette(VitreTheme.current())
        self.hide()

    def _on_palette_changed(self, palette=None):
        self.apply_palette(palette or VitreTheme.current())

    def _on_bus_theme_changed(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        self.apply_palette(VitreTheme.current())

    def update_theme(self, new_theme=None):
        super().update_theme(new_theme)
        self.apply_palette(VitreTheme.current())

    def apply_palette(self, palette: Optional[VitrePalette] = None):
        """
        Dynamically applies active theme colors to the container,
        header, shortcut hint, scroll area, footer and all child cards.
        """
        if palette is None:
            palette = VitreTheme.current()
        self._palette = palette
        is_light = (palette.mode.value == "light") if hasattr(palette, "mode") else False
        accent = palette.accent if hasattr(palette, "accent") else "#38bdf8"

        # 1. Update overlay backdrop
        self.update()

        # 2. Update floating center container
        if hasattr(self, "_container") and self._container:
            container_bg = "rgba(255, 255, 255, 0.90)" if is_light else "rgba(15, 23, 42, 0.86)"
            container_border = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.14)"
            self._container.setStyleSheet(f"""
                #altTabContainer {{
                    background: {container_bg};
                    border: 1px solid {container_border};
                    border-radius: 20px;
                }}
            """)

        # 3. Header bar
        if hasattr(self, "header_title") and self.header_title:
            title_color = "#0f172a" if is_light else "#f1f5f9"
            self.header_title.setStyleSheet(f"color: {title_color}; font-size: 13px; font-weight: 700; letter-spacing: 0.5px;")

        if hasattr(self, "shortcut_hint") and self.shortcut_hint:
            hint_color = "#475569" if is_light else "#94a3b8"
            hint_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.07)"
            self.shortcut_hint.setStyleSheet(f"""
                color: {hint_color};
                font-size: 11px;
                background: {hint_bg};
                border-radius: 6px;
                padding: 3px 8px;
            """)

        # 4. Scroll area scrollbar
        if hasattr(self, "scroll_area") and self.scroll_area:
            sb_bg = "rgba(0, 0, 0, 0.05)" if is_light else "rgba(255, 255, 255, 0.05)"
            sb_handle = "rgba(0, 0, 0, 0.20)" if is_light else "rgba(255, 255, 255, 0.20)"
            self.scroll_area.setStyleSheet(f"""
                QScrollArea {{
                    background: transparent;
                    border: none;
                }}
                QScrollBar:horizontal {{
                    background: {sb_bg};
                    height: 6px;
                    border-radius: 3px;
                    margin: 0px;
                }}
                QScrollBar::handle:horizontal {{
                    background: {sb_handle};
                    border-radius: 3px;
                    min-width: 24px;
                }}
                QScrollBar::handle:horizontal:hover {{
                    background: {accent};
                }}
                QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                    width: 0px;
                }}
            """)

        # 5. Footer label
        if hasattr(self, "footer_lbl") and self.footer_lbl:
            footer_color = "#64748b" if is_light else "#94a3b8"
            self.footer_lbl.setStyleSheet(f"color: {footer_color}; font-size: 11px; font-weight: 500;")

        # 6. Child window cards
        if hasattr(self, "_cards"):
            for card in self._cards:
                if hasattr(card, "apply_palette"):
                    card.apply_palette(palette)

        # 7. Empty state widget if active
        if hasattr(self, "cards_layout") and self.cards_layout:
            for i in range(self.cards_layout.count()):
                item = self.cards_layout.itemAt(i)
                w = item.widget() if item else None
                if w and hasattr(w, "apply_palette"):
                    w.apply_palette(palette)

    def _build_ui(self):
        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(20, 20, 20, 20)
        main_lay.setAlignment(Qt.AlignCenter)

        # Floating center container
        self._container = QFrame(self)
        self._container.setObjectName("altTabContainer")

        # Drop shadow effect
        shadow = QGraphicsDropShadowEffect(self._container)
        shadow.setBlurRadius(42)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 10)
        self._container.setGraphicsEffect(shadow)

        self.container_layout = QVBoxLayout(self._container)
        self.container_layout.setContentsMargins(20, 16, 20, 16)
        self.container_layout.setSpacing(12)

        # Header bar: Title + Shortcut Helper Hint
        self.header_bar = QHBoxLayout()
        self.header_bar.setContentsMargins(4, 0, 4, 0)

        self.header_title = QLabel(_("Switch Windows"), self._container)
        self.header_bar.addWidget(self.header_title)
        self.header_bar.addStretch()

        self.shortcut_hint = QLabel("Alt+Tab / Ctrl+Tab • ⇄ Ok Tuşları • Bırak: Aç", self._container)
        self.header_bar.addWidget(self.shortcut_hint)

        self.container_layout.addLayout(self.header_bar)

        # Scroll Area for window preview cards
        self.scroll_area = QScrollArea(self._container)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: transparent;")
        self.cards_layout = QHBoxLayout(self.scroll_content)
        self.cards_layout.setContentsMargins(4, 4, 4, 4)
        self.cards_layout.setSpacing(12)
        self.cards_layout.setAlignment(Qt.AlignCenter)
        self.scroll_area.setWidget(self.scroll_content)

        self.container_layout.addWidget(self.scroll_area)

        # Footer bar: Selected Window Info
        self.footer_lbl = QLabel(self._container)
        self.footer_lbl.setAlignment(Qt.AlignCenter)
        self.container_layout.addWidget(self.footer_lbl)

        main_lay.addWidget(self._container, 0, Qt.AlignCenter)

    def closeEvent(self, event):
        try:
            VitreTheme.unsubscribe(self._on_palette_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def show_switcher(self, reverse: bool = False):
        """
        Activates the switcher overlay. Populates cards with open windows in MRU order.
        If no windows are open, displays the 'Aktif bir işlem yok' empty state card.
        """
        self.apply_palette(VitreTheme.current())

        desktop = self.parentWidget() or self.window()
        if desktop and hasattr(desktop, "rect"):
            self.setGeometry(desktop.rect())
        else:
            self.sync_geometry()

        # Grab windows in MRU order from window manager
        if hasattr(self.window_manager, "get_mru_windows"):
            self._windows = list(self.window_manager.get_mru_windows())
        else:
            self._windows = list(getattr(self.window_manager, "containers", []))

        # Query external system applications (running via Arvit Wayland or X11)
        try:
            from src.vitre_shell.services.external_windows import external_windows_service
            ext_wins = external_windows_service.get_windows()
            if ext_wins:
                self._windows.extend(ext_wins)
        except Exception:
            pass

        # Clear existing cards and content
        self._clear_cards()

        current_ws = getattr(self.window_manager, "active_workspace", 0)

        if self._windows:
            self.header_title.setText(_("Switch Windows"))
            self.header_title.show()
            self.shortcut_hint.show()
            self.scroll_area.show()
            self.footer_lbl.show()

            for win in self._windows:
                card = VitreAltTabCard(win, self.theme, current_ws, self.scroll_content, grab_live=False)
                card.clicked.connect(self._on_card_clicked)
                card.close_requested.connect(self._on_card_close_requested)
                self._cards.append(card)
                self.cards_layout.addWidget(card)

            # Standard OS behavior: focus shifts to the 2nd MRU window (index 1).
            # If reverse, focus shifts to the last MRU window.
            if len(self._windows) > 1:
                if reverse:
                    self._selected_index = len(self._windows) - 1
                else:
                    self._selected_index = 1
            else:
                self._selected_index = 0

            self._update_selection()
            self._update_container_geometry()

            # Refresh selected card thumbnail immediately, stagger remaining cards
            try:
                if 0 <= self._selected_index < len(self._cards):
                    self._cards[self._selected_index].refresh_thumbnail(grab_live=True)
                rest = [c for i, c in enumerate(self._cards) if i != self._selected_index]
                if rest:
                    def _fill_rest(cards=rest, idx=0):
                        try:
                            if not self.isVisible():
                                return
                            if idx < len(cards):
                                cards[idx].refresh_thumbnail(grab_live=True)
                        except Exception:
                            pass
                        if idx + 1 < len(cards) and self.isVisible():
                            QTimer.singleShot(16, self, lambda: _fill_rest(cards, idx + 1))
                    QTimer.singleShot(32, self, lambda: _fill_rest())
            except Exception:
                pass
        else:
            # 0 windows: Empty state
            self.header_title.setText(_("No active tasks"))
            self.header_title.hide()
            self.shortcut_hint.hide()
            self.footer_lbl.hide()

            empty_widget = VitreAltTabEmptyState(self.theme, self.scroll_content)
            self.cards_layout.addWidget(empty_widget)
            self.scroll_area.show()

            self._selected_index = -1
            self._container.setFixedSize(440, 240)

        self.raise_()
        self.fade_in(150)
        self.setFocus()
        self.activateWindow()

        # Lift shell above applications in Arvit compositor if supported
        try:
            from src.vitre_shell.services.external_windows import OVERLAY_MENU
            if self.parentWidget() and hasattr(self.parentWidget(), "push_shell_overlay"):
                self.parentWidget().push_shell_overlay("alt-tab", OVERLAY_MENU)
        except Exception:
            pass

    def hideEvent(self, event):
        try:
            if self.parentWidget() and hasattr(self.parentWidget(), "release_shell_overlay"):
                self.parentWidget().release_shell_overlay("alt-tab")
        except Exception:
            pass
        super().hideEvent(event)

    def _clear_cards(self):
        for c in self._cards:
            try:
                c.cleanup()
            except Exception:
                pass
            c.hide()
            c.setParent(None)
            c.deleteLater()
        self._cards.clear()

        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w:
                if hasattr(w, "cleanup"):
                    try:
                        w.cleanup()
                    except Exception:
                        pass
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _update_container_geometry(self):
        num_cards = len(self._cards)
        card_w = 236
        spacing = 12
        padding = 48
        needed_w = padding + num_cards * card_w + max(0, num_cards - 1) * spacing

        desktop_w = self.width() if self.width() > 0 else 1280
        max_allowed_w = int(desktop_w * 0.88)
        container_w = max(420, min(needed_w, max_allowed_w))
        container_h = 280

        self._container.setFixedSize(container_w, container_h)

    def _update_selection(self):
        if not self._windows or self._selected_index < 0:
            return

        self._selected_index = max(0, min(self._selected_index, len(self._windows) - 1))

        for idx, card in enumerate(self._cards):
            card.set_selected(idx == self._selected_index)

        # Update footer text
        current_win = self._windows[self._selected_index]
        win_title = getattr(current_win, "title", "") or (current_win.windowTitle() if hasattr(current_win, "windowTitle") else "") or getattr(current_win, "app_id", "")
        ws_num = getattr(current_win, "workspace", 0) + 1
        self.footer_lbl.setText(f"{win_title}  •  {_('Workspace {num}').format(num=ws_num)}")

        # Ensure selected card is scrolled into view
        if 0 <= self._selected_index < len(self._cards):
            selected_card = self._cards[self._selected_index]
            self.scroll_area.ensureWidgetVisible(selected_card, 20, 0)

    def cycle_next(self):
        """Advances selection to the next window."""
        if not self._windows:
            return
        self._selected_index = (self._selected_index + 1) % len(self._windows)
        self._update_selection()

    def cycle_prev(self):
        """Moves selection to the previous window."""
        if not self._windows:
            return
        self._selected_index = (self._selected_index - 1) % len(self._windows)
        self._update_selection()

    def commit_selection(self):
        """Activates the selected window and closes the switcher."""
        target = None
        if self._windows and 0 <= self._selected_index < len(self._windows):
            target = self._windows[self._selected_index]
            target_ws = getattr(target, "workspace", 0)

            # Switch workspace if window resides in another workspace
            try:
                from src.vitre_shell.services.workspace_service import workspace_service
                current_ws = workspace_service.active()
            except Exception:
                current_ws = None

            if current_ws is None and hasattr(self.window_manager, "active_workspace"):
                current_ws = self.window_manager.active_workspace

            if current_ws is not None and target_ws != current_ws:
                if hasattr(self.window_manager, "set_workspace"):
                    self.window_manager.set_workspace(target_ws)
                else:
                    try:
                        from src.vitre_shell.services.workspace_service import workspace_service
                        workspace_service.set_active(target_ws)
                    except Exception:
                        pass

            # Restore and activate window
            try:
                from src.vitre_shell.services.external_windows import ExternalWindowItem
                is_ext = isinstance(target, ExternalWindowItem)
            except Exception:
                is_ext = False

            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                is_container = isinstance(target, VitreWindowContainer)
            except Exception:
                is_container = False

            if is_ext:
                if getattr(target, "minimized", False) and hasattr(target, "restore"):
                    target.restore()
                target.activate()
            elif is_container and hasattr(self.window_manager, "activate_window"):
                self.window_manager.activate_window(target)
            elif hasattr(target, "activate"):
                target.activate()
            elif hasattr(self.window_manager, "activate_window"):
                self.window_manager.activate_window(target)

            self.window_activated.emit(target)

        self.fade_out(120, callback=lambda: self._refocus_target(target))

    def _refocus_target(self, target):
        """Ensures keyboard focus lands inside the committed window."""
        try:
            if target is None:
                return
            try:
                from src.vitre_shell.services.external_windows import ExternalWindowItem
                if isinstance(target, ExternalWindowItem):
                    target.activate()
                    return
            except Exception:
                pass

            if hasattr(target, "isVisible") and (not target.isVisible() or target.isHidden()):
                return
            if hasattr(target, "_focus_content"):
                target._focus_content()
            elif hasattr(self.window_manager, "activate_window"):
                self.window_manager.activate_window(target)
        except Exception:
            pass

    def cancel(self):
        """Dismisses the switcher without changing active window focus."""
        self.fade_out(120, callback=lambda: self.switcher_closed.emit())

    def _on_card_clicked(self, container):
        """Immediately activates clicked window and closes switcher."""
        if container in self._windows:
            self._selected_index = self._windows.index(container)
            self.commit_selection()

    def _on_card_close_requested(self, container):
        """Closes the specified window and refreshes the card list."""
        if hasattr(container, "close_window"):
            container.close_window()
        elif hasattr(container, "close"):
            container.close()

        if hasattr(self.window_manager, "_on_window_closed") and container in getattr(self.window_manager, "containers", []):
            self.window_manager._on_window_closed(container)

        if container in self._windows:
            idx = self._windows.index(container)
            self._windows.remove(container)
            if idx < len(self._cards):
                card = self._cards.pop(idx)
                try:
                    card.cleanup()
                except Exception:
                    pass
                card.hide()
                card.setParent(None)
                card.deleteLater()

        if not self._windows:
            self.header_title.setText(_("No active tasks"))
            self.header_title.hide()
            self.shortcut_hint.hide()
            self.footer_lbl.hide()
            self._clear_cards()
            empty_widget = VitreAltTabEmptyState(self.theme, self.scroll_content)
            self.cards_layout.addWidget(empty_widget)
            self._selected_index = -1
            self._container.setFixedSize(440, 240)
        else:
            self._selected_index = min(self._selected_index, len(self._windows) - 1)
            self._update_selection()
            self._update_container_geometry()

    def mousePressEvent(self, event):
        """Clicking on empty blurred area cancels the switcher."""
        if not self._container.geometry().contains(event.pos()):
            self.cancel()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()

        if key in (Qt.Key_Tab, Qt.Key_Backtab):
            if modifiers & Qt.ShiftModifier or key == Qt.Key_Backtab:
                self.cycle_prev()
            else:
                self.cycle_next()
            event.accept()
            return

        if key in (Qt.Key_Left, Qt.Key_Up):
            self.cycle_prev()
            event.accept()
            return

        if key in (Qt.Key_Right, Qt.Key_Down):
            self.cycle_next()
            event.accept()
            return

        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.commit_selection()
            event.accept()
            return

        if key == Qt.Key_Escape:
            self.cancel()
            event.accept()
            return

        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        """Commits selection only when the Alt, Ctrl, or Meta modifier key is released."""
        key = event.key()
        released_mod = key in (
            Qt.Key.Key_Alt, Qt.Key.Key_AltGr,
            Qt.Key.Key_Control, Qt.Key.Key_Meta
        )
        if released_mod:
            self.commit_selection()
            event.accept()
            return
        super().keyReleaseEvent(event)


# Backward compatibility aliases
AltTabSwitcherOverlay = VitreWindowSwitcher
AltTabCardWidget = VitreAltTabCard
AltTabEmptyStateWidget = VitreAltTabEmptyState
VitreAltTabSwitcher = VitreWindowSwitcher

__all__ = [
    "VitreWindowSwitcher",
    "VitreAltTabSwitcher",
    "VitreAltTabCard",
    "VitreAltTabEmptyState",
    "AltTabSwitcherOverlay",
    "AltTabCardWidget",
    "AltTabEmptyStateWidget",
]
