# -*- coding: utf-8 -*-
"""
Vitre System Manager - System Performance View
Graphical hardware dashboard showing real-time rolling sparkline charts for
Processor (CPU), Memory (RAM), Graphics Driver (GPU), and Storage (Disk).
"""

from typing import Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame,
    QScrollArea
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from src.vitre_shell.i18n import _
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_sysman.widgets.sparkline import MetricGraphWidget


class SystemPerformanceView(QWidget):
    """
    Live graphical hardware dashboard displaying CPU, RAM, GPU, and Disk usages.
    """
    def __init__(self, theme=None, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setObjectName("systemPerformanceView")
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._init_ui()
        self.update_theme(self.theme)

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Scroll Area for responsive sizing on smaller screens
        self.scroll = QScrollArea(self)
        self.scroll.setObjectName("sysmanScrollArea")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.setStyleSheet("QScrollArea#sysmanScrollArea { background: transparent; border: none; }")
        self.scroll.viewport().setAttribute(Qt.WA_TranslucentBackground, True)
        self.scroll.viewport().setStyleSheet("background: transparent;")

        self.container = QWidget(self.scroll)
        self.container.setObjectName("sysmanContainer")
        self.container.setAttribute(Qt.WA_TranslucentBackground, True)
        self.container.setStyleSheet("QWidget#sysmanContainer { background: transparent; }")

        grid = QGridLayout(self.container)
        grid.setContentsMargins(18, 16, 18, 18)
        grid.setSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        # 1. CPU Card
        self.card_cpu, self.graph_cpu, self.cpu_labels = self._create_metric_card(
            title=_("CPU"),
            icon_name="cpu",
            accent="#38bdf8",
            subtext="Multi-Core Processor"
        )
        grid.addWidget(self.card_cpu, 0, 0)

        # 2. RAM Card
        self.card_ram, self.graph_ram, self.ram_labels = self._create_metric_card(
            title=_("Memory"),
            icon_name="layers",
            accent="#10b981",
            subtext="System Physical RAM"
        )
        grid.addWidget(self.card_ram, 0, 1)

        # 3. GPU Card
        self.card_gpu, self.graph_gpu, self.gpu_labels = self._create_metric_card(
            title=_("Graphics Driver"),
            icon_name="palette",
            accent="#a855f7",
            subtext="Graphics Processing Unit"
        )
        grid.addWidget(self.card_gpu, 1, 0)

        # 4. Disk Card
        self.card_disk, self.graph_disk, self.disk_labels = self._create_metric_card(
            title=_("Disk"),
            icon_name="folder",
            accent="#f59e0b",
            subtext="Local Filesystem Storage"
        )
        grid.addWidget(self.card_disk, 1, 1)

        self.scroll.setWidget(self.container)
        root.addWidget(self.scroll)

    def _create_metric_card(self, title: str, icon_name: str, accent: str, subtext: str):
        card = QFrame(self.container)
        card.setObjectName("metricCard")
        l = QVBoxLayout(card)
        l.setContentsMargins(16, 14, 16, 14)
        l.setSpacing(10)

        # Header Row: [Icon] [Title + Subtext] [Stretch] [Big Percent]
        head_row = QHBoxLayout()
        head_row.setSpacing(10)

        ic_lbl = QLabel(card)
        ic_lbl.setFixedSize(24, 24)
        ic_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, accent, 20))
        head_row.addWidget(ic_lbl)

        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        t_lbl = QLabel(title, card)
        t_lbl.setObjectName("cardTitle")
        t_lbl.setFont(QFont("Inter", 12, QFont.Bold))
        title_box.addWidget(t_lbl)

        sub_lbl = QLabel(subtext, card)
        sub_lbl.setObjectName("cardSubtext")
        title_box.addWidget(sub_lbl)
        head_row.addLayout(title_box)

        head_row.addStretch(1)

        big_val = QLabel("0.0%", card)
        big_val.setObjectName("bigMetricVal")
        big_val.setFont(QFont("Inter", 18, QFont.Bold))
        big_val.setStyleSheet(f"color: {accent};")
        head_row.addWidget(big_val)

        l.addLayout(head_row)

        # Sparkline Graph Widget
        graph = MetricGraphWidget(max_points=60, accent_color=accent, theme=self.theme, parent=card)
        l.addWidget(graph)

        # Bottom Details Grid
        details_row = QHBoxLayout()
        details_row.setSpacing(12)

        det_lbl1 = QLabel("", card)
        det_lbl1.setObjectName("detLabel")
        details_row.addWidget(det_lbl1)

        det_lbl2 = QLabel("", card)
        det_lbl2.setObjectName("detLabel")
        details_row.addWidget(det_lbl2)

        details_row.addStretch(1)

        det_lbl3 = QLabel("", card)
        det_lbl3.setObjectName("detLabelRight")
        details_row.addWidget(det_lbl3)

        l.addLayout(details_row)

        labels = {
            "title": t_lbl,
            "subtext": sub_lbl,
            "big_val": big_val,
            "det1": det_lbl1,
            "det2": det_lbl2,
            "det3": det_lbl3,
        }
        return card, graph, labels

    def set_metrics(self, data: Dict[str, Any]):
        """Refreshes all hardware cards with newly sampled data."""
        cpu = data.get("cpu", {})
        ram = data.get("ram", {})
        gpu = data.get("gpu", {})
        disk = data.get("disk", {})

        # 1. Update CPU
        cpu_pct = cpu.get("percent", 0.0)
        self.graph_cpu.push_value(cpu_pct)
        self.cpu_labels["big_val"].setText(f"{cpu_pct:.1f}%")
        self.cpu_labels["subtext"].setText(cpu.get("model", "Processor"))
        self.cpu_labels["det1"].setText(f"{_('Cores')}: {cpu.get('cores', 4)}")
        self.cpu_labels["det2"].setText(f"{_('Threads')}: {cpu.get('threads', 4)}")
        self.cpu_labels["det3"].setText(cpu.get("frequency", ""))

        # 2. Update RAM
        ram_pct = ram.get("percent", 0.0)
        self.graph_ram.push_value(ram_pct)
        self.ram_labels["big_val"].setText(f"{ram_pct:.1f}%")
        used_gb = ram.get("used_gb", 0.0)
        total_gb = ram.get("total_gb", 0.0)
        self.ram_labels["subtext"].setText(f"{used_gb:.2f} GB / {total_gb:.2f} GB")
        self.ram_labels["det1"].setText(f"{_('Available')}: {ram.get('avail_gb', 0.0):.2f} GB")
        self.ram_labels["det2"].setText(f"{_('Swap')}: {ram.get('swap_used_gb', 0.0):.1f} GB")
        self.ram_labels["det3"].setText(f"{_('Total')}: {total_gb:.1f} GB")

        # 3. Update GPU
        gpu_pct = gpu.get("percent", 0.0)
        self.graph_gpu.push_value(gpu_pct)
        self.gpu_labels["big_val"].setText(f"{gpu_pct:.1f}%")
        self.gpu_labels["subtext"].setText(gpu.get("model", "Graphics"))
        self.gpu_labels["det1"].setText(f"Driver: {gpu.get('driver', 'Mesa')}")
        self.gpu_labels["det2"].setText(f"VRAM: {gpu.get('vram_used_mb', 0)} MB")
        self.gpu_labels["det3"].setText("OpenGL / Vulkan")

        # 4. Update Disk
        disk_pct = disk.get("percent", 0.0)
        self.graph_disk.push_value(disk_pct)
        self.disk_labels["big_val"].setText(f"{disk_pct:.1f}%")
        d_used = disk.get("used_gb", 0.0)
        d_total = disk.get("total_gb", 0.0)
        self.disk_labels["subtext"].setText(f"{disk.get('mount', '/')} ({d_used:.1f} GB / {d_total:.1f} GB)")
        self.disk_labels["det1"].setText(f"{_('Used')}: {d_used:.1f} GB")
        self.disk_labels["det2"].setText(f"{_('Free')}: {disk.get('free_gb', 0.0):.1f} GB")
        self.disk_labels["det3"].setText(disk.get("fs_type", "ext4"))

    def update_theme(self, theme):
        self.theme = theme
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        bg_col = "rgba(255, 255, 255, 0.70)" if is_light else "rgba(15, 23, 42, 0.40)"
        border_col = "rgba(0, 0, 0, 0.10)" if is_light else "rgba(255, 255, 255, 0.10)"
        t_col = "#0f172a" if is_light else "#f8fafc"
        sub_col = "#64748b" if is_light else "#94a3b8"

        self.setStyleSheet(f"""
            QWidget#systemPerformanceView {{
                background: transparent;
            }}
            QFrame#metricCard {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 12px;
            }}
            QLabel#cardTitle {{
                color: {t_col};
            }}
            QLabel#cardSubtext {{
                color: {sub_col};
                font-size: 11px;
            }}
            QLabel#detLabel {{
                color: {sub_col};
                font-size: 11px;
                font-weight: 500;
            }}
            QLabel#detLabelRight {{
                color: {sub_col};
                font-size: 11px;
                font-weight: 600;
            }}
        """)

        self.graph_cpu.update_theme(theme)
        self.graph_ram.update_theme(theme)
        self.graph_gpu.update_theme(theme)
        self.graph_disk.update_theme(theme)

    def retranslate_ui(self):
        self.cpu_labels["title"].setText(_("CPU"))
        self.ram_labels["title"].setText(_("Memory"))
        self.gpu_labels["title"].setText(_("Graphics Driver"))
        self.disk_labels["title"].setText(_("Disk"))
