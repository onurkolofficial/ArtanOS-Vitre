"""
VitreAlert — Modal alert / confirm dialog.
VitreSurface tabanlı, ortada konumlanır, frosted.
"""

from PySide6.QtWidgets import QLabel, QPushButton, QFrame
from PySide6.QtCore import Qt, Signal, QPoint, QEvent
from PySide6.QtGui import QMouseEvent, QCursor
from src.vitre_ui.surfaces.base import VitreSurface
from src.vitre_ui.surfaces.layout import VitreRow, VitreColumn
from src.vitre_ui.core.animation import WidgetAnimator
from src.vitre_shell.core.i18n import _


class VitreAlert(VitreSurface):
    accepted = Signal()
    rejected = Signal()

    @staticmethod
    def _find_parent_container(widget):
        """Walks up to the hosting VitreWindowContainer, if any."""
        curr = widget
        while curr is not None:
            try:
                from src.vitre_shell.window_manager.container import VitreWindowContainer
                if isinstance(curr, VitreWindowContainer):
                    return curr
            except Exception:
                pass
            try:
                curr = curr.parentWidget()
            except Exception:
                return None
        return None

    def __init__(self, theme=None, title: str = "", message: str = "", parent=None,
                 movable: bool = False, container=None, id=None, **kwargs):
        # Fallback theme from parent or system config if not provided
        if theme is None and parent is not None:
            theme = getattr(parent, "theme", None)
            if theme is None:
                p_win = parent.window() if hasattr(parent, "window") else None
                theme = getattr(p_win, "theme", None)
        if theme is None:
            try:
                from src.vitre_shell.core.theme import Theme
                from src.vitre_shell.core.config import config
                theme = Theme(config)
            except Exception:
                pass

        # NOTE: classmethods resolve parent to the dialog or desktop shell before calling
        # here, so they hand the discovered container over explicitly.
        self._parent_container = container if container is not None else self._find_parent_container(parent)
        super().__init__(theme=theme, parent=parent, id=id, **kwargs)
        if not self._id:
            self.setObjectName("vitreAlert")
        self.setFixedSize(380, 160)
        self.animator = WidgetAnimator(self)

        # Drag state (only active when movable=True, e.g. System Manager alerts;
        # Settings alerts stay fixed at their centered position).
        self._movable = bool(movable)
        self._dragging = False
        self._drag_offset = QPoint()

        self.hide()

        root = VitreColumn(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        title_col = theme.text if theme and hasattr(theme, "text") else "#ffffff"
        msg_col = theme.text_secondary if theme and hasattr(theme, "text_secondary") else "#94a3b8"

        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet(f"font-weight:700; font-size:14px; color:{title_col}; background: transparent;")
        root.addWidget(self.lbl_title)

        self.lbl_msg = QLabel(message)
        self.lbl_msg.setWordWrap(True)
        self.lbl_msg.setStyleSheet(f"color:{msg_col}; font-size:12px; background: transparent;")
        root.addWidget(self.lbl_msg)

        root.addStretch(1)

        btn_row = VitreRow()
        btn_row.addStretch(1)

        card_bg = getattr(theme, "card_bg", "rgba(255, 255, 255, 0.08)") if theme else "rgba(255, 255, 255, 0.08)"
        card_border = getattr(theme, "card_border", "rgba(255, 255, 255, 0.15)") if theme else "rgba(255, 255, 255, 0.15)"
        hover_bg = getattr(theme, "hover_bg", "rgba(255, 255, 255, 0.14)") if theme else "rgba(255, 255, 255, 0.14)"
        accent_col = getattr(theme, "accent", "#38bdf8") if theme else "#38bdf8"

        self.btn_cancel = QPushButton(_("Cancel"))
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.setFixedHeight(30)
        self.btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {card_bg};
                color: {title_col};
                border: 1px solid {card_border};
                border-radius: 6px;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background: {hover_bg};
            }}
        """)
        self.btn_cancel.clicked.connect(self._on_reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_ok = QPushButton(_("OK"))
        self.btn_ok.setObjectName("alertOkBtn")
        self.btn_ok.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_ok.setFixedHeight(30)
        self.btn_ok.setStyleSheet(f"""
            QPushButton {{
                background: {accent_col};
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 0 16px;
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                filter: brightness(1.1);
            }}
        """)
        self.btn_ok.clicked.connect(self._on_accept)
        btn_row.addWidget(self.btn_ok)
        root.addLayout(btn_row)

        # Register with the hosting app window so the alert is kept on top
        # whenever the app is focused (see VitreWindowContainer._raise_child_dialogs).
        # Destroyed alerts unregister automatically via the container hook.
        try:
            if self._parent_container is not None and hasattr(self._parent_container, "register_child_dialog"):
                self._parent_container.register_child_dialog(self, is_modal=True)
        except Exception:
            pass

        # Drag handles (title + message labels forward to the frame handlers).
        try:
            self.lbl_title.installEventFilter(self)
            self.lbl_msg.installEventFilter(self)
            if self._movable:
                self.lbl_title.setCursor(QCursor(Qt.OpenHandCursor))
                self.lbl_msg.setCursor(QCursor(Qt.OpenHandCursor))
        except Exception:
            pass

    def setMovable(self, movable: bool):
        """Enables/disables dragging (fixed alerts stay at show_centered position)."""
        self._movable = bool(movable)
        try:
            cur = QCursor(Qt.OpenHandCursor if self._movable else Qt.ArrowCursor)
            self.lbl_title.setCursor(cur)
            self.lbl_msg.setCursor(cur)
        except Exception:
            pass

    def isMovable(self) -> bool:
        return bool(getattr(self, "_movable", False))

    def _drag_allowed(self) -> bool:
        try:
            if not self.isMovable():
                return False
            anim = getattr(self, "animator", None)
            if anim is not None and (anim.is_opening or anim.is_closing):
                return False
            return True
        except Exception:
            return False

    def _begin_drag(self, global_pos: QPoint):
        if not self._drag_allowed():
            return
        self._dragging = True
        try:
            self._drag_offset = global_pos - self.pos()
            self.grabMouse()
            self.lbl_title.setCursor(QCursor(Qt.ClosedHandCursor))
            self.lbl_msg.setCursor(QCursor(Qt.ClosedHandCursor))
        except Exception:
            pass

    def _update_drag(self, global_pos: QPoint):
        if not getattr(self, "_dragging", False):
            return
        try:
            new_pos = global_pos - self._drag_offset
            p = self.parentWidget()
            if p is not None:
                new_x = max(0, min(new_pos.x(), max(0, p.width() - self.width())))
                new_y = max(0, min(new_pos.y(), max(0, p.height() - self.height())))
                self.move(new_x, new_y)
            else:
                self.move(new_pos)
        except Exception:
            pass

    def _end_drag(self):
        if not getattr(self, "_dragging", False):
            return
        self._dragging = False
        try:
            self.releaseMouse()
        except Exception:
            pass
        try:
            if self.isMovable():
                self.lbl_title.setCursor(QCursor(Qt.OpenHandCursor))
                self.lbl_msg.setCursor(QCursor(Qt.OpenHandCursor))
        except Exception:
            pass

    def eventFilter(self, watched, event):
        try:
            if watched in (getattr(self, "lbl_title", None), getattr(self, "lbl_msg", None)):
                et = event.type()
                if et == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                    self.raise_()
                    gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                    self._begin_drag(gp)
                    return True
                elif et == QEvent.MouseMove:
                    if getattr(self, "_dragging", False):
                        gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                        self._update_drag(gp)
                        return True
                elif et == QEvent.MouseButtonRelease:
                    if getattr(self, "_dragging", False):
                        self._end_drag()
                        return True
        except Exception:
            pass
        return super().eventFilter(watched, event)

    def mousePressEvent(self, event: QMouseEvent):
        # Clicking the alert always brings it above its app window.
        try:
            self.raise_()
            if hasattr(self, "activateWindow"):
                self.activateWindow()
        except Exception:
            pass
        if event.button() == Qt.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._begin_drag(gp)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if getattr(self, "_dragging", False):
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._update_drag(gp)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if getattr(self, "_dragging", False):
            self._end_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    @classmethod
    def _resolve_target_parent(cls, parent):
        if not parent:
            return None
        from PySide6.QtWidgets import QDialog
        # If parent or any of its ancestors is a QDialog, center directly inside that dialog
        curr = parent
        while curr is not None:
            if isinstance(curr, QDialog):
                return curr
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        return parent.window() if hasattr(parent, "window") else parent

    @classmethod
    def warning(cls, parent=None, title: str = "", message: str = "", theme=None,
                movable: bool = False):
        container = cls._find_parent_container(parent)
        target = cls._resolve_target_parent(parent)
        inst = cls(theme=theme, title=title, message=message, parent=target or parent,
                   movable=movable, container=container)
        inst.btn_cancel.hide()
        inst.btn_ok.setText(_("OK"))
        inst.show_centered()
        return inst

    @classmethod
    def information(cls, parent=None, title: str = "", message: str = "", theme=None,
                    movable: bool = False):
        container = cls._find_parent_container(parent)
        target = cls._resolve_target_parent(parent)
        inst = cls(theme=theme, title=title, message=message, parent=target or parent,
                   movable=movable, container=container)
        inst.btn_cancel.hide()
        inst.btn_ok.setText(_("OK"))
        inst.show_centered()
        return inst

    @classmethod
    def question(cls, parent=None, title: str = "", message: str = "", theme=None,
                 ok_text: str = None, danger: bool = False, movable: bool = False):
        """Shared desktop confirm dialog (e.g. destructive End Task / cache clear).

        ok_text overrides the confirm button label; danger=True paints it red.
        movable=True allows dragging (System Manager); fixed by default (Settings).
        """
        container = cls._find_parent_container(parent)
        target = cls._resolve_target_parent(parent)
        inst = cls(theme=theme, title=title, message=message, parent=target or parent,
                   movable=movable, container=container)
        inst.btn_cancel.setText(_("Cancel"))
        inst.btn_ok.setText(ok_text if ok_text else _("OK"))
        if danger:
            inst.btn_ok.setStyleSheet("""
                QPushButton {
                    background: #dc2626;
                    color: #ffffff;
                    border: 1px solid #b91c1c;
                    border-radius: 6px;
                    padding: 0 16px;
                    font-size: 12px;
                    font-weight: 600;
                }
                QPushButton:hover {
                    background: #b91c1c;
                    border-color: #7f1d1d;
                }
                QPushButton:pressed {
                    background: #991b1b;
                }
            """)
        inst.show_centered()
        return inst

    def _on_accept(self):
        self.animator.animate_hide(duration=140, callback=lambda: (self.accepted.emit(), self.deleteLater()))

    def _on_reject(self):
        self.animator.animate_hide(duration=140, callback=lambda: (self.rejected.emit(), self.deleteLater()))

    def show_centered(self, animated: bool = True):
        desktop = self.parentWidget() or self.window()
        x, y = 100, 100
        if desktop:
            x = max(0, (desktop.width() - self.width()) // 2)
            y = max(0, (desktop.height() - self.height()) // 2)
        self.raise_()
        if animated:
            start_pos = QPoint(x, max(0, y - 14))
            end_pos = QPoint(x, y)
            self.animator.animate_show(start_pos, end_pos, duration=200)
        else:
            self.move(x, y)
            self.raise_()
            self.show()


# Standard Vitre UI Component Alias
VitreAlert = VitreAlert

__all__ = [
    "VitreAlert",
    "VitreAlert"
]


