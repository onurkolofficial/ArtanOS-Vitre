# -*- coding: utf-8 -*-
"""
Vitre Files - Bookmark / Place Item Model
"""

from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Dict, Any


@dataclass
class BookmarkItem:
    id: str
    title: str
    icon_name: str
    path: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BookmarkItem":
        return cls(
            id=data.get("id", ""),
            title=data.get("title", ""),
            icon_name=data.get("icon_name", "folder"),
            path=data.get("path", "")
        )

    @property
    def resolved_path(self) -> Path:
        return Path(self.path).resolve()

