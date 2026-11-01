# Vitre UI Core: Theme Engine & Animation System (`theme.py`)

The **Vitre UI Theme & Animation Engine** (`src.vitre_ui.core.theme` and `src.vitre_ui.animations`) provides the hardware-accelerated, acrylic frosted glass aesthetic across Artan OS. It orchestrates dynamic dark/light theme switching, GPU-cleared circular reveal transitions, reactive palette propagation, inter-process shell IPC, and system-wide synchronization.

---

## 1. Architectural Overview

```
+─────────────────────────────────────────────────────────────────────────────+
│                VitreTheme (Class-Level Singleton Theme Engine)              │
│  - mode() -> ThemeMode.DARK | ThemeMode.LIGHT                               │
│  - set_mode(mode, trigger_pos, animated, source_widget, sync_config)        │
│  - toggle_mode(trigger_pos, animated, source_widget)                         │
│  - current() / palette() -> VitrePalette                                    │
│  - subscribe(cb) / unsubscribe(cb) / theme_changed.connect(slot)            │
+─────────────────────────────────────────────────────────────────────────────+
                                       │
            ┌──────────────────────────┼──────────────────────────┐
            ▼                          ▼                          ▼
+──────────────────────+   +──────────────────────+   +──────────────────────+
│     VitrePalette     │   │ Theme Transitions    │   │ Cross-Process IPC    │
│  (Design Tokens)     │   │  (GPU Compositing)   │   │  & System Sync       │
│ - bg_base, bg_surface│   │- ThemeTransitionOver-│   │- vitre-shell.sock    │
│ - card, border       │   │  lay (Circular Wipe) │   │- config.json watcher │
│ - text_main, text_sec│   │- CompositionMode_    │   │- Arvit SSD (THEME:)  │
│ - accent, accent_glow│   │  Clear 1:1 BitBlt    │   │- GTK / Portal Sync   │
│ - radius_sm..xl      │   │- OVERLAY_PEEK Arvit  │   │- Qt6ct styling       │
+──────────────────────+   +──────────────────────+   +──────────────────────+
```

---

## 2. Design Tokens: `VitrePalette`

`VitrePalette` defines the complete set of visual design tokens for surfaces, typography, states, and geometries across dark and light modes:

### Surface & Border Tokens
* `bg_base`: Deepest canvas background (`#0c0d12` dark / `#f8fafc` light).
* `bg_surface`: Main acrylic frosted glass surface layer.
* `bg_card`: Elevated card container background.
* `card_border`: Primary border color for interactive and structural cards.
* `border`: Standard element boundary separator.
* `subtle_border`: Low-contrast hairline dividers.

### Typography & Icon Tokens
* `text_primary` / `text_main`: Highest contrast text (`#ffffff` dark / `#0f172a` light).
* `text_secondary`: Supporting metadata, descriptions, subtitles (`#94a3b8` dark / `#64748b` light).
* `text_muted`: Placeholder and disabled hints.
* `icon_color`: Default tinted icon fill color.

### Accent & Glow Tokens
* `accent`: Primary brand accent color (electric sky blue `#38bdf8` by default).
* `accent_hover`: Hover elevation state.
* `accent_pressed`: Active pressed state.
* `accent_glow`: Ambient drop shadow / glow radiance tint.

### Geometry & Metric Tokens
* `radius_sm`: Small control rounding (`8px`).
* `radius_md`: Standard element rounding (`12px`).
* `radius_lg`: Card and flyout rounding (`16px`).
* `radius_xl`: Dialog and main window container rounding (`20px`).

---

## 3. Theme Engine API Reference (`VitreTheme`)

The `VitreTheme` class operates as a global, high-performance controller:

### Reading Active State
```python
from src.vitre_ui import VitreTheme, ThemeMode

# Read current active mode enum (ThemeMode.DARK or ThemeMode.LIGHT)
current_mode = VitreTheme.mode()

# Boolean convenience checks
if VitreTheme.is_dark():
    print("Dark mode active")
if VitreTheme.is_light():
    print("Light mode active")

# Access active palette tokens
pal = VitreTheme.current()  # or VitreTheme.palette()
print("Background:", pal.bg_base)
print("Accent:", pal.accent)
```

