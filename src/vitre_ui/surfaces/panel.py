from __future__ import annotations
"""
VitrePanel — Standard frosted glass desktop panel for Vitre Desktop Environment.
Provides top and bottom panel configurations, dock app management, system tray,
status indicators, and full-height button normalization.
"""

from typing import Optional
from PySide6.QtWidgets import QWidget, QPushButton, QSizePolicy, QScrollArea, QFrame
from PySide6.QtCore import Qt, QSize, Signal, QPoint, QPropertyAnimation, QEasingCurve
from src.vitre_ui.surfaces.base import VitreSurface
from src.vitre_ui.surfaces.layout import VitreRow
from src.vitre_ui.core.element import VitreElementMixin, is_widget_valid


class DockDragCoordinator:
    """
    Manages smooth, interactive horizontal drag-reordering of dock buttons.
    - The dragged button physically follows the cursor along the X axis in real-time.
    - Neighboring buttons smoothly glide out of the way via QPropertyAnimation to open the target slot.
    - On release, the dragged button settles into the open slot and the layout order is committed.
    """
    def __init__(self):
        self._drag_state = None

    def is_dragging(self) -> bool:
        return self._drag_state is not None

    def start_drag(self, container, lay, dragged_btn, cur_pos_in_c: QPoint, grab_offset: int = -1):
        if not container or not lay or not dragged_btn:
            return
        buttons = []
        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if w is not None and isinstance(w, QPushButton):
                buttons.append(w)
        if dragged_btn not in buttons or len(buttons) <= 1:
            return

        slot_positions = sorted([b.pos() for b in buttons], key=lambda p: p.x())
        orig_idx = buttons.index(dragged_btn)
        btn_w = dragged_btn.width() if dragged_btn.width() > 0 else 46
        if grab_offset < 0:
            grab_offset = getattr(dragged_btn, "_drag_start_pos", None)
            if grab_offset is not None and hasattr(grab_offset, "x"):
                grab_offset = grab_offset.x()
            else:
                grab_offset = btn_w // 2

        self._drag_state = {
            'container': container,
            'lay': lay,
            'dragged_btn': dragged_btn,
            'buttons': buttons,
            'slot_positions': slot_positions,
            'orig_idx': orig_idx,
            'target_idx': orig_idx,
            'grab_offset': grab_offset,
            'y': dragged_btn.y(),
            'anims': {},
        }
        dragged_btn.raise_()

    def update_drag(self, container, lay, dragged_btn, cur_pos_in_c: QPoint, grab_offset: int = -1):
        if not self._drag_state or self._drag_state.get('dragged_btn') is not dragged_btn:
            self.start_drag(container, lay, dragged_btn, cur_pos_in_c, grab_offset)
        if not self._drag_state:
            return

        st = self._drag_state
        slots = st['slot_positions']
        btn_w = dragged_btn.width() if dragged_btn.width() > 0 else 46

        # 1. Physically follow the mouse horizontally (X axis only, locked Y)
        raw_nx = cur_pos_in_c.x() - st['grab_offset']
        min_x = max(0, slots[0].x() - 10)
        max_x = max(slots[-1].x() + 10, min_x)
        nx = max(min_x, min(max_x, raw_nx))
        dragged_btn.move(nx, st['y'])

        # 2. Determine target slot with directional hysteresis
        btn_center_x = nx + (btn_w // 2)
        count = len(slots)
        old_target = st['target_idx']
        target_idx = old_target

        slot_centers = [slots[k].x() + (btn_w // 2) for k in range(count)]
        while target_idx < count - 1:
            c_cur = slot_centers[target_idx]
            c_next = slot_centers[target_idx + 1]
            thresh_right = c_cur + (c_next - c_cur) * 0.60
            if btn_center_x > thresh_right:
                target_idx += 1
            else:
                break
        while target_idx > 0:
            c_cur = slot_centers[target_idx]
            c_prev = slot_centers[target_idx - 1]
            thresh_left = c_cur - (c_cur - c_prev) * 0.60
            if btn_center_x < thresh_left:
                target_idx -= 1
            else:
                break
        target_idx = max(0, min(count - 1, target_idx))

        # 3. Slide other buttons smoothly into place
        if target_idx != old_target or (not st['anims'] and target_idx != st['orig_idx']):
            st['target_idx'] = target_idx
            orig_idx = st['orig_idx']
            anims = st['anims']

            for i, b in enumerate(st['buttons']):
                if b is dragged_btn:
                    continue
                if orig_idx < target_idx:
                    desired_slot = i - 1 if (orig_idx < i <= target_idx) else i
                elif orig_idx > target_idx:
                    desired_slot = i + 1 if (target_idx <= i < orig_idx) else i
                else:
                    desired_slot = i

                dest_pos = QPoint(slots[desired_slot].x(), st['y'])

                if b in anims:
                    if anims[b].endValue() == dest_pos:
                        continue
                    anims[b].stop()

                if b.pos() != dest_pos:
                    anim = QPropertyAnimation(b, b"pos", container)
                    anim.setDuration(130)
                    anim.setStartValue(b.pos())
                    anim.setEndValue(dest_pos)
                    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                    anim.start()
                    anims[b] = anim

    def finish_drag(self, container, lay, dragged_btn) -> int:
        if not self._drag_state:
            return -1
        st = self._drag_state
        for anim in list(st['anims'].values()):
            try:
                anim.stop()
            except Exception:
                pass
        st['anims'].clear()

        target_idx = st['target_idx']
        orig_idx = st['orig_idx']

        if target_idx != orig_idx:
            lay.removeWidget(dragged_btn)
            lay.insertWidget(target_idx, dragged_btn)

        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if w is not None:
                final_p = QPoint(st['slot_positions'][i].x(), st['y'])
                w.move(final_p)
                if hasattr(w, "_hovered"):
                    w._hovered = False
                if hasattr(w, "_pressed"):
                    w._pressed = False
                if hasattr(w, "_is_sliding"):
                    w._is_sliding = False
                if hasattr(w, "_is_dragging"):
                    w._is_dragging = False
                if hasattr(w, "setDown"):
                    w.setDown(False)
                if hasattr(w, "clearFocus"):
                    w.clearFocus()
                if hasattr(w, "_is_active_at_press"):
                    w._is_active_at_press = None
                w.update()

        if dragged_btn:
            if hasattr(dragged_btn, "_hovered"):
                dragged_btn._hovered = False
            if hasattr(dragged_btn, "_pressed"):
                dragged_btn._pressed = False
            if hasattr(dragged_btn, "_is_sliding"):
                dragged_btn._is_sliding = False
            if hasattr(dragged_btn, "_is_dragging"):
                dragged_btn._is_dragging = False
            if hasattr(dragged_btn, "setDown"):
                dragged_btn.setDown(False)
            if hasattr(dragged_btn, "clearFocus"):
                dragged_btn.clearFocus()
            if hasattr(dragged_btn, "_is_active_at_press"):
                dragged_btn._is_active_at_press = None
            dragged_btn.update()

        self._drag_state = None
        return target_idx

    def cancel_drag(self, container, lay, dragged_btn):
        if not self._drag_state:
            return
        st = self._drag_state
        for anim in list(st['anims'].values()):
            try:
                anim.stop()
            except Exception:
                pass
        st['anims'].clear()
        slots = st['slot_positions']
        for i, b in enumerate(st['buttons']):
            orig_p = QPoint(slots[i].x(), st['y'])
            if b.pos() != orig_p:
                b.move(orig_p)
            if hasattr(b, "_hovered"):
                b._hovered = False
            if hasattr(b, "_pressed"):
                b._pressed = False
            if hasattr(b, "_is_sliding"):
                b._is_sliding = False
            if hasattr(b, "_is_dragging"):
                b._is_dragging = False
            if hasattr(b, "setDown"):
                b.setDown(False)
            if hasattr(b, "clearFocus"):
                b.clearFocus()
            if hasattr(b, "_is_active_at_press"):
                b._is_active_at_press = None
            b.update()
        self._drag_state = None


class DockContainer(QWidget, VitreElementMixin):
    def __init__(self, theme, parent=None, id: Optional[str] = None, **kwargs):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self.setAcceptDrops(True)
        self.app_buttons = {}
        self.dock_layout = VitreRow(self)
        self.dock_layout.setContentsMargins(0, 0, 0, 0)
        self.dock_layout.setSpacing(6)
        self.drag_coordinator = DockDragCoordinator()

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                import json
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                self.reorder_app_button(app_id, pos.x())
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-vitre-shortcut"):
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            raw = event.mimeData().data("application/x-vitre-shortcut").data().decode("utf-8")
            try:
                import json
                app_info = json.loads(raw)
            except Exception:
                app_info = {}
            app_id = app_info.get("id", "")
            if app_id:
                self.reorder_app_button(app_id, pos.x())
                self._save_dock_order()
            event.acceptProposedAction()
            return
        super().dropEvent(event)

    def handle_drag_move(self, dragged_btn, pos_in_c: QPoint, grab_offset: int = -1):
        if not hasattr(self, "drag_coordinator"):
            self.drag_coordinator = DockDragCoordinator()
        self.drag_coordinator.update_drag(self, self.dock_layout, dragged_btn, pos_in_c, grab_offset)

    def handle_drag_release(self, dragged_btn):
        if hasattr(self, "drag_coordinator"):
            self.drag_coordinator.finish_drag(self, self.dock_layout, dragged_btn)
        self._clear_all_buttons_hover()
        self._save_dock_order()

    def handle_drag_cancel(self, dragged_btn):
        if hasattr(self, "drag_coordinator"):
            self.drag_coordinator.cancel_drag(self, self.dock_layout, dragged_btn)
        self._clear_all_buttons_hover()

    def _clear_all_buttons_hover(self):
        for btn in list(self.app_buttons.values()):
            if is_widget_valid(btn):
                if hasattr(btn, "_hovered"):
                    btn._hovered = False
                if hasattr(btn, "_pressed"):
                    btn._pressed = False
                if hasattr(btn, "_is_sliding"):
                    btn._is_sliding = False
                if hasattr(btn, "_is_dragging"):
                    btn._is_dragging = False
                if hasattr(btn, "setDown"):
                    btn.setDown(False)
                if hasattr(btn, "clearFocus"):
                    btn.clearFocus()
                btn.update()
        if hasattr(self, "dock_layout") and self.dock_layout is not None:
            for i in range(self.dock_layout.count()):
                item = self.dock_layout.itemAt(i)
                w = item.widget() if item else None
                if is_widget_valid(w):
                    if hasattr(w, "_hovered"):
                        w._hovered = False
                    if hasattr(w, "_pressed"):
                        w._pressed = False
                    if hasattr(w, "_is_sliding"):
                        w._is_sliding = False
                    if hasattr(w, "_is_dragging"):
                        w._is_dragging = False
                    if hasattr(w, "setDown"):
                        w.setDown(False)
                    if hasattr(w, "clearFocus"):
                        w.clearFocus()
                    w.update()

    def leaveEvent(self, event):
        self._clear_all_buttons_hover()
        super().leaveEvent(event)

    def reorder_app_button(self, app_id: str, drop_x: int):
        dragged_btn = self.app_buttons.get(app_id)
        if not dragged_btn:
            for k, btn in list(self.app_buttons.items()):
                if hasattr(btn, "_matches_app") and btn._matches_app(app_id):
                    dragged_btn = btn
                    break
        if not dragged_btn:
            return

        lay = self.dock_layout
        count = lay.count()
        if count <= 1:
            return

        current_idx = lay.indexOf(dragged_btn)
        if current_idx == -1:
            return

        btn_w = dragged_btn.width() if dragged_btn.width() > 0 else (getattr(self.theme, "dock_height", 52) - 6 if self.theme else 46)
        spacing = lay.spacing() if lay.spacing() >= 0 else 6
        slot_w = max(1, btn_w + spacing)

        # Cursor grab offset relative to button center
        grab_offset = getattr(dragged_btn, "_drag_start_pos", None)
        if grab_offset is not None and hasattr(grab_offset, "x"):
            cursor_offset = grab_offset.x()
        else:
            cursor_offset = btn_w // 2
        btn_center_x = drop_x - cursor_offset + (btn_w // 2)

        # Directional hysteresis calculation to eliminate oscillation and jumping
        target_idx = current_idx
        while target_idx < count - 1:
            thresh_right = (target_idx + 0.65) * slot_w + (btn_w / 2)
            if btn_center_x > thresh_right:
                target_idx += 1
            else:
                break

        while target_idx > 0:
            thresh_left = (target_idx - 0.65) * slot_w + (btn_w / 2)
            if btn_center_x < thresh_left:
                target_idx -= 1
            else:
                break

        target_idx = max(0, min(count - 1, target_idx))
        if current_idx != target_idx:
            lay.removeWidget(dragged_btn)
            lay.insertWidget(target_idx, dragged_btn)
            scroll = self.parent()
            while scroll is not None:
                if isinstance(scroll, QScrollArea):
                    scroll.ensureWidgetVisible(dragged_btn)
                    break
                scroll = scroll.parent() if hasattr(scroll, "parent") else None

    def _save_dock_order(self):
        lay = self.dock_layout
        new_pinned = []
        for i in range(lay.count()):
            item = lay.itemAt(i)
            w = item.widget() if item else None
            if hasattr(w, "app"):
                if getattr(w, "_transient", False):
                    continue
                app_id = w.app.get("id", "")
                if app_id:
                    new_pinned.append(app_id)
        if hasattr(self.theme, "config"):
            self.theme.config.set("dock.pinnedApps", new_pinned)
            try:
                self.theme.config.save()
            except Exception:
                pass

    def sizeHint(self):
        count = len(self.app_buttons)
        dock_h = getattr(self.theme, "dock_height", 52) - 6 if self.theme else 46
        if count == 0:
            return QSize(0, dock_h)
        spacing = self.dock_layout.spacing()
        w = count * dock_h + (count - 1) * spacing
        return QSize(w, dock_h)

    def minimumSizeHint(self):
        return self.sizeHint()


class DockScrollArea(QScrollArea):
    """
    Compact horizontal scroll area for the dock.
    Provides wheel and drag scrolling when application buttons exceed visible dock bounds.
    """
    def __init__(self, container: QWidget, parent=None):
        super().__init__(parent)
        self.container = container
        self.setWidget(container)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setFrameShadow(QFrame.Plain)
        self.setLineWidth(0)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(
            "QScrollArea { background: transparent; border: none; margin: 0px; padding: 0px; } "
            "QScrollArea > QWidget > QWidget { background: transparent; border: none; } "
            "QScrollBar { width: 0px; height: 0px; background: transparent; border: none; }"
        )
        self.setAcceptDrops(True)
        if self.viewport():
            self.viewport().setStyleSheet("background: transparent; border: none; margin: 0px; padding: 0px;")
            self.viewport().setAcceptDrops(True)

        # Enable smooth drag scrolling
        try:
            from src.vitre_ui.controls.scroll import enable_drag_scroll
            enable_drag_scroll(self)
        except Exception:
            pass

    def dragEnterEvent(self, event):
        if hasattr(self, "container") and self.container:
            self.container.dragEnterEvent(event)
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if hasattr(self, "container") and self.container:
            self.container.dragMoveEvent(event)
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if hasattr(self, "container") and self.container:
            self.container.dropEvent(event)
        else:
            super().dropEvent(event)

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta:
            h_bar = self.horizontalScrollBar()
            if h_bar and h_bar.maximum() > 0:
                step = 52
                val = h_bar.value() - (step if delta > 0 else -step)
                h_bar.setValue(max(0, min(h_bar.maximum(), val)))
                event.accept()
                return
        super().wheelEvent(event)

    def sizeHint(self):
        c_hint = self.container.sizeHint() if self.container else QSize(0, 46)
        return QSize(c_hint.width(), c_hint.height())

    def minimumSizeHint(self):
        h = self.container.sizeHint().height() if self.container else 46
        min_icon_w = getattr(getattr(self.container, "theme", None), "dock_height", 52) - 6 if hasattr(self.container, "theme") else 46
        return QSize(min_icon_w, h)


class VitrePanel(VitreSurface):
    """Top or bottom desktop panel. variant='top' | 'single_bottom'."""

    open_launcher = Signal()
    toggle_tray = Signal()
    toggle_quick_settings = Signal()
    toggle_calendar = Signal()
    toggle_notifications = Signal()

    def __init__(self, bridge, theme, variant="single_bottom", parent=None):
        super().__init__(theme=theme, radius=theme.radius_lg if theme else 8, parent=parent)
        self.bridge = bridge
        self.variant = variant
        self._vol = None
        self.app_buttons = {}

        if variant == "top":
            self.setObjectName("topPanel")
            self.height_hint = theme.panel_height if theme else 44
        else:
            self.setObjectName("singleBottomPanel")
            self.height_hint = theme.dock_height if theme else 52
        self.setFixedHeight(self.height_hint)
        self.setAcceptDrops(True)

        self._build_ui(theme, bridge)

    def dragEnterEvent(self, event):
        if hasattr(self, "dock_container") and self.dock_container:
            self.dock_container.dragEnterEvent(event)
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if hasattr(self, "dock_container") and self.dock_container:
            self.dock_container.dragMoveEvent(event)
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if hasattr(self, "dock_container") and self.dock_container:
            self.dock_container.dropEvent(event)
        else:
            super().dropEvent(event)

    def _build_ui(self, theme, bridge):
        # Lazy import to avoid circular
        from src.vitre_shell.widgets import BrandButton, WorkspaceBar, TrayToggleButton, StatusPill
        from src.vitre_ui.controls.notification_badge import VitreNotifBadgeButton
        from src.vitre_ui.controls.clock import VitreClockWidget
        try:
            from src.vitre_shell.components.panels import GpuPill, MailPill
            HAS_GPU_PILL = True
            HAS_MAIL_PILL = True
        except Exception:
            HAS_GPU_PILL = False
            HAS_MAIL_PILL = False
            GpuPill = None
            MailPill = None
        layout = VitreRow(self)
        self.main_layout = layout
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)

        self.brand_btn = BrandButton(theme, self)
        self.brand_btn.clicked.connect(self.open_launcher)
        layout.addWidget(self.brand_btn)

        if self.variant == "top":
            self.workspaces = WorkspaceBar(theme, self)
            layout.addWidget(self.workspaces)
            try:
                from src.vitre_shell.core.config import config
                hide_ws = bool(config.get("panel.hideWorkspaces", not config.get("panel.showWorkspaces", True)))
                self.workspaces.setVisible(not hide_ws)
            except Exception:
                pass

        layout.addStretch(1)

        if self.variant == "top":
            self.clock = VitreClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)
        else:
            self.dock_container = DockContainer(theme, self)
            self.dock_layout = self.dock_container.dock_layout
            self.dock_scroll = DockScrollArea(self.dock_container, self)
            self._build_dock_apps(theme, bridge)
            layout.addWidget(self.dock_scroll)

        layout.addStretch(1)

        # GPU pill (vendor logo + live % °C)
        try:
            if HAS_GPU_PILL and GpuPill is not None:
                self.gpu_pill = GpuPill(theme, self)
                try:
                    # Use helpers that hide flyouts + blur before launch
                    from PySide6.QtCore import QTimer as _QT
                    def _launch_gpu():
                        desk = self.window()
                        if desk is not None and hasattr(desk, "_hide_flyouts"):
                            desk._hide_flyouts(animated=True)
                            _QT.singleShot(180, lambda: bridge.launch_app("vitre-drivers --gpu-settings") if hasattr(bridge, "launch_app") else None)
                        else:
                            bridge.launch_app("vitre-drivers --gpu-settings")
                    def _launch_drv():
                        desk = self.window()
                        if desk is not None and hasattr(desk, "_hide_flyouts"):
                            desk._hide_flyouts(animated=True)
                            _QT.singleShot(180, lambda: bridge.launch_app("vitre-drivers") if hasattr(bridge, "launch_app") else None)
                        else:
                            bridge.launch_app("vitre-drivers")
                    self.gpu_pill.clicked.connect(_launch_gpu)
                    self.gpu_pill.rightClicked.connect(_launch_drv)
                except Exception:
                    pass
                layout.addWidget(self.gpu_pill)
        except Exception:
            pass

        # Mail pill (mail icon + unread count badge)
        try:
            if HAS_MAIL_PILL and MailPill is not None:
                self.mail_pill = MailPill(theme, self)
                try:
                    from PySide6.QtCore import QTimer as _QT
                    def _launch_mail():
                        desk = self.window()
                        if desk is not None and hasattr(desk, "_hide_flyouts"):
                            desk._hide_flyouts(animated=True)
                            _QT.singleShot(180, lambda: bridge.launch_app("vitre-mail") if hasattr(bridge, "launch_app") else None)
                        else:
                            bridge.launch_app("vitre-mail")
                    self.mail_pill.clicked.connect(_launch_mail)
                    self.mail_pill.rightClicked.connect(_launch_mail)
                except Exception:
                    pass
                layout.addWidget(self.mail_pill)
        except Exception:
            pass

        self.tray_btn = TrayToggleButton(theme, self)
        self.tray_btn.clicked.connect(self.toggle_tray)
        layout.addWidget(self.tray_btn)

        self.status_pill = StatusPill(theme, bridge, self)
        self.status_pill.clicked.connect(self.toggle_quick_settings)
        layout.addWidget(self.status_pill)

        self.notif_btn = VitreNotifBadgeButton(theme, self)
        self.notif_btn.clicked.connect(self.toggle_notifications)
        layout.addWidget(self.notif_btn)

        if self.variant == "single_bottom":
            self.clock = VitreClockWidget(theme, self)
            self.clock.clicked.connect(self.toggle_calendar)
            layout.addWidget(self.clock)

        # Normalization — top panel buttons slightly shorter for a compact, clean look
        if self.variant == "top":
            inner_h = max(26, self.height_hint - 20)  # e.g. 50 -> 30, 44 -> 26
            icon_h = inner_h
        else:
            inner_h = max(32, self.height_hint - 10)  # e.g. 52 -> 42
            icon_h = inner_h
        if hasattr(self, "brand_btn") and self.brand_btn:
            self.brand_btn.setFixedSize(78, inner_h)
            self.brand_btn.setFocusPolicy(Qt.NoFocus)
        for w in (self.clock, self.status_pill, getattr(self, "workspaces", None)):
            if w is not None:
                w.setFixedHeight(inner_h)
        for w in (self.tray_btn, self.notif_btn):
            w.setFixedSize(icon_h, icon_h)
        if hasattr(self, "dock_scroll") and self.dock_scroll:
            dock_h = theme.dock_height - 6 if theme else 46
            self.dock_scroll.setFixedHeight(dock_h)
            self.dock_container.setFixedHeight(dock_h)
        if hasattr(self, "gpu_pill") and self.gpu_pill:
            try:
                self.gpu_pill.setFixedHeight(inner_h)
            except Exception:
                pass
        if hasattr(self, "mail_pill") and self.mail_pill:
            try:
                self.mail_pill.setFixedHeight(inner_h)
            except Exception:
                pass

        self.update_alignment()

    def update_alignment(self):
        if self.variant != "single_bottom":
            return
        dock_width = self.theme.config.get("panel.dockWidth", "full") if self.theme and hasattr(self.theme, "config") else "full"
        app_align = self.theme.config.get("panel.appAlign", "center") if self.theme and hasattr(self.theme, "config") else "center"
        lay = self.layout()
        if not lay:
            return
        dock_target = getattr(self, "dock_scroll", getattr(self, "dock_container", None))
        if not dock_target:
            return
        dock_idx = lay.indexOf(dock_target)
        if dock_idx > 0:
            left_idx = dock_idx - 1
            right_idx = dock_idx + 1
            if dock_width == "full":
                left_s = 1 if app_align in ("center", "right") else 0
                right_s = 1 if app_align in ("center", "left") else 0
            else:
                left_s = 1
                right_s = 1
            lay.setStretch(left_idx, left_s)
            lay.setStretch(right_idx, right_s)

    def _pinned_ids(self) -> list:
        try:
            return list(self.theme.config.get("dock.pinnedApps", []))
        except Exception:
            return []

    def is_pinned(self, app_id: str) -> bool:
        from src.vitre_shell.components.common import _normalize_pin_id
        norm = _normalize_pin_id(app_id)
        return any(_normalize_pin_id(p) == norm for p in self._pinned_ids())

    def set_pinned(self, app_id: str, pin: bool):
        """Pins/unpins an app and syncs the visible buttons."""
        from src.vitre_shell.components.common import _normalize_pin_id
        try:
            cfg = self.theme.config
        except Exception:
            return
        pinned = self._pinned_ids()
        norm = _normalize_pin_id(app_id)
        if pin:
            if not any(_normalize_pin_id(p) == norm for p in pinned):
                pinned.append(app_id)
        else:
            pinned = [p for p in pinned if _normalize_pin_id(p) != norm]
        try:
            cfg.set("dock.pinnedApps", pinned)
            cfg.save()
        except Exception:
            pass
        btn = self._find_button(app_id)
        if btn is not None:
            if pin:
                btn._transient = False
            elif getattr(btn, "instance_count", 0) == 0:
                self._remove_button(app_id)
            else:
                btn._transient = True
        elif pin and hasattr(self, "dock_layout"):
            from src.vitre_shell.services.apps_manager import apps_manager
            app_dict = None
            for a in apps_manager.apps:
                if a.get("id") == app_id or _normalize_pin_id(a.get("id", "")) == norm:
                    app_dict = a
                    break
            if app_dict:
                dock_h = (self.theme.dock_height - 6) if self.theme and hasattr(self.theme, "dock_height") else 46
                btn = self._make_dock_button(app_dict, dock_h)
                btn._transient = False
                self.dock_layout.addWidget(btn)
                self.app_buttons[app_id] = btn
                btn.show()
                if hasattr(self, "dock_container"):
                    self.dock_container.adjustSize()
                self.updateGeometry()
                self.update_alignment()

    def _find_button(self, app_id: str):
        for key, btn in list(getattr(self, "app_buttons", {}).items()):
            try:
                if is_widget_valid(btn) and (key == app_id or (hasattr(btn, "_matches_app") and btn._matches_app(app_id))):
                    return btn
            except Exception:
                continue
        return None

    def ensure_running_button(self, app_dict: dict):
        """Adds a transient button for a running app that has none. Returns the button."""
        if self.variant != "single_bottom" or not hasattr(self, "dock_layout"):
            return None
        aid = (app_dict or {}).get("id", "")
        if not aid:
            return None
        existing = self._find_button(aid)
        if existing is not None:
            return existing
        dock_h = (self.theme.dock_height - 6) if self.theme and hasattr(self.theme, "dock_height") else 46
        btn = self._make_dock_button(dict(app_dict), dock_h)
        btn._transient = True
        self.dock_layout.addWidget(btn)
        self.app_buttons[aid] = btn
        btn.show()
        if hasattr(self, "dock_container"):
            self.dock_container.adjustSize()
            self.dock_container.updateGeometry()
        if hasattr(self, "dock_scroll"):
            self.dock_scroll.updateGeometry()
            self.dock_scroll.ensureWidgetVisible(btn)
        self.updateGeometry()
        self.update_alignment()
        return btn

    def _remove_button(self, app_id: str) -> bool:
        target = None
        target_key = None
        for key, btn in list(getattr(self, "app_buttons", {}).items()):
            try:
                if is_widget_valid(btn) and (key == app_id or (hasattr(btn, "_matches_app") and btn._matches_app(app_id))):
                    target, target_key = btn, key
                    break
            except Exception:
                continue
        if target is None:
            return False
        try:
            desktop = self.window()
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup is not None and getattr(popup, "_anchor_widget", None) == target:
                popup._anchor_widget = None
                popup.hide()
        except Exception:
            pass
        try:
            if hasattr(self, "dock_layout") and self.dock_layout:
                self.dock_layout.removeWidget(target)
            target.hide()
            target.deleteLater()
        except Exception:
            pass
        try:
            del self.app_buttons[target_key]
        except KeyError:
            pass
        if hasattr(self, "dock_container"):
            self.dock_container.adjustSize()
            self.dock_container.updateGeometry()
        if hasattr(self, "dock_scroll"):
            self.dock_scroll.updateGeometry()
        self.updateGeometry()
        self.update_alignment()
        return True

    def prune_idle_transient_buttons(self):
        """Removes transient buttons that are neither pinned nor running."""
        for key, btn in list(getattr(self, "app_buttons", {}).items()):
            try:
                if not is_widget_valid(btn):
                    self.app_buttons.pop(key, None)
                    continue
                if (getattr(btn, "_transient", False)
                        and getattr(btn, "instance_count", 0) == 0
                        and not self.is_pinned(btn.app.get("id", ""))):
                    self._remove_button(btn.app.get("id", ""))
            except Exception:
                continue

    def handle_drag_move(self, dragged_btn, pos_in_c: QPoint, grab_offset: int = -1):
        if hasattr(self, "dock_container"):
            self.dock_container.handle_drag_move(dragged_btn, pos_in_c, grab_offset)

    def handle_drag_release(self, dragged_btn):
        if hasattr(self, "dock_container"):
            self.dock_container.handle_drag_release(dragged_btn)

    def handle_drag_cancel(self, dragged_btn):
        if hasattr(self, "dock_container"):
            self.dock_container.handle_drag_cancel(dragged_btn)

    def reorder_app_button(self, app_id: str, drop_x: int):
        if hasattr(self, "dock_container"):
            self.dock_container.reorder_app_button(app_id, drop_x)

    def _save_dock_order(self):
        if hasattr(self, "dock_container"):
            self.dock_container._save_dock_order()

    def leaveEvent(self, event):
        if hasattr(self, "dock_container") and hasattr(self.dock_container, "_clear_all_buttons_hover"):
            self.dock_container._clear_all_buttons_hover()
        super().leaveEvent(event)

    def _make_dock_button(self, app: dict, icon_h: int = None):
        from src.vitre_shell.widgets import DockAppButton
        # Vendor-specific icon for vitre-drivers
        try:
            if "driver" in str(app.get("id", "")).lower():
                from src.vitre_shell.services.gpu_tray_service import get_drivers_icon_name
                v_icon = get_drivers_icon_name()
                if v_icon != "driver":
                    app = dict(app)
                    app["icon"] = v_icon
        except Exception:
            pass
        if icon_h is None:
            icon_h = (self.theme.dock_height - 6) if self.theme and hasattr(self.theme, "dock_height") else 46
        btn = DockAppButton(app, self.theme, self)
        btn._dock_owner = self
        btn.setFixedSize(icon_h, icon_h)
        btn.clicked.connect(lambda _=False, b=btn, a=app: self._on_app_clicked(a.get("exec", ""), a.get("id", ""), button=b))
        return btn

    def _on_app_clicked(self, exec_name: str, app_id: str = "", button=None):
        desktop = self.window()
        try:
            popup = getattr(desktop, "_dock_preview_popup", None) if desktop else None
            if popup and popup.isVisible():
                popup.hide()
        except Exception:
            pass
        if hasattr(self, "app_buttons") and self.app_buttons:
            for btn in list(self.app_buttons.values()):
                if is_widget_valid(btn):
                    try:
                        btn._preview_visible = False
                        btn.setDown(False)
                        if hasattr(btn, "_show_timer"):
                            btn._show_timer.stop()
                        btn.update()
                    except Exception:
                        pass

        base_exec = exec_name.split()[0] if exec_name else exec_name
        lookup_candidates = [c for c in (base_exec, exec_name, app_id) if c]

        was_active = getattr(button, "_is_active_at_press", None) if button else None
        if button is not None:
            button._is_active_at_press = None

        if desktop and hasattr(desktop, "toggle_embedded_app"):
            for cand in lookup_candidates:
                if desktop.toggle_embedded_app(cand, was_active=was_active):
                    return

        target_launch = exec_name or app_id
        if desktop and hasattr(desktop, "bridge") and desktop.bridge and hasattr(desktop.bridge, "launch_app"):
            desktop.bridge.launch_app(target_launch)
        elif hasattr(self, "bridge") and self.bridge and hasattr(self.bridge, "launch_app"):
            self.bridge.launch_app(target_launch)
        elif desktop and hasattr(desktop, "launch_app"):
            desktop.launch_app(target_launch)

    def update_active_app(self, app_id: str):
        btns = {}
        if hasattr(self, "app_buttons") and self.app_buttons:
            btns.update(self.app_buttons)
        if hasattr(self, "dock_container") and hasattr(self.dock_container, "app_buttons") and self.dock_container.app_buttons:
            btns.update(self.dock_container.app_buttons)
        if not btns:
            return
        if not app_id:
            for btn in list(btns.values()):
                if is_widget_valid(btn):
                    try:
                        btn.set_active_app(False)
                    except Exception:
                        pass
            return
        aid = str(app_id).strip().lower()
        for btn_id, btn in list(btns.items()):
            if is_widget_valid(btn):
                try:
                    match = False
                    if hasattr(btn, "_matches_app"):
                        match = btn._matches_app(aid)
                    if not match:
                        bid = btn_id.lower()
                        match = (bid in aid or aid in bid or
                                 ("terminal" in bid and "terminal" in aid) or
                                 ("files" in bid and "files" in aid) or
                                 ("settings" in bid and "settings" in aid) or
                                 ("store" in bid and "store" in aid) or
                                 ("notepad" in bid and "notepad" in aid) or
                                 ("editor" in bid and "editor" in aid) or
                                 ("calculator" in bid and "calculator" in aid))
                    btn.set_active_app(match)
                    if match and hasattr(self, "dock_scroll") and self.dock_scroll:
                        self.dock_scroll.ensureWidgetVisible(btn)
                except Exception:
                    pass

    def preferred_fit_width(self) -> int:
        """Computes the natural, unconstrained width needed to display all widgets without cramping."""
        if self.variant != "single_bottom":
            return self.width()

        w_left = 0
        if hasattr(self, "brand_btn") and self.brand_btn and is_widget_valid(self.brand_btn) and not self.brand_btn.isHidden():
            w_left = self.brand_btn.width() if self.brand_btn.width() > 0 else 78

        w_dock = 0
        if hasattr(self, "dock_container") and self.dock_container:
            w_dock = self.dock_container.sizeHint().width()

        w_right = 0
        visible_right_count = 0
        for attr in ("gpu_pill", "mail_pill", "tray_btn", "status_pill", "notif_btn", "clock"):
            w = getattr(self, attr, None)
            if w is not None and is_widget_valid(w) and not w.isHidden():
                if w.maximumWidth() == w.minimumWidth() and w.width() > 0:
                    rw = w.width()
                elif w.sizeHint().isValid() and w.sizeHint().width() > 0:
                    rw = w.sizeHint().width()
                else:
                    rw = w.width()
                w_right += rw
                visible_right_count += 1

        lay = self.layout()
        m_left = lay.contentsMargins().left() if lay else 10
        m_right = lay.contentsMargins().right() if lay else 10
        spacing = lay.spacing() if lay else 8

        # In fit content mode, keep gaps balanced and snug (around 12-16px between sections)
        # instead of large yawning gaps.
        inter_section_spacers = 2 * spacing  # space between Brand-Dock and Dock-Right
        intra_right_spacers = max(0, visible_right_count - 1) * spacing
        breathing_room = 14
        return m_left + m_right + w_left + w_dock + w_right + inter_section_spacers + intra_right_spacers + breathing_room

    def sizeHint(self):
        if self.variant == "single_bottom":
            return QSize(self.preferred_fit_width(), self.height_hint)
        return super().sizeHint()

    def _build_dock_apps(self, theme, bridge):
        from src.vitre_shell.services.apps_manager import apps_manager
        pinned = theme.config.get("dock.pinnedApps", []) if theme and hasattr(theme, "config") else []
        app_map = {a["id"]: a for a in apps_manager.apps}
        for a in apps_manager.apps:
            app_map[f"{a['id']}.desktop"] = a
        matched = []
        for pid in pinned:
            cleaned = pid.replace(".desktop", "").replace("org.gnome.", "").lower()
            if pid in app_map:
                matched.append(app_map[pid])
            elif cleaned in app_map:
                matched.append(app_map[cleaned])
            else:
                for a in apps_manager.apps:
                    aid = a["id"].lower()
                    aname = a.get("name", "").lower()
                    if cleaned in aid or cleaned in aname or (cleaned == "nautilus" and "files" in aid) or (cleaned == "systemmonitor" and ("sysmon" in aid or "sysman" in aid)) or (cleaned == "firefox" and "browser" in aid):
                        if a not in matched:
                            matched.append(a)
                            break
        if not matched:
            matched = apps_manager.apps
        if hasattr(self, "dock_layout") and self.dock_layout is not None:
            while self.dock_layout.count() > 0:
                item = self.dock_layout.takeAt(0)
                if item and item.widget():
                    item.widget().deleteLater()
        self.app_buttons = self.dock_container.app_buttons
        self.app_buttons.clear()
        dock_h = theme.dock_height - 6 if theme else 46
        for app in matched:
            btn = self._make_dock_button(app, dock_h)
            btn._transient = False
            self.dock_layout.addWidget(btn)
            self.app_buttons[app.get("id", "")] = btn

    def _power_menu(self):
        desktop = self.window()
        if desktop and hasattr(desktop, "show_session_menu"):
            from PySide6.QtCore import QPoint
            btn = getattr(self, "power_btn", None)
            if btn is not None:
                desktop.show_session_menu(btn.mapToGlobal(btn.rect().bottomRight()))
            else:
                # Fallback: show at panel center
                desktop.show_session_menu(self.mapToGlobal(self.rect().center()))

    def update_theme(self):
        from src.vitre_ui.core.svgicons import SvgIconHelper
        if hasattr(self, "brand_btn") and self.brand_btn:
            self.brand_btn.theme = self.theme
            if hasattr(self.brand_btn, "update_theme"):
                self.brand_btn.update_theme()
            else:
                self.brand_btn.setIcon(SvgIconHelper.icon("artan", self.theme.text, 16))
        if hasattr(self, "tray_btn") and self.tray_btn:
            self.tray_btn.theme = self.theme
            if hasattr(self.tray_btn, "update_theme"):
                self.tray_btn.update_theme()
            else:
                icon_name = "chevron_down" if getattr(self.tray_btn, "is_open", False) else "chevron_up"
                self.tray_btn.setIcon(SvgIconHelper.icon(icon_name, self.theme.text, 14))
        if hasattr(self, "gpu_pill") and self.gpu_pill:
            try:
                self.gpu_pill.theme = self.theme
                self.gpu_pill.update_theme()
            except Exception:
                pass
        if hasattr(self, "mail_pill") and self.mail_pill:
            try:
                self.mail_pill.theme = self.theme
                self.mail_pill.update_theme()
            except Exception:
                pass
        if hasattr(self, "status_pill") and self.status_pill:
            self.status_pill.theme = self.theme
            self.status_pill.update_theme()
        if hasattr(self, "notif_btn") and self.notif_btn:
            self.notif_btn.theme = self.theme
            if hasattr(self.notif_btn, "update_theme"):
                self.notif_btn.update_theme()
            else:
                self.notif_btn.update()
        if hasattr(self, "clock") and self.clock:
            self.clock.theme = self.theme
            if hasattr(self.clock, "update_theme"):
                self.clock.update_theme()
            elif hasattr(self.clock, "_tick"):
                self.clock._tick()
                self.clock.update()
        if hasattr(self, "workspaces") and self.workspaces:
            self.workspaces.theme = self.theme
            if hasattr(self.workspaces, "update_theme"):
                self.workspaces.update_theme()
            else:
                self.workspaces._refresh()
        if hasattr(self, "power_btn") and self.power_btn:
            self.power_btn.setIcon(SvgIconHelper.icon("power", self.theme.accent, 16))
        if hasattr(self, "app_buttons") and self.app_buttons:
            for btn in list(self.app_buttons.values()):
                if is_widget_valid(btn):
                    try:
                        btn.theme = self.theme
                        if hasattr(btn, "update_icon"):
                            btn.update_icon()
                    except Exception:
                        pass
        self.update_alignment()
        self.update()

    def update_state(self, state: dict):
        if hasattr(self, "status_pill"):
            self.status_pill.update_state(state)
        if hasattr(self, "notif_btn"):
            self.notif_btn.set_unread(state.get("notifications", {}).get("count", 2))

    def set_panel_height(self, height: int):
        """Dynamically adjusts panel fixed height."""
        self.height_hint = height
        self.setFixedHeight(height)

    def set_margins(self, left: int, top: int, right: int, bottom: int):
        """Sets contents margins of the panel layout."""
        if hasattr(self, "main_layout") and self.main_layout:
            self.main_layout.setContentsMargins(left, top, right, bottom)

    def set_spacing(self, spacing: int):
        """Sets child spacing of the panel layout."""
        if hasattr(self, "main_layout") and self.main_layout:
            self.main_layout.setSpacing(spacing)

    def add_widget_to_left(self, widget: QWidget, stretch: int = 0):
        """Appends a custom widget to the left section of the panel."""
        if hasattr(self, "main_layout") and self.main_layout:
            # Insert after brand button / workspaces
            idx = 1
            if hasattr(self, "workspaces") and self.workspaces:
                idx = self.main_layout.indexOf(self.workspaces) + 1
            elif hasattr(self, "brand_btn") and self.brand_btn:
                idx = self.main_layout.indexOf(self.brand_btn) + 1
            self.main_layout.insertWidget(max(1, idx), widget, stretch)

    def add_widget_to_right(self, widget: QWidget, stretch: int = 0):
        """Appends a custom widget to the right status/action section of the panel."""
        if hasattr(self, "main_layout") and self.main_layout:
            self.main_layout.addWidget(widget, stretch)

    def mousePressEvent(self, event):
        """Accept mouse clicks to prevent pass-through to underlying desktop layers."""
        event.accept()

    def mouseMoveEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        event.accept()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return
        cur = self._vol or 65
        new = max(0, min(150, cur + (5 if delta > 0 else -5)))
        self._vol = new
        if hasattr(self, "bridge") and hasattr(self.bridge, "set_volume"):
            self.bridge.set_volume(new)


__all__ = [
    "VitrePanel",
    "DockContainer",
    "DockScrollArea",
    "is_widget_valid",
]
