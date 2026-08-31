"""
Vitre Settings - Mouse & Touchpad View (Fare ve Dokunmatik Alan)
Provides pointer speed sensitivity adjustment, touchpad enable/disable toggle,
connected USB/Bluetooth/internal mouse discovery, natural scrolling, palm rejection,
and an interactive live testing zone.
"""

import time
from typing import Optional, Dict, Any, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QSlider, QGridLayout, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QCursor

from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.widgets.switches import ToggleSwitch, SegmentedButtonGroup
from src.vitre_settings.widgets.dropdown import QVitreDropDown
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.input_service import input_service
from src.vitre_shell.services.cursor_service import cursor_service, CursorThemeType
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.event_bus import bus
from src.vitre_shell.i18n import _


class InteractiveMouseTestWidget(QFrame):
    """
    Interactive test canvas for testing mouse buttons (left, right, middle),
    wheel scrolling, and double-click speeds with visual feedback.
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("mouseTestWidget")
        self.setMinimumHeight(140)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)

        self._active_button = None
        self._last_click_time = 0.0
        self._double_click_success = False
        self._double_click_diff_ms = 0
        self._scroll_delta = 0
        self._scroll_direction = ""
        self._click_count = 0

        # Reset feedback timer
        self._reset_timer = QTimer(self)
        self._reset_timer.setInterval(1200)
        self._reset_timer.timeout.connect(self._clear_highlights)

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        self.update()

    def _clear_highlights(self):
        self._active_button = None
        self._double_click_success = False
        self._scroll_direction = ""
        self._reset_timer.stop()
        self.update()

    def mousePressEvent(self, event):
        now = time.time()
        diff = int((now - self._last_click_time) * 1000)

        btn = event.button()
        if btn == Qt.LeftButton:
            self._active_button = "left"
        elif btn == Qt.RightButton:
            self._active_button = "right"
        elif btn == Qt.MiddleButton:
            self._active_button = "middle"

        self._click_count += 1

        if diff <= input_service.double_click_speed and diff > 40:
            self._double_click_success = True
            self._double_click_diff_ms = diff
        else:
            self._double_click_success = False

        self._last_click_time = now
        self._reset_timer.start()
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event):
        self.update()
        event.accept()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        self._scroll_delta += delta
        self._scroll_direction = "Yukarı (Scroll Up)" if delta > 0 else "Aşağı (Scroll Down)"
        self._reset_timer.start()
        self.update()
        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]
        w = self.width()
        h = self.height()

        # Card container backdrop
        bg_col = QColor(0, 0, 0, 10) if is_light else QColor(255, 255, 255, 10)
        border_col = QColor(0, 0, 0, 25) if is_light else QColor(255, 255, 255, 25)
        painter.setBrush(QBrush(bg_col))
        painter.setPen(QPen(border_col, 1))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 10, 10)

        # Draw mini mouse illustration on the left
        mouse_x = 35.0
        mouse_y = 22.0
        mouse_w = 60.0
        mouse_h = 95.0

        body_col = QColor(255, 255, 255, 20) if not is_light else QColor(0, 0, 0, 15)
        painter.setBrush(QBrush(body_col))
        painter.setPen(QPen(QColor(tokens["accent"] if self._active_button else tokens["card_border"]), 1.5))
        painter.drawRoundedRect(QRectF(mouse_x, mouse_y, mouse_w, mouse_h), 22, 22)

        # Left button area
        lb_rect = QRectF(mouse_x + 2, mouse_y + 2, (mouse_w / 2) - 3, 36)
        lb_col = QColor(tokens["accent"]) if self._active_button == "left" else (QColor(0, 0, 0, 20) if is_light else QColor(255, 255, 255, 20))
        painter.setBrush(QBrush(lb_col))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(lb_rect, 10, 10)

        # Right button area
        rb_rect = QRectF(mouse_x + (mouse_w / 2) + 1, mouse_y + 2, (mouse_w / 2) - 3, 36)
        rb_col = QColor(tokens["accent"]) if self._active_button == "right" else (QColor(0, 0, 0, 20) if is_light else QColor(255, 255, 255, 20))
        painter.setBrush(QBrush(rb_col))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(rb_rect, 10, 10)

        # Scroll wheel
        wheel_rect = QRectF(mouse_x + (mouse_w / 2) - 4, mouse_y + 12, 8, 20)
        wheel_col = QColor("#38bdf8") if self._active_button == "middle" or self._scroll_direction else (QColor(0, 0, 0, 60) if is_light else QColor(255, 255, 255, 70))
        painter.setBrush(QBrush(wheel_col))
        painter.drawRoundedRect(wheel_rect, 4, 4)

        # Text labels and indicators on the right
        text_x = 120
        painter.setFont(QFont("Inter, Ubuntu, sans-serif", 11, QFont.Bold))
        painter.setPen(QColor(tokens["text_main"]))
        painter.drawText(text_x, 38, _("Interactive Test Area"))

        painter.setFont(QFont("Inter, Ubuntu, sans-serif", 9))
        painter.setPen(QColor(tokens["text_secondary"]))
        hint = "Fare düğmelerine tıklayın, çift tıklayın veya tekerleği kaydırın."
        painter.drawText(text_x, 58, hint)

        # Dynamic Status Pills & Badges
        status_y = 86
        badge_x = text_x

        # 1. Last Click Badge
        click_text = "Tıklama Yok"
        if self._active_button == "left":
            click_text = "Sol Düğme (Left Click)"
        elif self._active_button == "right":
            click_text = "Sağ Düğme (Right Click)"
        elif self._active_button == "middle":
            click_text = "Orta Düğme (Middle Click)"

        btn_badge_bg = QColor(tokens["accent_light"]) if self._active_button else (QColor(0, 0, 0, 15) if is_light else QColor(255, 255, 255, 15))
        painter.setBrush(QBrush(btn_badge_bg))
        painter.setPen(QPen(QColor(tokens["accent"] if self._active_button else tokens["card_border"]), 1))
        painter.drawRoundedRect(QRectF(badge_x, status_y, 165, 26), 6, 6)

        painter.setPen(QColor(tokens["text_main"]))
        painter.setFont(QFont("Inter, Ubuntu, sans-serif", 8, QFont.Bold))
        painter.drawText(QRectF(badge_x, status_y, 165, 26), Qt.AlignCenter, click_text)

        # 2. Double Click Indicator
        badge2_x = badge_x + 175
        if self._double_click_success:
            dc_bg = QColor(tokens["success_bg"])
            dc_pen = QColor(tokens["success_border"])
            dc_fg = QColor(tokens["success"])
            dc_text = f"✓ Çift Tıklama! ({self._double_click_diff_ms} ms)"
        else:
            dc_bg = QColor(0, 0, 0, 15) if is_light else QColor(255, 255, 255, 15)
            dc_pen = QColor(tokens["card_border"])
            dc_fg = QColor(tokens["text_muted"])
            dc_text = "Çift Tıklama Bekleniyor"

        painter.setBrush(QBrush(dc_bg))
        painter.setPen(QPen(dc_pen, 1))
        painter.drawRoundedRect(QRectF(badge2_x, status_y, 185, 26), 6, 6)

        painter.setPen(dc_fg)
        painter.setFont(QFont("Inter, Ubuntu, sans-serif", 8, QFont.Bold))
        painter.drawText(QRectF(badge2_x, status_y, 185, 26), Qt.AlignCenter, dc_text)

        # 3. Scroll Direction
        if self._scroll_direction:
            badge3_x = badge2_x + 195
            if badge3_x + 160 < w:
                painter.setBrush(QBrush(QColor(tokens["banner_icon_bg"])))
                painter.setPen(QPen(QColor(tokens["accent"]), 1))
                painter.drawRoundedRect(QRectF(badge3_x, status_y, 160, 26), 6, 6)
                painter.setPen(QColor(tokens["text_main"]))
                painter.drawText(QRectF(badge3_x, status_y, 160, 26), Qt.AlignCenter, self._scroll_direction)


class MouseView(QWidget):
    """
    Mouse & Touchpad management tab:
     - Connected pointing devices (USB, Bluetooth, built-in I2C)
     - Touchpad toggle switch, speed slider, tap-to-click, natural scroll, palm rejection
     - Mouse pointer speed sensitivity, primary button, acceleration profile
     - Live interactive test area
    """
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme
        self._device_widgets: List[QWidget] = []
        self._init_ui()

        # Subscribe to bus events
        bus.subscribe("input_devices_changed", self._on_devices_changed)
        bus.subscribe("input_settings_changed", self._on_settings_changed)

    def _init_ui(self):
        if self.layout():
            QWidget().setLayout(self.layout())

        self._device_widgets.clear()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        tokens = get_theme_tokens(self.theme)
        is_light = tokens["is_light"]

        # ------------------------------------------------------------------- #
        # 1. Header Banner
        # ------------------------------------------------------------------- #
        self.banner = QFrame()
        self.banner.setObjectName("mouseBanner")
        b_layout = QHBoxLayout(self.banner)
        b_layout.setContentsMargins(18, 18, 18, 18)
        b_layout.setSpacing(16)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(48, 48)
        self.icon_lbl.setAlignment(Qt.AlignCenter)
        self.icon_lbl.setPixmap(SvgIconHelper.pixmap("mouse", tokens['banner_icon_fg'], 26))
        b_layout.addWidget(self.icon_lbl, 0, Qt.AlignVCenter)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.title_lbl = QLabel(_("Mouse & Touchpad"))
        self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
        self.sub_lbl = QLabel("Fare hassasiyeti, dokunmatik alan kontrolü ve bağlı işaretçi aygıtları")
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        title_box.addWidget(self.title_lbl)
        title_box.addWidget(self.sub_lbl)
        b_layout.addLayout(title_box)

        b_layout.addStretch(1)

        dev_count = len(input_service.devices)
        self.count_badge = StatusBadge(f"{dev_count} {_('Connected')}", "info", theme=self.theme)
        b_layout.addWidget(self.count_badge, 0, Qt.AlignVCenter)

        layout.addWidget(self.banner)

        # ------------------------------------------------------------------- #
        # 2. Connected Devices Section (Bağlı Fare ve İşaretçiler)
        # ------------------------------------------------------------------- #
        dev_header = QHBoxLayout()
        self.sec_devices = QLabel(_("Connected Pointing Devices"))
        self.sec_devices.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        dev_header.addWidget(self.sec_devices)
        dev_header.addStretch(1)

        self.btn_refresh = QPushButton(_("Detect") + " / " + _("Refresh"))
        self.btn_refresh.setIcon(SvgIconHelper.icon("refresh", tokens['text_secondary'], 13))
        self.btn_refresh.setCursor(Qt.PointingHandCursor)
        self.btn_refresh.clicked.connect(self._on_refresh_clicked)
        dev_header.addWidget(self.btn_refresh)
        layout.addLayout(dev_header)

        self.card_devices = SettingCard(theme=self.theme)
        self._populate_device_list()
        layout.addWidget(self.card_devices)

        # ------------------------------------------------------------------- #
        # 3. Mouse Settings Section (Fare Ayarları & Hassasiyet)
        # ------------------------------------------------------------------- #
        self.sec_mouse = QLabel(_("Mouse Sensitivity") + " & " + _("Settings"))
        self.sec_mouse.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_mouse)

        card_mouse = SettingCard(theme=self.theme)

        # 3.1 Mouse Pointer Speed Slider
        speed_box = QHBoxLayout()
        speed_info = QVBoxLayout()
        speed_info.setSpacing(2)
        s_title = QLabel(_("Pointer Speed") + " / " + _("Mouse Sensitivity"))
        s_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        s_desc = QLabel("Fare imlecinin ekrandaki hareket hızı ve hassasiyeti")
        s_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        speed_info.addWidget(s_title)
        speed_info.addWidget(s_desc)
        speed_box.addLayout(speed_info, 1)

        self.lbl_mouse_speed = QLabel(f"%{input_service.mouse_speed}")
        self.lbl_mouse_speed.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 45px;")
        self.lbl_mouse_speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        speed_box.addWidget(self.lbl_mouse_speed)

        card_mouse.add_widget(self._wrap_layout(speed_box))

        self.slider_mouse_speed = QSlider(Qt.Horizontal)
        self.slider_mouse_speed.setRange(10, 100)
        self.slider_mouse_speed.setValue(input_service.mouse_speed)
        self.slider_mouse_speed.valueChanged.connect(self._on_mouse_speed_changed)
        card_mouse.add_widget(self.slider_mouse_speed)

        card_mouse.add_separator()

        # 3.2 Primary Button (Sol / Sağ El)
        self.seg_primary = SegmentedButtonGroup(
            [("left", _("Left") + " (Sol El / Sağlak)"), ("right", _("Right") + " (Sağ El / Solak)")],
            default_value=input_service.primary_button,
            theme=self.theme
        )
        self.seg_primary.selection_changed.connect(input_service.set_primary_button)
        row_primary = SettingRow(_("Primary Button"), "Birincil tıklama ve seçim işlevi için ana düğme", self.seg_primary, theme=self.theme)
        card_mouse.add_widget(row_primary)

        card_mouse.add_separator()

        # 3.3 Mouse Natural Scroll
        self.sw_mouse_natural = ToggleSwitch(checked=input_service.mouse_natural_scroll, theme=self.theme)
        self.sw_mouse_natural.toggled.connect(input_service.set_mouse_natural_scroll)
        row_mouse_nat = SettingRow(_("Natural Scrolling"), "Fare tekerleğini çevirdiğinizde sayfayı doğal yönde kaydır", self.sw_mouse_natural, theme=self.theme)
        card_mouse.add_widget(row_mouse_nat)

        card_mouse.add_separator()

        # 3.4 Acceleration Profile
        self.seg_accel = SegmentedButtonGroup(
            [("adaptive", "Uyarlamalı (Önerilen)"), ("flat", "Sabit (Düz İvme)")],
            default_value=input_service.mouse_accel,
            theme=self.theme
        )
        self.seg_accel.selection_changed.connect(input_service.set_mouse_accel)
        row_accel = SettingRow(_("Pointer Acceleration"), "Hızlı el hareketlerinde imlecin kat ettiği mesafeyi dinamik olarak artır", self.seg_accel, theme=self.theme)
        card_mouse.add_widget(row_accel)

        card_mouse.add_separator()

        # 3.5 Double-click Speed Slider
        dc_box = QHBoxLayout()
        dc_info = QVBoxLayout()
        dc_info.setSpacing(2)
        dc_title = QLabel(_("Double-Click Speed"))
        dc_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        dc_desc = QLabel("İki tıklamanın çift tıklama sayılması için gereken maksimum süre")
        dc_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        dc_info.addWidget(dc_title)
        dc_info.addWidget(dc_desc)
        dc_box.addLayout(dc_info, 1)

        self.lbl_dc_speed = QLabel(f"{input_service.double_click_speed} ms")
        self.lbl_dc_speed.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 55px;")
        self.lbl_dc_speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        dc_box.addWidget(self.lbl_dc_speed)

        card_mouse.add_widget(self._wrap_layout(dc_box))

        self.slider_dc_speed = QSlider(Qt.Horizontal)
        self.slider_dc_speed.setRange(200, 800)
        self.slider_dc_speed.setValue(input_service.double_click_speed)
        self.slider_dc_speed.valueChanged.connect(self._on_dc_speed_changed)
        card_mouse.add_widget(self.slider_dc_speed)

        layout.addWidget(card_mouse)

        # ------------------------------------------------------------------- #
        # 4. Touchpad Section (Dokunmatik Alan)
        # ------------------------------------------------------------------- #
        self.sec_touchpad = QLabel(_("Touchpad"))
        self.sec_touchpad.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_touchpad)

        self.card_touchpad = SettingCard(theme=self.theme)

        # 4.1 Master Enable/Disable Switch
        self.sw_tp_master = ToggleSwitch(checked=input_service.touchpad_enabled, theme=self.theme)
        self.sw_tp_master.toggled.connect(self._on_touchpad_master_toggled)
        self.row_tp_master = SettingRow(_("Enable Touchpad"), "Dahili dokunmatik alanı ve çoklu parmak hareketlerini aç / kapat", self.sw_tp_master, theme=self.theme)
        self.card_touchpad.add_widget(self.row_tp_master)

        self.card_touchpad.add_separator()

        # Container for sub-touchpad options
        self.tp_sub_widget = QWidget()
        self.tp_sub_layout = QVBoxLayout(self.tp_sub_widget)
        self.tp_sub_layout.setContentsMargins(0, 0, 0, 0)
        self.tp_sub_layout.setSpacing(10)

        # 4.2 Touchpad Speed
        tp_speed_box = QHBoxLayout()
        tp_speed_info = QVBoxLayout()
        tp_speed_info.setSpacing(2)
        tps_title = QLabel("Dokunmatik Alan Hassasiyeti")
        tps_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        tps_desc = QLabel("Dokunmatik yüzey üzerindeki parmak kaydırma hassasiyeti")
        tps_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        tp_speed_info.addWidget(tps_title)
        tp_speed_info.addWidget(tps_desc)
        tp_speed_box.addLayout(tp_speed_info, 1)

        self.lbl_tp_speed = QLabel(f"%{input_service.touchpad_speed}")
        self.lbl_tp_speed.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 45px;")
        self.lbl_tp_speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tp_speed_box.addWidget(self.lbl_tp_speed)

        self.tp_sub_layout.addWidget(self._wrap_layout(tp_speed_box))

        self.slider_tp_speed = QSlider(Qt.Horizontal)
        self.slider_tp_speed.setRange(10, 100)
        self.slider_tp_speed.setValue(input_service.touchpad_speed)
        self.slider_tp_speed.valueChanged.connect(self._on_tp_speed_changed)
        self.tp_sub_layout.addWidget(self.slider_tp_speed)

        # 4.3 Tap to click
        self.sw_tap = ToggleSwitch(checked=input_service.tap_to_click, theme=self.theme)
        self.sw_tap.toggled.connect(input_service.set_tap_to_click)
        row_tap = SettingRow(_("Tap to Click"), "Fiziksel olarak basmak yerine yüzeye tek dokunuşla tıklama yap", self.sw_tap, theme=self.theme)
        self.tp_sub_layout.addWidget(row_tap)

        # 4.4 Natural scroll
        self.sw_tp_natural = ToggleSwitch(checked=input_service.touchpad_natural_scroll, theme=self.theme)
        self.sw_tp_natural.toggled.connect(input_service.set_touchpad_natural_scroll)
        row_tp_nat = SettingRow(_("Natural Scrolling"), "İki parmakla kaydırma yaparken içerik parmak yönünde hareket eder", self.sw_tp_natural, theme=self.theme)
        self.tp_sub_layout.addWidget(row_tp_nat)

        # 4.5 Palm Rejection (Disable while typing)
        self.sw_typing = ToggleSwitch(checked=input_service.disable_while_typing, theme=self.theme)
        self.sw_typing.toggled.connect(input_service.set_disable_while_typing)
        row_typing = SettingRow(_("Disable Touchpad While Typing"), "Klavyede yazı yazarken avuç içi temaslarının imleci kaydırmasını önle", self.sw_typing, theme=self.theme)
        self.tp_sub_layout.addWidget(row_typing)

        # 4.6 Auto disable on external mouse
        self.sw_ext_mouse = ToggleSwitch(checked=input_service.disable_on_external_mouse, theme=self.theme)
        self.sw_ext_mouse.toggled.connect(input_service.set_disable_on_external_mouse)
        row_ext = SettingRow(_("Disable Touchpad when External Mouse is Connected"), "Bilgisayara USB veya Bluetooth fare bağlandığında dokunmatiği otomatik kapat", self.sw_ext_mouse, theme=self.theme)
        self.tp_sub_layout.addWidget(row_ext)

        # 4.7 Scroll method
        self.seg_scroll = SegmentedButtonGroup(
            [("two_finger", "İki Parmakla"), ("edge", "Kenardan Kaydırma")],
            default_value=input_service.scroll_method,
            theme=self.theme
        )
        self.seg_scroll.selection_changed.connect(input_service.set_scroll_method)
        row_scroll = SettingRow("Kaydırma Yöntemi", "Sayfa ve pencereleri kaydırmak için kullanılacak hareket", self.seg_scroll, theme=self.theme)
        self.tp_sub_layout.addWidget(row_scroll)

        self.card_touchpad.add_widget(self.tp_sub_widget)
        self._update_touchpad_sub_enabled(input_service.touchpad_enabled)

        layout.addWidget(self.card_touchpad)

        # ------------------------------------------------------------------- #
        # 4b. System Cursor Design & App Launch Spinner (İşaretçi & Açılış)
        # ------------------------------------------------------------------- #
        self.sec_cursor = QLabel("Sistem Fare İşaretçisi ve Açılış Animasyonu")
        self.sec_cursor.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_cursor)

        card_cursor = SettingCard(theme=self.theme)

        # 4b.1 Cursor Theme
        self.combo_cur_theme = QVitreDropDown(theme=self.theme)
        themes_list = [
            ("Vitre Camgöbeği Neon (Önerilen)", CursorThemeType.VITRE_CYAN),
            ("Vitre Koyu Aero", CursorThemeType.VITRE_DARK),
            ("Vitre Modern Cam", CursorThemeType.VITRE_GLASS),
            ("Klasik Beyaz", CursorThemeType.CLASSIC_WHITE),
        ]
        cur_selected = 0
        for i, (name, val) in enumerate(themes_list):
            self.combo_cur_theme.addItem(name, val)
            if val == cursor_service.theme:
                cur_selected = i
        self.combo_cur_theme.setCurrentIndex(cur_selected)
        self.combo_cur_theme.currentIndexChanged.connect(lambda idx: self._on_cursor_theme_changed(self.combo_cur_theme.itemData(idx)))
        row_cur_theme = SettingRow("İşaretçi Teması", "Masaüstü ve pencereler için vektörel fare işaretçisi stili", self.combo_cur_theme, theme=self.theme)
        card_cursor.add_widget(row_cur_theme)
        card_cursor.add_separator()

        # 4b.2 Cursor Size
        cur_size_box = QHBoxLayout()
        cur_size_info = QVBoxLayout()
        cur_size_title = QLabel("İşaretçi Boyutu")
        cur_size_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        cur_size_desc = QLabel("Ekranda görüntülenen fare işaretçisi piksel büyüklüğü (20px - 48px)")
        cur_size_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        cur_size_info.addWidget(cur_size_title)
        cur_size_info.addWidget(cur_size_desc)
        cur_size_box.addLayout(cur_size_info, 1)

        self.lbl_cur_size = QLabel(f"{cursor_service.size} px")
        self.lbl_cur_size.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 50px;")
        self.lbl_cur_size.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        cur_size_box.addWidget(self.lbl_cur_size)

        card_cursor.add_widget(self._wrap_layout(cur_size_box))

        self.slider_cur_size = QSlider(Qt.Horizontal)
        self.slider_cur_size.setRange(20, 48)
        self.slider_cur_size.setValue(cursor_service.size)
        self.slider_cur_size.valueChanged.connect(self._on_cursor_size_changed)
        card_cursor.add_widget(self.slider_cur_size)
        card_cursor.add_separator()

        # 4b.3 App Launch Spinner Animation
        self.sw_launch_anim = ToggleSwitch(checked=cursor_service.app_launch_feedback, theme=self.theme)
        self.sw_launch_anim.toggled.connect(cursor_service.set_app_launch_feedback)
        row_launch = SettingRow(
            "Uygulama Açılışında Dönen İşaretçi",
            "Uygulamalar başlatılırken imlecin yanında 60 FPS dönen şık yuvarlak açılış animasyonu göster",
            self.sw_launch_anim,
            theme=self.theme
        )
        card_cursor.add_widget(row_launch)
        card_cursor.add_separator()

        # 4b.4 Test Launch Spinner Button
        self.btn_test_launch = QPushButton(" Dönen Açılış Animasyonunu Sına (2.8 sn)")
        self.btn_test_launch.setIcon(SvgIconHelper.icon("play", "#ffffff", 14))
        self.btn_test_launch.setCursor(Qt.PointingHandCursor)
        self.btn_test_launch.clicked.connect(self._on_test_cursor_launch_anim)
        row_test = SettingRow(
            "İşlem Başlatma Testi",
            "Uygulama açılışında farenin yanında dönen yuvarlağı canlı olarak test edin",
            self.btn_test_launch,
            theme=self.theme
        )
        card_cursor.add_widget(row_test)

        layout.addWidget(card_cursor)

        # ------------------------------------------------------------------- #
        # 5. Interactive Live Test Area (İnteraktif Sınama & Test Alanı)
        # ------------------------------------------------------------------- #
        self.sec_test = QLabel(_("Interactive Test Area"))
        self.sec_test.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_test)

        self.test_widget = InteractiveMouseTestWidget(theme=self.theme)
        layout.addWidget(self.test_widget)

        layout.addStretch(1)
        self.update_theme(self.theme)

    def _wrap_layout(self, layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        w.setStyleSheet("background: transparent; border: none;")
        return w

    # ----------------------------------------------------------------------- #
    # Device Listing UI
    # ----------------------------------------------------------------------- #
    def _populate_device_list(self):
        # Clear existing device widgets
        for w in self._device_widgets:
            w.deleteLater()
        self._device_widgets.clear()

        tokens = get_theme_tokens(self.theme)
        devices = input_service.devices

        if not devices:
            lbl_empty = QLabel("Bağlı herhangi bir fare veya dokunmatik aygıt bulunamadı.")
            lbl_empty.setStyleSheet(f"font-size: 12.5px; color: {tokens['text_muted']}; padding: 10px 0; background: transparent; border: none;")
            self.card_devices.add_widget(lbl_empty)
            self._device_widgets.append(lbl_empty)
            return

        for idx, dev in enumerate(devices):
            if idx > 0:
                sep = QFrame()
                sep.setFrameShape(QFrame.HLine)
                sep.setStyleSheet(f"background: {tokens['separator']}; max-height: 1px; margin: 4px 0px; border: none;")
                self.card_devices.add_widget(sep)
                self._device_widgets.append(sep)

            row = QFrame()
            row.setStyleSheet("background: transparent; border: none;")
            r_layout = QHBoxLayout(row)
            r_layout.setContentsMargins(0, 4, 0, 4)
            r_layout.setSpacing(12)

            # Icon
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(36, 36)
            icon_lbl.setAlignment(Qt.AlignCenter)
            icon_name = "mouse" if dev.get("type") == "mouse" else ("touchpad" if dev.get("type") == "touchpad" else "usb")
            icon_lbl.setStyleSheet(f"""
                background: {tokens['banner_icon_bg']};
                border: 1px solid {tokens['card_border']};
                border-radius: 8px;
            """)
            icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, tokens['accent'], 18))
            r_layout.addWidget(icon_lbl)

            # Name & info
            info_layout = QVBoxLayout()
            info_layout.setSpacing(2)
            name_lbl = QLabel(dev.get("name", "Bilinmeyen Aygıt"))
            name_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
            
            sub_text = dev.get("port") or f"Arayüz: {dev.get('bus', 'USB').upper()}"
            if dev.get("battery") is not None:
                sub_text += f" • 🔋 %{dev.get('battery')} Pil"
            
            sub_lbl = QLabel(sub_text)
            sub_lbl.setStyleSheet(f"font-size: 11px; color: {tokens['text_secondary']}; background: transparent; border: none;")
            info_layout.addWidget(name_lbl)
            info_layout.addWidget(sub_lbl)
            r_layout.addLayout(info_layout, 1)

            # Bus badge (USB / Bluetooth / I2C)
            bus_name = dev.get("bus", "USB").upper()
            bus_badge = StatusBadge(bus_name, "info", theme=self.theme)
            r_layout.addWidget(bus_badge)

            # Status badge (Aktif / Bağlı / Devre Dışı)
            is_active = dev.get("active", True) and dev.get("connected", True)
            status_badge = StatusBadge("Aktif" if is_active else ("Bağlı" if dev.get("connected") else "Devre Dışı"), "success" if is_active else "warning", theme=self.theme)
            r_layout.addWidget(status_badge)

            self.card_devices.add_widget(row)
            self._device_widgets.append(row)

    def _on_devices_changed(self, devices):
        self._populate_device_list()
        dev_count = len(devices)
        self.count_badge.setText(f"{dev_count} {_('Connected')}")

    def _on_settings_changed(self, settings: dict):
        if "mouse_speed" in settings:
            self.slider_mouse_speed.blockSignals(True)
            self.slider_mouse_speed.setValue(settings["mouse_speed"])
            self.lbl_mouse_speed.setText(f"%{settings['mouse_speed']}")
            self.slider_mouse_speed.blockSignals(False)

        if "touchpad_enabled" in settings:
            self.sw_tp_master.setChecked(settings["touchpad_enabled"], animate=True)
            self._update_touchpad_sub_enabled(settings["touchpad_enabled"])

    def _on_refresh_clicked(self):
        input_service.refresh_devices()

    def _on_mouse_speed_changed(self, val: int):
        self.lbl_mouse_speed.setText(f"%{val}")
        input_service.set_mouse_speed(val)

    def _on_dc_speed_changed(self, val: int):
        self.lbl_dc_speed.setText(f"{val} ms")
        input_service.set_double_click_speed(val)

    def _on_tp_speed_changed(self, val: int):
        self.lbl_tp_speed.setText(f"%{val}")
        input_service.set_touchpad_speed(val)

    def _on_touchpad_master_toggled(self, enabled: bool):
        input_service.set_touchpad_enabled(enabled)
        self._update_touchpad_sub_enabled(enabled)

    def _update_touchpad_sub_enabled(self, enabled: bool):
        self.tp_sub_widget.setEnabled(enabled)
        self.tp_sub_widget.setGraphicsEffect(None)
        if not enabled:
            self.tp_sub_widget.setStyleSheet("QWidget { opacity: 0.45; }")
        else:
            self.tp_sub_widget.setStyleSheet("")

    def _on_cursor_theme_changed(self, theme_val: str):
        if theme_val:
            cursor_service.set_theme(theme_val)

    def _on_cursor_size_changed(self, val: int):
        self.lbl_cur_size.setText(f"{val} px")
        cursor_service.set_size(val)

    def _on_test_cursor_launch_anim(self):
        cursor_service.start_app_launch_animation(duration_ms=2800, app_name="Vitre Test")

    def update_theme(self, theme=None):
        if theme:
            self.theme = theme
        tokens = get_theme_tokens(self.theme)

        if hasattr(self, "banner"):
            self.banner.setStyleSheet(f"""
                QFrame#mouseBanner {{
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
            self.icon_lbl.setPixmap(SvgIconHelper.pixmap("mouse", tokens['banner_icon_fg'], 26))
            self.title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {tokens['banner_text']}; background: transparent; border: none;")
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['text_secondary']}; background: transparent; border: none;")

        if hasattr(self, "btn_refresh"):
            self.btn_refresh.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['btn_bg']};
                    border: 1px solid {tokens['btn_border']};
                    color: {tokens['btn_text']};
                    padding: 5px 12px;
                    border-radius: 6px;
                    font-size: 12px;
                }}
                QPushButton:hover {{
                    background: {tokens['btn_hover_bg']};
                    border-color: {tokens['btn_hover_border']};
                    color: {tokens['btn_hover_text']};
                }}
            """)

        if hasattr(self, "btn_test_launch"):
            self.btn_test_launch.setStyleSheet(f"""
                QPushButton {{
                    background: {tokens['accent']};
                    border: 1px solid {tokens['accent_light']};
                    color: #ffffff;
                    padding: 6px 14px;
                    border-radius: 6px;
                    font-size: 12px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: #2563eb;
                }}
            """)

        track_col = "rgba(0, 0, 0, 0.14)" if tokens["is_light"] else "rgba(255, 255, 255, 0.16)"
        active_col = tokens["accent"]

        slider_style = f"""
            QSlider::groove:horizontal {{
                height: 6px;
                background: {track_col};
                border-radius: 3px;
            }}
            QSlider::sub-page:horizontal {{
                background: {active_col};
                border-radius: 3px;
            }}
            QSlider::handle:horizontal {{
                background: #ffffff;
                border: 2px solid {tokens['accent']};
                width: 16px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 8px;
            }}
            QSlider::handle:horizontal:hover {{
                background: {tokens['accent']};
                border-color: #ffffff;
            }}
        """
        if hasattr(self, "slider_mouse_speed"):
            self.slider_mouse_speed.setStyleSheet(slider_style)
        if hasattr(self, "slider_dc_speed"):
            self.slider_dc_speed.setStyleSheet(slider_style)
        if hasattr(self, "slider_tp_speed"):
            self.slider_tp_speed.setStyleSheet(slider_style)
        if hasattr(self, "slider_cur_size"):
            self.slider_cur_size.setStyleSheet(slider_style)

        if hasattr(self, "test_widget"):
            self.test_widget.update_theme(self.theme)

        # Update cards
        for card in self.findChildren(SettingCard):
            card.update_theme(self.theme)
