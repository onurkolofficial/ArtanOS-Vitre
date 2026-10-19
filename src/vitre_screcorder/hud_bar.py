"""
Fixed Floating Top-Center HUD Bar for Vitre Screen Recorder (vitre-screcorder).
Positioned at top center of the screen (frameless, fixed, non-resizable).
Uses the same frosted-glass rendering as Vitre top panel (paint_frosted_glass).

Structure (3 Button Groups separated by vertical lines):
1. Action Group:
   - Screenshot Mode: [[Bölge Seçimi] [Tüm Ekran]]
   - Video Mode: [[Kayıt Başlat] [Duraklat] [Durdur & Kaydet]] (plus pulsing timer when active)
2. Mode Switcher Group:
   - Screenshot Mode: [[Ekran Görüntüsü (Aktif)] [Video Kaydı]]
   - Video Mode: [[Ekran Görüntüsü] [Video Kaydı (Aktif)]]
3. Utility Group:
   - [[Ayarlar] [Kapat]]
"""

import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QRect, QPoint, QTimer, Signal, QRectF, QSize, QEvent, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QPainterPath, QLinearGradient, QFont, QIcon, QPixmap
)
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton, QFrame, QApplication,
    QCheckBox, QComboBox, QSpinBox, QSizePolicy
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_screcorder.capturer import screenshot_engine, get_screenshot_dir
from src.vitre_screcorder.recorder import recording_engine, get_video_records_dir
from src.vitre_screcorder.overlay import DimmingScrimOverlay, AreaSelectionOverlay


def _load_theme():
    """Try to load Vitre Theme for panel-matching colors/radius. Returns Theme or None."""
    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.theme import Theme
        return Theme(config)
    except Exception:
        return None


def _get_panel_offset() -> int:
    """Returns top panel height + gap so HUD sits just beneath the panel."""
    try:
        from src.vitre_shell.core.config import config
        h = int(config.get("panel.height", 44))
        return h
    except Exception:
        return 44


def _find_desktop():
    """Find Vitre Desktop instance if running inside vitre-shell."""
    try:
        for w in QApplication.topLevelWidgets():
            try:
                if w.__class__.__name__ == "Desktop":
                    return w
                if hasattr(w, "window_manager") and hasattr(w, "top_panel"):
                    return w
            except Exception:
                continue
    except Exception:
        pass
    return None


class VerticalDivider(QFrame):
    """Sleek vertical separator line (|) between HUD button groups — matches panel border opacity."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.VLine)
        self.setFrameShadow(QFrame.Plain)
        self.setFixedWidth(1)
        self.setFixedHeight(26)
        self._apply_style()

    def _apply_style(self):
        is_light = _is_light_mode()
        bg = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.14)"
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {bg};
                border: none;
            }}
        """)

    def update_theme(self):
        self._apply_style()


def _is_light_mode() -> bool:
    """Detects current theme mode (light vs dark) for button styling."""
    try:
        from src.vitre_shell.core.config import config as _cfg
        return str(_cfg.get("theme.mode", "dark")).lower() == "light"
    except Exception:
        return False


