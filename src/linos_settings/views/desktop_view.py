"""
LinOS Settings - Desktop & Panel View (Masaüstü & Panel)
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QGridLayout
)
from PySide6.QtCore import Qt, Signal
from src.linos_settings.widgets.cards import SettingCard, SettingRow
from src.linos_settings.widgets.switches import ToggleSwitch, SegmentedButtonGroup
from src.linos_shell.core.config import config
from src.linos_shell.i18n import _


class PanelModeCard(QFrame):
    """
    Selectable option card for Single vs Dual panel modes.
    """
    selected = Signal(str)

    def __init__(self, mode_id: str, title: str, description: str, is_selected: bool = False, parent=None):
        super().__init__(parent)
        self.mode_id = mode_id
        self.is_selected = is_selected
        self.setCursor(Qt.PointingHandCursor)
        self._init_ui(title, description)

    def _init_ui(self, title: str, description: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(4)

        title_row = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #ffffff;")
        self.check_lbl = QLabel("✓" if self.is_selected else "")
        self.check_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #3b82f6;")
        title_row.addWidget(self.title_lbl)
        title_row.addStretch(1)
        title_row.addWidget(self.check_lbl)
        layout.addLayout(title_row)

        desc_lbl = QLabel(description)
        desc_lbl.setStyleSheet("font-size: 12.5px; color: #a1a1aa;")
        desc_lbl.setWordWrap(True)
        layout.addWidget(desc_lbl)

        self.set_selected(self.is_selected)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.check_lbl.setText("✓" if selected else "")
        if selected:
            self.setStyleSheet("""
                QFrame {
                    background: rgba(59, 130, 246, 0.14);
                    border: 1.5px solid #3b82f6;
                    border-radius: 8px;
                }
            """)
        else:
            self.setStyleSheet("""
                QFrame {
                    background: rgba(255, 255, 255, 0.03);
                    border: 1px solid transparent;
                    border-radius: 8px;
                }
                QFrame:hover {
                    border: 1px solid rgba(59, 130, 246, 0.35);
                    background: rgba(255, 255, 255, 0.05);
                }
            """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.selected.emit(self.mode_id)
        super().mousePressEvent(event)


class DesktopView(QWidget):
    """
    Desktop layout, panel configuration (Single vs Dual, dock floating, widths, alignment).
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 1. Blue Header Banner — temiz, ek kartlar olmadan
        # 1. Blue Header Banner — temiz, ek kartlar olmadan
        banner = QFrame()
        banner.setStyleSheet("""
            QFrame {
                background: rgba(37, 99, 235, 0.20);
                border: 1px solid rgba(59, 130, 246, 0.32);
                border-radius: 12px;
            }
        """)
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(48, 48)
        icon_lbl.setStyleSheet("""
            QLabel {
                background: rgba(255, 255, 255, 0.10);
                border: none;
                border-radius: 10px;
            }
        """)
        icon_lbl.setAlignment(Qt.AlignCenter)
        from src.linos_shell.qlinos.svgicons import SvgIconHelper
        icon_lbl.setPixmap(SvgIconHelper.pixmap("layout", "#ffffff", 26))
        b_layout.addWidget(icon_lbl, 0, Qt.AlignVCenter)
        title_lbl = QLabel(_("Desktop & Panel"))
        title_lbl.setStyleSheet("font-size: 17px; font-weight: 700; color: #ffffff; background: transparent; border: none;")
        b_layout.addWidget(title_lbl, 0, Qt.AlignVCenter)
        b_layout.addStretch(1)
        layout.addWidget(banner)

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
        sec_mode = QLabel("Panel Davranışı")
        sec_mode.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff;")
        layout.addWidget(sec_mode)

        mode_grid = QGridLayout()
        mode_grid.setSpacing(10)

        self.card_bottom = PanelModeCard(
            "bottom",
            "Alt Çubuk (Tek Panel)",
            "LinOS menü butonu solda, açık uygulamalar ortada, saat ve durum sağda yer alır.",
            not is_double
        )
        self.card_bottom.selected.connect(self._on_select_panel_mode)
        mode_grid.addWidget(self.card_bottom, 0, 0)

        self.card_double = PanelModeCard(
            "dual",
            "Alt ve Üst Çubuk (Çift Panel)",
            "Üstte saat ve durum paneli, altta bağımsız uygulama dockbar'ı yer alır.",
            is_double
        )
        self.card_double.selected.connect(self._on_select_panel_mode)
        mode_grid.addWidget(self.card_double, 0, 1)

        layout.addLayout(mode_grid)

        # Panel seconds toggle
        card_sec = SettingCard()
        self.sw_seconds = ToggleSwitch(show_seconds)
        self.sw_seconds.toggled.connect(self._on_toggle_seconds)
        row_sec = SettingRow("Panel saatinde saniyeyi göster", "Sistem saatinde saniyeyi gerçek zamanlı gösterir", self.sw_seconds)
        card_sec.add_widget(row_sec)
        layout.addWidget(card_sec)

        # 2. Bottom Panel Section
        sec_dock = QLabel("Alt Panel (Dock)")
        sec_dock.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_dock)

        card_dock = SettingCard()

        # Dock Width
        self.btn_dock_width = SegmentedButtonGroup([("full", "Tam Genişlik"), ("fit", "İçerik")], dock_width)
        self.btn_dock_width.selection_changed.connect(self._on_dock_width_changed)
        row_dw = SettingRow("Alt Çubuk Boyutu", "Alt çubuğun ekran sonuna kadar veya içerik kadar geniş olması", self.btn_dock_width)
        card_dock.add_widget(row_dw)
        card_dock.add_separator()

        # Dock Floating
        self.sw_dock_float = ToggleSwitch(dock_floating)
        self.sw_dock_float.toggled.connect(self._on_toggle_dock_float)
        row_df = SettingRow("Yüzen Alt Panel", "Devre dışı bırakıldığında alt panel ekranın alt ve yan kenarlarına tam yapışır", self.sw_dock_float)
        card_dock.add_widget(row_df)
        card_dock.add_separator()

        # App Alignment (when full width)
        self.btn_app_align = SegmentedButtonGroup([("left", "Sol"), ("center", "Orta"), ("right", "Sağ")], app_align)
        self.btn_app_align.setEnabled(is_full)
        self.btn_app_align.selection_changed.connect(self._on_app_align_changed)
        row_align = SettingRow("Kısayol Konumları", "Alt panel tam genişlikteyken ortadaki kısayolların hizalaması", self.btn_app_align)
        card_dock.add_widget(row_align)
        card_dock.add_separator()

        # Panel Pos (when fit width)
        self.btn_panel_pos = SegmentedButtonGroup([("left", "Sol"), ("center", "Orta"), ("right", "Sağ")], panel_pos)
        self.btn_panel_pos.setEnabled(not is_full)
        self.btn_panel_pos.selection_changed.connect(self._on_panel_pos_changed)
        row_pos = SettingRow("Alt Panel Konumu", "Alt panel içerik genişliğindeyken panelin ekran üzerindeki yeri", self.btn_panel_pos)
        card_dock.add_widget(row_pos)

        layout.addWidget(card_dock)

        # 3. Top Panel Section (only active in double mode)
        sec_top = QLabel("Üst Panel")
        sec_top.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #ffffff; margin-top: 4px;")
        layout.addWidget(sec_top)

        card_top = SettingCard()
        self.sw_top_float = ToggleSwitch(top_floating)
        self.sw_top_float.setEnabled(is_double)
        self.sw_top_float.toggled.connect(self._on_toggle_top_float)
        row_tf = SettingRow("Yüzen Üst Panel", "Devre dışı bırakıldığında üst panel ekranın üst ve yan kenarlarına tam yapışır", self.sw_top_float)
        card_top.add_widget(row_tf)
        layout.addWidget(card_top)

        layout.addStretch(1)

    def _on_select_panel_mode(self, mode_id: str):
        config.set("panel.mode", mode_id)
        self._init_ui()

    def _on_toggle_seconds(self, checked: bool):
        config.set("panel.showSeconds", checked)

    def _on_dock_width_changed(self, val: str):
        config.set("panel.dockWidth", val)
        self._init_ui()

    def _on_toggle_dock_float(self, checked: bool):
        config.set("panel.dockFloating", checked)

    def _on_app_align_changed(self, val: str):
        config.set("panel.appAlign", val)

    def _on_panel_pos_changed(self, val: str):
        config.set("panel.panelPos", val)

    def _on_toggle_top_float(self, checked: bool):
        config.set("panel.topFloating", checked)
