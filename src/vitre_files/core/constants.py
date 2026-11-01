# -*- coding: utf-8 -*-
"""
Vitre Files - Core Constants & Enumerations
Defines UI metrics, application metadata, file categorization mappings,
and view/sort enumerations.
"""

from enum import Enum

APP_ID = "vitre-files"
APP_TITLE = "Files"
APP_VERSION = "1.0.0.202611"

DEFAULT_WIDTH = 1040
DEFAULT_HEIGHT = 660
MIN_WIDTH = 640
MIN_HEIGHT = 440


class SortField(Enum):
    NAME = "name"
    SIZE = "size"
    DATE = "date"
    TYPE = "type"


class SortOrder(Enum):
    ASCENDING = "asc"
    DESCENDING = "desc"


class ViewMode(Enum):
    GRID = "grid"
    LIST = "list"


class IconSize(Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


STANDARD_FOLDER_KEYS = {
    # Desktop
    "desktop": "Desktop",
    "masaüstü": "Desktop",
    "masaustu": "Desktop",
    "schreibtisch": "Desktop",
    "bureau": "Desktop",
    "escritorio": "Desktop",
    "рабочий стол": "Desktop",
    # Documents
    "documents": "Documents",
    "belgeler": "Documents",
    "dokumente": "Documents",
    "documentos": "Documents",
    "документы": "Documents",
    # Downloads
    "downloads": "Downloads",
    "indirilenler": "Downloads",
    "i\u0307ndirilenler": "Downloads",
    "téléchargements": "Downloads",
    "descargas": "Downloads",
    "загрузки": "Downloads",
    # Music
    "music": "Music",
    "müzik": "Music",
    "muzik": "Music",
    "musik": "Music",
    "musique": "Music",
    "música": "Music",
    "музыка": "Music",
    # Pictures
    "pictures": "Pictures",
    "resimler": "Pictures",
    "görseller": "Pictures",
    "bilder": "Pictures",
    "images": "Pictures",
    "imágenes": "Pictures",
    "изображения": "Pictures",
    # Videos
    "videos": "Videos",
    "videolar": "Videos",
    "vidéos": "Videos",
    "vídeos": "Videos",
    "видео": "Videos",
    # Templates
    "templates": "Templates",
    "şablonlar": "Templates",
    "sablonlar": "Templates",
    "vorlagen": "Templates",
    "modèles": "Templates",
    "plantillas": "Templates",
    "шаблоны": "Templates",
    # Public
    "public": "Public",
    "genel": "Public",
    "paylaşılan": "Public",
    "öffentlich": "Public",
    "público": "Public",
    "общедоступные": "Public",
}


_EXT_INFO_MAP = {
    # Images
    ".png": ("Image", "image", "image/png"),
    ".jpg": ("Image", "image", "image/jpeg"),
    ".jpeg": ("Image", "image", "image/jpeg"),
    ".webp": ("Image", "image", "image/webp"),
    ".svg": ("Image", "image", "image/svg+xml"),
    ".gif": ("Image", "image", "image/gif"),
    ".bmp": ("Image", "image", "image/bmp"),
    ".ico": ("Image", "image", "image/x-icon"),
    # Video
    ".mp4": ("Video", "video", "video/mp4"),
    ".mkv": ("Video", "video", "video/x-matroska"),
    ".webm": ("Video", "video", "video/webm"),
    ".avi": ("Video", "video", "video/x-msvideo"),
    ".mov": ("Video", "video", "video/quicktime"),
    ".flv": ("Video", "video", "video/x-flv"),
    # Audio
    ".mp3": ("Audio", "music", "audio/mpeg"),
    ".wav": ("Audio", "music", "audio/wav"),
    ".ogg": ("Audio", "music", "audio/ogg"),
    ".flac": ("Audio", "music", "audio/flac"),
    ".m4a": ("Audio", "music", "audio/mp4"),
    ".aac": ("Audio", "music", "audio/aac"),
    # Archive
    ".zip": ("Archive", "package", "application/zip"),
    ".tar": ("Archive", "package", "application/x-tar"),
    ".gz": ("Archive", "package", "application/gzip"),
    ".xz": ("Archive", "package", "application/x-xz"),
    ".bz2": ("Archive", "package", "application/x-bzip2"),
    ".7z": ("Archive", "package", "application/x-7z-compressed"),
    ".rar": ("Archive", "package", "application/vnd.rar"),
    ".deb": ("Archive", "package", "application/vnd.debian.binary-package"),
    ".rpm": ("Archive", "package", "application/x-rpm"),
    ".iso": ("Archive", "package", "application/x-iso9660-image"),
    # Documents
    ".pdf": ("PDF Document", "file_pdf", "application/pdf"),
    ".doc": ("Word Document", "file_doc", "application/msword"),
    ".docx": ("Word Document", "file_doc", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ".odt": ("Word Document", "file_doc", "application/vnd.oasis.opendocument.text"),
    ".rtf": ("Word Document", "file_doc", "application/rtf"),
    ".xls": ("Spreadsheet", "file_sheet", "application/vnd.ms-excel"),
    ".xlsx": ("Spreadsheet", "file_sheet", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ".ods": ("Spreadsheet", "file_sheet", "application/vnd.oasis.opendocument.spreadsheet"),
    ".csv": ("Spreadsheet", "file_sheet", "text/csv"),
    ".ppt": ("Presentation", "file_slide", "application/vnd.ms-powerpoint"),
    ".pptx": ("Presentation", "file_slide", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    ".odp": ("Presentation", "file_slide", "application/vnd.oasis.opendocument.presentation"),
    # Code
    ".py": ("Source Code", "file_code", "text/x-python"),
    ".sh": ("Source Code", "file_code", "text/x-shellscript"),
    ".bash": ("Source Code", "file_code", "text/x-shellscript"),
    ".zsh": ("Source Code", "file_code", "text/x-shellscript"),
    ".js": ("Source Code", "file_code", "text/javascript"),
    ".ts": ("Source Code", "file_code", "text/typescript"),
    ".html": ("Source Code", "file_code", "text/html"),
    ".htm": ("Source Code", "file_code", "text/html"),
    ".css": ("Source Code", "file_code", "text/css"),
    ".json": ("Source Code", "file_code", "application/json"),
    ".c": ("Source Code", "file_code", "text/x-c"),
    ".cpp": ("Source Code", "file_code", "text/x-c++"),
    ".h": ("Source Code", "file_code", "text/x-c"),
    ".hpp": ("Source Code", "file_code", "text/x-c++"),
    ".rs": ("Source Code", "file_code", "text/rust"),
    ".go": ("Source Code", "file_code", "text/x-go"),
    ".sql": ("Source Code", "file_code", "text/x-sql"),
    ".php": ("Source Code", "file_code", "text/x-php"),
    # Text
    ".txt": ("Text Document", "file_text", "text/plain"),
    ".md": ("Text Document", "file_text", "text/markdown"),
    ".log": ("Text Document", "file_text", "text/plain"),
    ".ini": ("Text Document", "file_text", "text/plain"),
    ".conf": ("Text Document", "file_text", "text/plain"),
    ".cfg": ("Text Document", "file_text", "text/plain"),
    ".yaml": ("Text Document", "file_text", "text/yaml"),
    ".yml": ("Text Document", "file_text", "text/yaml"),
    ".toml": ("Text Document", "file_text", "text/toml"),
    # Executable / Desktop
    ".desktop": ("Desktop Shortcut", "desktop", "application/x-desktop"),
    ".bin": ("Executable", "file_plain", "application/octet-stream"),
    ".run": ("Executable", "terminal", "application/x-executable"),
}

