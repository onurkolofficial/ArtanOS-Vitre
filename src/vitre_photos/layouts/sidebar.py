# -*- coding: utf-8 -*-
"""
Vitre Photos - Sidebars (Edit + Info)
VitreCard tabanlı yan paneller. Düzenleme araçları ve görüntü bilgisi inceleyici.
"""

from pathlib import Path
from typing import Dict, Any, Optional, List
from PySide6.QtCore import Qt, Signal, QTimer, QPropertyAnimation, QEasingCurve, QRect
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QSlider, QTabWidget, QSpinBox, QCheckBox, QScrollArea,
    QGridLayout, QButtonGroup, QApplication
)
from PySide6.QtGui import QColor

from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui import VitreCard, VitreButton, VitreLayout, VitreText
from src.vitre_photos.core.image_engine import ImageEngine
from src.vitre_photos.core.exif_reader import read_exif, format_exif_summary
from src.vitre_photos.core.constants import (
    PHOTO_SIDEBAR_BG_DARK,
    PHOTO_SIDEBAR_BG_LIGHT,
    PHOTO_ACCENT,
    PHOTO_RADIUS_MD,
    PHOTO_RADIUS_SM,
    PHOTO_SPACING_SM,
    PHOTO_SPACING_MD,
    PHOTO_SPACING_LG,
    PHOTO_SIZE_BODY,
    PHOTO_SIZE_CAPTION,
    PHOTO_SIZE_SMALL,
    PHOTO_WEIGHT_MEDIUM,
    PHOTO_WEIGHT_SEMIBOLD,
)


