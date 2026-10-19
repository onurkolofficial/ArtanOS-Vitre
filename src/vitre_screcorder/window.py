"""
Main Application Window for Vitre Screen Recorder & Saver (vitre-scsaver).
Features:
- Segmented mode switcher: Screenshot vs Screen Recording
- Configurable capture settings (Full screen, Selected area, Delays, Audio, FPS)
- Prominent action buttons triggering capture / recording
- Recent captures gallery with quick folder shortcuts (Videos & Pictures)
- Embeddable into VitreWindowContainer and standalone QMainWindow
"""

import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, QTimer, Signal
from PySide6.QtGui import (
    QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap
)
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QMainWindow, QPushButton, QRadioButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget
)

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_screcorder.capturer import (
    get_screenshot_dir, list_recent_screenshots, screenshot_engine
)
from src.vitre_screcorder.hud_bar import ScsaverHudBar
from src.vitre_screcorder.overlay import AreaSelectionOverlay
from src.vitre_screcorder.recorder import (
    get_video_records_dir, list_recent_videos, recording_engine
)
from src.vitre_ui.core.frosted import FrostedGlassMixin


def _is_light_mode() -> bool:
    try:
        from src.vitre_shell.core.config import config as _cfg
        return str(_cfg.get("theme.mode", "dark")).lower() == "light"
    except Exception:
        return False


def _load_theme():
    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.theme import Theme
        return Theme(config)
    except Exception:
        return None


