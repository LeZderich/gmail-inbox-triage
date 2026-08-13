"""Tests for GmailEmailFetcher (with mocked Gmail API)."""

from unittest.mock import MagicMock

import pytest

from email_fetcher import FetchResult, FetchedEmail, GmailEmailFetcher


def _make_list_response(
    message_ids: list[str], next_page_token: str | None = None
) -> dict:
    return {
        "messages": [{"id": mid, "threadId": f"t-{mid}"} for mid in message_ids],
        "nextPageToken": next_page_token,
    }


def _make_get_response(
    msg_id: str,
    *,
    from_: str = "a@x.com",
    to: str = "b@x.com",
    subject: str = "Subj",
    date: str = "Mon, 1 Jan 2024 12:00:00 +0000",
    snippet: str = "Snippet",
    label_ids: list[str] | None = None,
    has_parts: bool = False,
) -> dict:
    payload = {
        "headers": [
            {"name": "From", "value": from_},
            {"name": "To", "value": to},
            {"name": "Subject", "value": subject},
            {"name": "Date", "value": date},
        ],
        "parts": [],
    }
    if has_parts:
        payload["parts"] = [
            {"filename": "doc.pdf", "mimeType": "application/pdf"},
        ]
    return {
        "id": msg_id,
        "threadId": f"t-{msg_id}",
        "snippet": snippet,
        "labelIds": label_ids or ["INBOX"],
        "payload": payload,
    }


def test_fetch_batch_returns_fetch_result() -> None:
    mock_service = MagicMock()
    mock_service.users.return_value.messages.return_value.list.return_value.execute.return_value = (
        _make_list_response(["id1", "id2"], next_page_token=None)
    )
    get_execute = MagicMock(
        side_effect=[
            _make_get_response("id1", subject="First"),
            _make_get_response("id2", subject="Second"),
        ]
    )
    mock_service.users.return_value.messages.return_value.get.return_value.execute = (
        get_execute
    )

    fetcher = GmailEmailFetcher(service=mock_service, user_id="me")
    result = fetcher.fetch_batch(max_results=100)

    assert isinstance(result, FetchResult)
    assert len(result.emails) == 2
    assert result.next_page_token is None
    assert result.emails[0].id == "id1"
    assert result.emails[0].subject == "First"
    assert result.emails[1].subject == "Second"


def test_fetch_batch_resume_with_page_token() -> None:
    mock_service = MagicMock()
    mock_service.users.return_value.messages.return_value.list.return_value.execute.return_value = (
        _make_list_response(["id3"], next_page_token=None)
    )
    mock_service.users.return_value.messages.return_value.get.return_value.execute.return_value = (
        _make_get_response("id3", subject="Resumed")
    )

    fetcher = GmailEmailFetcher(service=mock_service, user_id="me")
    result = fetcher.fetch_batch(max_results=50, page_token="token-abc")

    list_call = mock_service.users.return_value.messages.return_value.list
    list_call.assert_called_once()
    call_kw = list_call.call_args[1]
    assert call_kw.get("pageToken") == "token-abc"
    assert result.emails[0].subject == "Resumed"


def test_fetch_batch_extracts_attachments() -> None:
    mock_service = MagicMock()
    mock_service.users.return_value.messages.return_value.list.return_value.execute.return_value = (
        _make_list_response(["id-att"])
    )
    mock_service.users.return_value.messages.return_value.get.return_value.execute.return_value = (
        _make_get_response("id-att", has_parts=True)
    )

    fetcher = GmailEmailFetcher(service=mock_service, user_id="me")
    result = fetcher.fetch_batch(max_results=10)

    assert len(result.emails) == 1
    assert result.emails[0].has_attachments is True
    assert result.emails[0].attachment_mime_types == ("application/pdf",)


def test_fetch_batch_clamps_max_results_to_500() -> None:
    mock_service = MagicMock()
    mock_service.users.return_value.messages.return_value.list.return_value.execute.return_value = (
        _make_list_response([])
    )

    fetcher = GmailEmailFetcher(service=mock_service, user_id="me")
    fetcher.fetch_batch(max_results=9999)

    list_call = mock_service.users.return_value.messages.return_value.list
    call_kw = list_call.call_args[1]
    assert call_kw["maxResults"] == 500


def test_iterate_all_yields_emails_then_stops() -> None:
    mock_service = MagicMock()
    list_execute = MagicMock(
        side_effect=[
            _make_list_response(["a", "b"], next_page_token="page2"),
            _make_list_response(["c"], next_page_token=None),
        ]
    )
    mock_service.users.return_value.messages.return_value.list.return_value.execute = (
        list_execute
    )
    get_execute = MagicMock(
        side_effect=[
            _make_get_response("a"),
            _make_get_response("b"),
            _make_get_response("c"),
        ]
    )
    mock_service.users.return_value.messages.return_value.get.return_value.execute = (
        get_execute
    )

    fetcher = GmailEmailFetcher(service=mock_service, user_id="me")
    emails = list(fetcher.iterate_all(batch_size=2))

    assert len(emails) == 3
    assert [e.id for e in emails] == ["a", "b", "c"]
