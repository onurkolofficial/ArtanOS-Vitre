"""
Vitre Desktop Environment - VitreCard (Frosted Glass Container Card)
Features:
  - Frosted translucent card container matching Windows 11 / macOS glass cards
  - Delicate hairline glass border and rounded corners (12px default)
  - Optional hoverable / clickable mode with clicked signal
  - Drop-in QFrame subclass
"""

from typing import Optional, List, Union, Tuple
from PySide6.QtWidgets import QFrame, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSizePolicy, QLayout
from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPen, QBrush, QCursor, QFont

from src.vitre_ui.core.colors import Colors
from src.vitre_ui.core.theme import theme, VitreTheme, VitrePalette
from src.vitre_ui.core.element import VitreElementMixin
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.surfaces.layout import VitreLayout, VitreColumn, VitreRow


class VitreCard(QFrame, VitreElementMixin):
    """
    Frosted acrylic container card for grouping controls, list items, and settings sections.
    Supports semantic variants ('default', 'accent', 'info', 'success', 'warning', 'danger', 'subtle'),
    built-in VitreLayout integration (set_padding, set_spacing, add_widget, add_layout),
    and unique ID registration via VitreCard.getId("element_id").
    """

    clicked = Signal()

    @staticmethod
    def card_layout(card: "VitreCard", margin: int = 14, spacing: int = 10, orientation: str = "vertical") -> VitreLayout:
        """Ergonomic helper to attach a standardized VitreLayout to a VitreCard."""
        if orientation in ("horizontal", "h", "row"):
            layout = VitreLayout.horizontal(card, spacing=spacing, margins=margin)
        else:
            layout = VitreLayout.vertical(card, spacing=spacing, margins=margin)
        card._inner_layout = layout
        return layout

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        hoverable: bool = False,
        variant: str = "default",
        orientation: Optional[str] = None,
        padding: Optional[Union[int, Tuple[int, int, int, int]]] = None,
        spacing: Optional[int] = None,
        theme=None,
        radius: float = 12.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.theme = theme
        self._hoverable = hoverable
        self._variant = str(variant or "default").lower()
        self._hovered = False
        self._pressed = False
        self._radius = float(radius)
        self._inner_layout: Optional[VitreLayout] = None

        if orientation is not None or padding is not None or spacing is not None:
            self._ensure_inner_layout(
                orientation=orientation or "vertical",
                padding=padding if padding is not None else 14,
                spacing=spacing if spacing is not None else 10,
            )

        if hoverable:
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.setMouseTracking(True)

        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _ensure_inner_layout(
        self,
        orientation: str = "vertical",
        padding: Union[int, Tuple[int, int, int, int]] = 14,
        spacing: int = 10,
    ) -> VitreLayout:
        if self._inner_layout is None:
            existing = self.layout()
            if isinstance(existing, VitreLayout):
                self._inner_layout = existing
            else:
                if orientation in ("horizontal", "h", "row"):
                    self._inner_layout = VitreLayout.horizontal(self, spacing=spacing, margins=padding)
                else:
                    self._inner_layout = VitreLayout.vertical(self, spacing=spacing, margins=padding)
        return self._inner_layout

    @property
    def body_layout(self) -> VitreLayout:
        return self._ensure_inner_layout()

    def set_padding(self, *args):
        """Sets internal layout padding (supports 1, 2, or 4 integers or tuple)."""
        lay = self._ensure_inner_layout()
        if len(args) == 1:
            lay.set_margins(args[0])
        elif len(args) == 2:
            lay.set_margins(args[0], args[1])
        elif len(args) >= 4:
            lay.set_margins(args[0], args[1], args[2], args[3])
        return self

    def set_spacing(self, spacing: int):
        """Sets internal layout spacing."""
        self._ensure_inner_layout().set_spacing(spacing)
        return self

    def set_variant(self, variant: str):
        """Sets card visual variant: 'default', 'accent', 'info', 'success', 'warning', 'danger', 'subtle'."""
        self._variant = str(variant or "default").lower()
        self.update()
        return self

    def add_widget(self, widget: QWidget, stretch: int = 0, alignment: Qt.AlignmentFlag = Qt.AlignmentFlag(0)) -> QWidget:
        """Appends a child widget to the card's internal VitreLayout."""
        self._ensure_inner_layout().add_widget(widget, stretch, alignment)
        return widget

    def add_layout(self, layout: QLayout, stretch: int = 0) -> QLayout:
        """Appends a sub-layout to the card's internal VitreLayout."""
        self._ensure_inner_layout().add_layout(layout, stretch)
        return layout

    def add_stretch(self, stretch: int = 1):
        """Appends a stretch item to the card's internal VitreLayout."""
        self._ensure_inner_layout().add_stretch(stretch)
        return self

    def add_spacer(self, **kwargs):
        """Appends a VitreSpacer to the card's internal VitreLayout."""
        return self._ensure_inner_layout().add_spacer(**kwargs)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.update()

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def set_hoverable(self, val: bool):
        self._hoverable = bool(val)
        self.setCursor(QCursor(Qt.PointingHandCursor if val else Qt.ArrowCursor))
        self.setMouseTracking(bool(val))
        self.update()

    def set_radius(self, val: float):
        self._radius = float(val)
        self.update()

    def enterEvent(self, event):
        if self._hoverable:
            self._hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._hoverable:
            self._hovered = False
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self._hoverable and event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._hoverable and self._pressed and event.button() == Qt.LeftButton:
            self._pressed = False
            self.update()
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        palette = getattr(self, "_palette", VitreTheme.current())

        is_active = (self.property("active") in ("true", True)) or getattr(self, "is_open", False) or getattr(self, "active", False)
        var = getattr(self, "_variant", "default")

        if is_active or var in ("accent", "info"):
            accent_q = Colors.to_qcolor(palette.accent)
            bg = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 32 if not is_active else (55 if palette.is_dark else 40))
            border = QColor(accent_q.red(), accent_q.green(), accent_q.blue(), 95 if not is_active else (140 if palette.is_dark else 110))
        elif var == "warning":
            bg = QColor(245, 158, 11, 32)
            border = QColor(245, 158, 11, 105)
        elif var == "success":
            bg = QColor(16, 185, 129, 30)
            border = QColor(52, 211, 153, 105)
        elif var == "danger":
            bg = QColor(239, 68, 68, 32)
            border = QColor(248, 113, 113, 105)
        elif var == "subtle":
            bg = QColor(9, 13, 22, 130) if palette.is_dark else QColor(241, 245, 249, 180)
            border = QColor(255, 255, 255, 20) if palette.is_dark else QColor(0, 0, 0, 20)
        elif self._hoverable:
            if self._pressed:
                bg = Colors.to_qcolor(palette.bg_surface_active)
                border = Colors.to_qcolor(palette.border_bright)
            elif self._hovered:
                bg = Colors.to_qcolor(palette.bg_surface_hover)
                border = Colors.to_qcolor(palette.border_bright)
            else:
                bg = Colors.to_qcolor(palette.bg_card)
                border = Colors.to_qcolor(palette.border)
        else:
            bg = Colors.to_qcolor(palette.bg_card)
            border = Colors.to_qcolor(palette.border)

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        painter.fillPath(path, QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawPath(path)


class VitreSettingRow(QWidget, VitreElementMixin):
    """
    Standard interactive setting row for settings screens and cards.
    Displays an optional leading icon, title, description, and an action widget on the right.
    """
    clicked = Signal()

    def __init__(
        self,
        title: str = "",
        description: str = "",
        icon_name: str = "",
        action_widget: Optional[QWidget] = None,
        clickable: bool = False,
        parent: Optional[QWidget] = None,
        id: Optional[str] = None,
        icon: str = "",
        control: Optional[QWidget] = None,
        **kwargs,
    ):
        super().__init__(parent)
        self.init_element(id or kwargs.pop("id", None))
        self.setObjectName("vitreSettingRow")
        self._action_widget = control if control is not None else action_widget
        self._clickable = bool(clickable) or self._is_toggleable()
        self._hovered = False
        self._pressed = False
        self._icon_name = icon or icon_name

        if self._clickable:
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.setMouseTracking(True)

        self._init_ui(title, description, self._icon_name, self._action_widget)
        self.apply_palette(VitreTheme.current())
        VitreTheme.subscribe(self.apply_palette)

    def _is_toggleable(self) -> bool:
        if not self._action_widget:
            return False
        from PySide6.QtWidgets import QAbstractButton
        if isinstance(self._action_widget, QAbstractButton) and self._action_widget.isCheckable():
            return True
        wtype = type(self._action_widget).__name__.lower()
        if "switch" in wtype:
            return True
        return False

    def closeEvent(self, event):
        VitreTheme.unsubscribe(self.apply_palette)
        super().closeEvent(event)

    def _init_ui(self, title: str, description: str, icon_name: str, action_widget: Optional[QWidget]):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        # Leading Icon (Optional)
        self.lbl_icon = QLabel(self)
        self.lbl_icon.setFixedSize(20, 20)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setVisible(bool(icon_name))
        self.lbl_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.lbl_icon)

        # Text Column (Title + Description)
        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        self.lbl_title = QLabel(title, self)
        self.lbl_title.setFont(QFont("Inter", 11, QFont.Weight.DemiBold))
        self.lbl_title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(description, self)
        self.lbl_desc.setFont(QFont("Inter", 10))
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setVisible(bool(description))
        self.lbl_desc.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(self.lbl_desc)

        layout.addLayout(text_layout, 1)

        # Action Widget (Right-aligned)
        if action_widget:
            layout.addWidget(action_widget, 0, Qt.AlignRight | Qt.AlignVCenter)

    @property
    def title_label(self) -> QLabel:
        return self.lbl_title

    @property
    def desc_label(self) -> QLabel:
        return self.lbl_desc

    @property
    def control(self) -> Optional[QWidget]:
        return self._action_widget

    @property
    def action_widget(self) -> Optional[QWidget]:
        return self._action_widget

    def set_action_widget(self, widget: QWidget):
        if self._action_widget:
            self.layout().removeWidget(self._action_widget)
        self._action_widget = widget
        if widget:
            self.layout().addWidget(widget, 0, Qt.AlignRight | Qt.AlignVCenter)
        if self._is_toggleable():
            self._clickable = True
            self.setCursor(QCursor(Qt.PointingHandCursor))
            self.setMouseTracking(True)

    def set_title(self, text: str):
        self.lbl_title.setText(text)

    def set_description(self, text: str):
        self.lbl_desc.setText(text)
        self.lbl_desc.setVisible(bool(text))

    def retranslate_ui(self, title: str = "", description: Optional[str] = None):
        """Dynamic retranslation helper updating title and optional description."""
        if title:
            self.set_title(title)
        if description is not None:
            self.set_description(description)

    def set_icon(self, icon_name: str):
        self._icon_name = icon_name
        self.lbl_icon.setVisible(bool(icon_name))
        self._update_icon()

    def _update_icon(self):
        if not self._icon_name:
            return
        palette = getattr(self, "_palette", VitreTheme.current())
        accent = palette.accent
        self.lbl_icon.setPixmap(SvgIconHelper.pixmap(self._icon_name, accent, 18))

    def enterEvent(self, event):
        if self._clickable:
            self._hovered = True
            self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._clickable:
            self._hovered = False
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self._clickable and event.button() == Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._clickable and self._pressed and event.button() == Qt.LeftButton:
            self._pressed = False
            self.update()
            if self._is_toggleable() and self._action_widget and self._action_widget.isEnabled():
                if hasattr(self._action_widget, "toggle"):
                    self._action_widget.toggle()
                elif hasattr(self._action_widget, "click"):
                    self._action_widget.click()
                elif hasattr(self._action_widget, "setChecked") and hasattr(self._action_widget, "isChecked"):
                    self._action_widget.setChecked(not self._action_widget.isChecked())
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        if self._clickable and (self._hovered or self._pressed):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            palette = getattr(self, "_palette", VitreTheme.current())
            bg = Colors.to_qcolor(palette.bg_surface_active if self._pressed else palette.bg_surface_hover)
            path = QPainterPath()
            path.addRoundedRect(QRectF(0, 0, self.width(), self.height()), 6.0, 6.0)
            painter.fillPath(path, QBrush(bg))
        super().paintEvent(event)

    def apply_palette(self, palette: VitrePalette):
        self._palette = palette
        self.lbl_title.setStyleSheet(f"color: {palette.text_primary}; background: transparent; border: none;")
        self.lbl_desc.setStyleSheet(f"color: {palette.text_secondary}; background: transparent; border: none;")
        self._update_icon()
        if self._action_widget and hasattr(self._action_widget, "apply_palette") and callable(self._action_widget.apply_palette):
            try:
                self._action_widget.apply_palette(palette)
            except Exception:
                pass