class SegmentedButton(QPushButton):
    """Pill style toggle button for tab/mode navigation."""
    def __init__(self, text: str, icon_name: str, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(38)
        self.setIcon(QIcon(SvgIconHelper.pixmap(icon_name, "#ffffff", 18)))
        self._update_style()
        self.toggled.connect(self._update_style)

    def _update_style(self):
        is_light = _is_light_mode()
        if self.isChecked():
            bg = "rgba(56, 189, 248, 0.22)" if not is_light else "rgba(56, 189, 248, 0.16)"
            border = "rgba(56, 189, 248, 0.85)" if not is_light else "rgba(56, 189, 248, 0.65)"
            col = "#38bdf8" if not is_light else "#0284c7"
            fw = "700"
        else:
            if is_light:
                bg = "rgba(0, 0, 0, 0.04)"
                border = "rgba(0, 0, 0, 0.10)"
                col = "#64748b"
            else:
                bg = "rgba(255, 255, 255, 0.05)"
                border = "rgba(255, 255, 255, 0.12)"
                col = "#94a3b8"
            fw = "500"

        hover_bg = "rgba(56, 189, 248, 0.15)" if not is_light else "rgba(56, 189, 248, 0.10)"
        hover_col = "#e2e8f0" if not is_light else "#0f172a"
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {col};
                border: 1px solid {border};
                border-radius: 10px;
                padding: 6px 16px;
                font-family: 'Inter', sans-serif;
                font-size: 13px;
                font-weight: {fw};
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
                color: {hover_col};
            }}
        """)


class ScsaverContentWidget(QWidget):
    """
    Main contents widget for the Screen Recorder / Screenshot app.
    Embeddable in VitreWindowContainer.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.setObjectName("scsaverContent")
        self.theme = theme
        if self.theme is None:
            try:
                from src.vitre_shell.core.config import config
                from src.vitre_shell.core.theme import Theme
                self.theme = Theme(config)
            except Exception:
                pass
        self.hud_bar: Optional[ScsaverHudBar] = None
        self.area_overlay: Optional[AreaSelectionOverlay] = None
        # Make content background transparent when embedded (container handles glass)
        # For standalone, _apply_theme will set solid background
        try:
            self.setAttribute(Qt.WA_TranslucentBackground, True)
        except Exception:
            pass

        self._init_ui()
        self._refresh_recent_list()
        self._apply_theme()
        # Live retranslate on language change (consistent with other apps: subscribe via i18n)
        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
            self.destroyed.connect(lambda: self._unsubscribe_lang())
        except Exception:
            try:
                from src.vitre_shell.core.event_bus import bus as _bus
                _bus.subscribe("language_changed", self._on_language_changed)
            except Exception:
                pass
            try:
                from src.vitre_locales.core import get_default_manager as _get_lm
                _get_lm().subscribe(self._on_language_changed)
            except Exception:
                pass
        # Live theme switch (light/dark) - use container's update_theme path
        try:
            from src.vitre_shell.core.config import config as _cfg
            _cfg.subscribe(self._on_config_changed)
        except Exception:
            pass
        try:
            from src.vitre_shell.core.event_bus import bus as _bus2
            _bus2.subscribe("theme_changed", self._on_theme_changed)
        except Exception:
            pass

    def _unsubscribe_lang(self):
        try:
            from src.vitre_locales import unsubscribe
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # 1. Header Bar
        header = QHBoxLayout()
        header.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(SvgIconHelper.pixmap("camera", "#38bdf8", 32))
        header.addWidget(icon_lbl)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(2)
        self.title_lbl = QLabel(_("Screen Recorder"))
        # Theme-aware will be set in _apply_theme
        self.sub_lbl = QLabel(_("Capture screen videos and high-quality screenshots"))
        title_vbox.addWidget(self.title_lbl)
        title_vbox.addWidget(self.sub_lbl)
        header.addLayout(title_vbox, 1)

        # Quick directory opening buttons
        btn_open_pics = QPushButton(_("Pictures"))
        btn_open_pics.setIcon(QIcon(SvgIconHelper.pixmap("folder", "#94a3b8", 14)))
        btn_open_pics.setCursor(Qt.PointingHandCursor)
        btn_open_pics.setStyleSheet(self._action_btn_style())
        btn_open_pics.clicked.connect(lambda: self._open_folder(get_screenshot_dir()))
        header.addWidget(btn_open_pics)

        btn_open_vids = QPushButton(_("Videos"))
        btn_open_vids.setIcon(QIcon(SvgIconHelper.pixmap("video", "#94a3b8", 14)))
        btn_open_vids.setCursor(Qt.PointingHandCursor)
        btn_open_vids.setStyleSheet(self._action_btn_style())
        btn_open_vids.clicked.connect(lambda: self._open_folder(get_video_records_dir()))
        header.addWidget(btn_open_vids)

        root.addLayout(header)

        # 2. Mode Selector: Segmented Button Bar
        mode_box = QHBoxLayout()
        mode_box.setSpacing(10)

        self.btn_mode_shot = SegmentedButton(_("Screenshot"), "camera", self)
        self.btn_mode_shot.setChecked(True)
        self.btn_mode_rec = SegmentedButton(_("Screen Recording"), "record", self)

        self.btn_group = QButtonGroup(self)
        self.btn_group.addButton(self.btn_mode_shot)
        self.btn_group.addButton(self.btn_mode_rec)

        mode_box.addWidget(self.btn_mode_shot, 1)
        mode_box.addWidget(self.btn_mode_rec, 1)
        root.addLayout(mode_box)

        # 3. Stacked Options Container
        self.cards_frame = QFrame()
        self.cards_frame.setObjectName("optionsCard")
        # Theme-aware style will be set in _apply_theme
        self.cards_layout = QVBoxLayout(self.cards_frame)
        self.cards_layout.setContentsMargins(18, 16, 18, 16)
        self.cards_layout.setSpacing(14)

        # Panel 1: Screenshot Options
        self.shot_panel = QWidget()
        shot_layout = QVBoxLayout(self.shot_panel)
        shot_layout.setContentsMargins(0, 0, 0, 0)
        shot_layout.setSpacing(12)

        # Area option
        row_area = QHBoxLayout()
        self.lbl_area = QLabel(_("Capture Area:"))
        lbl_area = self.lbl_area
        lbl_area.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_shot_full = QRadioButton(_("Full Screen"))
        self.radio_shot_full.setChecked(True)
        self.radio_shot_full.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_shot_area = QRadioButton(_("Selected Area (Right Click / Crop)"))
        self.radio_shot_area.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_area.addWidget(lbl_area)
        row_area.addSpacing(12)
        row_area.addWidget(self.radio_shot_full)
        row_area.addWidget(self.radio_shot_area)
        row_area.addStretch(1)
        shot_layout.addLayout(row_area)

        # Delay option
        row_delay = QHBoxLayout()
        self.lbl_delay = QLabel(_("Delay:"))
        lbl_delay = self.lbl_delay
        lbl_delay.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_delay_0 = QRadioButton(_("None (Instant)"))
        self.radio_delay_0.setChecked(True)
        self.radio_delay_0.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_delay_3 = QRadioButton(_("3 seconds"))
        self.radio_delay_3.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_delay_5 = QRadioButton(_("5 seconds"))
        self.radio_delay_5.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_delay.addWidget(lbl_delay)
        row_delay.addSpacing(12)
        row_delay.addWidget(self.radio_delay_0)
        row_delay.addWidget(self.radio_delay_3)
        row_delay.addWidget(self.radio_delay_5)
        row_delay.addStretch(1)
        shot_layout.addLayout(row_delay)

        # Big Action Button
        self.btn_capture = QPushButton(_("Take Screenshot"))
        self.btn_capture.setIcon(QIcon(SvgIconHelper.pixmap("camera", "#ffffff", 18)))
        self.btn_capture.setCursor(Qt.PointingHandCursor)
        self.btn_capture.setFixedHeight(44)
        self.btn_capture.setStyleSheet("""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.4);
                border-radius: 10px;
                font-family: 'Inter', sans-serif;
                font-size: 14px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
            }}
        """)
        self.btn_capture.clicked.connect(self._on_action_capture)
        shot_layout.addWidget(self.btn_capture)

        self.cards_layout.addWidget(self.shot_panel)

        # Panel 2: Video Recording Options
        self.rec_panel = QWidget()
        rec_layout = QVBoxLayout(self.rec_panel)
        rec_layout.setContentsMargins(0, 0, 0, 0)
        rec_layout.setSpacing(12)

        row_rec_area = QHBoxLayout()
        self.lbl_rec_mode = QLabel(_("Recording Area:"))
        lbl_rec_mode = self.lbl_rec_mode
        lbl_rec_mode.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_rec_full = QRadioButton(_("Full Screen"))
        self.radio_rec_full.setChecked(True)
        self.radio_rec_full.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_rec_hud = QRadioButton(_("Start with Top Control Bar (HUD Bar)"))
        self.radio_rec_hud.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_rec_area.addWidget(lbl_rec_mode)
        row_rec_area.addSpacing(12)
        row_rec_area.addWidget(self.radio_rec_full)
        row_rec_area.addWidget(self.radio_rec_hud)
        row_rec_area.addStretch(1)
        rec_layout.addLayout(row_rec_area)

        row_fps = QHBoxLayout()
        self.lbl_fps = QLabel(_("Frame Rate (FPS):"))
        lbl_fps = self.lbl_fps
        lbl_fps.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_fps_30 = QRadioButton(_("30 FPS (Standard)"))
        self.radio_fps_30.setChecked(True)
        self.radio_fps_30.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_fps_60 = QRadioButton(_("60 FPS (High Quality)"))
        self.radio_fps_60.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_fps.addWidget(lbl_fps)
        row_fps.addSpacing(12)
        row_fps.addWidget(self.radio_fps_30)
        row_fps.addWidget(self.radio_fps_60)
        row_fps.addStretch(1)
        rec_layout.addLayout(row_fps)

        self.btn_start_rec = QPushButton(_("Start Recording"))
        self.btn_start_rec.setIcon(QIcon(SvgIconHelper.pixmap("record", "#ffffff", 18)))
        self.btn_start_rec.setCursor(Qt.PointingHandCursor)
        self.btn_start_rec.setFixedHeight(44)
        self.btn_start_rec.setStyleSheet("""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #dc2626, stop:1 #ef4444);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.4);
                border-radius: 10px;
                font-family: 'Inter', sans-serif;
                font-size: 14px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b91c1c, stop:1 #dc2626);
            }}
        """)
        self.btn_start_rec.clicked.connect(self._on_action_record)
        rec_layout.addWidget(self.btn_start_rec)

        self.cards_layout.addWidget(self.rec_panel)
        self.rec_panel.hide()

        root.addWidget(self.cards_frame)

        # Tab toggle signals
        self.btn_mode_shot.toggled.connect(self._on_mode_toggled)
        self.btn_mode_rec.toggled.connect(self._on_mode_toggled)

        # 4. Recent Captures List / Showcase
        self.lbl_recent = QLabel(_("Recent Recordings"))
        lbl_recent = self.lbl_recent
        lbl_recent.setStyleSheet("font-size: 14px; font-weight: 700; color: #e2e8f0; font-family: 'Inter', sans-serif;")
        root.addWidget(lbl_recent)

        self.recent_scroll = QScrollArea()
        self.recent_scroll.setWidgetResizable(True)
        self.recent_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.recent_container = QWidget()
        self.recent_container.setStyleSheet("background: transparent;")
        self.recent_layout = QHBoxLayout(self.recent_container)
        self.recent_layout.setContentsMargins(0, 0, 0, 0)
        self.recent_layout.setSpacing(10)
        self.recent_scroll.setWidget(self.recent_container)
        self.recent_scroll.setFixedHeight(120)
        root.addWidget(self.recent_scroll)
        # Apply initial theme
        self._apply_theme()

    def _action_btn_style(self) -> str:
        is_light = _is_light_mode()
        if is_light:
            return """
            QPushButton {
                background: rgba(0, 0, 0, 0.05);
                color: #334155;
                border: 1px solid rgba(0, 0, 0, 0.10);
                border-radius: 8px;
                padding: 5px 12px;
                font-family: 'Inter', sans-serif;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.12);
                border-color: rgba(56, 189, 248, 0.45);
                color: #0f172a;
            }
        """
        return """
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                color: #cbd5e1;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
                padding: 5px 12px;
                font-family: 'Inter', sans-serif;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: rgba(56, 189, 248, 0.2);
                border-color: rgba(56, 189, 248, 0.6);
                color: #ffffff;
            }
        """

    def update_theme(self, theme=None):
        """Called by VitreWindowContainer when system theme changes (consistent with other apps)."""
        if theme:
            self.theme = theme
        self._apply_theme()

    def _apply_theme(self):
        """Apply light/dark theme to the whole window."""
        # Determine light mode from theme if available, else from config
        is_light = False
        try:
            if self.theme and hasattr(self.theme, 'mode'):
                is_light = (self.theme.mode == "light")
            else:
                is_light = _is_light_mode()
        except Exception:
            is_light = _is_light_mode()
        # For embedded mode, content background should be transparent (container handles glass)
        # Check if we are inside a VitreWindowContainer
        try:
            parent = self.parentWidget()
            # Walk up to find VitreWindowContainer
            is_embedded = False
            p = parent
            while p:
                if p.__class__.__name__ == "VitreWindowContainer":
                    is_embedded = True
                    break
                p = p.parentWidget()
            if is_embedded:
                self.setStyleSheet("QWidget#scsaverContent { background: transparent; }")
            else:
                # Standalone QMainWindow: solid background
                self.setStyleSheet(f"background-color: {'#f1f5f9' if is_light else '#0b1120'};")
        except Exception:
            self.setStyleSheet(f"background-color: {'#f1f5f9' if is_light else '#0b1120'};")
        if hasattr(self, 'cards_frame'):
            if is_light:
                self.cards_frame.setStyleSheet("""
                    QFrame#optionsCard {
                        background: rgba(255, 255, 255, 0.85);
                        border: 1px solid rgba(0, 0, 0, 0.08);
                        border-radius: 12px;
                    }
                """)
            else:
                self.cards_frame.setStyleSheet("""
                    QFrame#optionsCard {
                        background: rgba(15, 23, 42, 0.65);
                        border: 1px solid rgba(56, 189, 248, 0.35);
                        border-radius: 12px;
                    }
                """)
        # Header texts
        try:
            if hasattr(self, 'title_lbl'):
                self.title_lbl.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {'#0f172a' if is_light else '#ffffff'}; font-family: 'Inter', sans-serif;")
            if hasattr(self, 'sub_lbl'):
                self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {'#64748b' if is_light else '#94a3b8'}; font-family: 'Inter', sans-serif;")
        except Exception:
            pass
        # Update quick buttons style
        try:
            if hasattr(self, 'btn_open_pics'):
                self.btn_open_pics.setStyleSheet(self._action_btn_style())
            if hasattr(self, 'btn_open_vids'):
                self.btn_open_vids.setStyleSheet(self._action_btn_style())
        except Exception:
            pass
        # Update radio/label colors
        try:
            label_color = "#334155" if is_light else "#cbd5e1"
            radio_color = "#1e293b" if is_light else "#f1f5f9"
            for attr in ['lbl_area','lbl_delay','lbl_rec_mode','lbl_fps','lbl_recent']:
                if hasattr(self, attr):
                    getattr(self, attr).setStyleSheet(f"font-weight: 600; color: {label_color}; font-size: 13px;")
            for attr in ['radio_shot_full','radio_shot_area','radio_delay_0','radio_delay_3','radio_delay_5','radio_rec_full','radio_rec_hud','radio_fps_30','radio_fps_60']:
                if hasattr(self, attr):
                    getattr(self, attr).setStyleSheet(f"color: {radio_color}; font-size: 12.5px;")
            if hasattr(self, 'lbl_recent'):
                self.lbl_recent.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {'#0f172a' if is_light else '#e2e8f0'}; font-family: 'Inter', sans-serif;")
        except Exception:
            pass
        # Update segmented buttons
        try:
            if hasattr(self, 'btn_mode_shot'):
                self.btn_mode_shot._update_style()
            if hasattr(self, 'btn_mode_rec'):
                self.btn_mode_rec._update_style()
        except Exception:
            pass
        # Update capture action button style (gradient)
        try:
            if hasattr(self, 'btn_capture'):
                if is_light:
                    self.btn_capture.setStyleSheet("""
                        QPushButton {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                            color: #ffffff;
                            border: 1px solid rgba(56, 189, 248, 0.4);
                            border-radius: 10px;
                            font-family: 'Inter', sans-serif;
                            font-size: 14px;
                            font-weight: 700;
                        }
                        QPushButton:hover {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
                        }
                    """)
                else:
                    self.btn_capture.setStyleSheet("""
                        QPushButton {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #38bdf8);
                            color: #ffffff;
                            border: 1px solid rgba(255, 255, 255, 0.4);
                            border-radius: 10px;
                            font-family: 'Inter', sans-serif;
                            font-size: 14px;
                            font-weight: 700;
                        }
                        QPushButton:hover {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
                        }
                    """)
        except Exception:
            pass
        # Update record action button style (gradient)
        try:
            if hasattr(self, 'btn_start_rec'):
                if is_light:
                    self.btn_start_rec.setStyleSheet("""
                        QPushButton {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #dc2626, stop:1 #ef4444);
                            color: #ffffff;
                            border: 1px solid rgba(239, 68, 68, 0.4);
                            border-radius: 10px;
                            font-family: 'Inter', sans-serif;
                            font-size: 14px;
                            font-weight: 700;
                        }
                        QPushButton:hover {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b91c1c, stop:1 #dc2626);
                        }
                    """)
                else:
                    self.btn_start_rec.setStyleSheet("""
                        QPushButton {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #dc2626, stop:1 #ef4444);
                            color: #ffffff;
                            border: 1px solid rgba(255, 255, 255, 0.4);
                            border-radius: 10px;
                            font-family: 'Inter', sans-serif;
                            font-size: 14px;
                            font-weight: 700;
                        }
                        QPushButton:hover {
                            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b91c1c, stop:1 #dc2626);
                        }
                    """)
        except Exception:
            pass
        # Refresh recent cards with new theme
        try:
            self._refresh_recent_list()
        except Exception:
            pass
        self.update()

    def _on_config_changed(self, key_path: str, value):
        if key_path.startswith("theme."):
            try:
                from src.vitre_shell.core.config import config
                from src.vitre_shell.core.theme import Theme
                self.theme = Theme(config)
            except Exception:
                pass
            self._apply_theme()

    def _on_theme_changed(self, theme=None, *args, **kwargs):
        try:
            if theme and hasattr(theme, 'mode'):
                self.theme = theme
            else:
                from src.vitre_shell.core.config import config
                from src.vitre_shell.core.theme import Theme
                self.theme = Theme(config)
        except Exception:
            pass
        self._apply_theme()

    def _on_mode_toggled(self):
        is_shot = self.btn_mode_shot.isChecked()
        self.shot_panel.setVisible(is_shot)
        self.rec_panel.setVisible(not is_shot)

    def _open_folder(self, folder_path: Path):
        folder_path.mkdir(parents=True, exist_ok=True)
        # Launch with file manager
        try:
            subprocess.Popen(["vitre-files", str(folder_path)])
        except Exception:
            try:
                subprocess.Popen(["xdg-open", str(folder_path)])
            except Exception:
                pass

    def _on_action_capture(self):
        # Calculate delay
        delay = 0
        if self.radio_delay_3.isChecked():
            delay = 3
        elif self.radio_delay_5.isChecked():
            delay = 5

        # Minimize / hide window
        win = self.window()
        if win:
            win.hide()

        def execute():
            if self.radio_shot_area.isChecked():
                self.area_overlay = AreaSelectionOverlay()
                self.area_overlay.area_selected.connect(self._on_area_captured)
                self.area_overlay.selection_cancelled.connect(self._restore_win)
                self.area_overlay.show()
                self.area_overlay.raise_()
                self.area_overlay.activateWindow()
            else:
                screenshot_engine.capture_full_screen()
                self._restore_win()

        if delay > 0:
            QTimer.singleShot(delay * 1000, execute)
        else:
            QTimer.singleShot(150, execute)

    def _on_area_captured(self, rect):
        screenshot_engine.capture_area(rect)
        self._restore_win()

    def _on_action_record(self):
        win = self.window()
        if win:
            win.hide()

        # Open HUD Bar in record mode with dimming scrim
        self.hud_bar = ScsaverHudBar(mode=ScsaverHudBar.MODE_RECORD)
        self.hud_bar.show_hud()

    def _restore_win(self):
        win = self.window()
        if win:
            win.show()
            win.raise_()
            win.activateWindow()
        self._refresh_recent_list()

    def _refresh_recent_list(self):
        # Clear existing items
        while self.recent_layout.count() > 0:
            item = self.recent_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        recent_shots = list_recent_screenshots(limit=4)
        recent_vids = list_recent_videos(limit=4)
        all_recents = []
        for s in recent_shots:
            all_recents.append((s, "shot"))
        for v in recent_vids:
            all_recents.append((v, "vid"))

        all_recents.sort(key=lambda x: x[0].stat().st_mtime, reverse=True)

        is_light = _is_light_mode()
        if not all_recents:
            empty_lbl = QLabel(_("No recordings or screenshots yet"))
            empty_lbl.setStyleSheet(f"color: {'#475569' if is_light else '#64748b'}; font-size: 12px; font-style: italic;")
            self.recent_layout.addWidget(empty_lbl)
            self.recent_layout.addStretch(1)
            return

        for p, kind in all_recents[:6]:
            card = QFrame()
            card.setFixedSize(140, 96)
            if is_light:
                card.setStyleSheet("""
                    QFrame {
                        background: rgba(255, 255, 255, 0.92);
                        border: 1px solid rgba(0, 0, 0, 0.08);
                        border-radius: 8px;
                    }
                    QFrame:hover {
                        border-color: rgba(56, 189, 248, 0.55);
                        background: rgba(255, 255, 255, 1.0);
                    }
                """)
            else:
                card.setStyleSheet("""
                    QFrame {
                        background: rgba(30, 41, 59, 0.55);
                        border: 1px solid rgba(255, 255, 255, 0.1);
                        border-radius: 8px;
                    }
                    QFrame:hover {
                        border-color: rgba(56, 189, 248, 0.7);
                        background: rgba(30, 41, 59, 0.85);
                    }
                """)
            card_l = QVBoxLayout(card)
            card_l.setContentsMargins(6, 6, 6, 6)
            card_l.setSpacing(4)

            # Icon badge
            icon_name = "camera" if kind == "shot" else "video"
            icon_col = "#38bdf8" if kind == "shot" else "#f87171"
            icon_w = QLabel()
            icon_w.setPixmap(SvgIconHelper.pixmap(icon_name, icon_col, 20))
            icon_w.setAlignment(Qt.AlignCenter)
            card_l.addWidget(icon_w)

            # Filename truncated
            name_lbl = QLabel(p.name)
            name_lbl.setStyleSheet(f"color: {'#0f172a' if is_light else '#f1f5f9'}; font-size: 11px; font-weight: 600;")
            name_lbl.setAlignment(Qt.AlignCenter)
            card_l.addWidget(name_lbl)

            # Date
            mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%H:%M:%S")
            time_lbl = QLabel(mtime)
            time_lbl.setStyleSheet(f"color: {'#64748b' if is_light else '#94a3b8'}; font-size: 10px;")
            time_lbl.setAlignment(Qt.AlignCenter)
            card_l.addWidget(time_lbl)

            self.recent_layout.addWidget(card)

        self.recent_layout.addStretch(1)

    def retranslate_ui(self, *args, **kwargs):
        """Live retranslate without rebuilding layout (consistent with other apps)."""
        try:
            if hasattr(self, 'title_lbl'):
                self.title_lbl.setText(_("Screen Recorder"))
            if hasattr(self, 'sub_lbl'):
                self.sub_lbl.setText(_("Capture screen videos and high-quality screenshots"))
            if hasattr(self, 'btn_open_pics'):
                self.btn_open_pics.setText(_("Pictures"))
            if hasattr(self, 'btn_open_vids'):
                self.btn_open_vids.setText(_("Videos"))
            if hasattr(self, 'btn_mode_shot'):
                self.btn_mode_shot.setText(_("Screenshot"))
            if hasattr(self, 'btn_mode_rec'):
                self.btn_mode_rec.setText(_("Screen Recording"))
            if hasattr(self, 'lbl_area'):
                self.lbl_area.setText(_("Capture Area:"))
            if hasattr(self, 'radio_shot_full'):
                self.radio_shot_full.setText(_("Full Screen"))
            if hasattr(self, 'radio_shot_area'):
                self.radio_shot_area.setText(_("Selected Area (Right Click / Crop)"))
            if hasattr(self, 'lbl_delay'):
                self.lbl_delay.setText(_("Delay:"))
            if hasattr(self, 'radio_delay_0'):
                self.radio_delay_0.setText(_("None (Instant)"))
            if hasattr(self, 'radio_delay_3'):
                self.radio_delay_3.setText(_("3 seconds"))
            if hasattr(self, 'radio_delay_5'):
                self.radio_delay_5.setText(_("5 seconds"))
            if hasattr(self, 'btn_capture'):
                self.btn_capture.setText(_("Take Screenshot"))
            if hasattr(self, 'lbl_rec_mode'):
                self.lbl_rec_mode.setText(_("Recording Area:"))
            if hasattr(self, 'radio_rec_full'):
                self.radio_rec_full.setText(_("Full Screen"))
            if hasattr(self, 'radio_rec_hud'):
                self.radio_rec_hud.setText(_("Start with Top Control Bar (HUD Bar)"))
            if hasattr(self, 'lbl_fps'):
                self.lbl_fps.setText(_("Frame Rate (FPS):"))
            if hasattr(self, 'radio_fps_30'):
                self.radio_fps_30.setText(_("30 FPS (Standard)"))
            if hasattr(self, 'radio_fps_60'):
                self.radio_fps_60.setText(_("60 FPS (High Quality)"))
            if hasattr(self, 'btn_start_rec'):
                self.btn_start_rec.setText(_("Start Recording"))
            if hasattr(self, 'lbl_recent'):
                self.lbl_recent.setText(_("Recent Recordings"))
            # Window title
            try:
                win = self.window()
                if win:
                    win.setWindowTitle(_("Screen Recorder"))
            except Exception:
                pass
            # Recent list empty text will be updated on next refresh
            self._refresh_recent_list()
            self._apply_theme()
            self.update()
        except Exception:
            pass

    def _on_language_changed(self, *args, **kwargs):
        self.retranslate_ui(*args, **kwargs)


