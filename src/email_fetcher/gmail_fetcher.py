"""Gmail API implementation of EmailFetcher."""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from email_fetcher.interfaces import EmailFetcher, FetchResult
from email_fetcher.models import FetchedEmail

logger = logging.getLogger(__name__)

# Gmail API: max 500 per list, 5 units per list + 5 per get → batch_size 200–500 is safe
DEFAULT_BATCH_SIZE = 500
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _get_header(headers: list[dict[str, str]], name: str) -> str:
    """Extract a header value by name (case-insensitive)."""
    name_lower = name.lower()
    for h in headers or []:
        if (h.get("name") or "").lower() == name_lower:
            return (h.get("value") or "").strip()
    return ""


def _collect_attachment_mime_types(part: dict[str, Any]) -> list[str]:
    """Recursively collect MIME types of parts that have a filename (attachments)."""
    mimes: list[str] = []
    filename = part.get("filename") or ""
    mime = (part.get("mimeType") or "").strip()
    if filename and mime:
        mimes.append(mime)
    for child in part.get("parts") or []:
        mimes.extend(_collect_attachment_mime_types(child))
    return mimes


def _message_to_fetched_email(msg: dict[str, Any]) -> FetchedEmail:
    """Build FetchedEmail from Gmail API Message (format=metadata)."""
    payload = msg.get("payload") or {}
    headers = payload.get("headers") or []
    parts = payload.get("parts") or []

    attachment_mimes = []
    for p in parts:
        attachment_mimes.extend(_collect_attachment_mime_types(p))

    return FetchedEmail(
        id=msg.get("id") or "",
        thread_id=msg.get("threadId") or "",
        from_=_get_header(headers, "From"),
        to=_get_header(headers, "To"),
        subject=_get_header(headers, "Subject"),
        date=_get_header(headers, "Date"),
        snippet=(msg.get("snippet") or "").strip(),
        has_attachments=len(attachment_mimes) > 0,
        attachment_mime_types=tuple(attachment_mimes),
        labels=tuple(msg.get("labelIds") or []),
    )


class GmailEmailFetcher(EmailFetcher):
    """
    Fetches emails from Gmail API by batch.
    Respects quotas (configurable batch size), supports pagination and resume via page_token.
    """

    def __init__(
        self,
        credentials: Optional[Credentials] = None,
        credentials_path: str = "credentials.json",
        token_path: str = "token.json",
        user_id: str = "me",
        service: Any = None,
    ) -> None:
        """
        Args:
            credentials: Pre-built credentials; if None, will use credentials_path + token_path.
            credentials_path: Path to OAuth client secrets (when credentials is None).
            token_path: Path to save/load refresh token (when credentials is None).
            user_id: Gmail user (e.g. 'me' for authenticated user).
            service: Optional pre-built Gmail API service (for testing).
        """
        self._user_id = user_id
        self._credentials = credentials
        if service is not None:
            self._service = service
        else:
            self._service = None
            if credentials is not None:
                self._build_service()
            else:
                self._credentials = self._load_credentials(credentials_path, token_path)
                if self._credentials:
                    self._build_service()

    def _load_credentials(self, credentials_path: str, token_path: str) -> Optional[Credentials]:
        """Load or refresh OAuth2 credentials (InstalledAppFlow)."""
        creds = None
        if os.path.exists(token_path):
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
                creds = flow.run_local_server(port=0)
            with open(token_path, "w") as f:
                f.write(creds.to_json())
        return creds

    def _build_service(self) -> None:
        self._service = build(
            "gmail", "v1", credentials=self._credentials, cache_discovery=False
        )

    @property
    def service(self) -> Any:
        """Gmail API service (for tests or advanced use)."""
        if self._service is None:
            raise RuntimeError(
                "Gmail service not initialized (missing or invalid credentials)"
            )
        return self._service

    def fetch_batch(
        self,
        *,
        max_results: int = DEFAULT_BATCH_SIZE,
        page_token: Optional[str] = None,
        query: Optional[str] = None,
    ) -> FetchResult:
        """
        Fetch one batch of emails from Gmail.
        Uses messages.list (paginated) then messages.get(format=metadata) for each id.
        """
        # Clamp to Gmail limit
        max_results = min(max(1, max_results), 500)

        request_params: dict[str, Any] = {
            "userId": self._user_id,
            "maxResults": max_results,
        }
        if page_token:
            request_params["pageToken"] = page_token
        if query:
            request_params["q"] = query

        list_response = self.service.users().messages().list(**request_params).execute()
        message_refs = list_response.get("messages") or []
        next_page_token = list_response.get("nextPageToken")

        emails: list[FetchedEmail] = []
        for ref in message_refs:
            msg_id = ref.get("id")
            if not msg_id:
                continue
            try:
                msg = (
                    self.service.users()
                    .messages()
                    .get(
                        userId=self._user_id,
                        id=msg_id,
                        format="metadata",
                        metadataHeaders=["From", "To", "Subject", "Date"],
                    )
                    .execute()
                )
                emails.append(_message_to_fetched_email(msg))
            except Exception as e:
                logger.warning("Skip message %s: %s", msg_id, e)
                continue

        return FetchResult(emails=emails, next_page_token=next_page_token)
