# -*- coding: utf-8 -*-
"""
Vitre Terminal - Tab Data Model
Represents a terminal tab entity with metadata, process identifiers, and serialization.
"""

import time
import uuid
from dataclasses import dataclass, field
from typing import Optional, Dict, Any


@dataclass
class TerminalTabModel:
    """Represents the state of an individual terminal tab."""
    tab_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    title: str = "Terminal"
    working_dir: str = ""
    command: str = ""
    is_active: bool = False
    pid: Optional[int] = None
    icon_name: str = "terminal"
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Serializes tab model to dictionary."""
        return {
            "tab_id": self.tab_id,
            "title": self.title,
            "working_dir": self.working_dir,
            "command": self.command,
            "is_active": self.is_active,
            "pid": self.pid,
            "icon_name": self.icon_name,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TerminalTabModel":
        """Reconstructs tab model from dictionary."""
        return cls(
            tab_id=str(data.get("tab_id", str(uuid.uuid4())[:8])),
            title=str(data.get("title", "Terminal")),
            working_dir=str(data.get("working_dir", "")),
            command=str(data.get("command", "")),
            is_active=bool(data.get("is_active", False)),
            pid=data.get("pid"),
            icon_name=str(data.get("icon_name", "terminal")),
            created_at=float(data.get("created_at", time.time())),
        )
