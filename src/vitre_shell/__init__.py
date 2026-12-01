"""
Vitre Desktop Environment.

Modular desktop environment components:
- `core/`: Configuration, event bus, theme management, service bridge, i18n, blur engine.
- `components/`: Panels, dock, desktop shortcuts, notifications, quick settings, flyouts.
- `views/`: Fullscreen overlays, lock screen, greeter, boot splash, window switcher.
- `services/`: System daemon integration (audio, network, battery, bluetooth, wallpaper).
- `window_manager/`: Window management container and compositor abstractions.
"""

__version__ = "1.0.0.202612"

from src.vitre_shell.core import (
    Theme,
    ServiceBridge,
    _,
    set_language,
    get_language,
    is_rtl,
    subscribe,
    config,
    bus,
)

__all__ = [
    "__version__",
    "Theme",
    "ServiceBridge",
    "_",
    "set_language",
    "get_language",
    "is_rtl",
    "subscribe",
    "config",
    "bus",
]

