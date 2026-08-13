"""Data models for fetched email metadata."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FetchedEmail:
    """Minimal extracted data for one email. Read-only, no modification."""

    id: str
    thread_id: str
    from_: str
    to: str
    subject: str
    date: str
    snippet: str
    has_attachments: bool
    attachment_mime_types: tuple[str, ...]
    labels: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.attachment_mime_types, tuple):
            object.__setattr__(
                self, "attachment_mime_types", tuple(self.attachment_mime_types)
            )
        if not isinstance(self.labels, tuple):
            object.__setattr__(self, "labels", tuple(self.labels))