class VitreSettingCard(VitreCard):
    """
    Frosted container card specially tailored for grouping settings rows with separators.
    """
    def __init__(
        self,
        title: str = "",
        description: str = "",
        parent: Optional[QWidget] = None,
        radius: float = 12.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        self._rows: List[QWidget] = []
        self._separators: List[QFrame] = []
        super().__init__(parent=parent, radius=radius, id=id, **kwargs)
        self.setObjectName("vitreSettingCard")

        self._content_layout = QVBoxLayout(self)
        self._content_layout.setContentsMargins(14, 14, 14, 14)
        self._content_layout.setSpacing(6)

        # Optional Card Header
        self.lbl_header_title = QLabel(title, self)
        self.lbl_header_title.setFont(QFont("Inter", 12, QFont.Weight.Bold))
        self.lbl_header_title.setVisible(bool(title))
        self._content_layout.addWidget(self.lbl_header_title)

        self.lbl_header_desc = QLabel(description, self)
        self.lbl_header_desc.setFont(QFont("Inter", 10))
        self.lbl_header_desc.setWordWrap(True)
        self.lbl_header_desc.setVisible(bool(description))
        self._content_layout.addWidget(self.lbl_header_desc)

        if title or description:
            self._content_layout.addSpacing(4)

        self.apply_palette(VitreTheme.current())

    @property
    def title(self) -> str:
        return self.lbl_header_title.text()

    @property
    def description(self) -> str:
        return self.lbl_header_desc.text()

    def retranslate_ui(self, title: str = "", description: Optional[str] = None):
        """Dynamic retranslation helper updating header title and optional description."""
        if title:
            self.lbl_header_title.setText(title)
            self.lbl_header_title.setVisible(True)
        if description is not None:
            self.lbl_header_desc.setText(description)
            self.lbl_header_desc.setVisible(bool(description))

    @property
    def rows(self) -> List[QWidget]:
        return list(self._rows)

    def add_row(self, row: QWidget):
        """Adds a row widget with an automatic separator if not the first row."""
        if self._rows:
            self.add_separator()
        self._rows.append(row)
        self._content_layout.addWidget(row)

    def add_setting(
        self,
        title: Union[str, QWidget] = "",
        description: str = "",
        icon_name: str = "",
        action_widget: Optional[QWidget] = None,
        clickable: bool = False,
        icon: str = "",
        control: Optional[QWidget] = None,
        **kwargs,
    ) -> VitreSettingRow:
        """Ergonomic factory to create and append a VitreSettingRow, or append an existing row."""
        if isinstance(title, QWidget):
            self.add_row(title)
            return title
        row = VitreSettingRow(
            title=title,
            description=description,
            icon_name=icon or icon_name,
            action_widget=control if control is not None else action_widget,
            clickable=clickable,
            parent=self,
            **kwargs,
        )
        self.add_row(row)
        return row

    def add_separator(self) -> QFrame:
        palette = getattr(self, "_palette", VitreTheme.current())
        line = QFrame(self)
        line.setFrameShape(QFrame.HLine)
        line.setFixedHeight(1)
        sep_col = palette.border
        line.setStyleSheet(f"background-color: {sep_col}; border: none; max-height: 1px;")
        self._separators.append(line)
        self._content_layout.addWidget(line)
        return line

    def add_widget(self, widget: QWidget):
        """Adds an arbitrary widget to the card."""
        self._content_layout.addWidget(widget)

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        if hasattr(self, "lbl_header_title"):
            self.lbl_header_title.setStyleSheet(f"color: {palette.text_primary}; background: transparent; border: none;")
        if hasattr(self, "lbl_header_desc"):
            self.lbl_header_desc.setStyleSheet(f"color: {palette.text_secondary}; background: transparent; border: none;")
        sep_col = palette.border
        for sep in getattr(self, "_separators", []):
            try:
                sep.setStyleSheet(f"background-color: {sep_col}; border: none; max-height: 1px;")
            except Exception:
                pass
        for row in getattr(self, "_rows", []):
            if hasattr(row, "apply_palette") and callable(row.apply_palette):
                try:
                    row.apply_palette(palette)
                except Exception:
                    pass



class VitreNavCard(VitreCard):
    """
    Modern elevated navigation tile for control centers and dashboard overviews.
    Displays an icon container, title, description, and emits clicked(target_id).
    """
    clicked = Signal(str)

    def __init__(
        self,
        target_id: str,
        icon: str,
        title: str,
        description: str = "",
        parent: Optional[QWidget] = None,
        radius: float = 10.0,
        id: Optional[str] = None,
        **kwargs,
    ):
        self.target_id = target_id
        self._icon_name = icon
        self._title = title
        self._description = description
        super().__init__(parent=parent, hoverable=True, radius=radius, id=id, **kwargs)
        self.setObjectName("vitreNavCard")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)

        self.lbl_icon = QLabel(self)
        self.lbl_icon.setFixedSize(40, 40)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.lbl_icon, 0, Qt.AlignVCenter)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(3)

        self.lbl_title = QLabel(self._title, self)
        self.lbl_title.setFont(QFont("Inter", 11, QFont.Weight.DemiBold))
        self.lbl_title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(self.lbl_title)

        self.lbl_desc = QLabel(self._description, self)
        self.lbl_desc.setFont(QFont("Inter", 10))
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        text_layout.addWidget(self.lbl_desc)

        layout.addLayout(text_layout, 1)

        self.apply_palette(VitreTheme.current())

    def mouseReleaseEvent(self, event):
        if self._hoverable and self._pressed and event.button() == Qt.LeftButton:
            self._pressed = False
            self.update()
            self.clicked.emit(self.target_id)
        else:
            super().mouseReleaseEvent(event)

    def set_title(self, text: str):
        self._title = text
        self.lbl_title.setText(text)

    def set_description(self, text: str):
        self._description = text
        self.lbl_desc.setText(text)

    def retranslate_ui(self, title: str = "", description: Optional[str] = None):
        """Dynamic retranslation helper updating title and optional description."""
        if title:
            self.set_title(title)
        if description is not None:
            self.set_description(description)

    def set_icon(self, icon: str):
        self._icon_name = icon
        self._update_icon()

    def _update_icon(self):
        if not getattr(self, "lbl_icon", None) or not getattr(self, "_icon_name", None):
            return
        palette = getattr(self, "_palette", VitreTheme.current())
        accent = getattr(palette, "accent", "#38bdf8")
        self.lbl_icon.setPixmap(SvgIconHelper.pixmap(self._icon_name, accent, 24))

    def apply_palette(self, palette: VitrePalette):
        super().apply_palette(palette)
        if hasattr(self, "lbl_title"):
            self.lbl_title.setStyleSheet(f"color: {palette.text_primary}; background: transparent; border: none;")
        if hasattr(self, "lbl_desc"):
            self.lbl_desc.setStyleSheet(f"color: {palette.text_secondary}; background: transparent; border: none;")
        self._update_icon()

__all__ = ["VitreCard", "VitreSettingRow", "VitreSettingCard", "VitreNavCard"]

