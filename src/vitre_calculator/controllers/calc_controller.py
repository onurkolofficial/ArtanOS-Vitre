# -*- coding: utf-8 -*-
"""
Vitre Calculator - Calculator Controller (CalculatorController)
Orchestrates communication between UI Views, Mathematical Engine, and Data Storage.
"""

from typing import Optional, List, Dict, Any
from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from ..core.constants import CalcMode, AngleMode
from ..core.calc_engine import CalcEngine
from ..data.models.history_item import HistoryItem
from ..data.storage.history_storage import HistoryStorage


class CalculatorController(QObject):
    """
    Application Controller for Vitre Calculator.
    Binds the mathematical computation engine with persistence and routes UI events.
    """
    mode_changed = Signal(str)          # ("normal" or "advanced")
    history_toggled = Signal(bool)      # (is_open)
    error_occurred = Signal(str)        # (message)

    def __init__(self, engine: Optional[CalcEngine] = None, storage: Optional[HistoryStorage] = None, parent=None):
        super().__init__(parent)
        self.engine = engine or CalcEngine(self)
        self.storage = storage or HistoryStorage()
        self._history_open: bool = False

        self._bind_engine_storage()
        self._load_stored_history()

    def _bind_engine_storage(self):
        """Attaches persistence auto-save to engine history updates."""
        self.engine.history_added.connect(self._on_history_added)

    def _load_stored_history(self):
        """Restores history from disk storage on startup."""
        stored = self.storage.load()
        if stored:
            self.engine.set_history(stored)

    def _on_history_added(self, item: HistoryItem):
        """Persists newly evaluated history item to disk."""
        all_items = [HistoryItem.from_dict(it) for it in self.engine.get_history()]
        self.storage.save(all_items)

    # -------------------------------------------------------------------------
    # Mode & History State
    # -------------------------------------------------------------------------
    @property
    def mode(self) -> str:
        return self.engine.calc_mode

    def set_mode(self, mode: str):
        """Switches between standard and scientific calculation modes."""
        if mode in (CalcMode.NORMAL, CalcMode.ADVANCED):
            self.engine.calc_mode = mode
            self.mode_changed.emit(mode)

    def toggle_history(self) -> bool:
        """Toggles calculation history panel visibility."""
        self._history_open = not self._history_open
        self.history_toggled.emit(self._history_open)
        return self._history_open

    def is_history_open(self) -> bool:
        return self._history_open

    def clear_history(self):
        """Clears both memory and disk calculation history."""
        self.engine.clear_history()
        self.storage.clear()

    # -------------------------------------------------------------------------
    # Keyboard Event Dispatching
    # -------------------------------------------------------------------------
    def handle_key_event(self, event: QKeyEvent) -> bool:
        """
        Processes key event. Returns True if handled, False otherwise.
        """
        key = event.key()
        text = event.text()
        modifiers = event.modifiers()

        # Shortcuts: Ctrl+C, Ctrl+V, Ctrl+H, Ctrl+M
        if modifiers & Qt.ControlModifier:
            if key == Qt.Key_C:
                self.copy_to_clipboard()
                return True
            elif key == Qt.Key_V:
                self.paste_from_clipboard()
                return True
            elif key == Qt.Key_H:
                self.toggle_history()
                return True
            elif key == Qt.Key_M:
                new_mode = CalcMode.NORMAL if self.engine.calc_mode == CalcMode.ADVANCED else CalcMode.ADVANCED
                self.set_mode(new_mode)
                return True

        # F2: Toggle Mode
        if key == Qt.Key_F2:
            new_mode = CalcMode.NORMAL if self.engine.calc_mode == CalcMode.ADVANCED else CalcMode.ADVANCED
            self.set_mode(new_mode)
            return True

        # Escape -> Clear All (C)
        if key == Qt.Key_Escape:
            self.engine.clear_all()
            return True

        # Delete -> Clear Entry (CE)
        if key == Qt.Key_Delete:
            self.engine.clear_entry()
            return True

        # Backspace -> Delete digit
        if key == Qt.Key_Backspace:
            self.engine.backspace()
            return True

        # Return / Enter / Equal -> Calculate (=)
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Equal):
            if text == "=" or key in (Qt.Key_Return, Qt.Key_Enter):
                self.engine.calculate()
                return True

        # Digits 0-9
        if key in (Qt.Key_0, Qt.Key_1, Qt.Key_2, Qt.Key_3, Qt.Key_4,
                   Qt.Key_5, Qt.Key_6, Qt.Key_7, Qt.Key_8, Qt.Key_9):
            self.engine.input_digit(text)
            return True

        # Decimal separator
        if key in (Qt.Key_Period, Qt.Key_Comma) or text in (".", ","):
            self.engine.input_dot()
            return True

        # Basic Operators (+, -, *, /)
        if key == Qt.Key_Plus or text == "+":
            self.engine.input_operator("+")
            return True
        elif key == Qt.Key_Minus or text in ("-", "−"):
            self.engine.input_operator("-")
            return True
        elif key == Qt.Key_Asterisk or text in ("*", "×"):
            self.engine.input_operator("*")
            return True
        elif key == Qt.Key_Slash or text in ("/", "÷"):
            self.engine.input_operator("/")
            return True
        elif text == "%":
            self.engine.apply_percent()
            return True
        elif text == "^":
            self.engine.input_operator("^")
            return True
        elif text == "(":
            self.engine.input_parenthesis("(")
            return True
        elif text == ")":
            self.engine.input_parenthesis(")")
            return True

        return False

    # -------------------------------------------------------------------------
    # Clipboard Helpers
    # -------------------------------------------------------------------------
    def copy_to_clipboard(self):
        text = self.engine.display_text
        if text:
            QApplication.clipboard().setText(text)

    def paste_from_clipboard(self):
        text = QApplication.clipboard().text().strip()
        if not text:
            return
        try:
            float(text.replace(",", "."))
            self.engine._current_input = text.replace(",", ".")
            self.engine._just_calculated = False
            self.engine._is_error = False
            self.engine._emit_display_changed()
        except ValueError:
            pass
