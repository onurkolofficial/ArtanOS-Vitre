# -*- coding: utf-8 -*-
"""
Tabbed Edit Sidebar for Vitre Photos
Provides interactive controls for Crop & Rotate, Color Adjustments,
Filters, Markup Drawing, and Image Resizing.
"""

from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QSlider, QTabWidget, QSpinBox, QCheckBox, QScrollArea,
    QGridLayout, QButtonGroup
)
from PySide6.QtGui import QColor

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from ..backend.image_engine import ImageEngine


class EditSidebar(QFrame):
    crop_requested = Signal()
    crop_aspect_changed = Signal(object) # Optional[float]
    straighten_changed = Signal(float)
    rotate_left_requested = Signal()
    rotate_right_requested = Signal()
    flip_h_requested = Signal()
    flip_v_requested = Signal()
    apply_crop_requested = Signal()
    cancel_crop_requested = Signal()

    adjustment_changed = Signal(str, int) # key, val
    reset_adjustments_requested = Signal()

    filter_selected = Signal(str)

    markup_tool_changed = Signal(str, str, int) # tool, color, width

    resize_requested = Signal(int, int, bool) # w, h, keep_aspect

    def __init__(self, engine: ImageEngine, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.setFixedWidth(310)
        self.setObjectName("editSidebar")
        self.setStyleSheet("""
            QFrame#editSidebar {
                background: rgba(15, 23, 42, 0.92);
                border-left: 1px solid rgba(255, 255, 255, 0.08);
            }
            QLabel {
                color: #e2e8f0;
                font-size: 12px;
            }
            QTabWidget::pane {
                border: none;
                background: transparent;
            }
            QTabBar::tab {
                background: transparent;
                color: #94a3b8;
                font-weight: 600;
                font-size: 11px;
                padding: 8px 10px;
                border-bottom: 2px solid transparent;
            }
            QTabBar::tab:selected {
                color: #ffffff;
                border-bottom: 2px solid #ffffff;
            }
            QTabBar::tab:hover:!selected {
                color: #f1f5f9;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #334155;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: rgba(255, 255, 255, 0.40);
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.6);
                width: 14px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 7px;
            }
            QPushButton {
                background: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 6px;
                color: #f1f5f9;
                font-size: 12px;
                font-weight: 600;
                padding: 6px 10px;
            }
            QPushButton:hover {
                background: rgba(255, 255, 255, 0.12);
                border-color: rgba(255, 255, 255, 0.22);
            }
            QPushButton:checked {
                background: rgba(255, 255, 255, 0.18);
                border-color: rgba(255, 255, 255, 0.32);
                color: #ffffff;
            }
            QSpinBox {
                background: #1e293b;
                border: 1px solid #334155;
                border-radius: 4px;
                color: #f8fafc;
                padding: 4px;
            }
        """)

        self._active_markup_tool = "pen"
        self._active_color = "#ef4444"
        self._active_width = 4

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Header
        header = QHBoxLayout()
        title = QLabel(_("Editor"), self)
        title.setStyleSheet("font-size: 15px; font-weight: 700; color: #f8fafc;")
        header.addWidget(title)
        header.addStretch(1)
        layout.addLayout(header)

        # Tab Widget
        self.tabs = QTabWidget(self)
        layout.addWidget(self.tabs, 1)

        self._build_crop_rotate_tab()
        self._build_adjust_tab()
        self._build_filters_tab()
        self._build_markup_tab()
        self._build_resize_tab()

    # -------------------------------------------------------------
    # 1. Crop & Rotate Tab
    # -------------------------------------------------------------
    def _build_crop_rotate_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 12, 4, 4)
        lay.setSpacing(12)

        # Aspect Ratio Selector
        lay.addWidget(QLabel(_("Crop Aspect Ratio:"), page))
        aspect_grid = QGridLayout()
        aspect_grid.setSpacing(6)

        self.aspect_group = QButtonGroup(page)
        ratios = [
            (_("Freeform"), None),
            ("1:1", 1.0),
            ("16:9", 16 / 9),
            ("4:3", 4 / 3),
            ("3:2", 3 / 2),
            (_("Original"), "orig"),
        ]

        for i, (name, val) in enumerate(ratios):
            btn = QPushButton(name, page)
            btn.setCheckable(True)
            if i == 0:
                btn.setChecked(True)
            self.aspect_group.addButton(btn, i)
            btn.clicked.connect(lambda chk=False, v=val: self._on_aspect_selected(v))
            aspect_grid.addWidget(btn, i // 2, i % 2)

        lay.addLayout(aspect_grid)

        # Crop Actions
        crop_btn_lay = QHBoxLayout()
        self.btn_apply_crop = QPushButton(_("Apply Crop"), page)
        self.btn_apply_crop.setStyleSheet("background: rgba(255, 255, 255, 0.10); border: 1px solid rgba(255, 255, 255, 0.16); color: #ffffff; font-weight: 600; border-radius: 6px;")
        self.btn_apply_crop.clicked.connect(self.apply_crop_requested.emit)
        self.btn_cancel_crop = QPushButton(_("Cancel"), page)
        self.btn_cancel_crop.clicked.connect(self.cancel_crop_requested.emit)
        crop_btn_lay.addWidget(self.btn_cancel_crop)
        crop_btn_lay.addWidget(self.btn_apply_crop)
        lay.addLayout(crop_btn_lay)

        lay.addWidget(self._create_h_divider())

        # Rotate & Flip
        lay.addWidget(QLabel(_("Transform:"), page))
        rot_lay = QHBoxLayout()
        btn_rl = QPushButton(_("Rotate Left"), page)
        btn_rl.setIcon(SvgIconHelper.icon("refresh", "#e2e8f0", 14))
        btn_rl.clicked.connect(self.rotate_left_requested.emit)
        btn_rr = QPushButton(_("Rotate Right"), page)
        btn_rr.setIcon(SvgIconHelper.icon("refresh", "#e2e8f0", 14))
        btn_rr.clicked.connect(self.rotate_right_requested.emit)
        rot_lay.addWidget(btn_rl)
        rot_lay.addWidget(btn_rr)
        lay.addLayout(rot_lay)

        flip_lay = QHBoxLayout()
        btn_fh = QPushButton(_("Flip Horizontal"), page)
        btn_fh.clicked.connect(self.flip_h_requested.emit)
        btn_fv = QPushButton(_("Flip Vertical"), page)
        btn_fv.clicked.connect(self.flip_v_requested.emit)
        flip_lay.addWidget(btn_fh)
        flip_lay.addWidget(btn_fv)
        lay.addLayout(flip_lay)

        # Straighten slider (-45 to 45 deg)
        lay.addWidget(QLabel(_("Straighten / Angle:"), page))
        straight_lay = QHBoxLayout()
        self.slider_straighten = QSlider(Qt.Horizontal, page)
        self.slider_straighten.setRange(-45, 45)
        self.slider_straighten.setValue(0)
        self.lbl_straighten = QLabel("0°", page)
        self.lbl_straighten.setFixedWidth(30)
        self.slider_straighten.valueChanged.connect(self._on_straighten_changed)
        straight_lay.addWidget(self.slider_straighten, 1)
        straight_lay.addWidget(self.lbl_straighten)
        lay.addLayout(straight_lay)

        lay.addStretch(1)
        self.tabs.addTab(page, _("Crop"))

    def _on_aspect_selected(self, val):
        if val == "orig":
            ratio = self.engine.width / max(1, self.engine.height) if self.engine.has_image else None
            self.crop_aspect_changed.emit(ratio)
        else:
            self.crop_aspect_changed.emit(val)

    def _on_straighten_changed(self, deg: int):
        self.lbl_straighten.setText(f"{deg}°")
        self.straighten_changed.emit(float(deg))

    # -------------------------------------------------------------
    # 2. Adjustments Tab
    # -------------------------------------------------------------
    def _build_adjust_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 12, 4, 4)
        lay.setSpacing(10)

        self.adjust_sliders = {}

        adj_items = [
            ("brightness", _("Brightness")),
            ("contrast", _("Contrast")),
            ("saturation", _("Saturation")),
            ("exposure", _("Exposure")),
            ("warmth", _("Warmth (Color Temp)")),
            ("tint", _("Tint")),
        ]

        for key, label in adj_items:
            h_row = QHBoxLayout()
            lbl_title = QLabel(label, page)
            lbl_val = QLabel("0", page)
            lbl_val.setStyleSheet("color: #f8fafc; font-weight: 600;")
            lbl_val.setAlignment(Qt.AlignRight)
            h_row.addWidget(lbl_title)
            h_row.addStretch(1)
            h_row.addWidget(lbl_val)
            lay.addLayout(h_row)

            slider = QSlider(Qt.Horizontal, page)
            slider.setRange(-100, 100)
            slider.setValue(0)
            slider.valueChanged.connect(lambda v, k=key, lv=lbl_val: self._on_adj_slider_changed(k, v, lv))
            slider.sliderReleased.connect(lambda k=key, s=slider: self._on_adj_slider_released(k, s.value()))
            lay.addWidget(slider)

            self.adjust_sliders[key] = (slider, lbl_val)

        # Reset button
        btn_reset = QPushButton(_("Reset All Adjustments"), page)
        btn_reset.clicked.connect(self._reset_adjustments_ui)
        lay.addSpacing(10)
        lay.addWidget(btn_reset)

        lay.addStretch(1)
        scroll.setWidget(page)
        self.tabs.addTab(scroll, _("Adjust"))

    def _on_adj_slider_changed(self, key: str, val: int, lbl_widget: QLabel):
        lbl_widget.setText(f"{val:+d}" if val != 0 else "0")
        self.engine.set_adjustment(key, val, commit_history=False)

    def _on_adj_slider_released(self, key: str, val: int):
        self.engine.set_adjustment(key, val, commit_history=True)

    def _reset_adjustments_ui(self):
        for key, (slider, lbl) in self.adjust_sliders.items():
            slider.blockSignals(True)
            slider.setValue(0)
            slider.blockSignals(False)
            lbl.setText("0")
            self.engine.set_adjustment(key, 0, commit_history=False)
        self.engine._save_snapshot()

    # -------------------------------------------------------------
    # 3. Filters Tab
    # -------------------------------------------------------------
    def _build_filters_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 12, 4, 4)
        lay.setSpacing(8)

        filters = [
            ("none", _("Original (None)")),
            ("grayscale", _("Black & White")),
            ("sepia", _("Sepia")),
            ("vivid", _("Vivid Boost")),
            ("warm", _("Warm Sunset")),
            ("cool", _("Cool Cyber")),
            ("vintage", _("Vintage Film")),
            ("high_contrast", _("High Contrast")),
            ("invert", _("Invert / Negative")),
        ]

        self.filter_buttons = {}
        for f_id, f_label in filters:
            btn = QPushButton(f_label, page)
            btn.setCheckable(True)
            if f_id == "none":
                btn.setChecked(True)
            btn.clicked.connect(lambda chk=False, fid=f_id: self._on_filter_clicked(fid))
            lay.addWidget(btn)
            self.filter_buttons[f_id] = btn

        lay.addStretch(1)
        scroll.setWidget(page)
        self.tabs.addTab(scroll, _("Filters"))

    def _on_filter_clicked(self, filter_id: str):
        for fid, btn in self.filter_buttons.items():
            btn.setChecked(fid == filter_id)
        self.engine.set_filter(filter_id, commit_history=True)
        self.filter_selected.emit(filter_id)

    # -------------------------------------------------------------
    # 4. Markup Tab
    # -------------------------------------------------------------
    def _build_markup_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 12, 4, 4)
        lay.setSpacing(10)

        lay.addWidget(QLabel(_("Drawing Tool:"), page))
        tool_grid = QGridLayout()
        self.tool_group = QButtonGroup(page)

        tools = [
            ("pen", _("Pen / Brush")),
            ("highlighter", _("Highlighter")),
            ("arrow", _("Arrow")),
            ("rect", _("Rectangle")),
            ("circle", _("Circle")),
        ]

        for i, (tid, tname) in enumerate(tools):
            btn = QPushButton(tname, page)
            btn.setCheckable(True)
            if i == 0:
                btn.setChecked(True)
            self.tool_group.addButton(btn, i)
            btn.clicked.connect(lambda chk=False, t=tid: self._on_tool_selected(t))
            tool_grid.addWidget(btn, i // 2, i % 2)

        lay.addLayout(tool_grid)

        # Color Palette
        lay.addWidget(QLabel(_("Color:"), page))
        color_lay = QHBoxLayout()
        colors = ["#ef4444", "#3b82f6", "#10b981", "#facc15", "#f97316", "#ffffff", "#000000", "#a855f7"]
        self.color_group = QButtonGroup(page)
        for i, c in enumerate(colors):
            c_btn = QPushButton(page)
            c_btn.setFixedSize(24, 24)
            c_btn.setCheckable(True)
            if i == 0:
                c_btn.setChecked(True)
            c_btn.setStyleSheet(f"QPushButton {{ background: {c}; border: 2px solid rgba(255,255,255,0.2); border-radius: 12px; }} QPushButton:checked {{ border: 2px solid #38bdf8; }}")
            self.color_group.addButton(c_btn, i)
            c_btn.clicked.connect(lambda chk=False, col=c: self._on_color_selected(col))
            color_lay.addWidget(c_btn)
        lay.addLayout(color_lay)

        # Stroke Width
        lay.addWidget(QLabel(_("Line Width:"), page))
        width_lay = QHBoxLayout()
        self.slider_width = QSlider(Qt.Horizontal, page)
        self.slider_width.setRange(1, 30)
        self.slider_width.setValue(4)
        self.lbl_width = QLabel("4 px", page)
        self.slider_width.valueChanged.connect(self._on_width_changed)
        width_lay.addWidget(self.slider_width, 1)
        width_lay.addWidget(self.lbl_width)
        lay.addLayout(width_lay)

        lay.addStretch(1)
        self.tabs.addTab(page, _("Markup"))

    def _on_tool_selected(self, tool_id: str):
        self._active_markup_tool = tool_id
        self.markup_tool_changed.emit(self._active_markup_tool, self._active_color, self._active_width)

    def _on_color_selected(self, color_hex: str):
        self._active_color = color_hex
        self.markup_tool_changed.emit(self._active_markup_tool, self._active_color, self._active_width)

    def _on_width_changed(self, width: int):
        self._active_width = width
        self.lbl_width.setText(f"{width} px")
        self.markup_tool_changed.emit(self._active_markup_tool, self._active_color, self._active_width)

    # -------------------------------------------------------------
    # 5. Resize Tab
    # -------------------------------------------------------------
    def _build_resize_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(4, 12, 4, 4)
        lay.setSpacing(12)

        lay.addWidget(QLabel(_("New Dimensions (Pixels):"), page))

        dim_lay = QHBoxLayout()
        self.spin_w = QSpinBox(page)
        self.spin_w.setRange(1, 16000)
        self.spin_w.setValue(800)
        self.spin_h = QSpinBox(page)
        self.spin_h.setRange(1, 16000)
        self.spin_h.setValue(600)

        dim_lay.addWidget(QLabel(_("W:"), page))
        dim_lay.addWidget(self.spin_w, 1)
        dim_lay.addWidget(QLabel(_("H:"), page))
        dim_lay.addWidget(self.spin_h, 1)
        lay.addLayout(dim_lay)

        self.chk_aspect = QCheckBox(_("Keep Aspect Ratio"), page)
        self.chk_aspect.setChecked(True)
        lay.addWidget(self.chk_aspect)

        self.spin_w.valueChanged.connect(self._on_width_spin_changed)
        self.spin_h.valueChanged.connect(self._on_height_spin_changed)

        # Scale Presets
        lay.addWidget(QLabel(_("Quick Scale:"), page))
        scale_grid = QGridLayout()
        scales = [("50%", 0.5), ("75%", 0.75), ("150%", 1.5), ("200%", 2.0)]
        for i, (lbl, factor) in enumerate(scales):
            btn = QPushButton(lbl, page)
            btn.clicked.connect(lambda chk=False, fac=factor: self._on_quick_scale(fac))
            scale_grid.addWidget(btn, i // 2, i % 2)
        lay.addLayout(scale_grid)

        # Apply Resize
        btn_apply_resize = QPushButton(_("Apply Resize"), page)
        btn_apply_resize.setStyleSheet("background: rgba(255, 255, 255, 0.10); border: 1px solid rgba(255, 255, 255, 0.16); color: #ffffff; font-weight: 600; border-radius: 6px; margin-top: 10px;")
        btn_apply_resize.clicked.connect(self._on_apply_resize)
        lay.addWidget(btn_apply_resize)

        lay.addStretch(1)
        self.tabs.addTab(page, _("Resize"))

    def _on_width_spin_changed(self, new_w: int):
        if self.chk_aspect.isChecked() and self.engine.width > 0:
            ratio = self.engine.height / self.engine.width
            self.spin_h.blockSignals(True)
            self.spin_h.setValue(int(new_w * ratio))
            self.spin_h.blockSignals(False)

    def _on_height_spin_changed(self, new_h: int):
        if self.chk_aspect.isChecked() and self.engine.height > 0:
            ratio = self.engine.width / self.engine.height
            self.spin_w.blockSignals(True)
            self.spin_w.setValue(int(new_h * ratio))
            self.spin_w.blockSignals(False)

    def _on_quick_scale(self, factor: float):
        w = self.spin_w.value()
        if w > 0:
            self.spin_w.setValue(int(w * factor))

    def _on_apply_resize(self):
        w = self.spin_w.value()
        h = self.spin_h.value()
        self.resize_requested.emit(w, h, self.chk_aspect.isChecked())

    def update_image_dimensions(self, w: int, h: int):
        self.spin_w.blockSignals(True)
        self.spin_h.blockSignals(True)
        self.spin_w.setValue(w)
        self.spin_h.setValue(h)
        self.spin_w.blockSignals(False)
        self.spin_h.blockSignals(False)

    def _create_h_divider(self) -> QFrame:
        div = QFrame(self)
        div.setFrameShape(QFrame.HLine)
        div.setFrameShadow(QFrame.Plain)
        div.setStyleSheet("color: rgba(255, 255, 255, 0.1); margin: 6px 0;")
        return div
