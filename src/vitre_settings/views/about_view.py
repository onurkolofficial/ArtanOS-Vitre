"""
Vitre Settings - About Artan Linux View (Artan Linux Hakkında)
Features an authentic, modern Neofetch dashboard alongside detailed OS, hardware, and developer sections.
"""

import os
import subprocess
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QGridLayout, QProgressBar, QApplication, QSizePolicy
)
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QPainter, QPainterPath, QLinearGradient, QColor, QPen, QBrush
from src.vitre_settings.widgets.cards import SettingCard, StatusBadge
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.system_info import system_info_service
from src.vitre_shell.services.neofetch import neofetch_service
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


class ArtanPrismLogoWidget(QWidget):
    """Renders a high-resolution vector Artan Linux delta prism with smooth glowing gradient."""
    def __init__(self, size: int = 110, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())

        path = QPainterPath()
        # Outer triangle
        path.moveTo(w * 0.5, h * 0.08)
        path.lineTo(w * 0.08, h * 0.88)
        path.lineTo(w * 0.92, h * 0.88)
        path.closeSubpath()

        # Inner triangle
        path.moveTo(w * 0.5, h * 0.30)
        path.lineTo(w * 0.76, h * 0.76)
        path.lineTo(w * 0.24, h * 0.76)
        path.closeSubpath()
        path.setFillRule(Qt.FillRule.OddEvenFill)

        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0.0, QColor("#38bdf8"))
        grad.setColorAt(0.5, QColor("#2563eb"))
        grad.setColorAt(1.0, QColor("#6366f1"))

        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)


