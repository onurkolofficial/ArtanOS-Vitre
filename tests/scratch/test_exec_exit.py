import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.main import Desktop

app = QApplication.instance() or QApplication(sys.argv)
theme = Theme(config)
bridge = ServiceBridge(poll_ms=200)

desktop = Desktop(bridge, theme)
desktop.show()

# Open embedded sysman
desktop.open_embedded_app("vitre-sysman")

# After 1.5 seconds, close sysman
def close_sysman():
    print("Closing embedded sysman...")
    for c in list(desktop.window_manager.containers):
        if c.app_id == "vitre-sysman":
            c.close_window()
    print("Embedded sysman closed. Desktop is still visible:", desktop.isVisible())

# After 2.5 seconds, close desktop (simulating user closing the desktop)
def close_desktop():
    print("Now closing Desktop window...")
    desktop.close()
    print("desktop.close() invoked.")

QTimer.singleShot(1500, close_sysman)
QTimer.singleShot(2500, close_desktop)

print("Entering app.exec()...")
code = app.exec()
print(f"app.exec() returned cleanly with code: {code}")
sys.exit(code)
