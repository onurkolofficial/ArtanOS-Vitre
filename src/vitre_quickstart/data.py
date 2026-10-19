# -*- coding: utf-8 -*-
"""
vitre-quickstart - Structured System Guide & Help Data
Provides rich metadata for desktop tours, native applications,
keyboard shortcuts, customization tips, and diagnostics.
"""

from typing import List, Dict, Any
from src.vitre_shell.core.i18n import _


def get_nav_categories() -> List[Dict[str, Any]]:
    """Sidebar navigation categories."""
    return [
        {
            "id": "welcome",
            "title": _("Welcome"),
            "icon": "rocket",
        },
        {
            "id": "tour",
            "title": _("Desktop Tour"),
            "icon": "compass",
        },
        {
            "id": "apps",
            "title": _("Applications"),
            "icon": "store",
        },
        {
            "id": "shortcuts",
            "title": _("Keyboard Shortcuts"),
            "icon": "keyboard",
        },
        {
            "id": "customization",
            "title": _("Customization & Tips"),
            "icon": "palette",
        },
        {
            "id": "faq",
            "title": _("FAQ & Diagnostics"),
            "icon": "help",
        },
    ]


def get_native_apps() -> List[Dict[str, Any]]:
    """List of all native Vitre ecosystem applications."""
    return [
        {
            "id": "vitre-settings",
            "cmd": "vitre-settings",
            "icon": "settings",
            "name": _("Vitre Settings"),
            "category": _("System"),
            "description": _("Comprehensive native control center for displays, Wi-Fi, audio, Bluetooth, power profiles, and accounts."),
            "features": [
                _("PipeWire Audio Volume & Device Selection"),
                _("NetworkManager Wi-Fi & Ethernet Manager"),
                _("Multi-monitor Resolution & Scaling Canvas"),
                _("Live Dynamic Dark & Light Theme Switcher"),
            ],
            "shortcut": "Meta+I",
        },
        {
            "id": "vitre-files",
            "cmd": "vitre-files",
            "icon": "folder",
            "name": _("Vitre Files"),
            "category": _("Utilities"),
            "description": _("Fast, frosted-glass file manager with places sidebar, breadcrumbs, search filtering, and tabbed navigation."),
            "features": [
                _("Places sidebar (Home, Desktop, Downloads, Documents)"),
                _("Grid, list, and details file view modes"),
                _("Integrated breadcrumbs path bar and search"),
                _("Drag-and-drop operations with trash bin support"),
            ],
            "shortcut": "Meta+E",
        },
        {
            "id": "vitre-terminal",
            "cmd": "vitre-terminal",
            "icon": "terminal",
            "name": _("Vitre Terminal"),
            "category": _("Utilities"),
            "description": _("Advanced tabbed and split-pane terminal emulator with ANSI TrueColor, acrylic glass themes, and fast PTY."),
            "features": [
                _("Multi-tab and horizontal/vertical split panes"),
                _("8 curated TrueColor palettes and custom fonts"),
                _("Search in buffer, instant paste, and copy"),
                _("ArtanFetch and Neofetch system info integration"),
            ],
            "shortcut": "Ctrl+Alt+T",
        },
        {
            "id": "vitre-store",
            "cmd": "vitre-store",
            "icon": "store",
            "name": _("Vitre Store"),
            "category": _("Utilities"),
            "description": _("Curated app center and package manager with 7 software categories, screenshot showcases, and one-click APT installer."),
            "features": [
                _("Curated showcase of featured applications"),
                _("7 software categories with live search index"),
                _("One-click install, remove, and system updates"),
                _("Safe background package management"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-mail",
            "cmd": "vitre-mail",
            "icon": "mail" if "mail" in ["mail"] else "documents",
            "name": _("Vitre Mail"),
            "category": _("Network"),
            "description": _("Modern native email client supporting Outlook, Gmail, Hotmail, Exchange, and IMAP/SMTP accounts in a 3-pane layout."),
            "features": [
                _("Outlook, Gmail, Hotmail & Custom IMAP/SMTP"),
                _("Rich composer with attachments and formatting"),
                _("System tray notification and unread badge pill"),
                _("Offline storage and fast full-text search"),
            ],
            "shortcut": "Ctrl+N (" + _("Compose") + ")",
        },
        {
            "id": "vitre-sysman",
            "cmd": "vitre-sysman",
            "icon": "sysman",
            "name": _("Vitre System Manager"),
            "category": _("System"),
            "description": _("Live CPU, RAM, and disk resource monitor with interactive task manager, system services control, and autostart manager."),
            "features": [
                _("Live CPU, Memory & Swap load charts"),
                _("Process table with filter, search, and end-task"),
                _("Systemd services management (start, stop, restart)"),
                _("Desktop autostart application switcher"),
            ],
            "shortcut": "Ctrl+Shift+Esc",
        },
        {
            "id": "vitre-diskman",
            "cmd": "vitre-diskman",
            "icon": "harddrive",
            "name": _("Vitre Disk Manager"),
            "category": _("System"),
            "description": _("Advanced storage partition manager supporting ext4, NTFS, FAT32, Btrfs, and bootable live USB image flasher."),
            "features": [
                _("Disk drive partition map and filesystem table"),
                _("Format, resize, delete, and create partitions"),
                _("Mount and unmount external USB drives"),
                _("Bootable USB image flasher (DD Hybrid streaming)"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-screcorder",
            "cmd": "vitre-screcorder",
            "icon": "record",
            "name": _("Vitre Screen Recorder"),
            "category": _("Multimedia"),
            "description": _("Native screen recorder and screenshot tool supporting full-screen, regional snip, HUD floating bar, and shortcut triggers."),
            "features": [
                _("Full-screen and regional capture modes"),
                _("High-FPS screen video recording with audio"),
                _("Floating top HUD control bar with timer"),
                _("Instant snip shortcuts (Print, Shift+Print)"),
            ],
            "shortcut": "Print / Shift+Print",
        },
        {
            "id": "vitre-drivers",
            "cmd": "vitre-drivers",
            "icon": "cpu" if "cpu" in ["cpu"] else "settings",
            "name": _("Vitre Drivers"),
            "category": _("System"),
            "description": _("Hardware driver manager for graphics cards (NVIDIA, AMD, Intel), Wi-Fi adapters, and proprietary hardware firmwares."),
            "features": [
                _("Automatic hardware device detection"),
                _("Proprietary NVIDIA and open-source driver switcher"),
                _("Wi-Fi and Bluetooth firmware installer"),
                _("One-click installation and verification"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-notepad",
            "cmd": "vitre-notepad",
            "icon": "file_text",
            "name": _("Vitre Notepad"),
            "category": _("Utilities"),
            "description": _("Lightweight, distraction-free text editor with syntax highlighting, line numbers, word wrap, and document statistics."),
            "features": [
                _("Clean frameless acrylic glass writing canvas"),
                _("Syntax highlighting for Python, Shell, JSON, Markdown"),
                _("Line numbers, search & replace, and word wrap"),
                _("Word, character, and line counters in status bar"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-calculator",
            "cmd": "vitre-calculator",
            "icon": "calculator",
            "name": _("Vitre Calculator"),
            "category": _("Utilities"),
            "description": _("Standard and Scientific calculator suite with calculation history tape, memory operations, trigonometry, and powers."),
            "features": [
                _("Standard simple mode and Scientific advanced mode"),
                _("Calculation tape with instant recall history"),
                _("Memory storage buttons (MC, MR, M+, M-, MS)"),
                _("Keyboard numpad input and clear error handling"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-clock",
            "cmd": "vitre-clock",
            "icon": "alarm",
            "name": _("Vitre Clock"),
            "category": _("Utilities"),
            "description": _("All-in-one World Clock, Multiple Alarms, precision Stopwatch with lap records, and versatile countdown Timer."),
            "features": [
                _("World Clock with searchable global timezone cities"),
                _("Multiple configurable alarms with snooze"),
                _("Precision stopwatch with lap time splits"),
                _("Customizable countdown timer with chime alert"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-camera",
            "cmd": "vitre-camera",
            "icon": "camera",
            "name": _("Vitre Camera"),
            "category": _("Multimedia"),
            "description": _("Native webcam viewfinder with photo capture, video recording, composition grid, self-timer, and device selector."),
            "features": [
                _("Live hardware-accelerated video viewfinder"),
                _("High-resolution photo snapshot with self-timer"),
                _("Video recording with real-time duration counter"),
                _("Camera hardware device and resolution selection"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-photos",
            "cmd": "vitre-photos",
            "icon": "image",
            "name": _("Vitre Photos"),
            "category": _("Multimedia"),
            "description": _("Hardware-accelerated photo viewer with album gallery, smooth zoom, rotation, image metadata, and fullscreen slideshow."),
            "features": [
                _("Fast image thumbnail grid gallery"),
                _("Smooth mouse-wheel zoom and 90° rotation"),
                _("EXIF metadata inspector and file details"),
                _("Fullscreen presentation slideshow mode"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-videos",
            "cmd": "vitre-videos",
            "icon": "camera-video",
            "name": _("Vitre Videos"),
            "category": _("Multimedia"),
            "description": _("Modern media player supporting MP4, MKV, WebM, AVI, and audio formats with sleek floating playback controls."),
            "features": [
                _("Hardware-accelerated smooth video playback"),
                _("Floating player controls with seek bar and volume"),
                _("Playlist sidebar and recently played media"),
                _("Fullscreen borderless immersive viewing"),
            ],
            "shortcut": None,
        },
        {
            "id": "vitre-debinstaller",
            "cmd": "vitre-debinstaller",
            "icon": "archive",
            "name": _("Vitre Deb Installer"),
            "category": _("System"),
            "description": _("Graphical standalone Debian package (.deb) installer with dependency resolution, package inspection, and verification."),
            "features": [
                _("Double-click .deb file graphical installation"),
                _("Dependency inspection and APT resolution"),
                _("Package details, version, and architecture preview"),
                _("Real-time progress log during package setup"),
            ],
            "shortcut": None,
        },
    ]


def get_keyboard_shortcuts() -> List[Dict[str, Any]]:
    """List of system and desktop keyboard shortcuts."""
    return [
        {
            "category": _("General"),
            "keys": ["Super / Win", _("or"), "Super + Space"],
            "action": _("Open Application Launcher (Start Menu)"),
            "desc": _("Quickly search and launch any installed application or tool."),
        },
        {
            "category": _("General"),
            "keys": ["Ctrl + Alt + T"],
            "action": _("Launch Vitre Terminal"),
            "desc": _("Instantly opens a new terminal window at your home directory."),
        },
        {
            "category": _("General"),
            "keys": ["Super + I"],
            "action": _("Launch Vitre Settings"),
            "desc": _("Opens the system control center for displays, sound, network, and theme."),
        },
        {
            "category": _("General"),
            "keys": ["Super + L"],
            "action": _("Lock Screen"),
            "desc": _("Locks current desktop session with secure acrylic frosted glass lock screen."),
        },
        {
            "category": _("Windows"),
            "keys": ["Alt + Tab", _("or"), "Alt + Shift + Tab"],
            "action": _("Switch Between Windows"),
            "desc": _("Interactive 3D glass card switcher displaying live application previews."),
        },
        {
            "category": _("Windows"),
            "keys": ["Alt + F4"],
            "action": _("Close Active Window"),
            "desc": _("Closes the currently focused application window safely."),
        },
        {
            "category": _("Windows"),
            "keys": ["Super + D"],
            "action": _("Show Desktop"),
            "desc": _("Minimizes or restores all open windows to reveal the desktop."),
        },
        {
            "category": _("Workspaces"),
            "keys": ["Super + 1", "2", "3", "4"],
            "action": _("Switch to Workspace 1 - 4"),
            "desc": _("Jumps directly to the specified virtual desktop workspace."),
        },
        {
            "category": _("Workspaces"),
            "keys": ["Super + Shift + 1", "2", "3", "4"],
            "action": _("Move Active Window to Workspace"),
            "desc": _("Sends the focused window to the selected virtual workspace."),
        },
        {
            "category": _("Workspaces"),
            "keys": ["Ctrl + Alt + Left / Right"],
            "action": _("Previous / Next Workspace"),
            "desc": _("Cycles through virtual workspaces sequentially with sliding effect."),
        },
        {
            "category": _("Capture"),
            "keys": ["PrintScreen"],
            "action": _("Take Full Screenshot"),
            "desc": _("Captures entire screen and saves instantly to Pictures/Screenshots."),
        },
        {
            "category": _("Capture"),
            "keys": ["Shift + PrintScreen"],
            "action": _("Take Area Snip Screenshot"),
            "desc": _("Opens interactive crosshair to select and snip a custom rectangular area."),
        },
        {
            "category": _("Capture"),
            "keys": ["Ctrl + PrintScreen"],
            "action": _("Start Screen Video Recording"),
            "desc": _("Launches Vitre Screen Recorder HUD to record desktop video."),
        },
        {
            "category": _("Audio & Brightness"),
            "keys": ["Volume Up / Down / Mute"],
            "action": _("Control Sound Volume"),
            "desc": _("Adjusts audio volume with sleek on-screen OSD toast pill."),
        },
        {
            "category": _("Audio & Brightness"),
            "keys": ["Brightness Up / Down"],
            "action": _("Control Display Brightness"),
            "desc": _("Adjusts hardware backlight brightness with animated OSD pill."),
        },
    ]


def get_desktop_tour_topics() -> List[Dict[str, Any]]:
    """Desktop tour interactive chapters."""
    return [
        {
            "id": "panel",
            "title": _("Top & Bottom Panels (Taskbar)"),
            "subtitle": _("Central control hub for status pills, clock, notifications, and dock"),
            "content": _(
                "Vitre DE features a unified acrylic glass panel. The top panel provides "
                "quick access to the application launcher, workspaces indicator, live clock, "
                "calendar dropdown, network pill, audio volume slider, battery indicator, and system tray. "
                "Running applications appear as glowing frosted tabs with live previews."
            ),
            "tips": [
                _("Click the Clock to open the interactive Calendar and event flyout."),
                _("Click the Network or Volume pill to open the Quick Settings control center."),
                _("Hover over any active window badge in the panel to inspect its title."),
            ],
        },
        {
            "id": "launcher",
            "title": _("Application Launcher (Super Menu)"),
            "subtitle": _("Instant search and categorized software catalog"),
            "content": _(
                "Press the Super (Windows) key or click the Artan logo on the top left "
                "to open the launcher. Start typing immediately to filter through your installed applications, "
                "system settings, and command tools. Applications are neatly grouped into "
                "Development, Office, Multimedia, Graphics, Network, Utilities, and System."
            ),
            "tips": [
                _("Press Super and start typing the app name to launch in under a second."),
                _("Right-click an app icon to pin it directly to the Desktop shortcuts."),
                _("Use Esc or click outside the launcher flyout to dismiss it smoothly."),
            ],
        },
        {
            "id": "quick_settings",
            "title": _("Quick Settings Control Center"),
            "subtitle": _("One-click toggle for Wi-Fi, Audio, Bluetooth, Night Light, and Power"),
            "content": _(
                "Click on the top-right status pill cluster to open Quick Settings. "
                "From here you can toggle Wi-Fi connections, adjust audio master volume and microphone, "
                "pair Bluetooth peripherals, turn on Night Light (blue light filter), toggle Dark/Light mode, "
                "and switch between Performance, Balanced, and Power Saver hardware profiles."
            ),
            "tips": [
                _("Quickly switch between audio output devices (Headphones vs Speakers) with one click."),
                _("Toggle Night Light in the evening to reduce eye strain."),
                _("Access full settings directly by clicking the gear icon inside Quick Settings."),
            ],
        },
        {
            "id": "workspaces",
            "title": _("Virtual Workspaces & Multitasking"),
            "subtitle": _("Organize your projects across multiple virtual desktop canvases"),
            "content": _(
                "Keep your work clean and organized by dividing tasks across 4 virtual workspaces. "
                "For example, keep code in Workspace 1, research and web in Workspace 2, "
                "and communication apps in Workspace 3. Switch seamlessly using Super+1..4 "
                "or swipe with Ctrl+Alt+Left/Right."
            ),
            "tips": [
                _("Press Super+Shift+Number to throw any focused window to another workspace."),
                _("Use the workspace pill on the panel to preview which desktops have open windows."),
                _("Move between workspaces with Ctrl+Alt+Arrow keys."),
            ],
        },
        {
            "id": "window_management",
            "title": _("Window Manager & Alt+Tab Switcher"),
            "subtitle": _("Fluid window physics, acrylic borders, and 3D card switcher"),
            "content": _(
                "Vitre features an integrated native window manager with real-time blur shaders, "
                "frameless acrylic titlebars, snap corners, and buttery-smooth Alt+Tab window switcher. "
                "In VirtualBox and QEMU virtual machines, Vitre automatically tracks your window size "
                "without requiring manual xrandr scripts."
            ),
            "tips": [
                _("Press Alt+Tab to cycle through active windows with glowing card previews."),
                _("Press Super+D anytime to peek at the clean desktop wallpaper."),
                _("Drag windows to the screen edges to snap side-by-side."),
            ],
        },
    ]


def get_faqs() -> List[Dict[str, Any]]:
    """Frequently Asked Questions and troubleshooting solutions."""
    return [
        {
            "q": _("How do I install new applications and software on Artan Linux?"),
            "a": _(
                "You have three simple options:\n"
                "1. **Vitre Store**: Open the Store app, browse categories, and click 'Install'.\n"
                "2. **Terminal (APT)**: Open terminal (Ctrl+Alt+T) and run: `sudo apt install <package>`\n"
                "3. **Debian Package (.deb)**: Download any .deb file and double-click it to open Vitre Deb Installer."
            ),
            "cmd": "sudo apt update && sudo apt install <package-name>",
        },
        {
            "q": _("How do I configure hardware graphics drivers (NVIDIA / AMD / Intel)?"),
            "a": _(
                "Artan Linux includes the native **Vitre Drivers** tool. Open it from the Launcher or Settings. "
                "It automatically identifies your GPU hardware and recommends the optimal proprietary NVIDIA driver "
                "or open-source Mesa drivers with one-click installation."
            ),
            "cmd": "vitre-drivers",
        },
        {
            "q": _("How do I update my entire Artan Linux system to the latest versions?"),
            "a": _(
                "You can check for updates in Vitre Settings -> Updates, or run the standard Debian command "
                "in Vitre Terminal: `sudo apt update && sudo apt full-upgrade -y`."
            ),
            "cmd": "sudo apt update && sudo apt full-upgrade -y",
        },
        {
            "q": _("How can I customize themes, wallpapers, and glass blur effects?"),
            "a": _(
                "Open Vitre Settings (Meta+I) and select the **Appearance** category. "
                "You can choose between Dark and Light mode, pick curated Artan wallpapers, "
                "and choose custom accent colors (Sky Blue, Emerald, Violet, Amber, Rose)."
            ),
            "cmd": "vitre-settings",
        },
        {
            "q": _("How do I check system performance and hardware specifications?"),
            "a": _(
                "Open **Vitre System Manager** (`vitre-sysman`) for live CPU/RAM charts and task management. "
                "Or open Vitre Terminal (Ctrl+Alt+T) and run `artanfetch` to view a beautiful ASCII logo with system specs."
            ),
            "cmd": "artanfetch",
        },
    ]


def get_diagnostic_commands() -> List[Dict[str, str]]:
    """Helpful terminal commands for diagnosis."""
    return [
        {"title": _("System Information & Kernel"), "cmd": "uname -a"},
        {"title": _("Artan OS Neofetch Banner"), "cmd": "artanfetch"},
        {"title": _("Memory & RAM Usage"), "cmd": "free -h"},
        {"title": _("Disk Storage Usage"), "cmd": "df -h -x tmpfs -x devtmpfs"},
        {"title": _("Network IP & Interfaces"), "cmd": "ip -brief address"},
        {"title": _("System Services Status"), "cmd": "systemctl status --failed"},
        {"title": _("Update Package Catalog"), "cmd": "sudo apt update"},
    ]
