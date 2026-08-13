"""Email fetcher package: abstract interface and Gmail implementation."""

from email_fetcher.models import FetchedEmail
from email_fetcher.interfaces import EmailFetcher, FetchResult
from email_fetcher.gmail_fetcher import GmailEmailFetcher

__all__ = [
    "FetchedEmail",
    "EmailFetcher",
    "FetchResult",
    "GmailEmailFetcher",
]
