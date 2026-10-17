# Getting Started with Artan OS Vitre Development

This quickstart guide walks you through setting up your environment and building your first native desktop application for **Artan Linux** using **Vitre UI** and the **VitreApplication** lifecycle framework.

---

## 1. Prerequisites & Environment Setup

Native Vitre applications run on Python 3.10+ and PySide6 (Qt 6).

### Installing Dependencies (Debian / Ubuntu / Artan OS):
```bash
sudo apt update
sudo apt install python3 python3-pip python3-pyside6 python3-pyside6.qtsvg
```

---

## 2. Hello World: Your First Vitre Application

Create a new file named `hello_vitre.py`:

```python
# -*- coding: utf-8 -*-
import sys
from pathlib import Path
from PySide6.QtWidgets import QLabel, QVBoxLayout

# Import Vitre core framework
from src.vitre_ui import (
    VitreApplication, VitreWindow, VitreButton, VitreCard, VitreTheme
)

class HelloVitreApp(VitreApplication):
    def __init__(self):
        super().__init__(
            app_id="com.artan.hello_vitre",
            app_title="Hello Vitre",
            icon="app",
            version="1.0.0",
            single_instance=True,
            default_settings={"click_count": 0}
        )

    def on_init(self):
        print(f"[App] on_init: Initialized. Stored clicks: {self.settings.get('click_count')}")

    def create_main_window(self):
        win = VitreWindow(title=self.app_title, app_id=self.app_id, width=640, height=420)

        # Central Card Container
        card = VitreCard(win)
        layout = VitreCard.card_layout(card, margin=20, spacing=14)

        lbl_greeting = QLabel("Welcome to Artan Linux Native Desktop!", win)
        lbl_greeting.setStyleSheet("color: #ffffff; font-size: 16px; font-weight: 700;")
        layout.addWidget(lbl_greeting)

        self.lbl_counter = QLabel(f"Button clicks: {self.settings.get('click_count')}", win)
        self.lbl_counter.setStyleSheet("color: #38bdf8; font-size: 13px;")
        layout.addWidget(self.lbl_counter)

        btn = VitreButton("Click Me!", variant="accent", parent=win)
        btn.clicked.connect(self._on_button_clicked)
        layout.addWidget(btn)

        layout.addStretch()
        win.set_content_widget(card)
        return win

    def _on_button_clicked(self):
        count = self.settings.get("click_count", 0) + 1
        self.settings.set("click_count", count)
        self.lbl_counter.setText(f"Button clicks: {count}")

    def on_start(self):
        print("[App] on_start: Main window displayed and event loop active.")

if __name__ == "__main__":
    sys.exit(HelloVitreApp().run())
```

### Running Your Application:
```bash
python hello_vitre.py
```

Try running `python hello_vitre.py` a second time while it is already open. Thanks to `SingleInstanceGuard`, the second command automatically forwards arguments to the primary window and brings it to the front!

---

## 3. Exploring the Vitre Demo App (`vitre_demoapp`)

We provide a complete reference application showcasing every UI component and lifecycle hook:

```bash
# Launch the Showcase application
python src/vitre_demoapp/main.py

# CLI Arguments test
python src/vitre_demoapp/main.py --help
python src/vitre_demoapp/main.py --theme light
```

Inspect `src/vitre_demoapp/` to see how tabs, alerts, notifications, search fields, and persistent settings are assembled.

---

## 4. Running the Test Suite

Before committing any application changes, execute the automated test suites:

```bash
# Run VitreApplication lifecycle test suite
python -m unittest tests/test_vitre_app_lifecycle.py

# Run Vitre UI core component test suite
python -m unittest tests/test_vitre_ui_core.py
```

---

## 5. Desktop Integration (.desktop file)

To integrate your application into the Vitre Shell application launcher:

Create `/usr/share/applications/<app_id>.desktop`:
```ini
[Desktop Entry]
Name=Hello Vitre
Comment=My First Native Artan Linux Application
Exec=python3 /opt/my_app/main.py %F
Icon=app
Terminal=false
Type=Application
Categories=Utility;
StartupWMClass=com.artan.hello_vitre
```
