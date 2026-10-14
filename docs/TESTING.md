# 🧪 Artan Linux & Vitre DE Testing Strategy & Guide

This document outlines the testing architecture, automated unit tests, hardware service mock strategies, and quality assurance processes for Artan Linux and Vitre DE.

[🇹🇷 Türkçe sürüm](TESTING.tr.md)

---

## Table of Contents

- [1. Testing Philosophy & Architecture](#1-testing-philosophy--architecture)
- [2. Automated Unit Test Suite (889 Tests)](#2-automated-unit-test-suite)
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
│  2. Automated Python Unit Tests (889 Tests in 86 files)     │
│     ├── In-shell Window Manager and Geometry Tests          │
│     ├── Top-Level App Lifecycle (launch / bind / drive)     │
│     ├── Modular Applications (Settings, Terminal, Files...) │
│     ├── Hardware Service and D-Bus Abstraction Tests        │
│     ├── PAM Authentication and Session Lock Tests           │
│     ├── GRUB2 and Plymouth Theme Asset Validation           │
│     ├── Debian Packaging (.deb) Structure Verification      │
├─────────────────────────────────────────────────────────────┤
│  3. Interactive and Virtual Machine Testing                 │
│     ├── Development Preview Mode (make preview)             │
│     ├── QEMU Virtual Machine ISO Testing (make qemu-uefi)   │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Automated Unit Test Suite

The test suite validates all 18 native applications, shell architecture, the top-level app lifecycle, Arvit compositor, services, bootloaders, and Debian packaging in under 2 minutes:

```bash
# Run complete test suite with memory-optimized runner:
make test
# or:
python3 scripts/run_tests.py
# or using unittest directly:
python3 -m unittest discover -s tests -v
```

---

## 3. Test Module Breakdown

| Test File | Target Subsystem | Key Verifications |
| :--- | :--- | :--- |
| **`test_window_manager.py`** | `VitreWindowManager` | Z-ordering, active focus, dual/single panel maximize geometry, 2D drag-scrolling, edge resizing, dock minimize/restore |
| **`test_toplevel_apps.py`** | `services/toplevel_apps.py` | App registry completeness (every in-tree app is registered), id/exec-string normalization, `entry_point()` resolution, `/proc` running detection, `is_running()`; asserts the embedded path is only reachable for foreign apps |
| **`test_window_switcher.py`** | Alt+Tab overlay | Merging of compositor-reported `ExternalWindowItem` entries with in-shell `VitreWindowContainer` windows |
| **`test_widgets.py`** | `vitre_shell/widgets.py` | Top/Bottom panels, BrandButton (`artan`), Dock zoom, QuickTiles, StatusPill, Flyouts, OSD overlays, `SvgIconHelper` |
| **`test_settings.py`** | `vitre_settings/` | 11 Category views, Display canvas, live theme switching, blur slider, audio controls, user settings, Turkish translation parity |
| **`test_terminal.py`** | `vitre_terminal/` | ANSI VT100 parser, cursor position, SGR styles, screen buffer, tab bar, pane splitter, 8 themes |
| **`test_files.py`** | `vitre_files/` | Places sidebar, breadcrumb bar, grid/list view switching, MIME icons, path resolution |
| **`test_store.py`** | `vitre_store/` | 7 Category catalogs, search indexing, asynchronous APT package manager, store cards |
| **`test_sysman.py`** | `vitre_sysman/` | Live CPU/RAM monitoring, process enumeration, service manager, autostart control |
| **`test_archive.py`** | `vitre_archive/` | ZIP, TAR, 7Z, RAR extract, ISO images, AES password dialogs, QProgressDialog, context menu integration |
| **`test_debinstaller.py`** | `vitre_debinstaller/` | Debian package (.deb) parsing, control metadata, dependency trees, status resolution, version comparison |
| **`test_quickstart_app.py`**| `vitre_quickstart/` | Desktop tour, welcome wizard, 16 native apps launcher, help center |
| **`test_calculator_app.py`**| `vitre_calculator/` | Standard and Scientific calculation engines, history tape, trigonometry, powers |
| **`test_clock.py`** | `vitre_clock/` | World Clock with timezone search, multiple alarms with snooze, precision stopwatch, countdown timer |
| **`test_camera.py`** | `vitre_camera/` | Camera viewfinder, photo capture, video recording, composition grid, camera switching |
| **`test_mail_app.py`** | `vitre_mail/` | Outlook, Gmail, IMAP/SMTP, 3-pane layout, compose dialog, attachments |
| **`test_notepad_app.py`** | `vitre_notepad/` | Rich text formatting, Markdown live preview, word statistics, typography |
| **`test_photos_app.py`** | `vitre_photos/` | Sub-pixel zoom viewer, filmstrip, slideshow, EXIF inspection, cropping, filters |
| **`test_videos_app.py`** | `vitre_videos/` | Hardware-accelerated media playback, multi-track audio & subtitles, playlists |
| **`test_diskman.py`** | `vitre_diskman/` | Partitioning, formatting (ext4, NTFS, FAT32, Btrfs), mount management, USB flasher |
| **`test_drivers_i18n.py`** | `vitre_drivers/` | Hardware driver installation, categorized GPU views, live telemetry |
| **`test_screcorder_launch.py`**| `vitre_screcorder/` | Screen recorder HUD bar, area selection, screenshot capture |
| **`test_vitre_locales.py`** | `vitre_locales/` | 36-language GNU gettext catalogs, fallback hierarchy, dynamic retranslation |
| **`test_auth_and_lock.py`** | `auth_service.py` & Lock | PAM `libpam.so.0` authentication, user enumeration, password change, `LockScreenOverlay`, `UsersView` |
| **`test_services.py`** | Core Services | ServiceBridge lifecycle, event bus pub/sub, service imports |
| **`test_services_and_settings.py`** | Hardware Layer | Audio, Network, Battery, Bluetooth, Brightness, Wallpaper, and SystemInfo singletons |
| **`test_boot_splash.py`** | Plymouth Animation | `artan.plymouth`, `artan.script` syntax, 36 spinner frames, `BootSplashScreen` widget rendering |
| **`test_grub.py`** | GRUB2 Theme & IDs | 9-slice glass slices, circular vector icons, `artan-theme.cfg`, unified BIOS/UEFI `grub.cfg`, `/etc/os-release` |
| **`test_build.py`** | Debian Packaging | `scripts/build_deb.py`, 21 `.deb` package outputs, tar/ar archive validity, control fields |
| **`test_arvit.py`** | Arvit Compositor (static) | 80 static checks: wlroots 0.18 C API, blur pipeline, animations, frame budgets, security hardening, multi-GPU |

---

## 4. Running Automated Tests

### Run Full Test Suite

```bash
# Using Makefile (memory-optimized runner)
make test

# Or using fast test runner script:
python3 scripts/run_tests.py

# Or using unittest directly:
python3 -m unittest discover -s tests -v
```

### Run Specific Test Modules

```bash
# Test Native Applications:
python3 -m unittest tests/test_archive.py tests/test_debinstaller.py tests/test_quickstart_app.py -v

# Test Core Shell & Window Manager:
python3 -m unittest tests/test_window_manager.py tests/test_widgets.py -v

# Test Arvit Compositor:
python3 -m unittest tests/test_arvit.py -v

# Test Settings & Localization:
python3 -m unittest tests/test_settings.py tests/test_vitre_locales.py -v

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

`tests/test_build.py` automatically builds and validates all 21 Debian packages:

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
| **Theme Toggle** | Click Dark/Light button in Quick Settings | All shell panels, dock, flyouts, and in-shell sub-windows update HSL tokens instantly |
| **App Launch** | Open Settings, Terminal, Files, and Store from the dock | Each app starts as its own process and maps a compositor toplevel; the dock shows a running indicator |
| **Title-Bar Drag** | Drag an app window by its title bar | The app sends `BEGINMOVE` and the compositor moves the surface smoothly |
| **Window Focus** | Click between two app windows | Compositor raises the clicked window; the taskbar follows the focused app |
| **Minimize / Restore** | Minimize an app from the taskbar, then click its dock icon | Window hides, then returns to the front (a second click minimizes again) |
| **Dock Zoom** | Hover cursor over dock icons | Icons scale with smooth parabolic zoom animation |
| **Dock Preview** | Hover a running app icon (live ISO) | Live thumbnail is fetched over `THUMB:` and the preview popup opens above the applications, which stay where they are |
| **Unpinned App Icon** | Launch an app that is not pinned to the dock, then close it | Its icon appears with a running dot while open and disappears when it closes. The same happens for a foreign (X11) application such as the network manager |
| **Shell Menus Above Apps** | With an app maximized, open the clock, quick settings and the launcher | The applications are hidden, the desktop blurs, and the menu is readable; closing it restores every window |
| **Alt+Tab Above Apps** | Press Alt+Tab while an app has focus | The switcher is drawn on top of the application, thumbnails included, and releasing Alt focuses the chosen window |
| **Frosted Backdrop While Dragging** | Drag an app window by its title bar (live ISO) | The blurred backdrop follows the window as one piece; no half-repainted or torn region |
| **Frosted Focus Ring** | Click between two app windows | The focused window gets the accent border and the wider shadow, the other one the thin neutral border |
| **Live Backdrop** | Change the wallpaper in Settings with an app window open | That window's frosted backdrop switches to the new wallpaper within a second, without interacting with it |
| **Wallpaper From Settings** | Change the wallpaper in the Settings app | The desktop switches to it without a restart |
| **Window Resizing** | Drag a window edge or corner | Compositor-side resize with real-time content reflow |
| **App Search** | Open App Launcher and type query | App list filters instantaneously with highlighted results |
| **Lock Screen** | Trigger lock via session menu or Super+L | Frosted glass overlay displays; authenticates user via password |
| **Alt+Tab Ownership** | Press Alt+Tab with windows open (live ISO) | Vitre switcher overlay opens and lists app toplevels; no foreign selector appears |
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
