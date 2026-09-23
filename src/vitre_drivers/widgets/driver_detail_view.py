# -*- coding: utf-8 -*-
"""
Vitre Drivers - Driver Detail View (inline)
Shown inside content stack when a driver row is double-clicked.
Top "Geri" navigates back to the originating category list.
"""

from typing import Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QScrollArea, QGridLayout, QCheckBox, QComboBox, QProgressBar, QTextEdit,
    QTabWidget
)
from PySide6.QtCore import Qt, Signal, QSize

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.services.cursor_service import cursor_service


# 1-2 sample settings definition (for testing, can be applied on real hardware)
_CATEGORY_SAMPLE_SETTINGS = {
    "graphics": [
        ("combo", "Resolution", ["1920×1080", "2560×1440", "3840×2160", "Automatic"]),
        ("check", "Hardware Acceleration", True),
    ],
    "network": [
        ("check", "Power Saving (WoWLAN)", False),
        ("combo", "Band Preference", ["Automatic", "2.4 GHz", "5 GHz", "6 GHz"]),
    ],
    "audio": [
        ("combo", "Sample Rate", ["44.1 kHz", "48 kHz", "96 kHz"]),
        ("check", "Noise Cancellation", True),
    ],
    "bluetooth": [
        ("check", "Discoverability", True),
        ("combo", "Power Mode", ["Automatic", "Balanced", "High Performance"]),
    ],
    "processor": [
        ("combo", "Power Profile", ["Balanced", "Performance", "Power Saver"]),
        ("check", "Turbo Boost", True),
    ],
    "storage": [
        ("check", "TRIM Enabled", True),
        ("combo", "Advanced Power Management (APM)", ["Off", "Balanced", "Aggressive"]),
    ],
    "monitors": [
        ("combo", "Refresh Rate", ["60 Hz", "75 Hz", "120 Hz", "144 Hz"]),
        ("check", "Night Light", False),
    ],
    "mouse_keyboard": [
        ("combo", "Sensitivity", ["Low", "Medium", "High", "Very High"]),
        ("check", "Key Repeat", True),
    ],
    "camera": [
        ("combo", "Resolution", ["720p", "1080p", "1440p", "Automatic"]),
        ("check", "Auto Focus", True),
    ],
    "power": [
        ("combo", "Battery Threshold", ["80%", "90%", "100%", "Custom"]),
        ("check", "Fast Charging", False),
    ],
    "usb": [
        ("check", "Auto Suspend", False),
        ("combo", "Power Limit", ["500 mA", "900 mA", "1500 mA", "Automatic"]),
    ],
    "other": [
        ("check", "Compatibility Mode", False),
        ("combo", "Driver Source", ["Open Source", "Proprietary", "Automatic"]),
    ],
}

_CATEGORY_TITLES = {
    "graphics": "Graphics Cards",
    "network": "Network Devices",
    "audio": "Audio Devices",
    "bluetooth": "Bluetooth",
    "processor": "Processor",
    "storage": "Storage",
    "monitors": "Monitors",
    "mouse_keyboard": "Mouse and Keyboard",
    "camera": "Camera",
    "power": "Power",
    "usb": "USB",
    "other": "Other Devices",
}


def _category_title(cat: str) -> str:
    raw = _CATEGORY_TITLES.get(cat or "other", cat)
    try:
        return _(raw)
    except Exception:
        return raw


STATUS_META = {
    "active": ("#10b981", "Active"),
    "update_available": ("#f59e0b", "Update Available"),
    "missing": ("#ef4444", "Missing"),
    "error": ("#ef4444", "Error"),
}


def _status_color(status: str) -> str:
    return STATUS_META.get(status, ("#94a3b8", status))[0]


def _status_text(status: str) -> str:
    m = STATUS_META.get(status)
    if m:
        return _(m[1])
    return status


