# 🧪 LinOS Testing Strategy & Guide

This document covers the LinOS desktop environment testing strategy, existing unit tests, manual verification steps, and guidelines for writing new tests.

[🇹🇷 Türkçe sürüm](TESTING.tr.md)

---

## Table of Contents

- [Test Architecture](#test-architecture)
- [Live UI Testing & Preview](#live-ui-testing--preview)
- [Running Unit Tests](#running-unit-tests)
- [Current Test Coverage](#current-test-coverage)
- [Manual UI Verification Checklist](#manual-ui-verification-checklist)
- [Package Build Verification](#package-build-verification)
- [Writing New Tests](#writing-new-tests)

---

## Test Architecture

The LinOS testing infrastructure consists of two main layers:

```
┌────────────────────────────────┐
│   Manual UI Verification       │  ← Desktop testing in browser
│   (Functional / Visual)        │
├────────────────────────────────┤
│   Automated Unit Tests         │  ← Python unittest
│   (Services / Core)            │
├────────────────────────────────┤
│   Package Build Verification   │  ← build_deb.py output checks
└────────────────────────────────┘
```

| Layer | Tool | Scope |
| :--- | :--- | :--- |
| **Live UI Testing** | Node.js / Browser | Live desktop testing, shortcuts, apps, themes |
| **Unit Tests** | Python `unittest` | Core modules and system services |
| **Manual UI** | Browser + DevTools | Desktop UI, window management, applications |
| **Package Build** | `scripts/build_deb.py` | .deb package integrity and file structure |

---

## Live UI Testing & Preview

You can test the entire LinOS Desktop user interface locally using two methods:

### Method 1: Node.js Preview Server (Recommended)

Run the following command from the project root directory:

```bash
npm start
```
*or directly with Node.js:*
```bash
node scripts/preview.js
```

This will:
1. Start a local static HTTP server at `http://localhost:8080`
2. Automatically launch your default web browser to display the LinOS Desktop
3. Enable live testing of wallpapers, dark/light themes, App Launcher, Store, Terminal, Settings, and window management
4. To stop the server, press `Ctrl + C` in the terminal

### Method 2: Direct File Opening (No Server Required)

You can also open the HTML file directly in any modern browser:

- Double-click or drag-and-drop `src/linos_shell/ui/index.html` into your browser.
- *Or open via PowerShell:*
  ```powershell
  Start-Process "src\linos_shell\ui\index.html"
  ```


---

## Running Automated Unit Tests

### Run All Tests

```bash
# From project root
make test
# Or using unittest directly:
python3 -m unittest discover -s tests -v
```

### Running Individual Test Suites

```bash
python3 -m unittest tests.test_grub -v                    # GRUB theme & Bootloaders
python3 -m unittest tests.test_store -v                   # LinOS Store
python3 -m unittest tests.test_files -v                   # LinOS Files
python3 -m unittest tests.test_window_manager -v          # Window Manager
python3 -m unittest tests.test_terminal -v                # LinOS Terminal
python3 -m unittest tests.test_services_and_settings -v  # Hardware Services
python3 -m unittest tests.test_services -v               # Core Services
python3 -m unittest tests.test_build -v                  # Debian Packaging Integrity
```

### Test Scope (46 Unit Tests)

| Test Module | Test Count | Description |
| :--- | :---: | :--- |
| `test_grub` | 6 | GRUB2 theme, 9-slice acrylic assets, unified bootloaders, `/etc/os-release` |
| `test_store` | 4 | Store catalog, categories, search engine, detail views, package manager |
| `test_files` | 6 | File operations (copy/cut/paste), sidebar, breadcrumbs, search/sort |
| `test_window_manager` | 8 | Embedded window manager, active focus, Z-Ordering, minimize/maximize, dock toggle |
| `test_terminal` | 7 | ANSI VT100 parser, multi-tabs, split panes, 8 color themes |
| `test_services_and_settings` | 8 | Audio, battery, bluetooth, brightness, network, wallpaper, system info |
| `test_services` | 4 | Config loader, module imports, main shell entrypoint |
| `test_build` | 3 | 5 Debian package builds, sources, and control metadata |
| **Total** | **46** | **All tests passing 100%** |

### Expected Output

```
test_config_load (tests.test_services.TestLinOS) ... ok
test_imports (tests.test_services.TestLinOS) ... ok
test_system_info (tests.test_services.TestLinOS) ... ok
----------------------------------------------------------------------
Ran 3 tests in 0.045s
OK
```

---

## Current Test Coverage

### `tests/test_services.py`

| Test Name | Description |
| :--- | :--- |
| `test_imports` | Verifies all core and service modules can be imported successfully |
| `test_config_load` | Verifies `config.json` is loaded and theme settings can be read |
| `test_system_info` | Checks that `system_info_service.get_stats()` output contains `os_name` and `kernel` fields |

### Covered Modules

```
src/linos_shell/core/
  ├── config.py           ✅ import + get() test
  └── event_bus.py        ✅ import test

src/linos_shell/services/
  ├── audio.py            ✅ import test
  ├── network.py          ✅ import test
  ├── bluetooth.py        ✅ import test
  ├── battery.py          ✅ import test
  ├── brightness.py       ✅ import test
  ├── notifications.py    ✅ import test
  ├── apps_manager.py     ✅ import + apps list test
  ├── system_info.py      ✅ import + get_stats() test
  ├── wallpaper_service.py ✅ import + wallpapers list test
  ├── package_manager.py  ✅ import test
  └── session.py          ✅ import test
```

---

## Manual UI Verification

UI tests are currently performed manually. The following checklists should be used.

### Desktop Shell

- [ ] Desktop wallpaper loads correctly
- [ ] Bottom panel (dock) is visible and functional
- [ ] Top panel is visible in dual panel mode
- [ ] Clock and date display correctly
- [ ] Battery, Wi-Fi, and volume icons are visible
- [ ] Dark / Light theme toggle works instantly
- [ ] Desktop shortcuts can be dragged
- [ ] Right-click context menu opens

### Window Management

- [ ] Windows can be dragged
- [ ] Windows can be resized from all 4 corners and 4 edges
- [ ] Minimize / Maximize / Close buttons work
- [ ] Z-ordering is correct when multiple windows are open

### Application Launcher

- [ ] Opens via panel menu button
- [ ] Fullscreen mode works
- [ ] Search filters applications
- [ ] Icon size (Small / Medium / Large) changes in both panel and fullscreen modes
- [ ] Alphabetical grouping (A, B, C…) works

### Terminal Application

- [ ] Clicking the console area focuses the input
- [ ] Commands work: `help`, `neofetch`, `ls`, `clear`, `store`
- [ ] Text selection with mouse works
- [ ] `Ctrl+C` copies selected text (shows `^C` when nothing is selected)
- [ ] `Ctrl+V` paste works
- [ ] Settings button is visible in the window header

### Store Application

- [ ] Discover page loads, hero banner is visible
- [ ] Categories tab works and filtering is functional
- [ ] Application search works
- [ ] App install simulation completes successfully
- [ ] Installed app shows "Open" button
- [ ] Uninstall button works
- [ ] Updates tab "Update All" works with progress bar
- [ ] App detail page opens and back navigation works

### Settings Application

- [ ] Home page category cards are visible
- [ ] Appearance: Theme toggle and blur toggle work
- [ ] Appearance: Wallpaper picker grid displays correctly
- [ ] Desktop: Panel mode switching works
- [ ] Desktop: Bottom bar size (Full / Fit) works
- [ ] Desktop: Floating panel toggle works
- [ ] Settings search function works

### File Manager

- [ ] Sidebar shows favorites
- [ ] File and folder grid renders correctly

### System Monitor

- [ ] CPU, RAM, and Storage cards are visible
- [ ] Process table lists correctly

---

## Package Build Verification

To verify the correctness of `.deb` package builds:

```bash
# Method 1: Automated build and integrity verification test (Recommended)
python3 -m unittest tests.test_build -v    # or: make test-build / npm run test:build

# Method 2: Manual build
python3 scripts/build_deb.py

# Check that every package exists (Linux / WSL)
ls -la dist/*.deb

# In Windows PowerShell:
Get-ChildItem dist\*.deb

# Inspect package contents (on Linux / WSL)
dpkg-deb -c dist/linos-desktop_1.0.0-1_all.deb
dpkg-deb -I dist/linos-web-browser_1.0.0-1_all.deb
dpkg-deb -I dist/linos-driver-manager_1.0.0-1_all.deb
```

### Expected Package List

After building, the `dist/` directory should contain 10 packages:

| File | Expected |
| :--- | :--- |
| `linos-desktop_1.0.0-1_all.deb` | ✅ Largest package (source + wallpapers + shell) |
| `linos-terminal_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-settings_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-store_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-files_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-sysmon_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-calculator_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-text-editor_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-web-browser_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |
| `linos-driver-manager_1.0.0-1_all.deb` | ✅ Small package (bin + desktop) |

---

## Writing New Tests

### Directory Structure

New test files are added to the `tests/` directory:

```
tests/
├── test_services.py       # Existing service tests
├── test_config.py         # Configuration tests (new)
├── test_event_bus.py      # Event bus tests (new)
└── test_build.py          # Package build tests (new)
```

### Test Writing Rules

1. **File name**: Must start with `test_` prefix
2. **Class name**: Must extend `unittest.TestCase`
3. **Method name**: Must start with `test_` prefix
4. **Imports**: Don't forget to add the project root to `sys.path`

### Example: A New Service Test

```python
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

class TestEventBus(unittest.TestCase):
    def test_subscribe_and_emit(self):
        from src.linos_shell.core.event_bus import bus

        received = []
        bus.subscribe("test_event", lambda data: received.append(data))
        bus.emit("test_event", {"key": "value"})

        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["key"], "value")

    def test_multiple_subscribers(self):
        from src.linos_shell.core.event_bus import bus

        count = {"n": 0}
        bus.subscribe("multi_test", lambda _: count.update(n=count["n"]+1))
        bus.subscribe("multi_test", lambda _: count.update(n=count["n"]+1))
        bus.emit("multi_test", {})

        self.assertEqual(count["n"], 2)

if __name__ == "__main__":
    unittest.main()
```

### Suggested Future Tests

| Test Area | File | Description |
| :--- | :--- | :--- |
| Config load/save | `test_config.py` | JSON reading, writing, default values |
| Event Bus pub/sub | `test_event_bus.py` | Subscribe, emit, multiple listeners |
| Wallpaper service | `test_wallpaper.py` | File scanning, valid extension checks |
| Package build | `tests/test_build.py` | 10/10 Debian package integrity verification |
| Apps Manager | `test_apps.py` | .desktop file indexing |
| Live ISO Verification | `scripts/run_qemu.sh` | QEMU Live ISO boot & Calamares installer test |

---

## 🖥️ Live ISO Testing with QEMU

Test the boot flow, Wayland compositor startup, and Calamares installer in QEMU:

```bash
# On Linux / WSL2:
./scripts/run_qemu.sh          # Standard KVM-accelerated test
./scripts/run_qemu.sh --disk   # With 20GB test disk for Calamares installation
./scripts/run_qemu.sh --uefi   # UEFI boot mode test

# On Windows (PowerShell):
.\scripts\run_qemu.ps1 -CreateDisk
```
