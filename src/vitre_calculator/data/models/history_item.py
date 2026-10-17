# -*- coding: utf-8 -*-
"""
Vitre Calculator - Data Models: HistoryItem
Represents an individual entry in the calculation tape.
"""

import time
from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional


@dataclass
class HistoryItem:
    """Represents a single evaluated calculation result."""
    expression: str
    result: str
    timestamp: str = ""
    mode: str = "normal"
    angle_mode: str = "DEG"

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = time.strftime("%H:%M:%S")

    def to_dict(self) -> Dict[str, Any]:
        """Serializes model to JSON-compatible dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HistoryItem":
        """Instantiates model from dictionary."""
        return cls(
            expression=data.get("expression", ""),
            result=data.get("result", ""),
            timestamp=data.get("timestamp", ""),
            mode=data.get("mode", "normal"),
            angle_mode=data.get("angle_mode", "DEG"),
        )