class DriverDetailView(QWidget):
    back_requested = Signal()
    install_requested = Signal(str, str)  # package, id
    remove_requested = Signal(str, str)
    update_requested = Signal(str, str)
    toggle_requested = Signal(str, str, bool)  # package, id, enable

    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self._entry = None
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._init_ui()
        self.update_theme(theme)

        try:
            from src.vitre_locales import subscribe
            subscribe(self.retranslate_ui)
        except Exception:
            pass

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Top bar with Back
        top = QHBoxLayout()
        top.setSpacing(8)
        self.btn_back = QPushButton(_("Back"), self)
        self.btn_back.setFixedHeight(32)
        self.btn_back.setIcon(SvgIconHelper.icon("arrow_left", "#38bdf8", 14))
        self.btn_back.setIconSize(QSize(14, 14))
        self.btn_back.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_back.setStyleSheet(
            "QPushButton { background: rgba(56,189,248,0.10); color: #38bdf8; border: 1px solid rgba(56,189,248,0.20); border-radius: 8px; padding: 0 14px; font-weight: 600; }"
            "QPushButton:hover { background: rgba(56,189,248,0.18); }"
        )
        self.btn_back.clicked.connect(lambda: self.back_requested.emit())
        top.addWidget(self.btn_back, 0, Qt.AlignLeft)

        self.lbl_category = QLabel("", self)
        self.lbl_category.setStyleSheet("font-size: 11px; color: #94a3b8; font-weight: 600;")
        top.addWidget(self.lbl_category, 0, Qt.AlignVCenter)
        top.addStretch(1)

        root.addLayout(top)

        # Header card: icon + name + vendor + status pill
        self.header = QFrame(self)
        self.header.setObjectName("driverDetailHeader")
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(14, 12, 14, 12)
        hl.setSpacing(12)
        self.ic = QLabel(self.header)
        self.ic.setFixedSize(40, 40)
        hl.addWidget(self.ic)

        v = QVBoxLayout()
        v.setSpacing(2)
        self.lbl_name = QLabel("—", self.header)
        self.lbl_name.setStyleSheet("font-size: 15px; font-weight: 800;")
        self.lbl_name.setWordWrap(True)
        v.addWidget(self.lbl_name)
        self.lbl_vendor_cat = QLabel("—", self.header)
        self.lbl_vendor_cat.setStyleSheet("font-size: 11.5px; color: #94a3b8;")
        v.addWidget(self.lbl_vendor_cat)
        self.lbl_pci = QLabel("", self.header)
        self.lbl_pci.setStyleSheet("font-size: 11px; color: #64748b; font-family: monospace;")
        v.addWidget(self.lbl_pci)
        hl.addLayout(v, 1)

        self.pill_status = QLabel("—", self.header)
        self.pill_status.setFixedHeight(26)
        self.pill_status.setAlignment(Qt.AlignCenter)
        self.pill_status.setStyleSheet("padding: 2px 10px; border-radius: 999px; font-size: 11px; font-weight: 700;")
        hl.addWidget(self.pill_status, 0, Qt.AlignTop)
        root.addWidget(self.header)

        # Sekmeli yapı: [Özellikler] [Ayarlar] [İşlemler] — diğer sürücüler için
        self.tab_widget = QTabWidget(self)
        self.tab_widget.setObjectName("driverTabs")
        self.tab_widget.setDocumentMode(True)
        root.addWidget(self.tab_widget, 1)

        self._group_frames = []
        self._group_title_labels = []
        self._group_desc_labels = []

        def group(parent, title, desc=""):
            f = QFrame(parent)
            f.setObjectName("groupCard")
            lay = QVBoxLayout(f)
            lay.setContentsMargins(12, 10, 12, 10)
            lay.setSpacing(8)
            t = QLabel(title, f)
            t.setStyleSheet("font-size: 12.5px; font-weight: 700;")
            t.setProperty("groupTitle", True)
            lay.addWidget(t)
            self._group_title_labels.append(t)
            if desc:
                d = QLabel(desc, f)
                d.setWordWrap(True)
                d.setStyleSheet("font-size: 11px; color: #94a3b8;")
                d.setProperty("groupDesc", True)
                lay.addWidget(d)
                self._group_desc_labels.append(d)
            self._group_frames.append(f)
            return f, lay

        def wrap_scroll(widget):
            sc = QScrollArea(self.tab_widget)
            sc.setWidgetResizable(True)
            sc.setFrameShape(QFrame.NoFrame)
            sc.setStyleSheet("QScrollArea { background: transparent; border: none; }")
            sc.setWidget(widget)
            return sc

        # Tab iç widget'ları
        self.tab_ozellikler = QWidget()
        self.tab_ozellikler.setStyleSheet("background: transparent;")
        self.tab_ayarlar = QWidget()
        self.tab_ayarlar.setStyleSheet("background: transparent;")
        self.tab_islemler = QWidget()
        self.tab_islemler.setStyleSheet("background: transparent;")
        self.lay_ozellikler = QVBoxLayout(self.tab_ozellikler)
        self.lay_ozellikler.setContentsMargins(4, 4, 4, 4)
        self.lay_ozellikler.setSpacing(10)
        self.lay_ayarlar = QVBoxLayout(self.tab_ayarlar)
        self.lay_ayarlar.setContentsMargins(4, 4, 4, 4)
        self.lay_ayarlar.setSpacing(10)
        self.lay_islemler = QVBoxLayout(self.tab_islemler)
        self.lay_islemler.setContentsMargins(4, 4, 4, 4)
        self.lay_islemler.setSpacing(10)

        # Device info group — Özellikler sekmesi
        self.grp_device, self.lay_device = group(self.tab_ozellikler, _("Device Information"), _("Hardware identifier and category"))
        self._row_widgets_device = []  # list of (keyLbl, valLbl)
        for key in [_("Device"), _("Vendor"), _("Category"), "PCI", _("Device ID"), _("Open Source"), _("Description")]:
            row = QHBoxLayout()
            row.setSpacing(8)
            lk = QLabel(key, self.grp_device)
            lk.setFixedWidth(110)
            lk.setStyleSheet("color: #94a3b8; font-size: 11.5px;")
            lk.setProperty("keyLabel", True)
            lv = QLabel("—", self.grp_device)
            lv.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lv.setWordWrap(True)
            lv.setStyleSheet("font-size: 11.5px;")
            lv.setProperty("valLabel", True)
            row.addWidget(lk)
            row.addWidget(lv, 1)
            self.lay_device.addLayout(row)
            self._row_widgets_device.append((lk, lv))
        # Alias for mapping: 0 name,1 vendor,2 category,3 pci,4 dev_id,5 is_open,6 desc
        self.lay_ozellikler.addWidget(self.grp_device)

        # Driver / package group — Özellikler sekmesi
        self.grp_driver, self.lay_driver = group(self.tab_ozellikler, _("Driver & Package"), _("Driver module and package versions"))
        self._row_widgets_driver = []
        for key in [_("Driver"), _("Package"), _("Current Version"), _("Available Version"), _("Status")]:
            row = QHBoxLayout()
            row.setSpacing(8)
            lk = QLabel(key, self.grp_driver)
            lk.setFixedWidth(110)
            lk.setStyleSheet("color: #94a3b8; font-size: 11.5px;")
            lk.setProperty("keyLabel", True)
            lv = QLabel("—", self.grp_driver)
            lv.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lv.setWordWrap(True)
            lv.setStyleSheet("font-size: 11.5px;")
            lv.setProperty("valLabel", True)
            row.addWidget(lk)
            row.addWidget(lv, 1)
            self.lay_driver.addLayout(row)
            self._row_widgets_driver.append((lk, lv))
        self.lay_ozellikler.addWidget(self.grp_driver)

        # Actions group — İşlemler sekmesi
        self.grp_actions, self.lay_actions = group(self.tab_islemler, _("Operations"), _("Available actions for this driver"))
        self.row_actions = QHBoxLayout()
        self.row_actions.setSpacing(8)
        self.btn_install = QPushButton(_("Install"), self.grp_actions)
        self.btn_install.setFixedHeight(32)
        self.btn_install.setIcon(SvgIconHelper.icon("download", "#ffffff", 14))
        self.btn_install.setStyleSheet("QPushButton { background: #38bdf8; color: white; border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: #0ea5e9; }")
        self.btn_install.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_install.clicked.connect(self._on_install)

        self.btn_update = QPushButton(_("Update"), self.grp_actions)
        self.btn_update.setFixedHeight(32)
        self.btn_update.setIcon(SvgIconHelper.icon("download", "#ffffff", 14))
        self.btn_update.setStyleSheet("QPushButton { background: #f59e0b; color: white; border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: #d97706; }")
        self.btn_update.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_update.clicked.connect(self._on_update)

        self.btn_remove = QPushButton(_("Remove"), self.grp_actions)
        self.btn_remove.setFixedHeight(32)
        self.btn_remove.setIcon(SvgIconHelper.icon("trash", "#ef4444", 14))
        self.btn_remove.setStyleSheet("QPushButton { background: rgba(239,68,68,0.10); color: #ef4444; border: 1px solid rgba(239,68,68,0.20); border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: rgba(239,68,68,0.18); }")
        self.btn_remove.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_remove.clicked.connect(self._on_remove)

        self.btn_toggle = QPushButton(_("Disable"), self.grp_actions)
        self.btn_toggle.setFixedHeight(32)
        self.btn_toggle.setIcon(SvgIconHelper.icon("power", "#64748b", 13))
        self.btn_toggle.setStyleSheet("QPushButton { background: rgba(100,116,139,0.10); color: #334155; border: 1px solid rgba(100,116,139,0.20); border-radius: 8px; padding: 0 14px; font-weight: 600; } QPushButton:hover { background: rgba(100,116,139,0.18); }")
        self.btn_toggle.setCursor(cursor_service.cursor(Qt.PointingHandCursor))
        self.btn_toggle.clicked.connect(self._on_toggle)
        self._device_enabled = True

        self.row_actions.addWidget(self.btn_install)
        self.row_actions.addWidget(self.btn_update)
        self.row_actions.addWidget(self.btn_toggle)
        self.row_actions.addWidget(self.btn_remove)
        self.row_actions.addStretch(1)
        self.lay_actions.addLayout(self.row_actions)

        self.lbl_action_hint = QLabel("", self.grp_actions)
        self.lbl_action_hint.setWordWrap(True)
        self.lbl_action_hint.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.lay_actions.addWidget(self.lbl_action_hint)
        self.lay_islemler.addWidget(self.grp_actions)

        # Sample settings group — Ayarlar sekmesi
        self.grp_sample, self.lay_sample = group(self.tab_ayarlar, _("Settings"), _("Hardware Settings"))
        self._sample_widgets = []  # keeps (label, widget) for theme/cleanup
        self.lay_ayarlar.addWidget(self.grp_sample)

        # Inline operation panel — İşlemler sekmesi altında
        self.grp_operation, self.lay_operation = group(self.tab_islemler, _("Operation Status"), _("Update / installation progress"))
        self.grp_operation.hide()
        # progress row
        prog_row = QHBoxLayout()
        prog_row.setSpacing(8)
        self.progress_bar = QProgressBar(self.grp_operation)
        self.progress_bar.setFixedHeight(10)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("QProgressBar { background: rgba(100,116,139,0.18); border-radius: 5px; } QProgressBar::chunk { background: #38bdf8; border-radius: 5px; }")
        prog_row.addWidget(self.progress_bar, 1)
        self.lbl_progress_pct = QLabel("%0", self.grp_operation)
        self.lbl_progress_pct.setFixedWidth(44)
        self.lbl_progress_pct.setAlignment(Qt.AlignCenter)
        self.lbl_progress_pct.setStyleSheet("font-size: 11px; font-weight: 700; color: #38bdf8;")
        prog_row.addWidget(self.lbl_progress_pct)
        self.lay_operation.addLayout(prog_row)
        self.log_view = QTextEdit(self.grp_operation)
        self.log_view.setReadOnly(True)
        self.log_view.setFixedHeight(120)
        self.log_view.setStyleSheet("QTextEdit { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: 8px; color: #e2e8f0; font-family: monospace; font-size: 11px; }")
        self.log_view.setPlaceholderText(_("Operation logs will appear here..."))
        self.lay_operation.addWidget(self.log_view)
        self.lay_islemler.addWidget(self.grp_operation)

        self.lay_ozellikler.addStretch(1)
        self.lay_ayarlar.addStretch(1)
        self.lay_islemler.addStretch(1)

        # Tabları QTabWidget'a ekle — varsayılan Genel/Özellikler
        self.tab_widget.addTab(wrap_scroll(self.tab_ozellikler), _("Properties"))
        self.tab_widget.addTab(wrap_scroll(self.tab_ayarlar), _("Settings"))
        self.tab_widget.addTab(wrap_scroll(self.tab_islemler), _("Operations"))

    # ------------------------------------------------------------------ API
    def set_entry(self, entry):
        """Populate view from DriverEntry."""
        self._entry = entry
        if entry is None:
            return
        # icon
        try:
            self.ic.setPixmap(SvgIconHelper.pixmap(entry.icon or "driver", "#38bdf8", 32))
        except Exception:
            pass
        self.lbl_name.setText(entry.name or "—")
        # vendor + category
        cat_title = entry.category or "other"
        cat_display = _category_title(cat_title)
        self.lbl_vendor_cat.setText(f"{entry.vendor or 'generic'}  •  {cat_display}")
        self.lbl_pci.setText(entry.pci_addr or entry.device_id or "")
        # category breadcrumb next to back button (e.g. "Depolama")
        try:
            self.lbl_category.setText(cat_display)
        except Exception:
            pass

        # status pill
        col, txt = STATUS_META.get(entry.status, ("#94a3b8", entry.status))
        # Use i18n for known statuses
        status_text = _status_text(entry.status)
        self.pill_status.setText(status_text)
        self.pill_status.setStyleSheet(f"background: {col}18; color: {col}; border: 1px solid {col}30; padding: 2px 10px; border-radius: 999px; font-size: 11px; font-weight: 700;")

        # Device rows: 0 name,1 vendor,2 category,3 pci,4 dev_id,5 is_open,6 desc
        vals_device = [
            entry.name or "—",
            entry.vendor or "—",
            cat_display,
            entry.pci_addr or "—",
            entry.device_id or "—",
            _("Yes") if entry.is_open_source else _("No"),
            entry.description or "—",
        ]
        for (_lk, lv), val in zip(self._row_widgets_device, vals_device):
            lv.setText(val)

        # Driver rows: Sürücü, Paket, Mevcut, Uygun, Durum
        vals_driver = [
            entry.current_driver or "—",
            entry.package or "—",
            entry.version_current or "—",
            entry.version_available or "—",
            status_text,
        ]
        for (_lk2, lv), val in zip(self._row_widgets_driver, vals_driver):
            lv.setText(val)
        # Status row color
        try:
            __, lv_status = self._row_widgets_driver[4]
            lv_status.setStyleSheet(f"font-size: 11.5px; color: {col}; font-weight: 600;")
        except Exception:
            pass

        # Actions visibility
        self._refresh_actions()
        # sample settings for this category (1-2 örnek)
        try:
            self._build_sample_settings(cat_title)
        except Exception:
            pass

        # header tint by status
        try:
            tint = col if entry.status in ("active", "update_available", "missing") else "#38bdf8"
            # keep subtle
            is_light = getattr(self.theme, "mode", "dark") == "light" if self.theme else False
            if not is_light:
                self.header.setStyleSheet(f"QFrame#driverDetailHeader {{ background: {tint}10; border: 1px solid {tint}20; border-radius: 12px; }}")
        except Exception:
            pass

    def _build_sample_settings(self, category: str):
        """Her kategori için 1-2 örnek ayar widget'ı oluştur (test için)."""
        # clean previous
        for lbl, w in getattr(self, "_sample_widgets", []):
            try:
                self.lay_sample.removeWidget(lbl)
                self.lay_sample.removeWidget(w)
                lbl.deleteLater()
                w.deleteLater()
            except Exception:
                pass
        self._sample_widgets = []
        # ensure group visible
        self.grp_sample.show()
        specs = _CATEGORY_SAMPLE_SETTINGS.get(category or "other", _CATEGORY_SAMPLE_SETTINGS.get("other", []))
        # also fallback to other if empty
        if not specs:
            specs = _CATEGORY_SAMPLE_SETTINGS.get("other", [])
        for kind, label, data in specs[:2]:  # max 2
            row = QHBoxLayout()
            row.setSpacing(8)
            lbl = QLabel(_(label), self.grp_sample)
            lbl.setFixedWidth(140)
            lbl.setStyleSheet("font-size: 11.5px;")
            row.addWidget(lbl)
            if kind == "check":
                w = QCheckBox(_("Active"), self.grp_sample)
                try:
                    w.setChecked(bool(data))
                except Exception:
                    pass
                w.setStyleSheet("font-size: 11px;")
            elif kind == "combo":
                w = QComboBox(self.grp_sample)
                w.setFixedHeight(28)
                try:
                    items = [_(x) if isinstance(x, str) else str(x) for x in data]
                except Exception:
                    items = list(map(str, data))
                w.addItems(items)
                w.setStyleSheet("font-size: 11px;")
            else:
                continue
            # save for theme
            self._sample_widgets.append((lbl, w))
            # add to layout via wrapper widget to keep alignment
            # we add label + widget directly to group layout
            hl = QHBoxLayout()
            hl.setSpacing(8)
            hl.addWidget(lbl)
            hl.addWidget(w, 1)
            self.lay_sample.addLayout(hl)
        # apply theme to new widgets
        try:
            self._apply_sample_theme()
        except Exception:
            pass
        # if no specs, hide group to avoid empty card
        if not specs:
            self.grp_sample.hide()

    def _combo_qss(self, theme) -> str:
        if not theme:
            return ""
        is_light = getattr(theme, "mode", "dark") == "light"
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.12)"
        menu_bg = getattr(theme, "menu_bg", "#ffffff" if is_light else "rgba(18,22,34,0.96)")
        return f"""
            QComboBox {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 4px 8px 4px 10px;
                color: {theme.text};
                min-height: 22px;
            }}
            QComboBox:hover {{ border-color: rgba(56,189,248,0.35); }}
            QComboBox:focus {{ border-color: #38bdf8; }}
            QComboBox::drop-down {{ border: none; width: 22px; }}
            QComboBox::down-arrow {{ width: 10px; height: 10px; }}
            QComboBox QAbstractItemView {{
                background: {menu_bg};
                border: 1px solid {border};
                border-radius: 8px;
                selection-background-color: #38bdf8;
                selection-color: white;
                outline: none;
                padding: 4px;
            }}
            QComboBox QAbstractItemView::item {{
                min-height: 26px;
                padding: 4px 8px;
                border-radius: 6px;
                color: {theme.text};
            }}
            QComboBox QAbstractItemView::item:selected {{
                background: #38bdf8;
                color: white;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background: {"rgba(0,0,0,0.06)" if is_light else "rgba(255,255,255,0.08)"};
            }}
        """

    def _apply_sample_theme(self):
        theme = getattr(self, "theme", None)
        if not theme:
            return
        cq = self._combo_qss(theme)
        for lbl, w in self._sample_widgets:
            try:
                lbl.setStyleSheet(f"font-size: 11.5px; color: {theme.text};")
            except Exception:
                pass
            try:
                from PySide6.QtWidgets import QComboBox as _QCB
                if isinstance(w, _QCB):
                    w.setStyleSheet(cq)
            except Exception:
                pass

    # ------------------------------------------------------------------ Inline operation (progressbar + log, Geri kapalı)
    def _reset_operation_panel(self):
        self.grp_operation.hide()
        self.progress_bar.setValue(0)
        self.lbl_progress_pct.setText("%0")
        self.log_view.clear()
        self._operation_running = False
        self.btn_back.setEnabled(True)

    def start_inline_operation(self, action: str, package: str):
        self.grp_operation.show()
        self.progress_bar.setValue(0)
        self.lbl_progress_pct.setText("%0")
        self.log_view.clear()
        self.log_view.append(f"[…] {action} — {package} " + _("starting..."))
        self._operation_running = True
        self.btn_back.setEnabled(False)
        self.btn_back.setToolTip(_("You cannot go back while the operation is in progress."))
        # disable action buttons
        for b in (self.btn_install, self.btn_update, self.btn_toggle, self.btn_remove):
            b.setEnabled(False)

    def append_operation_log(self, text: str):
        try:
            self.log_view.append(text)
            # crude percent bump: +7 per line capped at 92
            cur = self.progress_bar.value()
            if cur < 92:
                nxt = min(92, cur + 7)
                self.progress_bar.setValue(nxt)
                self.lbl_progress_pct.setText(f"%{nxt}")
        except Exception:
            pass

    def finish_inline_operation(self, success: bool, message: str):
        try:
            self.progress_bar.setValue(100 if success else self.progress_bar.value())
            self.lbl_progress_pct.setText("%100" if success else f"%{self.progress_bar.value()}")
            self.log_view.append(f"\n{'[✓]' if success else '[✗]'} {message}")
        except Exception:
            pass
        self._operation_running = False
        self.btn_back.setEnabled(True)
        self.btn_back.setToolTip("")
        # re-enable action buttons according to status (will be refreshed after fresh entry)
        for b in (self.btn_install, self.btn_update, self.btn_toggle, self.btn_remove):
            b.setEnabled(True)
        self._refresh_actions()
        # keep log visible for review

    def is_operation_running(self) -> bool:
        return bool(getattr(self, "_operation_running", False))

    def _refresh_actions(self):
        if self._entry is None:
            for b in (self.btn_install, self.btn_update, self.btn_remove):
                b.hide()
            return
        status = getattr(self._entry, "status", "")
        has_pkg = bool(getattr(self._entry, "package", ""))
        # Reset
        self.btn_install.hide()
        self.btn_update.hide()
        self.btn_toggle.hide()
        self.btn_remove.hide()
        hint = ""
        if status == "missing":
            self.btn_install.show()
            self.btn_install.setEnabled(has_pkg)
            hint = _("Driver package can be installed for this device.") if has_pkg else _("No package match found for this device.")
        elif status == "update_available":
            self.btn_update.show()
            self.btn_update.setEnabled(has_pkg)
            self.btn_toggle.show()
            self.btn_toggle.setEnabled(True)
            hint = _("A new version is available, update is recommended.")
        elif status == "active":
            # aktif sürücüde tüm işlemler görünür: güncelleştir, devre dışı/etkinleştir, kaldır
            self.btn_update.show()
            self.btn_update.setEnabled(has_pkg)
            self.btn_toggle.show()
            self.btn_toggle.setEnabled(True)
            if has_pkg:
                self.btn_remove.show()
                hint = _("Driver is active. You can remove it if you wish.")
            else:
                hint = _("This device uses a kernel driver (no package).")
            # but buton metni duruma göre: eğer sadece görüntü için Güncelleştir olarak göster
            try:
                self.btn_update.setText(_("Update"))
            except Exception:
                pass
        else:
            hint = _("Status unknown.")
        self.lbl_action_hint.setText(hint)
        # Disable tooltip when disabled
        for b in (self.btn_install, self.btn_update, self.btn_toggle, self.btn_remove):
            if not b.isEnabled():
                b.setToolTip(_("No suitable package found or not supported for this operation."))
            else:
                b.setToolTip("")

    # ------------------------------------------------------------------ Handlers
    def _on_install(self):
        if not self._entry:
            return
        self.install_requested.emit(self._entry.package or "", self._entry.id)

    def _on_update(self):
        if not self._entry:
            return
        self.update_requested.emit(self._entry.package or "", self._entry.id)

    def _on_remove(self):
        if not self._entry:
            return
        self.remove_requested.emit(self._entry.package or "", self._entry.id)

    def _on_toggle(self):
        if not self._entry:
            return
        # toggle local enabled state and update button text
        self._device_enabled = not getattr(self, "_device_enabled", True)
        try:
            self.btn_toggle.setText(_("Enable") if not self._device_enabled else _("Disable"))
            self.btn_toggle.setIcon(SvgIconHelper.icon("power", "#10b981" if not self._device_enabled else "#64748b", 13))
        except Exception:
            pass
        self.toggle_requested.emit(self._entry.package or "", self._entry.id, self._device_enabled)
        # hint update
        try:
            self.lbl_action_hint.setText(_("Driver disabled.") if not self._device_enabled else _("Driver enabled."))
        except Exception:
            pass

    # ------------------------------------------------------------------ Theme / i18n
    def update_theme(self, theme):
        self.theme = theme
        if not theme:
            return
        mode = getattr(theme, "mode", "dark")
        is_light = (mode == "light")
        bg = "rgba(255,255,255,0.72)" if is_light else "rgba(255,255,255,0.06)"
        border = "rgba(0,0,0,0.08)" if is_light else "rgba(255,255,255,0.10)"
        # Tab widget — beyaz çizgi kaldır (pane border şeffaf)
        try:
            is_light_tab = is_light
            tab_bg = "rgba(255,255,255,0.06)" if not is_light_tab else "rgba(255,255,255,0.72)"
            tab_border = "rgba(255,255,255,0.10)" if not is_light_tab else "rgba(0,0,0,0.08)"
            self.tab_widget.setStyleSheet(f'''
                QTabWidget::pane {{ border: none; background: transparent; margin-top: 8px; padding-top: 2px; top: 0px; }}
                QTabBar {{ qproperty-drawBase: 0; border: none; background: transparent; }}
                QTabBar::tab {{ background: transparent; color: {theme.text_secondary}; padding: 6px 14px; border: 1px solid transparent; border-bottom: none; border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 4px; margin-bottom: 0px; }}
                QTabBar::tab:selected {{ background: {tab_bg}; color: {theme.text}; border-color: {tab_border}; font-weight: 600; }}
                QTabBar::tab:hover {{ background: {"rgba(0,0,0,0.04)" if is_light_tab else "rgba(255,255,255,0.08)"}; color: {theme.text}; }}
                QTabBar::scroller {{ width: 0px; }}
            ''')
        except Exception:
            pass
        for f in self._group_frames:
            try:
                f.setStyleSheet(f"QFrame#groupCard {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}")
            except Exception:
                pass
        for lbl in self._group_title_labels:
            try:
                lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 700; color: {theme.text};")
            except Exception:
                pass
        for lbl in self._group_desc_labels:
            try:
                lbl.setStyleSheet(f"font-size: 11px; color: {theme.text_secondary};")
            except Exception:
                pass
        # keys/values
        for lk, _lv in self._row_widgets_device + self._row_widgets_driver:
            try:
                lk.setStyleSheet(f"color: {theme.text_muted}; font-size: 11.5px;")
            except Exception:
                pass
        for _lk, lv in self._row_widgets_device + self._row_widgets_driver:
            try:
                # keep status row override handled in set_entry
                if lv is not self._row_widgets_driver[4][1]:
                    lv.setStyleSheet(f"font-size: 11.5px; color: {theme.text};")
            except Exception:
                pass
        self.lbl_name.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {theme.text};")
        self.lbl_vendor_cat.setStyleSheet(f"font-size: 11.5px; color: {theme.text_secondary};")
        self.lbl_pci.setStyleSheet(f"font-size: 11px; color: {theme.text_muted}; font-family: monospace;")
        self.lbl_category.setStyleSheet(f"font-size: 11px; color: {theme.text_muted}; font-weight: 600;")
        self.lbl_action_hint.setStyleSheet(f"font-size: 11px; color: {theme.text_muted};")
        # header default if no status tint
        if self._entry is None:
            try:
                self.header.setStyleSheet(f"QFrame#driverDetailHeader {{ background: {bg}; border: 1px solid {border}; border-radius: 12px; }}")
            except Exception:
                pass
        else:
            # reapply tint may need refresh
            try:
                self.set_entry(self._entry)
            except Exception:
                pass
        # operation panel
        try:
            self.log_view.setPlaceholderText(_("Operation logs will appear here..."))
            self.progress_bar.setStyleSheet("QProgressBar { background: rgba(100,116,139,0.18); border-radius: 5px; } QProgressBar::chunk { background: #38bdf8; border-radius: 5px; }")
            self.log_view.setStyleSheet("QTextEdit { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); border-radius: 8px; color: #e2e8f0; font-family: monospace; font-size: 11px; }")
            self._apply_sample_theme()
            # running tooltip
            if getattr(self, "_operation_running", False):
                self.btn_back.setToolTip(_("You cannot go back while the operation is in progress."))
        except Exception:
            pass
        # back button stays accent

    def retranslate_ui(self):
        try:
            self.btn_back.setText(_("Back"))
        except Exception:
            pass
        # tab titles
        try:
            if hasattr(self, "tab_widget"):
                self.tab_widget.setTabText(0, _("Properties"))
                self.tab_widget.setTabText(1, _("Settings"))
                self.tab_widget.setTabText(2, _("Operations"))
        except Exception:
            pass
        # group titles (now 5: cihaz, surucu, islemler, ayarlar, islem durumu)
        if hasattr(self, "_group_title_labels") and len(self._group_title_labels) >= 5:
            try:
                self._group_title_labels[0].setText(_("Device Information"))
                self._group_title_labels[1].setText(_("Driver & Package"))
                self._group_title_labels[2].setText(_("Operations"))
                self._group_title_labels[3].setText(_("Settings"))
                self._group_title_labels[4].setText(_("Operation Status"))
            except Exception:
                pass
        elif hasattr(self, "_group_title_labels") and len(self._group_title_labels) >= 3:
            try:
                self._group_title_labels[0].setText(_("Device Information"))
                self._group_title_labels[1].setText(_("Driver & Package"))
                self._group_title_labels[2].setText(_("Operations"))
            except Exception:
                pass
        if hasattr(self, "_group_desc_labels") and len(self._group_desc_labels) >= 5:
            try:
                self._group_desc_labels[0].setText(_("Hardware identifier and category"))
                self._group_desc_labels[1].setText(_("Driver module and package versions"))
                self._group_desc_labels[2].setText(_("Available actions for this driver"))
                self._group_desc_labels[3].setText(_("Hardware Settings"))
                self._group_desc_labels[4].setText(_("Update / installation progress"))
            except Exception:
                pass
        elif hasattr(self, "_group_desc_labels") and len(self._group_desc_labels) >= 3:
            try:
                self._group_desc_labels[0].setText(_("Hardware identifier and category"))
                self._group_desc_labels[1].setText(_("Driver module and package versions"))
                self._group_desc_labels[2].setText(_("Available actions for this driver"))
            except Exception:
                pass
        # row keys
        keys_device = [_("Device"), _("Vendor"), _("Category"), _("PCI"), _("Device ID"), _("Open Source"), _("Description")]
        for (lk, _), k in zip(self._row_widgets_device, keys_device):
            try:
                lk.setText(k)
            except Exception:
                pass
        keys_driver = [_("Driver"), _("Package"), _("Current Version"), _("Available Version"), _("Status")]
        for (lk, _), k in zip(self._row_widgets_driver, keys_driver):
            try:
                lk.setText(k)
            except Exception:
                pass
        self.btn_install.setText(_("Install"))
        self.btn_update.setText(_("Update"))
        self.btn_remove.setText(_("Remove"))
        try:
            self.btn_toggle.setText(_("Enable") if not getattr(self, "_device_enabled", True) else _("Disable"))
        except Exception:
            pass
        if self._entry is not None:
            try:
                self.set_entry(self._entry)
            except Exception:
                pass
        self._refresh_actions()
