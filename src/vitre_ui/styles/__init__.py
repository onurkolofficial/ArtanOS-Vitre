# -*- coding: utf-8 -*-
"""
Vitre UI - Core Stylesheet & Theme CSS Assets
Provides access to standard Vitre stylesheet rules and design token substitutions.
"""
from pathlib import Path
from typing import Optional, Dict

STYLESHEET_PATH = Path(__file__).resolve().parent / "style.css"


def get_vitre_stylesheet() -> str:
    """Returns the raw CSS contents of the standard Vitre UI stylesheet."""
    try:
        return STYLESHEET_PATH.read_text(encoding="utf-8")
    except Exception:
        return ""


def render_vitre_stylesheet(replacements: Optional[Dict[str, str]] = None) -> str:
    """Returns the stylesheet with optional design token replacements applied."""
    css = get_vitre_stylesheet()
    if replacements:
        for k, v in replacements.items():
            css = css.replace(k, str(v))
    return css


__all__ = [
    "STYLESHEET_PATH",
    "get_vitre_stylesheet",
    "render_vitre_stylesheet",
]
