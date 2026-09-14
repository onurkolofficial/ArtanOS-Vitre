#!/usr/bin/env python3
"""
Arvit compositor build & .deb packager (F1 MVP).

Linux-only: compiles arvit/ with Meson/Ninja against wlroots 0.18 and wraps
the resulting binary into dist/arvit_<version>_amd64.deb using the shared
pure-Python .deb writer from build_deb.py.

Usage:
    python3 scripts/build_arvit.py            # build binary + package .deb
    python3 scripts/build_arvit.py --build-only
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

ARVIT_SRC = PROJECT_ROOT / "arvit"
ARVIT_BUILD = ARVIT_SRC / "build"
ARVIT_BIN = ARVIT_BUILD / "arvit"


def read_version() -> str:
    text = (ARVIT_SRC / "meson.build").read_text(encoding="utf-8")
    m = re.search(r"version\s*:\s*'([^']+)'", text)
    return m.group(1) if m else "0.1.0"


def build_binary() -> Path:
    if sys.platform == "win32":
        raise SystemExit("build_arvit.py requires Linux (meson + wlroots).")
    for tool in ("meson", "ninja", "gcc", "pkg-config"):
        if shutil.which(tool) is None:
            raise SystemExit(f"Missing build tool: {tool}")
    if not (ARVIT_BUILD / "build.ninja").exists():
        subprocess.run(
            ["meson", "setup", "build"], cwd=ARVIT_SRC, check=True
        )
    subprocess.run(["ninja", "-C", str(ARVIT_BUILD)], check=True)
    if not ARVIT_BIN.is_file():
        raise SystemExit("Meson build finished but arvit binary is missing.")
    return ARVIT_BIN


def build_deb() -> Path:
    from scripts.build_deb import DEB_VERSION, build_package

    version = read_version()
    deb_version = f"{version}-1"
    _ = DEB_VERSION  # manifest version stays authoritative for Python pkgs
    pkg = {
        "name": "arvit",
        "section": "x11",
        "arch": "amd64",
        "summary": "Arvit Wayland Compositor for Artan Linux",
        "body": "Minimal wlroots-based display server / compositor (F1 MVP) "
                "that hosts the Vitre desktop shell.",
        "depends": "libwlroots-0.18 | libwlroots, libwayland-server0, "
                   "libxkbcommon0, libseat1 | seatd, xwayland",
        "files": [
            (str(ARVIT_BIN.relative_to(PROJECT_ROOT)), "usr/bin", True),
        ],
    }
    return build_package(pkg, deb_version)


def main() -> int:
    build_only = "--build-only" in sys.argv
    binary = build_binary()
    print(f"  [OK] arvit binary -> {binary}")
    if build_only:
        return 0
    deb = build_deb()
    print(f"  [OK] arvit deb     -> {deb}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