class NeofetchPaletteWidget(QWidget):
    """Displays 16 terminal color blocks in two rows matching classic Neofetch output."""
    COLORS_STD = ["#1e293b", "#ef4444", "#10b981", "#f59e0b", "#3b82f6", "#a855f7", "#06b6d4", "#cbd5e1"]
    COLORS_BRIGHT = ["#64748b", "#f87171", "#34d399", "#fbbf24", "#60a5fa", "#c084fc", "#22d3ee", "#ffffff"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(34)
        self.setFixedWidth(160)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        size = 14
        spacing = 5
        start_x = 4

        # Row 1: Standard ANSI
        for i, hex_c in enumerate(self.COLORS_STD):
            x = start_x + i * (size + spacing)
            y = 2
            painter.setBrush(QBrush(QColor(hex_c)))
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
            painter.drawRoundedRect(x, y, size, size, 3, 3)

        # Row 2: Bright ANSI
        for i, hex_c in enumerate(self.COLORS_BRIGHT):
            x = start_x + i * (size + spacing)
            y = 18
            painter.setBrush(QBrush(QColor(hex_c)))
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
            painter.drawRoundedRect(x, y, size, size, 3, 3)


class NeofetchCard(QFrame):
    """
    Modern frosted glass Neofetch dashboard featuring Artan Linux prism logo,
    system specifications grid, terminal color swatches, RAM bar, and quick action buttons.
    """
    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()
        self.refresh_data()

    def _init_ui(self):
        tokens = get_theme_tokens(self.theme)
        self.setObjectName("neofetchCard")
        self.setStyleSheet(f"""
            QFrame#neofetchCard {{
                background: {tokens['card_bg']};
                border: 1px solid {tokens['card_border']};
                border-radius: 14px;
            }}
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 16)
        main_layout.setSpacing(12)

        # 1. Terminal Window Header Bar (dots + title + actions)
        term_bar = QHBoxLayout()
        term_bar.setContentsMargins(0, 0, 0, 4)
        term_bar.setSpacing(8)

        # Terminal Dots (● ● ●)
        dots_layout = QHBoxLayout()
        dots_layout.setSpacing(6)
        for dot_color in ["#ef4444", "#f59e0b", "#10b981"]:
            dot = QLabel()
            dot.setFixedSize(10, 10)
            dot.setStyleSheet(f"background: {dot_color}; border-radius: 5px; border: none;")
            dots_layout.addWidget(dot)
        term_bar.addLayout(dots_layout)

        # Prompt Title: user@hostname: ~ (artanfetch)
        self.lbl_term_title = QLabel("artan@artan-desktop: ~ (artanfetch)")
        self.lbl_term_title.setMinimumWidth(0)
        self.lbl_term_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_term_title.setStyleSheet(f"""
            font-family: monospace, "Fira Code", "Courier New";
            font-size: 11.5px;
            font-weight: 600;
            color: {tokens.get('accent', '#38bdf8')};
            background: transparent;
            border: none;
            margin-left: 6px;
        """)
        term_bar.addWidget(self.lbl_term_title)
        term_bar.addStretch(1)

        # Action: Copy Text Output Button
        self.btn_copy = QPushButton("  " + _("Copy Output"))
        self.btn_copy.setCursor(Qt.PointingHandCursor)
        self.btn_copy.setIcon(SvgIconHelper.fixed_icon("copy", tokens['btn_text'], 13))
        self.btn_copy.setIconSize(QSize(13, 13))
        self.btn_copy.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 4px 10px;
                border-radius: 6px;
                font-size: 11.5px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        self.btn_copy.clicked.connect(self._on_copy_text)
        term_bar.addWidget(self.btn_copy)

        # Action: Open in Terminal Button
        self.btn_open_term = QPushButton("  " + _("Open in Terminal"))
        self.btn_open_term.setCursor(Qt.PointingHandCursor)
        self.btn_open_term.setIcon(SvgIconHelper.fixed_icon("terminal", tokens['btn_text'], 13))
        self.btn_open_term.setIconSize(QSize(13, 13))
        self.btn_open_term.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 4px 10px;
                border-radius: 6px;
                font-size: 11.5px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        self.btn_open_term.clicked.connect(self._on_open_in_terminal)
        term_bar.addWidget(self.btn_open_term)

        # Action: Refresh Button
        self.btn_refresh = QPushButton()
        self.btn_refresh.setFixedSize(26, 26)
        self.btn_refresh.setToolTip(_("Refresh"))
        self.btn_refresh.setCursor(Qt.PointingHandCursor)
        self.btn_refresh.setIcon(SvgIconHelper.fixed_icon("refresh", tokens['btn_text'], 13))
        self.btn_refresh.setIconSize(QSize(13, 13))
        self.btn_refresh.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
            }}
        """)
        self.btn_refresh.clicked.connect(self.refresh_data)
        term_bar.addWidget(self.btn_refresh)

        main_layout.addLayout(term_bar)

        # Horizontal separator
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"background: {tokens['card_border']}; max-height: 1px; border: none;")
        main_layout.addWidget(sep)

        # 2. Content Row (Left: Logo + Palette | Right: Neofetch Specs)
        content_row = QHBoxLayout()
        content_row.setSpacing(24)
        content_row.setContentsMargins(4, 8, 4, 4)

        # Left Column: Logo + Brand + Palette
        left_col = QVBoxLayout()
        left_col.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        left_col.setSpacing(8)

        self.logo_widget = ArtanPrismLogoWidget(110)
        left_col.addWidget(self.logo_widget, 0, Qt.AlignHCenter)

        self.lbl_brand_name = QLabel("Artan Linux 1.0.0.202610")
        self.lbl_brand_name.setWordWrap(True)
        self.lbl_brand_name.setMinimumWidth(0)
        self.lbl_brand_name.setAlignment(Qt.AlignCenter)
        self.lbl_brand_name.setStyleSheet(f"""
            font-size: 13.5px;
            font-weight: 700;
            color: {tokens['text_main']};
            background: transparent;
            border: none;
        """)
        left_col.addWidget(self.lbl_brand_name, 0, Qt.AlignHCenter)

        self.lbl_brand_sub = QLabel("Vitre Desktop Environment")
        self.lbl_brand_sub.setWordWrap(True)
        self.lbl_brand_sub.setMinimumWidth(0)
        self.lbl_brand_sub.setAlignment(Qt.AlignCenter)
        self.lbl_brand_sub.setStyleSheet(f"""
            font-size: 11px;
            color: {tokens['text_secondary']};
            background: transparent;
            border: none;
        """)
        left_col.addWidget(self.lbl_brand_sub, 0, Qt.AlignHCenter)

        left_col.addSpacing(6)
        self.palette_widget = NeofetchPaletteWidget()
        left_col.addWidget(self.palette_widget, 0, Qt.AlignHCenter)
        left_col.addStretch(1)

        content_row.addLayout(left_col, 0)

        # Right Column: Neofetch Specs Grid
        right_col = QVBoxLayout()
        right_col.setSpacing(8)

        # Header user@host
        self.lbl_user_host = QLabel("artan@artan-desktop")
        self.lbl_user_host.setWordWrap(True)
        self.lbl_user_host.setMinimumWidth(0)
        self.lbl_user_host.setStyleSheet(f"""
            font-size: 14px;
            font-weight: 700;
            color: {tokens.get('accent', '#38bdf8')};
            background: transparent;
            border: none;
        """)
        right_col.addWidget(self.lbl_user_host)

        # Spec Rows Grid
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(0, 0)
        self.grid.setColumnStretch(1, 1)

        self.spec_labels = {}
        self.field_key_labels = {}
        self.field_keys = [
            ("developer", "Developer:"),
            ("country", "Country:"),
            ("os", "Operating System:"),
            ("host", "Device Name (Hostname):"),
            ("kernel", "Linux Kernel:"),
            ("uptime", "Uptime:"),
            ("packages", "Packages (dpkg):"),
            ("shell", "Desktop Shell:"),
            ("resolution", "Resolution:"),
            ("de", "Desktop Shell:"),
            ("wm", "Window Manager:"),
            ("theme", "Theme:"),
            ("cpu", "Processor (CPU):"),
            ("gpu", "Graphics Card (GPU):"),
            ("memory", "Memory (RAM):"),
            ("disk", "Storage Space:"),
        ]

        tokens_sec = tokens['text_secondary']
        tokens_main = tokens['text_main']

        # RAM visual mini progress bar
        self.mem_bar = QProgressBar()
        self.mem_bar.setFixedSize(110, 7)
        self.mem_bar.setTextVisible(False)
        self.mem_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {tokens['card_border']};
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #38bdf8, stop:1 #2563eb);
                border-radius: 3px;
            }}
        """)

        for row, (key, label_key) in enumerate(self.field_keys):
            lbl_key = QLabel(f"<b>{_(label_key)}</b>")
            lbl_key.setStyleSheet(f"font-size: 11.5px; color: {tokens_sec}; background: transparent; border: none;")
            lbl_key.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
            self.field_key_labels[key] = lbl_key
            
            lbl_val = QLabel("—")
            lbl_val.setStyleSheet(f"font-size: 11.5px; color: {tokens_main}; background: transparent; border: none;")
            lbl_val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lbl_val.setWordWrap(True)
            lbl_val.setMinimumWidth(0)
            lbl_val.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

            self.grid.addWidget(lbl_key, row, 0)
            if key == "memory":
                mem_cell = QWidget()
                mem_cell.setStyleSheet("background: transparent; border: none;")
                mem_h = QHBoxLayout(mem_cell)
                mem_h.setContentsMargins(0, 0, 0, 0)
                mem_h.setSpacing(10)
                mem_h.addWidget(lbl_val)
                mem_h.addWidget(self.mem_bar)
                mem_h.addStretch(1)
                self.grid.addWidget(mem_cell, row, 1)
            else:
                self.grid.addWidget(lbl_val, row, 1)

            self.spec_labels[key] = lbl_val

        right_col.addLayout(self.grid)
        content_row.addLayout(right_col, 1)

        main_layout.addLayout(content_row)

    def refresh_data(self):
        """Re-queries neofetch service and updates GUI labels."""
        info = neofetch_service.get_info()

        user = info.get("user", "artan")
        host = info.get("hostname", "artan-pc")
        self.lbl_term_title.setText(f"{user}@{host}: ~ (artanfetch)")
        self.lbl_user_host.setText(f"{user}@{host}")

        # Update spec values
        if "os" in self.spec_labels:
            self.spec_labels["os"].setText(info.get("os", "Artan Linux 1.0.0.202610 (Vitre DE)"))
        if "developer" in self.spec_labels:
            self.spec_labels["developer"].setText(info.get("dev_developer", "Onur KOL"))
        if "country" in self.spec_labels:
            self.spec_labels["country"].setText(info.get("dev_country", "Turkey (Türkiye)"))  
        if "host" in self.spec_labels:
            self.spec_labels["host"].setText(info.get("host", "Artan Linux Desktop PC"))
        if "kernel" in self.spec_labels:
            self.spec_labels["kernel"].setText(info.get("kernel", "6.18.33-artan-amd64"))
        if "uptime" in self.spec_labels:
            self.spec_labels["uptime"].setText(info.get("uptime", "4s 12dk"))
        if "packages" in self.spec_labels:
            self.spec_labels["packages"].setText(info.get("packages", "1420 (dpkg)"))
        if "shell" in self.spec_labels:
            self.spec_labels["shell"].setText(info.get("shell", "bash 5.2"))
        if "resolution" in self.spec_labels:
            self.spec_labels["resolution"].setText(info.get("resolution", "1920x1080"))
        if "de" in self.spec_labels:
            self.spec_labels["de"].setText(info.get("de", "Vitre Shell (Qt6 / PySide6)"))
        if "wm" in self.spec_labels:
            self.spec_labels["wm"].setText(info.get("wm", "Arvit (Artan Wayland Compositor)"))
        if "theme" in self.spec_labels:
            self.spec_labels["theme"].setText(info.get("theme", "Vitre Acrylic Glass"))
        if "cpu" in self.spec_labels:
            self.spec_labels["cpu"].setText(info.get("cpu", "Intel Core i7-13700H"))
        if "gpu" in self.spec_labels:
            self.spec_labels["gpu"].setText(info.get("gpu", "Intel Iris Xe Graphics"))

        # Memory
        mem_used = info.get("mem_used_mb", 2100)
        mem_total = info.get("mem_total_mb", 16384)
        mem_pct = info.get("mem_percent", 18)
        if "memory" in self.spec_labels:
            self.spec_labels["memory"].setText(f"{mem_used} MiB / {mem_total} MiB (%{mem_pct})")
        self.mem_bar.setValue(min(100, max(0, mem_pct)))

        # Disk
        disk_tot = info.get("disk_total_gb", 512)
        disk_free = info.get("disk_free_gb", 214)
        disk_used = disk_tot - disk_free
        if "disk" in self.spec_labels:
            self.spec_labels["disk"].setText(f"{disk_free} GB Boş / {disk_tot} GB ({disk_used} GB Kullanılıyor)")

    def _on_copy_text(self):
        """Copies plain text Neofetch output to system clipboard."""
        plain_text = neofetch_service.render_plain_text()
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(plain_text)

        tokens = get_theme_tokens(self.theme)
        self.btn_copy.setText("  " + _("✓ Copied!"))
        self.btn_copy.setIcon(SvgIconHelper.fixed_icon("check", "#10b981", 13))
        self.btn_copy.setStyleSheet(f"""
            QPushButton {{
                background: rgba(16, 185, 129, 0.15);
                border: 1px solid #10b981;
                color: #10b981;
                padding: 4px 10px;
                border-radius: 6px;
                font-size: 11.5px;
                font-weight: 600;
            }}
        """)

        def _reset_btn():
            self.btn_copy.setText("  " + _("Copy Output"))
            self.btn_copy.setIcon(SvgIconHelper.fixed_icon("copy", tokens['btn_text'], 13))
            self.btn_copy.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    border: 1px solid {tokens['btn_border']};
                    color: {tokens['btn_text']};
                    padding: 4px 10px;
                    border-radius: 6px;
                    font-size: 11.5px;
                    font-weight: 500;
                }}
                QPushButton:hover {{
                    background: {tokens['btn_hover_bg']};
                    border-color: {tokens['btn_hover_border']};
                    color: {tokens['btn_hover_text']};
                }}
            """)

        QTimer.singleShot(2200, _reset_btn)

    def _on_open_in_terminal(self):
        """Launches terminal application executing artanfetch."""
        try:
            # 1. Look for vitre-terminal
            if os.name != "nt":
                if os.path.exists("/usr/bin/vitre-terminal"):
                    subprocess.Popen(["/usr/bin/vitre-terminal", "-e", "artanfetch"])
                    return
                elif os.path.exists("/usr/bin/x-terminal-emulator"):
                    subprocess.Popen(["/usr/bin/x-terminal-emulator", "-e", "artanfetch"])
                    return
            # Development fallback
            cur_dir = Path(__file__).resolve().parent.parent.parent.parent
            script_path = cur_dir / "src" / "vitre_shell" / "services" / "neofetch.py"
            if os.name == "nt":
                subprocess.Popen(f'start cmd /k python "{script_path}"', shell=True)
            else:
                subprocess.Popen(["python3", str(script_path)])
        except Exception:
            pass


