"""Domain models: value objects and enums."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Action(str, Enum):
    """Decision for an email: keep and label, or move to trash."""

    KEEP = "keep"
    TRASH = "trash"


@dataclass(frozen=True)
class Category:
    """Category for labeling (fixed or dynamic)."""

    name: str
    parent: Optional[str] = None  # e.g. "Invoices" -> parent, "Invoices/Amazon" -> parent

    def full_name(self) -> str:
        if self.parent:
            return f"{self.parent}/{self.name}"
        return self.name


@dataclass(frozen=True)
class EmailSummary:
    """Minimal email data for listing/batching (no body)."""

    id: str
    thread_id: str
    subject: str
    sender: str
    date: str
    snippet: str
    has_attachments: bool
    label_ids: tuple[str, ...]
    has_list_unsubscribe: bool = False
    has_list_id: bool = False
    precedence: str = ""


@dataclass
class Email:
    """Full email for classification (with body when needed)."""

    id: str
    thread_id: str
    subject: str
    sender: str
    date: str
    snippet: str
    body_plain: str
    has_attachments: bool
    label_ids: tuple[str, ...]
    has_list_unsubscribe: bool = False
    has_list_id: bool = False
    precedence: str = ""

    @classmethod
    def from_summary(cls, summary: EmailSummary, body_plain: str = "") -> "Email":
        return cls(
            id=summary.id,
            thread_id=summary.thread_id,
            subject=summary.subject,
            sender=summary.sender,
            date=summary.date,
            snippet=summary.snippet,
            body_plain=body_plain,
            has_attachments=summary.has_attachments,
            label_ids=summary.label_ids,
            has_list_unsubscribe=summary.has_list_unsubscribe,
            has_list_id=summary.has_list_id,
            precedence=summary.precedence,
        )


@dataclass(frozen=True)
class ClassificationResult:
    """Result of classifying one email."""

    action: Action
    category: Optional[Category] = None
    reason: str = ""
    confidence: float = 0.5
