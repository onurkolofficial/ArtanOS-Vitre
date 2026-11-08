# -*- coding: utf-8 -*-
"""
vitre-mail - Data Models
Defines Account, Folder, Attachment and MailMessage structures.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any
import time
from datetime import datetime, timezone

from src.vitre_shell.core.i18n import _


class AccountType:
    OUTLOOK = "outlook"
    GMAIL = "gmail"
    HOTMAIL = "hotmail"
    WORK = "work"
    SCHOOL = "school"
    OTHER = "other"

    @classmethod
    def get_display_name(cls, acc_type: str) -> str:
        names = {
            cls.OUTLOOK: "Outlook",
            cls.GMAIL: "Gmail",
            cls.HOTMAIL: "Hotmail",
            cls.WORK: _("Work (Corporate)"),
            cls.SCHOOL: _("School (University)"),
            cls.OTHER: _("Other (IMAP/SMTP)"),
        }
        return names.get(acc_type, _("Email"))

    @classmethod
    def get_color(cls, acc_type: str) -> str:
        colors = {
            cls.OUTLOOK: "#0284c7",  # Sky blue
            cls.GMAIL: "#ea4335",    # Google red
            cls.HOTMAIL: "#0078d4",  # Microsoft blue
            cls.WORK: "#059669",     # Emerald green
            cls.SCHOOL: "#7c3aed",   # Violet
            cls.OTHER: "#f59e0b",    # Amber
        }
        return colors.get(acc_type, "#38bdf8")

    @classmethod
    def get_icon(cls, acc_type: str) -> str:
        icons = {
            cls.OUTLOOK: "mail",
            cls.GMAIL: "mail",
            cls.HOTMAIL: "mail",
            cls.WORK: "briefcase",
            cls.SCHOOL: "school",
            cls.OTHER: "globe",
        }
        return icons.get(acc_type, "mail")


class FolderType:
    INBOX = "inbox"
    STARRED = "starred"
    SENT = "sent"
    DRAFTS = "drafts"
    ARCHIVE = "archive"
    SPAM = "spam"
    TRASH = "trash"

    ALL = [INBOX, STARRED, SENT, DRAFTS, ARCHIVE, SPAM, TRASH]

    @classmethod
    def get_display_name(cls, folder: str) -> str:
        names = {
            cls.INBOX: _("Inbox"),
            cls.STARRED: _("Starred"),
            cls.SENT: _("Sent"),
            cls.DRAFTS: _("Drafts"),
            cls.ARCHIVE: _("Archive"),
            cls.SPAM: _("Spam"),
            cls.TRASH: _("Trash"),
        }
        return names.get(folder, folder.capitalize())

    @classmethod
    def get_icon(cls, folder: str) -> str:
        icons = {
            cls.INBOX: "inbox",
            cls.STARRED: "star",
            cls.SENT: "send",
            cls.DRAFTS: "draft",
            cls.ARCHIVE: "archive",
            cls.SPAM: "spam",
            cls.TRASH: "trash",
        }
        return icons.get(folder, "folder")


@dataclass
class Account:
    id: str
    name: str
    email: str
    type: str = AccountType.OTHER
    avatar_color: str = "#0284c7"
    incoming_server: str = ""
    incoming_port: int = 993
    outgoing_server: str = ""
    outgoing_port: int = 587
    use_ssl: bool = True
    password: str = ""
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Account":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            email=data.get("email", ""),
            type=data.get("type", AccountType.OTHER),
            avatar_color=data.get("avatar_color", AccountType.get_color(data.get("type", AccountType.OTHER))),
            incoming_server=data.get("incoming_server", ""),
            incoming_port=int(data.get("incoming_port", 993)),
            outgoing_server=data.get("outgoing_server", ""),
            outgoing_port=int(data.get("outgoing_port", 587)),
            use_ssl=bool(data.get("use_ssl", True)),
            password=data.get("password", ""),
            created_at=float(data.get("created_at", time.time())),
        )


@dataclass
class Attachment:
    id: str
    name: str
    size_bytes: int
    mime_type: str = "application/octet-stream"
    file_path: Optional[str] = None

    def formatted_size(self) -> str:
        b = self.size_bytes
        if b < 1024:
            return f"{b} B"
        elif b < 1024 * 1024:
            return f"{b / 1024:.1f} KB"
        else:
            return f"{b / (1024 * 1024):.1f} MB"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Attachment":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", "ek"),
            size_bytes=int(data.get("size_bytes", 0)),
            mime_type=data.get("mime_type", "application/octet-stream"),
            file_path=data.get("file_path"),
        )


@dataclass
class MailMessage:
    id: str
    account_id: str
    folder: str
    sender_name: str
    sender_email: str
    recipient_email: str
    subject: str
    body_text: str
    body_html: str = ""
    snippet: str = ""
    cc: List[str] = field(default_factory=list)
    bcc: List[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)
    is_read: bool = False
    is_starred: bool = False
    attachments: List[Attachment] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)

    @property
    def starred(self) -> bool:
        return self.is_starred

    @starred.setter
    def starred(self, val: bool):
        self.is_starred = bool(val)

    def __post_init__(self):
        if not self.snippet and self.body_text:
            cleaned = " ".join(self.body_text.split())
            self.snippet = cleaned[:140] + ("..." if len(cleaned) > 140 else "")

    def formatted_date(self) -> str:
        """Returns friendly localized date string (Bugün 14:32, Dün 09:15, 08 Eki, etc.)"""
        try:
            msg_dt = datetime.fromtimestamp(self.timestamp)
            now = datetime.now()

            # Same day
            if msg_dt.date() == now.date():
                return msg_dt.strftime("%H:%M")

            # Yesterday
            delta = now.date() - msg_dt.date()
            if delta.days == 1:
                return f"{_('Yesterday')} {msg_dt.strftime('%H:%M')}"

            # Try Qt locale for accurate multilingual formatting
            try:
                from PySide6.QtCore import QDateTime, QLocale
                from src.vitre_locales import get_language
                loc = QLocale(get_language())
                qdt = QDateTime.fromSecsSinceEpoch(int(self.timestamp))
                if msg_dt.year == now.year:
                    return loc.toString(qdt, "d MMM")
                return loc.toString(qdt, "d MMM yyyy")
            except Exception:
                pass

            # Fallback
            months_tr = [
                "", "Oca", "Şub", "Mar", "Nis", "May", "Haz",
                "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"
            ]
            m_str = months_tr[msg_dt.month] if 1 <= msg_dt.month <= 12 else str(msg_dt.month)
            if msg_dt.year == now.year:
                return f"{msg_dt.day} {m_str}"
            return f"{msg_dt.day} {m_str} {msg_dt.year}"
        except Exception:
            return ""

    def formatted_full_date(self) -> str:
        """Returns detailed full timestamp for header."""
        try:
            # Try Qt locale for accurate multilingual formatting
            try:
                from PySide6.QtCore import QDateTime, QLocale
                from src.vitre_locales import get_language
                loc = QLocale(get_language())
                qdt = QDateTime.fromSecsSinceEpoch(int(self.timestamp))
                return loc.toString(qdt, "d MMMM yyyy, dddd HH:mm")
            except Exception:
                pass

            # Fallback
            msg_dt = datetime.fromtimestamp(self.timestamp)
            months_tr = [
                "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
                "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"
            ]
            days_tr = [
                "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"
            ]
            m_str = months_tr[msg_dt.month] if 1 <= msg_dt.month <= 12 else str(msg_dt.month)
            day_name = days_tr[msg_dt.weekday()] if 0 <= msg_dt.weekday() < 7 else ""
            return f"{msg_dt.day} {m_str} {msg_dt.year}, {day_name} {msg_dt.strftime('%H:%M')}"
        except Exception:
            return ""

    def sender_initials(self) -> str:
        """Returns 1-2 character monogram for sender avatar."""
        name = (self.sender_name or self.sender_email or "M").strip()
        parts = [p for p in name.split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[1][0]).upper()
        elif parts:
            return parts[0][:2].upper()
        return "M"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["attachments"] = [a.to_dict() if hasattr(a, "to_dict") else a for a in self.attachments]
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MailMessage":
        attachments = [
            Attachment.from_dict(a) if isinstance(a, dict) else a
            for a in data.get("attachments", [])
        ]
        return cls(
            id=data.get("id", ""),
            account_id=data.get("account_id", ""),
            folder=data.get("folder", FolderType.INBOX),
            sender_name=data.get("sender_name", ""),
            sender_email=data.get("sender_email", ""),
            recipient_email=data.get("recipient_email", ""),
            subject=data.get("subject", ""),
            body_text=data.get("body_text", ""),
            body_html=data.get("body_html", ""),
            snippet=data.get("snippet", ""),
            cc=list(data.get("cc", [])),
            bcc=list(data.get("bcc", [])),
            timestamp=float(data.get("timestamp", time.time())),
            is_read=bool(data.get("is_read", False)),
            is_starred=bool(data.get("is_starred", False)),
            attachments=attachments,
            tags=list(data.get("tags", [])),
        )
