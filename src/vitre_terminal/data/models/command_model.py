# -*- coding: utf-8 -*-
"""
Vitre Terminal - Quick Command Data Model
Represents pre-configured and custom quick execution commands.
"""

from dataclasses import dataclass
from typing import Dict, Any


@dataclass
class QuickCommandItem:
    """Represents a quick command available from the terminal titlebar/context menu."""
    id: str
    title: str
    command: str
    icon_name: str = "sliders"
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "command": self.command,
            "icon_name": self.icon_name,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuickCommandItem":
        return cls(
            id=str(data.get("id", "")),
            title=str(data.get("title", "")),
            command=str(data.get("command", "")),
            icon_name=str(data.get("icon_name", "sliders")),
            description=str(data.get("description", "")),
        )