class ScsaverMainWindow(FrostedGlassMixin, QMainWindow):
    """Standalone main window for vitre-scsaver."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Screen Recorder"))
        self.setWindowIcon(QIcon(SvgIconHelper.pixmap("camera-video", "#38bdf8", 32)))
        self.resize(720, 520)

        self.content_widget = ScsaverContentWidget(self)
        self.setCentralWidget(self.content_widget)

        self._apply_theme()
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
        # Live retranslate window title on language change
        try:
            from src.vitre_shell.core.event_bus import bus as _bus
            _bus.subscribe("language_changed", self._on_language_changed)
        except Exception:
            pass
        try:
            from src.vitre_locales.core import get_default_manager as _get_lm
            _get_lm().subscribe(self._on_language_changed)
        except Exception:
            pass
        # Shared Vitre frosted backdrop.
        # No title-bar drag: this window is a frameless panel with no header,
        # and its transient modes hide it in favour of an overlay/HUD window.
        self.init_frosted_glass()

    def _on_language_changed(self, *args, **kwargs):
        try:
            self.setWindowTitle(_("Screen Recorder"))
        except Exception:
            pass
        try:
            if hasattr(self, 'content_widget') and self.content_widget:
                self.content_widget.retranslate_ui()
        except Exception:
            pass

    def _apply_theme(self):
        is_light = _is_light_mode()
        if is_light:
            self.setStyleSheet("QMainWindow { background-color: #f1f5f9; }")
        else:
            self.setStyleSheet("QMainWindow { background-color: #0b1120; }")
        try:
            if hasattr(self, 'content_widget') and self.content_widget:
                self.content_widget._apply_theme()
        except Exception:
            pass

    def _on_config_changed(self, key_path: str, value):
        if key_path.startswith("theme."):
            self._apply_theme()

    def _on_theme_changed(self, *args, **kwargs):
        self._apply_theme()


def create_scsaver_widget(theme=None) -> QWidget:
    """Factory for embedding inside Vitre desktop window manager."""
    return ScsaverContentWidget(theme=theme)
