"""
Vitre Desktop Environment - Native Qt6 Theme
Reads the shared Artan Linux configuration, exposes color tokens, and loads
the external stylesheet from src/vitre_shell/style.css with dynamic token replacement.
"""

from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QPalette, QFont


class Theme:
    def __init__(self, config):
        self.config = config
        t = config.get("theme", {})
        self.mode = t.get("mode", "dark")
        
        # Color palettes matching Web style.css tokens
        if self.mode == "light":
            self.bg = t.get("backgroundColorLight", "#f4f4f5")
            # Increased transparency — light theme only (panels/menus are more transparent)
            self.surface = t.get("surfaceColorLight", "rgba(255, 255, 255, 0.42)")
            self.surface_solid = "#ffffff"
            self.surface_hover = "rgba(255, 255, 255, 0.58)"
            self.surface_active = "rgba(235, 235, 238, 0.72)"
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

        self.accent = t.get("accentColor", "#3b82f6")
        self.accent_secondary = "#6366f1"
        self.accent_start = t.get("accentGradientStart", "#2563eb")
        self.accent_end = t.get("accentGradientEnd", "#4f46e5")
        self.accent_glow = "rgba(37, 99, 235, 0.35)"
        self.danger = "#ef4444"
        self.warning = "#f59e0b"
        self.success = "#10b981"

        self.font_family = t.get("fontFamily", "Inter, Ubuntu, sans-serif")
        self.panel_height = int(config.get("panel.height", 44))
        self.dock_height = int(config.get("dock.size", 52))
        self.radius_sm = 4
        self.radius_md = 6
        self.radius_lg = 8
        self.radius = int(t.get("borderRadius", self.radius_md))
        self.blur = bool(t.get("blurEnabled", t.get("blur", True)))

        if self.blur:
            self.menu_bg = "rgba(18, 22, 34, 0.80)" if self.mode == "dark" else "rgba(255, 255, 255, 0.82)"
            self.menu_border = "rgba(255, 255, 255, 0.16)" if self.mode == "dark" else "rgba(0, 0, 0, 0.10)"
        else:
            self.menu_bg = "rgba(15, 23, 42, 0.98)" if self.mode == "dark" else "#ffffff"
            self.menu_border = "rgba(255, 255, 255, 0.14)" if self.mode == "dark" else "rgba(0, 0, 0, 0.12)"

    # ---- helpers ----
    def translucent(self, hex_color: str, alpha: float) -> str:
        if hex_color.startswith("rgba"):
            return hex_color
        c = QColor(hex_color)
        return f"rgba({c.red()},{c.green()},{c.blue()},{alpha})"

    def icon_color(self) -> str:
        return self.text if self.mode == "dark" else "#111111"

    # ---- global stylesheet loaded from style.css ----
    def stylesheet(self) -> str:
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

        return compiled_css

    def apply(self, app: QApplication) -> None:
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
        font.setFamily(self.font_family.split(",")[0].strip())
        font.setPointSize(10)
        app.setFont(font)

        try:
            from src.vitre_shell.qvitre.menu import install_vitre_context_menu_filter
            install_vitre_context_menu_filter(app)
        except Exception:
            pass

        try:
            from src.vitre_shell.qvitre.tooltip import install_vitre_tooltip_filter
            install_vitre_tooltip_filter(app)
        except Exception:
            pass
