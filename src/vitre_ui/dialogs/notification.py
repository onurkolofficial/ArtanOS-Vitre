# -*- coding: utf-8 -*-
"""
Vitre UI - VitreNotificationCard, VitreNotificationItem, and VitreNotificationStack
Hardware-accelerated frosted glass desktop toast notifications and notification drawer items.
"""

from pathlib import Path
from typing import Optional, List, Dict, Any, Union

from PySide6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QFrame, QProgressBar, QApplication, QGraphicsDropShadowEffect
)
from PySide6.QtCore import (
    Qt, QTimer, QSize, Signal, QRect, QPoint, QEvent, QUrl
)
from PySide6.QtGui import (
    QPixmap, QIcon, QCursor, QPainter, QPainterPath, QColor, QFont, QFontMetrics,
    QPen, QBrush, QDesktopServices
)

from src.vitre_shell.core.i18n import _, get_language
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.theme import VitreTheme, VitrePalette
from src.vitre_ui.surfaces.base import VitreSurface
from src.vitre_ui.surfaces.card import VitreCard
from src.vitre_ui.controls.button import VitreButton


try:
    from src.vitre_shell.core.event_bus import bus
except Exception:
    bus = None


def _resolve_notification_colors(theme=None, palette=None):
    """
    Robustly resolves semantic text and accent colors for notifications.
    Guarantees that light mode never renders white text on light acrylic backgrounds,
    even if an old or un-refreshed theme object was supplied.
    """
    from src.vitre_ui.core.theme import VitreTheme
    pal = palette or VitreTheme.current()
    is_dark = pal.is_dark if pal else True
    if theme and hasattr(theme, "mode"):
        is_dark = (str(theme.mode).lower() != "light")

    if is_dark:
        text_pri = getattr(theme, "text", None) or getattr(pal, "text_primary", "#ffffff")
        text_sec = getattr(theme, "text_secondary", None) or getattr(pal, "text_secondary", "#94a3b8")
        text_muted = getattr(theme, "text_muted", None) or getattr(pal, "text_muted", "#64748b")
        accent = getattr(theme, "accent", None) or getattr(pal, "accent", "#38bdf8")
        border = getattr(theme, "border", None) or getattr(pal, "border", "rgba(255, 255, 255, 0.12)")
    else:
        # In LIGHT theme, text must NEVER be white (#ffffff)
        raw_pri = getattr(theme, "text", None)
        if raw_pri and str(raw_pri).lower() in ("#ffffff", "#fff", "white", "rgb(255,255,255)", "rgba(255, 255, 255, 0.95)"):
            text_pri = getattr(pal, "text_primary", "#0f172a")
        else:
            text_pri = raw_pri or getattr(pal, "text_primary", "#0f172a")

        raw_sec = getattr(theme, "text_secondary", None)
        if raw_sec and str(raw_sec).lower() in ("#94a3b8", "rgba(255, 255, 255, 0.7)"):
            text_sec = getattr(pal, "text_secondary", "#475569")
        else:
            text_sec = raw_sec or getattr(pal, "text_secondary", "#475569")

        text_muted = getattr(theme, "text_muted", None) or getattr(pal, "text_muted", "#64748b")
        accent = getattr(theme, "accent", None) or getattr(pal, "accent", "#0284c7")
        border = getattr(theme, "border", None) or getattr(pal, "border", "rgba(0, 0, 0, 0.10)")

    return text_pri, text_sec, text_muted, accent, border, is_dark


def _parse_actions(raw) -> List[tuple]:
    """Normalizes D-Bus [key, label, ...] and dict action lists."""
    if not raw:
        return []
    actions: List[tuple] = []
    try:
        if isinstance(raw, (list, tuple)) and all(isinstance(x, str) for x in raw):
            for i in range(0, len(raw) - 1, 2):
                actions.append((raw[i], raw[i + 1]))
        else:
            for item in raw:
                if isinstance(item, dict):
                    key = item.get("key") or item.get("id") or ""
                    label = item.get("label") or item.get("title") or key
                    if key:
                        actions.append((str(key), str(label)))
                elif isinstance(item, (list, tuple)) and len(item) >= 2:
                    actions.append((str(item[0]), str(item[1])))
    except Exception:
        return []
    return actions


