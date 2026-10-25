# -*- coding: utf-8 -*-
"""
Vitre Calculator - Core Mathematical Engine
Safe, precise, AST-based expression evaluation supporting:
- Standard arithmetic operations (+, -, *, /, %, ^, mod)
- Memory management (MC, MR, M+, M-, MS)
- Scientific functions (trig, hyperbolic, log, power, root, factorial, abs)
- Angle modes (DEG / RAD)
- Calculation history recording
- Safe evaluation without arbitrary code execution
"""

import ast
import math
import random
import time
from typing import List, Dict, Optional, Tuple, Any, Union
from PySide6.QtCore import QObject, Signal

from src.vitre_shell.core.i18n import _
from .constants import CalcMode, AngleMode, MAX_INPUT_LENGTH
from ..data.models.history_item import HistoryItem


class CalcEngine(QObject):
    """
    Core calculation engine for Vitre Calculator.
    Handles user inputs, builds expressions, executes safe evaluations,
    and maintains calculation history and memory slots.
    """
    display_changed = Signal(str, str)     # (display_text, expression_text)
    memory_changed = Signal(bool, float)   # (has_memory, memory_value)
    history_changed = Signal(list)         # (history_items)
    history_added = Signal(object)         # (history_item: HistoryItem)
    mode_changed = Signal(str)             # (mode: normal/advanced)
    angle_mode_changed = Signal(str)       # (angle_mode: DEG/RAD)

    MAX_INPUT_LENGTH = MAX_INPUT_LENGTH

    def __init__(self, parent=None):
        super().__init__(parent)
        self._calc_mode = CalcMode.NORMAL
        self._angle_mode = AngleMode.DEG

        self._current_input: str = "0"
        self._expression_tokens: List[str] = []
        self._last_expression_str: str = ""
        self._just_calculated: bool = False
        self._is_error: bool = False
        self._error_message: str = ""

        # Memory store
        self._memory_val: float = 0.0
        self._has_memory: bool = False

        # Calculation history
        self._history: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # Properties & Mode Controls
    # -------------------------------------------------------------------------
    @property
    def calc_mode(self) -> str:
        return self._calc_mode

    @calc_mode.setter
    def calc_mode(self, mode: str):
        if mode in (CalcMode.NORMAL, CalcMode.ADVANCED) and mode != self._calc_mode:
            self._calc_mode = mode
            self.mode_changed.emit(self._calc_mode)

    @property
    def angle_mode(self) -> str:
        return self._angle_mode

    @angle_mode.setter
    def angle_mode(self, mode: str):
        if mode in (AngleMode.DEG, AngleMode.RAD) and mode != self._angle_mode:
            self._angle_mode = mode
            self.angle_mode_changed.emit(self._angle_mode)

    def set_angle_mode(self, mode: str):
        self.angle_mode = mode

    def toggle_angle_mode(self):
        new_mode = AngleMode.RAD if self._angle_mode == AngleMode.DEG else AngleMode.DEG
        self.angle_mode = new_mode

    @property
    def display_text(self) -> str:
        if self._is_error:
            return self._error_message
        return self._current_input

    @property
    def expression_text(self) -> str:
        if self._expression_tokens:
            return self._format_tokens_for_display(self._expression_tokens)
        return self._last_expression_str

    @property
    def has_memory(self) -> bool:
        return self._has_memory

    @property
    def memory_value(self) -> float:
        return self._memory_val

    # -------------------------------------------------------------------------
    # Numeric & Decimal Input
    # -------------------------------------------------------------------------
    def input_digit(self, digit: str):
        """Append a numeric digit (0-9)."""
        if self._is_error or self._just_calculated:
            self._current_input = ""
            self._is_error = False
            self._just_calculated = False

        if len(self._current_input) >= self.MAX_INPUT_LENGTH:
            return

        if self._current_input == "0":
            self._current_input = digit
        elif self._current_input == "-0":
            self._current_input = "-" + digit
        else:
            self._current_input += digit

        self._emit_display_changed()

    def input_dot(self):
        """Add decimal separator."""
        if self._is_error or self._just_calculated:
            self._current_input = "0"
            self._is_error = False
            self._just_calculated = False

        if "." not in self._current_input:
            if not self._current_input:
                self._current_input = "0."
            else:
                self._current_input += "."
            self._emit_display_changed()

    def negate(self):
        """Toggle positive/negative sign of current input."""
        if self._is_error:
            return

        if self._just_calculated:
            self._just_calculated = False

        if self._current_input.startswith("-"):
            self._current_input = self._current_input[1:]
            if not self._current_input:
                self._current_input = "0"
        else:
            if self._current_input != "0":
                self._current_input = "-" + self._current_input

        self._emit_display_changed()

    def backspace(self):
        """Remove last character from active input."""
        if self._is_error or self._just_calculated:
            self.clear_entry()
            return

        if len(self._current_input) > 1:
            self._current_input = self._current_input[:-1]
            if self._current_input == "-":
                self._current_input = "0"
        else:
            self._current_input = "0"

        self._emit_display_changed()

    def clear_entry(self):
        """Clear current entry without resetting expression history."""
        self._current_input = "0"
        self._is_error = False
        self._just_calculated = False
        self._emit_display_changed()

    def clear_all(self):
        """Clear all inputs, expression stack, and error state."""
        self._current_input = "0"
        self._expression_tokens.clear()
        self._last_expression_str = ""
        self._just_calculated = False
        self._is_error = False
        self._error_message = ""
        self._emit_display_changed()

    # -------------------------------------------------------------------------
    # Operators & Parentheses
    # -------------------------------------------------------------------------
    def input_operator(self, op: str):
        """
        Input binary operator (+, -, *, /, %, ^, mod).
        If just calculated, uses previous result as left operand.
        """
        if self._is_error:
            self.clear_all()

        canonical_op = self._canonical_operator(op)

        if self._just_calculated:
            self._just_calculated = False
            self._expression_tokens = [self._current_input, canonical_op]
            self._current_input = "0"
            self._emit_display_changed()
            return

        # If user clicks an operator right after another operator, update the operator
        if self._expression_tokens and self._current_input == "0":
            last_tok = self._expression_tokens[-1]
            if last_tok in ("+", "-", "*", "/", "%", "^", "mod"):
                self._expression_tokens[-1] = canonical_op
                self._emit_display_changed()
                return
            elif last_tok == ")":
                # Operator right after closing parenthesis
                self._expression_tokens.append(canonical_op)
                self._current_input = "0"
                self._emit_display_changed()
                return

        # Append current input and operator
        self._expression_tokens.append(self._current_input)
        self._expression_tokens.append(canonical_op)
        self._current_input = "0"
        self._emit_display_changed()

    def input_parenthesis(self, paren: str):
        """Handle opening '(' and closing ')' parentheses."""
        if self._is_error:
            self.clear_all()

        if paren == "(":
            if self._just_calculated:
                self.clear_all()
            if self._current_input != "0":
                # Implicit multiplication if number precedes '('
                self._expression_tokens.append(self._current_input)
                self._expression_tokens.append("*")
                self._current_input = "0"
            elif self._expression_tokens and self._expression_tokens[-1] == ")":
                self._expression_tokens.append("*")
            self._expression_tokens.append("(")
        elif paren == ")":
            open_count = self._expression_tokens.count("(")
            close_count = self._expression_tokens.count(")")
            if open_count > close_count:
                if self._current_input != "0":
                    self._expression_tokens.append(self._current_input)
                    self._current_input = "0"
                elif self._expression_tokens and self._expression_tokens[-1] in ("+", "-", "*", "/", "%", "^", "mod"):
                    self._expression_tokens.append("0")
                self._expression_tokens.append(")")

        self._emit_display_changed()

    def input_constant(self, name: str):
        """Inject mathematical constants (pi, e, phi, rand)."""
        if self._is_error or self._just_calculated:
            self._current_input = "0"
            self._is_error = False
            self._just_calculated = False

        if name.lower() in ("pi", "π"):
            val = math.pi
        elif name.lower() in ("e", "euler"):
            val = math.e
        elif name.lower() in ("phi", "φ"):
            val = (1.0 + math.sqrt(5.0)) / 2.0
        elif name.lower() in ("rand", "random"):
            val = random.random()
        else:
            return

        self._current_input = self._format_number(val)
        self._emit_display_changed()

    # -------------------------------------------------------------------------
    # Percentage Calculation
    # -------------------------------------------------------------------------
    def apply_percent(self):
        """
        Standard percent behavior:
        - If expression is `A + B%`, evaluates as `A + (A * B / 100)`
        - If expression is `A * B%`, evaluates as `A * (B / 100)`
        - Standalone `B%` evaluates as `B / 100`
        """
        if self._is_error:
            return

        try:
            curr_val = float(self._current_input)
        except ValueError:
            return

        if self._expression_tokens:
            last_op = self._expression_tokens[-1]
            if last_op in ("+", "-"):
                # Find preceding operand
                try:
                    left_val = float(self._expression_tokens[-2])
                    percent_val = left_val * (curr_val / 100.0)
                    self._current_input = self._format_number(percent_val)
                    self._emit_display_changed()
                    return
                except Exception:
                    pass
            elif last_op in ("*", "/"):
                percent_val = curr_val / 100.0
                self._current_input = self._format_number(percent_val)
                self._emit_display_changed()
                return

        # Standalone
        percent_val = curr_val / 100.0
        self._current_input = self._format_number(percent_val)
        self._emit_display_changed()

    # -------------------------------------------------------------------------
    # Unary & Scientific Functions
    # -------------------------------------------------------------------------
    def apply_unary(self, func_name: str):
        """
        Applies mathematical unary function to active input value.
        Supports roots, powers, trig, log, hyperbolic, factorial, etc.
        """
        if self._is_error:
            return

        try:
            val = float(self._current_input)
        except ValueError:
            self._set_error(_("Invalid input"))
            return

        try:
            result = self._evaluate_unary(func_name, val)
            self._current_input = self._format_number(result)
            self._just_calculated = False
            self._emit_display_changed()
        except ZeroDivisionError:
            self._set_error(_("Cannot divide by zero"))
        except ValueError as ve:
            self._set_error(_("Invalid input"))
        except OverflowError:
            self._set_error(_("Overflow"))
        except Exception as e:
            self._set_error(_("Error"))

    def _evaluate_unary(self, func: str, x: float) -> float:
        f = func.lower().strip()
        # Basic Powers & Roots
        if f in ("sqr", "x2", "x^2", "square"):
            return x * x
        elif f in ("cube", "x3", "x^3"):
            return x * x * x
        elif f in ("sqrt", "√", "root"):
            if x < 0:
                raise ValueError("Cannot calculate square root of negative number")
            return math.sqrt(x)
        elif f in ("cbrt", "3√", "cuberoot"):
            return math.copysign(math.pow(abs(x), 1.0 / 3.0), x)
        elif f in ("recip", "1/x", "inverse"):
            if x == 0:
                raise ZeroDivisionError()
            return 1.0 / x
        elif f in ("abs", "|x|"):
            return abs(x)
        elif f in ("fact", "n!", "x!", "factorial"):
            if x < 0 or not x.is_integer() or x > 170:
                raise ValueError("Factorial out of range or not an integer")
            return float(math.factorial(int(x)))

        # Exponentials & Logarithms
        elif f in ("exp", "e^x", "ex"):
            return math.exp(x)
        elif f in ("10^x", "10x", "ten_pow"):
            return math.pow(10.0, x)
        elif f in ("2^x", "2x", "two_pow"):
            return math.pow(2.0, x)
        elif f in ("ln", "log_e"):
            if x <= 0:
                raise ValueError("Logarithm of non-positive number")
            return math.log(x)
        elif f in ("log", "log10"):
            if x <= 0:
                raise ValueError("Logarithm of non-positive number")
            return math.log10(x)
        elif f in ("log2",):
            if x <= 0:
                raise ValueError("Logarithm of non-positive number")
            return math.log2(x)

        # Trigonometry (with DEG / RAD awareness)
        elif f in ("sin", "cos", "tan"):
            rad = math.radians(x) if self._angle_mode == AngleMode.DEG else x
            if f == "sin":
                val = math.sin(rad)
                # Snap near-zero for degree multiples of 180
                if self._angle_mode == AngleMode.DEG and abs(x % 180) < 1e-11:
                    val = 0.0
                return val
            elif f == "cos":
                val = math.cos(rad)
                # Snap near-zero for degree 90, 270...
                if self._angle_mode == AngleMode.DEG and abs((x - 90) % 180) < 1e-11:
                    val = 0.0
                return val
            elif f == "tan":
                if self._angle_mode == AngleMode.DEG and abs((x - 90) % 180) < 1e-11:
                    raise ZeroDivisionError("Tangent undefined at 90° + k*180°")
                val = math.tan(rad)
                if self._angle_mode == AngleMode.DEG and abs(x % 180) < 1e-11:
                    val = 0.0
                return val

        elif f in ("asin", "acos", "atan"):
            if f == "asin":
                if not -1.0 <= x <= 1.0:
                    raise ValueError("Domain error for asin")
                rad = math.asin(x)
            elif f == "acos":
                if not -1.0 <= x <= 1.0:
                    raise ValueError("Domain error for acos")
                rad = math.acos(x)
            elif f == "atan":
                rad = math.atan(x)
            return math.degrees(rad) if self._angle_mode == AngleMode.DEG else rad

        # Hyperbolic
        elif f in ("sinh",):
            return math.sinh(x)
        elif f in ("cosh",):
            return math.cosh(x)
        elif f in ("tanh",):
            return math.tanh(x)
        elif f in ("asinh",):
            return math.asinh(x)
        elif f in ("acosh",):
            if x < 1.0:
                raise ValueError("Domain error for acosh")
            return math.acosh(x)
        elif f in ("atanh",):
            if not -1.0 < x < 1.0:
                raise ValueError("Domain error for atanh")
            return math.atanh(x)

        raise ValueError(f"Unknown unary function: {func}")

    # -------------------------------------------------------------------------
    # Evaluation (= Equals)
    # -------------------------------------------------------------------------
    def calculate(self):
        """
        Evaluates the accumulated expression tokens and current input.
        Updates display, saves to history, and emits signals.
        """
        if self._is_error:
            return

        tokens = list(self._expression_tokens)
        if tokens and tokens[-1] == ")":
            if self._current_input != "0":
                tokens.append("*")
                tokens.append(self._current_input)
        elif self._current_input != "0" or not tokens:
            tokens.append(self._current_input)
        elif tokens and tokens[-1] in ("+", "-", "*", "/", "%", "^", "mod"):
            # If expression ends with operator, complete with current_input
            tokens.append(self._current_input)

        if not tokens:
            return

        # Auto-close unclosed parentheses
        open_count = tokens.count("(")
        close_count = tokens.count(")")
        if open_count > close_count:
            tokens.extend([")"] * (open_count - close_count))

        expr_str = self._format_tokens_for_eval(tokens)
        display_expr_str = self._format_tokens_for_display(tokens)

        try:
            result_val = self._safe_eval(expr_str)
            result_formatted = self._format_number(result_val)

            # Store history item
            hist_model = HistoryItem(
                expression=display_expr_str,
                result=result_formatted,
                timestamp=time.strftime("%H:%M:%S"),
                mode=self._calc_mode,
                angle_mode=self._angle_mode
            )
            self._history.insert(0, hist_model.to_dict())
            # Limit history to 100 items
            if len(self._history) > 100:
                self._history.pop()
            self.history_changed.emit(self._history)
            self.history_added.emit(hist_model)

            self._last_expression_str = f"{display_expr_str} ="
            self._current_input = result_formatted
            self._expression_tokens.clear()
            self._just_calculated = True
            self._is_error = False

            self._emit_display_changed()

        except ZeroDivisionError:
            self._set_error(_("Cannot divide by zero"))
        except OverflowError:
            self._set_error(_("Overflow"))
        except (ValueError, SyntaxError) as e:
            self._set_error(_("Invalid input"))
        except Exception as e:
            self._set_error(_("Error"))

    # -------------------------------------------------------------------------
    # Memory Slots (MC, MR, M+, M-, MS)
    # -------------------------------------------------------------------------
    def memory_clear(self):
        """MC: Clear stored memory value."""
        self._memory_val = 0.0
        self._has_memory = False
        self.memory_changed.emit(self._has_memory, self._memory_val)

    def memory_recall(self):
        """MR: Recall stored memory value into current input."""
        if self._has_memory:
            self._current_input = self._format_number(self._memory_val)
            self._just_calculated = False
            self._is_error = False
            self._emit_display_changed()

    def memory_store(self):
        """MS: Store active input value into memory."""
        if self._is_error:
            return
        try:
            val = float(self._current_input)
            self._memory_val = val
            self._has_memory = True
            self._just_calculated = True
            self.memory_changed.emit(self._has_memory, self._memory_val)
        except ValueError:
            pass

    def memory_add(self):
        """M+: Add active input value to stored memory."""
        if self._is_error:
            return
        try:
            val = float(self._current_input)
            self._memory_val += val
            self._has_memory = True
            self._just_calculated = True
            self.memory_changed.emit(self._has_memory, self._memory_val)
        except ValueError:
            pass

    def memory_subtract(self):
        """M-: Subtract active input value from stored memory."""
        if self._is_error:
            return
        try:
            val = float(self._current_input)
            self._memory_val -= val
            self._has_memory = True
            self._just_calculated = True
            self.memory_changed.emit(self._has_memory, self._memory_val)
        except ValueError:
            pass

    # -------------------------------------------------------------------------
    # History Management
    # -------------------------------------------------------------------------
    def get_history(self) -> List[Dict[str, Any]]:
        return list(self._history)

    def set_history(self, items: List[Any]):
        """Populates the history tape from stored items."""
        self._history = [
            it.to_dict() if hasattr(it, "to_dict") else dict(it) for it in items
        ]
        self.history_changed.emit(self._history)

    def clear_history(self):
        self._history.clear()
        self.history_changed.emit(self._history)

    def recall_history_item(self, item: Dict[str, Any], load_expression: bool = False):
        """Restore history result or expression to active calculation."""
        if load_expression and "expression" in item:
            # Parse tokens or reset
            self.clear_all()
            self._current_input = item.get("result", "0")
            self._last_expression_str = item.get("expression", "")
        else:
            self._current_input = item.get("result", "0")
            self._just_calculated = False
            self._is_error = False
        self._emit_display_changed()

    # -------------------------------------------------------------------------
    # Internal Helpers & Safe AST Parser
    # -------------------------------------------------------------------------
    def _emit_display_changed(self):
        self.display_changed.emit(self.display_text, self.expression_text)

    def _set_error(self, message: str):
        self._is_error = True
        self._error_message = message
        self._expression_tokens.clear()
        self._emit_display_changed()

    def _canonical_operator(self, op: str) -> str:
        mapping = {
            "+": "+",
            "-": "-", "−": "-",
            "*": "*", "×": "*", "x": "*",
            "/": "/", "÷": "/",
            "%": "%", "mod": "mod",
            "^": "^", "**": "^",
        }
        return mapping.get(op.strip(), op.strip())

    def _format_tokens_for_display(self, tokens: List[str]) -> str:
        display_map = {
            "*": "×",
            "/": "÷",
            "-": "−",
            "^": "^",
            "mod": "mod",
        }
        parts = []
        for t in tokens:
            parts.append(display_map.get(t, t))
        return " ".join(parts)

    def _format_tokens_for_eval(self, tokens: List[str]) -> str:
        eval_parts = []
        for t in tokens:
            if t == "^":
                eval_parts.append("**")
            elif t == "mod":
                eval_parts.append("%")
            else:
                eval_parts.append(t)
        return " ".join(eval_parts)

    def _format_number(self, val: float) -> str:
        if math.isnan(val):
            return _("Not a number")
        if math.isinf(val):
            return _("Infinity")

        # Snap very close floats (e.g. 0.30000000000000004 -> 0.3)
        rounded = round(val, 12)
        if abs(rounded - round(rounded)) < 1e-12:
            return str(int(round(rounded)))

        # Scientific notation for huge or tiny magnitudes
        abs_v = abs(val)
        if abs_v >= 1e15 or (0 < abs_v < 1e-9):
            return f"{val:.6e}".replace("e+0", "e+").replace("e-0", "e-")

        # Format float and strip trailing zeroes
        s = f"{rounded:.10f}".rstrip("0").rstrip(".")
        return s

    def _safe_eval(self, expr_str: str) -> float:
        """
        Safely evaluates mathematical expressions using Python AST.
        Strict whitelist: only binary operations, unary operations,
        numbers, and safe constants. No arbitrary code execution.
        """
        tree = ast.parse(expr_str, mode="eval")

        def _eval_node(node):
            if isinstance(node, ast.Expression):
                return _eval_node(node.body)
            elif isinstance(node, ast.Constant):
                if isinstance(node.value, (int, float)):
                    return float(node.value)
                raise ValueError("Unsupported constant type")
            elif hasattr(ast, "Num") and isinstance(node, getattr(ast, "Num")):  # Old Python fallback
                return float(node.n)
            elif isinstance(node, ast.UnaryOp):
                operand = _eval_node(node.operand)
                if isinstance(node.op, ast.UAdd):
                    return +operand
                elif isinstance(node.op, ast.USub):
                    return -operand
                raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
            elif isinstance(node, ast.BinOp):
                left = _eval_node(node.left)
                right = _eval_node(node.right)
                if isinstance(node.op, ast.Add):
                    return left + right
                elif isinstance(node.op, ast.Sub):
                    return left - right
                elif isinstance(node.op, ast.Mult):
                    return left * right
                elif isinstance(node.op, ast.Div):
                    if right == 0:
                        raise ZeroDivisionError("Division by zero")
                    return left / right
                elif isinstance(node.op, ast.Mod):
                    if right == 0:
                        raise ZeroDivisionError("Modulo by zero")
                    return left % right
                elif isinstance(node.op, ast.Pow):
                    # Guard against astronomical powers that freeze CPU
                    if left == 0 and right < 0:
                        raise ZeroDivisionError("0 cannot be raised to negative power")
                    if abs(right) > 10000 or (abs(left) > 10 and right > 300):
                        raise OverflowError("Exponent too large")
                    return math.pow(left, right)
                raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
            else:
                raise ValueError(f"Unsupported syntax in expression: {type(node).__name__}")

        return float(_eval_node(tree))


def evaluate_expression(expr_str: str) -> str:
    """
    Directly evaluates a mathematical expression string and returns the formatted result.
    Supports symbols like 'x', 'X', '×', '÷', '^', and auto-formats integers and floats.
    """
    if not expr_str or not expr_str.strip():
        raise ValueError(_("Empty expression"))

    import re
    s = expr_str.strip()

    # Normalize unicode multiplication and division symbols
    s = s.replace("×", "*").replace("÷", "/")
    s = s.replace("^", "**")

    # Replace 'x' or 'X' when acting as multiplication operator
    # E.g. '2x10' -> '2*10', '(2x10)' -> '(2*10)', '2 x 10' -> '2 * 10'
    s = re.sub(r'(?<=[0-9\)])\s*[xX]\s*(?=[0-9\(])', '*', s)
    s = re.sub(r'\s+[xX]\s+', ' * ', s)

    # Clean up whitespace
    s = re.sub(r'\s+', ' ', s)

    engine = CalcEngine()
    val = engine._safe_eval(s)
    return engine._format_number(val)
