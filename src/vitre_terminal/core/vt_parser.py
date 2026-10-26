# -*- coding: utf-8 -*-
"""
Vitre Terminal - Core Subsystem: ANSI / VT100 / xterm Parser & Screen Buffer
Parses ANSI escape codes, TrueColor RGB, SGR attributes, and manages terminal lines and cells.
"""

import re
import codecs
from typing import List, Optional, Tuple, Callable
from dataclasses import dataclass
from PySide6.QtGui import QColor


# 256-Color Lookup Table Generator
def _build_256_palette() -> List[Tuple[int, int, int]]:
    palette = []
    # 0-15: Standard 16 colors (fallback placeholders, replaced dynamically by theme)
    std_16 = [
        (0, 0, 0), (205, 0, 0), (0, 205, 0), (205, 205, 0),
        (0, 0, 238), (205, 0, 205), (0, 205, 205), (229, 229, 229),
        (127, 127, 127), (255, 0, 0), (0, 255, 0), (255, 255, 0),
        (92, 92, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255)
    ]
    palette.extend(std_16)
    
    # 16-231: 6x6x6 Color Cube
    steps = [0, 95, 135, 175, 215, 255]
    for r in steps:
        for g in steps:
            for b in steps:
                palette.append((r, g, b))
                
    # 232-255: Grayscale 24 steps
    for i in range(24):
        v = 8 + i * 10
        palette.append((v, v, v))
        
    return palette

PALETTE_256 = _build_256_palette()


@dataclass
class TerminalChar:
    """Represents a single character cell with formatting attributes."""
    char: str = " "
    fg: Optional[QColor] = None       # None means default theme foreground
    bg: Optional[QColor] = None       # None means default theme background
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False
    invert: bool = False
    strikethrough: bool = False

    def copy(self) -> 'TerminalChar':
        return TerminalChar(
            char=self.char,
            fg=QColor(self.fg) if self.fg else None,
            bg=QColor(self.bg) if self.bg else None,
            bold=self.bold,
            dim=self.dim,
            italic=self.italic,
            underline=self.underline,
            invert=self.invert,
            strikethrough=self.strikethrough
        )


class TerminalLine:
    """Represents a single row of cells in the terminal buffer."""
    def __init__(self, cols: int = 80):
        self.cells: List[TerminalChar] = [TerminalChar() for _ in range(cols)]

    def ensure_width(self, cols: int):
        current_len = len(self.cells)
        if current_len < cols:
            self.cells.extend([TerminalChar() for _ in range(cols - current_len)])

    def get_text(self) -> str:
        return "".join(c.char for c in self.cells).rstrip()

    def clear(self, start: int = 0, end: Optional[int] = None, template: Optional[TerminalChar] = None):
        if end is None:
            end = len(self.cells)
        start = max(0, start)
        end = min(len(self.cells), end)
        for i in range(start, end):
            if template:
                self.cells[i] = template.copy()
                self.cells[i].char = " "
            else:
                self.cells[i] = TerminalChar()


