from PySide6.QtWidgets import QMenu, QGraphicsOpacityEffect
from PySide6.QtGui import QAction, QIcon, QColor
from PySide6.QtCore import Qt, QSize, QPropertyAnimation, QParallelAnimationGroup, QEasingCurve, QPoint
from .svgicons import SvgIconHelper


class QVitreMenu(QMenu):
    def __init__(self, title: str = "", theme=None, parent=None):
        if isinstance(title, str) and title:
            super().__init__(title, parent)
        else:
            super().__init__(parent)
            if theme is None and isinstance(title, object) and hasattr(title, "mode"):
                theme = title
        self.theme = theme
        self.setObjectName("linosMenu")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(1.0)
        self._group = None
        self._apply_style()

    def showEvent(self, event):
        super().showEvent(event)
        target_pos = self.pos()
        start_pos = QPoint(target_pos.x(), target_pos.y() - 6)
        self.move(start_pos)
        self._opacity_effect.setOpacity(0.0)

        if self._group is not None:
            self._group.stop()

        self._group = QParallelAnimationGroup(self)

        opacity_anim = QPropertyAnimation(self._opacity_effect, b"opacity", self._group)
        opacity_anim.setDuration(150)
        opacity_anim.setStartValue(0.0)
        opacity_anim.setEndValue(1.0)
        opacity_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._group.addAnimation(opacity_anim)

        pos_anim = QPropertyAnimation(self, b"pos", self._group)
        pos_anim.setDuration(150)
        pos_anim.setStartValue(start_pos)
        pos_anim.setEndValue(target_pos)
        pos_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._group.addAnimation(pos_anim)

        self._group.start()

    def addMenu(self, title_or_menu):
        if isinstance(title_or_menu, str):
            submenu = QVitreMenu(title_or_menu, theme=self.theme, parent=self)
            super().addMenu(submenu)
            return submenu
        return super().addMenu(title_or_menu)

    def _apply_style(self):
        if not self.theme:
            return

        is_dark = self.theme.mode == "dark"
        # Saydam ve bulanık/koyu cam arkaplan
        bg = "rgba(18, 22, 30, 0.94)" if is_dark else "rgba(255, 255, 255, 0.92)"
        border = "rgba(255, 255, 255, 0.16)" if is_dark else "rgba(0, 0, 0, 0.12)"
        text = self.theme.text
        hover_bg = "rgba(255, 255, 255, 0.14)" if is_dark else "rgba(0, 0, 0, 0.08)"
        sep_color = self.theme.border

        self.setStyleSheet(f"""
            QMenu#linosMenu {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 12px;
                padding: 6px;
            }}
            QMenu#linosMenu::item {{
                background-color: transparent;
                color: {text};
                font-size: 13px;
                font-weight: 500;
                padding: 8px 24px 8px 12px;
                margin: 2px 2px;
                border-radius: 7px;
                min-height: 24px;
            }}
            QMenu#linosMenu::item:selected {{
                background-color: {hover_bg};
                color: {text};
            }}
            QMenu#linosMenu::item:disabled {{
                color: {self.theme.text_muted};
            }}
            QMenu#linosMenu::icon {{
                padding-left: 4px;
                padding-right: 10px;
            }}
            QMenu#linosMenu::separator {{
                height: 1px;
                background: {sep_color};
                margin: 6px 8px;
            }}
        """)

    def add_action(self, text: str, callback=None, icon_name: str = None, icon: QIcon = None) -> QAction:
        act = self.addAction(text)
        color = self.theme.icon_color() if self.theme else "#ffffff"
        if icon_name:
            act.setIcon(SvgIconHelper.icon(icon_name, color, 18))
        elif icon:
            act.setIcon(icon)
        if callback:
            act.triggered.connect(callback)
        return act

    def add_separator_line(self):
        self.addSeparator()

