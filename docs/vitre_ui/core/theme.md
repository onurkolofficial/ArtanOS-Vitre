# Vitre UI Core: Theme & Material System (`theme.py`)

The **Theme & Material System** (`src.vitre_ui.core.theme`) powers the acrylic frosted glass aesthetic across Artan Linux. It manages dynamic Dark/Light modes, accent glow shaders, palette synchronization, and live theme change signals.

---

## 1. Core Classes & Entities

```
+--------------------------------------------------------------------+
|                VitreTheme (Singleton Global Theme Manager)         |
|  - mode: ThemeMode.DARK | ThemeMode.LIGHT                          |
|  - current: VitrePalette                                           |
|  - theme_changed: Signal(VitrePalette)                             |
+--------------------------------------------------------------------+
                                   │
                                   ▼
+--------------------------------------------------------------------+
|               VitrePalette (Immutable Surface Color Tokens)       |
|  - bg, surface, card, border, text_primary, text_secondary         |
|  - accent, accent_hover, accent_pressed, accent_glow               |
|  - acrylic_blur_radius, acrylic_noise_opacity, corner_radius       |
+--------------------------------------------------------------------+
```

### 1. `ThemeMode`
- `ThemeMode.DARK`: Deep acrylic dark mode (`#0c0d12` base background).
- `ThemeMode.LIGHT`: Crisp luminous frosted glass light mode (`#f8fafc` base background).

### 2. `VitrePalette`
A typed container defining all UI surface tokens:
- **Surfaces**: `bg`, `surface`, `card`, `card_border`, `border`, `subtle_border`
- **Text**: `text_primary`, `text_secondary`, `text_muted`, `text_disabled`
- **Accent**: `accent` (default electric blue/cyan), `accent_hover`, `accent_pressed`, `accent_glow`
- **Material Constants**: `acrylic_blur_radius` (16–24px), `acrylic_noise_opacity` (0.03), `corner_radius` (10–12px)

---

## 2. Using the Global Theme Manager

Vitre UI exports a default singleton instance `theme`:

```python
from src.vitre_ui import theme, ThemeMode

# 1. Read active properties
print("Active mode:", theme.mode)
print("Primary background:", theme.bg)
print("Active accent color:", theme.accent)

# 2. Toggle mode
theme.set_mode(ThemeMode.DARK)
theme.toggle_mode()

# 3. Customize accent color
theme.set_accent("#3b82f6")  # Vibrant blue
```

---

## 3. Live Theme Synchronization

Components can subscribe to theme updates to re-render without restarting the application:

```python
from PySide6.QtWidgets import QWidget
from src.vitre_ui import theme, VitrePalette

class CustomCard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Connect to live theme updates:
        theme.theme_changed.connect(self.on_theme_changed)
        self.apply_theme(theme.current)

    def on_theme_changed(self, palette: VitrePalette):
        self.apply_theme(palette)

    def apply_theme(self, palette: VitrePalette):
        self.setStyleSheet(f"""
            CustomCard {{
                background-color: {palette.card};
                border: 1px solid {palette.border};
                border-radius: {palette.corner_radius}px;
            }}
        """)
```
