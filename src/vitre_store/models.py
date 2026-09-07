"""
Vitre Store - Application & Catalog Data Models
Curated Linux applications library with rich metadata, categories, and search indices.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from src.vitre_shell.i18n import _


class StoreCategory(Enum):
    DISCOVER = "discover"
    DEVELOPMENT = "development"
    GRAPHICS = "graphics"
    PRODUCTIVITY = "productivity"
    INTERNET = "internet"
    GAMING = "gaming"
    AUDIO_VIDEO = "audio_video"
    UTILITIES = "utilities"
    INSTALLED = "installed"
    UPDATES = "updates"

    @property
    def title(self) -> str:
        mapping = {
            StoreCategory.DISCOVER: _("Discover"),
            StoreCategory.DEVELOPMENT: _("Development"),
            StoreCategory.GRAPHICS: _("Graphics & Design"),
            StoreCategory.PRODUCTIVITY: _("Productivity"),
            StoreCategory.INTERNET: _("Internet & Network"),
            StoreCategory.GAMING: _("Games"),
            StoreCategory.AUDIO_VIDEO: _("Audio & Video"),
            StoreCategory.UTILITIES: _("Utilities & System"),
            StoreCategory.INSTALLED: _("Installed Apps"),
            StoreCategory.UPDATES: _("Updates"),
        }
        return mapping.get(self, self.value.capitalize())

    @property
    def icon_name(self) -> str:
        mapping = {
            StoreCategory.DISCOVER: "compass",
            StoreCategory.DEVELOPMENT: "code",
            StoreCategory.GRAPHICS: "palette",
            StoreCategory.PRODUCTIVITY: "briefcase",
            StoreCategory.INTERNET: "globe",
            StoreCategory.GAMING: "gamepad",
            StoreCategory.AUDIO_VIDEO: "music",
            StoreCategory.UTILITIES: "cpu",
            StoreCategory.INSTALLED: "package",
            StoreCategory.UPDATES: "refresh",
        }
        return mapping.get(self, "package")


@dataclass
class AppItem:
    """Represents an application listed in the Vitre Store."""
    id: str
    name: str
    summary: str
    description: str
    icon: str
    category: StoreCategory
    developer: str
    version: str
    rating: float = 4.8
    reviews_count: int = 1420
    downloads: str = "500K+"
    size_str: str = "85 MB"
    package_name: str = ""
    is_installed: bool = False
    update_available: bool = False
    is_featured: bool = False
    is_trending: bool = False
    is_editors_choice: bool = False
    screenshots: List[str] = field(default_factory=list)
    license: str = "GPL-3.0"
    website: str = "https://linos.org"


class StoreCatalog:
    """
    Curated repository of top modern Linux applications.
    """
    def __init__(self):
        self._apps: Dict[str, AppItem] = {}
        self._load_catalog()

    def _load_catalog(self):
        curated_apps = [
            # Development
            AppItem(
                id="code",
                name="Visual Studio Code",
                summary=_("Code editing. Redefined. Powerful, lightweight source code editor."),
                description=_("Visual Studio Code is a code editor redefined and optimized for building and debugging modern web and cloud applications. It comes with built-in Git support, syntax highlighting, intelligent code completion, snippets, and code refactoring."),
                icon="code",
                category=StoreCategory.DEVELOPMENT,
                developer="Microsoft",
                version="1.95.2",
                rating=4.9,
                reviews_count=18400,
                downloads="10M+",
                size_str="120 MB",
                package_name="code",
                is_featured=True,
                is_trending=True,
                is_editors_choice=True,
                screenshots=["vscode_1", "vscode_2"],
                license="MIT",
                website="https://code.visualstudio.com"
            ),
            AppItem(
                id="neovim",
                name="Neovim",
                summary=_("Vim-fork focused on extensibility and usability."),
                description=_("Neovim is an aggressive refactor of Vim to enable modern plugins, Lua scripting, built-in LSP client, and asynchronous job control."),
                icon="terminal",
                category=StoreCategory.DEVELOPMENT,
                developer="Neovim Team",
                version="0.10.1",
                rating=4.9,
                reviews_count=5200,
                downloads="2M+",
                size_str="18 MB",
                package_name="neovim",
                is_trending=True,
                license="Apache-2.0",
                website="https://neovim.io"
            ),
            AppItem(
                id="godot",
                name="Godot Engine",
                summary=_("Free, open-source 2D and 3D game engine."),
                description=_("Godot provides a huge set of common tools, so you can just focus on making your game without reinventing the wheel. Supports GDScript, C#, and C++."),
                icon="gamepad",
                category=StoreCategory.DEVELOPMENT,
                developer="Godot Community",
                version="4.3.0",
                rating=4.9,
                reviews_count=9800,
                downloads="3M+",
                size_str="140 MB",
                package_name="godot3",
                is_editors_choice=True,
                license="MIT",
                website="https://godotengine.org"
            ),
            AppItem(
                id="postman",
                name="Postman API Platform",
                summary=_("Complete API platform for building, testing, and managing APIs."),
                description=_("Simplify each step of the API lifecycle and streamline collaboration so you can create better APIs faster."),
                icon="globe",
                category=StoreCategory.DEVELOPMENT,
                developer="Postman Inc.",
                version="11.14.0",
                rating=4.6,
                reviews_count=4300,
                downloads="5M+",
                size_str="160 MB",
                package_name="postman",
                is_trending=True,
                license="Proprietary",
                website="https://www.postman.com"
            ),

            # Graphics & Design
            AppItem(
                id="blender",
                name="Blender 3D",
                summary=_("Open source 3D creation suite: modeling, rigging, animation, rendering."),
                description=_("Blender is the free and open source 3D creation suite. It supports the entirety of the 3D pipeline—modeling, rigging, animation, simulation, rendering, compositing and motion tracking, video editing and 2D animation pipeline."),
                icon="palette",
                category=StoreCategory.GRAPHICS,
                developer="Blender Foundation",
                version="4.2.3",
                rating=4.9,
                reviews_count=14500,
                downloads="8M+",
                size_str="320 MB",
                package_name="blender",
                is_featured=True,
                is_trending=True,
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://blender.org"
            ),
            AppItem(
                id="gimp",
                name="GIMP",
                summary=_("GNU Image Manipulation Program for photo retouching and graphic design."),
                description=_("GIMP is a cross-platform image editor available for GNU/Linux, macOS, Windows and more operating systems. It is free software, you can change its source code and distribute your changes."),
                icon="image",
                category=StoreCategory.GRAPHICS,
                developer="The GIMP Team",
                version="2.10.38",
                rating=4.7,
                reviews_count=8900,
                downloads="15M+",
                size_str="210 MB",
                package_name="gimp",
                is_trending=True,
                license="GPL-3.0",
                website="https://gimp.org"
            ),
            AppItem(
                id="inkscape",
                name="Inkscape",
                summary=_("Professional vector graphics editor for Linux."),
                description=_("Whether you are an illustrator, designer, web designer or just someone who needs to create vector imagery, Inkscape is for you!"),
                icon="palette",
                category=StoreCategory.GRAPHICS,
                developer="Inkscape Project",
                version="1.3.2",
                rating=4.8,
                reviews_count=6200,
                downloads="6M+",
                size_str="180 MB",
                package_name="inkscape",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://inkscape.org"
            ),

            # Internet & Network
            AppItem(
                id="firefox",
                name="Mozilla Firefox",
                summary=_("Fast, private, and secure web browser by Mozilla."),
                description=_("Firefox is created by a global non-profit dedicated to putting individuals in control online. Get Firefox for Windows, macOS, Linux, Android and iOS today!"),
                icon="globe",
                category=StoreCategory.INTERNET,
                developer="Mozilla Foundation",
                version="132.0",
                rating=4.8,
                reviews_count=32000,
                downloads="50M+",
                size_str="95 MB",
                package_name="firefox",
                is_installed=True,
                is_featured=True,
                is_trending=True,
                license="MPL-2.0",
                website="https://mozilla.org/firefox"
            ),
            AppItem(
                id="discord",
                name="Discord",
                summary=_("Voice, video, and text communication service for communities."),
                description=_("Discord is the easiest way to talk over voice, video, and text. Talk, chat, hang out, and stay close with your friends and communities."),
                icon="message",
                category=StoreCategory.INTERNET,
                developer="Discord Inc.",
                version="0.0.68",
                rating=4.6,
                reviews_count=21000,
                downloads="20M+",
                size_str="90 MB",
                package_name="discord",
                is_trending=True,
                license="Proprietary",
                website="https://discord.com"
            ),
            AppItem(
                id="telegram",
                name="Telegram Desktop",
                summary=_("Fast and secure desktop messaging app."),
                description=_("Telegram is a messaging app with a focus on speed and security, it's super-fast, simple and free. You can use Telegram on all your devices at the same time."),
                icon="message",
                category=StoreCategory.INTERNET,
                developer="Telegram FZ-LLC",
                version="5.6.3",
                rating=4.9,
                reviews_count=16000,
                downloads="12M+",
                size_str="45 MB",
                package_name="telegram-desktop",
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://desktop.telegram.org"
            ),

            # Audio & Video
            AppItem(
                id="vlc",
                name="VLC Media Player",
                summary=_("The ultimate open source multimedia player and framework."),
                description=_("VLC is a free and open source cross-platform multimedia player and framework that plays most multimedia files as well as DVDs, Audio CDs, VCDs, and various streaming protocols."),
                icon="video",
                category=StoreCategory.AUDIO_VIDEO,
                developer="VideoLAN",
                version="3.0.21",
                rating=4.9,
                reviews_count=29000,
                downloads="40M+",
                size_str="65 MB",
                package_name="vlc",
                is_featured=True,
                is_trending=True,
                license="GPL-2.0",
                website="https://videolan.org/vlc"
            ),
            AppItem(
                id="obs-studio",
                name="OBS Studio",
                summary=_("Free and open source software for video recording and live streaming."),
                description=_("OBS Studio is a free and open source program for live streaming and video recording. Take control of your stream with high performance real time video/audio capturing."),
                icon="video",
                category=StoreCategory.AUDIO_VIDEO,
                developer="OBS Project",
                version="30.2.3",
                rating=4.9,
                reviews_count=11200,
                downloads="15M+",
                size_str="135 MB",
                package_name="obs-studio",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://obsproject.com"
            ),
            AppItem(
                id="spotify",
                name="Spotify",
                summary=_("Digital music service giving access to millions of songs and podcasts."),
                description=_("Spotify is a digital music, podcast, and video service that gives you access to millions of songs and other content from creators all over the world."),
                icon="music",
                category=StoreCategory.AUDIO_VIDEO,
                developer="Spotify AB",
                version="1.2.48",
                rating=4.7,
                reviews_count=19500,
                downloads="25M+",
                size_str="110 MB",
                package_name="spotify-client",
                is_trending=True,
                license="Proprietary",
                website="https://spotify.com"
            ),
            AppItem(
                id="kdenlive",
                name="Kdenlive",
                summary=_("Powerful and intuitive multi-track video editor."),
                description=_("Kdenlive is an acronym for KDE Non-Linear Video Editor. It is a free software based on the MLT Framework and KDE frameworks."),
                icon="video",
                category=StoreCategory.AUDIO_VIDEO,
                developer="KDE Community",
                version="24.08.2",
                rating=4.8,
                reviews_count=4800,
                downloads="4M+",
                size_str="240 MB",
                package_name="kdenlive",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://kdenlive.org"
            ),

            # Productivity
            AppItem(
                id="libreoffice",
                name="LibreOffice Suite",
                summary=_("Comprehensive open source office suite (Writer, Calc, Impress)."),
                description=_("LibreOffice is a free and powerful office suite, and a successor to OpenOffice.org. Its clean interface and feature-rich tools help you unleash your creativity and enhance your productivity."),
                icon="file_doc",
                category=StoreCategory.PRODUCTIVITY,
                developer="The Document Foundation",
                version="24.8.2",
                rating=4.8,
                reviews_count=17800,
                downloads="30M+",
                size_str="280 MB",
                package_name="libreoffice",
                is_featured=True,
                is_editors_choice=True,
                license="MPL-2.0",
                website="https://libreoffice.org"
            ),

            # Gaming
            AppItem(
                id="steam",
                name="Steam",
                summary=_("The ultimate destination for playing, discussing, and creating games."),
                description=_("Steam is the ultimate gaming platform. With nearly 30,000 games from AAA to indie and everything in-between. Enjoy exclusive deals, automatic game updates, and other great perks."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="Valve Corporation",
                version="1.0.0.79",
                rating=4.8,
                reviews_count=42000,
                downloads="45M+",
                size_str="80 MB",
                package_name="steam",
                is_featured=True,
                is_trending=True,
                license="Proprietary",
                website="https://store.steampowered.com"
            ),

            # Utilities
            AppItem(
                id="wireshark",
                name="Wireshark",
                summary=_("World's foremost and widely-used network protocol analyzer."),
                description=_("Wireshark is the world's foremost and widely-used network protocol analyzer. It lets you see what's happening on your network at a microscopic level."),
                icon="network",
                category=StoreCategory.UTILITIES,
                developer="Wireshark Foundation",
                version="4.4.1",
                rating=4.9,
                reviews_count=6700,
                downloads="8M+",
                size_str="75 MB",
                package_name="wireshark",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://wireshark.org"
            ),
            AppItem(
                id="htop",
                name="Htop System Monitor",
                summary=_("Interactive process viewer and system monitor for Linux."),
                description=_("Htop is an interactive real-time process viewer. It is a text-mode application (for console or X terminals) and requires ncurses."),
                icon="cpu",
                category=StoreCategory.UTILITIES,
                developer="Htop Devs",
                version="3.3.0",
                rating=4.9,
                reviews_count=8900,
                downloads="12M+",
                size_str="4 MB",
                package_name="htop",
                is_installed=True,
                update_available=True,
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://htop.dev"
            ),
        ]

        for app in curated_apps:
            self._apps[app.id] = app

    def get_app(self, app_id: str) -> Optional[AppItem]:
        return self._apps.get(app_id)

    def get_all_apps(self) -> List[AppItem]:
        return list(self._apps.values())

    def get_featured_apps(self) -> List[AppItem]:
        return [a for a in self._apps.values() if a.is_featured]

    def get_trending_apps(self) -> List[AppItem]:
        return [a for a in self._apps.values() if a.is_trending]

    def get_editors_choice(self) -> List[AppItem]:
        return [a for a in self._apps.values() if a.is_editors_choice]

    def get_by_category(self, category: StoreCategory) -> List[AppItem]:
        if category == StoreCategory.DISCOVER:
            return self.get_all_apps()
        elif category == StoreCategory.INSTALLED:
            return [a for a in self._apps.values() if a.is_installed]
        elif category == StoreCategory.UPDATES:
            return [a for a in self._apps.values() if a.update_available]
        return [a for a in self._apps.values() if a.category == category]

    def search_apps(self, query: str, category: Optional[StoreCategory] = None) -> List[AppItem]:
        q = query.strip().lower()
        if not q:
            return self.get_by_category(category or StoreCategory.DISCOVER)

        results = []
        for app in self._apps.values():
            if category and category not in (StoreCategory.DISCOVER, StoreCategory.INSTALLED, StoreCategory.UPDATES) and app.category != category:
                continue
            if category == StoreCategory.INSTALLED and not app.is_installed:
                continue
            if category == StoreCategory.UPDATES and not app.update_available:
                continue

            if (q in app.name.lower() or 
                q in app.summary.lower() or 
                q in app.developer.lower() or 
                q in app.package_name.lower()):
                results.append(app)

        return results
