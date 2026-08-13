"""Gmail implementation of EmailRepository."""

import base64
import logging
from email.utils import parseaddr
from typing import Optional

from googleapiclient.discovery import build

from email_classificator.adapters.gmail.auth import get_gmail_credentials
from email_classificator.domain.interfaces import EmailRepository
from email_classificator.domain.models import Email, EmailSummary

logger = logging.getLogger(__name__)

TRASH_LABEL_ID = "TRASH"
METADATA_HEADERS = [
    "Subject",
    "From",
    "Date",
    "List-Unsubscribe",
    "List-Id",
    "Precedence",
]


def _decode_body(payload: dict) -> str:
    """Extract plain text body from Gmail message payload."""
    if "body" in payload and payload["body"].get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    if "parts" in payload:
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
    return ""


def _get_header(headers: list[dict], name: str) -> str:
    for h in headers:
        if h.get("name", "").lower() == name.lower():
            return h.get("value", "")
    return ""


class GmailEmailRepository(EmailRepository):
    """Gmail API implementation of EmailRepository. Moves to trash only (no permanent delete)."""

    def __init__(self) -> None:
        creds = get_gmail_credentials()
        self._service = build("gmail", "v1", credentials=creds)

    def list_batch(
        self,
        max_results: int,
        page_token: Optional[str] = None,
        exclude_trash: bool = True,
        query: Optional[str] = None,
    ) -> tuple[list[EmailSummary], Optional[str]]:
        request: dict = {
            "userId": "me",
            "maxResults": max_results,
        }
        if page_token:
            request["pageToken"] = page_token
        if query is not None:
            request["q"] = query
        elif exclude_trash:
            request["q"] = "-in:trash"
        response = self._service.users().messages().list(**request).execute()
        messages = response.get("messages", [])
        next_token = response.get("nextPageToken")
        summaries: list[EmailSummary] = []
        for m in messages:
            mid = m["id"]
            meta = self._service.users().messages().get(
                userId="me",
                id=mid,
                format="metadata",
                metadataHeaders=METADATA_HEADERS,
            ).execute()
            headers = meta.get("payload", {}).get("headers", [])
            subject = _get_header(headers, "Subject")
            from_ = _get_header(headers, "From")
            _, sender = parseaddr(from_)
            if not sender:
                sender = from_
            date = _get_header(headers, "Date")
            snippet = meta.get("snippet", "")
            label_ids = tuple(meta.get("labelIds", []))
            has_attachments = any(
                p.get("filename") for p in meta.get("payload", {}).get("parts", [])
            )
            summaries.append(
                EmailSummary(
                    id=mid,
                    thread_id=meta.get("threadId", ""),
                    subject=subject,
                    sender=sender,
                    date=date,
                    snippet=snippet,
                    has_attachments=has_attachments,
                    label_ids=label_ids,
                    has_list_unsubscribe=bool(_get_header(headers, "List-Unsubscribe")),
                    has_list_id=bool(_get_header(headers, "List-Id")),
                    precedence=_get_header(headers, "Precedence"),
                )
            )
        return summaries, next_token

    def get_email(self, summary: EmailSummary) -> Email:
        full = self._service.users().messages().get(
            userId="me", id=summary.id, format="full"
        ).execute()
        payload = full.get("payload", {})
        body_plain = _decode_body(payload)
        return Email.from_summary(summary, body_plain=body_plain)

    def move_to_trash(self, email_id: str) -> None:
        self._service.users().messages().trash(userId="me", id=email_id).execute()
        logger.debug("Moved message %s to trash", email_id)

    def add_label(self, email_id: str, label_id: str) -> None:
        self._service.users().messages().modify(
            userId="me",
            id=email_id,
            body={"addLabelIds": [label_id]},
        ).execute()
        logger.debug("Added label %s to message %s", label_id, email_id)
