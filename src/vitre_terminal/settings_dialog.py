"""
Vitre Terminal - Settings Modal & Configuration Center
Provides an intuitive, live-updating interface for typography, themes, shell, and shortcuts.
Now with frosted-glass translucent backdrop, theme-aware tokens and frameless design
matching Artan Linux / Vitre Settings aesthetic.
"""

from typing import Dict, Any
from PySide6.QtWidgets import (
    QDialog, QWidget, QMainWindow, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QComboBox, QSlider, QSpinBox, QCheckBox, QRadioButton,
    QButtonGroup, QScrollArea, QFrame, QGridLayout, QColorDialog,
    QLineEdit, QFileDialog, QGroupBox, QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt, QSize, QPoint, QRect, QEvent
from PySide6.QtGui import QColor, QFont, QPalette, QPainter, QPainterPath, QPen, QBrush

from src.vitre_terminal.config import terminal_config, DEFAULT_CONFIG
from src.vitre_terminal.themes import BUILTIN_THEMES, ThemeResolver
from src.vitre_terminal.icon_helper import IconHelper
from src.vitre_shell.core.blur import SharedBlurProvider, enable_window_blur, disable_window_blur
from src.vitre_settings.theme_helper import get_theme_tokens
from src.vitre_shell.core.config import config as shell_config
from src.vitre_ui.controls.dropdown import VitreDropDown
from src.vitre_ui.controls.slider import VitreSlider
from src.vitre_locales import _, subscribe, unsubscribe

RESIZE_MARGIN = 8

SHORTCUTS_MAP = [
    ("Open New Tab", "Ctrl + Shift + T"),
    ("Close Active Tab", "Ctrl + Shift + W"),
    ("Switch to Next Tab", "Ctrl + Tab"),
    ("Switch to Previous Tab", "Ctrl + Shift + Tab"),
    ("Switch to Specific Tab", "Alt + 1 ... 9"),
    ("Paste Clipboard to Terminal", "Ctrl + Shift + V"),
    ("Copy Selected Text", "Ctrl + Shift + C"),
    ("Select All Output", "Ctrl + Shift + A"),
    ("Find / Search Text in Terminal", "Ctrl + Shift + F"),
    ("Zoom In / Increase Font Size", "Ctrl + +"),
    ("Zoom Out / Decrease Font Size", "Ctrl + -"),
    ("Reset Font Size (13pt)", "Ctrl + 0"),
    ("Open Horizontal Split", "Ctrl + Shift + O"),
    ("Open Vertical Split", "Ctrl + Shift + E"),
    ("Clear Screen", "Ctrl + L"),
    ("Interrupt Running Process (SIGINT)", "Ctrl + C"),
    ("Close Session (EOF)", "Ctrl + D"),
]


class ThemeCardWidget(QFrame):
    """Interactive preview tile for a terminal color theme."""
    def __init__(self, theme_id: str, theme_data: Dict[str, Any], is_selected: bool = False, parent=None):
        super().__init__(parent)
        self.theme_id = theme_id
        self.theme_data = theme_data
        self.is_selected = is_selected
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(150, 80)
        self._init_ui()
        self.update_style()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        # Theme Name
        self.name_lbl = QLabel()
        self.name_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #f8fafc;")
        self.update_text()
        layout.addWidget(self.name_lbl)

        # Swatch bar
        swatch_layout = QHBoxLayout()
        swatch_layout.setSpacing(2)
        colors = [
            self.theme_data.get("background", "#000"),
            self.theme_data.get("foreground", "#fff"),
            self.theme_data.get("blue", "#38bdf8"),
            self.theme_data.get("green", "#4ade80"),
            self.theme_data.get("red", "#f87171"),
            self.theme_data.get("yellow", "#facc15"),
        ]
        for c in colors:
            box = QFrame()
            box.setFixedHeight(12)
            box.setStyleSheet(f"background-color: {c}; border-radius: 2px;")
            swatch_layout.addWidget(box)
        layout.addLayout(swatch_layout)

        # Prompt Sample
        sample_lbl = QLabel("$ echo 'Artan Linux'")
        sample_lbl.setStyleSheet(f"color: {self.theme_data.get('green', '#4ade80')}; font-family: monospace; font-size: 9px;")
        layout.addWidget(sample_lbl)

    def update_text(self):
        raw_name = self.theme_data.get("name", self.theme_id)
        if "(Varsayılan)" in raw_name or "(Default)" in raw_name:
            base = raw_name.replace("(Varsayılan)", "").replace("(Default)", "").strip()
            self.name_lbl.setText(f"{base} ({_('Default')})")
        else:
            self.name_lbl.setText(raw_name)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.update_style()

    def update_style(self):
        bg = self.theme_data.get("background", "#0f172a")
        if self.is_selected:
            self.setStyleSheet(f"""
                ThemeCardWidget {{
                    background-color: {bg};
                    border: 2px solid #38bdf8;
                    border-radius: 8px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                ThemeCardWidget {{
                    background-color: {bg};
                    border: 1px solid rgba(255, 255, 255, 0.15);
                    border-radius: 8px;
                }}
                ThemeCardWidget:hover {{
                    border: 1px solid rgba(56, 189, 248, 0.6);
                }}
            """)


class TerminalSettingsDialog(QMainWindow):
    """
    Vitre Terminal Settings — Frosted Glass / Theme-Aware.
    Top-level Window (not Dialog) with SharedBlurProvider, custom titlebar,
    8-direction resizing and live theme token styling. Non-modal so desktop
    remains interactive and window doesn't hide on focus loss.
    """
    def __init__(self, parent=None):
        # Resolve desktop and parent container
        desktop = None
        parent_container = None
        curr = parent
        while curr:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    parent_container = curr
                    desktop = curr.parentWidget()
                    break
                if hasattr(curr, "window_manager") or hasattr(curr, "bridge"):
                    desktop = curr
                    break
            except Exception:
                pass
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        if not desktop and parent:
            desktop = parent.window() if hasattr(parent, "window") else None

        if not parent_container and desktop and hasattr(desktop, "window_manager") and desktop.window_manager:
            wm = desktop.window_manager
            if hasattr(wm, "active_window") and wm.active_window:
                parent_container = wm.active_window

        super().__init__(desktop or parent)
        self.config = terminal_config
        self.setWindowTitle(_("Vitre Terminal Settings"))
        self.resize(740, 580)
        self.setMinimumSize(620, 440)
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.setWindowFlags(Qt.WindowType.SubWindow | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        # Window state
        self._is_dragging = False
        self._drag_start_pos: QPoint | None = None
        self._window_start_pos: QPoint | None = None
        self._resizing = False
        self._resize_edge = 0
        self._drag_pos: QPoint | None = None
        self._initial_positioned = False

        # Blur & theme
        self._blur_enabled = bool(self.config.blur_enabled)
        try:
            # also respect shell blur setting if available
            self._blur_enabled = bool(shell_config.get("theme.blur", default=self._blur_enabled))
        except Exception:
            pass
        self._tokens = get_theme_tokens()
        self._init_ui()
        self._apply_theme_tokens()
        self._update_preview_text()

        # Connect to parent VitreWindowContainer
        self._parent_container = parent_container
        if self._parent_container and hasattr(self._parent_container, "register_child_dialog"):
            self._parent_container.register_child_dialog(self, is_modal=False)

        # Subscribe to language changes for live retranslation
        try:
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    # QDialog compatibility shims (now QWidget-based)
    def accept(self):
        self.close()

    def reject(self):
        self.close()

    def exec(self):  # keep compat for old callers; non-blocking show
        self.show()
        return 0

    # ------------------------------------------------------------------ #
    # UI Construction
    # ------------------------------------------------------------------ #
    def _init_ui(self):
        # Root container that will be painted with frosted glass
        self.root = QWidget(self)
        self.root.setObjectName("settingsRoot")
        self.root.setStyleSheet("QWidget#settingsRoot { background: transparent; }")
        root_layout = QVBoxLayout(self.root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ---- Custom Title Bar ----
        self.titlebar = QFrame(self.root)
        self.titlebar.setObjectName("customTitleBar")
        self.titlebar.setFixedHeight(44)
        tb_layout = QHBoxLayout(self.titlebar)
        tb_layout.setContentsMargins(12, 0, 8, 0)
        tb_layout.setSpacing(8)

        self.header_icon = QLabel()
        self.header_icon.setPixmap(IconHelper.pixmap("settings", "#38bdf8", 18))
        self.header_icon.setFixedSize(20, 20)
        self.header_icon.setScaledContents(True)
        tb_layout.addWidget(self.header_icon)

        self.header_title = QLabel(_("Vitre Terminal Settings"))
        self.header_title.setStyleSheet("font-size: 13.5px; font-weight: 700; background: transparent; border: none;")
        tb_layout.addWidget(self.header_title)

        self.header_badge = QLabel(_("Terminal"))
        self.header_badge.setStyleSheet("font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 4px;")
        tb_layout.addWidget(self.header_badge)
        tb_layout.addStretch(1)

        # Window controls (only close for dialog, but keep minimize style)
        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setIcon(IconHelper.icon("window_close", "#e2e8f0", 12))
        self.btn_close.setIconSize(QSize(12, 12))
        self.btn_close.setToolTip(_("Close"))
        self.btn_close.clicked.connect(self.accept)
        self._style_title_btn(self.btn_close, is_close=True)
        tb_layout.addWidget(self.btn_close, 0, Qt.AlignVCenter)

        root_layout.addWidget(self.titlebar)

        # ---- Content area (tabs + buttons) ----
        content = QWidget(self.root)
        content.setObjectName("contentArea")
        content.setStyleSheet("QWidget#contentArea { background: transparent; }")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(14, 10, 14, 12)
        content_layout.setSpacing(10)

        # Tabs Widget - Escape '&' as '&&' so Qt QTabBar renders literal '&' without accelerator underscores
        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(16, 16))
        self.tabs.addTab(self._create_themes_tab(), IconHelper.icon("palette", "#38bdf8", 16), _("Appearance & Themes").replace("&", "&&"))
        self.tabs.addTab(self._create_typography_tab(), IconHelper.icon("font", "#38bdf8", 16), _("Font & Size").replace("&", "&&"))
        self.tabs.addTab(self._create_shell_tab(), IconHelper.icon("terminal", "#38bdf8", 16), _("Shell & Behavior").replace("&", "&&"))
        self.tabs.addTab(self._create_shortcuts_tab(), IconHelper.icon("keyboard", "#38bdf8", 16), _("Shortcuts").replace("&", "&&"))
        content_layout.addWidget(self.tabs, 1)

        # Bottom Button Bar
        btn_layout = QHBoxLayout()
        self.reset_btn = QPushButton(_("Reset to Defaults"))
        self.reset_btn.setIcon(IconHelper.icon("refresh", "#e2e8f0", 14))
        self.reset_btn.setIconSize(QSize(14, 14))
        self.reset_btn.setToolTip(_("Reset all settings to defaults"))
        self.reset_btn.clicked.connect(self._reset_defaults)
        btn_layout.addWidget(self.reset_btn)
        btn_layout.addStretch(1)
        self.close_btn = QPushButton(_("Close"))
        self.close_btn.setObjectName("primary_btn")
        self.close_btn.setIcon(IconHelper.icon("check", "#ffffff", 14))
        self.close_btn.setIconSize(QSize(14, 14))
        self.close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.close_btn)
        content_layout.addLayout(btn_layout)

        root_layout.addWidget(content, 1)

        # QMainWindow central widget
        self.setCentralWidget(self.root)

        # Titlebar drag handling
        self.titlebar.mousePressEvent = self._titlebar_mouse_press
        self.titlebar.mouseMoveEvent = self._titlebar_mouse_move
        self.titlebar.mouseReleaseEvent = self._titlebar_mouse_release
        self.titlebar.mouseDoubleClickEvent = lambda e: None

    def _style_title_btn(self, btn: QPushButton, is_close: bool = False):
        if is_close:
            btn.setStyleSheet("""
                QPushButton {
                    background: rgba(255,255,255,0.06);
                    border: 1px solid rgba(255,255,255,0.10);
                    border-radius: 6px;
                }
                QPushButton:hover { background: rgba(239,68,68,0.88); border-color: #ef4444; }
                QPushButton:pressed { background: #dc2626; }
            """)
        else:
            btn.setStyleSheet("""
                QPushButton {
                    background: rgba(255,255,255,0.06);
                    border: 1px solid rgba(255,255,255,0.10);
                    border-radius: 6px;
                }
                QPushButton:hover { background: rgba(255,255,255,0.14); }
            """)

    # ------------------------------------------------------------------ #
    # Theme-aware styling
    # ------------------------------------------------------------------ #
    def _apply_theme_tokens(self):
        tokens = get_theme_tokens()
        self._tokens = tokens
        is_light = tokens["is_light"]
        # Titlebar
        self.titlebar.setStyleSheet(f"""
            QFrame#customTitleBar {{
                background: {tokens['titlebar_bg']};
                border-bottom: 1px solid {tokens['card_border']};
                border-top-left-radius: 14px;
                border-top-right-radius: 14px;
            }}
        """)
        self.header_title.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        self.header_badge.setStyleSheet(f"""
            background: {tokens['row_bg'] if tokens['row_bg']!='transparent' else tokens['card_bg']};
            border: 1px solid {tokens['row_border']};
            border-radius: 4px;
            padding: 2px 8px;
            font-size: 11px; font-weight: 600; color: {tokens['text_secondary']};
        """)
        # Tab widget pane
        self.setStyleSheet(f"""
            QWidget {{ background: transparent; }}
            TerminalSettingsDialog {{ background: transparent; }}
            QTabWidget::pane {{
                border: 1px solid {tokens['card_border']};
                border-radius: 8px;
                background: {tokens['card_bg'] if not is_light else 'rgba(255,255,255,0.55)'};
                top: -1px;
            }}
            QTabBar::tab {{
                background: {tokens['card_bg']};
                border: 1px solid {tokens['card_border']};
                color: {tokens['text_secondary']};
                padding: 8px 16px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-size: 12px;
                font-weight: 500;
                margin-right: 2px;
            }}
            QTabBar::tab:selected {{
                background: {tokens['card_hover_bg']};
                border: 1px solid {tokens['accent']};
                border-bottom: 2px solid {tokens['accent']};
                color: {tokens['accent']};
                font-weight: 600;
            }}
            QLabel {{ color: {tokens['text_main']}; font-size: 12px; background: transparent; border: none; }}
            QSpinBox, QLineEdit {{
                background: {tokens['input_bg']};
                border: 1px solid {tokens['input_border']};
                border-radius: 6px;
                color: {tokens['input_text']};
                padding: 6px 10px;
                font-size: 12px;
            }}
            QSpinBox:focus, QLineEdit:focus {{ border: 1px solid {tokens['accent']}; }}
            QSlider::groove:horizontal {{ height: 6px; background: {tokens['input_bg']}; border-radius: 3px; }}
            QSlider::sub-page:horizontal {{ background: {tokens['accent']}; border-radius: 3px; }}
            QSlider::handle:horizontal {{
                background: {tokens['text_main'] if is_light else '#f8fafc'};
                border: 1px solid {tokens['accent']};
                width: 16px; margin-top: -5px; margin-bottom: -5px; border-radius: 8px;
            }}
            QCheckBox, QRadioButton {{ color: {tokens['text_main']}; font-size: 12px; spacing: 8px; background: transparent; }}
            QCheckBox::indicator, QRadioButton::indicator {{
                width: 16px; height: 16px; border-radius: 4px;
                border: 1px solid {tokens['input_border']};
                background: {tokens['input_bg']};
            }}
            QRadioButton::indicator {{ border-radius: 8px; }}
            QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {tokens['accent']}; border-color: {tokens['accent']}; }}
            QPushButton {{
                background: {tokens['btn_bg']};
                border: 1px solid {tokens['btn_border']};
                border-radius: 6px;
                color: {tokens['btn_text']};
                padding: 8px 16px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {tokens['btn_hover_bg']};
                border-color: {tokens['btn_hover_border']};
                color: {tokens['btn_hover_text']};
            }}
            QPushButton#primary_btn {{
                background: {tokens['accent']};
                border-color: {tokens['accent']};
                color: #ffffff;
                font-weight: 600;
            }}
            QPushButton#primary_btn:hover {{ background: {tokens['accent_light']}; }}
            QTableWidget {{
                background: {tokens['card_bg']};
                border: 1px solid {tokens['card_border']};
                border-radius: 6px;
                color: {tokens['text_main']};
            }}
            QHeaderView::section {{
                background: {tokens['card_hover_bg']};
                color: {tokens['accent']};
                font-weight: bold;
                border: none;
                padding: 6px 12px;
            }}
            QTableWidget::item {{ padding: 6px 12px; border-bottom: 1px solid {tokens['separator']}; }}
            QScrollBar:vertical {{
                background: transparent; width: 8px; margin: 4px 2px 4px 0px; border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {'rgba(0,0,0,0.18)' if is_light else 'rgba(255,255,255,0.18)'};
                border-radius: 4px; min-height: 28px;
            }}
            QScrollBar::handle:vertical:hover {{ background: {tokens['accent']}; }}
            QScrollBar:horizontal {{
                background: transparent; height: 8px; margin: 0px 4px 2px 4px; border-radius: 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: {'rgba(0,0,0,0.18)' if is_light else 'rgba(255,255,255,0.18)'};
                border-radius: 4px; min-width: 28px;
            }}
            QScrollBar::handle:horizontal:hover {{ background: {tokens['accent']}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                height: 0px; width: 0px; background: transparent; border: none;
            }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical, QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}
        """)
        # Update custom dropdowns to match Ayarlar design (frosted glass popup, checkmark etc.)
        for _cb in [getattr(self, 'font_combo', None), getattr(self, 'line_combo', None), getattr(self, 'dir_combo', None), getattr(self, 'bell_combo', None)]:
            try:
                if _cb is not None and hasattr(_cb, 'update_theme'):
                    _cb.update_theme()
            except Exception:
                pass

        # Install focus & raise filter recursively so clicks on dialog elements bring it to front
        self.installEventFilter(self)
        self.root.installEventFilter(self)
        for child in self.findChildren(QWidget):
            child.installEventFilter(self)

        # Re-polish
        self.update()

    def childEvent(self, event):
        super().childEvent(event)
        if event.type() == QEvent.Type.ChildAdded and event.child().isWidgetType():
            event.child().installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn):
            self.raise_()
            if hasattr(self, "activateWindow"):
                self.activateWindow()
        return super().eventFilter(watched, event)

    # --------------------------------------------------------------------------- #
    # TAB 1: Themes & Appearance
    # --------------------------------------------------------------------------- #
    def _create_themes_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        self.theme_title = QLabel(_("Choose Color Theme:"))
        self.theme_title.setStyleSheet("font-weight: bold; color: #38bdf8;")
        layout.addWidget(self.theme_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(190)
        scroll.setStyleSheet("background: transparent; border: none;")

        cards_container = QWidget()
        self.cards_grid = QGridLayout(cards_container)
        self.cards_grid.setSpacing(8)

        self.theme_cards: Dict[str, ThemeCardWidget] = {}
        row, col = 0, 0
        current_theme = self.config.theme_name

        for tid, tdata in BUILTIN_THEMES.items():
            card = ThemeCardWidget(tid, tdata, is_selected=(tid == current_theme))
            card.mousePressEvent = lambda ev, t=tid: self._select_theme(t)
            self.theme_cards[tid] = card
            self.cards_grid.addWidget(card, row, col)
            col += 1
            if col >= 3:
                col = 0
                row += 1

        scroll.setWidget(cards_container)
        layout.addWidget(scroll)

        opacity_layout = QHBoxLayout()
        self.opacity_lbl = QLabel(_("Window Opacity (%):"))
        self.opacity_lbl.setFixedWidth(140)
        opacity_layout.addWidget(self.opacity_lbl)

        self.opacity_slider = VitreSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(50, 100)
        self.opacity_slider.setValue(int(self.config.opacity * 100))
        self.opacity_slider.valueChanged.connect(self._on_opacity_slider)
        opacity_layout.addWidget(self.opacity_slider, 1)

        self.opacity_val_lbl = QLabel(f"%{int(self.config.opacity * 100)}")
        self.opacity_val_lbl.setFixedWidth(40)
        opacity_layout.addWidget(self.opacity_val_lbl)
        layout.addLayout(opacity_layout)

        self.blur_cb = QCheckBox(_("Frosted glass background blur effect"))
        self.blur_cb.setChecked(self.config.blur_enabled)
        self.blur_cb.toggled.connect(lambda v: self.config.set("blur_enabled", v))
        layout.addWidget(self.blur_cb)

        cursor_layout = QHBoxLayout()
        self.cursor_lbl = QLabel(_("Cursor Style:"))
        self.cursor_lbl.setFixedWidth(100)
        cursor_layout.addWidget(self.cursor_lbl)

        self.cursor_group = QButtonGroup(self)
        self.radio_block = QRadioButton(_("Block (█)"))
        self.radio_beam = QRadioButton(_("Beam (|)"))
        self.radio_underline = QRadioButton(_("Underline (_)"))

        self.cursor_group.addButton(self.radio_block, 0)
        self.cursor_group.addButton(self.radio_beam, 1)
        self.cursor_group.addButton(self.radio_underline, 2)

        shape = self.config.cursor_shape
        if shape == "beam":
            self.radio_beam.setChecked(True)
        elif shape == "underline":
            self.radio_underline.setChecked(True)
        else:
            self.radio_block.setChecked(True)

        self.cursor_group.idClicked.connect(self._on_cursor_shape_changed)

        cursor_layout.addWidget(self.radio_block)
        cursor_layout.addWidget(self.radio_beam)
        cursor_layout.addWidget(self.radio_underline)
        cursor_layout.addStretch(1)
        layout.addLayout(cursor_layout)

        self.blink_cb = QCheckBox(_("Blinking cursor"))
        self.blink_cb.setChecked(self.config.cursor_blink)
        self.blink_cb.toggled.connect(lambda v: self.config.set("cursor_blink", v))
        layout.addWidget(self.blink_cb)

        layout.addStretch(1)
        return tab

    def _select_theme(self, theme_id: str):
        self.config.set("theme", theme_id)
        for tid, card in self.theme_cards.items():
            card.set_selected(tid == theme_id)

    def _on_opacity_slider(self, val: int):
        self.opacity_val_lbl.setText(f"%{val}")
        self.config.set("opacity", val / 100.0)

    def _on_cursor_shape_changed(self, idx: int):
        shapes = ["block", "beam", "underline"]
        if 0 <= idx < len(shapes):
            self.config.set("cursor_shape", shapes[idx])

    # --------------------------------------------------------------------------- #
    # TAB 2: Typography & Font Sizing
    # --------------------------------------------------------------------------- #
    def _create_typography_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        font_layout = QHBoxLayout()
        self.font_lbl = QLabel(_("Font Family:"))
        self.font_lbl.setFixedWidth(120)
        font_layout.addWidget(self.font_lbl)

        self.font_combo = VitreDropDown()
        font_options = [
            "JetBrains Mono, monospace",
            "Fira Code, monospace",
            "Cascadia Code, monospace",
            "DejaVu Sans Mono, monospace",
            "Consolas, monospace",
            "Courier New, monospace",
            "monospace"
        ]
        self.font_combo.addItems(font_options)
        curr_font = self.config.font_family
        for i, opt in enumerate(font_options):
            if opt.split(",")[0].strip().lower() in curr_font.lower():
                self.font_combo.setCurrentIndex(i)
                break
        self.font_combo.currentTextChanged.connect(self._on_font_family_changed)
        font_layout.addWidget(self.font_combo, 1)
        layout.addLayout(font_layout)

        size_layout = QHBoxLayout()
        self.size_lbl = QLabel(_("Font Size (pt):"))
        self.size_lbl.setFixedWidth(120)
        size_layout.addWidget(self.size_lbl)

        self.size_spin = QSpinBox()
        self.size_spin.setRange(8, 36)
        self.size_spin.setValue(self.config.font_size)
        self.size_spin.setSuffix(f" {_('pt')}")
        self.size_spin.valueChanged.connect(self._on_font_size_changed)
        size_layout.addWidget(self.size_spin)

        self.size_slider = VitreSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(8, 36)
        self.size_slider.setValue(self.config.font_size)
        self.size_slider.valueChanged.connect(self.size_spin.setValue)
        size_layout.addWidget(self.size_slider, 1)
        layout.addLayout(size_layout)

        line_layout = QHBoxLayout()
        self.line_lbl = QLabel(_("Line Spacing:"))
        self.line_lbl.setFixedWidth(120)
        line_layout.addWidget(self.line_lbl)

        self.line_combo = VitreDropDown()
        self.line_combo.addItem(_("Tight (1.0x)"), 1.0)
        self.line_combo.addItem(_("Normal (1.2x)"), 1.2)
        self.line_combo.addItem(_("Loose (1.4x)"), 1.4)
        self.line_combo.addItem(_("Very Loose (1.6x)"), 1.6)
        curr_lh = self.config.line_height
        for i in range(self.line_combo.count()):
            if abs(self.line_combo.itemData(i) - curr_lh) < 0.05:
                self.line_combo.setCurrentIndex(i)
                break
        self.line_combo.currentIndexChanged.connect(self._on_line_height_changed)
        line_layout.addWidget(self.line_combo, 1)
        layout.addLayout(line_layout)

        self.preview_title = QLabel(_("Live Font Preview:"))
        self.preview_title.setStyleSheet("font-weight: bold; color: #38bdf8; margin-top: 8px;")
        layout.addWidget(self.preview_title)

        self.preview_box = QLabel()
        # Use theme-aware preview background
        self.preview_box.setStyleSheet("""
            background: #0f172a;
            border: 1px solid rgba(56, 189, 248, 0.3);
            border-radius: 6px;
            padding: 12px;
            color: #f8fafc;
        """)
        self.preview_box.setFixedHeight(120)
        self._update_preview_text()
        layout.addWidget(self.preview_box)

        layout.addStretch(1)
        return tab

    def _on_font_family_changed(self, font_name: str):
        self.config.set("font_family", font_name)
        self._update_preview_text()

    def _on_font_size_changed(self, size: int):
        self.size_slider.blockSignals(True)
        self.size_slider.setValue(size)
        self.size_slider.blockSignals(False)
        self.config.set("font_size", size)
        self._update_preview_text()

    def _on_line_height_changed(self, idx: int):
        lh = self.line_combo.itemData(idx)
        self.config.set("line_height", lh)
        self._update_preview_text()

    def _update_preview_text(self):
        family = self.config.font_family.split(",")[0].strip()
        size = self.config.font_size
        # Update preview bg to reflect current theme tokens if available
        try:
            tokens = self._tokens
            self.preview_box.setStyleSheet(f"""
                background: {tokens['card_hover_bg']};
                border: 1px solid {tokens['card_border']};
                border-radius: 6px;
                padding: 12px;
                color: {tokens['text_main']};
            """)
        except Exception:
            pass
        self.preview_box.setFont(QFont(family, size))
        ok_txt = _("OK")
        pkg_txt = _("Package lists read...")
        self.preview_box.setText(
            f"user@artan:~$ sudo apt update && sudo apt upgrade\n"
            f"[{ok_txt}] {pkg_txt} ({family} {size}pt)\n"
            f"const Artan Linux = {{ version: '1.0.0', status: 'Active' }};"
        )

    # --------------------------------------------------------------------------- #
    # TAB 3: Shell & Behavior
    # --------------------------------------------------------------------------- #
    def _create_shell_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        shell_layout = QHBoxLayout()
        self.shell_lbl = QLabel(_("Default Shell:"))
        self.shell_lbl.setFixedWidth(130)
        shell_layout.addWidget(self.shell_lbl)

        self.shell_edit = QLineEdit()
        self.shell_edit.setPlaceholderText(_("Leave empty to auto-detect system shell (/bin/bash, powershell)"))
        self.shell_edit.setText(self.config.get("shell", ""))
        self.shell_edit.textChanged.connect(lambda t: self.config.set("shell", t))
        shell_layout.addWidget(self.shell_edit, 1)
        layout.addLayout(shell_layout)

        dir_layout = QHBoxLayout()
        self.dir_lbl = QLabel(_("Initial Directory:"))
        self.dir_lbl.setFixedWidth(130)
        dir_layout.addWidget(self.dir_lbl)

        self.dir_combo = VitreDropDown()
        self.dir_combo.addItem(_("User Home Directory (~)"), "home")
        self.dir_combo.addItem(_("Last Used Directory"), "last")
        self.dir_combo.addItem(_("Custom Specified Directory"), "custom")
        mode = self.config.get("working_dir_mode", "home")
        idx = self.dir_combo.findData(mode)
        if idx >= 0:
            self.dir_combo.setCurrentIndex(idx)
        self.dir_combo.currentIndexChanged.connect(self._on_dir_mode_changed)
        dir_layout.addWidget(self.dir_combo, 1)
        layout.addLayout(dir_layout)

        self.custom_dir_layout = QHBoxLayout()
        self.custom_dir_lbl = QLabel(_("Custom Directory Path:"))
        self.custom_dir_lbl.setFixedWidth(130)
        self.custom_dir_layout.addWidget(self.custom_dir_lbl)

        self.custom_dir_edit = QLineEdit()
        self.custom_dir_edit.setText(self.config.get("custom_working_dir", ""))
        self.custom_dir_edit.textChanged.connect(lambda t: self.config.set("custom_working_dir", t))
        self.custom_dir_layout.addWidget(self.custom_dir_edit, 1)

        self.browse_dir_btn = QPushButton(_("Browse..."))
        self.browse_dir_btn.clicked.connect(self._browse_custom_dir)
        self.custom_dir_layout.addWidget(self.browse_dir_btn)
        layout.addLayout(self.custom_dir_layout)
        self._toggle_custom_dir_visibility(mode == "custom")

        scroll_layout = QHBoxLayout()
        self.scroll_lbl = QLabel(_("Scrollback Buffer:"))
        self.scroll_lbl.setFixedWidth(130)
        scroll_layout.addWidget(self.scroll_lbl)

        self.scroll_spin = QSpinBox()
        self.scroll_spin.setRange(500, 100000)
        self.scroll_spin.setSingleStep(1000)
        self.scroll_spin.setValue(self.config.scrollback_lines)
        self.scroll_spin.setSuffix(f" {_('lines')}")
        self.scroll_spin.valueChanged.connect(lambda v: self.config.set("scrollback_lines", v))
        scroll_layout.addWidget(self.scroll_spin, 1)
        layout.addLayout(scroll_layout)

        bell_layout = QHBoxLayout()
        self.bell_lbl = QLabel(_("Bell / Alert Mode:"))
        self.bell_lbl.setFixedWidth(130)
        bell_layout.addWidget(self.bell_lbl)

        self.bell_combo = VitreDropDown()
        self.bell_combo.addItem(_("Visual Flash"), "visual")
        self.bell_combo.addItem(_("Audio Beep"), "sound")
        self.bell_combo.addItem(_("None (Disabled)"), "none")
        bell_mode = self.config.bell_mode
        b_idx = self.bell_combo.findData(bell_mode)
        if b_idx >= 0:
            self.bell_combo.setCurrentIndex(b_idx)
        self.bell_combo.currentIndexChanged.connect(lambda i: self.config.set("bell_mode", self.bell_combo.itemData(i)))
        bell_layout.addWidget(self.bell_combo, 1)
        layout.addLayout(bell_layout)

        self.copy_sel_cb = QCheckBox(_("Copy text to clipboard on selection (Copy on Select)"))
        self.copy_sel_cb.setChecked(self.config.copy_on_select)
        self.copy_sel_cb.toggled.connect(lambda v: self.config.set("copy_on_select", v))
        layout.addWidget(self.copy_sel_cb)

        self.close_tab_exit_cb = QCheckBox(_("Automatically close tab when process exits"))
        self.close_tab_exit_cb.setChecked(self.config.close_tab_on_exit)
        self.close_tab_exit_cb.toggled.connect(lambda v: self.config.set("close_tab_on_exit", v))
        layout.addWidget(self.close_tab_exit_cb)

        layout.addStretch(1)
        return tab

    def _on_dir_mode_changed(self, idx: int):
        mode = self.dir_combo.itemData(idx)
        self.config.set("working_dir_mode", mode)
        self._toggle_custom_dir_visibility(mode == "custom")

    def _toggle_custom_dir_visibility(self, visible: bool):
        self.custom_dir_lbl.setVisible(visible)
        self.custom_dir_edit.setVisible(visible)
        self.browse_dir_btn.setVisible(visible)

    @property
    def theme(self):
        class _ThemeWrapper:
            def __init__(self, is_light: bool):
                self.mode = "light" if is_light else "dark"
        is_light = self._tokens.get("is_light", False) if hasattr(self, "_tokens") and self._tokens else False
        return _ThemeWrapper(is_light)

    def _browse_custom_dir(self):
        initial_dir = self.custom_dir_edit.text().strip()
        try:
            from src.vitre_ui.dialogs.dialog import VitreFileDialog
            d = VitreFileDialog.getExistingDirectory(
                self,
                _("Select Initial Directory"),
                initial_dir
            )
        except Exception:
            d = QFileDialog.getExistingDirectory(
                self,
                _("Select Initial Directory"),
                initial_dir
            )
        if d:
            self.custom_dir_edit.setText(d)

    # --------------------------------------------------------------------------- #
    # TAB 4: Shortcuts Reference
    # --------------------------------------------------------------------------- #
    def _create_shortcuts_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)

        self.shortcuts_desc = QLabel(_("Vitre Terminal keyboard shortcuts and commands:"))
        self.shortcuts_desc.setStyleSheet(f"color: {self._tokens.get('text_muted', '#94a3b8')};")
        layout.addWidget(self.shortcuts_desc)

        self.shortcuts_table = QTableWidget()
        self.shortcuts_table.setColumnCount(2)
        self.shortcuts_table.setHorizontalHeaderLabels([_("Action"), _("Keyboard Shortcut")])
        self.shortcuts_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.shortcuts_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.shortcuts_table.verticalHeader().setVisible(False)
        self.shortcuts_table.setShowGrid(False)

        self.shortcuts_table.setRowCount(len(SHORTCUTS_MAP))
        for r, (action_key, sc) in enumerate(SHORTCUTS_MAP):
            item_act = QTableWidgetItem(_(action_key))
            item_sc = QTableWidgetItem(sc)
            item_sc.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_sc.setForeground(QColor(self._tokens.get('accent', '#38bdf8')))
            self.shortcuts_table.setItem(r, 0, item_act)
            self.shortcuts_table.setItem(r, 1, item_sc)
        layout.addWidget(self.shortcuts_table, 1)
        return tab

    # --------------------------------------------------------------------------- #
    # Reset Defaults
    # --------------------------------------------------------------------------- #
    def _reset_defaults(self):
        self.config.reset_to_defaults()
        self.size_spin.setValue(self.config.font_size)
        self.size_slider.setValue(self.config.font_size)
        self.opacity_slider.setValue(int(self.config.opacity * 100))
        self.blur_cb.setChecked(self.config.blur_enabled)
        self.blink_cb.setChecked(self.config.cursor_blink)
        self.radio_block.setChecked(True)
        self._select_theme("vitre-dark")
        self._update_preview_text()



    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange:
            # Keep window visible and repaint on focus change — do NOT hide
            self.update()

    def moveEvent(self, event):
        super().moveEvent(event)
        if self._blur_enabled:
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._blur_enabled:
            self.update()

    # Window drag & resize (8-direction)
    def _titlebar_mouse_press(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            wh = self.windowHandle()
            if wh and hasattr(wh, "startSystemMove") and wh.startSystemMove():
                event.accept()
                return
            self._is_dragging = True
            self._drag_start_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._window_start_pos = self.pos()
            event.accept()

    def _titlebar_mouse_move(self, event):
        if self._is_dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            delta = curr - self._drag_start_pos
            new_pos = self._window_start_pos + delta
            self.move(new_pos)
            wh = self.windowHandle()
            if wh:
                wh.setPosition(new_pos)
            event.accept()

    def _titlebar_mouse_release(self, event):
        self._is_dragging = False
        event.accept()

    def mousePressEvent(self, event):
        self.raise_()
        if hasattr(self, "activateWindow"):
            self.activateWindow()
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.pos()
            edge = self._get_resize_edge(pos)
            if edge != 0:
                self._resizing = True
                self._resize_edge = edge
                self._drag_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.pos()
        if self._resizing:
            curr = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._perform_resize(curr)
            event.accept()
        else:
            edge = self._get_resize_edge(pos)
            self._update_cursor_for_edge(edge)
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._resizing = False
        self._drag_pos = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseReleaseEvent(event)

    def _get_resize_edge(self, pos: QPoint) -> int:
        if self.isMaximized():
            return 0
        edge = 0
        w, h = self.width(), self.height()
        if pos.x() <= RESIZE_MARGIN:
            edge |= 1
        elif pos.x() >= w - RESIZE_MARGIN:
            edge |= 2
        if pos.y() <= RESIZE_MARGIN:
            edge |= 4
        elif pos.y() >= h - RESIZE_MARGIN:
            edge |= 8
        return edge

    def _update_cursor_for_edge(self, edge: int):
        if edge in (1, 2):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edge in (4, 8):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif edge in (1 | 4, 2 | 8):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edge in (2 | 4, 1 | 8):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def _perform_resize(self, global_pos: QPoint):
        if not self._drag_pos:
            return
        dx = global_pos.x() - self._drag_pos.x()
        dy = global_pos.y() - self._drag_pos.y()
        self._drag_pos = global_pos
        geo = self.geometry()
        min_w, min_h = self.minimumWidth(), self.minimumHeight()
        if self._resize_edge & 1:
            new_w = max(min_w, geo.width() - dx)
            geo.setLeft(geo.right() - new_w)
        elif self._resize_edge & 2:
            geo.setWidth(max(min_w, geo.width() + dx))
        if self._resize_edge & 4:
            new_h = max(min_h, geo.height() - dy)
            geo.setTop(geo.bottom() - new_h)
        elif self._resize_edge & 8:
            geo.setHeight(max(min_h, geo.height() + dy))
        self.setGeometry(geo)

    def showEvent(self, event):
        super().showEvent(event)
        if self._blur_enabled:
            enable_window_blur(self, "vitre-terminal-settings")
        if not getattr(self, "_initial_positioned", False):
            self._initial_positioned = True
            p = self.parentWidget()
            if self._parent_container:
                cg = self._parent_container.geometry()
                cx = cg.x() + (cg.width() - self.width()) // 2
                cy = cg.y() + (cg.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
            elif p:
                cx = (p.width() - self.width()) // 2
                cy = (p.height() - self.height()) // 2
                self.move(max(10, cx), max(40, cy))
        self.raise_()
        if hasattr(self, "activateWindow"):
            self.activateWindow()
        self.update()
        if hasattr(self, "_parent_container") and self._parent_container:
            self._parent_container.register_child_dialog(self, is_modal=False)

    def closeEvent(self, event):
        try:
            unsubscribe(self.retranslate_ui)
        except Exception:
            pass
        if hasattr(self, "_parent_container") and self._parent_container:
            self._parent_container.unregister_child_dialog(self)
        super().closeEvent(event)

    def paintEvent(self, event):
        from src.vitre_shell.core.blur import SharedBlurProvider
        painter = QPainter(self)
        is_light = self._tokens.get("is_light", False)
        tint = QColor(248, 250, 252, 170) if is_light else QColor(15, 20, 30, 160)
        is_active = self.isActiveWindow()
        border_w = 2.0 if is_active else 1.0
        if is_light:
            border_col = QColor(2, 132, 199, 220) if is_active else QColor(0, 0, 0, 25)
        else:
            border_col = QColor(56, 189, 248, 210) if is_active else QColor(255, 255, 255, 30)
        SharedBlurProvider.paint_frosted_glass(
            painter=painter,
            rect=self.rect(),
            global_pos=self.mapToGlobal(QPoint(0, 0)),
            tint_color=tint,
            border_color=border_col,
            corner_radius=14,
            blur_enabled=self._blur_enabled,
            border_width=border_w
        )

    def retranslate_ui(self, lang_code=None):
        """Dynamically retranslates all dialog text on language change."""
        self.setWindowTitle(_("Vitre Terminal Settings"))
        self.header_title.setText(_("Vitre Terminal Settings"))
        self.header_badge.setText(_("Terminal"))
        self.btn_close.setToolTip(_("Close"))

        # Tabs - .replace("&", "&&") prevents Qt QTabBar mnemonic from showing '&' as '_'
        self.tabs.setTabText(0, _("Appearance & Themes").replace("&", "&&"))
        self.tabs.setTabText(1, _("Font & Size").replace("&", "&&"))
        self.tabs.setTabText(2, _("Shell & Behavior").replace("&", "&&"))
        self.tabs.setTabText(3, _("Shortcuts").replace("&", "&&"))

        # Bottom buttons
        self.reset_btn.setText(_("Reset to Defaults"))
        self.reset_btn.setToolTip(_("Reset all settings to defaults"))
        self.close_btn.setText(_("Close"))

        # Tab 1: Themes
        if hasattr(self, "theme_cards"):
            for card in self.theme_cards.values():
                card.update_text()
        if hasattr(self, "theme_title"):
            self.theme_title.setText(_("Choose Color Theme:"))
        if hasattr(self, "opacity_lbl"):
            self.opacity_lbl.setText(_("Window Opacity (%):"))
        if hasattr(self, "blur_cb"):
            self.blur_cb.setText(_("Frosted glass background blur effect"))
        if hasattr(self, "cursor_lbl"):
            self.cursor_lbl.setText(_("Cursor Style:"))
        if hasattr(self, "radio_block"):
            self.radio_block.setText(_("Block (█)"))
        if hasattr(self, "radio_beam"):
            self.radio_beam.setText(_("Beam (|)"))
        if hasattr(self, "radio_underline"):
            self.radio_underline.setText(_("Underline (_)"))
        if hasattr(self, "blink_cb"):
            self.blink_cb.setText(_("Blinking cursor"))

        # Tab 2: Typography
        if hasattr(self, "font_lbl"):
            self.font_lbl.setText(_("Font Family:"))
        if hasattr(self, "size_lbl"):
            self.size_lbl.setText(_("Font Size (pt):"))
        if hasattr(self, "size_spin"):
            self.size_spin.setSuffix(f" {_('pt')}")
        if hasattr(self, "line_lbl"):
            self.line_lbl.setText(_("Line Spacing:"))
        if hasattr(self, "line_combo"):
            self.line_combo.setItemText(0, _("Tight (1.0x)"))
            self.line_combo.setItemText(1, _("Normal (1.2x)"))
            self.line_combo.setItemText(2, _("Loose (1.4x)"))
            self.line_combo.setItemText(3, _("Very Loose (1.6x)"))
        if hasattr(self, "preview_title"):
            self.preview_title.setText(_("Live Font Preview:"))
        self._update_preview_text()

        # Tab 3: Shell & Behavior
        if hasattr(self, "shell_lbl"):
            self.shell_lbl.setText(_("Default Shell:"))
        if hasattr(self, "shell_edit"):
            self.shell_edit.setPlaceholderText(_("Leave empty to auto-detect system shell (/bin/bash, powershell)"))
        if hasattr(self, "dir_lbl"):
            self.dir_lbl.setText(_("Initial Directory:"))
        if hasattr(self, "dir_combo"):
            self.dir_combo.setItemText(0, _("User Home Directory (~)"))
            self.dir_combo.setItemText(1, _("Last Used Directory"))
            self.dir_combo.setItemText(2, _("Custom Specified Directory"))
        if hasattr(self, "custom_dir_lbl"):
            self.custom_dir_lbl.setText(_("Custom Directory Path:"))
        if hasattr(self, "browse_dir_btn"):
            self.browse_dir_btn.setText(_("Browse..."))
        if hasattr(self, "scroll_lbl"):
            self.scroll_lbl.setText(_("Scrollback Buffer:"))
        if hasattr(self, "scroll_spin"):
            self.scroll_spin.setSuffix(f" {_('lines')}")
        if hasattr(self, "bell_lbl"):
            self.bell_lbl.setText(_("Bell / Alert Mode:"))
        if hasattr(self, "bell_combo"):
            self.bell_combo.setItemText(0, _("Visual Flash"))
            self.bell_combo.setItemText(1, _("Audio Beep"))
            self.bell_combo.setItemText(2, _("None (Disabled)"))
        if hasattr(self, "copy_sel_cb"):
            self.copy_sel_cb.setText(_("Copy text to clipboard on selection (Copy on Select)"))
        if hasattr(self, "close_tab_exit_cb"):
            self.close_tab_exit_cb.setText(_("Automatically close tab when process exits"))

        # Tab 4: Shortcuts
        if hasattr(self, "shortcuts_desc"):
            self.shortcuts_desc.setText(_("Vitre Terminal keyboard shortcuts and commands:"))
        if hasattr(self, "shortcuts_table"):
            self.shortcuts_table.setHorizontalHeaderLabels([_("Action"), _("Keyboard Shortcut")])
            for r, (action_key, sc_key) in enumerate(SHORTCUTS_MAP):
                item = self.shortcuts_table.item(r, 0)
                if item:
                    item.setText(_(action_key))

