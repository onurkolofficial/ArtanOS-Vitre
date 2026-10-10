"""
Notifications Stack and Notification Card for Vitre Desktop Environment.
"""
import json
from pathlib import Path
from typing import Optional, List, Dict, Any

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QProgressBar, QApplication, QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QPoint, QEvent
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush
)

from src.vitre_shell.i18n import _, get_language
from src.vitre_shell.qvitre.svgicons import SvgIconHelper
from src.vitre_shell.components.common import _rgba_to_qcolor


try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None


class NotificationCard(QFrame):
    dismissed = Signal(object)

    def __init__(self, notif: dict, theme, parent=None):
        super().__init__(parent)
        self.notif = notif
        self.theme = theme
        self.setObjectName("notifCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(380)

        # Style card with solid frosted surface and border
        bg_color = getattr(theme, "surface_card", "rgba(20, 26, 38, 0.94)")
        border_color = getattr(theme, "border_bright", "rgba(255, 255, 255, 0.16)")
        self.setStyleSheet(f"""
            QFrame#notifCard {{
                background: {bg_color};
                border: 1px solid {border_color};
                border-radius: 14px;
            }}
        """)

        # Drop shadow effect
        try:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(20)
            shadow.setColor(QColor(0, 0, 0, 120))
            shadow.setOffset(0, 4)
            self.setGraphicsEffect(shadow)
        except Exception:
            pass

        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(12)

        # 1. Left Icon Badge (38x38)
        icon_name = notif.get("icon", "bell")
        if icon_name == "preferences-system-notifications":
            icon_name = "bell"

        self.icon_badge = QLabel()
        self.icon_badge.setFixedSize(38, 38)
        self.icon_badge.setAlignment(Qt.AlignCenter)
        badge_bg = getattr(theme, "banner_bg", "rgba(59, 130, 246, 0.15)")
        badge_border = getattr(theme, "banner_border", "rgba(59, 130, 246, 0.3)")
        self.icon_badge.setStyleSheet(f"""
            QLabel {{
                background: {badge_bg};
                border: 1px solid {badge_border};
                border-radius: 10px;
            }}
        """)

        accent_col = getattr(theme, "accent", "#38bdf8")
        pm = SvgIconHelper.pixmap(icon_name, accent_col, 20)
        if pm and not pm.isNull():
            self.icon_badge.setPixmap(pm)
        else:
            self.icon_badge.setText("🔔")
        root_layout.addWidget(self.icon_badge, 0, Qt.AlignTop)

        # 2. Right content layout
        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(4)

        # Top row: app_name · time_str ... [Action Buttons / Close ✕]
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        app_name = _(notif.get("app_name", "Artan Linux")) if notif.get("app_name") else _("Artan Linux")
        time_str = notif.get("time_str", "")
        if time_str in ("Just now", "Şimdi", ""):
            time_str = _("Just now")
        top_text = f"{app_name}" + (f"  ·  {time_str}" if time_str else "")
        self.lbl_top = QLabel(top_text)
        self.lbl_top.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11px; font-weight: 600; background: transparent;")
        top_row.addWidget(self.lbl_top)
        top_row.addStretch(1)

        self.nid = notif.get("id", -1)
        self.is_progress = bool(notif.get("is_progress", False))
        self.is_paused = bool(notif.get("is_paused", False))

        if self.is_progress:
            # Action buttons in top-right corner for progress notification: Pause/Resume + Cancel
            self.actions_container = QWidget()
            self.actions_container.setStyleSheet("background: transparent;")
            act_layout = QHBoxLayout(self.actions_container)
            act_layout.setContentsMargins(0, 0, 0, 0)
            act_layout.setSpacing(4)

            # 1. Pause / Resume Button
            self.btn_pause_resume = QPushButton()
            self.btn_pause_resume.setFixedSize(22, 22)
            self.btn_pause_resume.setCursor(QCursor(Qt.PointingHandCursor))
            self.btn_pause_resume.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 6px;
                    padding: 0px;
                }}
                QPushButton:hover {{
                    background: rgba(56, 189, 248, 0.25);
                    border-color: #38bdf8;
                }}
                QPushButton:pressed {{
                    background: rgba(56, 189, 248, 0.40);
                }}
            """)
            self._update_pause_resume_button_state()
            self.btn_pause_resume.clicked.connect(self._on_pause_resume_clicked)
            act_layout.addWidget(self.btn_pause_resume)

            # 2. Cancel Button
            self.btn_cancel = QPushButton()
            self.btn_cancel.setFixedSize(22, 22)
            self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
            self.btn_cancel.setIcon(SvgIconHelper.icon("window_close", theme.text_muted, 11))
            self.btn_cancel.setIconSize(QSize(11, 11))
            self.btn_cancel.setToolTip(_("Cancel"))
            self.btn_cancel.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 6px;
                    padding: 0px;
                }}
                QPushButton:hover {{
                    background: rgba(239, 68, 68, 0.85);
                    border-color: #ef4444;
                }}
                QPushButton:pressed {{
                    background: #dc2626;
                }}
            """)
            self.btn_cancel.clicked.connect(self._on_cancel_clicked)
            act_layout.addWidget(self.btn_cancel)

            top_row.addWidget(self.actions_container)
            self.btn_close = None
        else:
            self.btn_pause_resume = None
            self.btn_cancel = None
            self.actions_container = None
            self.btn_close = QPushButton("✕")
            self.btn_close.setFixedSize(18, 18)
            self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
            self.btn_close.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    color: {theme.text_muted};
                    font-size: 11px;
                    font-weight: bold;
                    border-radius: 9px;
                }}
                QPushButton:hover {{
                    background: rgba(255, 255, 255, 0.15);
                    color: {theme.text};
                }}
            """)
            self.btn_close.clicked.connect(lambda: self.dismissed.emit(self.nid))
            top_row.addWidget(self.btn_close)

        content_layout.addLayout(top_row)

        # Summary title
        summary = _(notif.get("summary", "")) if notif.get("summary") else ""
        self.lbl_summary = QLabel(summary)
        self.lbl_summary.setStyleSheet(f"color: {theme.text}; font-size: 13px; font-weight: 700; background: transparent;")
        self.lbl_summary.setWordWrap(True)
        content_layout.addWidget(self.lbl_summary)

        # Progress elements or regular body
        if self.is_progress:
            # 1. Current file label
            cur_file = notif.get("current_file", "")
            self.lbl_current_file = QLabel()
            self.lbl_current_file.setStyleSheet(f"color: {theme.text}; font-size: 11.5px; font-weight: 600; background: transparent;")
            self._set_current_file_text(cur_file)
            content_layout.addWidget(self.lbl_current_file)

            # 2. Target folder path label
            target_path = notif.get("target_path", "")
            self.lbl_target_path = QLabel()
            self.lbl_target_path.setStyleSheet(f"color: {theme.text_secondary}; font-size: 10.5px; background: transparent;")
            self._set_target_path_text(target_path)
            content_layout.addWidget(self.lbl_target_path)

            # 3. Progress bar + percentage row
            prog_row = QHBoxLayout()
            prog_row.setContentsMargins(0, 4, 0, 2)
            prog_row.setSpacing(8)

            self.progress_bar = QProgressBar()
            self.progress_bar.setRange(0, 100)
            initial_pct = max(0, min(100, int(notif.get("percent", 0))))
            self.progress_bar.setValue(initial_pct)
            self.progress_bar.setTextVisible(False)
            self.progress_bar.setFixedHeight(6)
            self.progress_bar.setStyleSheet(f"""
                QProgressBar {{
                    background: rgba(255, 255, 255, 0.12);
                    border: none;
                    border-radius: 3px;
                }}
                QProgressBar::chunk {{
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 {accent_col});
                    border-radius: 3px;
                }}
            """)
            prog_row.addWidget(self.progress_bar, 1)

            self.lbl_percent = QLabel(f"{initial_pct}%")
            self.lbl_percent.setStyleSheet(f"color: {accent_col}; font-size: 11px; font-weight: 700; background: transparent; min-width: 32px;")
            self.lbl_percent.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            prog_row.addWidget(self.lbl_percent, 0)

            content_layout.addLayout(prog_row)
            self.lbl_body = None
        else:
            # Body text
            body = notif.get("body", "")
            if body:
                self.lbl_body = QLabel(_(body))
                self.lbl_body.setStyleSheet(f"color: {theme.text_secondary}; font-size: 11.5px; background: transparent;")
                self.lbl_body.setWordWrap(True)
                content_layout.addWidget(self.lbl_body)
            else:
                self.lbl_body = None
            self.lbl_current_file = None
            self.lbl_target_path = None
            self.progress_bar = None
            self.lbl_percent = None

        root_layout.addLayout(content_layout, 1)

        # Timer (default 10000ms, disabled for persistent progress notifications)
        timeout = notif.get("timeout_ms", 10000)
        self._timer = None
        # Clamp timeout to 32-bit int range (QTimer expects int); also avoid overflow
        try:
            timeout = int(timeout)
            if timeout < 0:
                timeout = 0
            if timeout > 2147483647:
                timeout = 2147483647
        except Exception:
            timeout = 10000
        # Ensure nid is 32-bit safe for Signal emission
        try:
            # mask to signed 32-bit positive
            self.nid = int(self.nid) & 0x7FFFFFFF if isinstance(self.nid, int) else self.nid
        except Exception:
            pass
        if not self.is_progress and timeout and notif.get("urgency", 1) < 2:
            self._timer = QTimer(self)
            self._timer.setSingleShot(True)
            # Use object signal to avoid 32-bit overflow for large nid
            self._timer.timeout.connect(lambda: self.dismissed.emit(self.nid))
            self._timer.start(timeout)

    def _update_pause_resume_button_state(self):
        if not self.btn_pause_resume:
            return
        if self.is_paused:
            self.btn_pause_resume.setIcon(SvgIconHelper.icon("play", "#38bdf8", 11))
            self.btn_pause_resume.setIconSize(QSize(11, 11))
            self.btn_pause_resume.setToolTip(_("Resume"))
        else:
            self.btn_pause_resume.setIcon(SvgIconHelper.icon("pause", self.theme.text_secondary, 11))
            self.btn_pause_resume.setIconSize(QSize(11, 11))
            self.btn_pause_resume.setToolTip(_("Pause"))

    def _on_pause_resume_clicked(self):
        self.is_paused = not self.is_paused
        self._update_pause_resume_button_state()
        if bus:
            try:
                bus.emit("file_op_toggle_pause", {"id": self.nid})
            except Exception:
                pass

    def _on_cancel_clicked(self):
        if bus:
            try:
                bus.emit("file_op_cancel", {"id": self.nid})
            except Exception:
                pass

    def _set_current_file_text(self, cf: str):
        if not self.lbl_current_file:
            return
        if not cf:
            self.lbl_current_file.clear()
            self.lbl_current_file.hide()
            self.lbl_current_file.setToolTip("")
            return
        fm = QFontMetrics(self.lbl_current_file.font())
        elided = fm.elidedText(cf, Qt.ElideMiddle, 300)
        self.lbl_current_file.setText(elided)
        self.lbl_current_file.setToolTip(cf)
        self.lbl_current_file.show()

    def _set_target_path_text(self, tp: str):
        if not self.lbl_target_path:
            return
        if not tp:
            self.lbl_target_path.clear()
            self.lbl_target_path.hide()
            self.lbl_target_path.setToolTip("")
            return
        prefix = f"{_('Target:')} "
        fm = QFontMetrics(self.lbl_target_path.font())
        prefix_w = fm.horizontalAdvance(prefix)
        avail_w = max(60, 300 - prefix_w)
        elided_tp = fm.elidedText(tp, Qt.ElideMiddle, avail_w)
        self.lbl_target_path.setText(f"{prefix}{elided_tp}")
        self.lbl_target_path.setToolTip(f"{prefix}{tp}")
        self.lbl_target_path.show()

    def update_progress(self, data: dict):
        """Updates live progress state without recreating the notification card."""
        if "is_paused" in data:
            self.is_paused = bool(data["is_paused"])
            self._update_pause_resume_button_state()
        if "summary" in data and data["summary"]:
            self.lbl_summary.setText(data["summary"])
        if self.lbl_current_file is not None and "current_file" in data:
            self._set_current_file_text(data.get("current_file", ""))
        if self.lbl_target_path is not None and "target_path" in data:
            self._set_target_path_text(data.get("target_path", ""))
        if self.progress_bar is not None and "percent" in data:
            pct = max(0, min(100, int(data["percent"])))
            self.progress_bar.setValue(pct)
            if self.lbl_percent is not None:
                self.lbl_percent.setText(f"{pct}%")
        if "icon" in data and data["icon"]:
            accent_col = getattr(self.theme, "accent", "#38bdf8")
            pm = SvgIconHelper.pixmap(data["icon"], accent_col, 20)
            if pm and not pm.isNull():
                self.icon_badge.setPixmap(pm)
        self.adjustSize()

    def enterEvent(self, event):
        if self._timer and self._timer.isActive():
            self._timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._timer:
            self._timer.start(3000)  # 3s grace after hover
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if not self.is_progress:
            try:
                if bus:
                    app_name = str(self.notif.get("app_name", "")).lower()
                    if "mail" in app_name or "posta" in app_name:
                        bus.emit("mail_notification_open", self.notif)
            except Exception:
                pass
            self.dismissed.emit(self.nid)
        super().mousePressEvent(event)

    def retranslate_ui(self):
        try:
            app_name = _(self.notif.get("app_name", "Artan Linux")) if self.notif.get("app_name") else _("Artan Linux")
            time_str = self.notif.get("time_str", "")
            if time_str in ("Just now", "Şimdi", ""):
                time_str = _("Just now")
            top_text = f"{app_name}" + (f"  ·  {time_str}" if time_str else "")
            self.lbl_top.setText(top_text)

            summary = self.notif.get("summary", "")
            if summary:
                self.lbl_summary.setText(_(summary))

            if self.lbl_body is not None:
                body = self.notif.get("body", "")
                if body:
                    self.lbl_body.setText(_(body))

            if self.btn_pause_resume:
                self._update_pause_resume_button_state()
            if self.btn_cancel:
                self.btn_cancel.setToolTip(_("Cancel"))
        except Exception:
            pass


class NotificationStack(QWidget):
    def __init__(self, bridge, theme, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.theme = theme
        self.setObjectName("notifStack")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignTop)
        self._card_layout = layout

        self.cards = {}
        self.hide()

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

    def add(self, notif: dict):
        desk = self.parentWidget()
        qs = getattr(desk, "quick_settings", None) if desk else None
        qs_open = qs is not None and qs.isVisible() and not getattr(getattr(qs, "animator", None), "is_closing", False)

        # 2: Check if notification is a setting change
        is_setting = bool(notif.get("is_setting_change", False))
        if not is_setting:
            app_name = str(notif.get("app_name", "")).strip().lower()
            icon_name = str(notif.get("icon", "")).strip().lower()
            if app_name in ("artan linux", "settings", "ayarlar", "system", "sistem"):
                if icon_name in ("wifi", "wifi_off", "bluetooth", "bluetooth_off", "moon", "sun",
                                 "zap", "battery", "battery_charging", "sliders", "display",
                                 "hotspot", "screen_mirror", "globe"):
                    is_setting = True

        # When quick settings is open, suppress setting change popup notifications
        # so they do not pop up over the quick settings flyout
        if qs_open and is_setting:
            return

        nid = notif.get("id")
        if nid is None:
            # Use small 31-bit id to avoid Signal(int) overflow (id() is 64-bit pointer)
            nid = id(notif) & 0x7FFFFFFF
            notif["id"] = nid
        else:
            # Mask any large nid to 31-bit safe range
            try:
                nid = int(nid) & 0x7FFFFFFF
                notif["id"] = nid
            except Exception:
                pass

        if nid in self.cards:
            self.remove(nid)

        card = NotificationCard(notif, self.theme, self)
        card.dismissed.connect(self.remove)
        self._card_layout.insertWidget(0, card)
        self.cards[nid] = card
        card.show()

        self._update_geometry()
        self.show()
        if qs_open:
            self.stackUnder(qs)
            qs.raise_()
        else:
            self.raise_()

    def update_progress(self, notif: dict):
        nid = notif.get("id")
        if nid is None:
            nid = id(notif) & 0x7FFFFFFF
            notif["id"] = nid
        else:
            try:
                nid = int(nid) & 0x7FFFFFFF
                notif["id"] = nid
            except Exception:
                pass

        if nid in self.cards and hasattr(self.cards[nid], "update_progress"):
            self.cards[nid].update_progress(notif)
            self._update_geometry()
        else:
            self.add(notif)

    def remove(self, nid):
        # Accept both int and object (masked to 31-bit)
        try:
            nid = int(nid) & 0x7FFFFFFF if isinstance(nid, int) else nid
        except Exception:
            pass
        card = self.cards.pop(nid, None)
        if card:
            self._card_layout.removeWidget(card)
            card.deleteLater()
        # Defer geometry update to avoid re-entrancy during signal emission
        try:
            self._update_geometry()
        except Exception as e:
            # Log but don't propagate OverflowError
            try:
                print(f"[NotificationStack] _update_geometry error: {e}")
            except Exception:
                pass
        if not self.cards:
            self.hide()

    def _update_geometry(self):
        if not self.cards:
            self.hide()
            return
        try:
            desk = self.parentWidget()
        except Exception as e:
            # Handle shiboken overflow / deleted parent
            try:
                print(f"[NotificationStack] parentWidget error: {e}")
            except Exception:
                pass
            return
        if not desk:
            return

        try:
            top_offset = 12
            if hasattr(desk, "top_panel") and desk.top_panel and desk.top_panel.isVisible():
                top_offset = desk.top_panel.geometry().bottom() + 10

            w = 380
            # Clamp desk width to int range
            try:
                dw = int(desk.width())
            except Exception:
                dw = 1920
            x = max(10, dw - w - 16)

            total_h = 0
            for card in self.cards.values():
                try:
                    card.adjustSize()
                    sh = int(card.sizeHint().height())
                    min_h = int(card.minimumSizeHint().height())
                    ch = int(card.height())
                except Exception:
                    sh = min_h = ch = 76
                card_h = max(sh, min_h, ch, 76)
                # Clamp to avoid overflow
                if card_h > 10000:
                    card_h = 200
                total_h += card_h
            total_h += max(0, len(self.cards) - 1) * int(self._card_layout.spacing())

            try:
                dh = int(desk.height())
            except Exception:
                dh = 1080
            max_avail_h = max(100, dh - top_offset - 16)
            if hasattr(desk, "bottom_panel") and desk.bottom_panel and desk.bottom_panel.isVisible():
                try:
                    max_avail_h -= int(desk.bottom_panel.height())
                except Exception:
                    pass
            elif hasattr(desk, "dock") and desk.dock and desk.dock.isVisible():
                try:
                    max_avail_h -= int(desk.dock.height())
                except Exception:
                    pass

            # Clamp heights to 32-bit safe range
            total_h = max(0, min(total_h, 10000))
            max_avail_h = max(100, min(max_avail_h, 10000))
            final_h = max(30, min(total_h, max_avail_h))
            # Ensure geometry values are within int32
            x = max(0, min(x, 10000))
            top_offset = max(0, min(top_offset, 10000))
            w = max(0, min(w, 10000))
            final_h = max(0, min(final_h, 10000))
            self.setGeometry(x, top_offset, w, final_h)
            qs = getattr(desk, "quick_settings", None) if desk else None
            qs_open = qs is not None and qs.isVisible() and not getattr(getattr(qs, "animator", None), "is_closing", False)
            if qs_open:
                self.stackUnder(qs)
                qs.raise_()
            else:
                self.raise_()
        except Exception as e:
            try:
                print(f"[NotificationStack] _update_geometry inner error: {e}")
            except Exception:
                pass

    def retranslate_ui(self):
        try:
            for card in self.cards.values():
                if hasattr(card, "retranslate_ui"):
                    card.retranslate_ui()
            self._update_geometry()
        except Exception:
            pass

