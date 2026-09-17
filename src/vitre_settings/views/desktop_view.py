"""
Vitre Settings - Desktop & Panel View (Masaüstü ve Panel)
Provides configuration for Single vs Dual panel modes, dock positioning, widths,
alignment, floating panel style, workspace indicators, and clock seconds.
"""

import os
import time
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout, QPushButton
)
from PySide6.QtCore import Qt, Signal, QTimer
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch, SegmentedButtonGroup
from src.vitre_settings.theme_helper import get_theme_tokens
from src.vitre_shell.core.config import config
from src.vitre_shell.qvitre.alert import QVitreAlert
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


class PanelModeCard(QFrame):
    """
    Selectable option card for Single vs Dual panel modes.
    """
    selected = Signal(str)

    def __init__(self, mode_id: str, title: str, description: str, is_selected: bool = False, parent=None, theme=None):
        super().__init__(parent)
        self.mode_id = mode_id
        self.is_selected = is_selected
        self.theme = theme
        self.raw_title = title
        self.raw_desc = description
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("panelModeCard")
        self._init_ui(title, description)

    def _init_ui(self, title: str, description: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(6)

        title_row = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.check_lbl = QLabel()
        title_row.addWidget(self.title_lbl)
        title_row.addStretch(1)
        title_row.addWidget(self.check_lbl)
        layout.addLayout(title_row)

        self.desc_lbl = QLabel(description)
        self.desc_lbl.setWordWrap(True)
        layout.addWidget(self.desc_lbl)

        self.update_theme(self.theme)

    def retranslate_ui(self, title: str, description: str):
        """Retranslates the card title and description in-place."""
        self.raw_title = title
        self.raw_desc = description
        self.title_lbl.setText(title)
        self.desc_lbl.setText(description)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.title_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        self.check_lbl.setStyleSheet("background: transparent; border: none;")
        self.desc_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        if self.is_selected:
            self.check_lbl.setPixmap(SvgIconHelper.pixmap("check", tokens['accent'], 14))
        else:
            self.check_lbl.clear()

        if self.is_selected:
            self.setStyleSheet(f"""
                QFrame#panelModeCard {{
                    background: {tokens['highlight_bg']};
                    border: 1.5px solid {tokens['accent']};
                    border-radius: 10px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame#panelModeCard {{
                    background: {tokens['card_bg']};
                    border: 1px solid {tokens['card_border']};
                    border-radius: 10px;
                }}
                QFrame#panelModeCard:hover {{
                    border: 1px solid {tokens['card_hover_border']};
                    background: {tokens['card_hover_bg']};
                }}
            """)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.update_theme(self.theme)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.mode_id)


