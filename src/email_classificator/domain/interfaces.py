"""Domain interfaces: contracts for adapters (SOLID - Dependency Inversion)."""

from abc import ABC, abstractmethod
from typing import Optional

from email_classificator.domain.models import (
    ClassificationResult,
    Email,
    EmailSummary,
)


class EmailRepository(ABC):
    """Port: read emails, move to trash, add/remove labels."""

    @abstractmethod
    def list_batch(
        self,
        max_results: int,
        page_token: Optional[str] = None,
        exclude_trash: bool = True,
    ) -> tuple[list[EmailSummary], Optional[str]]:
        """List a batch of email summaries. Returns (summaries, next_page_token)."""
        ...

    @abstractmethod
    def get_email(self, summary: EmailSummary) -> Email:
        """Fetch full email (with body) for a given summary."""
        ...

    @abstractmethod
    def move_to_trash(self, email_id: str) -> None:
        """Move email to Gmail trash (no permanent delete)."""
        ...

    @abstractmethod
    def add_label(self, email_id: str, label_id: str) -> None:
        """Add a label to an email."""
        ...


class EmailClassifier(ABC):
    """Port: classify an email into action (keep/trash) and optional category."""

    @abstractmethod
    def classify(self, email: Email) -> ClassificationResult:
        """Classify a single email. May be slow (LLM call)."""
        ...


class LabelManager(ABC):
    """
    Port: LabelManagerAgent — labels Gmail, hiérarchie, application, archivage.

    - Créer les labels si absents (idempotent).
    - Gérer hiérarchie (ex: Invoices/Entreprise_X).
    - Appliquer labels puis archiver ; ne jamais retirer Inbox avant succès complet.
    """

    @abstractmethod
    def ensure_label(self, name: str, parent_name: Optional[str] = None) -> str:
        """Get or create label by name. Returns label_id. Idempotent."""
        ...

    @abstractmethod
    def list_label_ids_for_names(self, names: list[str]) -> dict[str, str]:
        """Resolve label names to ids. Names can be 'Parent/Child'."""
        ...

    @abstractmethod
    def create_dynamic_label(self, suggested_name: str) -> str:
        """Create a new label for dynamic category. Returns label_id."""
        ...

    @abstractmethod
    def apply_labels_to_message(self, message_id: str, label_ids: list[str]) -> None:
        """Apply labels to a message. Must succeed before archiving."""
        ...

    @abstractmethod
    def archive_message(self, message_id: str) -> None:
        """Remove message from Inbox (archive). Call only after labels applied successfully."""
        ...
