"""
Vitre Desktop Environment - VitreMessageBox
Modern, theme-reactive, frosted-glass acrylic message box and confirmation dialog.
Drop-in replacement for standard Qt QMessageBox.

Features:
  - Live Gaussian-blurred acrylic frosted glass background (SharedBlurProvider)
  - 14px rounded corners with active specular highlight glass border
  - Centered over parent window or desktop container (no Wayland top-left fallback)
  - Dynamic severity badge (Information, Warning, Critical, Question, Save prompt)
  - 100% compatible button enum and return values with QMessageBox.StandardButton
  - Elegant primary, secondary, and destructive button styling with smooth hover states
  - Full keyboard accessibility (Enter/Return triggers default button, Escape cancels)
"""

from typing import Optional, Union, Sequence, Dict, Any
from PySide6.QtWidgets import (
    QDialog, QWidget, QLabel, QPushButton, QFrame, QHBoxLayout, QVBoxLayout,
    QMessageBox, QApplication
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QCursor, QFont, QKeyEvent

from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.core.svgicons import SvgIconHelper
from src.vitre_ui.core.theme import VitreTheme
from src.vitre_shell.core.i18n import _


class VitreMessageBox(VitreDialog):
    """
    Modern frosted-glass acrylic message box and confirmation dialog.
    Drop-in replacement for QMessageBox.
    """

    # Mirror QMessageBox StandardButton enum for 100% drop-in API compatibility
    StandardButton = QMessageBox.StandardButton
    NoButton = QMessageBox.StandardButton.NoButton
    Ok = QMessageBox.StandardButton.Ok
    Save = QMessageBox.StandardButton.Save
    SaveAll = QMessageBox.StandardButton.SaveAll
    Open = QMessageBox.StandardButton.Open
    Yes = QMessageBox.StandardButton.Yes
    YesToAll = QMessageBox.StandardButton.YesToAll
    No = QMessageBox.StandardButton.No
    NoToAll = QMessageBox.StandardButton.NoToAll
    Abort = QMessageBox.StandardButton.Abort
    Retry = QMessageBox.StandardButton.Retry
    Ignore = QMessageBox.StandardButton.Ignore
    Close = QMessageBox.StandardButton.Close
    Cancel = QMessageBox.StandardButton.Cancel
    Discard = QMessageBox.StandardButton.Discard
    Help = QMessageBox.StandardButton.Help
    Apply = QMessageBox.StandardButton.Apply
    Reset = QMessageBox.StandardButton.Reset
    RestoreDefaults = QMessageBox.StandardButton.RestoreDefaults

    # Severity / Message Icon Types
    NoIcon = 0
    Information = 1
    Warning = 2
    Critical = 3
    Question = 4

    def __init__(
        self,
        icon: int = Question,
        title: str = "",
        text: str = "",
        buttons: Union[int, QMessageBox.StandardButton] = QMessageBox.StandardButton.Ok,
        parent: Optional[QWidget] = None,
        default_button: Optional[Union[int, QMessageBox.StandardButton]] = None,
        informative_text: str = "",
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        self.msg_icon = icon
        self.msg_text = text
        self.informative_text = informative_text
        self.button_flags = int(buttons)
        self.default_button_flag = int(default_button) if default_button is not None else None

        self.theme = theme or getattr(parent, "theme", None)
        if self.theme is None and parent is not None and hasattr(parent, "window"):
            self.theme = getattr(parent.window(), "theme", None)

        # Resolve icon name and default title
        icon_name, fallback_title, badge_colors = self._resolve_icon_and_theme(icon)
        dialog_title = title if title else fallback_title

        super().__init__(
            title=dialog_title,
            icon_name=icon_name,
            parent=parent,
            modal=True,
            theme=theme,
            id=id or kwargs.pop("id", None),
            **kwargs,
        )

        self._clicked_button = self.NoButton
        self._button_widgets: Dict[int, QPushButton] = {}
        self._default_btn_widget: Optional[QPushButton] = None

        self.setMinimumWidth(440)
        self.setMaximumWidth(540)
        self.setMinimumHeight(170)

        # Build message box content UI
        self._build_ui(icon_name, badge_colors)
        self.adjustSize()

    def _resolve_icon_and_theme(self, icon: int):
        """Resolves icon name, fallback title, and badge color scheme."""
        is_save_prompt = bool(self.button_flags & int(self.Save))
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")

        if icon == self.Critical:
            # Red / Critical
            fg = "#dc2626" if is_light else "#ef4444"
            bg = "rgba(220, 38, 38, 0.12)" if is_light else "rgba(239, 68, 68, 0.18)"
            border = "rgba(220, 38, 38, 0.35)" if is_light else "rgba(239, 68, 68, 0.45)"
            return ("alert_circle", _("Error"), (fg, bg, border))
        elif icon == self.Warning:
            # Amber / Warning
            fg = "#d97706" if is_light else "#f59e0b"
            bg = "rgba(217, 119, 6, 0.12)" if is_light else "rgba(245, 158, 11, 0.18)"
            border = "rgba(217, 119, 6, 0.35)" if is_light else "rgba(245, 158, 11, 0.45)"
            return ("alert_triangle", _("Warning"), (fg, bg, border))
        elif icon == self.Question:
            if is_save_prompt:
                # Sky / Save Prompt
                fg = "#0284c7" if is_light else "#38bdf8"
                bg = "rgba(2, 132, 199, 0.12)" if is_light else "rgba(56, 189, 248, 0.18)"
                border = "rgba(2, 132, 199, 0.35)" if is_light else "rgba(56, 189, 248, 0.45)"
                return ("save", _("Save Changes?"), (fg, bg, border))
            # Indigo / Question
            fg = "#6366f1" if is_light else "#818cf8"
            bg = "rgba(99, 102, 241, 0.12)" if is_light else "rgba(129, 140, 248, 0.18)"
            border = "rgba(99, 102, 241, 0.35)" if is_light else "rgba(129, 140, 248, 0.45)"
            return ("help", _("Confirm"), (fg, bg, border))
        else:
            # Sky / Information
            fg = "#0284c7" if is_light else "#38bdf8"
            bg = "rgba(2, 132, 199, 0.12)" if is_light else "rgba(56, 189, 248, 0.18)"
            border = "rgba(2, 132, 199, 0.35)" if is_light else "rgba(56, 189, 248, 0.45)"
            return ("info", _("Information"), (fg, bg, border))

    def _build_ui(self, icon_name: str, badge_colors: tuple):
        """Constructs the frosted message box card layout."""
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        is_light = (mode == "light")
        text_primary = "#0f172a" if is_light else "#f8fafc"
        text_secondary = "#475569" if is_light else "#94a3b8"

        self.content_layout.setContentsMargins(20, 18, 20, 20)
        self.content_layout.setSpacing(18)

        # 1. Top row: Frosted icon badge + text block
        top_row = QHBoxLayout()
        top_row.setSpacing(16)
        top_row.setAlignment(Qt.AlignmentFlag.AlignTop)

        fg_col, bg_col, border_col = badge_colors

        # Icon badge
        self.badge_frame = QFrame(self)
        self.badge_frame.setFixedSize(48, 48)
        self.badge_frame.setStyleSheet(f"""
            QFrame {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 14px;
            }}
        """)
        badge_lay = QVBoxLayout(self.badge_frame)
        badge_lay.setContentsMargins(0, 0, 0, 0)
        badge_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        badge_icon_lbl = QLabel(self.badge_frame)
        badge_icon_lbl.setPixmap(SvgIconHelper.pixmap(icon_name, color=fg_col, size=24))
        badge_icon_lbl.setStyleSheet("background: transparent; border: none;")
        badge_lay.addWidget(badge_icon_lbl)
        top_row.addWidget(self.badge_frame, 0, Qt.AlignmentFlag.AlignTop)

        # Text container
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 2, 0, 0)
        text_col.setSpacing(6)

        # Primary message text
        self.lbl_main_text = QLabel(self.msg_text, self)
        self.lbl_main_text.setWordWrap(True)
        self.lbl_main_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_main_text.setStyleSheet(f"""
            QLabel {{
                color: {text_primary};
                font-size: 14px;
                font-weight: 600;
                line-height: 1.4;
                background: transparent;
                border: none;
            }}
        """)
        text_col.addWidget(self.lbl_main_text)

        # Secondary informative text (if any)
        if self.informative_text:
            self.lbl_info_text = QLabel(self.informative_text, self)
            self.lbl_info_text.setWordWrap(True)
            self.lbl_info_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.lbl_info_text.setStyleSheet(f"""
                QLabel {{
                    color: {text_secondary};
                    font-size: 12.5px;
                    font-weight: 400;
                    line-height: 1.45;
                    background: transparent;
                    border: none;
                }}
            """)
            text_col.addWidget(self.lbl_info_text)

        top_row.addLayout(text_col, 1)
        self.content_layout.addLayout(top_row)

        # 2. Bottom button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch(1)

        # Ordered sequence of buttons to display
        button_specs = self._get_button_sequence()
        for btn_enum, btn_label, btn_role in button_specs:
            btn = QPushButton(btn_label, self)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            self._apply_button_style(btn, btn_role, is_light)

            # Check if this button is default
            is_default = False
            if self.default_button_flag is not None and (int(btn_enum) == self.default_button_flag):
                is_default = True
            elif self.default_button_flag is None and btn_role == "primary":
                is_default = True

            if is_default:
                btn.setDefault(True)
                btn.setFocus()
                self._default_btn_widget = btn

            btn.clicked.connect(lambda chk=False, b=btn_enum: self._on_button_clicked(b))
            self._button_widgets[int(btn_enum)] = btn
            btn_row.addWidget(btn)

        self.content_layout.addLayout(btn_row)

    def _get_button_sequence(self):
        """
        Returns list of (StandardButton, Label, Role) ordered according to modern UX:
        Cancel / No on left, Discard in middle, Save / Ok / Yes on right.
        """
        flags = self.button_flags
        sequence = []

        # 1. Cancel / Close / No (ghost secondary)
        if flags & int(self.Cancel):
            sequence.append((self.Cancel, _("Cancel"), "secondary"))
        if flags & int(self.Close) and not (flags & int(self.Cancel)):
            sequence.append((self.Close, _("Close"), "secondary"))
        if flags & int(self.No):
            sequence.append((self.No, _("No"), "secondary"))

        # 2. Discard (destructive / discard changes)
        if flags & int(self.Discard):
            # In Turkish "Kaydetme" (Don't Save) is the clearest wording for save changes prompt
            discard_label = "Kaydetme" if _("Save") == "Kaydet" else _("Discard")
            sequence.append((self.Discard, discard_label, "danger"))

        # 3. Primary action (Save, Ok, Yes, Open)
        if flags & int(self.Yes):
            sequence.append((self.Yes, _("Yes"), "primary"))
        if flags & int(self.Save):
            sequence.append((self.Save, _("Save"), "primary"))
        if flags & int(self.Ok):
            sequence.append((self.Ok, _("OK"), "primary"))
        if flags & int(self.Open):
            sequence.append((self.Open, _("Open"), "primary"))

        # Fallback if no known buttons matched
        if not sequence:
            sequence.append((self.Ok, _("OK"), "primary"))

        return sequence

    def _apply_button_style(self, btn: QPushButton, role: str, is_light: bool):
        """Applies tailored Vitre button styling based on role."""
        if role == "primary":
            btn.setObjectName("vitreMsgBtnPrimary")
            btn.setStyleSheet("""
                QPushButton#vitreMsgBtnPrimary {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0284c7, stop:1 #0ea5e9);
                    color: #ffffff;
                    font-weight: 600;
                    font-size: 13px;
                    border: 1px solid rgba(255, 255, 255, 0.28);
                    border-radius: 8px;
                    padding: 8px 22px;
                    min-width: 80px;
                }
                QPushButton#vitreMsgBtnPrimary:hover {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0369a1, stop:1 #0284c7);
                    border-color: rgba(255, 255, 255, 0.45);
                }
                QPushButton#vitreMsgBtnPrimary:pressed {
                    background: #0369a1;
                }
            """)
        elif role == "danger":
            btn.setObjectName("vitreMsgBtnDanger")
            if is_light:
                btn.setStyleSheet("""
                    QPushButton#vitreMsgBtnDanger {
                        background: rgba(239, 68, 68, 0.10);
                        color: #dc2626;
                        font-weight: 600;
                        font-size: 13px;
                        border: 1px solid rgba(239, 68, 68, 0.35);
                        border-radius: 8px;
                        padding: 8px 20px;
                        min-width: 80px;
                    }
                    QPushButton#vitreMsgBtnDanger:hover {
                        background: rgba(239, 68, 68, 0.18);
                        border-color: rgba(239, 68, 68, 0.55);
                    }
                    QPushButton#vitreMsgBtnDanger:pressed {
                        background: rgba(239, 68, 68, 0.28);
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton#vitreMsgBtnDanger {
                        background: rgba(239, 68, 68, 0.14);
                        color: #fca5a5;
                        font-weight: 600;
                        font-size: 13px;
                        border: 1px solid rgba(239, 68, 68, 0.35);
                        border-radius: 8px;
                        padding: 8px 20px;
                        min-width: 80px;
                    }
                    QPushButton#vitreMsgBtnDanger:hover {
                        background: rgba(239, 68, 68, 0.25);
                        color: #ffffff;
                        border-color: rgba(239, 68, 68, 0.60);
                    }
                    QPushButton#vitreMsgBtnDanger:pressed {
                        background: rgba(239, 68, 68, 0.35);
                    }
                """)
        else:
            # Secondary / ghost button
            btn.setObjectName("vitreMsgBtnSecondary")
            if is_light:
                btn.setStyleSheet("""
                    QPushButton#vitreMsgBtnSecondary {
                        background: rgba(0, 0, 0, 0.05);
                        color: #334155;
                        font-weight: 500;
                        font-size: 13px;
                        border: 1px solid rgba(0, 0, 0, 0.14);
                        border-radius: 8px;
                        padding: 8px 18px;
                        min-width: 80px;
                    }
                    QPushButton#vitreMsgBtnSecondary:hover {
                        background: rgba(0, 0, 0, 0.09);
                        color: #0f172a;
                        border-color: rgba(0, 0, 0, 0.24);
                    }
                    QPushButton#vitreMsgBtnSecondary:pressed {
                        background: rgba(0, 0, 0, 0.12);
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton#vitreMsgBtnSecondary {
                        background: rgba(255, 255, 255, 0.08);
                        color: #e2e8f0;
                        font-weight: 500;
                        font-size: 13px;
                        border: 1px solid rgba(255, 255, 255, 0.16);
                        border-radius: 8px;
                        padding: 8px 18px;
                        min-width: 80px;
                    }
                    QPushButton#vitreMsgBtnSecondary:hover {
                        background: rgba(255, 255, 255, 0.16);
                        color: #ffffff;
                        border-color: rgba(255, 255, 255, 0.30);
                    }
                    QPushButton#vitreMsgBtnSecondary:pressed {
                        background: rgba(255, 255, 255, 0.05);
                    }
                """)

    def _on_button_clicked(self, button_enum: Union[int, QMessageBox.StandardButton]):
        self._clicked_button = button_enum
        if int(button_enum) in (int(self.Save), int(self.Ok), int(self.Yes), int(self.Discard), int(self.Open)):
            self.accept()
        else:
            self.reject()

    def clicked_button(self) -> QMessageBox.StandardButton:
        return self._clicked_button

    def showEvent(self, event):
        self.adjustSize()
        super().showEvent(event)

    def exec(self) -> QMessageBox.StandardButton:
        """Executes the modal dialog and returns the clicked StandardButton."""
        self.adjustSize()
        super().exec()
        if self._clicked_button == self.NoButton:
            # If dialog was closed without clicking a button (e.g. titlebar close or Esc)
            if self.button_flags & int(self.Cancel):
                return self.Cancel
            elif self.button_flags & int(self.Close):
                return self.Close
            elif self.button_flags & int(self.No):
                return self.No
        return self._clicked_button

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self._default_btn_widget:
                self._default_btn_widget.click()
                event.accept()
                return
        elif key == Qt.Key.Key_Escape:
            if self.button_flags & int(self.Cancel):
                self._on_button_clicked(self.Cancel)
                event.accept()
                return
            elif self.button_flags & int(self.Close):
                self._on_button_clicked(self.Close)
                event.accept()
                return
            elif self.button_flags & int(self.No):
                self._on_button_clicked(self.No)
                event.accept()
                return
        super().keyPressEvent(event)

    # -------------------------------------------------------------------------
    # Static Classmethods (Drop-in replacements for QMessageBox static methods)
    # -------------------------------------------------------------------------

    @classmethod
    def question(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        text: str = "",
        buttons: Union[int, QMessageBox.StandardButton] = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        default_button: Optional[Union[int, QMessageBox.StandardButton]] = None,
        theme=None,
    ) -> QMessageBox.StandardButton:
        """Shows modal question message box and returns clicked button."""
        dlg = cls(
            icon=cls.Question,
            title=title,
            text=text,
            buttons=buttons,
            parent=parent,
            default_button=default_button,
            theme=theme,
        )
        return dlg.exec()

    @classmethod
    def information(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        text: str = "",
        buttons: Union[int, QMessageBox.StandardButton] = QMessageBox.StandardButton.Ok,
        default_button: Optional[Union[int, QMessageBox.StandardButton]] = None,
        theme=None,
    ) -> QMessageBox.StandardButton:
        """Shows modal information message box and returns clicked button."""
        dlg = cls(
            icon=cls.Information,
            title=title,
            text=text,
            buttons=buttons,
            parent=parent,
            default_button=default_button,
            theme=theme,
        )
        return dlg.exec()

    @classmethod
    def warning(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        text: str = "",
        buttons: Union[int, QMessageBox.StandardButton] = QMessageBox.StandardButton.Ok,
        default_button: Optional[Union[int, QMessageBox.StandardButton]] = None,
        theme=None,
    ) -> QMessageBox.StandardButton:
        """Shows modal warning message box and returns clicked button."""
        dlg = cls(
            icon=cls.Warning,
            title=title,
            text=text,
            buttons=buttons,
            parent=parent,
            default_button=default_button,
            theme=theme,
        )
        return dlg.exec()

    @classmethod
    def critical(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        text: str = "",
        buttons: Union[int, QMessageBox.StandardButton] = QMessageBox.StandardButton.Ok,
        default_button: Optional[Union[int, QMessageBox.StandardButton]] = None,
        theme=None,
    ) -> QMessageBox.StandardButton:
        """Shows modal critical / error message box and returns clicked button."""
        dlg = cls(
            icon=cls.Critical,
            title=title,
            text=text,
            buttons=buttons,
            parent=parent,
            default_button=default_button,
            theme=theme,
        )
        return dlg.exec()

    @classmethod
    def save_discard_cancel(
        cls,
        parent: Optional[QWidget] = None,
        doc_name: str = "",
        title: Optional[str] = None,
        text: Optional[str] = None,
        theme=None,
    ) -> QMessageBox.StandardButton:
        """
        Specialized, high-aesthetic save confirmation prompt for unsaved document changes.
        Features 'Kaydet' (Save), 'Kaydetme' (Discard), and 'İptal' (Cancel).
        """
        dlg_title = title if title else _("Save Changes?")
        if not text:
            name_str = f"'{doc_name}'" if doc_name else _("Document")
            text = f"{_('Do you want to save changes to')} {name_str}?"

        return cls.question(
            parent=parent,
            title=dlg_title,
            text=text,
            buttons=cls.Save | cls.Discard | cls.Cancel,
            default_button=cls.Save,
            theme=theme,
        )


__all__ = [
    "VitreMessageBox",
]
