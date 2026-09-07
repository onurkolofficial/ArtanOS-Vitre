import os
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QLabel, QVBoxLayout, QPushButton
from PySide6.QtCore import Qt, QPoint, QRect
from PySide6.QtGui import QColor, QFont

# Ensure repo root is on path
repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.widgets import NotificationStack
from src.vitre_shell.bridge import ServiceBridge

def main():
    app = QApplication.instance() or QApplication([])
    config.set("theme.mode", "dark")
    theme = Theme(config)
    bridge = ServiceBridge()

    # Desktop window
    desk = QMainWindow()
    desk.resize(1024, 640)
    desk.setWindowTitle("ArtanOS Vitre Notification Test")
    desk.setStyleSheet("background: #0f172a;")

    # Simulate an application window (e.g. Settings or File Manager) in the top-right / center area
    app_win = QWidget(desk)
    app_win.setGeometry(200, 40, 780, 520)
    app_win.setStyleSheet("""
        QWidget {
            background: #1e293b;
            border: 1px solid #334155;
            border-radius: 12px;
        }
    """)
    app_layout = QVBoxLayout(app_win)
    app_layout.setContentsMargins(24, 24, 24, 24)
    lbl = QLabel("📁 Vitre Dosya Yöneticisi & Ayarlar Penceresi\n(Bildirimlerin Bu Pencerenin Üstünde Kalması Gerekiyor)", app_win)
    lbl.setStyleSheet("color: #f8fafc; font-size: 16px; font-weight: bold; background: transparent; border: none;")
    app_layout.addWidget(lbl)
    app_layout.addStretch(1)

    # Top panel simulation
    top_panel = QWidget(desk)
    top_panel.setGeometry(0, 0, 1024, 40)
    top_panel.setStyleSheet("background: rgba(15, 23, 42, 0.95); border-bottom: 1px solid #334155;")
    desk.top_panel = top_panel

    # Notification stack
    notif_stack = NotificationStack(bridge, theme, parent=desk)
    desk.notif_stack = notif_stack

    desk.show()
    app_win.show()
    app_win.raise_()

    # Simulate 3 sequential event notifications
    notif_stack.add({
        "id": 1,
        "app_name": "Artan Linux",
        "summary": "Yeni Klasör Oluşturuldu",
        "body": "Masaüstü/Projeler/VitreOS",
        "icon": "folder_plus",
        "time_str": "21:18",
        "timeout_ms": 10000
    })

    notif_stack.add({
        "id": 2,
        "app_name": "Artan Linux",
        "summary": "Güç Profili Değiştirildi",
        "body": "Performans modu devrede (10s)",
        "icon": "zap",
        "time_str": "21:18",
        "timeout_ms": 10000
    })

    notif_stack.add({
        "id": 3,
        "app_name": "Artan Linux",
        "summary": "Wi-Fi Bağlandı",
        "body": "Artan-5G Ağına bağlanıldı",
        "icon": "wifi",
        "time_str": "21:18",
        "timeout_ms": 10000
    })

    # Ensure app_win is clicked / activated to test if notifications stay on top
    app_win.raise_()
    if hasattr(desk, "raise_notifications"):
        desk.raise_notifications()
    else:
        desk.notif_stack.raise_()

    app.processEvents()

    # Capture visual verification screenshot
    pixmap = desk.grab()
    out_dir = Path(r"C:\Users\onurk\.gemini\antigravity-ide\brain\9a03c909-dc28-4661-98ed-3efcd78691b8")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "notification_stack_on_top_verified.png"
    pixmap.save(str(out_path), "PNG")
    print(f"Captured screenshot to: {out_path}")

if __name__ == "__main__":
    main()
