import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.vitre_shell.core.config import config
from src.vitre_shell.theme import Theme
from src.vitre_shell.bridge import ServiceBridge
from src.vitre_shell.main import Desktop

app = QApplication.instance() or QApplication(sys.argv)
theme = Theme(config)
bridge = ServiceBridge()

desktop = Desktop(bridge, theme)
desktop.resize(1280, 800)
desktop.show()
app.processEvents()

desktop.open_embedded_app("vitre-store")
app.processEvents()

container = desktop.window_manager.containers[-1]
pm = container.grab()
pm.save("tests/embedded_store.png")
print("Saved embedded store container preview to tests/embedded_store.png")

im = pm.toImage()
print("Container size:", im.width(), im.height())
# Check pixels in titlebar, sidebar, and content
print("Titlebar (200, 20):", QColor(im.pixel(200, 20)).getRgb())
print("Sidebar (100, 150):", QColor(im.pixel(100, 150)).getRgb())
print("Content (400, 150):", QColor(im.pixel(400, 150)).getRgb())
print("Content (500, 350):", QColor(im.pixel(500, 350)).getRgb())
