# -*- coding: utf-8 -*-
"""
Vitre Archive (vitre-archive) - Standalone Entry Point
Kullanım:
    vitre-archive [ARŞİV]
    vitre-archive --extract-to HEDEF ARŞİV
    vitre-archive --format zip --output OUT SOURCES...
"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _clean(p: str) -> Path:
    s = p.strip().strip("'").strip('"')
    if s.startswith("file://"):
        s = s[7:]
    return Path(s)


def main() -> int:
    from src.vitre_shell.core.i18n import _

    parser = argparse.ArgumentParser(
        description=_("Vitre Archive Manager - ZIP, RAR, TAR, 7Z, ISO"))
    parser.add_argument("file", nargs="?", default=None,
                        help=_("Archive file to open"))
    parser.add_argument("--extract-to", dest="extract_to", default=None,
                        help=_("Extract archive to directory (headless) and exit"))
    parser.add_argument("--extract-here", action="store_true",
                        help=_("Extract archive next to itself (headless) and exit"))
    parser.add_argument("--format", dest="fmt", default="zip",
                        help=_("Archive format for --output (zip, tar.gz, tar, tar.bz2, tar.xz, 7z)"))
    parser.add_argument("--output", dest="output", default=None,
                        help=_("Create archive at this path from SOURCES (headless)"))
    parser.add_argument("--password", dest="password", default=None,
                        help=_("Archive password (extract / zip, 7z create)"))
    parser.add_argument("sources", nargs="*", default=[],
                        help=_("Files to compress with --output"))
    args = parser.parse_args()

    # --- Başsız (headless) kip: bağlam menüsü hızlı işlemleri için ---
    if args.extract_to or args.extract_here or args.output:
        from src.vitre_archive.engine import ArchiveError, extract_archive, extract_here, create_archive

        try:
            if args.output:
                if not args.sources and not args.file:
                    print(_("No source files given."), file=sys.stderr)
                    return 2
                srcs = [_clean(s) for s in (args.sources or ([args.file] if args.file else []))]
                dest = create_archive(_clean(args.output), srcs, fmt=args.fmt,
                                      password=args.password)
                print(str(dest))
                return 0
            target = _clean(args.file or "")
            if args.extract_here:
                dest = extract_here(target, password=args.password)
            else:
                dest = extract_archive(target, _clean(args.extract_to),
                                       password=args.password)
            print(str(dest))
            return 0
        except ArchiveError as e:
            print(f"vitre-archive: {e}", file=sys.stderr)
            return 1

    # --- Grafiksel kip ---
    from PySide6.QtWidgets import QApplication

    from src.vitre_archive.window import VitreArchiveWindow
    try:
        from src.vitre_shell.services.cursor_service import install_global_cursor_filter
    except Exception:
        install_global_cursor_filter = None

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("vitre-archive")
    app.setDesktopFileName("vitre-archive.desktop")

    try:
        from src.vitre_shell.core.config import config
        from src.vitre_shell.core.i18n import set_language
        from src.vitre_shell.core.theme import Theme
        set_language(config.get("locale", "auto"))
        theme = Theme(config)
        theme.apply(app)
    except Exception:
        pass

    try:
        if install_global_cursor_filter:
            install_global_cursor_filter(app)
    except Exception:
        pass

    initial = None
    if args.file:
        cand = _clean(args.file)
        if cand.exists() and cand.is_file():
            initial = cand

    win = VitreArchiveWindow(initial_archive=initial)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
