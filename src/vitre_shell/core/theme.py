"""
Vitre Desktop Environment - Native Qt6 Theme
Reads the shared Artan Linux configuration, exposes color tokens, and loads
the external stylesheet from src/vitre_shell/style.css with dynamic token replacement.
"""

from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QPalette, QFont, QFontDatabase


# Default font family fallback stack with full Unicode, CJK, Indic, Thai & Arabic coverage
DEFAULT_FONT_STACK = [
    "Inter",
    # Devanagari (Hindi)
    "Noto Sans Devanagari", "Nirmala UI", "Mangal", "Lohit Devanagari", "Gargi", "Samyak Devanagari", "Nakula", "Sahadeva",
    # Thai
    "Noto Sans Thai", "Leelawadee UI", "Leelawadee", "Garuda", "Loma", "Waree", "Kinnari", "Norasi", "Umpush",
    # Korean (Hangul)
    "Noto Sans CJK KR", "NanumGothic", "Malgun Gothic", "Apple SD Gothic Neo", "Batang", "Gulim",
    # Chinese (Simplified & Traditional)
    "Noto Sans CJK SC", "Noto Sans CJK TC", "Microsoft YaHei", "PingFang SC", "SimHei",
    # Japanese
    "Noto Sans CJK JP", "Meiryo", "Yu Gothic", "Hiragino Sans",
    # Arabic / Persian
    "Noto Sans Arabic", "Segoe UI", "Tahoma",
    # Universal Linux fallbacks
    "Ubuntu", "DejaVu Sans", "sans-serif",
]

_CJK_FONTS_LOADED = False

# Performance caches for theme switching (avoid 5-6s freeze)
_RAW_CSS_CACHE: str | None = None
_STYLESHEET_CACHE: dict[str, str] = {}
_LAST_APPLIED_KEY: str | None = None