class HudButton(QPushButton):
    """Modern translucent button styled to match Vitre top panel's pill controls.
    Fixed #1: button width is content-based (sizeHint) — no truncation / no overlap.
    """
    def __init__(
        self,
        text: str,
        icon_name: str,
        parent=None,
        is_primary: bool = False,
        is_danger: bool = False,
        is_active: bool = False
    ):
        # Escape single '&' to '&&' so Qt doesn't interpret it as mnemonic (which shows as '_' )
        if "&" in text:
            text = text.replace("&", "&&")
        super().__init__(text, parent)
        self.icon_name = icon_name
        self.is_primary = is_primary
        self.is_danger = is_danger
        self.is_active = is_active
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(32)
        # FIX #1: Use Fixed (content width) so layout never compresses below sizeHint -> no truncation/overlap.
        # Content width is derived from text + icon + stylesheet padding (4px 14px).
        # Fixed prevents QHBoxLayout from shrinking the button when HUD is slightly narrow.
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._apply_style()

    def sizeHint(self):  # type: ignore[override]
        # Ensure stylesheet padding is accounted for; add safety margin for long Turkish strings.
        hint = super().sizeHint()
        # +6px safety for rounding + icon spacing
        return QSize(hint.width() + 6, hint.height())

    def minimumSizeHint(self):  # type: ignore[override]
        # Minimum equals sizeHint — never allow compression
        return self.sizeHint()

    def setText(self, text: str):
        # Ensure '&' is escaped when text is updated dynamically (e.g., pause toggle)
        if "&" in text:
            text = text.replace("&", "&&")
        super().setText(text)
        # Re-apply style to update icon color if needed and refresh sizeHint
        self._apply_style()
        try:
            self.updateGeometry()
            # Notify parent HUD to recompute width (duck-typed, avoid forward-ref)
            p = self.parentWidget()
            while p is not None and not hasattr(p, "_recompute_width"):
                p = p.parentWidget()
            if p is not None and hasattr(p, "_recompute_width"):
                p._recompute_width()
        except Exception:
            pass

    def set_active_state(self, active: bool):
        self.is_active = active
        self._apply_style()

    def _apply_style(self):
        # Theme-aware palette: different translucent defaults for light vs dark glass
        is_light = _is_light_mode()
        if self.is_active:
            bg = "rgba(56, 189, 248, 0.18)"
            hover_bg = "rgba(56, 189, 248, 0.28)"
            border = "rgba(56, 189, 248, 0.55)"
            color = "#0c4a6e" if is_light else "#e0f2fe"
            fw = "600"
        elif self.is_danger:
            bg = "rgba(239, 68, 68, 0.12)" if is_light else "rgba(239, 68, 68, 0.14)"
            hover_bg = "rgba(239, 68, 68, 0.22)" if is_light else "rgba(239, 68, 68, 0.26)"
            border = "rgba(239, 68, 68, 0.38)" if is_light else "rgba(239, 68, 68, 0.45)"
            color = "#991b1b" if is_light else "#fecaca"
            fw = "600"
        elif self.is_primary:
            bg = "rgba(56, 189, 248, 0.14)"
            hover_bg = "rgba(56, 189, 248, 0.24)"
            border = "rgba(56, 189, 248, 0.45)"
            color = "#0c4a6e" if is_light else "#7dd3fc"
            fw = "600"
        else:
            if is_light:
                bg = "rgba(0, 0, 0, 0.06)"
                hover_bg = "rgba(0, 0, 0, 0.10)"
                border = "rgba(0, 0, 0, 0.12)"
                color = "#1e293b"
                fw = "500"
            else:
                bg = "rgba(255, 255, 255, 0.06)"
                hover_bg = "rgba(255, 255, 255, 0.12)"
                border = "rgba(255, 255, 255, 0.14)"
                color = "#e2e8f0"
                fw = "500"

        hover_border = "rgba(0, 0, 0, 0.18)" if is_light else "rgba(255, 255, 255, 0.22)"
        pressed_bg = "rgba(0, 0, 0, 0.12)" if is_light else "rgba(255, 255, 255, 0.16)"
        disabled_bg = "rgba(0, 0, 0, 0.03)" if is_light else "rgba(255, 255, 255, 0.03)"
        disabled_color = "rgba(0, 0, 0, 0.32)" if is_light else "rgba(255, 255, 255, 0.32)"
        disabled_border = "rgba(0, 0, 0, 0.08)" if is_light else "rgba(255, 255, 255, 0.08)"
        hover_color = "#0f172a" if is_light else "#ffffff"

        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {color};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 4px 14px;
                font-family: 'Inter', -apple-system, sans-serif;
                font-size: 12.5px;
                font-weight: {fw};
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
                border-color: {hover_border};
                color: {hover_color};
            }}
            QPushButton:pressed {{
                background-color: {pressed_bg};
            }}
            QPushButton:disabled {{
                background-color: {disabled_bg};
                color: {disabled_color};
                border-color: {disabled_border};
            }}
        """)
        if self.icon_name:
            if self.is_active or self.is_primary:
                col = "#0284c7" if is_light else "#7dd3fc"
            elif self.is_danger:
                col = "#dc2626" if is_light else "#fca5a5"
            else:
                col = "#334155" if is_light else "#cbd5e1"
            self.setIcon(QIcon(SvgIconHelper.pixmap(self.icon_name, col, 15)))


class ScRecorderSettingsPopover(QWidget):
    """Floating compact frosted glass settings popover attached beneath HUD bar — panel-style."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = _load_theme()
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool |
            Qt.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(320)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        # Title
        self.lbl_title = QLabel(_("Recording Settings"), self)
        lay.addWidget(self.lbl_title)

        # Audio Toggle Checkbox
        self.chk_audio = QCheckBox(_("Add Microphone / Audio Recording"), self)
        self.chk_audio.setChecked(False)
        self.chk_audio.setCursor(Qt.PointingHandCursor)
        lay.addWidget(self.chk_audio)

        # Capture Area selector
        area_row = QHBoxLayout()
        self.lbl_area = QLabel(_("Capture Area:"), self)
        area_row.addWidget(self.lbl_area)

        self.cmb_area = QComboBox(self)
        self.cmb_area.addItem(_("Full Screen"), "full")
        self.cmb_area.addItem(_("Selected Area (Crop)"), "area")
        area_row.addWidget(self.cmb_area)
        lay.addLayout(area_row)

        # FPS selector
        fps_row = QHBoxLayout()
        self.lbl_fps = QLabel(_("Video Speed (FPS):"), self)
        fps_row.addWidget(self.lbl_fps)

        self.cmb_fps = QComboBox(self)
        self.cmb_fps.addItems(["30 FPS", "60 FPS"])
        fps_row.addWidget(self.cmb_fps)
        lay.addLayout(fps_row)

        # Delay selector
        delay_row = QHBoxLayout()
        self.lbl_delay = QLabel(_("Delay:"), self)
        delay_row.addWidget(self.lbl_delay)

        self.cmb_delay = QComboBox(self)
        self.cmb_delay.addItem(_("None (Instant)"), 0)
        self.cmb_delay.addItem(_("3 seconds"), 3)
        self.cmb_delay.addItem(_("5 seconds"), 5)
        delay_row.addWidget(self.cmb_delay)
        lay.addLayout(delay_row)
        # Apply initial theme (light/dark)
        self._apply_theme()

        # Folder quick-open buttons
        btns_row = QHBoxLayout()
        btns_row.setSpacing(8)

        self.btn_open_pics = QPushButton(_("Photos"), self)
        self.btn_open_pics.setCursor(Qt.PointingHandCursor)
        self.btn_open_pics.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #e2e8f0;
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 11.5px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.20);
                border-color: #38bdf8;
                color: #ffffff;
            }
        """)
        self.btn_open_pics.clicked.connect(self._open_pictures)
        btns_row.addWidget(self.btn_open_pics)

        self.btn_open_vids = QPushButton(_("Videos"), self)
        self.btn_open_vids.setCursor(Qt.PointingHandCursor)
        self.btn_open_vids.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #e2e8f0;
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 11.5px;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.20);
                border-color: #38bdf8;
                color: #ffffff;
            }
        """)
        self.btn_open_vids.clicked.connect(self._open_videos)
        btns_row.addWidget(self.btn_open_vids)
        lay.addLayout(btns_row)

        # Subscribe to language and theme changes for live updates
        try:
            from src.vitre_locales import subscribe as _vl_subscribe
            _vl_subscribe(self.retranslate_ui)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.subscribe(self._on_config_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus as _bus
            _bus.subscribe("theme_changed", self._on_theme_changed)
        except Exception:
            pass

    def is_area_mode(self) -> bool:
        try:
            return self.cmb_area.currentData() == "area"
        except Exception:
            return False

    def get_delay(self) -> int:
        try:
            return int(self.cmb_delay.currentData() or 0)
        except Exception:
            return 0

    def _on_config_changed(self, key_path: str, value):
        if key_path.startswith("theme."):
            try:
                self._theme = _load_theme()
            except Exception:
                pass
            self._apply_theme()

    def _on_theme_changed(self, *args, **kwargs):
        try:
            self._theme = _load_theme()
        except Exception:
            pass
        self._apply_theme()

    def retranslate_ui(self, *args, **kwargs):
        try:
            if hasattr(self, 'lbl_title'):
                self.lbl_title.setText(_("Recording Settings"))
            if hasattr(self, 'chk_audio'):
                self.chk_audio.setText(_("Add Microphone / Audio Recording"))
            if hasattr(self, 'lbl_fps'):
                self.lbl_fps.setText(_("Video Speed (FPS):"))
            if hasattr(self, 'lbl_area'):
                self.lbl_area.setText(_("Capture Area:"))
            if hasattr(self, 'cmb_area'):
                cur_area = self.cmb_area.currentIndex()
                self.cmb_area.setItemText(0, _("Full Screen"))
                self.cmb_area.setItemText(1, _("Selected Area (Crop)"))
                self.cmb_area.setCurrentIndex(cur_area)
            if hasattr(self, 'lbl_delay'):
                self.lbl_delay.setText(_("Delay:"))
            if hasattr(self, 'cmb_delay'):
                cur_delay = self.cmb_delay.currentIndex()
                self.cmb_delay.setItemText(0, _("None (Instant)"))
                self.cmb_delay.setItemText(1, _("3 seconds"))
                self.cmb_delay.setItemText(2, _("5 seconds"))
                self.cmb_delay.setCurrentIndex(cur_delay)
            if hasattr(self, 'btn_open_pics'):
                self.btn_open_pics.setText(_("Photos"))
            if hasattr(self, 'btn_open_vids'):
                self.btn_open_vids.setText(_("Videos"))
            self._apply_theme()
        except Exception:
            pass

    def _open_pictures(self):
        d = get_screenshot_dir()
        d.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["vitre-files", str(d)])
        except Exception:
            try:
                subprocess.Popen(["xdg-open", str(d)])
            except Exception:
                pass

    def _open_videos(self):
        d = get_video_records_dir()
        d.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["vitre-files", str(d)])
        except Exception:
            try:
                subprocess.Popen(["xdg-open", str(d)])
            except Exception:
                pass

    def _apply_theme(self):
        is_light = _is_light_mode()
        # Title
        try:
            if hasattr(self, 'lbl_title'):
                self.lbl_title.setStyleSheet(f"color: {'#0f172a' if is_light else '#ffffff'}; font-size: 13px; font-weight: 700;")
        except Exception:
            pass
        # Labels
        try:
            lbl_col = '#475569' if is_light else '#94a3b8'
            for attr in ('lbl_fps', 'lbl_area', 'lbl_delay'):
                if hasattr(self, attr):
                    getattr(self, attr).setStyleSheet(f"color: {lbl_col}; font-size: 12px; font-weight: 500;")
        except Exception:
            pass
        # Checkbox
        try:
            if is_light:
                self.chk_audio.setStyleSheet("""
                    QCheckBox {
                        color: #1e293b;
                        font-size: 12px;
                        spacing: 8px;
                    }
                    QCheckBox::indicator {
                        width: 16px;
                        height: 16px;
                        border-radius: 4px;
                        border: 1px solid rgba(0, 0, 0, 0.18);
                        background: rgba(0, 0, 0, 0.04);
                    }
                    QCheckBox::indicator:checked {
                        background: #0284c7;
                        border-color: #38bdf8;
                    }
                """)
            else:
                self.chk_audio.setStyleSheet("""
                    QCheckBox {
                        color: #e2e8f0;
                        font-size: 12px;
                        spacing: 8px;
                    }
                    QCheckBox::indicator {
                        width: 16px;
                        height: 16px;
                        border-radius: 4px;
                        border: 1px solid rgba(255, 255, 255, 0.25);
                        background: rgba(255, 255, 255, 0.06);
                    }
                    QCheckBox::indicator:checked {
                        background: #0284c7;
                        border-color: #38bdf8;
                    }
                """)
        except Exception:
            pass
        # Comboboxes
        try:
            cmb_style = """
                QComboBox {
                    background: rgba(0, 0, 0, 0.04);
                    color: #0f172a;
                    border: 1px solid rgba(0, 0, 0, 0.12);
                    border-radius: 6px;
                    padding: 3px 8px;
                    font-size: 11.5px;
                }
            """ if is_light else """
                QComboBox {
                    background: rgba(255, 255, 255, 0.08);
                    color: #ffffff;
                    border: 1px solid rgba(255, 255, 255, 0.18);
                    border-radius: 6px;
                    padding: 3px 8px;
                    font-size: 11.5px;
                }
            """
            for attr in ('cmb_fps', 'cmb_area', 'cmb_delay'):
                if hasattr(self, attr):
                    getattr(self, attr).setStyleSheet(cmb_style)
        except Exception:
            pass
        # Folder buttons
        try:
            for btn in [getattr(self, 'btn_open_pics', None), getattr(self, 'btn_open_vids', None)]:
                if btn is not None:
                    if is_light:
                        btn.setStyleSheet("""
                            QPushButton {
                                background: rgba(0, 0, 0, 0.04);
                                color: #334155;
                                border: 1px solid rgba(0, 0, 0, 0.10);
                                border-radius: 6px;
                                padding: 4px 8px;
                                font-size: 11.5px;
                            }
                            QPushButton:hover {
                                background: rgba(56, 189, 248, 0.12);
                                border-color: #38bdf8;
                                color: #0f172a;
                            }
                        """)
                    else:
                        btn.setStyleSheet("""
                            QPushButton {
                                background: rgba(255, 255, 255, 0.08);
                                color: #e2e8f0;
                                border: 1px solid rgba(255, 255, 255, 0.16);
                                border-radius: 6px;
                                padding: 4px 8px;
                                font-size: 11.5px;
                            }
                            QPushButton:hover {
                                background: rgba(56, 189, 248, 0.20);
                                border-color: #38bdf8;
                                color: #ffffff;
                            }
                        """)
        except Exception:
            pass
        self.update()

    def paintEvent(self, event):
        # Use panel-style frosted glass if available, fallback to dark translucent
        try:
            from src.vitre_shell.components.common import paint_frosted_glass
            painter = QPainter(self)
            radius = float(getattr(self._theme, "radius_lg", 12)) if self._theme else 12.0
            # need theme attribute on widget for paint_frosted_glass to pick tint
            if self._theme:
                self.theme = self._theme
            paint_frosted_glass(self, painter, radius=radius)
            painter.end()
            return
        except Exception:
            pass
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect()
        radius = 12.0
        path = QPainterPath()
        path.addRoundedRect(QRectF(rect.adjusted(1, 1, -1, -1)), radius, radius)
        # Fallback dark glass
        painter.fillPath(path, QBrush(QColor(18, 18, 18, 210)))
        border_pen = QPen(QColor(255, 255, 255, 36), 1.0)
        painter.setPen(border_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), radius, radius)
        painter.end()


