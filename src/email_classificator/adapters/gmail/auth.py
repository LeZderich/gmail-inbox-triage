"""Gmail API authentication (OAuth2)."""

import logging
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from email_classificator.config import get_settings

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/gmail.modify", "https://www.googleapis.com/auth/gmail.labels"]


def get_gmail_credentials() -> Credentials:
    """Load or refresh OAuth2 credentials for Gmail API."""
    settings = get_settings()
    creds = None
    if settings.google_token_path.exists():
        creds = Credentials.from_authorized_user_file(str(settings.google_token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not settings.google_credentials_path.exists():
                raise FileNotFoundError(
                    f"Credentials not found: {settings.google_credentials_path}. "
                    "Download OAuth2 client JSON from Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(settings.google_credentials_path), SCOPES)
            creds = flow.run_local_server(port=0)
        with open(settings.google_token_path, "w") as f:
            f.write(creds.to_json())
        logger.info("Credentials saved to %s", settings.google_token_path)
    return creds
