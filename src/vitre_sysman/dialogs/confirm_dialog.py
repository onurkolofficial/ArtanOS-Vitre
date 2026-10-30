# -*- coding: utf-8 -*-
"""
Vitre System Manager - Confirmation Dialogs
Modern, theme-reactive, frosted-glass acrylic confirmation dialogs for process termination,
application task ending, and background service lifecycle actions.
Built on native VitreDialog with centered card layout and specular highlight borders.
"""

from typing import Optional, Union

from PySide6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from src.vitre_shell.core.i18n import _
from src.vitre_ui import (
    VitreDialog, VitreButton, VitreCard, VitreBadge, SvgIconHelper
)


class SysmanConfirmDialog(VitreDialog):
    """
    Frosted-glass modal confirmation dialog for terminating processes or altering services.
    Features:
    - Frosted translucent acrylic card with centered placement
    - Vector iconography with status color coding (danger red / action blue)
    - Detailed entity metadata badge (PID, application ID, service status)
    - Fully accessible keyboard navigation (Enter confirms, Escape cancels)
    """

    def __init__(
        self,
        title: str,
        entity_name: str,
        message: str,
        action_text: str,
        details: str = "",
        icon_name: str = "window_close",
        icon_color: str = "#ef4444",
        danger: bool = True,
        parent: Optional[QWidget] = None,
        theme=None,
        **kwargs,
    ):
        super().__init__(
            title=title,
            icon_name=icon_name,
            parent=parent,
            modal=True,
            theme=theme,
            **kwargs,
        )

        self.entity_name = entity_name
        self.message = message
        self.action_text = action_text
        self.details = details
        self.icon_name = icon_name
        self.icon_color = icon_color
        self.danger = danger

        self.setMinimumWidth(400)
        self.setMaximumWidth(460)

        self._build_content()
        self.adjustSize()

    def _build_content(self):
        # 1. Entity Overview Card
        card = VitreCard(parent=self.content_widget, radius=10.0)
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(14, 12, 14, 12)
        card_layout.setSpacing(12)

        # Vector Icon Slot
        ic_lbl = QLabel(card)
        ic_lbl.setFixedSize(36, 36)
        ic_lbl.setAlignment(Qt.AlignCenter)
        ic_lbl.setPixmap(SvgIconHelper.pixmap(self.icon_name, self.icon_color, 24))
        card_layout.addWidget(ic_lbl)

        # Entity Title and Details
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)

        name_lbl = QLabel(self.entity_name, card)
        name_lbl.setFont(QFont("Inter", 12, QFont.Bold))
        info_layout.addWidget(name_lbl)

        if self.details:
            det_lbl = QLabel(self.details, card)
            det_lbl.setStyleSheet("color: rgba(148, 163, 184, 0.9); font-size: 11px;")
            info_layout.addWidget(det_lbl)

        card_layout.addLayout(info_layout, 1)
        self.content_layout.addWidget(card)

        # 2. Explanatory Warning Message
        msg_lbl = QLabel(self.message, self.content_widget)
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet("color: rgba(255, 255, 255, 0.85); font-size: 12.5px; margin: 4px 0;")
        self.content_layout.addWidget(msg_lbl)

        # 3. Action Buttons Row (Cancel + Action)
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(0, 10, 0, 0)
        btn_layout.setSpacing(10)
        btn_layout.addStretch(1)

        self.btn_cancel = VitreButton(
            _("Cancel"),
            variant="secondary",
            size="md",
            parent=self.content_widget
        )
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_cancel)

        self.btn_action = VitreButton(
            self.action_text,
            variant="danger" if self.danger else "primary",
            size="md",
            parent=self.content_widget
        )
        self.btn_action.clicked.connect(self.accept)
        self.btn_action.setDefault(True)
        self.btn_action.setFocus()
        btn_layout.addWidget(self.btn_action)

        self.content_layout.addLayout(btn_layout)

    # -------------------------------------------------------------------------
    # Convenience Static Factories
    # -------------------------------------------------------------------------

    @classmethod
    def confirm_end_task(
        cls,
        parent: Optional[QWidget],
        name: str,
        pid: int,
        app_id: Optional[str] = None,
    ) -> bool:
        """Prompts user to confirm terminating a running application task."""
        details = f"PID: {pid}"
        if app_id:
            details += f"  ·  {app_id}"

        msg = _("Are you sure you want to end this application task? Any unsaved changes in this application will be lost.")
        dlg = cls(
            title=_("End Task"),
            entity_name=name,
            message=msg,
            action_text=_("End Task"),
            details=details,
            icon_name="window_close",
            icon_color="#ef4444",
            danger=True,
            parent=parent,
        )
        return dlg.exec() == cls.Accepted

    @classmethod
    def confirm_end_process(
        cls,
        parent: Optional[QWidget],
        name: str,
        pid: int,
        user: str = "",
    ) -> bool:
        """Prompts user to confirm terminating an operating system process."""
        details = f"PID: {pid}"
        if user:
            details += f"  ·  {_('User')}: {user}"

        msg = _("Terminating this process may cause open applications or background system tasks to close unexpectedly.")
        dlg = cls(
            title=_("End Process"),
            entity_name=name,
            message=msg,
            action_text=_("End Process"),
            details=details,
            icon_name="window_close",
            icon_color="#ef4444",
            danger=True,
            parent=parent,
        )
        return dlg.exec() == cls.Accepted

    @classmethod
    def confirm_service_action(
        cls,
        parent: Optional[QWidget],
        service_name: str,
        action: str,  # "start", "stop", "restart"
    ) -> bool:
        """Prompts user to confirm starting, stopping, or restarting a system service."""
        action_titles = {
            "start": _("Start Service"),
            "stop": _("Stop Service"),
            "restart": _("Restart Service"),
        }
        action_buttons = {
            "start": _("Start"),
            "stop": _("Stop"),
            "restart": _("Restart"),
        }
        icons = {
            "start": ("play", "#10b981"),
            "stop": ("window_close", "#ef4444"),
            "restart": ("refresh", "#38bdf8"),
        }

        title = action_titles.get(action, _("Service Action"))
        btn_text = action_buttons.get(action, action.title())
        ic_name, ic_color = icons.get(action, ("settings", "#38bdf8"))
        is_danger = (action == "stop")

        if action == "stop":
            msg = _("Stopping this service may halt background daemon activities and affect running dependent components.")
        elif action == "restart":
            msg = _("Restarting this service will reload its background daemons and configurations.")
        else:
            msg = _("Do you want to initialize and start this background service?")

        dlg = cls(
            title=title,
            entity_name=service_name,
            message=msg,
            action_text=btn_text,
            details=_("System Service"),
            icon_name=ic_name,
            icon_color=ic_color,
            danger=is_danger,
            parent=parent,
        )
        return dlg.exec() == cls.Accepted


__all__ = ["SysmanConfirmDialog"]