def open_notification_target(notif: dict) -> bool:
    """Routes a notification click to its file, mail, app or action target."""
    if not isinstance(notif, dict):
        return False

    file_path = notif.get("file_path")
    if file_path:
        p = Path(str(file_path))
        if p.exists():
            try:
                if QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.resolve()))):
                    return True
            except Exception:
                pass

    mail_id = notif.get("mail_id")
    if mail_id and bus:
        try:
            bus.emit("mail_notification_open", notif)
            return True
        except Exception:
            pass

    app_id = (
        notif.get("app_id")
        or notif.get("desktop_entry")
        or notif.get("desktop-entry")
        or ""
    )
    if app_id and bus:
        try:
            bus.emit("open_app_requested", str(app_id))
            return True
        except Exception:
            pass

    if bus:
        try:
            bus.emit("notification_clicked", notif)
        except Exception:
            pass
    return False


class VitreNotificationCard(VitreSurface):
    """
    Modern frosted-glass desktop toast notification card.
    Features:
    - Real-time acrylic blur crop, subtle noise grain, and specular glass border
    - Fixed 380px width with 14px rounded corners and soft drop shadow
    - Left icon badge (38x38px) with tinted frosted backdrop
    - Header with app name and relative time indicator
    - Rich body and action buttons
    - Full progress notification support: file transfer bar, percentage, pause/resume, and cancel
    - Auto-dismiss countdown timer with hover pause
    - Live theme and locale responsiveness
    """
    dismissed = Signal(object)

    def __init__(self, notif: dict, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(theme=theme, radius=14.0, parent=parent, id=id or kwargs.pop("id", None))
        self.notif = notif or {}
        # 1 = expired, 2 = dismissed by user, 3 = closed by CloseNotification.
        self.dismiss_reason = 2
        self.setObjectName("vitreNotifCard")
        self.setFixedWidth(380)

        # Drop shadow effect
        try:
            shadow = QGraphicsDropShadowEffect(self)
            shadow.setBlurRadius(22)
            shadow.setColor(QColor(0, 0, 0, 120))
            shadow.setOffset(0, 4)
            self.setGraphicsEffect(shadow)
        except Exception:
            pass

        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(12)

        text_pri, text_sec, text_muted, accent_col, border_col, is_dark = _resolve_notification_colors(self.theme, getattr(self, "_palette", None))

        # 1. Left Icon Badge (38x38)
        icon_name = self.notif.get("icon", "bell")
        if icon_name == "preferences-system-notifications":
            icon_name = "bell"

        self.icon_badge = QLabel(self)
        self.icon_badge.setFixedSize(38, 38)
        self.icon_badge.setAlignment(Qt.AlignCenter)

        badge_bg = getattr(self.theme, "banner_bg", "rgba(59, 130, 246, 0.15)") if self.theme else "rgba(59, 130, 246, 0.15)"
        badge_border = getattr(self.theme, "banner_border", "rgba(59, 130, 246, 0.30)") if self.theme else "rgba(59, 130, 246, 0.30)"
        self.icon_badge.setStyleSheet(f"""
            QLabel {{
                background: {badge_bg};
                border: 1px solid {badge_border};
                border-radius: 10px;
            }}
        """)

        pm = SvgIconHelper.pixmap(icon_name, accent_col, 20)
        if pm and not pm.isNull():
            self.icon_badge.setPixmap(pm)
        else:
            self.icon_badge.setText("🔔")
        root_layout.addWidget(self.icon_badge, 0, Qt.AlignTop)

        # 2. Right Content Column
        content_layout = QVBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(4)

        # Top row: app_name · time_str ... [Action Buttons / Close ✕]
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        app_name = _(self.notif.get("app_name", "ArtanOS")) if self.notif.get("app_name") else _("ArtanOS")
        time_str = self.notif.get("time_str", "")
        if time_str in ("Just now", "Şimdi", ""):
            time_str = _("Just now")
        top_text = f"{app_name}" + (f"  ·  {time_str}" if time_str else "")
        self.lbl_top = QLabel(top_text, self)
        self.lbl_top.setStyleSheet(f"color: {text_sec}; font-size: 11px; font-weight: 600; background: transparent;")
        top_row.addWidget(self.lbl_top)
        top_row.addStretch(1)

        self.nid = self.notif.get("id", -1)
        self.is_progress = bool(self.notif.get("is_progress", False))
        self.is_paused = bool(self.notif.get("is_paused", False))

        if self.is_progress:
            # Inline action controls for progress cards (Pause/Resume + Cancel)
            self.actions_container = QWidget(self)
            self.actions_container.setStyleSheet("background: transparent;")
            act_layout = QHBoxLayout(self.actions_container)
            act_layout.setContentsMargins(0, 0, 0, 0)
            act_layout.setSpacing(4)

            self.btn_pause_resume = QPushButton(self.actions_container)
            self.btn_pause_resume.setFixedSize(22, 22)
            self.btn_pause_resume.setCursor(QCursor(Qt.PointingHandCursor))
            self.btn_pause_resume.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 6px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background: rgba(56, 189, 248, 0.25);
                    border-color: #38bdf8;
                }
                QPushButton:pressed {
                    background: rgba(56, 189, 248, 0.40);
                }
            """)
            self._update_pause_resume_button_state()
            self.btn_pause_resume.clicked.connect(self._on_pause_resume_clicked)
            act_layout.addWidget(self.btn_pause_resume)

            self.btn_cancel = QPushButton(self.actions_container)
            self.btn_cancel.setFixedSize(22, 22)
            self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
            self.btn_cancel.setIcon(SvgIconHelper.icon("window_close", text_muted, 11))
            self.btn_cancel.setIconSize(QSize(11, 11))
            self.btn_cancel.setToolTip(_("Cancel"))
            self.btn_cancel.setStyleSheet("""
                QPushButton {
                    background: rgba(255, 255, 255, 0.08);
                    border: 1px solid rgba(255, 255, 255, 0.14);
                    border-radius: 6px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background: rgba(239, 68, 68, 0.85);
                    border-color: #ef4444;
                }
                QPushButton:pressed {
                    background: #dc2626;
                }
            """)
            self.btn_cancel.clicked.connect(self._on_cancel_clicked)
            act_layout.addWidget(self.btn_cancel)

            top_row.addWidget(self.actions_container)
            self.btn_close = None
        else:
            self.btn_pause_resume = None
            self.btn_cancel = None
            self.actions_container = None
            self.btn_close = QPushButton("✕", self)
            self.btn_close.setFixedSize(18, 18)
            self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
            self.btn_close.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    color: {text_muted};
                    font-size: 11px;
                    font-weight: bold;
                    border-radius: 9px;
                }}
                QPushButton:hover {{
                    background: rgba(255, 255, 255, 0.15);
                    color: {text_pri};
                }}
            """)
            self.btn_close.clicked.connect(lambda: self._dismiss(2))
            top_row.addWidget(self.btn_close)

        content_layout.addLayout(top_row)

        # Summary title
        summary = _(self.notif.get("summary", "")) if self.notif.get("summary") else ""
        self.lbl_summary = QLabel(summary, self)
        self.lbl_summary.setStyleSheet(f"color: {text_pri}; font-size: 13px; font-weight: 700; background: transparent;")
        self.lbl_summary.setWordWrap(True)
        content_layout.addWidget(self.lbl_summary)

        # Progress elements or regular body
        if self.is_progress:
            cur_file = self.notif.get("current_file", "")
            self.lbl_current_file = QLabel(self)
            self.lbl_current_file.setStyleSheet(f"color: {text_pri}; font-size: 11.5px; font-weight: 600; background: transparent;")
            self._set_current_file_text(cur_file)
            content_layout.addWidget(self.lbl_current_file)

            target_path = self.notif.get("target_path", "")
            self.lbl_target_path = QLabel(self)
            self.lbl_target_path.setStyleSheet(f"color: {text_sec}; font-size: 10.5px; background: transparent;")
            self._set_target_path_text(target_path)
            content_layout.addWidget(self.lbl_target_path)

            prog_row = QHBoxLayout()
            prog_row.setContentsMargins(0, 4, 0, 2)
            prog_row.setSpacing(8)

            self.progress_bar = QProgressBar(self)
            self.progress_bar.setRange(0, 100)
            initial_pct = max(0, min(100, int(self.notif.get("percent", 0))))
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

            self.lbl_percent = QLabel(f"{initial_pct}%", self)
            self.lbl_percent.setStyleSheet(f"color: {accent_col}; font-size: 11px; font-weight: 700; background: transparent; min-width: 32px;")
            self.lbl_percent.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            prog_row.addWidget(self.lbl_percent, 0)

            content_layout.addLayout(prog_row)
            self.lbl_body = None
        else:
            body = self.notif.get("body", "")
            if body:
                self.lbl_body = QLabel(_(body), self)
                self.lbl_body.setStyleSheet(f"color: {text_sec}; font-size: 11.5px; background: transparent;")
                self.lbl_body.setWordWrap(True)
                content_layout.addWidget(self.lbl_body)
            else:
                self.lbl_body = None
            self.lbl_current_file = None
            self.lbl_target_path = None
            self.progress_bar = None
            self.lbl_percent = None

        # Generic action buttons (D-Bus actions or app-provided actions).
        self.actions = _parse_actions(self.notif.get("actions"))
        self.action_buttons = []
        if self.actions and not self.is_progress:
            act_row = QHBoxLayout()
            act_row.setContentsMargins(0, 4, 0, 0)
            act_row.setSpacing(6)
            for key, label in self.actions[:3]:
                btn = QPushButton(label, self)
                btn.setCursor(QCursor(Qt.PointingHandCursor))
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: rgba(56, 189, 248, 0.12);
                        color: {accent_col};
                        border: 1px solid rgba(56, 189, 248, 0.30);
                        border-radius: 6px;
                        padding: 3px 10px;
                        font-size: 11px;
                        font-weight: 600;
                    }}
                    QPushButton:hover {{
                        background: rgba(56, 189, 248, 0.24);
                        color: {text_pri};
                    }}
                """)
                btn.clicked.connect(
                    lambda checked=False, k=key: self._invoke_action(k)
                )
                act_row.addWidget(btn)
                self.action_buttons.append(btn)
            act_row.addStretch(1)
            content_layout.addLayout(act_row)

        root_layout.addLayout(content_layout, 1)

        # Auto-dismiss timer (default 10000ms, paused on hover)
        timeout = self.notif.get("timeout_ms", 10000)
        self._timer = None
        try:
            timeout = max(0, min(2147483647, int(timeout)))
        except Exception:
            timeout = 10000

        try:
            self.nid = int(self.nid) & 0x7FFFFFFF if isinstance(self.nid, int) else self.nid
        except Exception:
            pass

        if not self.is_progress and timeout and self.notif.get("urgency", 1) < 2:
            self._timer = QTimer(self)
            self._timer.setSingleShot(True)
            self._timer.timeout.connect(lambda: self._dismiss(1))
            self._timer.start(timeout)

        try:
            if bus:
                bus.subscribe("theme_changed", self.update_theme)
        except Exception:
            pass

        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_vitre_theme_changed)
        except Exception:
            pass

    def _on_vitre_theme_changed(self, pal):
        self.update_theme()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        text_pri, text_sec, text_muted, accent_col, border_col, is_dark = _resolve_notification_colors(self.theme, getattr(self, "_palette", None))

        if hasattr(self, "lbl_top") and self.lbl_top:
            self.lbl_top.setStyleSheet(f"color: {text_sec}; font-size: 11px; font-weight: 600; background: transparent;")

        if hasattr(self, "lbl_summary") and self.lbl_summary:
            self.lbl_summary.setStyleSheet(f"color: {text_pri}; font-size: 13px; font-weight: 700; background: transparent;")

        if hasattr(self, "lbl_body") and self.lbl_body:
            self.lbl_body.setStyleSheet(f"color: {text_sec}; font-size: 11.5px; background: transparent;")

        if hasattr(self, "lbl_current_file") and self.lbl_current_file:
            self.lbl_current_file.setStyleSheet(f"color: {text_pri}; font-size: 11.5px; font-weight: 600; background: transparent;")

        if hasattr(self, "lbl_target_path") and self.lbl_target_path:
            self.lbl_target_path.setStyleSheet(f"color: {text_sec}; font-size: 10.5px; background: transparent;")

        if hasattr(self, "lbl_percent") and self.lbl_percent:
            self.lbl_percent.setStyleSheet(f"color: {accent_col}; font-size: 11px; font-weight: 700; background: transparent; min-width: 32px;")

        if hasattr(self, "btn_close") and self.btn_close:
            hover_bg = "rgba(255, 255, 255, 0.18)" if is_dark else "rgba(0, 0, 0, 0.08)"
            self.btn_close.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    color: {text_muted};
                    font-size: 11px;
                    font-weight: bold;
                    border-radius: 9px;
                }}
                QPushButton:hover {{
                    background: {hover_bg};
                    color: {text_pri};
                }}
            """)

        if hasattr(self, "btn_cancel") and self.btn_cancel:
            self.btn_cancel.setIcon(SvgIconHelper.icon("window_close", text_muted, 11))

        if hasattr(self, "btn_pause_resume") and self.btn_pause_resume:
            self._update_pause_resume_button_state()

        if hasattr(self, "icon_badge") and self.icon_badge:
            badge_bg = getattr(self.theme, "banner_bg", "rgba(59, 130, 246, 0.15)") if self.theme else "rgba(59, 130, 246, 0.15)"
            badge_border = getattr(self.theme, "banner_border", "rgba(59, 130, 246, 0.30)") if self.theme else "rgba(59, 130, 246, 0.30)"
            self.icon_badge.setStyleSheet(f"""
                QLabel {{
                    background: {badge_bg};
                    border: 1px solid {badge_border};
                    border-radius: 10px;
                }}
            """)
            icon_name = self.notif.get("icon", "bell")
            if icon_name == "preferences-system-notifications":
                icon_name = "bell"
            pm = SvgIconHelper.pixmap(icon_name, accent_col, 20)
            if pm and not pm.isNull():
                self.icon_badge.setPixmap(pm)

        try:
            super().update_theme(new_theme)
        except Exception:
            pass
        self.update()

    def _update_pause_resume_button_state(self):
        if not self.btn_pause_resume:
            return
        if self.is_paused:
            self.btn_pause_resume.setIcon(SvgIconHelper.icon("play", "#38bdf8", 11))
            self.btn_pause_resume.setIconSize(QSize(11, 11))
            self.btn_pause_resume.setToolTip(_("Resume"))
        else:
            sec_col = getattr(self.theme, "text_secondary", "#94a3b8") if self.theme else "#94a3b8"
            self.btn_pause_resume.setIcon(SvgIconHelper.icon("pause", sec_col, 11))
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
            accent_col = getattr(self.theme, "accent", "#38bdf8") if self.theme else "#38bdf8"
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
            self._timer.start(3000)  # 3s grace period after hover
        super().leaveEvent(event)

    def _dismiss(self, reason: int = 2):
        self.dismiss_reason = int(reason)
        self.dismissed.emit(self.nid)

    def _invoke_action(self, action_key: str):
        """Runs an action button and notifies D-Bus clients/listeners."""
        if bus:
            try:
                bus.emit("notification_action_invoked", {
                    "id": self.nid,
                    "action": action_key,
                    "notif": self.notif,
                })
            except Exception:
                pass

        if action_key in ("default", "0"):
            open_notification_target(self.notif)
        elif action_key not in ("", None):
            # Application-defined actions are handled by whoever owns the
            # notification; if nobody does, still fall back to the target.
            pass

        self._dismiss(2)

    def mousePressEvent(self, event):
        if not self.is_progress and event.button() == Qt.LeftButton:
            default_action = "default" if any(
                key in ("default", "0") for key, _label in self.actions
            ) else ""
            if default_action:
                self._invoke_action(default_action)
            else:
                open_notification_target(self.notif)
                self._dismiss(2)
        super().mousePressEvent(event)

    def retranslate_ui(self):
        try:
            app_name = _(self.notif.get("app_name", "ArtanOS")) if self.notif.get("app_name") else _("ArtanOS")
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