### Changing or Toggling Themes
```python
from PySide6.QtCore import QPoint
from src.vitre_ui import VitreTheme, ThemeMode

# 1. Direct mode change with animated circular ripple
VitreTheme.set_mode(
    ThemeMode.LIGHT,
    trigger_pos=QPoint(400, 300),  # Epicenter of circular ripple
    animated=True,                 # Trigger hardware-accelerated transition
    source_widget=my_window,       # Surface to mount transition overlay
    sync_config=True               # Save to ~/.config/vitre/config.json
)

# 2. Toggle mode (Dark <-> Light)
VitreTheme.toggle_mode(trigger_pos=button.mapToGlobal(button.rect().center()))
```

### Reactive Subscriptions
```python
from src.vitre_ui import VitreTheme, VitrePalette

def on_palette_changed(palette: VitrePalette):
    print("New theme applied:", palette.mode.value)

# Subscribe to live updates
VitreTheme.subscribe(on_palette_changed)

# Unsubscribe when destroyed
VitreTheme.unsubscribe(on_palette_changed)
```

---

## 4. Hardware-Accelerated Transition System (`src.vitre_ui.animations`)

Located in [`src.vitre_ui.animations`](file:///c:/Onur/_ArtanOS_Vitre/src/vitre_ui/animations/__init__.py), the transition subsystem delivers silky-smooth 60 FPS visual reveals without Wayland surface flickering or focus disruption:

### `ThemeTransitionOverlay`
* **Mechanism:**
  1. Captures a 1:1 hardware snapshot (`parent.grab()`) of the existing desktop/window state before mutation.
  2. The parent widget updates all child widgets and colors instantaneously to the new theme.
  3. The overlay is mounted as a topmost child widget, rendering the old snapshot directly via 1:1 BitBlt (`painter.drawPixmap(0, 0, self._pixmap)`).
  4. Expanding circular mask is punched through the old snapshot using GPU `CompositionMode_Clear` (`painter.drawEllipse(...)`).
  5. An ambient luminous wavefront ring (`accent` color) tracks the boundary as it expands outwards.
  6. Easing uses `QEasingCurve.Type.OutCubic` over 320ms for instant responsiveness and zero stutter.
* **Compositor Elevation (`OVERLAY_PEEK`):**
  When running on the desktop shell, the overlay requests `push_shell_overlay("theme_transition", OVERLAY_PEEK)` in Arvit. This brings the desktop surface above client application windows without minimizing them or stealing keyboard focus. Once finished, `release_shell_overlay` automatically restores standard window stacking.

### Fallback Overlays
* **`RippleWaveOverlay`:** Used when snapshot capture is unavailable in restrictive sandboxes; generates an expanding radiant pulse ring across the display.
* **`CrossfadeOverlay`:** Smooth crossfade opacity interpolation between old and new surfaces.

---

## 5. Cross-Process IPC & Synchronization

In Artan OS, applications (`vitre_settings`, `vitre_files`, `vitre_notepad`) run as distinct Wayland client processes managed by Arvit. The theme engine coordinates cross-process visual harmony through a two-tier pipeline:

### 1. Zero-Latency Socket IPC (`vitre-shell.sock`)
When the user clicks the theme switch in **Ayarlar** (`vitre_settings`):
1. `AppearanceView` applies its local palette immediately (`animated=False`) to avoid small, clipped window boundaries.
2. It sends an IPC datagram to `vitre-shell.sock` with the global coordinate of the switch:
   ```text
   THEME:dark:450,220\n
   ```
3. `vitre_shell` receives the packet, raises the desktop surface above all windows via `OVERLAY_PEEK`, and plays the full-screen circular reveal expanding across the entire 1080p display directly from the switch in Ayarlar.

### 2. Configuration File Watcher Fallback
`ConfigManager` monitors `~/.config/vitre/config.json` using `QFileSystemWatcher` and a periodic polling timer. Any external disk modification automatically triggers `_notify_diff` and updates observers across the environment.

### 3. System-Wide Environment Synchronization (`theme_sync.py`)
Theme modifications execute asynchronous background synchronization to:
* **GTK / GNOME Portal:** Updates `gsettings set org.gnome.desktop.interface color-scheme`, `gtk-theme`, and `icon-theme`.
* **Qt6ct:** Generates color palettes and Qt styling files in `~/.config/qt6ct/`.
* **Arvit Compositor:** Transmits `THEME:<mode>\n` to `/tmp/arvit.sock` to dynamically switch server-side window decoration (SSD) titles and border colors.
