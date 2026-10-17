# -*- coding: utf-8 -*-
"""
Vitre Demo App - Interactive Lifecycle & Diagnostics Inspector (view_lifecycle.py)
Visualizes real-time application lifecycle transitions, system events, and provides simulation controls.
"""

import os
import sys
import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QListWidget, QListWidgetItem, QSizePolicy
)
from PySide6.QtGui import QColor, QFont

from src.vitre_ui import (
    QVitreCard, QVitreButton, QVitreBadge, VitreTheme, ThemeMode,
    QVitreAlert, SvgIconHelper
)


class LifecycleEventWidget(QFrame):
    """Custom row widget displaying one lifecycle transition with status badge and timestamp."""

    LEVEL_COLORS = {
        "success": ("#10b981", "rgba(16, 185, 129, 0.15)"),
        "info": ("#0ea5e9", "rgba(14, 165, 233, 0.15)"),
        "warning": ("#f59e0b", "rgba(245, 158, 11, 0.15)"),
        "error": ("#ef4444", "rgba(239, 68, 68, 0.15)")
    }

    def __init__(self, time_str: str, event_name: str, details: str, level: str = "info", parent=None):
        super().__init__(parent)
        self.setObjectName("lifecycleEventWidget")
        self.setStyleSheet("""
            QFrame#lifecycleEventWidget {
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 4px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        accent_fg, accent_bg = self.LEVEL_COLORS.get(level, ("#0ea5e9", "rgba(14, 165, 233, 0.15)"))

        # Time label
        lbl_time = QLabel(time_str, self)
        lbl_time.setStyleSheet("color: #94a3b8; font-family: monospace; font-size: 11px;")
        layout.addWidget(lbl_time)

        # Event Badge
        badge = QLabel(event_name, self)
        badge.setStyleSheet(f"""
            background: {accent_bg};
            color: {accent_fg};
            border: 1px solid {accent_fg};
            border-radius: 5px;
            padding: 3px 8px;
            font-size: 11px;
            font-weight: 700;
            font-family: monospace;
        """)
        layout.addWidget(badge)

        # Details
        lbl_details = QLabel(details, self)
        lbl_details.setWordWrap(True)
        lbl_details.setStyleSheet("color: #e2e8f0; font-size: 12px;")
        layout.addWidget(lbl_details, 1)


class LifecycleView(QWidget):
    """
    Primary view for inspecting and testing the VitreApplication lifecycle.
    """

    def __init__(self, app, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.app = app
        self._init_ui()
        self._connect_signals()

    def _init_ui(self):
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(16)

        # =====================================================================
        # Left Column: Real-Time Event Log
        # =====================================================================
        left_card = QVitreCard(self)
        left_layout = QVitreCard.card_layout(left_card)

        # Header
        header_row = QHBoxLayout()
        lbl_log_title = QLabel("Canlı Yaşam Döngüsü Konsolu (Lifecycle Stream)", self)
        lbl_log_title.setStyleSheet("color: #38bdf8; font-size: 14px; font-weight: 700;")
        header_row.addWidget(lbl_log_title)

        btn_clear = QVitreButton("Temizle", variant="ghost", parent=self)
        btn_clear.setFixedHeight(28)
        btn_clear.clicked.connect(self._clear_logs)
        header_row.addWidget(btn_clear)

        left_layout.addLayout(header_row)

        lbl_desc = QLabel("Uygulama çalışırken tetiklenen durum geçişleri ve olay kancaları anında burada listelenir:", self)
        lbl_desc.setStyleSheet("color: #94a3b8; font-size: 11px;")
        left_layout.addWidget(lbl_desc)

        # Scroll area for events
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet("background: transparent;")

        self.log_container = QWidget()
        self.log_container.setStyleSheet("background: transparent;")
        self.log_layout = QVBoxLayout(self.log_container)
        self.log_layout.setContentsMargins(0, 4, 0, 4)
        self.log_layout.setSpacing(6)
        self.log_layout.addStretch()

        self.scroll_area.setWidget(self.log_container)
        left_layout.addWidget(self.scroll_area, 1)

        root_layout.addWidget(left_card, 3)

        # =====================================================================
        # Right Column: Diagnostics & Simulation Controls
        # =====================================================================
        right_panel = QWidget(self)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(14)

        # 1. State Card
        state_card = QVitreCard(self)
        sc_layout = QVitreCard.card_layout(state_card)

        lbl_state_title = QLabel("Uygulama Durumu (State)", self)
        lbl_state_title.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: 700;")
        sc_layout.addWidget(lbl_state_title)

        self.lbl_current_state = QLabel(f"DURUM: {self.app.state.value.upper()}", self)
        self.lbl_current_state.setStyleSheet("""
            background: rgba(16, 185, 129, 0.15);
            color: #10b981;
            border: 1px solid #10b981;
            border-radius: 6px;
            padding: 6px 12px;
            font-size: 13px;
            font-weight: 800;
            text-align: center;
        """)
        sc_layout.addWidget(self.lbl_current_state)

        # Diagnostic metadata items
        meta_layout = QVBoxLayout()
        meta_layout.setSpacing(4)

        self.lbl_app_id = QLabel(f"App ID: <b>{self.app.app_id}</b>", self)
        self.lbl_pid = QLabel(f"PID: <b>{os.getpid()}</b> | Sürüm: <b>{self.app.version}</b>", self)
        self.lbl_launches = QLabel(f"Açılış Sayısı: <b>{self.app.settings.get('demo_counter', 1)}</b>", self)
        self.lbl_config_path = QLabel(f"Ayar Dosyası: <span style='font-size:10px; color:#94a3b8;'>{self.app.settings.config_path}</span>", self)
        self.lbl_config_path.setWordWrap(True)

        for w in (self.lbl_app_id, self.lbl_pid, self.lbl_launches, self.lbl_config_path):
            w.setStyleSheet("color: #cbd5e1; font-size: 11px;")
            meta_layout.addWidget(w)

        sc_layout.addLayout(meta_layout)
        right_layout.addWidget(state_card)

        # 2. Simulation Tools Card
        tools_card = QVitreCard(self)
        tc_layout = QVitreCard.card_layout(tools_card)

        lbl_tools_title = QLabel("Yaşam Döngüsü Simülasyonu", self)
        lbl_tools_title.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: 700;")
        tc_layout.addWidget(lbl_tools_title)

        lbl_tools_sub = QLabel("Olay kancalarını tetikleyerek uygulamanın nasıl tepki verdiğini test edin:", self)
        lbl_tools_sub.setWordWrap(True)
        lbl_tools_sub.setStyleSheet("color: #94a3b8; font-size: 11px;")
        tc_layout.addWidget(lbl_tools_sub)

        # Simulation Buttons
        btn_toggle_theme = QVitreButton("Tema Değiştir (on_theme_changed)", variant="default", parent=self)
        btn_toggle_theme.clicked.connect(self._simulate_theme_toggle)
        tc_layout.addWidget(btn_toggle_theme)

        btn_pause_resume = QVitreButton("Askıya Al / Devam Et (Pause/Resume)", variant="default", parent=self)
        btn_pause_resume.clicked.connect(self._simulate_pause_resume)
        tc_layout.addWidget(btn_pause_resume)

        btn_new_instance = QVitreButton("Yeni Instance Simüle Et (IPC Args)", variant="default", parent=self)
        btn_new_instance.clicked.connect(self._simulate_new_instance)
        tc_layout.addWidget(btn_new_instance)

        btn_save_state = QVitreButton("Durumu Kaydet (on_save_state)", variant="default", parent=self)
        btn_save_state.clicked.connect(self._simulate_save_state)
        tc_layout.addWidget(btn_save_state)

        btn_crash_test = QVitreButton("Hata Yakalama Testi (Crash Safe)", variant="danger", parent=self)
        btn_crash_test.clicked.connect(self._simulate_error)
        tc_layout.addWidget(btn_crash_test)

        right_layout.addWidget(tools_card)
        right_layout.addStretch()

        root_layout.addWidget(right_panel, 2)

    def _connect_signals(self):
        """Connects application lifecycle signals to this view."""
        self.app.lifecycle_event_emitted.connect(self.add_event_row)
        self.app.state_changed.connect(self._handle_state_changed)

        # Populate pre-existing logs
        for item in self.app.lifecycle_history:
            self.add_event_row(item["time"], item["event"], item["details"], item["level"])

    def add_event_row(self, time_str: str, event_name: str, details: str, level: str = "info"):
        """Appends a new event row to the stream."""
        row = LifecycleEventWidget(time_str, event_name, details, level, self.log_container)
        # Insert before stretch item
        count = self.log_layout.count()
        self.log_layout.insertWidget(max(0, count - 1), row)

        # Scroll to bottom smoothly
        self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        )

    def _handle_state_changed(self, state_str: str):
        color = "#10b981" if state_str == "running" else "#0ea5e9"
        if state_str == "suspended":
            color = "#f59e0b"
        elif state_str in ("terminating", "terminated"):
            color = "#ef4444"

        self.lbl_current_state.setText(f"DURUM: {state_str.upper()}")
        self.lbl_current_state.setStyleSheet(f"""
            background: rgba({int(color[1:3], 16)}, {int(color[3:5], 16)}, {int(color[5:7], 16)}, 0.15);
            color: {color};
            border: 1px solid {color};
            border-radius: 6px;
            padding: 6px 12px;
            font-size: 13px;
            font-weight: 800;
        """)

    def _clear_logs(self):
        """Clears the visual log view."""
        while self.log_layout.count() > 1:
            item = self.log_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    # =========================================================================
    # Simulation Callbacks
    # =========================================================================
    def _simulate_theme_toggle(self):
        current_mode = VitreTheme.current().mode
        new_mode = ThemeMode.LIGHT if current_mode == ThemeMode.DARK else ThemeMode.DARK
        VitreTheme.set_mode(new_mode)

    def _simulate_pause_resume(self):
        if self.app.state == "running":
            self.app._set_state(type(self.app.state).SUSPENDED)
            self.app.on_pause()
        else:
            self.app._set_state(type(self.app.state).RUNNING)
            self.app.on_resume()

    def _simulate_new_instance(self):
        mock_args = ["--open-document", "proje_raporu.pdf", "--debug"]
        mock_cwd = os.getcwd()
        self.app.on_new_instance(mock_args, mock_cwd)

    def _simulate_save_state(self):
        state = {}
        self.app.on_save_state(state)
        self.app.settings.set("app_session_state", state)
        self.app.log_lifecycle_event(
            "on_save_state()",
            f"Kayıt tamamlandı: {state}",
            "success"
        )

    def _simulate_error(self):
        try:
            raise RuntimeError("Vitre UI Crash Handler Testi: Güvenli istisna yakalandı!")
        except Exception as e:
            self.app.log_lifecycle_event(
                "Exception Caught",
                f"Kritik hata yakalandı ve engellendi: {e}",
                "error"
            )
            QVitreAlert.show_alert(
                self,
                title="Hata Güvenliği Testi",
                message=f"Simüle edilen istisna başarıyla yakalandı:\n\n{e}",
                alert_type=QVitreAlert.ALERT_WARNING
            )
