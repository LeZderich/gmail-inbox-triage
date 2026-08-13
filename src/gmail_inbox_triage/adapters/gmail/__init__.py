"""Gmail API adapters."""

from gmail_inbox_triage.adapters.gmail.label_manager import GmailLabelManager, GmailLabelManagerError
from gmail_inbox_triage.adapters.gmail.repository import GmailEmailRepository

__all__ = ["GmailEmailRepository", "GmailLabelManager", "GmailLabelManagerError"]
