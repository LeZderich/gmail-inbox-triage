"""Gmail implementation of LabelManager (LabelManagerAgent).

- Créer les labels si absents (idempotent).
- Hiérarchie : Invoices/Entreprise_X (création parent puis enfant).
- Appliquer labels puis archiver ; ne jamais retirer Inbox avant succès complet.
- Gestion erreurs réseau (retry + backoff), respect quotas Gmail.
"""

import logging
import time
from typing import Optional

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from email_classificator.adapters.gmail.auth import get_gmail_credentials
from email_classificator.domain.interfaces import LabelManager

logger = logging.getLogger(__name__)

# Quotas Gmail : ~250 unités/user/s. list=5, get=5, create=5, modify=25.
# Délai minimal entre appels pour éviter burst (optionnel, en secondes).
_DEFAULT_QUOTA_DELAY_S = 0.05

# Retry : nombre de tentatives et backoff (secondes).
_MAX_RETRIES = 3
_INITIAL_BACKOFF_S = 1.0
_BACKOFF_MULTIPLIER = 2.0

INBOX_LABEL_ID = "INBOX"


class GmailLabelManagerError(Exception):
    """Erreur du LabelManager (réseau, API, quota)."""
    pass


def _with_retry(func, *args, **kwargs):
    """Exécute func avec retry exponentiel sur erreur réseau / 5xx."""
    last_exc = None
    delay = _INITIAL_BACKOFF_S
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            return func(*args, **kwargs)
        except HttpError as e:
            last_exc = e
            # 409 = conflict (label already exists) -> let caller handle idempotency
            if e.resp.status == 409:
                raise  # Don't wrap, let caller catch HttpError
            if e.resp.status in (500, 502, 503, 429):
                if attempt == _MAX_RETRIES:
                    raise GmailLabelManagerError(
                        f"Gmail API failed after {_MAX_RETRIES} attempts: {e}"
                    ) from e
                logger.warning(
                    "Gmail API attempt %s failed (status=%s), retry in %.1fs",
                    attempt, e.resp.status, delay,
                )
                time.sleep(delay)
                delay *= _BACKOFF_MULTIPLIER
            else:
                raise GmailLabelManagerError(f"Gmail API error: {e}") from e
        except OSError as e:
            last_exc = e
            if attempt == _MAX_RETRIES:
                raise GmailLabelManagerError(
                    f"Network error after {_MAX_RETRIES} attempts: {e}"
                ) from e
            logger.warning("Network error attempt %s, retry in %.1fs: %s", attempt, delay, e)
            time.sleep(delay)
            delay *= _BACKOFF_MULTIPLIER
    raise GmailLabelManagerError("Unexpected retry exit") from last_exc


