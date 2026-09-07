"""
Vitre Settings - Desktop & Panel View (Masaüstü & Panel)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout
)
from PySide6.QtCore import Qt, Signal, QTimer
from src.vitre_settings.widgets.cards import SettingCard, SettingRow
from src.vitre_settings.widgets.switches import ToggleSwitch, SegmentedButtonGroup
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.core.config import config
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.i18n import _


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
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)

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

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)
        self.title_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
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
                    border-radius: 8px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame#panelModeCard {{
                    background: {tokens['card_bg']};
                    border: 1px solid {tokens['card_border']};
                    border-radius: 8px;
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
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        tokens = get_theme_tokens(self.theme)

        # 1. Header Banner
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

        self.sub_lbl = QLabel(_("Dock konumu, panel düzeni, saat biçimi ve masaüstü davranışları"))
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

        # 1. Panel Mode Section
        self.sec_mode = QLabel("Panel Davranışları")
        self.sec_mode.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_mode)

        mode_grid = QGridLayout()
        mode_grid.setSpacing(10)

        self.card_bottom = PanelModeCard(
            "bottom",
            "Alt Çubuk (Tek Panel)",
            "Artan Linux menü butonu solda, açık uygulamalar ortada, saat ve durum sağda yer alır.",
            not is_double,
            theme=self.theme
        )
        self.card_bottom.selected.connect(self._on_select_panel_mode)
        mode_grid.addWidget(self.card_bottom, 0, 0)

        self.card_double = PanelModeCard(
            "dual",
            "Alt ve Üst Çubuk (Çift Panel)",
            "Üstte saat ve durum paneli, altta bağımsız uygulama dockbar'ı yer alır.",
            is_double,
            theme=self.theme
        )
        self.card_double.selected.connect(self._on_select_panel_mode)
        mode_grid.addWidget(self.card_double, 0, 1)

        layout.addLayout(mode_grid)

        # Panel behaviors card
        card_behaviors = SettingCard(theme=self.theme)

        # Panel seconds toggle
        self.sw_seconds = ToggleSwitch(show_seconds, theme=self.theme)
        self.sw_seconds.toggled.connect(self._on_toggle_seconds)
        row_sec = SettingRow("Panel saatinde saniyeyi göster", "Sistem saatinde saniyeyi gerçek zamanlı gösterir", self.sw_seconds, theme=self.theme)
        card_behaviors.add_widget(row_sec)
        card_behaviors.add_separator()

        # Hide workspaces toggle: "Masaüstü alanlarını gizle"
        hide_workspaces = bool(config.get("panel.hideWorkspaces", not config.get("panel.showWorkspaces", True)))
        self.sw_hide_workspaces = ToggleSwitch(hide_workspaces, theme=self.theme)
        self.sw_hide_workspaces.toggled.connect(self._on_toggle_hide_workspaces)
        row_hide_ws = SettingRow(
            "Masaüstü alanlarını gizle",
            "Üst menüdeki masaüstü alanlarını gizler",
            self.sw_hide_workspaces,
            theme=self.theme
        )
        card_behaviors.add_widget(row_hide_ws)

        layout.addWidget(card_behaviors)

        # 2. Bottom Panel Section
        self.sec_dock = QLabel("Alt Panel (Dock)")
        self.sec_dock.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_dock)

        card_dock = SettingCard(theme=self.theme)

        # Dock Width
        self.btn_dock_width = SegmentedButtonGroup([("full", "Tam Genişlik"), ("fit", "İçerik")], dock_width, theme=self.theme)
        self.btn_dock_width.selection_changed.connect(self._on_dock_width_changed)
        row_dw = SettingRow("Alt Çubuk Boyutu", "Alt çubuğun ekran sonuna kadar veya içerik kadar geniş olması", self.btn_dock_width, theme=self.theme)
        card_dock.add_widget(row_dw)
        card_dock.add_separator()

        # Dock Floating
        self.sw_dock_float = ToggleSwitch(dock_floating, theme=self.theme)
        self.sw_dock_float.toggled.connect(self._on_toggle_dock_float)
        row_df = SettingRow("Yüzen Alt Panel", "Devre dışı bırakıldığında alt panel ekranın alt ve yan kenarlarına tam yapışır", self.sw_dock_float, theme=self.theme)
        card_dock.add_widget(row_df)
        card_dock.add_separator()

        # App Alignment (when full width)
        self.btn_app_align = SegmentedButtonGroup([("left", "Sol"), ("center", "Orta"), ("right", "Sağ")], app_align, theme=self.theme)
        self.btn_app_align.setEnabled(is_full)
        self.btn_app_align.selection_changed.connect(self._on_app_align_changed)
        row_align = SettingRow("Kısayol Konumları", "Alt panel tam genişlikteyken ortadaki kısayolların hizalaması", self.btn_app_align, theme=self.theme)
        card_dock.add_widget(row_align)
        card_dock.add_separator()

        # Panel Pos (when fit width)
        self.btn_panel_pos = SegmentedButtonGroup([("left", "Sol"), ("center", "Orta"), ("right", "Sağ")], panel_pos, theme=self.theme)
        self.btn_panel_pos.setEnabled(not is_full)
        self.btn_panel_pos.selection_changed.connect(self._on_panel_pos_changed)
        row_pos = SettingRow("Alt Panel Konumu", "Alt panel içerik genişliğindeyken panelin ekran üzerindeki yeri", self.btn_panel_pos, theme=self.theme)
        card_dock.add_widget(row_pos)

        layout.addWidget(card_dock)

        # 3. Top Panel Section (only active in double mode)
        self.sec_top = QLabel("Üst Panel")
        self.sec_top.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_top)

        card_top = SettingCard(theme=self.theme)
        self.sw_top_float = ToggleSwitch(top_floating, theme=self.theme)
        self.sw_top_float.setEnabled(is_double)
        self.sw_top_float.toggled.connect(self._on_toggle_top_float)
        row_tf = SettingRow("Yüzen Üst Panel", "Devre dışı bırakıldığında üst panel ekranın üst ve yan kenarlarına tam yapışır", self.sw_top_float, theme=self.theme)
        card_top.add_widget(row_tf)
        layout.addWidget(card_top)

        layout.addStretch(1)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self._init_ui()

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
