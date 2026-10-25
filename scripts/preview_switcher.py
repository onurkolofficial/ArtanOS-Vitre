"""
Interactive Preview & Test Runner for Vitre UI Alt+Tab Window Switcher.
Enables instant visual and keyboard testing on Windows and Linux without
the host OS intercepting the Alt+Tab keystroke.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame
)
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QColor, QFont, QCursor

from src.vitre_shell.core.config import config
from src.vitre_shell.core.theme import Theme
from src.vitre_shell.core.bridge import ServiceBridge
from src.vitre_shell.window_manager.manager import VitreWindowManager
from src.vitre_shell.window_manager.container import VitreWindowContainer
from src.vitre_ui import VitreWindowSwitcher, SvgIconHelper
from src.vitre_shell.main import AltTabEventFilter
from src.vitre_shell.core.i18n import _


class SwitcherPreviewHost(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ArtanOS Vitre - Alt+Tab Pencere Değiştirici Önizlemesi")
        self.resize(1280, 800)
        self.setStyleSheet("background-color: #0b1120;")

        self.theme = Theme(config)
        self.bridge = ServiceBridge()

        # Window Manager & Switcher
        self.window_manager = VitreWindowManager(self)
        self.window_switcher = VitreWindowSwitcher(self.theme, self.window_manager, self)

        # Global event filter (handles Alt+Tab, Ctrl+Tab, F6, Esc, Enter)
        self._filter = AltTabEventFilter(self)
        QApplication.instance().installEventFilter(self._filter)

        self._build_toolbar()
        self._spawn_sample_windows()

        # Auto-open switcher after 400ms for immediate feedback
        QTimer.singleShot(400, lambda: self.window_switcher.show_switcher())

    def _build_toolbar(self):
        tb = QFrame(self)
        tb.setGeometry(20, 20, 1240, 56)
        tb.setStyleSheet("""
            background: rgba(15, 23, 42, 0.88);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 14px;
        """)
        lay = QHBoxLayout(tb)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(12)

        info_lbl = QLabel("💡 <b>İçeriden Test:</b> <code>Ctrl+Tab</code>, <code>Alt+Tab</code> veya <code>F6</code> tuşlarını kullanabilirsiniz.")
        info_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        lay.addWidget(info_lbl)
        lay.addStretch()

        btn_show = QPushButton("⇥ Değiştiriciyi Aç (Ctrl+Tab)", tb)
        btn_show.setCursor(QCursor(Qt.PointingHandCursor))
        btn_show.setStyleSheet("""
            QPushButton {
                background: #0284c7;
                color: #ffffff;
                font-weight: 600;
                font-size: 11px;
                border-radius: 8px;
                padding: 6px 14px;
                border: none;
            }
            QPushButton:hover {
                background: #38bdf8;
            }
        """)
        btn_show.clicked.connect(lambda: self.window_switcher.show_switcher())
        lay.addWidget(btn_show)

        btn_clear = QPushButton("✕ Tümünü Kapat (Boş Durumu Gör)", tb)
        btn_clear.setCursor(QCursor(Qt.PointingHandCursor))
        btn_clear.setStyleSheet("""
            QPushButton {
                background: rgba(239, 68, 68, 0.15);
                color: #f87171;
                font-weight: 600;
                font-size: 11px;
                border-radius: 8px;
                padding: 6px 14px;
                border: 1px solid rgba(239, 68, 68, 0.3);
            }
            QPushButton:hover {
                background: #ef4444;
                color: #ffffff;
            }
        """)
        btn_clear.clicked.connect(self._clear_all_windows)
        lay.addWidget(btn_clear)

        btn_restore = QPushButton("➕ Örnek Pencereleri Aç", tb)
        btn_restore.setCursor(QCursor(Qt.PointingHandCursor))
        btn_restore.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 0.08);
                color: #e2e8f0;
                font-weight: 600;
                font-size: 11px;
                border-radius: 8px;
                padding: 6px 14px;
                border: 1px solid rgba(255, 255, 255, 0.15);
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.16);
            }
        """)
        btn_restore.clicked.connect(self._spawn_sample_windows)
        lay.addWidget(btn_restore)

        btn_theme = QPushButton("🌓 Temayı Değiştir (Aydınlık / Koyu)", tb)
        btn_theme.setCursor(QCursor(Qt.PointingHandCursor))
        btn_theme.setStyleSheet("""
            QPushButton {
                background: rgba(168, 85, 247, 0.18);
                color: #c084fc;
                font-weight: 600;
                font-size: 11px;
                border-radius: 8px;
                padding: 6px 14px;
                border: 1px solid rgba(168, 85, 247, 0.35);
            }
            QPushButton:hover {
                background: #a855f7;
                color: #ffffff;
            }
        """)
        btn_theme.clicked.connect(self._toggle_theme)
        lay.addWidget(btn_theme)

    def _toggle_theme(self):
        from src.vitre_ui.core.theme import VitreTheme
        new_mode = VitreTheme.toggle_mode()
        is_dark = VitreTheme.is_dark()
        self.setStyleSheet(f"background-color: {'#0b1120' if is_dark else '#e2e8f0'};")
        if hasattr(self, "window_switcher") and self.window_switcher:
            self.window_switcher.update_theme(self.theme)
        w = QWidget()
        w.setStyleSheet(f"background: {bg_color}; border-radius: 8px;")
        l = QVBoxLayout(w)
        l.setAlignment(Qt.AlignCenter)
        lbl = QLabel(text, w)
        lbl.setStyleSheet("color: #cbd5e1; font-size: 14px; font-weight: 500;")
        l.addWidget(lbl)
        return w

    def _spawn_sample_windows(self):
        # 1. Terminal Window
        self.window_manager.open_app(
            app_id="vitre-terminal",
            title="Terminal: bash",
            content_factory=lambda: self._create_mock_content("artan@artanos:~$ sudo apt update\n[OK] Paket listeleri okundu... ✓", "#050b14"),
            icon_name="terminal",
            initial_size=QSize(640, 420)
        )

        # 2. Files Window
        self.window_manager.open_app(
            app_id="vitre-files",
            title="Dosyalar - /home/artan/Belgeler",
            content_factory=lambda: self._create_mock_content("📁 Belgeler  •  📁 Resimler  •  📁 İndirilenler", "#0f172a"),
            icon_name="folder",
            initial_size=QSize(720, 460)
        )

        # 3. Settings Window
        self.window_manager.open_app(
            app_id="vitre-settings",
            title="Vitre Ayarlar",
            content_factory=lambda: self._create_mock_content("⚙️ Görünüm ve Tema  •  Pencereler ve Ekran", "#131c31"),
            icon_name="settings",
            initial_size=QSize(780, 500)
        )

    def _clear_all_windows(self):
        for c in list(self.window_manager.containers):
            c.close_window()
        self.window_switcher.show_switcher()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "window_switcher") and self.window_switcher:
            self.window_switcher.setGeometry(self.rect())


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Vitre Switcher Preview")

    host = SwitcherPreviewHost()
    host.show()

    print("=" * 66)
    print(" ArtanOS Vitre - Alt+Tab Pencere Değiştirici Önizleme Modu")
    print("=" * 66)
    print(" Windows işletim sistemi 'Alt+Tab' kombinasyonunu sistem düzeyinde")
    print(" yakaladığı için bu pencerede aşağıdaki yöntemlerle test edebilirsiniz:")
    print("")
    print("   👉 Ctrl + Tab     : Pencereler arasında geçiş yapar (Tavsiye)")
    print("   👉 F6             : Doğrudan pencere değiştiriciyi açar")
    print("   👉 Üst Butonlar   : Değiştiriciyi açar / pencereleri kapatıp boş durumu test eder")
    print("=" * 66)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