class TerminalBuffer:
    """
    Maintains the screen matrix, scrollback history lines, and cursor coordinates.
    """
    def __init__(self, cols: int = 80, rows: int = 24, max_scrollback: int = 10000):
        self.cols = max(10, cols)
        self.rows = max(4, rows)
        self.max_scrollback = max_scrollback
        
        # History lines (above current screen)
        self.history: List[TerminalLine] = []
        
        # Active screen rows
        self.screen: List[TerminalLine] = [TerminalLine(self.cols) for _ in range(self.rows)]
        
        # Cursor position (0-indexed)
        self.cursor_x = 0
        self.cursor_y = 0
        self.saved_cursor = (0, 0)
        self.cursor_visible = True
        
        # Current active text formatting state
        self.current_attr = TerminalChar()
        
        # Callbacks
        self.on_title_changed: Optional[Callable[[str], None]] = None
        self.on_bell: Optional[Callable[[], None]] = None

    def resize(self, new_cols: int, new_rows: int):
        """Resizes the terminal screen matrix."""
        new_cols = max(10, new_cols)
        new_rows = max(4, new_rows)
        
        if new_cols == self.cols and new_rows == self.rows:
            return

        self.cols = new_cols
        
        # Ensure all existing lines match new width
        for line in self.history:
            line.ensure_width(self.cols)
        for line in self.screen:
            line.ensure_width(self.cols)
            
        # Adjust row count
        if new_rows > self.rows:
            for _ in range(new_rows - self.rows):
                self.screen.append(TerminalLine(self.cols))
        elif new_rows < self.rows:
            # Move excess top rows into history
            diff = self.rows - new_rows
            for _ in range(diff):
                if self.screen:
                    self.history.append(self.screen.pop(0))
            self._trim_history()
            
        self.rows = new_rows
        self.cursor_x = min(self.cursor_x, self.cols - 1)
        self.cursor_y = min(self.cursor_y, self.rows - 1)

    def _trim_history(self):
        if len(self.history) > self.max_scrollback:
            self.history = self.history[-self.max_scrollback:]

    def scroll_up(self, count: int = 1):
        """Scrolls active screen up by count lines, pushing top lines into history."""
        for _ in range(count):
            if self.screen:
                self.history.append(self.screen.pop(0))
                self.screen.append(TerminalLine(self.cols))
        self._trim_history()

    def clear_screen(self, mode: int = 2):
        """
        mode 0: clear from cursor to end
        mode 1: clear from beginning to cursor
        mode 2: clear entire screen
        mode 3: clear screen + scrollback history
        """
        if mode == 0:
            if 0 <= self.cursor_y < len(self.screen):
                self.screen[self.cursor_y].clear(start=self.cursor_x, template=self.current_attr)
            for y in range(self.cursor_y + 1, self.rows):
                self.screen[y].clear(template=self.current_attr)
        elif mode == 1:
            for y in range(0, self.cursor_y):
                self.screen[y].clear(template=self.current_attr)
            if 0 <= self.cursor_y < len(self.screen):
                self.screen[self.cursor_y].clear(start=0, end=self.cursor_x + 1, template=self.current_attr)
        elif mode == 2:
            for y in range(self.rows):
                self.screen[y].clear(template=self.current_attr)
            self.cursor_x = 0
            self.cursor_y = 0
        elif mode == 3:
            self.history.clear()
            for y in range(self.rows):
                self.screen[y].clear(template=self.current_attr)
            self.cursor_x = 0
            self.cursor_y = 0

    def clear_line(self, mode: int = 0):
        """
        mode 0: clear from cursor to end of line
        mode 1: clear from start of line to cursor
        mode 2: clear entire line
        """
        if 0 <= self.cursor_y < len(self.screen):
            line = self.screen[self.cursor_y]
            if mode == 0:
                line.clear(start=self.cursor_x, template=self.current_attr)
            elif mode == 1:
                line.clear(start=0, end=self.cursor_x + 1, template=self.current_attr)
            elif mode == 2:
                line.clear(template=self.current_attr)

    def write_char(self, ch: str):
        """Places a single character at current cursor position and advances cursor."""
        if ch == "\r":
            self.cursor_x = 0
            return
        elif ch == "\n":
            self.cursor_y += 1
            if self.cursor_y >= self.rows:
                self.cursor_y = self.rows - 1
                self.scroll_up(1)
            return
        elif ch == "\b":
            self.cursor_x = max(0, self.cursor_x - 1)
            return
        elif ch == "\t":
            next_tab = (self.cursor_x // 8 + 1) * 8
            self.cursor_x = min(next_tab, self.cols - 1)
            return
        elif ch == "\a":  # Bell
            if self.on_bell:
                self.on_bell()
            return

        # Advance row if at right edge
        if self.cursor_x >= self.cols:
            self.cursor_x = 0
            self.cursor_y += 1
            if self.cursor_y >= self.rows:
                self.cursor_y = self.rows - 1
                self.scroll_up(1)

        # Place character
        if 0 <= self.cursor_y < len(self.screen):
            line = self.screen[self.cursor_y]
            line.ensure_width(self.cols)
            cell = self.current_attr.copy()
            cell.char = ch
            line.cells[self.cursor_x] = cell

        self.cursor_x += 1

    def get_all_lines(self) -> List[TerminalLine]:
        """Returns history lines + active screen lines."""
        return self.history + self.screen

    def get_full_plain_text(self) -> str:
        """Returns plain text of full history and active screen."""
        lines = [line.get_text() for line in self.get_all_lines()]
        return "\n".join(lines)


class VtParser:
    """
    State machine parser for ANSI escape codes and terminal stream data.
    """
    def __init__(self, buffer: TerminalBuffer, ansi_palette: List[QColor] = None):
        self.buf = buffer
        self.ansi_palette = ansi_palette or []
        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._state = "NORMAL"
        self._csi_params = ""
        self._osc_string = ""

    def update_palette(self, ansi_palette: List[QColor]):
        self.ansi_palette = ansi_palette

    def feed_bytes(self, raw_bytes: bytes):
        """Decodes raw incoming bytes and parses VT characters."""
        text = self._decoder.decode(raw_bytes)
        self.feed_text(text)

    def feed_text(self, text: str):
        """Processes decoded text through the ANSI state machine."""
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]

            if self._state == "NORMAL":
                if ch == "\x1b":
                    self._state = "ESCAPE"
                else:
                    self.buf.write_char(ch)

            elif self._state == "ESCAPE":
                if ch == "[":
                    self._state = "CSI"
                    self._csi_params = ""
                elif ch == "]":
                    self._state = "OSC"
                    self._osc_string = ""
                elif ch == "(":
                    self._state = "CHARSET_G0"
                elif ch == ")":
                    self._state = "CHARSET_G1"
                elif ch == "7":  # Save cursor
                    self.buf.saved_cursor = (self.buf.cursor_x, self.buf.cursor_y)
                    self._state = "NORMAL"
                elif ch == "8":  # Restore cursor
                    self.buf.cursor_x, self.buf.cursor_y = self.buf.saved_cursor
                    self._state = "NORMAL"
                elif ch == "M":  # Reverse Index (scroll down)
                    if self.buf.cursor_y > 0:
                        self.buf.cursor_y -= 1
                    self._state = "NORMAL"
                elif ch == "c":  # Reset terminal
                    self.buf.clear_screen(3)
                    self._state = "NORMAL"
                else:
                    self._state = "NORMAL"

            elif self._state == "CHARSET_G0" or self._state == "CHARSET_G1":
                self._state = "NORMAL"

            elif self._state == "CSI":
                if "0" <= ch <= "9" or ch == ";" or ch == "?" or ch == ">":
                    self._csi_params += ch
                else:
                    self._handle_csi_command(ch, self._csi_params)
                    self._state = "NORMAL"

            elif self._state == "OSC":
                if ch == "\x07" or (ch == "\\" and self._osc_string.endswith("\x1b")):
                    if ch == "\\" and self._osc_string.endswith("\x1b"):
                        self._osc_string = self._osc_string[:-1]
                    self._handle_osc_command(self._osc_string)
                    self._state = "NORMAL"
                else:
                    self._osc_string += ch

            i += 1

    def _handle_csi_command(self, cmd: str, params: str):
        """Dispatches CSI (Control Sequence Introducer) commands."""
        # Check private mode flags (e.g. ?25h)
        is_private = params.startswith("?")
        clean_params = params.lstrip("?").lstrip(">")
        raw_parts = clean_params.split(";") if clean_params else []
        nums = []
        for p in raw_parts:
            try:
                nums.append(int(p))
            except ValueError:
                nums.append(0)

        if cmd == "m":  # SGR - Select Graphic Rendition
            self._handle_sgr(nums)

        elif cmd == "H" or cmd == "f":  # Cursor Position
            row = (nums[0] - 1) if len(nums) > 0 and nums[0] > 0 else 0
            col = (nums[1] - 1) if len(nums) > 1 and nums[1] > 0 else 0
            self.buf.cursor_y = max(0, min(self.buf.rows - 1, row))
            self.buf.cursor_x = max(0, min(self.buf.cols - 1, col))

        elif cmd == "A":  # Cursor Up
            count = nums[0] if nums and nums[0] > 0 else 1
            self.buf.cursor_y = max(0, self.buf.cursor_y - count)

        elif cmd == "B":  # Cursor Down
            count = nums[0] if nums and nums[0] > 0 else 1
            self.buf.cursor_y = min(self.buf.rows - 1, self.buf.cursor_y + count)

        elif cmd == "C":  # Cursor Forward
            count = nums[0] if nums and nums[0] > 0 else 1
            self.buf.cursor_x = min(self.buf.cols - 1, self.buf.cursor_x + count)

        elif cmd == "D":  # Cursor Backward
            count = nums[0] if nums and nums[0] > 0 else 1
            self.buf.cursor_x = max(0, self.buf.cursor_x - count)

        elif cmd == "G":  # Cursor Horizontal Absolute
            col = (nums[0] - 1) if nums and nums[0] > 0 else 0
            self.buf.cursor_x = max(0, min(self.buf.cols - 1, col))

        elif cmd == "d":  # Line Position Absolute
            row = (nums[0] - 1) if nums and nums[0] > 0 else 0
            self.buf.cursor_y = max(0, min(self.buf.rows - 1, row))

        elif cmd == "J":  # Erase in Display
            mode = nums[0] if nums else 0
            self.buf.clear_screen(mode)

        elif cmd == "K":  # Erase in Line
            mode = nums[0] if nums else 0
            self.buf.clear_line(mode)

        elif cmd == "h":  # Set Mode
            if is_private and 25 in nums:
                self.buf.cursor_visible = True

        elif cmd == "l":  # Reset Mode
            if is_private and 25 in nums:
                self.buf.cursor_visible = False

        elif cmd == "s":  # Save cursor
            self.buf.saved_cursor = (self.buf.cursor_x, self.buf.cursor_y)

        elif cmd == "u":  # Restore cursor
            self.buf.cursor_x, self.buf.cursor_y = self.buf.saved_cursor

    def _handle_sgr(self, nums: List[int]):
        """Parses SGR text styling codes."""
        if not nums:
            nums = [0]

        i = 0
        while i < len(nums):
            code = nums[i]

            if code == 0:  # Reset
                self.buf.current_attr = TerminalChar()
            elif code == 1:  # Bold
                self.buf.current_attr.bold = True
            elif code == 2:  # Dim
                self.buf.current_attr.dim = True
            elif code == 3:  # Italic
                self.buf.current_attr.italic = True
            elif code == 4:  # Underline
                self.buf.current_attr.underline = True
            elif code == 7:  # Invert / Reverse
                self.buf.current_attr.invert = True
            elif code == 9:  # Strikethrough
                self.buf.current_attr.strikethrough = True
            elif code == 22:  # Normal intensity (not bold, not dim)
                self.buf.current_attr.bold = False
                self.buf.current_attr.dim = False
            elif code == 23:  # Not italic
                self.buf.current_attr.italic = False
            elif code == 24:  # Not underline
                self.buf.current_attr.underline = False
            elif code == 27:  # Not reverse
                self.buf.current_attr.invert = False
            elif code == 29:  # Not strikethrough
                self.buf.current_attr.strikethrough = False

            # Standard Foreground (30-37)
            elif 30 <= code <= 37:
                idx = code - 30
                if idx < len(self.ansi_palette):
                    self.buf.current_attr.fg = self.ansi_palette[idx]

            # Extended Foreground (38;5;N or 38;2;R;G;B)
            elif code == 38:
                if i + 2 < len(nums) and nums[i + 1] == 5:  # 256 Colors
                    color_idx = nums[i + 2]
                    self.buf.current_attr.fg = self._get_256_qcolor(color_idx)
                    i += 2
                elif i + 4 < len(nums) and nums[i + 1] == 2:  # TrueColor 24-bit RGB
                    r, g, b = nums[i + 2], nums[i + 3], nums[i + 4]
                    self.buf.current_attr.fg = QColor(r, g, b)
                    i += 4

            # Default Foreground (39)
            elif code == 39:
                self.buf.current_attr.fg = None

            # Standard Background (40-47)
            elif 40 <= code <= 47:
                idx = code - 40
                if idx < len(self.ansi_palette):
                    self.buf.current_attr.bg = self.ansi_palette[idx]

            # Extended Background (48;5;N or 48;2;R;G;B)
            elif code == 48:
                if i + 2 < len(nums) and nums[i + 1] == 5:  # 256 Colors
                    color_idx = nums[i + 2]
                    self.buf.current_attr.bg = self._get_256_qcolor(color_idx)
                    i += 2
                elif i + 4 < len(nums) and nums[i + 1] == 2:  # TrueColor 24-bit RGB
                    r, g, b = nums[i + 2], nums[i + 3], nums[i + 4]
                    self.buf.current_attr.bg = QColor(r, g, b)
                    i += 4

            # Default Background (49)
            elif code == 49:
                self.buf.current_attr.bg = None

            # Bright Foreground (90-97)
            elif 90 <= code <= 97:
                idx = (code - 90) + 8
                if idx < len(self.ansi_palette):
                    self.buf.current_attr.fg = self.ansi_palette[idx]

            # Bright Background (100-107)
            elif 100 <= code <= 107:
                idx = (code - 100) + 8
                if idx < len(self.ansi_palette):
                    self.buf.current_attr.bg = self.ansi_palette[idx]

            i += 1

    def _get_256_qcolor(self, idx: int) -> QColor:
        """Resolves 256-color index to QColor."""
        if 0 <= idx < len(self.ansi_palette) and idx < 16:
            return self.ansi_palette[idx]
        if 0 <= idx < len(PALETTE_256):
            r, g, b = PALETTE_256[idx]
            return QColor(r, g, b)
        return QColor(255, 255, 255)

    def _handle_osc_command(self, osc: str):
        """Processes OSC sequences (e.g. 0;Title or 2;Title)."""
        parts = osc.split(";", 1)
        if len(parts) == 2:
            cmd, payload = parts[0], parts[1]
            if cmd in ("0", "2"):  # Window title
                if self.buf.on_title_changed:
                    self.buf.on_title_changed(payload)


__all__ = ["TerminalChar", "TerminalLine", "TerminalBuffer", "VtParser", "PALETTE_256"]
