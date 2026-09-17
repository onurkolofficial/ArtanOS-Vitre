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

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_scsaver.capturer import (
    get_screenshot_dir, list_recent_screenshots, screenshot_engine
)
from src.vitre_scsaver.hud_bar import ScsaverHudBar
from src.vitre_scsaver.overlay import AreaSelectionOverlay
from src.vitre_scsaver.recorder import (
    get_video_records_dir, list_recent_videos, recording_engine
)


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
        if self.isChecked():
            bg = "rgba(56, 189, 248, 0.22)"
            border = "rgba(56, 189, 248, 0.85)"
            col = "#38bdf8"
            fw = "700"
        else:
            bg = "rgba(255, 255, 255, 0.05)"
            border = "rgba(255, 255, 255, 0.12)"
            col = "#94a3b8"
            fw = "500"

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
                background-color: rgba(56, 189, 248, 0.15);
                color: #e2e8f0;
            }}
        """)


class ScsaverContentWidget(QWidget):
    """
    Main contents widget for the Screen Recorder / Screenshot app.
    Embeddable in VitreWindowContainer.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("scsaverContent")
        self.hud_bar: Optional[ScsaverHudBar] = None
        self.area_overlay: Optional[AreaSelectionOverlay] = None

        self._init_ui()
        self._refresh_recent_list()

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
        title_lbl = QLabel(_("Ekran Kaydedici"))
        title_lbl.setStyleSheet("font-size: 18px; font-weight: 700; color: #ffffff; font-family: 'Inter', sans-serif;")
        sub_lbl = QLabel(_("Ekran videosu ve yüksek kaliteli ekran görüntüsü alma aracı"))
        sub_lbl.setStyleSheet("font-size: 12px; color: #94a3b8; font-family: 'Inter', sans-serif;")
        title_vbox.addWidget(title_lbl)
        title_vbox.addWidget(sub_lbl)
        header.addLayout(title_vbox, 1)

        # Quick directory opening buttons
        btn_open_pics = QPushButton(_("Resimler"))
        btn_open_pics.setIcon(QIcon(SvgIconHelper.pixmap("folder", "#94a3b8", 14)))
        btn_open_pics.setCursor(Qt.PointingHandCursor)
        btn_open_pics.setStyleSheet(self._action_btn_style())
        btn_open_pics.clicked.connect(lambda: self._open_folder(get_screenshot_dir()))
        header.addWidget(btn_open_pics)

        btn_open_vids = QPushButton(_("Videolar"))
        btn_open_vids.setIcon(QIcon(SvgIconHelper.pixmap("video", "#94a3b8", 14)))
        btn_open_vids.setCursor(Qt.PointingHandCursor)
        btn_open_vids.setStyleSheet(self._action_btn_style())
        btn_open_vids.clicked.connect(lambda: self._open_folder(get_video_records_dir()))
        header.addWidget(btn_open_vids)

        root.addLayout(header)

        # 2. Mode Selector: Segmented Button Bar
        mode_box = QHBoxLayout()
        mode_box.setSpacing(10)

        self.btn_mode_shot = SegmentedButton(_("Ekran Görüntüsü"), "camera", self)
        self.btn_mode_shot.setChecked(True)
        self.btn_mode_rec = SegmentedButton(_("Ekran Kaydı"), "record", self)

        self.btn_group = QButtonGroup(self)
        self.btn_group.addButton(self.btn_mode_shot)
        self.btn_group.addButton(self.btn_mode_rec)

        mode_box.addWidget(self.btn_mode_shot, 1)
        mode_box.addWidget(self.btn_mode_rec, 1)
        root.addLayout(mode_box)

        # 3. Stacked Options Container
        self.cards_frame = QFrame()
        self.cards_frame.setObjectName("optionsCard")
        self.cards_frame.setStyleSheet("""
            QFrame#optionsCard {
                background: rgba(15, 23, 42, 0.65);
                border: 1px solid rgba(56, 189, 248, 0.35);
                border-radius: 12px;
            }
        """)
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
        lbl_area = QLabel(_("Yakalama Alanı:"))
        lbl_area.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_shot_full = QRadioButton(_("Tam Ekran"))
        self.radio_shot_full.setChecked(True)
        self.radio_shot_full.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_shot_area = QRadioButton(_("Seçili Alan (Sağ Tık / Kırpma)"))
        self.radio_shot_area.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_area.addWidget(lbl_area)
        row_area.addSpacing(12)
        row_area.addWidget(self.radio_shot_full)
        row_area.addWidget(self.radio_shot_area)
        row_area.addStretch(1)
        shot_layout.addLayout(row_area)

        # Delay option
        row_delay = QHBoxLayout()
        lbl_delay = QLabel(_("Gecikme:"))
        lbl_delay.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_delay_0 = QRadioButton(_("Yok (Anında)"))
        self.radio_delay_0.setChecked(True)
        self.radio_delay_0.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_delay_3 = QRadioButton(_("3 Saniye"))
        self.radio_delay_3.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_delay_5 = QRadioButton(_("5 Saniye"))
        self.radio_delay_5.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_delay.addWidget(lbl_delay)
        row_delay.addSpacing(12)
        row_delay.addWidget(self.radio_delay_0)
        row_delay.addWidget(self.radio_delay_3)
        row_delay.addWidget(self.radio_delay_5)
        row_delay.addStretch(1)
        shot_layout.addLayout(row_delay)

        # Big Action Button
        self.btn_capture = QPushButton(_("Ekran Görüntüsü Al"))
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
        lbl_rec_mode = QLabel(_("Kayıt Alanı:"))
        lbl_rec_mode.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_rec_full = QRadioButton(_("Tam Ekran"))
        self.radio_rec_full.setChecked(True)
        self.radio_rec_full.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_rec_hud = QRadioButton(_("Üst Kontrol Çubuğu ile Başlat (HUD Bar)"))
        self.radio_rec_hud.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_rec_area.addWidget(lbl_rec_mode)
        row_rec_area.addSpacing(12)
        row_rec_area.addWidget(self.radio_rec_full)
        row_rec_area.addWidget(self.radio_rec_hud)
        row_rec_area.addStretch(1)
        rec_layout.addLayout(row_rec_area)

        row_fps = QHBoxLayout()
        lbl_fps = QLabel(_("Kare Hızı (FPS):"))
        lbl_fps.setStyleSheet("font-weight: 600; color: #cbd5e1; font-size: 13px;")
        self.radio_fps_30 = QRadioButton(_("30 FPS (Standart)"))
        self.radio_fps_30.setChecked(True)
        self.radio_fps_30.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        self.radio_fps_60 = QRadioButton(_("60 FPS (Yüksek Kalite)"))
        self.radio_fps_60.setStyleSheet("color: #f1f5f9; font-size: 12.5px;")
        row_fps.addWidget(lbl_fps)
        row_fps.addSpacing(12)
        row_fps.addWidget(self.radio_fps_30)
        row_fps.addWidget(self.radio_fps_60)
        row_fps.addStretch(1)
        rec_layout.addLayout(row_fps)

        self.btn_start_rec = QPushButton(_("Kaydı Başlat"))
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
        lbl_recent = QLabel(_("Son Kayıtlar"))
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

    def _action_btn_style(self) -> str:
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

        if not all_recents:
            empty_lbl = QLabel(_("Henüz bir kayıt veya ekran görüntüsü alınmadı"))
            empty_lbl.setStyleSheet("color: #64748b; font-size: 12px; font-style: italic;")
            self.recent_layout.addWidget(empty_lbl)
            self.recent_layout.addStretch(1)
            return

        for p, kind in all_recents[:6]:
            card = QFrame()
            card.setFixedSize(140, 96)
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
            name_lbl.setStyleSheet("color: #f1f5f9; font-size: 11px; font-weight: 600;")
            name_lbl.setAlignment(Qt.AlignCenter)
            card_l.addWidget(name_lbl)

            # Date
            mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%H:%M:%S")
            time_lbl = QLabel(mtime)
            time_lbl.setStyleSheet("color: #94a3b8; font-size: 10px;")
            time_lbl.setAlignment(Qt.AlignCenter)
            card_l.addWidget(time_lbl)

            self.recent_layout.addWidget(card)

        self.recent_layout.addStretch(1)


class ScsaverMainWindow(QMainWindow):
    """Standalone main window for vitre-scsaver."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_("Ekran Kaydedici"))
        self.setWindowIcon(QIcon(SvgIconHelper.pixmap("camera-video", "#38bdf8", 32)))
        self.resize(720, 520)

        self.content_widget = ScsaverContentWidget(self)
        self.setCentralWidget(self.content_widget)

        self.setStyleSheet("""
            QMainWindow {
                background-color: #0b1120;
            }
        """)


def create_scsaver_widget() -> QWidget:
    """Factory for embedding inside Vitre desktop window manager."""
    return ScsaverContentWidget()
