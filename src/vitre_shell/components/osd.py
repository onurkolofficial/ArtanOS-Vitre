"""
On-Screen Display (OSD) for Vitre Desktop Environment.
"""
from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QLabel, QHBoxLayout, QVBoxLayout, QFrame, QProgressBar, QApplication,
    QSlider, QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QTimer, Signal, QRect, QPoint
)
from PySide6.QtGui import (
    QColor, QFont, QPainter
)

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.qvitre.animation import WidgetAnimator
from src.vitre_shell.components.common import _rgba_to_qcolor, paint_frosted_glass

class OSD(QFrame):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("osd")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(360, 84)
        self.animator = WidgetAnimator(self)
        self.hide()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        # Üst satır: ikon + başlık + yüzde
        top = QHBoxLayout()
        top.setSpacing(10)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(24, 24)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        top.addWidget(self.icon_lbl)

        self.title_lbl = QLabel("", alignment=Qt.AlignLeft | Qt.AlignVCenter)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent;")
        top.addWidget(self.title_lbl)

        top.addStretch(1)

        self.percent_lbl = QLabel("", alignment=Qt.AlignRight | Qt.AlignVCenter)
        self.percent_lbl.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent; min-width: 44px;")
        top.addWidget(self.percent_lbl)
        root.addLayout(top)

        # Alt: progress bar (frosted slider görünümü)
        self.bar = QSlider(Qt.Horizontal)
        self.bar.setRange(0, 100)
        self.bar.setEnabled(False)  # sadece gösterim, sürüklenmez
        self.bar.setFixedHeight(10)
        # QSlider handle gizli, sadece groove + sub-page görünecek
        self.bar.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 6px;
                background: rgba(255,255,255,0.18);
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5);
                border-radius: 3px;
            }
            QSlider::add-page:horizontal {
                background: rgba(255,255,255,0.18);
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                width: 0px;
                height: 0px;
                margin: -4px 0;
                background: transparent;
                border: none;
            }
        """)
        root.addWidget(self.bar)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._hide_animated)

    def _hide_animated(self):
        end_pos = QPoint(self.x(), self.y() + 8)
        self.animator.animate_hide(end_pos=end_pos, duration=160)

    def paintEvent(self, event):
        painter = QPainter(self)
        paint_frosted_glass(self, painter, radius=self.theme.radius_lg)
        painter.end()

    def show_osd(self, data: dict):
        typ = data.get("type")
        val = int(data.get("value", 0))
        muted = data.get("muted", False)
        # Klavyeden gelen OSD — slider/panel tekerleği artık tetiklemiyor (show_osd=False)
        if typ == "volume":
            if muted or val == 0:
                icon_name = "volume_mute"
                self.title_lbl.setText(_("Volume muted"))
                self.percent_lbl.setText(_("Muted"))
            elif val < 40:
                icon_name = "volume_low"
                self.title_lbl.setText(_("Volume"))
                self.percent_lbl.setText(f"%{val}")
            else:
                icon_name = "volume_high"
                self.title_lbl.setText(_("Volume"))
                self.percent_lbl.setText(f"%{val}")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, self.theme.text, 22))
            self.bar.setValue(0 if muted else val)
        else:
            # brightness
            self.title_lbl.setText(_("Brightness"))
            self.percent_lbl.setText(f"%{val}")
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("sun", self.theme.text, 22))
            self.bar.setValue(val)

        # Tema rengine göre ikon/text güncelle
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {self.theme.text}; background: transparent;")
        self.percent_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {self.theme.text}; background: transparent; min-width: 44px;")

        desktop = self.window() or self.parentWidget()
        x = (desktop.width() - self.width()) // 2 if desktop else 100
        y = (desktop.height() - self.height() - 96) if desktop else 100
        start_pos = QPoint(x, y + 14)
        end_pos = QPoint(x, y)

        self._hide_timer.stop()
        self._hide_timer.start(1800)

        if not self.isVisible() or self.animator.is_closing:
            self.animator.animate_show(start_pos, end_pos, duration=180)
        else:
            self.move(end_pos)
            self.raise_()
            self.update()