# ---------------------------------------------------------------------------
# Edit Sidebar
# ---------------------------------------------------------------------------
class EditSidebar(VitreCard):
    """
    Sekmeli düzenleme yan paneli. SOLDAN açılan kepen (drawer) stili.
    Kırpma, dönüşüm, renk ayarları, filtreler, çizim araçları ve boyutlandırma içerir.
    """

    crop_requested = Signal()
    crop_aspect_changed = Signal(object)
    straighten_changed = Signal(float)
    rotate_left_requested = Signal()
    rotate_right_requested = Signal()
    flip_h_requested = Signal()
    flip_v_requested = Signal()
    apply_crop_requested = Signal()

    adjustment_changed = Signal(str, int)
    reset_adjustments_requested = Signal()

    filter_selected = Signal(str)

    markup_tool_changed = Signal(str, str, int, str)  # tool, color, width, fill_color

    resize_requested = Signal(int, int, bool)

    # Panel açıldığında / kapanıldığında bildirim (dışarıdan dinlenebilir)
    visibility_changed = Signal(bool)

    def __init__(self, engine: ImageEngine, parent=None):
        super().__init__(
            parent=parent,
            hoverable=False,
            variant="default",
            radius=PHOTO_RADIUS_MD,
            id="photosEditSidebar",
        )
        self.setFixedWidth(340)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.engine = engine

        self._active_markup_tool = "pen"
        self._active_color = "#ef4444"
        self._active_width = 4
        self.fill_color = "#ffffff"

        self._anim = QPropertyAnimation(self, b"geometry", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

        self._init_ui()

    def _init_ui(self):
        self.lay = VitreLayout.vertical(
            self, spacing=PHOTO_SPACING_MD, margins=(PHOTO_SPACING_LG, PHOTO_SPACING_LG, PHOTO_SPACING_LG, PHOTO_SPACING_LG)
        )

        # Header
        header = VitreLayout.horizontal(spacing=PHOTO_SPACING_SM)
        title = VitreText(_("Editor"), size="subtitle", weight=PHOTO_WEIGHT_SEMIBOLD)
        header.addWidget(title)
        header.addStretch(1)
        self.btn_close = VitreButton(
            parent=self, variant="ghost", size="sm", text="✕", id="editBtnClose"
        )
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.clicked.connect(self.hide_panel)
        header.addWidget(self.btn_close)
        self.lay.addLayout(header)

        # Tab Widget
        self.tabs = QTabWidget(self)
        self.tabs.setObjectName("editSidebarTabs")
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: none; background: transparent; }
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
            QTabBar::tab:hover:!selected { color: #f1f5f9; }
        """)
        self.lay.addWidget(self.tabs, 1)

        self._build_crop_rotate_tab()
        self._build_adjust_tab()
        self._build_filters_tab()
        self._build_markup_tab()
        self._build_resize_tab()

    # -- Crop & Rotate ---------------------------------------------------
    def _build_crop_rotate_tab(self):
        page = QWidget()
        lay = VitreLayout.vertical(page, spacing=PHOTO_SPACING_MD, margins=(4, 12, 4, 4))

        lay.addWidget(VitreText(_("Crop Aspect Ratio:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))

        aspect_grid = QGridLayout()
        aspect_grid.setSpacing(PHOTO_SPACING_SM)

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
            btn = VitreButton(parent=page, variant="ghost", size="sm", text=name, id=f"editAspectBtn{i}")
            btn.setCheckable(True)
            if i == 0:
                btn.setChecked(True)
            self.aspect_group.addButton(btn, i)
            btn.clicked.connect(lambda chk=False, v=val: self._on_aspect_selected(v))
            aspect_grid.addWidget(btn, i // 2, i % 2)

        lay.addLayout(aspect_grid)

        # Crop Actions
        crop_btn_lay = QHBoxLayout()
        self.btn_apply_crop = VitreButton(
            parent=page, variant="secondary", size="md", text=_("Apply Crop"), id="editBtnApplyCrop"
        )
        self.btn_apply_crop.clicked.connect(self.apply_crop_requested.emit)
        crop_btn_lay.addWidget(self.btn_apply_crop)
        lay.addLayout(crop_btn_lay)

        lay.addWidget(self._create_h_divider())

        # Rotate & Flip
        lay.addWidget(VitreText(_("Transform:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))
        rot_lay = QHBoxLayout()
        btn_rl = VitreButton(parent=page, variant="ghost", size="sm", text=_("Rotate Left"), id="editBtnRotateLeft")
        btn_rl.setIcon(SvgIconHelper.icon("refresh", "#e2e8f0", 14))
        btn_rl.clicked.connect(self.rotate_left_requested.emit)
        btn_rr = VitreButton(parent=page, variant="ghost", size="sm", text=_("Rotate Right"), id="editBtnRotateRight")
        btn_rr.setIcon(SvgIconHelper.icon("refresh", "#e2e8f0", 14))
        btn_rr.clicked.connect(self.rotate_right_requested.emit)
        rot_lay.addWidget(btn_rl)
        rot_lay.addWidget(btn_rr)
        lay.addLayout(rot_lay)

        flip_lay = QHBoxLayout()
        btn_fh = VitreButton(parent=page, variant="ghost", size="sm", text=_("Flip Horizontal"), id="editBtnFlipH")
        btn_fh.clicked.connect(self.flip_h_requested.emit)
        btn_fv = VitreButton(parent=page, variant="ghost", size="sm", text=_("Flip Vertical"), id="editBtnFlipV")
        btn_fv.clicked.connect(self.flip_v_requested.emit)
        flip_lay.addWidget(btn_fh)
        flip_lay.addWidget(btn_fv)
        lay.addLayout(flip_lay)

        # Straighten slider
        lay.addWidget(VitreText(_("Straighten / Angle:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))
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

    # -- Adjustments -----------------------------------------------------
    def _build_adjust_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = VitreLayout.vertical(page, spacing=PHOTO_SPACING_MD, margins=(4, 12, 4, 4))

        self.adjust_sliders: Dict[str, tuple] = {}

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
            lbl_title = VitreText(label, size="body", weight=PHOTO_WEIGHT_MEDIUM)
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

        btn_reset = VitreButton(
            parent=page, variant="ghost", size="sm", text=_("Reset All Adjustments"), id="editBtnResetAdjust"
        )
        btn_reset.clicked.connect(self._reset_adjustments_ui)
        lay.addSpacing(PHOTO_SPACING_SM)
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
        self.reset_adjustments_requested.emit()

    # -- Filters ---------------------------------------------------------
    def _build_filters_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = VitreLayout.vertical(page, spacing=PHOTO_SPACING_SM, margins=(4, 12, 4, 4))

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

        self.filter_buttons: Dict[str, VitreButton] = {}
        for f_id, f_label in filters:
            btn = VitreButton(
                parent=page, variant="ghost", size="sm", text=f_label, id=f"editFilterBtn{f_id}"
            )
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

    # -- Markup ----------------------------------------------------------
    def _build_markup_tab(self):
        page = QWidget()
        lay = VitreLayout.vertical(page, spacing=PHOTO_SPACING_MD, margins=(4, 12, 4, 4))

        lay.addWidget(VitreText(_("Drawing Tool:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))
        tool_grid = QGridLayout()
        self.tool_group = QButtonGroup(page)

        tools = [
            ("pen", _("Pen / Brush")),
            ("highlighter", _("Highlighter")),
            ("arrow", _("Arrow")),
            ("rect", _("Rectangle")),
            ("circle", _("Circle")),
            ("eraser", _("Eraser")),
        ]

        for i, (tid, tname) in enumerate(tools):
            btn = VitreButton(parent=page, variant="ghost", size="sm", text=tname, id=f"editMarkupBtn{tid}")
            btn.setCheckable(True)
            if i == 0:
                btn.setChecked(True)
            self.tool_group.addButton(btn, i)
            btn.clicked.connect(lambda chk=False, t=tid: self._on_tool_selected(t))
            tool_grid.addWidget(btn, i // 2, i % 2)

        lay.addLayout(tool_grid)

        # Color Palette
        lay.addWidget(VitreText(_("Color:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))
        color_lay = QHBoxLayout()
        colors = ["#ef4444", "#3b82f6", "#10b981", "#facc15", "#f97316", "#ffffff", "#000000", "#a855f7"]
        self.color_group = QButtonGroup(page)
        for i, c in enumerate(colors):
            c_btn = QPushButton(page)
            c_btn.setFixedSize(24, 24)
            c_btn.setCheckable(True)
            if i == 0:
                c_btn.setChecked(True)
            c_btn.setStyleSheet(
                f"QPushButton {{ background: {c}; border: 2px solid rgba(255,255,255,0.2); border-radius: 12px; }} "
                f"QPushButton:checked {{ border: 2px solid {PHOTO_ACCENT}; }}"
            )
            self.color_group.addButton(c_btn, i)
            c_btn.clicked.connect(lambda chk=False, col=c: self._on_color_selected(col))
            color_lay.addWidget(c_btn)
        lay.addLayout(color_lay)

        # Fill Color (for rect / circle)
        self.fill_color = "#ffffff"
        lay.addWidget(VitreText(_("Fill Color:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))
        fill_lay = QHBoxLayout()
        fill_colors = ["#ffffff", "#000000", "#ef4444", "#3b82f6", "#10b981", "#facc15", "transparent"]
        self.fill_group = QButtonGroup(page)
        for i, c in enumerate(fill_colors):
            c_btn = QPushButton(page)
            c_btn.setFixedSize(24, 24)
            c_btn.setCheckable(True)
            if i == 0:
                c_btn.setChecked(True)
            c_btn.setStyleSheet(
                f"QPushButton {{ background: {c}; border: 2px solid rgba(255,255,255,0.2); border-radius: 12px; }} "
                f"QPushButton:checked {{ border: 2px solid {PHOTO_ACCENT}; }}"
            )
            self.fill_group.addButton(c_btn, i)
            c_btn.clicked.connect(lambda chk=False, col=c: self._on_fill_selected(col))
            fill_lay.addWidget(c_btn)
        lay.addLayout(fill_lay)

        # Stroke Width
        lay.addWidget(VitreText(_("Line Width:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))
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
        self.markup_tool_changed.emit(self._active_markup_tool, self._active_color, self._active_width, self.fill_color)

    def _on_color_selected(self, color_hex: str):
        self._active_color = color_hex
        self.markup_tool_changed.emit(self._active_markup_tool, self._active_color, self._active_width, self.fill_color)

    def _on_width_changed(self, width: int):
        self._active_width = width
        self.lbl_width.setText(f"{width} px")
        self.markup_tool_changed.emit(self._active_markup_tool, self._active_color, self._active_width, self.fill_color)

    def _on_fill_selected(self, fill_hex: str):
        self.fill_color = fill_hex
        self.markup_tool_changed.emit(self._active_markup_tool, self._active_color, self._active_width, self.fill_color)

    # -- Resize ----------------------------------------------------------
    def _build_resize_tab(self):
        page = QWidget()
        lay = VitreLayout.vertical(page, spacing=PHOTO_SPACING_MD, margins=(4, 12, 4, 4))

        lay.addWidget(VitreText(_("New Dimensions (Pixels):"), size="body", weight=PHOTO_WEIGHT_MEDIUM))

        dim_lay = QHBoxLayout()
        self.spin_w = QSpinBox(page)
        self.spin_w.setRange(1, 16000)
        self.spin_w.setValue(800)
        self.spin_h = QSpinBox(page)
        self.spin_h.setRange(1, 16000)
        self.spin_h.setValue(600)

        dim_lay.addWidget(VitreText(_("W:"), size="body"))
        dim_lay.addWidget(self.spin_w, 1)
        dim_lay.addWidget(VitreText(_("H:"), size="body"))
        dim_lay.addWidget(self.spin_h, 1)
        lay.addLayout(dim_lay)

        self.chk_aspect = QCheckBox(_("Keep Aspect Ratio"), page)
        self.chk_aspect.setChecked(True)
        lay.addWidget(self.chk_aspect)

        self.spin_w.valueChanged.connect(self._on_width_spin_changed)
        self.spin_h.valueChanged.connect(self._on_height_spin_changed)

        lay.addWidget(VitreText(_("Quick Scale:"), size="body", weight=PHOTO_WEIGHT_MEDIUM))
        scale_grid = QGridLayout()
        scales = [("50%", 0.5), ("75%", 0.75), ("150%", 1.5), ("200%", 2.0)]
        for i, (lbl, factor) in enumerate(scales):
            btn = VitreButton(parent=page, variant="ghost", size="sm", text=lbl, id=f"editScaleBtn{i}")
            btn.clicked.connect(lambda chk=False, fac=factor: self._on_quick_scale(fac))
            scale_grid.addWidget(btn, i // 2, i % 2)
        lay.addLayout(scale_grid)

        btn_apply_resize = VitreButton(
            parent=page, variant="secondary", size="md", text=_("Apply Resize"), id="editBtnApplyResize"
        )
        btn_apply_resize.clicked.connect(self._on_apply_resize)
        lay.addSpacing(PHOTO_SPACING_SM)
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

    # -- Drawer (kepen) davranışı ---------------------------------------
    def show_panel(self):
        """SOLDAN kayarak paneli açar."""
        if self.isVisible():
            return
        parent = self.parentWidget()
        if not parent:
            self.setVisible(True)
            self.visibility_changed.emit(True)
            return
        p_w = parent.width()
        p_h = parent.height()
        w = self.width()
        # Sol kenardan başla, dışarıda (eksik x)
        start = QRect(-w, 0, w, p_h)
        end = QRect(0, 0, w, p_h)
        self.setGeometry(start)
        self.setVisible(True)
        self._anim.stop()
        self._anim.finished.disconnect()
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.finished.connect(lambda: self.visibility_changed.emit(True))
        self._anim.start()
        # Canvas alanını anında daralt (animasyon bitmeden marjları uygula)
        self.visibility_changed.emit(True)

    def hide_panel(self):
        """SOLDAN kayarak paneli kapatır."""
        if not self.isVisible():
            return
        parent = self.parentWidget()
        if not parent:
            self.setVisible(False)
            self.visibility_changed.emit(False)
            return
        p_w = parent.width()
        p_h = parent.height()
        w = self.width()
        start = QRect(self.geometry())
        end = QRect(-w, 0, w, p_h)
        self._anim.stop()
        self._anim.finished.disconnect()
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.finished.connect(lambda: self._on_anim_finished(False))
        self._anim.start()

    def _on_anim_finished(self, visible: bool):
        self.setVisible(visible)
        self.visibility_changed.emit(visible)

    def toggle_panel(self):
        if self.isVisible():
            self.hide_panel()
        else:
            self.show_panel()
class InfoSidebar(VitreCard):
    """
    Görüntü bilgisi ve EXIF meta veri inceleyici yan paneli.
    """

    set_wallpaper_requested = Signal(Path)
    open_folder_requested = Signal(Path)
    visibility_changed = Signal(bool)  # Panel açıldığında / kapanıldığında bildirim

    def __init__(self, parent=None):
        super().__init__(
            parent=parent,
            hoverable=False,
            variant="default",
            radius=PHOTO_RADIUS_MD,
            id="photosInfoSidebar",
        )
        self.setFixedWidth(290)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._current_path: Optional[Path] = None
        self._anim = QPropertyAnimation(self, b"geometry", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._init_ui()

    def _init_ui(self):
        self.lay = VitreLayout.vertical(
            self, spacing=PHOTO_SPACING_LG, margins=(PHOTO_SPACING_LG, PHOTO_SPACING_LG, PHOTO_SPACING_LG, PHOTO_SPACING_LG)
        )

        # Header
        header = VitreLayout.horizontal(spacing=PHOTO_SPACING_SM)
        title = VitreText(_("Image Info"), size="subtitle", weight=PHOTO_WEIGHT_SEMIBOLD)
        header.addWidget(title)
        header.addStretch(1)

        self.btn_close = VitreButton(
            parent=self, variant="ghost", size="sm", text="✕", id="infoBtnClose"
        )
        self.btn_close.setFixedSize(26, 26)
        header.addWidget(self.btn_close)
        self.lay.addLayout(header)

        # Scroll Area for properties
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.c_layout = QVBoxLayout(self.container)
        self.c_layout.setContentsMargins(0, 0, 0, 0)
        self.c_layout.setSpacing(PHOTO_SPACING_SM)

        scroll.setWidget(self.container)
        self.lay.addWidget(scroll, 1)

        # Bottom Quick Action Buttons
        self.btn_set_wallpaper = VitreButton(
            parent=self, variant="secondary", size="sm", text=_("Set as Wallpaper"), id="infoBtnSetWallpaper"
        )
        self.btn_set_wallpaper.setIcon(SvgIconHelper.icon("palette", "#ffffff", 16))
        self.btn_set_wallpaper.clicked.connect(self._on_set_wallpaper)
        self.lay.addWidget(self.btn_set_wallpaper)

        self.btn_open_folder = VitreButton(
            parent=self, variant="ghost", size="sm", text=_("Open in File Manager"), id="infoBtnOpenFolder"
        )
        self.btn_open_folder.setIcon(SvgIconHelper.icon("folder", "#cbd5e1", 16))
        self.btn_open_folder.clicked.connect(self._on_open_folder)
        self.lay.addWidget(self.btn_open_folder)

        self.btn_copy_path = VitreButton(
            parent=self, variant="ghost", size="sm", text=_("Copy Path"), id="infoBtnCopyPath"
        )
        self.btn_copy_path.setIcon(SvgIconHelper.icon("copy", "#cbd5e1", 16))
        self.btn_copy_path.clicked.connect(self._on_copy_path)
        self.lay.addWidget(self.btn_copy_path)

    def update_info(self, filepath: Optional[Path], pixmap: Optional[Any] = None):
        self._current_path = filepath

        # Clear existing rows
        while self.c_layout.count():
            item = self.c_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not filepath or not filepath.exists():
            lbl = QLabel(_("No image loaded"), self.container)
            lbl.setStyleSheet("color: #64748b; font-style: italic;")
            self.c_layout.addWidget(lbl)
            self.c_layout.addStretch(1)
            return

        # 1. Basic File Info Section
        self._add_section_header(_("File Details"))
        self._add_kv_row(_("Name"), filepath.name)
        self._add_kv_row(_("Format"), filepath.suffix.upper().lstrip("."))

        try:
            stat = filepath.stat()
            size_bytes = stat.st_size
            if size_bytes > 1024 * 1024:
                size_str = f"{size_bytes / (1024 * 1024):.2f} MB"
            else:
                size_str = f"{size_bytes / 1024:.1f} KB"
            self._add_kv_row(_("File Size"), size_str)
        except Exception:
            pass

        if pixmap and hasattr(pixmap, "width") and hasattr(pixmap, "height"):
            w, h = pixmap.width(), pixmap.height()
            mp = (w * h) / 1000000.0
            self._add_kv_row(_("Dimensions"), f"{w} × {h}")
            if mp >= 0.1:
                self._add_kv_row(_("Megapixels"), f"{mp:.1f} MP")

        # 2. Camera & EXIF details
        exif_raw = read_exif(filepath)
        exif_fmt = format_exif_summary(exif_raw)
        if exif_fmt:
            self._add_section_header(_("Camera & EXIF"))
            for key, val in exif_fmt.items():
                self._add_kv_row(_(key), str(val))

        self.c_layout.addStretch(1)

    def _add_section_header(self, title: str):
        lbl = QLabel(title, self.container)
        lbl.setStyleSheet(
            f"font-size: {PHOTO_SIZE_SMALL}px; font-weight: {PHOTO_WEIGHT_SEMIBOLD}; "
            f"color: #94a3b8; text-transform: uppercase; margin-top: 6px;"
        )
        self.c_layout.addWidget(lbl)

    def _add_kv_row(self, key: str, val: str):
        row = QHBoxLayout()
        k_lbl = QLabel(key, self.container)
        k_lbl.setStyleSheet(f"color: #94a3b8; font-size: {PHOTO_SIZE_BODY}px; font-weight: {PHOTO_WEIGHT_MEDIUM};")
        v_lbl = QLabel(val, self.container)
        v_lbl.setStyleSheet(f"color: #f1f5f9; font-size: {PHOTO_SIZE_BODY}px; font-weight: {PHOTO_WEIGHT_SEMIBOLD};")
        v_lbl.setAlignment(Qt.AlignRight)
        v_lbl.setWordWrap(True)

        row.addWidget(k_lbl)
        row.addStretch(1)
        row.addWidget(v_lbl)
        self.c_layout.addLayout(row)

    def _on_set_wallpaper(self):
        if self._current_path:
            self.set_wallpaper_requested.emit(self._current_path)

    def _on_open_folder(self):
        if self._current_path:
            self.open_folder_requested.emit(self._current_path)

    def _on_copy_path(self):
        if self._current_path:
            QApplication.clipboard().setText(str(self._current_path))
            self.btn_copy_path.setText(_("✓ Copied!"))
            QTimer.singleShot(1500, lambda: self.btn_copy_path.setText(_("Copy Path")))

    # -- Drawer (kepen) davranışı ---------------------------------------
    def show_panel(self):
        """SAĞDAN kayarak paneli açar."""
        if self.isVisible():
            return
        parent = self.parentWidget()
        if not parent:
            self.setVisible(True)
            self.visibility_changed.emit(True)
            return
        p_w = parent.width()
        p_h = parent.height()
        w = self.width()
        start = QRect(p_w, 0, w, p_h)
        end = QRect(p_w - w, 0, w, p_h)
        self.setGeometry(start)
        self.setVisible(True)
        self._anim.stop()
        self._anim.finished.disconnect()
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.finished.connect(lambda: self.visibility_changed.emit(True))
        self._anim.start()
        # Animasyon başlamadan hemen önce de marjları uygula
        self.visibility_changed.emit(True)

    def hide_panel(self):
        """SAĞDAN kayarak paneli kapatır."""
        if not self.isVisible():
            return
        parent = self.parentWidget()
        if not parent:
            self.setVisible(False)
            self.visibility_changed.emit(False)
            return
        p_w = parent.width()
        p_h = parent.height()
        w = self.width()
        start = QRect(self.geometry())
        end = QRect(p_w, 0, w, p_h)
        self._anim.stop()
        self._anim.finished.disconnect()
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        def _on_hidden():
            self.setVisible(False)
            self.visibility_changed.emit(False)
        self._anim.finished.connect(_on_hidden)
        self._anim.start()

    def toggle_panel(self):
        if self.isVisible():
            self.hide_panel()
        else:
            self.show_panel()


__all__ = ["EditSidebar", "InfoSidebar"]