class GmailLabelManager(LabelManager):
    """
    Implémentation Gmail du LabelManagerAgent.

    - Idempotent : ensure_label / create_dynamic_label peuvent être relancés sans casser.
    - Hiérarchie : assure la création du parent avant l'enfant (ex: Invoices puis Invoices/Entreprise_X).
    - Ne jamais retirer Inbox avant succès : appliquer d'abord les labels, puis archiver.
    """

    def __init__(self, quota_delay_s: float = _DEFAULT_QUOTA_DELAY_S) -> None:
        creds = get_gmail_credentials()
        self._service = build("gmail", "v1", credentials=creds)
        self._cache: dict[str, str] = {}  # full_name -> label_id
        self._quota_delay_s = quota_delay_s

    def _throttle(self) -> None:
        if self._quota_delay_s > 0:
            time.sleep(self._quota_delay_s)

    def _list_all_labels(self) -> dict[str, str]:
        """Map label name (full path) to id. With retry."""
        def _list() -> dict[str, str]:
            self._throttle()
            result = self._service.users().labels().list(userId="me").execute()
            labels = result.get("labels", [])
            return {lb["name"]: lb["id"] for lb in labels}

        return _with_retry(_list)

    def ensure_label(self, name: str, parent_name: Optional[str] = None) -> str:
        """
        Get or create label by name. Idempotent.
        Gère la hiérarchie : crée le parent si nécessaire (ex: Invoices puis Invoices/Entreprise_X).
        """
        full_name = f"{parent_name}/{name}" if parent_name else name
        if full_name in self._cache:
            return self._cache[full_name]

        all_labels = self._list_all_labels()
        if full_name in all_labels:
            self._cache[full_name] = all_labels[full_name]
            return all_labels[full_name]

        # Créer le parent d'abord si hiérarchie (ex: Invoices puis Invoices/Entreprise_X)
        if parent_name and parent_name not in all_labels:
            if "/" in parent_name:
                parent_parent = "/".join(parent_name.split("/")[:-1])
                parent_self = parent_name.split("/")[-1]
                self.ensure_label(parent_self, parent_parent if parent_parent else None)
            else:
                self.ensure_label(parent_name, None)
            all_labels = self._list_all_labels()

        def _create() -> str:
            self._throttle()
            body: dict = {"name": full_name}
            if parent_name:
                all_now = self._list_all_labels()
                if parent_name in all_now:
                    body["labelListVisibility"] = "labelShow"
                    body["messageListVisibility"] = "show"
                    body["parent"] = {"id": all_now[parent_name]}
            created = self._service.users().labels().create(userId="me", body=body).execute()
            return created["id"]

        try:
            all_labels = self._list_all_labels()
            if full_name in all_labels:
                self._cache[full_name] = all_labels[full_name]
                return all_labels[full_name]
            label_id = _with_retry(_create)
        except HttpError as e:
            # 409 = label already exists (race or case conflict) -> idempotent
            if e.resp.status == 409:
                all_labels = self._list_all_labels()
                # Exact match first
                if full_name in all_labels:
                    label_id = all_labels[full_name]
                    self._cache[full_name] = label_id
                    return label_id
                # Case-insensitive match (Gmail conflicts are case-insensitive)
                full_name_lower = full_name.lower()
                for existing_name, existing_id in all_labels.items():
                    if existing_name.lower() == full_name_lower:
                        logger.info("Using existing label (case variant): %s -> %s", existing_name, existing_id)
                        self._cache[full_name] = existing_id
                        return existing_id
            raise GmailLabelManagerError(f"Failed to create label {full_name}: {e}") from e

        self._cache[full_name] = label_id
        logger.info("Created label: %s -> %s", full_name, label_id)
        return label_id

    def list_label_ids_for_names(self, names: list[str]) -> dict[str, str]:
        all_labels = self._list_all_labels()
        return {n: all_labels[n] for n in names if n in all_labels}

    def create_dynamic_label(self, suggested_name: str) -> str:
        """Create a new label for dynamic category. Sanitize name for Gmail. Idempotent."""
        safe = suggested_name.replace("/", "-")[:100].strip() or "Dynamique"
        return self.ensure_label(safe, parent_name=None)

    def apply_labels_to_message(self, message_id: str, label_ids: list[str]) -> None:
        """
        Applique les labels au message. À appeler avant archive_message.
        En cas d'échec, Inbox n'est pas modifié.
        """
        if not label_ids:
            return

        def _modify() -> None:
            self._throttle()
            self._service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"addLabelIds": label_ids},
            ).execute()

        _with_retry(_modify)
        logger.debug("Applied %s label(s) to message %s", len(label_ids), message_id)

    def archive_message(self, message_id: str) -> None:
        """
        Retire le message de la Boîte de réception (archivage).
        À appeler uniquement après succès de apply_labels_to_message.
        """
        def _modify() -> None:
            self._throttle()
            self._service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"removeLabelIds": [INBOX_LABEL_ID]},
            ).execute()

        _with_retry(_modify)
        logger.debug("Archived message %s", message_id)