class ScsaverHudBar(QWidget):
    """
    Fixed top-center HUD bar for screen recording & screenshot capturing.
    Frameless, non-draggable, anchored just below the top panel — same frosted-glass
    look as Vitre top panel (Panel / VitrePanel).
    """
    MODE_RECORD = "record"
    MODE_SCREENSHOT = "screenshot"

    def __init__(self, mode: str = "screenshot", parent=None):
        if parent is None:
            desktop = _find_desktop()
            if desktop is not None and desktop.isVisible():
                parent = desktop
        super().__init__(parent)
        self.mode = mode
        self.scrim: Optional[DimmingScrimOverlay] = None
        self.area_overlay: Optional[AreaSelectionOverlay] = None
        self.settings_popover: Optional[ScRecorderSettingsPopover] = None
        self._theme = _load_theme()
        # Expose theme for paint_frosted_glass
        if self._theme:
            self.theme = self._theme
        self._reposition_pending = False

        # Fixed, frameless, non-draggable window properties
        # If parent is Desktop (embedded mode), become child widget (no separate Wayland surface)
        is_embedded = (self.parent() is not None)
        if is_embedded:
            self.setWindowFlags(Qt.Widget | Qt.FramelessWindowHint)
        else:
            self.setWindowFlags(
                Qt.FramelessWindowHint |
                Qt.WindowStaysOnTopHint |
                Qt.Tool |
                Qt.BypassWindowManagerHint
            )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedHeight(50)
        # FIX #1: No hardcoded 880 — width is content-driven (sizeHint). Allow Minimum so buttons never truncate.
        self.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)

        # Pulse timer for red recording dot
        self._pulse_alpha = 255
        self._pulse_direction = -15
        self.pulse_timer = QTimer(self)
        self.pulse_timer.setInterval(80)
        self.pulse_timer.timeout.connect(self._on_pulse)

        # Connect recording engine signals
        recording_engine.tick.connect(self._on_record_tick)
        recording_engine.recording_stopped.connect(self._on_recording_stopped)

        self._build_ui()
        self._position_top_center()
        # FIX #2: Subscribe to theme changes (config + bus) for live dark/light switch
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.subscribe(self._on_config_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus as _bus
            _bus.subscribe("theme_changed", self._on_theme_changed)
        except Exception:
            pass
        # Language change: rebuild UI so button texts update immediately
        try:
            from src.vitre_shell.core.event_bus import bus as _bus_lang
            _bus_lang.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_locales.core import get_default_manager as _get_lm
            _get_lm().subscribe(self._on_language_changed)
        except Exception:
            pass

    def _build_ui(self, animate: bool = False):
        # Clear existing layout if switching modes
        if self.layout():
            QWidget().setLayout(self.layout())

        self.root_layout = QHBoxLayout(self)
        # Panel-matched margins — expanded for readability (user request #1)
        self.root_layout.setContentsMargins(14, 8, 14, 8)
        self.root_layout.setSpacing(10)
        self.root_layout.setAlignment(Qt.AlignCenter)

        # ===================================================================
        # GRUP 1: Eylem Butonları
        # ===================================================================
        self.group1_layout = QHBoxLayout()
        self.group1_layout.setSpacing(8)

        if self.mode == self.MODE_SCREENSHOT:
            # [[Bölge Seçimi] [Tüm Ekran]]
            self.btn_area = HudButton(_("Select Area"), "crop", self, is_primary=True)
            self.btn_area.clicked.connect(self._trigger_area_selection)
            self.group1_layout.addWidget(self.btn_area)

            self.btn_full = HudButton(_("Full Screen"), "camera", self)
            self.btn_full.clicked.connect(self._trigger_full_screen)
            self.group1_layout.addWidget(self.btn_full)
        else:
            # [[Kayıt Başlat] [Bölge Seçimi] [Duraklat] [Durdur & Kaydet]]
            self.lbl_timer = QLabel("00:00", self)
            self.lbl_timer.setStyleSheet("""
                QLabel {
                    color: #f87171;
                    font-family: 'Inter', monospace;
                    font-size: 13px;
                    font-weight: 700;
                    padding-left: 2px;
                    padding-right: 4px;
                }
            """)
            self.lbl_timer.hide()
            self.group1_layout.addWidget(self.lbl_timer)

            self.lbl_area_badge = QLabel("", self)
            self.lbl_area_badge.setStyleSheet("""
                QLabel {
                    background: rgba(56, 189, 248, 0.15);
                    color: #38bdf8;
                    border: 1px solid rgba(56, 189, 248, 0.40);
                    border-radius: 6px;
                    padding: 2px 8px;
                    font-family: 'Inter', monospace;
                    font-size: 11.5px;
                    font-weight: 600;
                }
            """)
            self.lbl_area_badge.hide()
            self.group1_layout.addWidget(self.lbl_area_badge)

            self.btn_rec = HudButton(_("Start Recording"), "record", self, is_danger=True)
            self.btn_rec.clicked.connect(lambda: self._start_recording(area=None))
            self.group1_layout.addWidget(self.btn_rec)

            self.btn_rec_area = HudButton(_("Select Area"), "crop", self, is_primary=True)
            self.btn_rec_area.clicked.connect(self._trigger_video_area_selection)
            self.group1_layout.addWidget(self.btn_rec_area)

            self.btn_pause = HudButton(_("Pause"), "pause", self)
            self.btn_pause.clicked.connect(self._toggle_pause)
            self.btn_pause.setEnabled(False)
            self.group1_layout.addWidget(self.btn_pause)

            self.btn_stop = HudButton(_("Stop & Save"), "stop", self, is_primary=True)
            self.btn_stop.clicked.connect(self._stop_recording)
            self.btn_stop.setEnabled(False)
            self.group1_layout.addWidget(self.btn_stop)

        self.root_layout.addLayout(self.group1_layout)

        # ===================================================================
        # AYRIÇ 1: |
        # ===================================================================
        self.root_layout.addWidget(VerticalDivider(self))

        # ===================================================================
        # GRUP 2: Mod Seçimi [[Ekran Görüntüsü] [Video Kaydı]]
        # ===================================================================
        self.group2_layout = QHBoxLayout()
        self.group2_layout.setSpacing(8)

        is_sc_active = (self.mode == self.MODE_SCREENSHOT)
        is_rec_active = (self.mode == self.MODE_RECORD)

        self.btn_mode_screenshot = HudButton(
            _("Screenshot"),
            "camera",
            self,
            is_active=is_sc_active
        )
        self.btn_mode_screenshot.clicked.connect(lambda: self.switch_mode(self.MODE_SCREENSHOT))
        self.group2_layout.addWidget(self.btn_mode_screenshot)

        self.btn_mode_record = HudButton(
            _("Video Recording"),
            "video",
            self,
            is_active=is_rec_active
        )
        self.btn_mode_record.clicked.connect(lambda: self.switch_mode(self.MODE_RECORD))
        self.group2_layout.addWidget(self.btn_mode_record)

        self.root_layout.addLayout(self.group2_layout)

        # ===================================================================
        # AYRIÇ 2: |
        # ===================================================================
        self.root_layout.addWidget(VerticalDivider(self))

        # ===================================================================
        # GRUP 3: Araçlar [[Ayarlar] [Kapat]]
        # ===================================================================
        self.group3_layout = QHBoxLayout()
        self.group3_layout.setSpacing(8)

        self.btn_settings = HudButton(_("Settings"), "settings", self)
        self.btn_settings.clicked.connect(self._toggle_settings_popover)
        self.group3_layout.addWidget(self.btn_settings)

        self.btn_close = HudButton(_("Close"), "close", self)
        self.btn_close.clicked.connect(self._close_hud)
        self.group3_layout.addWidget(self.btn_close)

        self.root_layout.addLayout(self.group3_layout)

        # Dynamic content-driven width — supports both expand and shrink, keeps centered.
        self._apply_natural_width(animate=animate)

    def _compute_natural_width(self) -> int:
        """Computes ideal HUD width from content sizeHint (allows both grow and shrink)."""
        try:
            for _attempt in range(2):
                self.ensurePolished()
                if self.layout():
                    try:
                        self.layout().activate()
                    except Exception:
                        pass
                hint_w = 0
                try:
                    if self.layout():
                        hint_w = self.layout().sizeHint().width()
                    wh = self.sizeHint().width()
                    mh = self.minimumSizeHint().width()
                    hint_w = max(hint_w, wh, mh)
                except Exception:
                    try:
                        hint_w = max(self.sizeHint().width(), self.minimumSizeHint().width())
                    except Exception:
                        hint_w = 400
                if hint_w > 100:
                    break
                try:
                    QApplication.processEvents()
                except Exception:
                    pass
            natural_w = max(hint_w, 400)
            # Clamp to screen width
            try:
                screen = QApplication.primaryScreen()
                if screen:
                    max_w = screen.geometry().width() - 32
                    if natural_w > max_w:
                        natural_w = max_w
                desktop = _find_desktop()
                if desktop is not None and self.parent() is desktop:
                    max_w2 = desktop.width() - 16
                    if natural_w > max_w2:
                        natural_w = max_w2
            except Exception:
                pass
            return int(natural_w)
        except Exception:
            try:
                return max(self.sizeHint().width(), 400)
            except Exception:
                return 600

    def _get_target_geometry(self) -> QRect:
        """Computes ideal top-center geometry with clean top spacing and natural width."""
        natural_w = self._compute_natural_width()
        natural_h = 50

        # Spacing beneath the top panel / top edge:
        # User requested clean top breathing space (16px).
        TOP_SPACING = 16

        desktop = _find_desktop()
        if desktop is not None and self.parent() is desktop:
            try:
                top_panel = getattr(desktop, "top_panel", None)
                if top_panel and top_panel.isVisible():
                    target_y = top_panel.geometry().bottom() + TOP_SPACING
                elif hasattr(desktop, "top_panel_height") and getattr(desktop, "top_panel_height", 0) > 0:
                    target_y = getattr(desktop, "top_panel_height") + TOP_SPACING
                else:
                    target_y = TOP_SPACING

                dw = desktop.width() if desktop.width() > 100 else 1920
                dh = desktop.height() if desktop.height() > 100 else 1080
                target_x = max(0, (dw - natural_w) // 2)
                target_y = max(0, min(target_y, max(0, dh - natural_h - 12)))
                return QRect(target_x, target_y, natural_w, natural_h)
            except Exception:
                pass

        # Standalone / separate window fallback
        screen = QApplication.primaryScreen()
        if screen is None:
            screens = QApplication.screens()
            screen = screens[0] if screens else None
        if screen:
            screen_geo = screen.geometry()
        else:
            screen_geo = QRect(0, 0, 1920, 1080)

        try:
            from src.vitre_shell.core.config import config as _cfg
            pmode = str(_cfg.get("panel.mode", "dual")).lower()
            if pmode == "dual":
                panel_h = int(_cfg.get("panel.height", 44))
                target_y = screen_geo.y() + panel_h + TOP_SPACING
            else:
                target_y = screen_geo.y() + TOP_SPACING
        except Exception:
            target_y = screen_geo.y() + _get_panel_offset() + TOP_SPACING

        target_x = screen_geo.x() + max(0, (screen_geo.width() - natural_w) // 2)
        return QRect(target_x, target_y, natural_w, natural_h)

    def _apply_natural_width(self, animate: bool = False) -> int:
        """Applies natural width (expand/shrink) and keeps HUD centered.
        If animate=True and HUD is visible, animates geometry for smooth transition.
        Returns applied width."""
        try:
            target_geo = self._get_target_geometry()
            natural_w = target_geo.width()
            self.setFixedHeight(50)

            if animate and self.isVisible():
                try:
                    start_geo = self.geometry()
                except Exception:
                    start_geo = QRect(self.x(), self.y(), self.width(), 50)

                # Stop previous animation if running
                prev = getattr(self, "_width_anim", None)
                if prev is not None:
                    try:
                        prev.stop()
                    except Exception:
                        pass

                # If start geometry equals target, just apply
                if start_geo == target_geo:
                    self.setGeometry(target_geo)
                    return natural_w

                self._width_anim = QPropertyAnimation(self, b"geometry", self)
                self._width_anim.setDuration(180)
                self._width_anim.setEasingCurve(QEasingCurve.InOutCubic)
                self._width_anim.setStartValue(start_geo)
                self._width_anim.setEndValue(target_geo)
                self._width_anim.start()

                def _finalize():
                    try:
                        self.setGeometry(target_geo)
                        self.setMinimumWidth(natural_w)
                        self._position_top_center()
                    except Exception:
                        pass
                try:
                    self._width_anim.finished.connect(_finalize)
                except Exception:
                    pass
                return natural_w

            # Instant path
            self.setMinimumWidth(natural_w)
            self.setMaximumWidth(16777215)
            self.setGeometry(target_geo)
            self._position_top_center()
        except Exception:
            return self.width()

    def switch_mode(self, new_mode: str):
        """Switches between Screenshot and Video Recording mode cleanly.
        HUD width animates to fit new button set while staying centered."""
        if self.mode == new_mode:
            return
        if recording_engine.is_recording:
            return  # Prevent switching modes while active recording
        self.mode = new_mode
        # Animate width transition so bar smoothly expands/shrinks and stays centered
        self._build_ui(animate=True)
        self.update()

    def _recompute_width(self):
        """Recomputes HUD width from content sizeHint (allows both grow and shrink)."""
        try:
            self._apply_natural_width(animate=True)
        except Exception:
            pass

    def _position_top_center(self):
        """Centers the HUD at top-center, just below the top panel — deterministic placement."""
        try:
            target_geo = self._get_target_geometry()
            self.setMinimumWidth(target_geo.width())
            self.setMaximumWidth(16777215)
            self.setFixedHeight(target_geo.height())
            self.setGeometry(target_geo)

            # On Wayland top-level standalone window:
            try:
                if self.windowHandle():
                    self.windowHandle().setPosition(target_geo.topLeft())
            except Exception:
                pass
            try:
                from src.vitre_shell.core import window_move
                if window_move.available():
                    window_move.set_position(target_geo.x(), target_geo.y())
            except Exception:
                pass
        except Exception:
            pass

    def _schedule_reposition(self):
        if self._reposition_pending:
            return
        self._reposition_pending = True
        QTimer.singleShot(0, self._do_reposition)

    def _do_reposition(self):
        self._reposition_pending = False
        self._position_top_center()

    # -- Theme change handling (FIX #2) ------------------------------------
    def _on_config_changed(self, key_path: str, value):
        if key_path.startswith("theme."):
            self._reload_theme_and_restyle()

    def _on_theme_changed(self, *args, **kwargs):
        self._reload_theme_and_restyle()

    def _on_language_changed(self, *args, **kwargs):
        """Live retranslate HUD when system language changes.
        Rebuilds the whole bar with current mode so button texts update immediately
        without needing a mode switch, and keeps centered with correct width."""
        try:
            # Preserve recording state to restore after rebuild
            was_recording = bool(recording_engine.is_recording)
            was_paused = bool(recording_engine.is_paused)
            timer_text = None
            try:
                if hasattr(self, 'lbl_timer') and self.lbl_timer:
                    timer_text = self.lbl_timer.text()
            except Exception:
                pass
            # Rebuild UI with current mode (creates new buttons with new translations)
            # Use non-animated rebuild for instant language switch, then re-center
            self._build_ui(animate=False)
            # Restore recording-specific UI if needed
            if was_recording and self.mode == self.MODE_RECORD:
                try:
                    if hasattr(self, 'lbl_timer') and self.lbl_timer:
                        self.lbl_timer.show()
                        if timer_text:
                            self.lbl_timer.setText(timer_text)
                    if hasattr(self, 'btn_rec'):
                        self.btn_rec.hide()
                    if hasattr(self, 'btn_rec_area'):
                        self.btn_rec_area.hide()
                    if hasattr(self, 'btn_pause'):
                        self.btn_pause.setEnabled(True)
                        # Update pause button text according to paused state
                        if was_paused:
                            self.btn_pause.setText(_("Resume"))
                        else:
                            self.btn_pause.setText(_("Pause"))
                    if hasattr(self, 'btn_stop'):
                        self.btn_stop.setEnabled(True)
                    # Ensure pulse timer state matches
                    if was_paused:
                        self.pulse_timer.stop()
                    elif was_recording:
                        if not self.pulse_timer.isActive():
                            self.pulse_timer.start()
                except Exception:
                    pass
            # Settings popover needs retranslation as well
            if self.settings_popover:
                try:
                    # Recreate popover so its labels use new language
                    was_visible = self.settings_popover.isVisible()
                    self.settings_popover.close()
                    self.settings_popover = None
                    if was_visible:
                        self.settings_popover = ScRecorderSettingsPopover()
                        # Position will be handled on next toggle; keep hidden until user opens
                except Exception:
                    pass
            # Overlay hint text will be retranslated on next paint
            if self.area_overlay:
                try:
                    self.area_overlay.update()
                except Exception:
                    pass
            self._apply_natural_width(animate=False)
            self._reload_theme_and_restyle()
        except Exception:
            pass

    def _reload_theme_and_restyle(self):
        try:
            self._theme = _load_theme()
            if self._theme:
                self.theme = self._theme
            # Restyle all HudButtons (Fixed policy, so sizeHint drives width)
            for btn in self.findChildren(HudButton):
                try:
                    btn._apply_style()
                    btn.updateGeometry()
                except Exception:
                    pass
            for div in self.findChildren(VerticalDivider):
                try:
                    div.update_theme()
                except Exception:
                    pass
            # Settings popover
            if self.settings_popover:
                try:
                    self.settings_popover._theme = _load_theme()
                    if self.settings_popover._theme:
                        self.settings_popover.theme = self.settings_popover._theme
                    self.settings_popover._apply_theme()
                    self.settings_popover.update()
                except Exception:
                    pass
            # Recompute width from new styles
            self._recompute_width()
            self.repaint()
        except Exception:
            pass

    # -- Keep anchored on lifecycle events ---------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        # If embedded, ensure parent is Desktop
        try:
            self._ensure_embedded_parent()
        except Exception:
            pass
        self._position_top_center()
        QTimer.singleShot(0, self._position_top_center)
        QTimer.singleShot(50, self._position_top_center)
        QTimer.singleShot(150, self._position_top_center)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._schedule_reposition()

    def moveEvent(self, event):
        # Enforce top-center: if moved away (e.g. WM placement), snap back
        super().moveEvent(event)
        if not self.isVisible():
            return
        anim = getattr(self, "_width_anim", None)
        if anim is not None and anim.state() == QPropertyAnimation.Running:
            return
        target_geo = self._get_target_geometry()
        if abs(self.x() - target_geo.x()) > 3 or abs(self.y() - target_geo.y()) > 3:
            QTimer.singleShot(0, self._position_top_center)

    def changeEvent(self, event):
        super().changeEvent(event)
        try:
            if event.type() == QEvent.Type.ParentChange:
                pass
            # QEvent::ScreenChange is not standard; use generic screen signal instead
            # Re-schedule position on any change event that might affect geometry
            if event.type() in (QEvent.Type.WindowStateChange,):
                self._schedule_reposition()
        except Exception:
            pass

    def mousePressEvent(self, event):
        # Block dragging — HUD is fixed non-movable (like top panel)
        if event.button() == Qt.LeftButton:
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        event.accept()

    def _ensure_embedded_parent(self):
        """If running inside Vitre shell, reparent HUD to Desktop for deterministic positioning."""
        desktop = _find_desktop()
        # Only embed when Desktop is actually visible (real session). In tests Desktop is hidden,
        # so keep HUD as topLevel Tool window so isVisible() is independent.
        if desktop is not None and self.parent() is not desktop and desktop.isVisible():
            try:
                # Reparent as child widget of Desktop (not a separate Wayland surface)
                self.setParent(desktop)
                # Remove Tool/Bypass flags — become embedded child
                self.setWindowFlags(Qt.Widget | Qt.FramelessWindowHint)
                self.setAttribute(Qt.WA_TranslucentBackground, True)
                # Ensure theme still exposed
                if self._theme:
                    self.theme = self._theme
            except Exception:
                pass
            return desktop
        # If Desktop exists but is hidden (test), don't embed — keep topLevel for test visibility
        if desktop is not None and not desktop.isVisible():
            return None
        return desktop

    def show_hud(self):
        """Displays dimming background scrim and raises fixed HUD bar."""
        desktop = self._ensure_embedded_parent()
        if not self.scrim:
            # Scrim as child of Desktop when embedded, otherwise topLevel Tool
            scrim_parent = desktop if desktop is not None else None
            self.scrim = DimmingScrimOverlay(parent=scrim_parent)
            try:
                self.scrim.clicked.connect(self._close_hud)
            except Exception:
                pass
            # If embedded, scrim should cover Desktop's rect
            if desktop is not None:
                try:
                    self.scrim.setGeometry(desktop.rect())
                    self.scrim.setParent(desktop)
                    self.scrim.setWindowFlags(Qt.Widget | Qt.FramelessWindowHint)
                    self.scrim.setAttribute(Qt.WA_TranslucentBackground, True)
                except Exception:
                    pass
        else:
            if desktop is not None and self.scrim.parent() is not desktop:
                try:
                    self.scrim.setParent(desktop)
                    self.scrim.setWindowFlags(Qt.Widget | Qt.FramelessWindowHint)
                    self.scrim.setGeometry(desktop.rect())
                except Exception:
                    pass
        # Update scrim geometry to current Desktop/screen size
        try:
            if desktop is not None:
                self.scrim.setGeometry(desktop.rect())
            else:
                screen = QApplication.primaryScreen()
                if screen:
                    self.scrim.setGeometry(screen.geometry())
        except Exception:
            pass
        self.scrim.show()
        self.scrim.raise_()
        self._position_top_center()
        self.show()
        self.raise_()
        # Embedded child needs explicit raise above Desktop's panels/dock
        try:
            if desktop is not None:
                self.raise_()
        except Exception:
            pass
        self.activateWindow()
        # Double-ensure correct placement after compositor mapping
        QTimer.singleShot(0, self._position_top_center)
        QTimer.singleShot(50, self._position_top_center)
        QTimer.singleShot(150, self._position_top_center)

    def _hide_scrim(self):
        if self.scrim:
            self.scrim.hide()

    def _start_recording(self, area: Optional[QRect] = None):
        self._hide_scrim()
        if hasattr(self, "settings_popover") and self.settings_popover:
            self.settings_popover.hide()

        # If area is None, check if user chose "Selected Area (Crop)" in settings_popover
        if area is None and self.settings_popover:
            try:
                if self.settings_popover.is_area_mode():
                    self._trigger_video_area_selection()
                    return
            except Exception:
                pass

        include_audio = False
        fps = 30
        delay = 0
        if self.settings_popover:
            try:
                include_audio = self.settings_popover.chk_audio.isChecked()
                fps_str = self.settings_popover.cmb_fps.currentText()
                fps = 60 if "60" in fps_str else 30
                delay = self.settings_popover.get_delay()
            except Exception:
                pass

        if hasattr(self, "btn_rec") and self.btn_rec:
            self.btn_rec.hide()
        if hasattr(self, "btn_rec_area") and self.btn_rec_area:
            self.btn_rec_area.hide()
        if hasattr(self, "btn_pause") and self.btn_pause:
            self.btn_pause.setEnabled(True)
        if hasattr(self, "btn_stop") and self.btn_stop:
            self.btn_stop.setEnabled(True)

        if hasattr(self, "lbl_timer") and self.lbl_timer:
            self.lbl_timer.show()
            self.lbl_timer.setText("00:00")

        if area and not area.isNull() and hasattr(self, "lbl_area_badge") and self.lbl_area_badge:
            norm = area.normalized()
            self.lbl_area_badge.setText(f"⛶ {norm.width()}×{norm.height()}")
            self.lbl_area_badge.show()
        elif hasattr(self, "lbl_area_badge") and self.lbl_area_badge:
            self.lbl_area_badge.hide()

        # Timer/badge became visible -> HUD needs to expand to fit while staying centered
        try:
            self._apply_natural_width(animate=True)
        except Exception:
            pass
        self.pulse_timer.start()

        def _do_record():
            recording_engine.start_recording(area=area, include_audio=include_audio, fps=fps)

        if delay > 0:
            QTimer.singleShot(delay * 1000, _do_record)
        else:
            _do_record()

    def _trigger_video_area_selection(self):
        self._hide_scrim()
        if hasattr(self, "settings_popover") and self.settings_popover:
            self.settings_popover.hide()
        self.hide()

        self.area_overlay = AreaSelectionOverlay()
        self.area_overlay.area_selected.connect(self._on_video_area_selected)
        self.area_overlay.selection_cancelled.connect(self.show_hud)
        self.area_overlay.show()
        self.area_overlay.raise_()
        self.area_overlay.activateWindow()

    def _on_video_area_selected(self, rect: QRect):
        self.show_hud()
        self._start_recording(area=rect)

    def _toggle_pause(self):
        recording_engine.pause_recording()
        if recording_engine.is_paused:
            self.btn_pause.setText(_("Resume"))
            self.btn_pause.setIcon(QIcon(SvgIconHelper.pixmap("record", "#38bdf8", 16)))
            self.pulse_timer.stop()
        else:
            self.btn_pause.setText(_("Pause"))
            self.btn_pause.setIcon(QIcon(SvgIconHelper.pixmap("pause", "#cbd5e1", 16)))
            self.pulse_timer.start()

    def _stop_recording(self):
        self.pulse_timer.stop()
        recording_engine.stop_recording()

    def _on_record_tick(self, total_seconds: int):
        mins = total_seconds // 60
        secs = total_seconds % 60
        if hasattr(self, "lbl_timer") and self.lbl_timer:
            self.lbl_timer.setText(f"{mins:02d}:{secs:02d}")

    def _on_recording_stopped(self, output_path: str):
        self._close_hud()

    def _trigger_area_selection(self):
        self._hide_scrim()
        if hasattr(self, "settings_popover") and self.settings_popover:
            self.settings_popover.hide()
        self.hide()

        # Open area selection overlay
        self.area_overlay = AreaSelectionOverlay()
        self.area_overlay.area_selected.connect(self._on_area_selected)
        self.area_overlay.selection_cancelled.connect(self.show_hud)
        self.area_overlay.show()
        self.area_overlay.raise_()
        self.area_overlay.activateWindow()

    def _on_area_selected(self, rect: QRect):
        screenshot_engine.capture_area(rect)
        self._close_hud()

    def _trigger_full_screen(self):
        self._hide_scrim()
        if hasattr(self, "settings_popover") and self.settings_popover:
            self.settings_popover.hide()
        self.hide()
        QTimer.singleShot(120, self._do_full_screen_capture)

    def _do_full_screen_capture(self):
        screenshot_engine.capture_full_screen()
        self._close_hud()

    def _toggle_settings_popover(self):
        if not self.settings_popover:
            self.settings_popover = ScRecorderSettingsPopover()

        if self.settings_popover.isVisible():
            self.settings_popover.hide()
        else:
            # Position popover directly underneath the HUD bar centered
            # Use global coordinates so it works both as topLevel and embedded child
            try:
                global_pos = self.mapToGlobal(QPoint(0, 0))
                px = global_pos.x() + (self.width() - self.settings_popover.width()) // 2
                py = global_pos.y() + self.height() + 8
            except Exception:
                px = self.x() + (self.width() - self.settings_popover.width()) // 2
                py = self.y() + self.height() + 8
            self.settings_popover.move(px, py)
            self.settings_popover.show()
            self.settings_popover.raise_()

    def _on_pulse(self):
        self._pulse_alpha += self._pulse_direction
        if self._pulse_alpha <= 50:
            self._pulse_alpha = 50
            self._pulse_direction = 15
        elif self._pulse_alpha >= 255:
            self._pulse_alpha = 255
            self._pulse_direction = -15
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            if not recording_engine.is_recording:
                self._close_hud()
                event.accept()
                return
        super().keyPressEvent(event)

    def _close_hud(self):
        self.pulse_timer.stop()
        # Unsubscribe theme listeners (avoid leaks)
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.unsubscribe(self._on_config_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus as _bus
            _bus.unsubscribe("theme_changed", self._on_theme_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus as _bus_lang
            _bus_lang.unsubscribe("language_changed", self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_locales.core import get_default_manager as _get_lm
            _get_lm().unsubscribe(self._on_language_changed)
        except Exception:
            pass
        if self.scrim:
            self.scrim.close()
            self.scrim = None
        if self.area_overlay:
            self.area_overlay.close()
            self.area_overlay = None
        if self.settings_popover:
            self.settings_popover.close()
            self.settings_popover = None
        self.close()
        app = QApplication.instance()
        if app and getattr(app, "applicationName", lambda: "")() == "vitre-screcorder":
            app.quit()

    def paintEvent(self, event):
        # Panel-matched frosted glass background
        is_light = _is_light_mode()
        try:
            from src.vitre_shell.components.common import paint_frosted_glass
            painter = QPainter(self)
            radius = float(getattr(self._theme, "radius_lg", 14)) if self._theme else 14.0
            paint_frosted_glass(self, painter, radius=radius)
            # Draw red pulsing recording dot if recording (on top of glass)
            if recording_engine.is_recording:
                painter.setRenderHint(QPainter.Antialiasing, True)
                dot_color = QColor(239, 68, 68, self._pulse_alpha)
                painter.setBrush(QBrush(dot_color))
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(QPoint(14, self.height() // 2), 5, 5)
            painter.end()
            return
        except Exception:
            pass
        # Fallback — theme-aware (light/dark) solid background
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect()
        radius = 14.0
        path = QPainterPath()
        path.addRoundedRect(QRectF(rect.adjusted(0.5, 0.5, -0.5, -0.5)), radius, radius)
        if is_light:
            painter.fillPath(path, QBrush(QColor(255, 255, 255, 230)))
            border_pen = QPen(QColor(0, 0, 0, 24), 1.0)
        else:
            painter.fillPath(path, QBrush(QColor(18, 18, 18, 210)))
            border_pen = QPen(QColor(255, 255, 255, 36), 1.0)
        painter.setPen(border_pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), radius, radius)
        if recording_engine.is_recording:
            dot_color = QColor(239, 68, 68, self._pulse_alpha)
            painter.setBrush(QBrush(dot_color))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPoint(14, self.height() // 2), 5, 5)
        painter.end()
