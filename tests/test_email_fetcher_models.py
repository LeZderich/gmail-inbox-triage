"""Tests for FetchedEmail model."""

import pytest

from email_fetcher.models import FetchedEmail


def test_fetched_email_creation() -> None:
    email = FetchedEmail(
        id="msg-1",
        thread_id="thread-1",
        from_="alice@example.com",
        to="bob@example.com",
        subject="Test",
        date="Mon, 1 Jan 2024 12:00:00 +0000",
        snippet="Hello world",
        has_attachments=False,
        attachment_mime_types=(),
        labels=("INBOX",),
    )
    assert email.id == "msg-1"
    assert email.from_ == "alice@example.com"
    assert email.labels == ("INBOX",)
    assert email.attachment_mime_types == ()


def test_fetched_email_normalizes_sequences_to_tuples() -> None:
    email = FetchedEmail(
        id="x",
        thread_id="y",
        from_="",
        to="",
        subject="",
        date="",
        snippet="",
        has_attachments=True,
        attachment_mime_types=["application/pdf", "image/png"],
        labels=["INBOX", "UNREAD"],
    )
    assert email.attachment_mime_types == ("application/pdf", "image/png")
    assert email.labels == ("INBOX", "UNREAD")


def test_fetched_email_is_frozen() -> None:
    email = FetchedEmail(
        id="x",
        thread_id="y",
        from_="",
        to="",
        subject="",
        date="",
        snippet="",
        has_attachments=False,
        attachment_mime_types=(),
        labels=(),
    )
    with pytest.raises(AttributeError):
        email.id = "other"
