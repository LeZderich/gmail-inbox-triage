"""Gmail API adapters."""

from email_classificator.adapters.gmail.label_manager import GmailLabelManager, GmailLabelManagerError
from email_classificator.adapters.gmail.repository import GmailEmailRepository

__all__ = ["GmailEmailRepository", "GmailLabelManager", "GmailLabelManagerError"]