class AboutView(QWidget):
    """
    About Artan Linux view:
    Modern Neofetch dashboard, operating system specifications, developer credentials, and update checker.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.os_labels = {}
        self.hw_labels = {}
        self._init_ui()
        try:
            from src.vitre_locales import subscribe as vl_subscribe, unsubscribe as vl_unsubscribe
            vl_subscribe(self.retranslate_ui)
            if hasattr(self, "destroyed"):
                self.destroyed.connect(lambda: vl_unsubscribe(self.retranslate_ui))
        except Exception:
            pass

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)
        stats = system_info_service.get_stats()

        # 1. Artan Linux Banner Card
        self.banner = QFrame()
        self.banner.setObjectName("aboutBanner")
        self.banner.setStyleSheet(f"""
            QFrame#aboutBanner {{
                background: {tokens['banner_bg']};
                border: 1px solid {tokens['banner_border']};
                border-radius: 12px;
            }}
        """)
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setStyleSheet(f"""
            QLabel {{
                background: {tokens['banner_icon_bg']};
                border: none;
                border-radius: 10px;
            }}
        """)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("info", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("About Artan Linux"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Hardware specifications, OS version, kernel and system info"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        # 2. Operating System & Software Info
        self.sec_os = QLabel(_("Operating System & Software Information"))
        self.sec_os.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_os)

        card_os = SettingCard(theme=self.theme)
        os_grid = QGridLayout()
        os_grid.setSpacing(10)
        os_grid.setColumnStretch(0, 0)
        os_grid.setColumnStretch(1, 1)
        os_grid.setColumnStretch(2, 0)
        os_grid.setColumnStretch(3, 1)
        self.os_labels = {}
        os_raw = [
            ("Operating System:", stats.get("os_name", "Artan Linux 1.0.0.202610 (Vitre DE)")),
            ("Base Distribution:", stats.get("base_distro", "Debian GNU/Linux 13 (Trixie)")),
            ("Developer:", stats.get("developer", "Onur KOL")),
            ("Country:", stats.get("country", "Türkiye")),
            ("Packages (dpkg):", stats.get("packages", "1420 (dpkg)")),
            ("Desktop Shell:", stats.get("de", "Vitre Shell (Native Qt6 / PySide6)")),
            ("Window Manager:", stats.get("wm", "Arvit (Artan Wayland Compositor)")),
            ("Linux Kernel:", stats.get("kernel", "6.18.33-artan-amd64")),
            ("Architecture:", f"64-bit ({stats.get('arch', 'x86_64')})"),
            ("Uptime:", stats.get("uptime", "4s 12dk")),
        ]
        for idx, (raw_key, val) in enumerate(os_raw):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{_(raw_key)}</b>")
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
            self.os_labels[raw_key] = lbl
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            v.setWordWrap(True)
            v.setMinimumWidth(0)
            v.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            os_grid.addWidget(lbl, row, col)
            os_grid.addWidget(v, row, col + 1)
        card_os.add_widget(self._wrap_layout(os_grid))
        layout.addWidget(card_os)

        # 3. Hardware Specifications
        self.sec_hw = QLabel(_("Hardware & System Specifications"))
        self.sec_hw.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_hw)

        card_hw = SettingCard(theme=self.theme)
        hw_grid = QGridLayout()
        hw_grid.setSpacing(10)
        hw_grid.setColumnStretch(0, 0)
        hw_grid.setColumnStretch(1, 1)
        hw_grid.setColumnStretch(2, 0)
        hw_grid.setColumnStretch(3, 1)
        mem_str = f"{stats.get('mem_used_mb', 2100)} MB / {stats.get('mem_total_mb', 16384)} MB (%{stats.get('mem_percent', 18)})"
        disk_str = f"{stats.get('disk_total_gb', 512)} GB ({stats.get('disk_free_gb', 214)} GB " + _("Free") + ")"
        self.hw_labels = {}
        hw_raw = [
            ("Processor (CPU):", stats.get("cpu_model", "Intel Core i7-13700H @ 5.00 GHz (14 Çekirdek)")),
            ("Graphics Card (GPU):", stats.get("gpu_name", "Intel Iris Xe Graphics + NVIDIA RTX 4060 Laptop (8GB)")),
            ("Memory (RAM):", mem_str),
            ("Storage Space:", disk_str),
            ("Device Name (Hostname):", stats.get("hostname", "Onur-PC")),
            ("Architecture:", f"64-bit ({stats.get('arch', 'x86_64')})"),
        ]
        for idx, (raw_key, val) in enumerate(hw_raw):
            row = idx // 2
            col = (idx % 2) * 2
            lbl = QLabel(f"<b>{_(raw_key)}</b>")
            lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
            self.hw_labels[raw_key] = lbl
            v = QLabel(val)
            v.setStyleSheet(f"font-size: 12px; color: {tokens['text_main']}; background: transparent; border: none;")
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            v.setWordWrap(True)
            v.setMinimumWidth(0)
            v.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            hw_grid.addWidget(lbl, row, col)
            hw_grid.addWidget(v, row, col + 1)
        card_hw.add_widget(self._wrap_layout(hw_grid))
        layout.addWidget(card_hw)

        # 4. Developer and Legal Credits
        self.sec_dev = QLabel(_("Developer and Legal Credits"))
        self.sec_dev.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_dev)

        card_dev = SettingCard(theme=self.theme)
        dev_layout = QHBoxLayout()
        dev_layout.setContentsMargins(4, 4, 4, 4)

        dev_info = QVBoxLayout()
        dev_info.setSpacing(3)
        self.dev_t = QLabel(_("Developer: <b>Onur Kol</b> (Artan Linux Project)"))
        self.dev_t.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_main']}; background: transparent; border: none;")
        self.dev_t.setWordWrap(True)
        self.dev_t.setMinimumWidth(0)
        self.dev_l = QLabel(_("Artan Linux is open source and distributed under the GNU General Public License v3.0 (GPL-3.0)."))
        self.dev_l.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.dev_l.setWordWrap(True)
        self.dev_l.setMinimumWidth(0)

        self.dev_repo = QLabel("<a href='https://github.com/onurkolofficial/ArtanOS-Vitre' style='color: " + tokens.get('accent', '#38bdf8') + "; text-decoration: none;'>github.com/onurkolofficial/ArtanOS-Vitre</a>")
        self.dev_repo.setOpenExternalLinks(True)
        self.dev_repo.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.dev_repo.setStyleSheet("font-size: 11.5px; background: transparent; border: none;")

        dev_info.addWidget(self.dev_t)
        dev_info.addWidget(self.dev_l)
        dev_info.addWidget(self.dev_repo)
        dev_layout.addLayout(dev_info, 1)

        self.btn_report = QPushButton("  " + _("Generate System Report"))
        self.btn_report.setStyleSheet(f"""
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                color: {tokens['btn_text']};
                padding: 6px 12px;
                border-radius: 6px;
                font-size: 12.5px;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
        """)
        self.btn_report.setCursor(Qt.PointingHandCursor)
        self.btn_report.setIcon(SvgIconHelper.fixed_icon("file", tokens['btn_text'], 14))
        self.btn_report.setIconSize(QSize(14, 14))
        self.btn_report.clicked.connect(self._on_generate_report)
        dev_layout.addWidget(self.btn_report)

        card_dev.add_widget(self._wrap_layout(dev_layout))
        layout.addWidget(card_dev)

        # 5. Artificial Intelligence Notice (Yapay Zeka Bildirimi)
        self.sec_ai = QLabel(_("Artificial Intelligence"))
        self.sec_ai.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_ai)

        card_ai = SettingCard(theme=self.theme)
        ai_layout = QHBoxLayout()
        ai_layout.setContentsMargins(4, 4, 4, 4)
        ai_layout.setSpacing(12)

        ai_icon_lbl = QLabel()
        ai_icon_lbl.setFixedSize(36, 36)
        ai_icon_lbl.setStyleSheet("background: rgba(56, 189, 248, 0.12); border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 8px;")
        ai_icon_lbl.setAlignment(Qt.AlignCenter)
        ai_icon_lbl.setPixmap(SvgIconHelper.pixmap("zap", "#38bdf8", 18))
        ai_layout.addWidget(ai_icon_lbl, 0, Qt.AlignVCenter)

        ai_info = QVBoxLayout()
        ai_info.setSpacing(2)
        self.ai_t = QLabel("<b>" + _("Artificial Intelligence Models") + "</b>")
        self.ai_t.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_main']}; background: transparent; border: none;")
        self.ai_t.setWordWrap(True)
        self.ai_t.setMinimumWidth(0)
        self.ai_desc = QLabel(_("Artificial intelligence models were utilized during the development stages of this project."))
        self.ai_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        self.ai_desc.setWordWrap(True)
        self.ai_desc.setMinimumWidth(0)
        ai_info.addWidget(self.ai_t)
        ai_info.addWidget(self.ai_desc)
        ai_layout.addLayout(ai_info, 1)

        card_ai.add_widget(self._wrap_layout(ai_layout))
        layout.addWidget(card_ai)

        layout.addStretch(1)

    def retranslate_ui(self, lang_code=None):
        """Retranslates all text on the About page in-place."""
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("About Artan Linux"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Hardware specifications, OS version, kernel and system info"))
        if hasattr(self, "sec_os"):
            self.sec_os.setText(_("Operating System & Software Information"))
        if hasattr(self, "sec_hw"):
            self.sec_hw.setText(_("Hardware & System Specifications"))
        if hasattr(self, "sec_dev"):
            self.sec_dev.setText(_("Developer and Legal Credits"))
        if hasattr(self, "sec_ai"):
            self.sec_ai.setText(_("Artificial Intelligence"))
        if hasattr(self, "dev_t"):
            self.dev_t.setText(_("Developer: <b>Onur Kol</b> (Artan Linux Project)"))
        if hasattr(self, "dev_l"):
            self.dev_l.setText(_("Artan Linux is open source and distributed under the GNU General Public License v3.0 (GPL-3.0)."))
        if hasattr(self, "btn_report"):
            self.btn_report.setText("  " + _("Generate System Report"))
        if hasattr(self, "ai_t"):
            self.ai_t.setText("<b>" + _("Artificial Intelligence Models") + "</b>")
        if hasattr(self, "ai_desc"):
            self.ai_desc.setText(_("Artificial intelligence models were utilized during the development stages of this project."))
        for key, lbl in getattr(self, "os_labels", {}).items():
            lbl.setText(f"<b>{_(key)}</b>")
        for key, lbl in getattr(self, "hw_labels", {}).items():
            lbl.setText(f"<b>{_(key)}</b>")

    def _wrap_layout(self, l) -> QWidget:
        w = QWidget()
        w.setLayout(l)
        return w

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

    def _on_generate_report(self):
        try:
            report_path = system_info_service.generate_system_report()
            self.btn_report.setText("  " + _("Report Saved"))
            self.btn_report.setIcon(SvgIconHelper.fixed_icon("check", "#10b981", 14))
            self.btn_report.setStyleSheet("background: rgba(16, 185, 129, 0.2); border: 1px solid #10b981; color: #10b981; padding: 6px 12px; border-radius: 6px; font-size: 12.5px; font-weight: 600;")
        except Exception as e:
            self.btn_report.setText(_("Error"))
