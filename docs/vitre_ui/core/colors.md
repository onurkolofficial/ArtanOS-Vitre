# Vitre UI Core: Color System & Tokens (`colors.py`)

The **Color System** (`src.vitre_ui.core.colors`) provides semantic color tokens, format conversions (Hex, RGB, RGBA, HSL), and theme-aware color calculation utilities.

---

## 1. The `Colors` Class

The `Colors` class provides static semantic constants and conversion utilities:

### Semantic Functional Palettes:
- **Primary / Brand**: `BLUE_500` (`#3b82f6`), `INDIGO_500` (`#6366f1`), `CYAN_500` (`#06b6d4`)
- **Success**: `EMERALD_500` (`#10b981`), `GREEN_500` (`#22c55e`)
- **Warning**: `AMBER_500` (`#f59e0b`), `ORANGE_500` (`#f97316`)
- **Danger / Destructive**: `ROSE_500` (`#f43f5e`), `RED_500` (`#ef4444`)
- **Neutral / Surface**: `SLATE_900` (`#0f172a`) down to `SLATE_50` (`#f8fafc`)

---

## 2. Utility Methods

### Converting to `QColor`:
```python
from src.vitre_ui import Colors
from PySide6.QtGui import QColor

# Converts Hex or CSS string to QColor
qc: QColor = Colors.to_qcolor("#3b82f6")
qc_with_alpha: QColor = Colors.to_qcolor("#3b82f6", alpha=0.5)
```

### Applying Alpha Translucency (`with_alpha`):
Creates RGBA CSS strings with precise opacity:
```python
# Returns "rgba(59, 130, 246, 0.35)"
acrylic_border = Colors.with_alpha("#3b82f6", 0.35)
```

### Lightening & Darkening:
Dynamically adjusts perceptual lightness while preserving hue:
```python
hover_color = Colors.lighten("#3b82f6", percent=10)
pressed_color = Colors.darken("#3b82f6", percent=15)
```
