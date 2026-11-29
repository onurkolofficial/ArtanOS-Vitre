"""
Vitre Store - Application & Catalog Data Models
Curated Linux applications library with rich metadata, categories, and search indices.
Exclusively Debian APT (.deb) supported packages with real package names.
"""

import sys
import shutil
import subprocess
from enum import Enum
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

from src.vitre_shell.core.i18n import _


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
    package_type: str = "deb"
    source: str = "Debian APT (.deb)"
    is_installed: bool = False
    update_available: bool = False
    is_featured: bool = False
    is_trending: bool = False
    is_editors_choice: bool = False
    screenshots: List[str] = field(default_factory=list)
    license: str = "GPL-3.0"
    website: str = "https://artanlinux.org"


class StoreCatalog:
    """
    Curated repository of top Debian modern Linux applications.
    """
    def __init__(self):
        self._apps: Dict[str, AppItem] = {}
        self._load_catalog()
        self._detect_installed_packages()

    def reload_catalog(self):
        """Reload catalog definitions and re-query installed status."""
        self._load_catalog()
        self._detect_installed_packages()

    def _detect_installed_packages(self):
        """Detect real installed Debian packages using dpkg-query if available."""
        if not sys.platform.startswith("linux") or not shutil.which("dpkg-query"):
            return
        try:
            res = subprocess.run(
                ["dpkg-query", "-W", "-f=${Package}	${Status}\n"],
                capture_output=True,
                text=True,
                timeout=3
            )
            if res.returncode == 0:
                installed_pkgs = set()
                for line in res.stdout.splitlines():
                    parts = line.strip().split("\t")
                    if len(parts) >= 2 and "installed" in parts[1]:
                        installed_pkgs.add(parts[0].lower())
                
                for app in self._apps.values():
                    pkg = (app.package_name or app.id).lower()
                    if pkg in installed_pkgs:
                        app.is_installed = True
        except Exception:
            pass

    def _load_catalog(self):
        curated_apps = [
            # ==========================================
            # 1. DEVELOPMENT (10 apps)
            # ==========================================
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
                package_type="deb",
                source="Debian APT (.deb)",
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
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="Apache-2.0",
                website="https://neovim.io"
            ),
            AppItem(
                id="geany",
                name="Geany IDE",
                summary=_("Fast and lightweight IDE using GTK."),
                description=_("Geany is a small and lightweight integrated development environment. It was developed to provide a small and fast IDE, which has only a few dependencies from other packages."),
                icon="file_code",
                category=StoreCategory.DEVELOPMENT,
                developer="Geany Authors",
                version="2.0.0",
                rating=4.7,
                reviews_count=3100,
                downloads="1.5M+",
                size_str="14 MB",
                package_name="geany",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0",
                website="https://www.geany.org"
            ),
            AppItem(
                id="emacs",
                name="GNU Emacs",
                summary=_("An extensible, customizable, free/libre text editor — and more."),
                description=_("GNU Emacs is an extensible, customizable text editor that features an interpreter for Emacs Lisp, a dialect of the Lisp programming language with extensions to support text editing."),
                icon="file_text",
                category=StoreCategory.DEVELOPMENT,
                developer="GNU Project",
                version="29.4",
                rating=4.8,
                reviews_count=7800,
                downloads="4M+",
                size_str="48 MB",
                package_name="emacs",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://www.gnu.org/software/emacs"
            ),
            AppItem(
                id="sqlitebrowser",
                name="DB Browser for SQLite",
                summary=_("Visual tool to create, design, and edit database files compatible with SQLite."),
                description=_("DB Browser for SQLite is a high quality, visual, open source tool to create, design, and edit database files compatible with SQLite. For users and developers who want to create databases, search, and edit data."),
                icon="file_sheet",
                category=StoreCategory.DEVELOPMENT,
                developer="SQLiteBrowser Team",
                version="3.13.0",
                rating=4.8,
                reviews_count=4200,
                downloads="3M+",
                size_str="22 MB",
                package_name="sqlitebrowser",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://sqlitebrowser.org"
            ),
            AppItem(
                id="gitg",
                name="Gitg",
                summary=_("Git repository viewer and staging tool for GNOME."),
                description=_("Gitg is the GNOME GUI client to view Git repositories. Besides being an active Git viewer, it also provides facilities to stage commits and manage repository branches visually."),
                icon="network",
                category=StoreCategory.DEVELOPMENT,
                developer="GNOME Community",
                version="44.0",
                rating=4.6,
                reviews_count=1800,
                downloads="800K+",
                size_str="16 MB",
                package_name="gitg",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0",
                website="https://wiki.gnome.org/Apps/Gitg"
            ),
            AppItem(
                id="godot",
                name="Godot Engine",
                summary=_("Free, open-source 2D and 3D game engine."),
                description=_("Godot provides a huge set of common tools, so you can just focus on making your game without reinventing the wheel. Supports GDScript, visual scripting, and C++."),
                icon="gamepad",
                category=StoreCategory.DEVELOPMENT,
                developer="Godot Community",
                version="3.5.3",
                rating=4.9,
                reviews_count=9800,
                downloads="3M+",
                size_str="95 MB",
                package_name="godot3",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="MIT",
                website="https://godotengine.org"
            ),
            AppItem(
                id="codeblocks",
                name="Code::Blocks",
                summary=_("Configurable and extensible IDE for C, C++ and Fortran."),
                description=_("Code::Blocks is a free C/C++ and Fortran IDE built to meet the most demanding needs of its users. It is designed to be very extensible and fully configurable with a tabbed interface and built-in debugger."),
                icon="code",
                category=StoreCategory.DEVELOPMENT,
                developer="The Code::Blocks Team",
                version="20.03",
                rating=4.6,
                reviews_count=3500,
                downloads="2.5M+",
                size_str="35 MB",
                package_name="codeblocks",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://www.codeblocks.org"
            ),
            AppItem(
                id="glade",
                name="Glade Interface Designer",
                summary=_("User interface designer for GTK and GNOME."),
                description=_("Glade is a RAD tool to enable quick and easy development of user interfaces for the GTK toolkit and the GNOME desktop environment, outputting clean XML layouts."),
                icon="layout",
                category=StoreCategory.DEVELOPMENT,
                developer="GNOME Community",
                version="3.40.0",
                rating=4.5,
                reviews_count=1200,
                downloads="600K+",
                size_str="12 MB",
                package_name="glade",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0",
                website="https://glade.gnome.org"
            ),
            AppItem(
                id="meld",
                name="Meld Diff & Merge",
                summary=_("Visual diff and merge tool targeted at developers."),
                description=_("Meld helps you compare files, directories, and version controlled projects. It provides two- and three-way comparison of both files and directories, and has support for many popular version control systems."),
                icon="split_horizontal",
                category=StoreCategory.DEVELOPMENT,
                developer="GNOME Community",
                version="3.22.2",
                rating=4.8,
                reviews_count=2900,
                downloads="2M+",
                size_str="8 MB",
                package_name="meld",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://meldmerge.org"
            ),

            # ==========================================
            # 2. GRAPHICS & DESIGN (10 apps)
            # ==========================================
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
                package_type="deb",
                source="Debian APT (.deb)",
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
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="GPL-3.0",
                website="https://gimp.org"
            ),
            AppItem(
                id="inkscape",
                name="Inkscape",
                summary=_("Professional vector graphics editor for Linux."),
                description=_("Whether you are an illustrator, designer, web designer or just someone who needs to create vector imagery, Inkscape is for you! Offers flexible drawing tools, broad file format compatibility, and powerful text editing."),
                icon="palette",
                category=StoreCategory.GRAPHICS,
                developer="Inkscape Project",
                version="1.3.2",
                rating=4.8,
                reviews_count=6200,
                downloads="6M+",
                size_str="180 MB",
                package_name="inkscape",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://inkscape.org"
            ),
            AppItem(
                id="krita",
                name="Krita",
                summary=_("Free and open-source raster graphics editor designed for digital painting and 2D animation."),
                description=_("Krita is a professional free and open source painting program made by artists that want to see affordable art tools for everyone. Concept art, texture and matte painters, illustrations and comics."),
                icon="palette",
                category=StoreCategory.GRAPHICS,
                developer="Krita Foundation",
                version="5.2.3",
                rating=4.9,
                reviews_count=7100,
                downloads="5M+",
                size_str="195 MB",
                package_name="krita",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://krita.org"
            ),
            AppItem(
                id="darktable",
                name="Darktable",
                summary=_("Open source photography workflow application and raw developer."),
                description=_("Darktable is an open source photography workflow application and raw developer. A virtual lighttable and darkroom for photographers: it manages your digital negatives in a database and lets you view them through a zoomable lighttable."),
                icon="image",
                category=StoreCategory.GRAPHICS,
                developer="Darktable Team",
                version="4.8.1",
                rating=4.7,
                reviews_count=3400,
                downloads="2M+",
                size_str="140 MB",
                package_name="darktable",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://www.darktable.org"
            ),
            AppItem(
                id="rawtherapee",
                name="RawTherapee",
                summary=_("Powerful, cross-platform raw image processing system."),
                description=_("RawTherapee is a powerful, cross-platform raw image processing system, released as Free Software (GPLv3). It is designed for developing raw files from a broad range of digital cameras."),
                icon="image",
                category=StoreCategory.GRAPHICS,
                developer="RawTherapee Team",
                version="5.10",
                rating=4.6,
                reviews_count=2100,
                downloads="1.2M+",
                size_str="75 MB",
                package_name="rawtherapee",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://rawtherapee.com"
            ),
            AppItem(
                id="flameshot",
                name="Flameshot",
                summary=_("Powerful yet simple to use screenshot software with annotation."),
                description=_("Flameshot is a powerful, open-source tool for capturing and annotating screenshots on Linux desktops with ease and speed. Customizable GUI with drawing arrows, blur, text, and instant uploads."),
                icon="screenshot",
                category=StoreCategory.GRAPHICS,
                developer="Flameshot Team",
                version="12.1.0",
                rating=4.9,
                reviews_count=4800,
                downloads="3.5M+",
                size_str="6 MB",
                package_name="flameshot",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="GPL-3.0",
                website="https://flameshot.org"
            ),
            AppItem(
                id="freecad",
                name="FreeCAD",
                summary=_("Parametric 3D modeler made primarily to design real-life objects."),
                description=_("FreeCAD is an open-source parametric 3D modeler made primarily to design real-life objects of any size. Parametric modeling allows you to easily modify your design by going back into your model history."),
                icon="layers",
                category=StoreCategory.GRAPHICS,
                developer="FreeCAD Community",
                version="0.21.2",
                rating=4.7,
                reviews_count=3900,
                downloads="2.8M+",
                size_str="280 MB",
                package_name="freecad",
                package_type="deb",
                source="Debian APT (.deb)",
                license="LGPL-2.0+",
                website="https://www.freecad.org"
            ),
            AppItem(
                id="scribus",
                name="Scribus",
                summary=_("Open source desktop publishing and page layout tool."),
                description=_("Scribus is an Open Source program that brings professional page layout to Linux desktops with a combination of press-ready output and new approaches to page design. Supports CMYK, spot colors, and PDF creation."),
                icon="file_doc",
                category=StoreCategory.GRAPHICS,
                developer="Scribus Team",
                version="1.6.2",
                rating=4.5,
                reviews_count=1900,
                downloads="1.1M+",
                size_str="95 MB",
                package_name="scribus",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://www.scribus.net"
            ),
            AppItem(
                id="shotwell",
                name="Shotwell Photo Manager",
                summary=_("Personal photo manager designed for the GNOME desktop."),
                description=_("Shotwell is a digital photo organizer designed for the GNOME desktop environment. It allows you to import photos from disk or camera, organize them by tags and dates, and perform essential edits."),
                icon="image",
                category=StoreCategory.GRAPHICS,
                developer="GNOME Community",
                version="0.32.8",
                rating=4.5,
                reviews_count=2300,
                downloads="2M+",
                size_str="15 MB",
                package_name="shotwell",
                package_type="deb",
                source="Debian APT (.deb)",
                license="LGPL-2.1+",
                website="https://wiki.gnome.org/Apps/Shotwell"
            ),

            # ==========================================
            # 3. PRODUCTIVITY (9 apps)
            # ==========================================
            AppItem(
                id="libreoffice",
                name="LibreOffice Suite",
                summary=_("Comprehensive open source office suite (Writer, Calc, Impress)."),
                description=_("LibreOffice is a free and powerful office suite, and a successor to OpenOffice.org. Its clean interface and feature-rich tools help you unleash your creativity and enhance your productivity across documents, spreadsheets, and presentations."),
                icon="file_doc",
                category=StoreCategory.PRODUCTIVITY,
                developer="The Document Foundation",
                version="24.8.2",
                rating=4.8,
                reviews_count=17800,
                downloads="30M+",
                size_str="280 MB",
                package_name="libreoffice",
                package_type="deb",
                source="Debian APT (.deb)",
                is_featured=True,
                is_editors_choice=True,
                license="MPL-2.0",
                website="https://libreoffice.org"
            ),
            AppItem(
                id="xournalpp",
                name="Xournal++",
                summary=_("Handwriting note-taking and PDF annotation software."),
                description=_("Xournal++ is an open-source and cross-platform note-taking software that is fast, flexible, and functional. Supports pressure-sensitive styluses, PDF annotation, LaTeX math equations, and audio recording."),
                icon="file_text",
                category=StoreCategory.PRODUCTIVITY,
                developer="Xournal++ Team",
                version="1.2.3",
                rating=4.8,
                reviews_count=4100,
                downloads="2.2M+",
                size_str="24 MB",
                package_name="xournalpp",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="GPL-2.0+",
                website="https://xournalpp.github.io"
            ),
            AppItem(
                id="calibre",
                name="Calibre E-Book Manager",
                summary=_("Powerful and easy to use e-book manager and reader."),
                description=_("Calibre is a complete e-book library management system. It allows you to organize your collection, convert books to multiple formats, sync with reading devices, and read books in a built-in viewer."),
                icon="clipboard",
                category=StoreCategory.PRODUCTIVITY,
                developer="Kovid Goyal",
                version="7.19.0",
                rating=4.9,
                reviews_count=8200,
                downloads="12M+",
                size_str="150 MB",
                package_name="calibre",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://calibre-ebook.com"
            ),
            AppItem(
                id="evince",
                name="Evince Document Viewer",
                summary=_("Document viewer for multiple formats including PDF, PostScript, and TIFF."),
                description=_("Evince is a document viewer for multiple document formats. The goal of evince is to replace the multiple document viewers that exist on the GNOME Desktop with a single simple application."),
                icon="file_pdf",
                category=StoreCategory.PRODUCTIVITY,
                developer="GNOME Community",
                version="46.3.1",
                rating=4.7,
                reviews_count=5600,
                downloads="15M+",
                size_str="18 MB",
                package_name="evince",
                package_type="deb",
                source="Debian APT (.deb)",
                is_installed=True,
                license="GPL-2.0+",
                website="https://wiki.gnome.org/Apps/Evince"
            ),
            AppItem(
                id="cherrytree",
                name="CherryTree",
                summary=_("Hierarchical note-taking application featuring rich text and syntax highlighting."),
                description=_("CherryTree is a hierarchical note taking application, featuring rich text and syntax highlighting, storing data in a single xml or sqlite file with encryption options."),
                icon="file_text",
                category=StoreCategory.PRODUCTIVITY,
                developer="Giuseppe Penone",
                version="1.1.4",
                rating=4.7,
                reviews_count=2700,
                downloads="1.4M+",
                size_str="28 MB",
                package_name="cherrytree",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://www.giuspen.net/cherrytree"
            ),
            AppItem(
                id="pdfarranger",
                name="PDF Arranger",
                summary=_("Small tool to merge, split, rotate, and crop PDF documents."),
                description=_("PDF Arranger is a small python-gtk software, which helps the user to merge or split pdf documents and rotate, crop and rearrange their pages using an interactive graphical interface."),
                icon="file_pdf",
                category=StoreCategory.PRODUCTIVITY,
                developer="PDF Arranger Team",
                version="1.10.1",
                rating=4.8,
                reviews_count=1900,
                downloads="1.8M+",
                size_str="5 MB",
                package_name="pdfarranger",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://github.com/pdfarranger/pdfarranger"
            ),
            AppItem(
                id="gnome-calculator",
                name="GNOME Calculator",
                summary=_("Powerful desktop calculator with basic, scientific, and financial modes."),
                description=_("GNOME Calculator is an application that solves mathematical equations. Though at first it appears to be a simple calculator with only basic arithmetic operations, you can switch into Advanced, Financial, or Programming modes."),
                icon="sliders",
                category=StoreCategory.PRODUCTIVITY,
                developer="GNOME Community",
                version="46.1",
                rating=4.6,
                reviews_count=3200,
                downloads="10M+",
                size_str="6 MB",
                package_name="gnome-calculator",
                package_type="deb",
                source="Debian APT (.deb)",
                is_installed=True,
                license="GPL-3.0+",
                website="https://wiki.gnome.org/Apps/Calculator"
            ),
            AppItem(
                id="foliate",
                name="Foliate E-Book Reader",
                summary=_("A simple and modern eBook viewer for Linux desktops."),
                description=_("Foliate is a simple and modern eBook reader built with GTK and WebKit. It supports EPUB, Mobipocket, Kindle, and Comic Book formats with customizable typography, annotations, and dictionary lookups."),
                icon="file_doc",
                category=StoreCategory.PRODUCTIVITY,
                developer="John Factotum",
                version="3.1.1",
                rating=4.9,
                reviews_count=2300,
                downloads="1.5M+",
                size_str="12 MB",
                package_name="foliate",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://johnfactotum.github.io/foliate"
            ),
            AppItem(
                id="thunderbird",
                name="Mozilla Thunderbird",
                summary=_("Free, customizable email, calendar, and contacts client."),
                description=_("Thunderbird is a free, open source, cross-platform email, calendar, and contacts application that’s easy to set up and customize. Features tabbed email, multiple account management, and message encryption."),
                icon="message",
                category=StoreCategory.PRODUCTIVITY,
                developer="Mozilla Community",
                version="128.3.0",
                rating=4.7,
                reviews_count=9400,
                downloads="18M+",
                size_str="85 MB",
                package_name="thunderbird",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="MPL-2.0",
                website="https://www.thunderbird.net"
            ),

            # ==========================================
            # 4. INTERNET & NETWORK (9 apps)
            # ==========================================
            AppItem(
                id="firefox",
                name="Mozilla Firefox",
                summary=_("Fast, private, and secure web browser by Mozilla."),
                description=_("Firefox is created by a global non-profit dedicated to putting individuals in control online. Experience ultra-fast performance, enhanced tracking protection, and thousands of customization extensions."),
                icon="globe",
                category=StoreCategory.INTERNET,
                developer="Mozilla Foundation",
                version="132.0",
                rating=4.8,
                reviews_count=32000,
                downloads="50M+",
                size_str="95 MB",
                package_name="firefox",
                package_type="deb",
                source="Debian APT (.deb)",
                is_installed=True,
                is_featured=True,
                is_trending=True,
                license="MPL-2.0",
                website="https://mozilla.org/firefox"
            ),
            AppItem(
                id="chromium",
                name="Chromium",
                summary=_("Open-source browser project that aims to build a safer, faster web."),
                description=_("Chromium is an open-source browser project that powers modern web standards, featuring lightning-fast JavaScript execution, tab sandboxing, and full developer inspect tools."),
                icon="globe",
                category=StoreCategory.INTERNET,
                developer="The Chromium Project",
                version="130.0",
                rating=4.6,
                reviews_count=14200,
                downloads="22M+",
                size_str="110 MB",
                package_name="chromium",
                package_type="deb",
                source="Debian APT (.deb)",
                license="BSD-3-Clause",
                website="https://www.chromium.org"
            ),
            AppItem(
                id="telegram",
                name="Telegram Desktop",
                summary=_("Fast and secure desktop messaging app."),
                description=_("Telegram is a messaging app with a focus on speed and security, it's super-fast, simple and free. You can use Telegram on all your devices at the same time with cloud sync, large group chats, and bot integration."),
                icon="message",
                category=StoreCategory.INTERNET,
                developer="Telegram FZ-LLC",
                version="5.6.3",
                rating=4.9,
                reviews_count=16000,
                downloads="12M+",
                size_str="45 MB",
                package_name="telegram-desktop",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="GPL-3.0",
                website="https://desktop.telegram.org"
            ),
            AppItem(
                id="qbittorrent",
                name="qBittorrent",
                summary=_("Free and reliable P2P BitTorrent client."),
                description=_("The qBittorrent project aims to provide an open-source software alternative to µTorrent. Features an integrated search engine, sequential downloading, bandwidth scheduling, and remote web control."),
                icon="download",
                category=StoreCategory.INTERNET,
                developer="The qBittorrent Project",
                version="4.6.6",
                rating=4.8,
                reviews_count=8700,
                downloads="14M+",
                size_str="32 MB",
                package_name="qbittorrent",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                is_editors_choice=True,
                license="GPL-2.0+",
                website="https://www.qbittorrent.org"
            ),
            AppItem(
                id="transmission",
                name="Transmission",
                summary=_("Fast, easy, and free BitTorrent client."),
                description=_("Transmission is a fast, easy, and free BitTorrent client. It has an extremely low memory footprint, native GTK interface, full encryption support, and magnet link handling."),
                icon="download",
                category=StoreCategory.INTERNET,
                developer="Transmission Project",
                version="4.0.6",
                rating=4.7,
                reviews_count=5200,
                downloads="9M+",
                size_str="14 MB",
                package_name="transmission-gtk",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://transmissionbt.com"
            ),
            AppItem(
                id="filezilla",
                name="FileZilla",
                summary=_("Fast and reliable cross-platform FTP, FTPS and SFTP client."),
                description=_("FileZilla Client is a fast and reliable cross-platform FTP, FTPS and SFTP client with lots of useful features and an intuitive graphical user interface. Includes site manager, speed limits, and remote file editing."),
                icon="folder",
                category=StoreCategory.INTERNET,
                developer="Tim Kosse",
                version="3.67.1",
                rating=4.7,
                reviews_count=6400,
                downloads="16M+",
                size_str="20 MB",
                package_name="filezilla",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://filezilla-project.org"
            ),
            AppItem(
                id="remmina",
                name="Remmina Remote Desktop",
                summary=_("Remote desktop client supporting RDP, VNC, SPICE, and SSH."),
                description=_("Remmina is a remote desktop client written in GTK+, aiming to be especially useful for system administrators and travelers who need to work with remote computers. Supports RDP, VNC, SPICE, SSH, and SFTP protocols."),
                icon="display",
                category=StoreCategory.INTERNET,
                developer="Remmina Community",
                version="1.4.35",
                rating=4.8,
                reviews_count=4100,
                downloads="4.5M+",
                size_str="18 MB",
                package_name="remmina",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0+",
                website="https://remmina.org"
            ),
            AppItem(
                id="hexchat",
                name="HexChat IRC Client",
                summary=_("Easy to use, graphical IRC chat client."),
                description=_("HexChat is an IRC client based on XChat, but unlike XChat it’s completely free for both Windows and Unix-like systems. Simple to use, multi-network, and highly customizable with Python and Perl scripts."),
                icon="message",
                category=StoreCategory.INTERNET,
                developer="HexChat Team",
                version="2.16.2",
                rating=4.6,
                reviews_count=2100,
                downloads="1.8M+",
                size_str="9 MB",
                package_name="hexchat",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://hexchat.github.io"
            ),
            AppItem(
                id="wireshark",
                name="Wireshark",
                summary=_("World's foremost and widely-used network protocol analyzer."),
                description=_("Wireshark is the world's foremost and widely-used network protocol analyzer. It lets you see what's happening on your network at a microscopic level with deep packet inspection and live traffic captures."),
                icon="network",
                category=StoreCategory.INTERNET,
                developer="Wireshark Foundation",
                version="4.4.1",
                rating=4.9,
                reviews_count=6700,
                downloads="8M+",
                size_str="75 MB",
                package_name="wireshark",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://wireshark.org"
            ),

            # ==========================================
            # 5. AUDIO & VIDEO (10 apps)
            # ==========================================
            AppItem(
                id="vlc",
                name="VLC Media Player",
                summary=_("The ultimate open source multimedia player and framework."),
                description=_("VLC is a free and open source cross-platform multimedia player and framework that plays most multimedia files as well as DVDs, Audio CDs, VCDs, and various streaming protocols without external codecs."),
                icon="video",
                category=StoreCategory.AUDIO_VIDEO,
                developer="VideoLAN",
                version="3.0.21",
                rating=4.9,
                reviews_count=29000,
                downloads="40M+",
                size_str="65 MB",
                package_name="vlc",
                package_type="deb",
                source="Debian APT (.deb)",
                is_featured=True,
                is_trending=True,
                is_installed=True,
                license="GPL-2.0",
                website="https://videolan.org/vlc"
            ),
            AppItem(
                id="obs-studio",
                name="OBS Studio",
                summary=_("Free and open source software for video recording and live streaming."),
                description=_("OBS Studio is a free and open source program for live streaming and video recording. Take control of your stream with high performance real time video/audio capturing, scene composition, and hardware encoding."),
                icon="record",
                category=StoreCategory.AUDIO_VIDEO,
                developer="OBS Project",
                version="30.2.3",
                rating=4.9,
                reviews_count=11200,
                downloads="15M+",
                size_str="135 MB",
                package_name="obs-studio",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://obsproject.com"
            ),
            AppItem(
                id="kdenlive",
                name="Kdenlive",
                summary=_("Powerful and intuitive multi-track video editor."),
                description=_("Kdenlive is a powerful non-linear video editor based on MLT Framework and KDE libraries, supporting dual video monitors, multi-track timeline, keyframeable effects, and broad audio mixing tools."),
                icon="film",
                category=StoreCategory.AUDIO_VIDEO,
                developer="KDE Community",
                version="24.08.2",
                rating=4.8,
                reviews_count=4800,
                downloads="4M+",
                size_str="240 MB",
                package_name="kdenlive",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://kdenlive.org"
            ),
            AppItem(
                id="audacity",
                name="Audacity",
                summary=_("Easy-to-use, multi-track audio editor and recorder."),
                description=_("Audacity is an easy-to-use, multi-track audio editor and recorder for Linux. Record live audio, convert audio files into digital formats, edit sound files with cut/copy/paste, and apply dozens of audio effects."),
                icon="audio",
                category=StoreCategory.AUDIO_VIDEO,
                developer="Audacity Team",
                version="3.6.4",
                rating=4.8,
                reviews_count=15400,
                downloads="20M+",
                size_str="42 MB",
                package_name="audacity",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0+",
                website="https://www.audacityteam.org"
            ),
            AppItem(
                id="handbrake",
                name="HandBrake",
                summary=_("Open source video transcoder converting video from nearly any format."),
                description=_("HandBrake is a tool for converting video from nearly any format to modern, widely supported codecs. Features built-in device presets, queue processing, chapter selection, and subtitle tracks."),
                icon="video",
                category=StoreCategory.AUDIO_VIDEO,
                developer="HandBrake Team",
                version="1.8.2",
                rating=4.8,
                reviews_count=6100,
                downloads="7M+",
                size_str="38 MB",
                package_name="handbrake",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://handbrake.fr"
            ),
            AppItem(
                id="mpv",
                name="mpv Media Player",
                summary=_("Free, open source, and cross-platform media player with GPU video decoding."),
                description=_("mpv is a command-line media player with a minimalist on-screen controller. It supports a vast array of media file formats, audio and video codecs, and subtitle types with high-performance OpenGL and Vulkan video output."),
                icon="play",
                category=StoreCategory.AUDIO_VIDEO,
                developer="mpv Community",
                version="0.38.0",
                rating=4.9,
                reviews_count=5900,
                downloads="6.5M+",
                size_str="15 MB",
                package_name="mpv",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="GPL-2.0+",
                website="https://mpv.io"
            ),
            AppItem(
                id="rhythmbox",
                name="Rhythmbox Music Player",
                summary=_("Music management and playback application designed for GNOME."),
                description=_("Rhythmbox is an integrated audio player that makes playing and organizing your music effortless. Includes podcast listening, internet radio playback, and audio CD burning."),
                icon="music",
                category=StoreCategory.AUDIO_VIDEO,
                developer="GNOME Community",
                version="3.4.7",
                rating=4.6,
                reviews_count=3800,
                downloads="8M+",
                size_str="22 MB",
                package_name="rhythmbox",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://wiki.gnome.org/Apps/Rhythmbox"
            ),
            AppItem(
                id="shotcut",
                name="Shotcut Video Editor",
                summary=_("Free, open source, cross-platform video editor."),
                description=_("Shotcut is a free, open source, cross-platform video editor supporting hundreds of audio and video formats and codecs thanks to FFmpeg. Features 4K resolution support and timeline editing."),
                icon="film",
                category=StoreCategory.AUDIO_VIDEO,
                developer="Meltytech",
                version="24.10.29",
                rating=4.7,
                reviews_count=3300,
                downloads="3M+",
                size_str="110 MB",
                package_name="shotcut",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://shotcut.org"
            ),
            AppItem(
                id="pitivi",
                name="Pitivi",
                summary=_("Beautiful and intuitive video editor built with GTK and GStreamer."),
                description=_("Pitivi is a free, intuitive and flexible video editor for the Linux desktop. Features frame-rate independent timeline, audio waveforms, and hundreds of animated transitions and filters."),
                icon="video",
                category=StoreCategory.AUDIO_VIDEO,
                developer="Pitivi Community",
                version="2023.03",
                rating=4.5,
                reviews_count=1400,
                downloads="1M+",
                size_str="45 MB",
                package_name="pitivi",
                package_type="deb",
                source="Debian APT (.deb)",
                license="LGPL-2.1+",
                website="https://www.pitivi.org"
            ),
            AppItem(
                id="soundconverter",
                name="SoundConverter",
                summary=_("Leading audio file converter for the GNOME Desktop."),
                description=_("SoundConverter reads anything GStreamer can read and writes to Opus, Ogg Vorbis, FLAC, WAV, and MP3 files with multi-threaded batch conversion support."),
                icon="audio",
                category=StoreCategory.AUDIO_VIDEO,
                developer="SoundConverter Team",
                version="4.0.3",
                rating=4.8,
                reviews_count=1900,
                downloads="2M+",
                size_str="4 MB",
                package_name="soundconverter",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://soundconverter.org"
            ),

            # ==========================================
            # 6. GAMING (8 apps)
            # ==========================================
            AppItem(
                id="supertuxkart",
                name="SuperTuxKart",
                summary=_("3D open-source arcade kart racing game with Tux and friends."),
                description=_("SuperTuxKart is a 3D open-source arcade racer with a variety of characters, tracks, and modes to play. Play in single player against AI or online with friends in story mode, grand prix, and time trial."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="SuperTuxKart Team",
                version="1.4",
                rating=4.9,
                reviews_count=8400,
                downloads="6M+",
                size_str="650 MB",
                package_name="supertuxkart",
                package_type="deb",
                source="Debian APT (.deb)",
                is_featured=True,
                is_trending=True,
                license="GPL-3.0+",
                website="https://supertuxkart.net"
            ),
            AppItem(
                id="0ad",
                name="0 A.D. Empires Ascendant",
                summary=_("Historical real-time strategy (RTS) game of ancient warfare."),
                description=_("0 A.D. is a free, open-source real-time strategy game of ancient warfare. Re-enacting historical battles from 500 B.C. to 500 A.D. with rich 3D graphics, economic management, and naval combat."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="Wildfire Games",
                version="0.0.26",
                rating=4.9,
                reviews_count=9200,
                downloads="5M+",
                size_str="1200 MB",
                package_name="0ad",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                is_editors_choice=True,
                license="GPL-2.0+",
                website="https://play0ad.com"
            ),
            AppItem(
                id="wesnoth",
                name="Battle for Wesnoth",
                summary=_("Turn-based tactical strategy game with a high fantasy theme."),
                description=_("The Battle for Wesnoth is an open source, turn-based strategy game with a high fantasy theme. Explore the world of Wesnoth and take part in its many adventures with dozens of campaigns and multiplayer matches."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="Wesnoth Community",
                version="1.18.2",
                rating=4.8,
                reviews_count=7100,
                downloads="4.5M+",
                size_str="450 MB",
                package_name="wesnoth",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0+",
                website="https://www.wesnoth.org"
            ),
            AppItem(
                id="minetest",
                name="Minetest / Luanti",
                summary=_("Infinite-world voxel sandbox game engine and multiplayer platform."),
                description=_("Minetest is an open-source voxel game engine. Play one of our many games, mod a game to your liking, make your own game, or play on a multiplayer server across infinite blocky worlds."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="Minetest Team",
                version="5.9.0",
                rating=4.8,
                reviews_count=6500,
                downloads="5M+",
                size_str="60 MB",
                package_name="minetest",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="LGPL-2.1+",
                website="https://www.minetest.net"
            ),
            AppItem(
                id="retroarch",
                name="RetroArch",
                summary=_("Frontend for emulators, game engines and media players."),
                description=_("RetroArch is a frontend for emulators, game engines and media players. It enables you to run classic games on a wide range of computers and consoles through its slick graphical interface with shaders and netplay."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="Libretro",
                version="1.19.1",
                rating=4.8,
                reviews_count=8900,
                downloads="9M+",
                size_str="85 MB",
                package_name="retroarch",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-3.0",
                website="https://www.retroarch.com"
            ),
            AppItem(
                id="flightgear",
                name="FlightGear Flight Simulator",
                summary=_("Sophisticated, professional open-source flight simulator."),
                description=_("FlightGear is an open-source flight simulator framework. It is used for academic research, flight training, and by enthusiasts wanting realistic aerodynamics, world scenery, and accurate aircraft cockpits."),
                icon="airplane",
                category=StoreCategory.GAMING,
                developer="FlightGear Community",
                version="2020.3.19",
                rating=4.6,
                reviews_count=3100,
                downloads="2M+",
                size_str="1800 MB",
                package_name="flightgear",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://www.flightgear.org"
            ),
            AppItem(
                id="openttd",
                name="OpenTTD",
                summary=_("Open-source transport simulation game based on Transport Tycoon Deluxe."),
                description=_("OpenTTD is an open source simulation game based upon the popular Microprose game 'Transport Tycoon Deluxe', written by Chris Sawyer. Build transport networks across land, air, and sea to generate profit."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="OpenTTD Team",
                version="14.1",
                rating=4.9,
                reviews_count=5400,
                downloads="3.5M+",
                size_str="35 MB",
                package_name="openttd",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0",
                website="https://www.openttd.org"
            ),
            AppItem(
                id="extremetuxracer",
                name="Extreme Tux Racer",
                summary=_("High speed downhill racing game starring Tux the Linux mascot."),
                description=_("Extreme Tux Racer is a high speed downhill racer where you control Tux as he slides down snowy mountains, collecting herring and racing against the clock."),
                icon="gamepad",
                category=StoreCategory.GAMING,
                developer="Planetpenguin",
                version="0.8.3",
                rating=4.5,
                reviews_count=1800,
                downloads="1.2M+",
                size_str="40 MB",
                package_name="extremetuxracer",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://extremetuxracer.sourceforge.io"
            ),

            # ==========================================
            # 7. UTILITIES & SYSTEM (10 apps)
            # ==========================================
            AppItem(
                id="htop",
                name="Htop System Monitor",
                summary=_("Interactive process viewer and system monitor for Linux."),
                description=_("Htop is an interactive real-time process viewer. It is a text-mode application (for console or X terminals) and provides color-coded metrics on CPU cores, memory, swap, and task threads."),
                icon="cpu",
                category=StoreCategory.UTILITIES,
                developer="Htop Devs",
                version="3.3.0",
                rating=4.9,
                reviews_count=8900,
                downloads="12M+",
                size_str="4 MB",
                package_name="htop",
                package_type="deb",
                source="Debian APT (.deb)",
                is_installed=True,
                update_available=False,
                is_editors_choice=True,
                license="GPL-2.0",
                website="https://htop.dev"
            ),
            AppItem(
                id="btop",
                name="Btop Resource Monitor",
                summary=_("Resource monitor showing usage and stats for processor, memory, disks, network and processes."),
                description=_("Btop is a modern, responsive resource monitor with responsive UI, tree view for processes, auto-scaling graphs, and comprehensive hardware sensors."),
                icon="cpu",
                category=StoreCategory.UTILITIES,
                developer="Aristocratos",
                version="1.3.2",
                rating=4.9,
                reviews_count=4600,
                downloads="3M+",
                size_str="6 MB",
                package_name="btop",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                license="Apache-2.0",
                website="https://github.com/aristocratos/btop"
            ),
            AppItem(
                id="gparted",
                name="GParted Partition Editor",
                summary=_("GNOME Partition Editor for creating, reorganizing, and deleting disk partitions."),
                description=_("GParted is a free partition editor for graphically managing your disk partitions. Resize, copy, and move partitions without data loss across ext4, btrfs, NTFS, FAT, and more file systems."),
                icon="settings",
                category=StoreCategory.UTILITIES,
                developer="Curtis Gedak",
                version="1.6.0",
                rating=4.9,
                reviews_count=7800,
                downloads="10M+",
                size_str="15 MB",
                package_name="gparted",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="GPL-2.0+",
                website="https://gparted.org"
            ),
            AppItem(
                id="timeshift",
                name="Timeshift System Backup",
                summary=_("System restore tool providing snapshots for filesystem recovery."),
                description=_("Timeshift is a system restore utility which takes incremental snapshots of the system at regular intervals using BTRFS or RSYNC. These snapshots can be restored at a later date to undo changes."),
                icon="clock",
                category=StoreCategory.UTILITIES,
                developer="Linux Mint / Tony George",
                version="24.06.2",
                rating=4.9,
                reviews_count=6500,
                downloads="5M+",
                size_str="12 MB",
                package_name="timeshift",
                package_type="deb",
                source="Debian APT (.deb)",
                is_featured=True,
                is_trending=True,
                license="GPL-3.0",
                website="https://github.com/linuxmint/timeshift"
            ),
            AppItem(
                id="bleachbit",
                name="BleachBit",
                summary=_("Clean system, delete temporary files, and free disk space."),
                description=_("BleachBit quickly frees disk space and tirelessly guards your privacy. Free cache, delete cookies, clear Internet history, shred temporary files, delete logs, and discard junk."),
                icon="trash",
                category=StoreCategory.UTILITIES,
                developer="Andrew Ziem",
                version="4.6.0",
                rating=4.7,
                reviews_count=3900,
                downloads="4M+",
                size_str="8 MB",
                package_name="bleachbit",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-3.0",
                website="https://www.bleachbit.org"
            ),
            AppItem(
                id="baobab",
                name="Disk Usage Analyzer",
                summary=_("Disk Usage Analyzer for visualizing disk space usage on your drives."),
                description=_("Disk Usage Analyzer (Baobab) is a graphical application to analyse disk usage in any GNOME environment. It scans directory trees and displays interactive ring and treemap charts."),
                icon="compass",
                category=StoreCategory.UTILITIES,
                developer="GNOME Community",
                version="46.0",
                rating=4.7,
                reviews_count=2600,
                downloads="6M+",
                size_str="7 MB",
                package_name="baobab",
                package_type="deb",
                source="Debian APT (.deb)",
                is_installed=True,
                license="GPL-2.0+",
                website="https://wiki.gnome.org/Apps/DiskUsageAnalyzer"
            ),
            AppItem(
                id="keepassxc",
                name="KeePassXC Password Manager",
                summary=_("Secure, open-source password manager storing your credentials locally."),
                description=_("KeePassXC is a modern, secure, and open-source password manager that stores and manages your most sensitive information locally in encrypted databases using AES-256 and Argon2."),
                icon="shield_key",
                category=StoreCategory.UTILITIES,
                developer="KeePassXC Team",
                version="2.7.9",
                rating=4.9,
                reviews_count=8100,
                downloads="7M+",
                size_str="36 MB",
                package_name="keepassxc",
                package_type="deb",
                source="Debian APT (.deb)",
                is_trending=True,
                is_editors_choice=True,
                license="GPL-2.0 / GPL-3.0",
                website="https://keepassxc.org"
            ),
            AppItem(
                id="fastfetch",
                name="Fastfetch",
                summary=_("Lightning fast, highly customizable system information tool written in C."),
                description=_("Fastfetch is a neofetch-like tool for fetching system information and displaying them in a pretty way. It is written mainly in C, with much better performance and customization in mind."),
                icon="zap",
                category=StoreCategory.UTILITIES,
                developer="Fastfetch Team",
                version="2.28.0",
                rating=4.9,
                reviews_count=3200,
                downloads="2.5M+",
                size_str="3 MB",
                package_name="fastfetch",
                package_type="deb",
                source="Debian APT (.deb)",
                is_editors_choice=True,
                license="MIT",
                website="https://github.com/fastfetch-cli/fastfetch"
            ),
            AppItem(
                id="synaptic",
                name="Synaptic Package Manager",
                summary=_("Graphical package management tool for APT."),
                description=_("Synaptic is an advanced package management tool based on GTK+ and APT. Synaptic enables you to install, upgrade and remove software packages in a user friendly and dependable way."),
                icon="package",
                category=StoreCategory.UTILITIES,
                developer="Michael Vogt",
                version="0.91.3",
                rating=4.7,
                reviews_count=5200,
                downloads="8M+",
                size_str="14 MB",
                package_name="synaptic",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-2.0+",
                website="https://www.nongnu.org/synaptic"
            ),
            AppItem(
                id="clamtk",
                name="ClamTk Antivirus",
                summary=_("Easy to use graphical front-end for ClamAV antivirus."),
                description=_("ClamTk is an easy to use, lightweight, graphical front-end for ClamAV (Clam Antivirus). It provides on-demand virus scanning, context menu integration, and scheduled signature updates."),
                icon="shield",
                category=StoreCategory.UTILITIES,
                developer="Dave M",
                version="6.14",
                rating=4.5,
                reviews_count=2100,
                downloads="1.9M+",
                size_str="5 MB",
                package_name="clamtk",
                package_type="deb",
                source="Debian APT (.deb)",
                license="GPL-1.0+ / Artistic",
                website="https://gitlab.com/dave_m/clamtk"
            ),
        ]

        self._apps.clear()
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

    def get_apps_by_category(self, category: StoreCategory) -> List[AppItem]:
        """Alias for get_by_category, kept for controller compatibility."""
        return self.get_by_category(category)

    def get_installed_apps(self) -> List[AppItem]:
        return [a for a in self._apps.values() if a.is_installed]

    def get_updates_available(self) -> List[AppItem]:
        return [a for a in self._apps.values() if a.update_available]

    def get_editors_choice_apps(self) -> List[AppItem]:
        """Alias for get_editors_choice, kept for controller compatibility."""
        return self.get_editors_choice()

    def search(self, query: str) -> List[AppItem]:
        """Alias for search_apps, kept for controller compatibility."""
        return self.search_apps(query)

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

    def set_update_available(self, app_id: str, available: bool = True):
        """Mark a single app as having (or not having) an update available."""
        app = self._apps.get(app_id)
        if app:
            app.update_available = available

    def check_for_updates(self):
        """
        Check which installed apps have updates available.

        On Linux this would query real package repositories; on other platforms
        it uses a safe simulation so the Updates view is functional everywhere.
        """
        if sys.platform.startswith("linux"):
            # Real implementation would compare installed versions against repo versions.
            # For now we leave update_available as detected by the caller.
            return

        # Simulation / demo mode: mark a few popular apps as having updates available.
        # In production this would be replaced with real repository metadata.
        for app_id in ["code", "gimp", "vlc", "firefox", "obs-studio"]:
            app = self._apps.get(app_id)
            if app:
                app.update_available = True
