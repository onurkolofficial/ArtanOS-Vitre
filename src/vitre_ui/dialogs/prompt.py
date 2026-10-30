# -*- coding: utf-8 -*-
"""
Vitre UI - VitrePromptDialog & VitreInputDialog
Modern, theme-reactive, frosted-glass acrylic input prompt dialogs for Artan Linux.
Drop-in replacement for standard Qt QInputDialog with enhanced Vitre glass styling.

Features:
- Built on VitreDialog (frosted glass acrylic backdrop, active focus border, modal lock)
- Text, password, integer, floating point, and item selection modes
- Classmethods: getText, getInt, getDouble, getItem, prompt
- Enter to confirm, Escape to cancel
- Auto-focuses input field upon opening
"""

from typing import Optional, List, Tuple, Union, Any
from PySide6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QSpinBox, QDoubleSpinBox,
    QComboBox, QPushButton, QApplication
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QCursor, QFont, QKeyEvent

from src.vitre_ui.dialogs.dialog import VitreDialog
from src.vitre_ui.controls.button import VitreButton
from src.vitre_ui.surfaces.layout import VitreRow, VitreColumn
from src.vitre_shell.core.i18n import _
from src.vitre_ui.core.theme import VitreTheme


class VitrePromptDialog(VitreDialog):
    """
    Modern frosted-glass acrylic input prompt dialog matching Vitre aesthetics.
    Drop-in replacement for QInputDialog.
    """

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "",
        label: str = "",
        input_mode: str = "text",  # "text", "password", "int", "double", "item"
        default_value: Any = "",
        items: Optional[List[str]] = None,
        min_value: Optional[Union[int, float]] = None,
        max_value: Optional[Union[int, float]] = None,
        step: Union[int, float] = 1,
        decimals: int = 2,
        theme=None,
        id: Optional[str] = None,
        **kwargs,
    ):
        dlg_title = title if title else _("Input")
        super().__init__(
            title=dlg_title,
            icon_name="edit",
            parent=parent,
            modal=True,
            theme=theme,
            id=id,
            **kwargs,
        )

        self.input_mode = input_mode
        self.prompt_text = label
        self.default_value = default_value
        self.items_list = items or []
        self.min_value = min_value
        self.max_value = max_value
        self.step = step
        self.decimals = decimals

        self.setMinimumWidth(380)
        self.setMaximumWidth(480)

        self._accepted = False
        self._result_value: Any = None

        self._build_ui()
        self.adjustSize()

    def _build_ui(self):
        # 1. Prompt message label
        if self.prompt_text:
            self.lbl_prompt = QLabel(self.prompt_text, self.content_widget)
            self.lbl_prompt.setWordWrap(True)
            self.lbl_prompt.setObjectName("vitrePromptLabel")
            self.content_layout.addWidget(self.lbl_prompt)
        else:
            self.lbl_prompt = None

        # 2. Input control according to mode
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")

        input_bg = "rgba(255, 255, 255, 0.70)" if is_light else "rgba(255, 255, 255, 0.08)"
        input_border = "rgba(0, 0, 0, 0.15)" if is_light else "rgba(255, 255, 255, 0.16)"
        input_fg = "#0f172a" if is_light else "#f8fafc"
        accent_hex = getattr(self.theme, "accent", "#0284c7" if is_light else "#38bdf8") or ("#0284c7" if is_light else "#38bdf8")

        common_input_qss = f"""
            background: {input_bg};
            color: {input_fg};
            border: 1px solid {input_border};
            border-radius: 8px;
            padding: 8px 12px;
            font-size: 13px;
        """
        focus_border = f"border: 1.5px solid {accent_hex};"

        if self.input_mode in ("text", "password"):
            self.input_widget = QLineEdit(self.content_widget)
            self.input_widget.setObjectName("vitrePromptLineEdit")
            self.input_widget.setStyleSheet(f"""
                QLineEdit {{
                    {common_input_qss}
                }}
                QLineEdit:focus {{
                    {focus_border}
                }}
            """)
            if self.default_value is not None:
                self.input_widget.setText(str(self.default_value))
                self.input_widget.selectAll()
            if self.input_mode == "password":
                self.input_widget.setEchoMode(QLineEdit.EchoMode.Password)
            self.input_widget.returnPressed.connect(self._on_accept)
            self.content_layout.addWidget(self.input_widget)

        elif self.input_mode == "int":
            self.input_widget = QSpinBox(self.content_widget)
            self.input_widget.setObjectName("vitrePromptSpinBox")
            min_v = int(self.min_value) if self.min_value is not None else -2147483647
            max_v = int(self.max_value) if self.max_value is not None else 2147483647
            self.input_widget.setRange(min_v, max_v)
            self.input_widget.setSingleStep(int(self.step))
            try:
                self.input_widget.setValue(int(self.default_value))
            except Exception:
                self.input_widget.setValue(0)
            self.input_widget.setStyleSheet(f"""
                QSpinBox {{
                    {common_input_qss}
                }}
                QSpinBox:focus {{
                    {focus_border}
                }}
            """)
            self.content_layout.addWidget(self.input_widget)

        elif self.input_mode == "double":
            self.input_widget = QDoubleSpinBox(self.content_widget)
            self.input_widget.setObjectName("vitrePromptDoubleSpinBox")
            min_v = float(self.min_value) if self.min_value is not None else -1e9
            max_v = float(self.max_value) if self.max_value is not None else 1e9
            self.input_widget.setRange(min_v, max_v)
            self.input_widget.setDecimals(int(self.decimals))
            self.input_widget.setSingleStep(float(self.step))
            try:
                self.input_widget.setValue(float(self.default_value))
            except Exception:
                self.input_widget.setValue(0.0)
            self.input_widget.setStyleSheet(f"""
                QDoubleSpinBox {{
                    {common_input_qss}
                }}
                QDoubleSpinBox:focus {{
                    {focus_border}
                }}
            """)
            self.content_layout.addWidget(self.input_widget)

        elif self.input_mode == "item":
            self.input_widget = QComboBox(self.content_widget)
            self.input_widget.setObjectName("vitrePromptComboBox")
            for it in self.items_list:
                self.input_widget.addItem(str(it))
            if self.default_value in self.items_list:
                self.input_widget.setCurrentText(str(self.default_value))
            elif isinstance(self.default_value, int) and 0 <= self.default_value < len(self.items_list):
                self.input_widget.setCurrentIndex(self.default_value)
            self.input_widget.setStyleSheet(f"""
                QComboBox {{
                    {common_input_qss}
                }}
                QComboBox:focus {{
                    {focus_border}
                }}
            """)
            self.content_layout.addWidget(self.input_widget)

        # 3. Action buttons
        btn_layout = VitreRow()
        btn_layout.setContentsMargins(0, 8, 0, 0)
        btn_layout.setSpacing(8)
        btn_layout.addStretch(1)

        # Cancel button (secondary)
        self.btn_cancel = QPushButton(_("Cancel"), self.content_widget)
        self.btn_cancel.setObjectName("vitrePromptBtnCancel")
        self.btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_cancel)

        # OK button (primary accent)
        self.btn_ok = QPushButton(_("OK"), self.content_widget)
        self.btn_ok.setObjectName("vitrePromptBtnOk")
        self.btn_ok.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self._on_accept)
        btn_layout.addWidget(self.btn_ok)

        self.content_layout.addLayout(btn_layout)
        self._apply_button_styling()

    def _apply_button_styling(self):
        mode = getattr(self.theme, "mode", "dark") if self.theme else "dark"
        if hasattr(mode, "value"):
            mode = mode.value
        is_light = (mode == "light")
        accent_hex = getattr(self.theme, "accent", "#0284c7" if is_light else "#38bdf8") or ("#0284c7" if is_light else "#38bdf8")

        # Cancel button styling
        if is_light:
            cancel_qss = """
                QPushButton#vitrePromptBtnCancel {
                    background: rgba(0, 0, 0, 0.05);
                    color: #334155;
                    font-weight: 500;
                    font-size: 13px;
                    border: 1px solid rgba(0, 0, 0, 0.14);
                    border-radius: 8px;
                    padding: 7px 18px;
                    min-width: 70px;
                }
                QPushButton#vitrePromptBtnCancel:hover {
                    background: rgba(0, 0, 0, 0.09);
                    color: #0f172a;
                    border-color: rgba(0, 0, 0, 0.24);
                }
            """
        else:
            cancel_qss = """
                QPushButton#vitrePromptBtnCancel {
                    background: rgba(255, 255, 255, 0.08);
                    color: #e2e8f0;
                    font-weight: 500;
                    font-size: 13px;
                    border: 1px solid rgba(255, 255, 255, 0.16);
                    border-radius: 8px;
                    padding: 7px 18px;
                    min-width: 70px;
                }
                QPushButton#vitrePromptBtnCancel:hover {
                    background: rgba(255, 255, 255, 0.16);
                    color: #ffffff;
                    border-color: rgba(255, 255, 255, 0.30);
                }
            """
        self.btn_cancel.setStyleSheet(cancel_qss)

        # OK button styling (primary accent)
        ok_qss = f"""
            QPushButton#vitrePromptBtnOk {{
                background: {accent_hex};
                color: #ffffff;
                font-weight: 600;
                font-size: 13px;
                border: 1px solid rgba(255, 255, 255, 0.20);
                border-radius: 8px;
                padding: 7px 20px;
                min-width: 75px;
            }}
            QPushButton#vitrePromptBtnOk:hover {{
                filter: brightness(1.1);
            }}
            QPushButton#vitrePromptBtnOk:pressed {{
                filter: brightness(0.92);
            }}
        """
        self.btn_ok.setStyleSheet(ok_qss)

        # Prompt label color
        if hasattr(self, "lbl_prompt") and self.lbl_prompt:
            label_col = "#0f172a" if is_light else "#e2e8f0"
            self.lbl_prompt.setStyleSheet(f"font-size: 13px; font-weight: 500; color: {label_col}; background: transparent; line-height: 1.4;")

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "input_widget") and self.input_widget:
            self.input_widget.setFocus()

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._on_accept()
            event.accept()
            return
        elif key == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)

    def _on_accept(self):
        self._accepted = True
        if self.input_mode in ("text", "password"):
            self._result_value = self.input_widget.text()
        elif self.input_mode == "int":
            self._result_value = self.input_widget.value()
        elif self.input_mode == "double":
            self._result_value = self.input_widget.value()
        elif self.input_mode == "item":
            self._result_value = self.input_widget.currentText()
        self.accept()

    def value(self) -> Any:
        return self._result_value

    def is_accepted(self) -> bool:
        return self._accepted

    # -------------------------------------------------------------------------
    # Static Classmethods (Drop-in replacements for QInputDialog)
    # -------------------------------------------------------------------------

    @classmethod
    def getText(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        label: str = "",
        echo: QLineEdit.EchoMode = QLineEdit.EchoMode.Normal,
        text: str = "",
        theme=None,
    ) -> Tuple[str, bool]:
        """Shows modal text input prompt and returns (text, ok)."""
        mode = "password" if echo == QLineEdit.EchoMode.Password else "text"
        dlg = cls(
            parent=parent,
            title=title,
            label=label,
            input_mode=mode,
            default_value=text,
            theme=theme,
        )
        ok = (dlg.exec() == QDialog.DialogCode.Accepted)
        val = str(dlg.value() or "") if ok else ""
        return val, ok

    @classmethod
    def getInt(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        label: str = "",
        value: int = 0,
        min_val: int = -2147483647,
        max_val: int = 2147483647,
        step: int = 1,
        theme=None,
    ) -> Tuple[int, bool]:
        """Shows modal integer input prompt and returns (number, ok)."""
        dlg = cls(
            parent=parent,
            title=title,
            label=label,
            input_mode="int",
            default_value=value,
            min_value=min_val,
            max_value=max_val,
            step=step,
            theme=theme,
        )
        ok = (dlg.exec() == QDialog.DialogCode.Accepted)
        val = int(dlg.value()) if ok and dlg.value() is not None else value
        return val, ok

    @classmethod
    def getDouble(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        label: str = "",
        value: float = 0.0,
        min_val: float = -1e9,
        max_val: float = 1e9,
        decimals: int = 2,
        theme=None,
    ) -> Tuple[float, bool]:
        """Shows modal floating point input prompt and returns (number, ok)."""
        dlg = cls(
            parent=parent,
            title=title,
            label=label,
            input_mode="double",
            default_value=value,
            min_value=min_val,
            max_value=max_val,
            decimals=decimals,
            theme=theme,
        )
        ok = (dlg.exec() == QDialog.DialogCode.Accepted)
        val = float(dlg.value()) if ok and dlg.value() is not None else value
        return val, ok

    @classmethod
    def getItem(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        label: str = "",
        items: Optional[List[str]] = None,
        current: int = 0,
        editable: bool = False,
        theme=None,
    ) -> Tuple[str, bool]:
        """Shows modal item selection prompt and returns (selected_text, ok)."""
        items_list = list(items or [])
        cur_val = items_list[current] if 0 <= current < len(items_list) else ""
        dlg = cls(
            parent=parent,
            title=title,
            label=label,
            input_mode="item",
            default_value=cur_val,
            items=items_list,
            theme=theme,
        )
        ok = (dlg.exec() == QDialog.DialogCode.Accepted)
        val = str(dlg.value() or "") if ok else ""
        return val, ok

    @classmethod
    def prompt(
        cls,
        parent: Optional[QWidget] = None,
        title: str = "",
        message: str = "",
        default_text: str = "",
        password: bool = False,
        theme=None,
    ) -> Optional[str]:
        """Convenience method returning user entered text or None if cancelled."""
        echo = QLineEdit.EchoMode.Password if password else QLineEdit.EchoMode.Normal
        text, ok = cls.getText(
            parent=parent,
            title=title,
            label=message,
            echo=echo,
            text=default_text,
            theme=theme,
        )
        return text if ok else None


VitreInputDialog = VitrePromptDialog

__all__ = [
    "VitrePromptDialog",
    "VitreInputDialog",
]
