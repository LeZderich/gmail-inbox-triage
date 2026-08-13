"""Abstract interface for email fetching."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterator, Optional, Sequence

from email_fetcher.models import FetchedEmail


@dataclass
class FetchResult:
    """Result of a batch fetch: emails and optional token to resume."""

    emails: Sequence[FetchedEmail]
    next_page_token: Optional[str] = None


class EmailFetcher(ABC):
    """Abstract interface for fetching emails by batch with pagination and resume."""

    @abstractmethod
    def fetch_batch(
        self,
        *,
        max_results: int = 500,
        page_token: Optional[str] = None,
        query: Optional[str] = None,
    ) -> FetchResult:
        """
        Fetch one batch of emails.

        Args:
            max_results: Max number of emails in this batch (e.g. 200–500).
            page_token: Token to resume from a previous fetch; None for first page.
            query: Optional filter query (provider-specific).

        Returns:
            FetchResult with emails and next_page_token for resuming, or None when done.
        """
        ...

    def iterate_all(
        self,
        *,
        batch_size: int = 500,
        query: Optional[str] = None,
        start_page_token: Optional[str] = None,
    ) -> Iterator[FetchedEmail]:
        """
        Iterate over all emails, batch by batch (respects quotas via batch_size).

        Args:
            batch_size: Configurable batch size per API call.
            query: Optional filter query.
            start_page_token: Optional token to resume from (e.g. after interruption).

        Yields:
            FetchedEmail instances one by one.
        """
        page_token = start_page_token
        while True:
            result = self.fetch_batch(
                max_results=batch_size,
                page_token=page_token,
                query=query,
            )
            for email in result.emails:
                yield email
            page_token = result.next_page_token
            if not page_token:
                break