def load_unicode_fallback_fonts():
    """Dynamically loads Korean, CJK, Devanagari/Hindi, Thai, Arabic and Unicode fallback fonts into QFontDatabase."""
    global _CJK_FONTS_LOADED
    if _CJK_FONTS_LOADED:
        return
    _CJK_FONTS_LOADED = True

    candidate_paths = [
        # WSL Windows fonts mount (enables immediate Hindi, Thai, Korean & CJK rendering in WSL)
        # Devanagari / Hindi
        "/mnt/c/Windows/Fonts/Nirmala.ttc",
        "/mnt/c/Windows/Fonts/NirmalaB.ttf",
        "/mnt/c/Windows/Fonts/NirmalaS.ttf",
        "/mnt/c/Windows/Fonts/mangal.ttf",
        "/mnt/c/Windows/Fonts/mangalb.ttf",
        # Thai
        "/mnt/c/Windows/Fonts/LeelawUI.ttf",
        "/mnt/c/Windows/Fonts/LeelawUIR.ttf",
        "/mnt/c/Windows/Fonts/Leelawdb.ttf",
        "/mnt/c/Windows/Fonts/LEELAWAD.TTF",
        "/mnt/c/Windows/Fonts/LEELAWDB.TTF",
        # Korean & CJK & Emoji & Arabic
        "/mnt/c/Windows/Fonts/malgun.ttf",
        "/mnt/c/Windows/Fonts/malgunbd.ttf",
        "/mnt/c/Windows/Fonts/msyh.ttc",
        "/mnt/c/Windows/Fonts/meiryo.ttc",
        "/mnt/c/Windows/Fonts/tahoma.ttf",
        "/mnt/c/Windows/Fonts/tahomabd.ttf",
        "/mnt/c/Windows/Fonts/seguiemj.ttf",
        # Windows native paths
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arial.ttf",
        # Devanagari / Hindi
        "C:/Windows/Fonts/Nirmala.ttc",
        "C:/Windows/Fonts/NirmalaB.ttf",
        "C:/Windows/Fonts/NirmalaS.ttf",
        "C:/Windows/Fonts/mangal.ttf",
        "C:/Windows/Fonts/mangalb.ttf",
        # Thai
        "C:/Windows/Fonts/LeelawUI.ttf",
        "C:/Windows/Fonts/LeelawUIR.ttf",
        "C:/Windows/Fonts/Leelawdb.ttf",
        "C:/Windows/Fonts/LEELAWAD.TTF",
        "C:/Windows/Fonts/LEELAWDB.TTF",
        # Korean & CJK & Emoji & Arabic
        "C:/Windows/Fonts/malgun.ttf",
        "C:/Windows/Fonts/malgunbd.ttf",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/meiryo.ttc",
        "C:/Windows/Fonts/tahoma.ttf",
        "C:/Windows/Fonts/tahomabd.ttf",
        "C:/Windows/Fonts/seguiemj.ttf",
        # Debian / Linux system font paths
        # Korean
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
        # CJK
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        # Thai (fonts-thai-tlwg & Noto)
        "/usr/share/fonts/truetype/tlwg/Garuda.ttf",
        "/usr/share/fonts/truetype/tlwg/Loma.ttf",
        "/usr/share/fonts/truetype/tlwg/Waree.ttf",
        "/usr/share/fonts/truetype/tlwg/Kinnari.ttf",
        "/usr/share/fonts/truetype/tlwg/Norasi.ttf",
        "/usr/share/fonts/truetype/tlwg/Umpush.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansThai-Regular.otf",
        # Devanagari / Hindi (fonts-deva & Noto)
        "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
        "/usr/share/fonts/truetype/gargi/Gargi.ttf",
        "/usr/share/fonts/truetype/gargi/gargi.ttf",
        "/usr/share/fonts/truetype/samyak-fonts/Samyak-Devanagari.ttf",
        "/usr/share/fonts/truetype/nakula/nakula.ttf",
        "/usr/share/fonts/truetype/sahadeva/sahadeva.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.otf",
    ]
    for p in candidate_paths:
        try:
            if Path(p).is_file():
                QFontDatabase.addApplicationFont(str(p))
        except Exception:
            pass

    # Directory scans for dynamic discovery in Linux systems
    scan_dirs = [
        Path("/usr/share/fonts/truetype/tlwg"),
        Path("/usr/share/fonts/truetype/lohit-devanagari"),
        Path("/usr/share/fonts/truetype/gargi"),
        Path("/usr/share/fonts/truetype/nanum"),
    ]
    for d in scan_dirs:
        try:
            if d.is_dir():
                for f in d.glob("*.[to]tf"):
                    try:
                        QFontDatabase.addApplicationFont(str(f))
                    except Exception:
                        pass
        except Exception:
            pass