class VitreNotificationItem(VitreCard):
    """
    Frosted glass notification card for the Notification Center drawer / flyout.
    Features:
    - 36x36px app / category gradient badge
    - Dynamic SVG icon resolution
    - Title, body, timestamp, and dismiss button
    - Smooth hover highlight and click handling
    """
    dismissed = Signal()

    def __init__(self, notif: dict, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent=parent, hoverable=True, radius=10.0, theme=theme, id=id or kwargs.pop("id", None))
        self.notif = notif or {}
        self.setObjectName("vitreNotifCardItem")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # 36x36px Gradient Badge Icon
        self.icon_box = QLabel(self)
        self.icon_box.setFixedSize(36, 36)
        self.icon_box.setAlignment(Qt.AlignCenter)
        grad = getattr(self.theme, 'accent_gradient', 'qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5)') if self.theme else 'qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2563eb, stop:1 #4f46e5)'
        self.icon_box.setStyleSheet(f"""
            background: {grad};
            border-radius: 8px;
        """)

        # Resolve icon dynamically from notif icon or keywords
        raw_icon = self._resolve_icon(self.notif)
        pm = SvgIconHelper.pixmap(raw_icon, "#ffffff", 20, fixed=True)
        if pm and not pm.isNull():
            self.icon_box.setPixmap(pm)
        else:
            self.icon_box.setText("🔔")
        layout.addWidget(self.icon_box, 0, Qt.AlignTop)

        text_pri, text_sec, text_muted, accent_col, border_col, is_dark = _resolve_notification_colors(self.theme, getattr(self, "_palette", None))

        # Text Content Column
        txt_box = QVBoxLayout()
        txt_box.setSpacing(2)

        hdr_row = QHBoxLayout()
        summary_raw = self.notif.get("summary", "")
        summary_txt = _(summary_raw) if summary_raw else _("Notification")

        self.lbl_title = QLabel(summary_txt, self)
        self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 12.5px; color: {text_pri}; background: transparent;")
        hdr_row.addWidget(self.lbl_title)
        hdr_row.addStretch(1)

        self.btn_close = QPushButton("✕", self)
        self.btn_close.setFixedSize(16, 16)
        self.btn_close.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_close.setStyleSheet(f"background: transparent; border: none; color: {text_sec}; font-size: 11px;")
        self.btn_close.clicked.connect(self.dismissed)
        hdr_row.addWidget(self.btn_close)
        txt_box.addLayout(hdr_row)

        body_raw = self.notif.get("body", "")
        self.lbl_body = QLabel(_(body_raw) if body_raw else "", self)
        self.lbl_body.setWordWrap(True)
        self.lbl_body.setStyleSheet(f"font-size: 11px; color: {text_sec}; background: transparent;")
        txt_box.addWidget(self.lbl_body)

        time_raw = self.notif.get("time_str", "")
        if not time_raw or time_raw in ("Just now", "Şimdi"):
            time_txt = _("Just now")
        else:
            time_txt = time_raw
        self.lbl_time = QLabel(time_txt, self)
        self.lbl_time.setStyleSheet(f"font-size: 10px; color: {text_muted}; margin-top: 2px; background: transparent;")
        txt_box.addWidget(self.lbl_time)

        layout.addLayout(txt_box, 1)

        try:
            if bus:
                bus.subscribe("theme_changed", self.update_theme)
        except Exception:
            pass

        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_vitre_theme_changed)
        except Exception:
            pass

    def _on_vitre_theme_changed(self, pal):
        self.update_theme()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        text_pri, text_sec, text_muted, accent_col, border_col, is_dark = _resolve_notification_colors(self.theme, getattr(self, "_palette", None))

        if hasattr(self, "lbl_title") and self.lbl_title:
            self.lbl_title.setStyleSheet(f"font-weight: 700; font-size: 12.5px; color: {text_pri}; background: transparent;")

        if hasattr(self, "lbl_body") and self.lbl_body:
            self.lbl_body.setStyleSheet(f"font-size: 11px; color: {text_sec}; background: transparent;")

        if hasattr(self, "lbl_time") and self.lbl_time:
            self.lbl_time.setStyleSheet(f"font-size: 10px; color: {text_muted}; margin-top: 2px; background: transparent;")

        if hasattr(self, "btn_close") and self.btn_close:
            self.btn_close.setStyleSheet(f"background: transparent; border: none; color: {text_sec}; font-size: 11px;")

        try:
            super().update_theme(new_theme)
        except Exception:
            pass
        self.update()

    @staticmethod
    def _resolve_icon(notif: dict) -> str:
        raw_icon = str(notif.get("icon", "")).strip()
        if not raw_icon or raw_icon == "preferences-system-notifications":
            summary_lower = str(notif.get("summary", "")).lower()
            app_lower = str(notif.get("app_name", "")).lower()
            if "artan" in app_lower or "artan" in summary_lower or "1.0" in summary_lower:
                return "artan"
            elif "store" in app_lower or "mağaza" in summary_lower or "store" in summary_lower:
                return "store"
            elif "panel" in summary_lower:
                return "layout"
            elif "ayar" in summary_lower or "setting" in summary_lower:
                return "settings"
            elif "wifi" in summary_lower or "ağ" in summary_lower or "network" in summary_lower:
                return "wifi"
            elif "bluetooth" in summary_lower:
                return "bluetooth"
            elif "pil" in summary_lower or "battery" in summary_lower:
                return "battery"
            elif "ses" in summary_lower or "volume" in summary_lower:
                return "volume_high"
            elif "terminal" in summary_lower or "terminal" in app_lower:
                return "terminal"
            else:
                return "bell"
        return raw_icon

    def retranslate_ui(self):
        try:
            summary_raw = self.notif.get("summary", "")
            self.lbl_title.setText(_(summary_raw) if summary_raw else _("Notification"))
            body_raw = self.notif.get("body", "")
            self.lbl_body.setText(_(body_raw) if body_raw else "")
            time_raw = self.notif.get("time_str", "")
            if not time_raw or time_raw in ("Just now", "Şimdi"):
                self.lbl_time.setText(_("Just now"))
            else:
                self.lbl_time.setText(time_raw)
        except Exception:
            pass

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            open_notification_target(self.notif)
        super().mousePressEvent(event)


