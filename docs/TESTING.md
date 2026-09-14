# 🧪 Artan Linux & Vitre DE Testing Strategy & Guide

This document outlines the testing architecture, automated unit tests, hardware service mock strategies, and quality assurance processes for Artan Linux and Vitre DE.

[🇹🇷 Türkçe sürüm](TESTING.tr.md)

---

## Table of Contents

- [1. Testing Philosophy & Architecture](#1-testing-philosophy--architecture)
- [2. Automated Unit Test Suite (108 Tests)](#2-automated-unit-test-suite-108-tests)
- [3. Test Module Breakdown](#3-test-module-breakdown)
- [4. Running Automated Tests](#4-running-automated-tests)
- [5. Hardware Service Mocking & Fallback Layer](#5-hardware-service-mocking--fallback-layer)
- [6. Package Build & Integrity Verification](#6-package-build--integrity-verification)
- [7. Manual UI Verification Checklist](#7-manual-ui-verification-checklist)
- [8. Writing New Unit Tests](#8-writing-new-unit-tests)
- [9. Performance Probing (`perf_probe.py`)](#9-performance-probing-perf_probepy)

---

## 1. Testing Philosophy & Architecture

The Vitre Desktop Environment is designed to be **100% testable without requiring a running display server or live Linux hardware**. 

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Vitre DE Test Framework                  │
├─────────────────────────────────────────────────────────────┤
│  1. PySide6 Offscreen Headless Testing                      │
│     (QApplication with offscreen platform plugin)           │
├─────────────────────────────────────────────────────────────┤
│  2. Automated Python Unit Tests (108 Tests)                 │
│     ├── Core Window Manager & Geometry Tests                │
│     ├── Modular Applications (Settings, Terminal, Files…)   │
│     ├── Hardware Service & D-Bus Abstraction Tests         │
│     ├── PAM Authentication & Session Lock Tests             │
│     ├── GRUB2 & Plymouth Theme Asset Validation             │
│     └── Debian Packaging (.deb) Structure Verification      │
├─────────────────────────────────────────────────────────────┤
│  3. Interactive & Virtual Machine Testing                   │
│     ├── Development Preview Mode (make preview)             │
│     └── QEMU Virtual Machine ISO Testing (make qemu-uefi)   │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Automated Unit Test Suite (108 Tests)

The test suite consists of **108 automated unit tests** that validate all subsystems in under 2 minutes:

```bash
python3 -m unittest discover -s tests -v
# Ran 108 tests in ~110s -> OK
```

---

## 3. Test Module Breakdown

| Test File | Tests | Target Subsystem | Key Verifications |
| :--- | :---: | :--- | :--- |
| **`test_window_manager.py`** | 10 | `VitreWindowManager` | Z-ordering, active focus, dual/single panel maximize geometry, 2D drag-scrolling, edge resizing, dock minimize/restore |
| **`test_widgets.py`** | 20 | `vitre_shell/widgets.py` | Top/Bottom panels, BrandButton (`artan`), Dock zoom, QuickTiles, StatusPill, Flyouts, OSD overlays, `SvgIconHelper` |
| **`test_settings.py`** | 16 | `vitre_settings/` | 11 Category views, Display canvas, live theme switching, blur slider, audio controls, user settings |
| **`test_terminal.py`** | 7 | `vitre_terminal/` | ANSI VT100 parser, cursor position, SGR styles, screen buffer, tab bar, pane splitter, 8 themes |
| **`test_files.py`** | 7 | `vitre_files/` | Places sidebar, breadcrumb bar, grid/list view switching, MIME icons, path resolution |
| **`test_store.py`** | 4 | `vitre_store/` | 7 Category catalogs, search indexing, asynchronous APT package manager, store cards |
| **`test_auth_and_lock.py`** | 10 | `auth_service.py` & Lock | PAM `libpam.so.0` authentication, user enumeration, password change, `LockScreenOverlay`, `UsersView` |
| **`test_services.py`** | 3 | Core Services | ServiceBridge lifecycle, event bus pub/sub, service imports |
| **`test_services_and_settings.py`** | 7 | Hardware Layer | Audio, Network, Battery, Bluetooth, Brightness, Wallpaper, and SystemInfo singletons |
| **`test_boot_splash.py`** | 4 | Plymouth Animation | `artan.plymouth`, `artan.script` syntax, 36 spinner frames, `BootSplashScreen` widget rendering |
| **`test_grub.py`** | 7 | GRUB2 Theme & IDs | 9-slice glass slices, circular vector icons, `artan-theme.cfg`, unified BIOS/UEFI `grub.cfg`, `/etc/os-release` |
| **`test_build.py`** | 13 | Debian Packaging | `scripts/build_deb.py`, 7 `.deb` package outputs, tar/ar archive validity, `debian/control` fields |
| **`test_arvit.py`** | 18 | Arvit Compositor (static) | wlroots 0.18 API surface, no compositor Alt+Tab grab, no forced mode, session order, non-fatal ISO hook, Xwayland, scale/hotplug, lock/idle, crash accounting, protocol header generation |

---

## 4. Running Automated Tests

### Run Full Test Suite

```bash
# Using Makefile
make test

# Or using unittest runner directly:
python3 -m unittest discover -s tests -v
```

### Run Specific Test Modules

```bash
# Test Window Manager & Shell Widgets:
python3 -m unittest tests/test_window_manager.py tests/test_widgets.py -v

# Test Modular Apps:
python3 -m unittest tests/test_settings.py tests/test_terminal.py tests/test_files.py tests/test_store.py -v

# Test Auth, Services & Hardware:
python3 -m unittest tests/test_auth_and_lock.py tests/test_services_and_settings.py -v

# Test GRUB, Plymouth & Debian Packaging:
python3 -m unittest tests/test_grub.py tests/test_boot_splash.py tests/test_build.py -v
```

---

## 5. Hardware Service Mocking & Fallback Layer

When running tests or developing on non-Linux platforms (Windows/macOS or CI servers), the hardware services automatically activate safe mock fallbacks:

- **AudioService**: Mocks sink volume (0-100%) and mute toggle when `wpctl` or PipeWire daemon is not running.
- **NetworkService**: Provides virtual Wi-Fi access points and simulated Ethernet status when `NetworkManager` is unavailable.
- **BatteryService**: Simulates a 95% charged battery with AC power attached if UPower D-Bus is unreachable.
- **AuthService**: Safely verifies mock test credentials (`artan`, `1234`, `admin`) when `libpam.so.0` is not loaded.

---

## 6. Package Build & Integrity Verification

`tests/test_build.py` automatically builds and validates all 7 Debian packages:

```bash
python3 -m unittest tests.test_build -v
```

Verifications include:
1. **Archive Headers**: Verifies Debian binary `2.0` package format and `debian-binary`, `control.tar.gz`, `data.tar.xz` member files.
2. **Control Files**: Checks `Package`, `Version`, `Architecture`, `Maintainer`, `Depends`, and `Description` metadata.
3. **Data Hierarchy**: Confirms that executables are placed in `/usr/bin/`, desktop files in `/usr/share/applications/`, and core libraries in `/usr/lib/artan/`.

---

## 7. Manual UI Verification Checklist

When reviewing UI changes in development preview mode (`make preview`):

| Area | Action | Expected Result |
| :--- | :--- | :--- |
| **Theme Toggle** | Click Dark/Light button in Quick Settings | All panels, dock, flyouts, and active windows update HSL tokens instantly |
| **Window Host** | Open Settings, Terminal, Files, and Store | Windows open as acrylic glass containers with active focus switching |
| **Window Resizing** | Drag any of the 8 border handles | Window resizes smoothly with real-time content reflow |
| **Dock Zoom** | Hover cursor over dock icons | Icons scale with smooth parabolic zoom animation |
| **App Search** | Open App Launcher and type query | App list filters instantaneously with highlighted results |
| **Lock Screen** | Trigger lock via session menu or Super+L | Frosted glass overlay displays; authenticates user via password |
| **Alt+Tab Ownership** | Press Alt+Tab with windows open (live ISO) | Vitre switcher overlay opens; no foreign selector appears |
| **VM Resolution** | Resize the VirtualBox/QEMU window | Desktop follows the window size with no panning or cut-off areas |
| **Animation Smoothness** | Open flyouts, drag windows, open Alt+Tab | Slides and drags stay fluid; blur look unchanged (VM skips opacity fades only) |

---

## 8. Writing New Unit Tests

New test cases should inherit from `unittest.TestCase` and follow the established offscreen pattern:

```python
import unittest
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

class TestMyFeature(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Initialize headless offscreen QApplication instance
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_component_behavior(self):
        from src.vitre_shell.theme import Theme
        from src.vitre_shell.core.config import config
        
        theme = Theme(config)
        self.assertIsNotNone(theme.accent)
        self.assertTrue(theme.accent.startswith("#"))

if __name__ == "__main__":
    unittest.main()
```

---

## 9. Performance Probing (`perf_probe.py`)

`scripts/perf_probe.py` verifies the Faz 0 / Faz 1 optimizations without requiring PySide6 or a display server — run it before/after performance changes:

```bash
python3 scripts/perf_probe.py
# Faz0 aktif: EVET
# Faz1 aktif: EVET

# Machine-readable output for before/after comparison:
python3 scripts/perf_probe.py --json
```

Checks include:

| Check | What it proves |
| :--- | :--- |
| `system_info_cold_ms` / `warm_ms` / `cached` | Static system-info cache works (warm `get_stats()` ≈ 0ms) |
| `bridge_fast_poll_ms` / `bridge_slow_poll_ms` / `split_poll` | Split polling is active (1s light / 3s heavy) |
| `blur_working_max_dim` / `blur_passes` | Capped blur working resolution is configured |
| `noise_tile_cache`, `blur_debounce` | Pre-tiled noise + debounced blur regeneration present |
| `icon_cache`, `snapshot_diff`, `widget_state_guards`, `anim_low_end` | Faz 1 guards and low-end animation mode present |

Service `refresh()` timings (`audio` / `network` / `battery`) are also measured so regressions in the hot path show up immediately.