class Theme:
    def __init__(self, config):
        self.config = config
        t = config.get("theme", {}) if config else {}
        self._mode = t.get("mode", "dark")
        self._blur = bool(t.get("blurEnabled", t.get("blur", True)))
        self._load_mode_tokens()

        self.accent = t.get("accentColor", "#3b82f6")
        self.accent_secondary = "#6366f1"
        self.accent_start = t.get("accentGradientStart", "#2563eb")
        self.accent_end = t.get("accentGradientEnd", "#4f46e5")
        self.accent_glow = "rgba(37, 99, 235, 0.35)"
        self.danger = "#ef4444"
        self.warning = "#f59e0b"
        self.success = "#10b981"

        user_font = t.get("fontFamily", None)
        if user_font:
            self.font_families = [f.strip().strip("'\"") for f in user_font.split(",") if f.strip()]
            for df in DEFAULT_FONT_STACK:
                if df not in self.font_families:
                    self.font_families.append(df)
        else:
            self.font_families = list(DEFAULT_FONT_STACK)

        self.font_family = ", ".join([f'"{f}"' if " " in f else f for f in self.font_families])
        self.panel_height = int(config.get("panel.height", 44)) if config else 44
        self.dock_height = int(config.get("dock.size", 52)) if config else 52
        self.radius_sm = 4
        self.radius_md = 6
        self.radius_lg = 8
        self.radius = int(t.get("borderRadius", self.radius_md))

    @property
    def mode(self) -> str:
        return getattr(self, "_mode", "dark")

    @mode.setter
    def mode(self, val: str):
        self._mode = str(val).lower()
        self._load_mode_tokens()

    def _load_mode_tokens(self):
        t = self.config.get("theme", {}) if hasattr(self, "config") and self.config else {}
        # Color palettes matching Web style.css tokens
        if self._mode == "light":
            self.bg = t.get("backgroundColorLight", "#f4f4f5")
            # Increased transparency — light theme only (panels/menus are more transparent)
            self.surface = t.get("surfaceColorLight", "rgba(255, 255, 255, 0.58)")
            self.surface_solid = "#ffffff"
            self.surface_hover = "rgba(255, 255, 255, 0.70)"
            self.surface_active = "rgba(235, 235, 238, 0.85)"
            self.border = t.get("surfaceBorderLight", "rgba(0, 0, 0, 0.09)")
            self.border_bright = "rgba(0, 0, 0, 0.14)"
            self.text = t.get("textColorLight", "#09090b")
            self.text_secondary = t.get("textSecondaryLight", "#334155")
            self.text_muted = "#475569"
            self.placeholder_color = "#475569"
            self.ws_bg = "rgba(255, 255, 255, 0.32)"
            self.ws_dot_bg = "rgba(0, 0, 0, 0.04)"
            self.pill_bg = "rgba(255, 255, 255, 0.34)"
            self.btn_bg = "rgba(255, 255, 255, 0.34)"
        else:
            self.bg = t.get("backgroundColorDark", t.get("backgroundColor", "#000000"))
            self.surface = t.get("surfaceColorDark", t.get("surfaceColor", "rgba(18, 18, 18, 0.65)"))
            self.surface_solid = "#141414"
            self.surface_hover = "rgba(42, 42, 42, 0.85)"
            self.surface_active = "#262626"
            self.border = t.get("surfaceBorderDark", t.get("surfaceBorder", "rgba(255, 255, 255, 0.12)"))
            self.border_bright = "rgba(255, 255, 255, 0.22)"
            self.text = t.get("textColorDark", t.get("textColor", "#ffffff"))
            self.text_secondary = t.get("textSecondaryDark", t.get("textSecondary", "#a1a1aa"))
            self.text_muted = "#71717a"
            self.placeholder_color = "rgba(255, 255, 255, 0.45)"
            self.ws_bg = "rgba(0, 0, 0, 0.20)"
            self.ws_dot_bg = "rgba(255, 255, 255, 0.10)"
            self.pill_bg = "rgba(255, 255, 255, 0.05)"
            self.btn_bg = "rgba(255, 255, 255, 0.05)"

        if getattr(self, "blur", True):
            self.menu_bg = "rgba(18, 22, 34, 0.80)" if self._mode == "dark" else "rgba(255, 255, 255, 0.82)"
            self.menu_border = "rgba(255, 255, 255, 0.16)" if self._mode == "dark" else "rgba(0, 0, 0, 0.10)"
        else:
            self.menu_bg = "rgba(15, 23, 42, 0.98)" if self._mode == "dark" else "#ffffff"
            self.menu_border = "rgba(255, 255, 255, 0.14)" if self._mode == "dark" else "rgba(0, 0, 0, 0.12)"

        # Vitre UI Core Palette Tokens integration
        try:
            from src.vitre_ui import DARK_PALETTE, LIGHT_PALETTE
            palette = LIGHT_PALETTE if self._mode == "light" else DARK_PALETTE
            self.shell_panel_bg = palette.shell_panel_bg
            self.shell_panel_border = palette.shell_panel_border
            self.shell_pill_bg = palette.shell_pill_bg
            self.shell_pill_hover = palette.shell_pill_hover
            self.shell_pill_border = palette.shell_pill_border
            self.shell_dock_bg = palette.shell_dock_bg
            self.shell_dock_hover = palette.shell_dock_hover
            self.shell_dock_indicator = palette.shell_dock_indicator
            self.shell_badge_bg = palette.shell_badge_bg
            self.shell_badge_text = palette.shell_badge_text
            self.shell_flyout_bg = palette.shell_flyout_bg
            self.shell_text = palette.shell_text
            self.shell_text_secondary = palette.shell_text_secondary
        except Exception:
            pass


    @property
    def blur(self) -> bool:
        try:
            from src.vitre_shell.services.battery import battery_service
            if getattr(battery_service, "power_profile", None) == "power-saver":
                return False
        except Exception:
            pass
        if hasattr(self, "config") and self.config:
            return bool(self.config.get("theme.blurEnabled", self.config.get("theme.blur", True)))
        return getattr(self, "_blur", True)

    @blur.setter
    def blur(self, val: bool):
        self._blur = bool(val)

    # ---- helpers ----
    def translucent(self, hex_color: str, alpha: float) -> str:
        if hex_color.startswith("rgba"):
            return hex_color
        c = QColor(hex_color)
        return f"rgba({c.red()},{c.green()},{c.blue()},{alpha})"

    def icon_color(self) -> str:
        return self.text if self.mode == "dark" else "#111111"

    @property
    def card_bg(self) -> str:
        return getattr(self, "surface_hover", "rgba(255, 255, 255, 0.10)")

    @property
    def card_border(self) -> str:
        return getattr(self, "border", "rgba(255, 255, 255, 0.15)")

    @property
    def hover_bg(self) -> str:
        return getattr(self, "surface_active", "rgba(255, 255, 255, 0.18)")

    # ---- global stylesheet loaded from style.css ----
    def _cache_key(self) -> str:
        """Cache key for compiled stylesheet (mode + relevant tokens)."""
        try:
            return f"{self.mode}|{self.bg}|{self.surface}|{self.surface_solid}|{self.border}|{self.text}|{self.accent}|{self.font_family}|{self.panel_height}|{self.radius}|{self.menu_bg}"
        except Exception:
            return self.mode

    def stylesheet(self) -> str:
        global _RAW_CSS_CACHE, _STYLESHEET_CACHE
        # Cache raw CSS file content (20KB read) — only read once
        if _RAW_CSS_CACHE is None:
            try:
                from src.vitre_ui.styles import STYLESHEET_PATH
                css_file = STYLESHEET_PATH
            except Exception:
                css_file = Path(__file__).resolve().parent / "style.css"
            raw_css = ""
            if css_file.exists():
                try:
                    raw_css = css_file.read_text(encoding="utf-8")
                except Exception:
                    raw_css = ""
            if not raw_css:
                raw_css = """
            QWidget { color: var(--text-main); font-family: var(--font-family); font-size: 13px; }
            """
            _RAW_CSS_CACHE = raw_css
        else:
            raw_css = _RAW_CSS_CACHE

        # Use compiled cache per theme key
        key = self._cache_key()
        if key in _STYLESHEET_CACHE:
            return _STYLESHEET_CACHE[key]

        replacements = {
            "var(--bg-color)": self.bg,
            "var(--surface-glass)": self.surface,
            "var(--surface-solid)": self.surface_solid,
            "var(--surface-hover)": self.surface_hover,
            "var(--surface-active)": self.surface_active,
            "var(--surface-border)": self.border,
            "var(--surface-border-bright)": self.border_bright,
            "var(--menu-bg)": self.menu_bg,
            "var(--menu-border)": self.menu_border,
            "var(--accent-primary)": self.accent,
            "var(--accent-secondary)": self.accent_secondary,
            "var(--accent-gradient)": f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {self.accent_start}, stop:1 {self.accent_end})",
            "var(--accent-glow)": self.accent_glow,
            "var(--text-main)": self.text,
            "var(--text-secondary)": self.text_secondary,
            "var(--text-muted)": self.text_muted,
            "var(--text-placeholder)": self.placeholder_color,
            "var(--font-family)": self.font_family,
            "var(--btn-bg)": self.btn_bg,
            "var(--ws-bg)": self.ws_bg,
            "var(--ws-dot-bg)": self.ws_dot_bg,
            "var(--pill-bg)": self.pill_bg,
            "var(--danger)": self.danger,
        }

        compiled_css = raw_css
        for var_name, val in replacements.items():
            compiled_css = compiled_css.replace(var_name, str(val))

        _STYLESHEET_CACHE[key] = compiled_css
        # Keep cache bounded
        if len(_STYLESHEET_CACHE) > 8:
            oldest = next(iter(_STYLESHEET_CACHE))
            _STYLESHEET_CACHE.pop(oldest, None)
        return compiled_css

    def apply(self, app: QApplication) -> None:
        global _LAST_APPLIED_KEY
        # Debounce: if same theme already applied, skip heavy setStyleSheet/setPalette
        cur_key = self._cache_key()
        if _LAST_APPLIED_KEY == cur_key:
            return
        _LAST_APPLIED_KEY = cur_key
        load_unicode_fallback_fonts()
        # Use cached stylesheet
        app.setStyleSheet(self.stylesheet())
        palette = QPalette()
        base = QColor(self.bg)
        if self.mode == "light":
            palette.setColor(QPalette.Window, base)
            palette.setColor(QPalette.WindowText, QColor("#111111"))
            palette.setColor(QPalette.Base, QColor(self.surface_solid))
            palette.setColor(QPalette.Text, QColor("#111111"))
            palette.setColor(QPalette.Button, base)
            palette.setColor(QPalette.ButtonText, QColor("#111111"))
            palette.setColor(QPalette.PlaceholderText, QColor(self.placeholder_color))
            palette.setColor(QPalette.Disabled, QPalette.PlaceholderText, QColor("rgba(15, 23, 42, 0.30)"))
            palette.setColor(QPalette.Disabled, QPalette.Text, QColor("rgba(15, 23, 42, 0.38)"))
            palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("rgba(15, 23, 42, 0.38)"))
        else:
            palette.setColor(QPalette.Window, base)
            palette.setColor(QPalette.WindowText, QColor(self.text))
            palette.setColor(QPalette.Base, QColor(self.surface_solid))
            palette.setColor(QPalette.Text, QColor(self.text))
            palette.setColor(QPalette.Button, base)
            palette.setColor(QPalette.ButtonText, QColor(self.text))
            palette.setColor(QPalette.PlaceholderText, QColor(self.placeholder_color))
            palette.setColor(QPalette.Disabled, QPalette.PlaceholderText, QColor("rgba(255, 255, 255, 0.25)"))
            palette.setColor(QPalette.Disabled, QPalette.Text, QColor("rgba(255, 255, 255, 0.30)"))
            palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("rgba(255, 255, 255, 0.30)"))
        palette.setColor(QPalette.Highlight, QColor(self.accent))
        palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        app.setPalette(palette)
        font = QFont()
        font.setFamilies(self.font_families)
        font.setPointSize(10)
        app.setFont(font)

        try:
            from src.vitre_ui.controls.menu import install_vitre_context_menu_filter
            install_vitre_context_menu_filter(app)
        except Exception:
            pass

        try:
            from src.vitre_ui.dialogs.tooltip import install_vitre_tooltip_filter
            install_vitre_tooltip_filter(app)
        except Exception:
            pass

        try:
            from src.vitre_ui.core.theme import VitreTheme, ThemeMode
            VitreTheme.set_mode(ThemeMode.LIGHT if self.mode == "light" else ThemeMode.DARK, sync_config=False)
        except Exception:
            pass