class DesktopView(QWidget):
    """
    Desktop layout, panel configuration (Single vs Dual, dock floating, widths, alignment).
    Supports live reactive retranslation and theme switching in-place.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()
        try:
            vl_subscribe(self._on_language_changed)
        except Exception:
            pass

    def closeEvent(self, event):
        try:
            vl_unsubscribe(self._on_language_changed)
        except Exception:
            pass
        super().closeEvent(event)

    def _on_language_changed(self, lang_code: str = None):
        self.retranslate_ui(lang_code)

    def _init_ui(self):
        # Guard against destructive layout re-creation
        if self.layout() is not None:
            self.retranslate_ui()
            return

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 24)
        layout.setSpacing(16)

        tokens = get_theme_tokens(self.theme)

        # -------------------------------------------------------------
        # Header Banner
        # -------------------------------------------------------------
        self.banner = QFrame()
        self.banner.setObjectName("desktopBanner")
        self.banner.setStyleSheet(f"""
            QFrame#desktopBanner {{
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
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("layout", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        self.title_lbl = QLabel(_("Desktop & Panel"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        info_col.addWidget(self.title_lbl)

        self.sub_lbl = QLabel(_("Dock position, panel layout, clock format and desktop behavior"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
        info_col.addWidget(self.sub_lbl)
        b_layout.addLayout(info_col)
        b_layout.addStretch(1)
        layout.addWidget(self.banner)

        panel_mode = config.get("panel.mode", "dual")
        is_double = (panel_mode in ("dual", "double"))
        dock_width = config.get("panel.dockWidth", "full")
        is_full = (dock_width == "full")
        dock_floating = bool(config.get("panel.dockFloating", True))
        top_floating = bool(config.get("panel.topFloating", True))
        show_seconds = bool(config.get("panel.showSeconds", False))
        app_align = config.get("panel.appAlign", "center")
        panel_pos = config.get("panel.panelPos", "center")

        # -------------------------------------------------------------
        # Section 1: Panel Mode Selection
        # -------------------------------------------------------------
        self.sec_mode = QLabel(_("Panel Behaviors"))
        self.sec_mode.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_mode)

        mode_grid = QGridLayout()
        mode_grid.setSpacing(12)

        self.card_bottom = PanelModeCard(
            "bottom",
            _("Bottom Bar (Single Panel)"),
            _("App menu button on left, open apps in center, clock and status on right."),
            not is_double,
            theme=self.theme
        )
        self.card_bottom.selected.connect(self._on_select_panel_mode)
        mode_grid.addWidget(self.card_bottom, 0, 0)

        self.card_double = PanelModeCard(
            "dual",
            _("Top and Bottom Bars (Dual Panel)"),
            _("Clock and status panel on top, independent application dockbar at bottom."),
            is_double,
            theme=self.theme
        )
        self.card_double.selected.connect(self._on_select_panel_mode)
        mode_grid.addWidget(self.card_double, 0, 1)

        layout.addLayout(mode_grid)

        # Panel behaviors card
        self.card_behaviors = SettingCard(theme=self.theme)

        # Panel seconds toggle
        self.sw_seconds = ToggleSwitch(show_seconds, theme=self.theme)
        self.sw_seconds.toggled.connect(self._on_toggle_seconds)
        self.row_sec = SettingRow(
            _("Show seconds on panel clock"),
            _("Displays seconds in real-time on system clock"),
            self.sw_seconds,
            theme=self.theme
        )
        self.card_behaviors.add_widget(self.row_sec)
        self.card_behaviors.add_separator()

        # Hide workspaces toggle
        hide_workspaces = bool(config.get("panel.hideWorkspaces", not config.get("panel.showWorkspaces", True)))
        self.sw_hide_workspaces = ToggleSwitch(hide_workspaces, theme=self.theme)
        self.sw_hide_workspaces.toggled.connect(self._on_toggle_hide_workspaces)
        self.row_hide_ws = SettingRow(
            _("Hide workspaces"),
            _("Hides workspace switcher from top panel"),
            self.sw_hide_workspaces,
            theme=self.theme
        )
        self.card_behaviors.add_widget(self.row_hide_ws)

        layout.addWidget(self.card_behaviors)

        # -------------------------------------------------------------
        # Section 2: Bottom Panel (Dock)
        # -------------------------------------------------------------
        self.sec_dock = QLabel(_("Bottom Panel (Dock)"))
        self.sec_dock.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_dock)

        self.card_dock = SettingCard(theme=self.theme)

        # Dock Width
        self.btn_dock_width = SegmentedButtonGroup(
            [("full", _("Full Width")), ("fit", _("Fit Content"))],
            dock_width,
            theme=self.theme
        )
        self.btn_dock_width.selection_changed.connect(self._on_dock_width_changed)
        self.row_dw = SettingRow(
            _("Bottom Bar Width"),
            _("Extend bottom bar to screen edges or fit to content"),
            self.btn_dock_width,
            theme=self.theme
        )
        self.card_dock.add_widget(self.row_dw)
        self.card_dock.add_separator()

        # Dock Floating
        self.sw_dock_float = ToggleSwitch(dock_floating, theme=self.theme)
        self.sw_dock_float.toggled.connect(self._on_toggle_dock_float)
        self.row_df = SettingRow(
            _("Floating Bottom Panel"),
            _("When disabled, bottom panel docks flush to screen edges"),
            self.sw_dock_float,
            theme=self.theme
        )
        self.card_dock.add_widget(self.row_df)
        self.card_dock.add_separator()

        # App Alignment (when full width)
        self.btn_app_align = SegmentedButtonGroup(
            [("left", _("Left")), ("center", _("Center")), ("right", _("Right"))],
            app_align,
            theme=self.theme
        )
        self.btn_app_align.setEnabled(is_full)
        self.btn_app_align.selection_changed.connect(self._on_app_align_changed)
        self.row_align = SettingRow(
            _("Shortcut Alignment"),
            _("Alignment of center shortcuts when bottom panel is full width"),
            self.btn_app_align,
            theme=self.theme
        )
        self.card_dock.add_widget(self.row_align)
        self.card_dock.add_separator()

        # Panel Pos (when fit width)
        self.btn_panel_pos = SegmentedButtonGroup(
            [("left", _("Left")), ("center", _("Center")), ("right", _("Right"))],
            panel_pos,
            theme=self.theme
        )
        self.btn_panel_pos.setEnabled(not is_full)
        self.btn_panel_pos.selection_changed.connect(self._on_panel_pos_changed)
        self.row_pos = SettingRow(
            _("Bottom Panel Position"),
            _("Position of dock on screen when fit to content width"),
            self.btn_panel_pos,
            theme=self.theme
        )
        self.card_dock.add_widget(self.row_pos)

        layout.addWidget(self.card_dock)

        # -------------------------------------------------------------
        # Section 3: Top Panel Section (only active in double mode)
        # -------------------------------------------------------------
        self.sec_top = QLabel(_("Top Panel"))
        self.sec_top.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_top)

        self.card_top = SettingCard(theme=self.theme)
        self.sw_top_float = ToggleSwitch(top_floating, theme=self.theme)
        self.sw_top_float.setEnabled(is_double)
        self.sw_top_float.toggled.connect(self._on_toggle_top_float)
        self.row_tf = SettingRow(
            _("Floating Top Panel"),
            _("When disabled, top panel docks flush to screen top and sides"),
            self.sw_top_float,
            theme=self.theme
        )
        self.card_top.add_widget(self.row_tf)
        layout.addWidget(self.card_top)

        # -------------------------------------------------------------
        # Section 4: Desktop Reset Section
        # -------------------------------------------------------------
        self.sec_desktop = QLabel(_("Desktop"))
        self.sec_desktop.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_desktop)

        self.card_desktop = SettingCard(theme=self.theme)
        self.btn_reset_desktop = QPushButton(_("Reset Desktop"))
        self.btn_reset_desktop.setCursor(Qt.PointingHandCursor)
        self._style_reset_btn(self.btn_reset_desktop, tokens)
        self.btn_reset_desktop.clicked.connect(self._on_reset_desktop_clicked)

        self.row_reset = SettingRow(
            _("Reset Desktop"),
            _("Restore default desktop shortcuts and layout"),
            self.btn_reset_desktop,
            theme=self.theme
        )
        self.row_reset.clicked.connect(self._on_reset_desktop_clicked)
        self.card_desktop.add_widget(self.row_reset)
        layout.addWidget(self.card_desktop)

        layout.addStretch(1)

    def retranslate_ui(self, lang_code: str = None):
        """Retranslates all text on the desktop & panel settings page in-place."""
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Desktop & Panel"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Dock position, panel layout, clock format and desktop behavior"))

        # 1. Panel Behaviors
        if hasattr(self, "sec_mode"):
            self.sec_mode.setText(_("Panel Behaviors"))
        if hasattr(self, "card_bottom"):
            self.card_bottom.retranslate_ui(
                _("Bottom Bar (Single Panel)"),
                _("App menu button on left, open apps in center, clock and status on right.")
            )
        if hasattr(self, "card_double"):
            self.card_double.retranslate_ui(
                _("Top and Bottom Bars (Dual Panel)"),
                _("Clock and status panel on top, independent application dockbar at bottom.")
            )
        if hasattr(self, "row_sec"):
            self.row_sec.retranslate_ui(
                _("Show seconds on panel clock"),
                _("Displays seconds in real-time on system clock")
            )
        if hasattr(self, "row_hide_ws"):
            self.row_hide_ws.retranslate_ui(
                _("Hide workspaces"),
                _("Hides workspace switcher from top panel")
            )

        # 2. Bottom Panel (Dock)
        if hasattr(self, "sec_dock"):
            self.sec_dock.setText(_("Bottom Panel (Dock)"))
        if hasattr(self, "row_dw"):
            self.row_dw.retranslate_ui(
                _("Bottom Bar Width"),
                _("Extend bottom bar to screen edges or fit to content")
            )
        if hasattr(self, "btn_dock_width"):
            self.btn_dock_width.set_option_label("full", _("Full Width"))
            self.btn_dock_width.set_option_label("fit", _("Fit Content"))
        if hasattr(self, "row_df"):
            self.row_df.retranslate_ui(
                _("Floating Bottom Panel"),
                _("When disabled, bottom panel docks flush to screen edges")
            )
        if hasattr(self, "row_align"):
            self.row_align.retranslate_ui(
                _("Shortcut Alignment"),
                _("Alignment of center shortcuts when bottom panel is full width")
            )
        if hasattr(self, "btn_app_align"):
            self.btn_app_align.set_option_label("left", _("Left"))
            self.btn_app_align.set_option_label("center", _("Center"))
            self.btn_app_align.set_option_label("right", _("Right"))
        if hasattr(self, "row_pos"):
            self.row_pos.retranslate_ui(
                _("Bottom Panel Position"),
                _("Position of dock on screen when fit to content width")
            )
        if hasattr(self, "btn_panel_pos"):
            self.btn_panel_pos.set_option_label("left", _("Left"))
            self.btn_panel_pos.set_option_label("center", _("Center"))
            self.btn_panel_pos.set_option_label("right", _("Right"))

        # 3. Top Panel
        if hasattr(self, "sec_top"):
            self.sec_top.setText(_("Top Panel"))
        if hasattr(self, "row_tf"):
            self.row_tf.retranslate_ui(
                _("Floating Top Panel"),
                _("When disabled, top panel docks flush to screen top and sides")
            )

        # 4. Desktop
        if hasattr(self, "sec_desktop"):
            self.sec_desktop.setText(_("Desktop"))
        if hasattr(self, "row_reset"):
            self.row_reset.retranslate_ui(
                _("Reset Desktop"),
                _("Restore default desktop shortcuts and layout")
            )
        if hasattr(self, "btn_reset_desktop") and not getattr(self, "_reset_feedback_active", False):
            self.btn_reset_desktop.setText(_("Reset Desktop"))

    def update_theme(self, theme=None):
        """Live theme update without destroying the widget tree."""
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#desktopBanner {{
                    background: {tokens['banner_bg']};
                    border: 1px solid {tokens['banner_border']};
                    border-radius: 12px;
                }}
            """)
            self.icon_lbl.setStyleSheet(f"""
                QLabel {{
                    background: {tokens['banner_icon_bg']};
                    border: none;
                    border-radius: 10px;
                }}
            """)
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("layout", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

        if hasattr(self, "sec_mode"):
            self.sec_mode.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        if hasattr(self, "sec_dock"):
            self.sec_dock.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "sec_top"):
            self.sec_top.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")

        if hasattr(self, "card_bottom"):
            self.card_bottom.update_theme(self.theme)
        if hasattr(self, "card_double"):
            self.card_double.update_theme(self.theme)
        if hasattr(self, "card_behaviors"):
            self.card_behaviors.update_theme(self.theme)
        if hasattr(self, "card_dock"):
            self.card_dock.update_theme(self.theme)
        if hasattr(self, "card_top"):
            self.card_top.update_theme(self.theme)
        if hasattr(self, "sec_desktop"):
            self.sec_desktop.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        if hasattr(self, "card_desktop"):
            self.card_desktop.update_theme(self.theme)
        if hasattr(self, "btn_reset_desktop") and not getattr(self, "_reset_feedback_active", False):
            self._style_reset_btn(self.btn_reset_desktop, tokens)

    def _on_select_panel_mode(self, mode_id: str):
        config.set("panel.mode", mode_id)
        is_double = (mode_id in ("dual", "double"))
        if hasattr(self, "card_bottom"):
            self.card_bottom.set_selected(not is_double)
        if hasattr(self, "card_double"):
            self.card_double.set_selected(is_double)
        if hasattr(self, "sw_top_float"):
            self.sw_top_float.setEnabled(is_double)

    def _on_toggle_seconds(self, checked: bool):
        config.set("panel.showSeconds", checked)

    def _on_toggle_hide_workspaces(self, checked: bool):
        config.set("panel.hideWorkspaces", checked)
        config.set("panel.showWorkspaces", not checked)

    def _on_dock_width_changed(self, val: str):
        config.set("panel.dockWidth", val)
        is_full = (val == "full")
        if hasattr(self, "btn_app_align"):
            self.btn_app_align.setEnabled(is_full)
        if hasattr(self, "btn_panel_pos"):
            self.btn_panel_pos.setEnabled(not is_full)

    def _on_toggle_dock_float(self, checked: bool):
        config.set("panel.dockFloating", checked)

    def _on_app_align_changed(self, val: str):
        config.set("panel.appAlign", val)

    def _on_panel_pos_changed(self, val: str):
        config.set("panel.panelPos", val)

    def _on_toggle_top_float(self, checked: bool):
        config.set("panel.topFloating", checked)

    def _style_reset_btn(self, btn: QPushButton, tokens: dict):
        btn.setStyleSheet(f"""
            QPushButton {{
                background: {tokens.get('btn_bg', 'rgba(255, 255, 255, 0.05)')};
                border: 1px solid {tokens.get('btn_border', 'rgba(255, 255, 255, 0.12)')};
                color: {tokens.get('btn_text', '#ffffff')};
                padding: 6px 14px;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {tokens.get('btn_hover_bg', '#3b82f6')};
                border-color: {tokens.get('btn_hover_border', '#2563eb')};
                color: {tokens.get('btn_hover_text', '#ffffff')};
            }}
            QPushButton:pressed {{
                background: {tokens.get('accent', '#2563eb')};
                color: #ffffff;
            }}
        """)

    def _on_reset_desktop_clicked(self):
        def _do_reset():
            # 1. Update config
            try:
                config.set("desktop.shortcut_positions", {})
                config.set("desktop.initialized_defaults", False)
                config.set("desktop.reset_trigger", time.time())
                config.save()
            except Exception:
                pass

            # 2. Emit event bus for immediate reaction
            try:
                from src.vitre_shell.core.event_bus import bus
                bus.emit("desktop_reset")
            except Exception:
                pass

            # 3. Clean up broken symlinks across desktop folders directly on disk
            for desk_folder in [Path.home() / "Desktop", Path.home() / "Masaüstü"]:
                try:
                    if desk_folder.exists():
                        for entry in desk_folder.iterdir():
                            if (os.path.islink(entry) or entry.is_symlink()) and not entry.exists():
                                try:
                                    entry.unlink(missing_ok=True)
                                except Exception:
                                    try:
                                        os.remove(entry)
                                    except Exception:
                                        pass
                except Exception:
                    pass

            # 4. Button visual feedback: "✓ Reset" / "✓ Sıfırlandı"
            tokens = get_theme_tokens(self.theme)
            if hasattr(self, "btn_reset_desktop"):
                self._reset_feedback_active = True
                self.btn_reset_desktop.setText(_("✓ Reset"))
                self.btn_reset_desktop.setStyleSheet(f"""
                    QPushButton {{
                        background: {tokens.get('success_bg', 'rgba(22, 163, 74, 0.15)')};
                        border: 1px solid {tokens.get('success', '#16a34a')};
                        color: {tokens.get('success', '#16a34a')};
                        padding: 6px 14px;
                        border-radius: 6px;
                        font-size: 12px;
                        font-weight: 700;
                    }}
                """)

                def _restore_btn():
                    self._reset_feedback_active = False
                    if hasattr(self, "btn_reset_desktop"):
                        self.btn_reset_desktop.setText(_("Reset Desktop"))
                        self._style_reset_btn(self.btn_reset_desktop, get_theme_tokens(self.theme))

                QTimer.singleShot(2200, _restore_btn)

        alert = QVitreAlert.question(
            parent=self,
            title=_("Reset Desktop"),
            message=_("Are you sure you want to reset the desktop to default shortcuts and layout?"),
            theme=self.theme
        )
        alert.accepted.connect(_do_reset)
        return alert