class VitreNotificationStack(QWidget, VitreElementMixin):
    """
    Floating responsive container for toast notifications positioned on the desktop.
    """
    def __init__(self, bridge=None, theme=None, parent: Optional[QWidget] = None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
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

        self.cards: Dict[Any, VitreNotificationCard] = {}
        self.hide()

        try:
            from src.vitre_locales import subscribe as vl_subscribe
            vl_subscribe(self.retranslate_ui)
        except Exception:
            pass

        try:
            if bus:
                bus.subscribe("theme_changed", self.update_theme)
        except Exception:
            pass

        try:
            from src.vitre_ui.core.theme import VitreTheme
            VitreTheme.subscribe(self._on_vitre_theme_changed)
        except Exception:
            pass

    def _on_vitre_theme_changed(self, pal):
        self.update_theme()

    def update_theme(self, new_theme=None):
        if new_theme is not None and not isinstance(new_theme, str):
            self.theme = new_theme
        elif self.parentWidget() and hasattr(self.parentWidget(), "theme"):
            self.theme = self.parentWidget().theme

        for card in list(self.cards.values()):
            if hasattr(card, "update_theme"):
                card.update_theme(self.theme)
        self.update()

    def add(self, notif: dict):
        desk = self.parentWidget()
        if desk and hasattr(desk, "theme") and desk.theme:
            self.theme = desk.theme

        qs = getattr(desk, "quick_settings", None) if desk else None
        qs_open = qs is not None and qs.isVisible() and not getattr(getattr(qs, "animator", None), "is_closing", False)

        # Check if notification is a setting change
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
        if qs_open and is_setting:
            return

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

        if nid in self.cards:
            # Replacing an existing toast: keep the service entry (replaces_id)
            # and only swap the card.
            self.remove(nid, sync_service=False)
        else:
            # Respect notifications.maxVisible; drop the oldest toast first.
            try:
                from src.vitre_shell.core.config import config
                max_visible = int(config.get("notifications.maxVisible", 4) or 4)
            except Exception:
                max_visible = 4
            if max_visible > 0:
                while len(self.cards) >= max_visible:
                    oldest = next(iter(self.cards), None)
                    if oldest is None:
                        break
                    self.remove(oldest)

        card = VitreNotificationCard(notif, theme=self.theme, parent=self)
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

    def remove(self, nid, sync_service: bool = True):
        try:
            nid = int(nid) & 0x7FFFFFFF if isinstance(nid, int) else nid
        except Exception:
            pass
        card = self.cards.pop(nid, None)
        if card:
            reason = getattr(card, "dismiss_reason", 2)
            self._card_layout.removeWidget(card)
            card.deleteLater()
            # Keep the service's active queue/history in sync when a toast is
            # closed or expires. notify_ui=False avoids a dismiss feedback loop.
            if sync_service:
                try:
                    from src.vitre_shell.services.notifications import notification_service
                    notification_service.dismiss(nid, reason=reason, notify_ui=False)
                except Exception:
                    pass
        try:
            self._update_geometry()
        except Exception:
            pass
        if not self.cards:
            self.hide()

    def clear(self):
        """Dismisses and clears all active toast notifications."""
        for nid in list(self.cards.keys()):
            self.remove(nid)

    def _update_geometry(self):
        if not self.cards:
            self.hide()
            return
        desk = self.parentWidget()
        if not desk:
            return

        try:
            top_offset = 12
            if hasattr(desk, "top_panel") and desk.top_panel and desk.top_panel.isVisible():
                top_offset += desk.top_panel.height() + 8

            bottom_offset = 12
            if hasattr(desk, "bottom_panel") and desk.bottom_panel and desk.bottom_panel.isVisible():
                bottom_offset += desk.bottom_panel.height() + 8

            total_h = 0
            for card in self.cards.values():
                total_h += card.sizeHint().height() + 10

            try:
                from src.vitre_shell.core.config import config
                position = str(config.get("notifications.position", "top-right")).lower()
            except Exception:
                position = "top-right"

            w = 380
            margin = 16
            if "left" in position:
                x = margin
            elif "center" in position:
                x = max(margin, (desk.width() - w) // 2)
            else:
                x = desk.width() - w - margin

            if "bottom" in position:
                y = desk.height() - bottom_offset - total_h
            else:
                y = top_offset

            y = max(10, min(max(10, desk.height() - total_h - 10), y))
            self.setGeometry(x, y, w, total_h)
        except Exception:
            pass

    def retranslate_ui(self):
        for card in self.cards.values():
            if hasattr(card, "retranslate_ui"):
                card.retranslate_ui()


# Aliases for 100% backward compatibility
VitreNotification = VitreNotificationCard
NotificationCard = VitreNotificationCard
NotifCardItem = VitreNotificationItem
NotificationStack = VitreNotificationStack

__all__ = [
    "VitreNotificationCard",
    "VitreNotificationItem",
    "VitreNotificationStack",
    "VitreNotification",
    "NotificationCard",
    "NotifCardItem",
    "NotificationStack",
]
