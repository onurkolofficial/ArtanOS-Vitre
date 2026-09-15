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
    QGridLayout, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QSize, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QCursor

from src.vitre_settings.widgets.cards import SettingCard, SettingRow, StatusBadge
from src.vitre_settings.widgets.switches import ToggleSwitch, SegmentedButtonGroup
from src.vitre_settings.widgets.dropdown import QVitreDropDown
from src.vitre_settings.widgets import QVitreSlider
from src.vitre_settings.theme_helper import get_theme_tokens, format_btn_text
from src.vitre_shell.services.input_service import input_service
from src.vitre_shell.services.cursor_service import cursor_service, CursorThemeType
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.core.event_bus import bus
from src.vitre_locales import _, subscribe as vl_subscribe, unsubscribe as vl_unsubscribe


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

    def retranslate_ui(self):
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
        self._scroll_direction = "up" if delta > 0 else "down"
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
        hint = _("Click, double-click mouse buttons or scroll the wheel to test.")
        painter.drawText(text_x, 58, hint)

        # Dynamic Status Pills & Badges
        status_y = 86
        badge_x = text_x

        # 1. Last Click Badge
        click_text = _("No Click")
        if self._active_button == "left":
            click_text = _("Left Click")
        elif self._active_button == "right":
            click_text = _("Right Click")
        elif self._active_button == "middle":
            click_text = _("Middle Click")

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
            dc_text = f"✓ {_('Double-Click!')} ({self._double_click_diff_ms} ms)"
        else:
            dc_bg = QColor(0, 0, 0, 15) if is_light else QColor(255, 255, 255, 15)
            dc_pen = QColor(tokens["card_border"])
            dc_fg = QColor(tokens["text_muted"])
            dc_text = _("Waiting for Double-Click")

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
                scroll_text = _("Scroll Up") if self._scroll_direction == "up" else _("Scroll Down")
                painter.setBrush(QBrush(QColor(tokens["banner_icon_bg"])))
                painter.setPen(QPen(QColor(tokens["accent"]), 1))
                painter.drawRoundedRect(QRectF(badge3_x, status_y, 160, 26), 6, 6)
                painter.setPen(QColor(tokens["text_main"]))
                painter.drawText(QRectF(badge3_x, status_y, 160, 26), Qt.AlignCenter, scroll_text)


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
        if self.layout() is not None:
            self.retranslate_ui()
            return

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
        self.sub_lbl = QLabel(_("Mouse sensitivity, touchpad control and connected pointing devices"))
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")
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

        self.btn_refresh = QPushButton(format_btn_text(_("Detect") + " / " + _("Refresh")))
        self.btn_refresh.setIcon(SvgIconHelper.fixed_icon("refresh", tokens['text_secondary'], 13))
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
        self.sec_mouse = QLabel(_("Mouse Sensitivity & Settings"))
        self.sec_mouse.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; background: transparent; border: none;")
        layout.addWidget(self.sec_mouse)

        card_mouse = SettingCard(theme=self.theme)

        # 3.1 Mouse Pointer Speed Slider
        speed_box = QHBoxLayout()
        speed_info = QVBoxLayout()
        speed_info.setSpacing(2)
        self.s_title = QLabel(_("Pointer Speed & Mouse Sensitivity"))
        self.s_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.s_desc = QLabel(_("Movement speed and responsiveness of the mouse cursor on screen"))
        self.s_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        speed_info.addWidget(self.s_title)
        speed_info.addWidget(self.s_desc)
        speed_box.addLayout(speed_info, 1)

        self.lbl_mouse_speed = QLabel(f"%{input_service.mouse_speed}")
        self.lbl_mouse_speed.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 45px;")
        self.lbl_mouse_speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        speed_box.addWidget(self.lbl_mouse_speed)

        card_mouse.add_widget(self._wrap_layout(speed_box))

        self.slider_mouse_speed = QVitreSlider(Qt.Horizontal, theme=self.theme)
        self.slider_mouse_speed.setRange(10, 100)
        self.slider_mouse_speed.setValue(input_service.mouse_speed)
        self.slider_mouse_speed.valueChanged.connect(self._on_mouse_speed_changed)
        card_mouse.add_widget(self.slider_mouse_speed)

        card_mouse.add_separator()

        # 3.2 Primary Button (Sol / Sağ El)
        self.seg_primary = SegmentedButtonGroup(
            [("left", _("Left (Right-handed)")), ("right", _("Right (Left-handed)"))],
            default_value=input_service.primary_button,
            theme=self.theme
        )
        self.seg_primary.selection_changed.connect(input_service.set_primary_button)
        self.row_primary = SettingRow(
            _("Primary Button"),
            _("Main button used for primary click and selection"),
            self.seg_primary,
            theme=self.theme
        )
        card_mouse.add_widget(self.row_primary)

        card_mouse.add_separator()

        # 3.3 Mouse Natural Scroll
        self.sw_mouse_natural = ToggleSwitch(checked=input_service.mouse_natural_scroll, theme=self.theme)
        self.sw_mouse_natural.toggled.connect(input_service.set_mouse_natural_scroll)
        self.row_mouse_nat = SettingRow(
            _("Natural Scrolling"),
            _("Scroll page content in the natural direction when moving the mouse wheel"),
            self.sw_mouse_natural,
            theme=self.theme
        )
        card_mouse.add_widget(self.row_mouse_nat)

        card_mouse.add_separator()

        # 3.4 Acceleration Profile
        self.seg_accel = SegmentedButtonGroup(
            [("adaptive", _("Adaptive (Recommended)")), ("flat", _("Flat (Linear)"))],
            default_value=input_service.mouse_accel,
            theme=self.theme
        )
        self.seg_accel.selection_changed.connect(input_service.set_mouse_accel)
        self.row_accel = SettingRow(
            _("Pointer Acceleration"),
            _("Dynamically increases cursor travel distance during fast hand movements"),
            self.seg_accel,
            theme=self.theme
        )
        card_mouse.add_widget(self.row_accel)

        card_mouse.add_separator()

        # 3.5 Double-click Speed Slider
        dc_box = QHBoxLayout()
        dc_info = QVBoxLayout()
        dc_info.setSpacing(2)
        self.dc_title = QLabel(_("Double-Click Speed"))
        self.dc_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.dc_desc = QLabel(_("Maximum delay allowed between two clicks to register as a double-click"))
        self.dc_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        dc_info.addWidget(self.dc_title)
        dc_info.addWidget(self.dc_desc)
        dc_box.addLayout(dc_info, 1)

        self.lbl_dc_speed = QLabel(f"{input_service.double_click_speed} ms")
        self.lbl_dc_speed.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 55px;")
        self.lbl_dc_speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        dc_box.addWidget(self.lbl_dc_speed)

        card_mouse.add_widget(self._wrap_layout(dc_box))

        self.slider_dc_speed = QVitreSlider(Qt.Horizontal, theme=self.theme)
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
        self.row_tp_master = SettingRow(
            _("Enable Touchpad"),
            _("Turn built-in touchpad and multi-finger gestures on or off"),
            self.sw_tp_master,
            theme=self.theme
        )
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
        self.tps_title = QLabel(_("Touchpad Sensitivity"))
        self.tps_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.tps_desc = QLabel(_("Sensitivity of finger glide tracking on touchpad surface"))
        self.tps_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        tp_speed_info.addWidget(self.tps_title)
        tp_speed_info.addWidget(self.tps_desc)
        tp_speed_box.addLayout(tp_speed_info, 1)

        self.lbl_tp_speed = QLabel(f"%{input_service.touchpad_speed}")
        self.lbl_tp_speed.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 45px;")
        self.lbl_tp_speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tp_speed_box.addWidget(self.lbl_tp_speed)

        self.tp_sub_layout.addWidget(self._wrap_layout(tp_speed_box))

        self.slider_tp_speed = QVitreSlider(Qt.Horizontal, theme=self.theme)
        self.slider_tp_speed.setRange(10, 100)
        self.slider_tp_speed.setValue(input_service.touchpad_speed)
        self.slider_tp_speed.valueChanged.connect(self._on_tp_speed_changed)
        self.tp_sub_layout.addWidget(self.slider_tp_speed)

        # 4.3 Tap to click
        self.sw_tap = ToggleSwitch(checked=input_service.tap_to_click, theme=self.theme)
        self.sw_tap.toggled.connect(input_service.set_tap_to_click)
        self.row_tap = SettingRow(
            _("Tap to Click"),
            _("Tap surface with single finger to click instead of physical press"),
            self.sw_tap,
            theme=self.theme
        )
        self.tp_sub_layout.addWidget(self.row_tap)

        # 4.4 Natural scroll
        self.sw_tp_natural = ToggleSwitch(checked=input_service.touchpad_natural_scroll, theme=self.theme)
        self.sw_tp_natural.toggled.connect(input_service.set_touchpad_natural_scroll)
        self.row_tp_nat = SettingRow(
            _("Natural Scrolling"),
            _("Content follows finger motion direction during two-finger scrolling"),
            self.sw_tp_natural,
            theme=self.theme
        )
        self.tp_sub_layout.addWidget(self.row_tp_nat)

        # 4.5 Palm Rejection (Disable while typing)
        self.sw_typing = ToggleSwitch(checked=input_service.disable_while_typing, theme=self.theme)
        self.sw_typing.toggled.connect(input_service.set_disable_while_typing)
        self.row_typing = SettingRow(
            _("Disable Touchpad While Typing"),
            _("Prevent unintentional palm touches from moving the cursor while typing"),
            self.sw_typing,
            theme=self.theme
        )
        self.tp_sub_layout.addWidget(self.row_typing)

        # 4.6 Auto disable on external mouse
        self.sw_ext_mouse = ToggleSwitch(checked=input_service.disable_on_external_mouse, theme=self.theme)
        self.sw_ext_mouse.toggled.connect(input_service.set_disable_on_external_mouse)
        self.row_ext = SettingRow(
            _("Disable Touchpad when External Mouse is Connected"),
            _("Automatically turn off touchpad when USB or Bluetooth mouse is connected"),
            self.sw_ext_mouse,
            theme=self.theme
        )
        self.tp_sub_layout.addWidget(self.row_ext)

        # 4.7 Scroll method
        self.seg_scroll = SegmentedButtonGroup(
            [("two_finger", _("Two Fingers")), ("edge", _("Edge Scrolling"))],
            default_value=input_service.scroll_method,
            theme=self.theme
        )
        self.seg_scroll.selection_changed.connect(input_service.set_scroll_method)
        self.row_scroll = SettingRow(
            _("Scrolling Method"),
            _("Gesture used to scroll pages and windows"),
            self.seg_scroll,
            theme=self.theme
        )
        self.tp_sub_layout.addWidget(self.row_scroll)

        self.card_touchpad.add_widget(self.tp_sub_widget)
        self._update_touchpad_sub_enabled(input_service.touchpad_enabled)

        layout.addWidget(self.card_touchpad)

        # ------------------------------------------------------------------- #
        # 4b. System Cursor Design & App Launch Spinner (İşaretçi & Açılış)
        # ------------------------------------------------------------------- #
        self.sec_cursor = QLabel(_("System Cursor & App Launch Animation"))
        self.sec_cursor.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {tokens['text_main']}; margin-top: 4px; background: transparent; border: none;")
        layout.addWidget(self.sec_cursor)

        card_cursor = SettingCard(theme=self.theme)

        # 4b.1 Cursor Theme
        self.combo_cur_theme = QVitreDropDown(theme=self.theme)
        themes_list = [
            (_("Vitre Dark Aero (Default)"), CursorThemeType.VITRE_DARK),
            (_("Vitre Light Aero"), CursorThemeType.VITRE_LIGHT),
            (_("Vitre White Glass"), CursorThemeType.VITRE_WHITE_GLASS),
            (_("Vitre Black Glass"), CursorThemeType.VITRE_BLACK_GLASS),
        ]
        cur_selected = 0
        for i, (name, val) in enumerate(themes_list):
            self.combo_cur_theme.addItem(name, val)
            if val == cursor_service.theme:
                cur_selected = i
        self.combo_cur_theme.setCurrentIndex(cur_selected)
        self.combo_cur_theme.currentIndexChanged.connect(lambda idx: self._on_cursor_theme_changed(self.combo_cur_theme.itemData(idx)))
        self.row_cur_theme = SettingRow(
            _("Cursor Theme"),
            _("Vector pointer style for desktop and application windows"),
            self.combo_cur_theme,
            theme=self.theme
        )
        card_cursor.add_widget(self.row_cur_theme)
        card_cursor.add_separator()

        # 4b.2 Cursor Size
        cur_size_box = QHBoxLayout()
        cur_size_info = QVBoxLayout()
        self.cur_size_title = QLabel(_("Cursor Size"))
        self.cur_size_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")
        self.cur_size_desc = QLabel(_("Pixel size of mouse cursor displayed on screen (20px - 48px)"))
        self.cur_size_desc.setStyleSheet(f"font-size: 11.5px; color: {tokens['text_secondary']}; background: transparent; border: none;")
        cur_size_info.addWidget(self.cur_size_title)
        cur_size_info.addWidget(self.cur_size_desc)
        cur_size_box.addLayout(cur_size_info, 1)

        self.lbl_cur_size = QLabel(f"{cursor_service.size} px")
        self.lbl_cur_size.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {tokens['accent']}; background: transparent; border: none; min-width: 50px;")
        self.lbl_cur_size.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        cur_size_box.addWidget(self.lbl_cur_size)

        card_cursor.add_widget(self._wrap_layout(cur_size_box))

        self.slider_cur_size = QVitreSlider(Qt.Horizontal, theme=self.theme)
        self.slider_cur_size.setRange(20, 48)
        self.slider_cur_size.setValue(cursor_service.size)
        self.slider_cur_size.valueChanged.connect(self._on_cursor_size_changed)
        card_cursor.add_widget(self.slider_cur_size)
        card_cursor.add_separator()

        # 4b.3 App Launch Spinner Animation
        self.sw_launch_anim = ToggleSwitch(checked=cursor_service.app_launch_feedback, theme=self.theme)
        self.sw_launch_anim.toggled.connect(cursor_service.set_app_launch_feedback)
        self.row_launch = SettingRow(
            _("App Launch Spinning Cursor"),
            _("Display elegant 60 FPS spinning cursor ring while launching apps"),
            self.sw_launch_anim,
            theme=self.theme
        )
        card_cursor.add_widget(self.row_launch)
        card_cursor.add_separator()

        # 4b.4 Test Launch Spinner Button
        self.btn_test_launch = QPushButton(" " + format_btn_text(_("Test Launch Animation (2.8s)")))
        self.btn_test_launch.setIcon(SvgIconHelper.fixed_icon("play", "#ffffff", 14))
        self.btn_test_launch.setCursor(Qt.PointingHandCursor)
        self.btn_test_launch.clicked.connect(self._on_test_cursor_launch_anim)
        self.row_test = SettingRow(
            _("App Launch Test"),
            _("Test the live spinning animation beside the mouse cursor"),
            self.btn_test_launch,
            theme=self.theme
        )
        card_cursor.add_widget(self.row_test)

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
            lbl_empty = QLabel(_("No connected mouse or touchpad devices found."))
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
            name_lbl = QLabel(dev.get("name") or _("Unknown Device"))
            name_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {tokens['text_main']}; background: transparent; border: none;")

            sub_text = dev.get("port") or _("Interface: {bus}", bus=dev.get('bus', 'USB').upper())
            if dev.get("battery") is not None:
                sub_text += f" • 🔋 {_('Battery: {pct}%', pct=dev.get('battery'))}"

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
            status_badge = StatusBadge(
                _("Active") if is_active else (_("Connected") if dev.get("connected") else _("Disabled")),
                "success" if is_active else "warning",
                theme=self.theme
            )
            r_layout.addWidget(status_badge)

            self.card_devices.add_widget(row)
            self._device_widgets.append(row)

    def retranslate_ui(self, lang_code: str = None):
        """Retranslates all labels, segmented buttons, cards and test areas in-place."""
        # 1. Header Banner
        if hasattr(self, "title_lbl"):
            self.title_lbl.setText(_("Mouse & Touchpad"))
        if hasattr(self, "sub_lbl"):
            self.sub_lbl.setText(_("Mouse sensitivity, touchpad control and connected pointing devices"))
        if hasattr(self, "count_badge"):
            dev_count = len(input_service.devices)
            self.count_badge.setText(f"{dev_count} {_('Connected')}")

        # 2. Devices Section
        if hasattr(self, "sec_devices"):
            self.sec_devices.setText(_("Connected Pointing Devices"))
        if hasattr(self, "btn_refresh"):
            self.btn_refresh.setText(format_btn_text(_("Detect") + " / " + _("Refresh")))
        self._populate_device_list()

        # 3. Mouse Settings Section
        if hasattr(self, "sec_mouse"):
            self.sec_mouse.setText(_("Mouse Sensitivity & Settings"))
        if hasattr(self, "s_title"):
            self.s_title.setText(_("Pointer Speed & Mouse Sensitivity"))
        if hasattr(self, "s_desc"):
            self.s_desc.setText(_("Movement speed and responsiveness of the mouse cursor on screen"))

        if hasattr(self, "seg_primary") and hasattr(self.seg_primary, "_buttons"):
            if "left" in self.seg_primary._buttons:
                self.seg_primary._buttons["left"].setText(format_btn_text(_("Left (Right-handed)")))
            if "right" in self.seg_primary._buttons:
                self.seg_primary._buttons["right"].setText(format_btn_text(_("Right (Left-handed)")))

        if hasattr(self, "row_primary"):
            self.row_primary.retranslate_ui(
                _("Primary Button"),
                _("Main button used for primary click and selection")
            )
        if hasattr(self, "row_mouse_nat"):
            self.row_mouse_nat.retranslate_ui(
                _("Natural Scrolling"),
                _("Scroll page content in the natural direction when moving the mouse wheel")
            )

        if hasattr(self, "seg_accel") and hasattr(self.seg_accel, "_buttons"):
            if "adaptive" in self.seg_accel._buttons:
                self.seg_accel._buttons["adaptive"].setText(format_btn_text(_("Adaptive (Recommended)")))
            if "flat" in self.seg_accel._buttons:
                self.seg_accel._buttons["flat"].setText(format_btn_text(_("Flat (Linear)")))

        if hasattr(self, "row_accel"):
            self.row_accel.retranslate_ui(
                _("Pointer Acceleration"),
                _("Dynamically increases cursor travel distance during fast hand movements")
            )
        if hasattr(self, "dc_title"):
            self.dc_title.setText(_("Double-Click Speed"))
        if hasattr(self, "dc_desc"):
            self.dc_desc.setText(_("Maximum delay allowed between two clicks to register as a double-click"))

        # 4. Touchpad Section
        if hasattr(self, "sec_touchpad"):
            self.sec_touchpad.setText(_("Touchpad"))
        if hasattr(self, "row_tp_master"):
            self.row_tp_master.retranslate_ui(
                _("Enable Touchpad"),
                _("Turn built-in touchpad and multi-finger gestures on or off")
            )
        if hasattr(self, "tps_title"):
            self.tps_title.setText(_("Touchpad Sensitivity"))
        if hasattr(self, "tps_desc"):
            self.tps_desc.setText(_("Sensitivity of finger glide tracking on touchpad surface"))
        if hasattr(self, "row_tap"):
            self.row_tap.retranslate_ui(
                _("Tap to Click"),
                _("Tap surface with single finger to click instead of physical press")
            )
        if hasattr(self, "row_tp_nat"):
            self.row_tp_nat.retranslate_ui(
                _("Natural Scrolling"),
                _("Content follows finger motion direction during two-finger scrolling")
            )
        if hasattr(self, "row_typing"):
            self.row_typing.retranslate_ui(
                _("Disable Touchpad While Typing"),
                _("Prevent unintentional palm touches from moving the cursor while typing")
            )
        if hasattr(self, "row_ext"):
            self.row_ext.retranslate_ui(
                _("Disable Touchpad when External Mouse is Connected"),
                _("Automatically turn off touchpad when USB or Bluetooth mouse is connected")
            )

        if hasattr(self, "seg_scroll") and hasattr(self.seg_scroll, "_buttons"):
            if "two_finger" in self.seg_scroll._buttons:
                self.seg_scroll._buttons["two_finger"].setText(format_btn_text(_("Two Fingers")))
            if "edge" in self.seg_scroll._buttons:
                self.seg_scroll._buttons["edge"].setText(format_btn_text(_("Edge Scrolling")))

        if hasattr(self, "row_scroll"):
            self.row_scroll.retranslate_ui(
                _("Scrolling Method"),
                _("Gesture used to scroll pages and windows")
            )

        # 5. Cursor Design Section
        if hasattr(self, "sec_cursor"):
            self.sec_cursor.setText(_("System Cursor & App Launch Animation"))
        if hasattr(self, "combo_cur_theme"):
            cur_idx = self.combo_cur_theme.currentIndex()
            self.combo_cur_theme.setItemText(0, _("Vitre Dark Aero (Default)"))
            self.combo_cur_theme.setItemText(1, _("Vitre Light Aero"))
            self.combo_cur_theme.setItemText(2, _("Vitre White Glass"))
            self.combo_cur_theme.setItemText(3, _("Vitre Black Glass"))
            if cur_idx >= 0:
                self.combo_cur_theme.setCurrentIndex(cur_idx)

        if hasattr(self, "row_cur_theme"):
            self.row_cur_theme.retranslate_ui(
                _("Cursor Theme"),
                _("Vector pointer style for desktop and application windows")
            )
        if hasattr(self, "cur_size_title"):
            self.cur_size_title.setText(_("Cursor Size"))
        if hasattr(self, "cur_size_desc"):
            self.cur_size_desc.setText(_("Pixel size of mouse cursor displayed on screen (20px - 48px)"))
        if hasattr(self, "row_launch"):
            self.row_launch.retranslate_ui(
                _("App Launch Spinning Cursor"),
                _("Display elegant 60 FPS spinning cursor ring while launching apps")
            )
        if hasattr(self, "btn_test_launch"):
            self.btn_test_launch.setText(" " + format_btn_text(_("Test Launch Animation (2.8s)")))
        if hasattr(self, "row_test"):
            self.row_test.retranslate_ui(
                _("App Launch Test"),
                _("Test the live spinning animation beside the mouse cursor")
            )

        # 6. Interactive Test Area
        if hasattr(self, "sec_test"):
            self.sec_test.setText(_("Interactive Test Area"))
        if hasattr(self, "test_widget"):
            self.test_widget.retranslate_ui()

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
            cursor_service.refresh_all_cursors()
            self.setCursor(cursor_service.cursor("arrow"))
            parent_win = self.window()
            if parent_win:
                parent_win.setCursor(cursor_service.cursor("arrow"))

    def _on_cursor_size_changed(self, val: int):
        self.lbl_cur_size.setText(f"{val} px")
        cursor_service.set_size(val)
        cursor_service.refresh_all_cursors()
        self.setCursor(cursor_service.cursor("arrow"))
        parent_win = self.window()
        if parent_win:
            parent_win.setCursor(cursor_service.cursor("arrow"))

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
            self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {tokens['banner_subtext']}; background: transparent; border: none;")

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

        for sl in (getattr(self, "slider_mouse_speed", None),
                   getattr(self, "slider_dc_speed", None),
                   getattr(self, "slider_tp_speed", None),
                   getattr(self, "slider_cur_size", None)):
            if sl and hasattr(sl, "update_theme"):
                sl.update_theme(self.theme)

        if hasattr(self, "test_widget"):
            self.test_widget.update_theme(self.theme)

        # Update cards
        for card in self.findChildren(SettingCard):
            card.update_theme(self.theme)
        for seg in (getattr(self, "seg_primary", None),
                    getattr(self, "seg_accel", None),
                    getattr(self, "seg_scroll", None)):
            if seg and hasattr(seg, "update_theme"):
                seg.update_theme(self.theme)
        for sw in (getattr(self, "sw_mouse_natural", None),
                   getattr(self, "sw_tp_master", None),
                   getattr(self, "sw_tap", None),
                   getattr(self, "sw_tp_natural", None),
                   getattr(self, "sw_typing", None),
                   getattr(self, "sw_ext_mouse", None),
                   getattr(self, "sw_launch_anim", None)):
            if sw and hasattr(sw, "update_theme"):
                sw.update_theme(self.theme)
