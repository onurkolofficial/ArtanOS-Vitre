import sys
import os
sys.path.insert(0, os.getcwd())
import time
from PySide6.QtWidgets import QApplication, QWidget
from src.vitre_shell.window_manager.container import VitreWindowContainer
from src.vitre_sysman.window import create_sysman_widget

app = QApplication.instance() or QApplication(sys.argv)
parent = QWidget()
container = VitreWindowContainer('vitra-sysman', 'Sistem Yöneticisi', 'cpu', parent)
w = create_sysman_widget()
container.set_content_widget(w)
container.show()
app.processEvents()
time.sleep(0.5)
app.processEvents()

print("Closing container...")
container.close_window()
print("Processing events after close...")
for i in range(10):
    app.processEvents()
    time.sleep(0.05)
print("Finished without crashing!")
