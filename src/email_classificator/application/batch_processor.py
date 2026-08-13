"""Batch processing: orchestrate repository, classifier, and labels."""

import logging
from typing import Optional

from email_classificator.config.settings import FIXED_CATEGORIES
from email_classificator.domain.interfaces import EmailClassifier, EmailRepository, LabelManager
from email_classificator.domain.models import Action, Category, EmailSummary

logger = logging.getLogger(__name__)


def _company_from_sender(sender: str) -> str:
    """Extract a short company/sender name for sub-labels (e.g. Invoices/Amazon)."""
    if not sender:
        return "Inconnu"
    # email: "no-reply@amazon.fr" -> Amazon
    local = sender.split("@")[-1] if "@" in sender else sender
    name = local.split(".")[0] if "." in local else local
    return name[:30].capitalize()


class DefaultBatchProcessor:
    """Process emails in batches: classify, trash or label. Extension point for custom logic."""

    def __init__(
        self,
        repository: EmailRepository,
        classifier: EmailClassifier,
        label_manager: LabelManager,
    ) -> None:
        self._repo = repository
        self._classifier = classifier
        self._labels = label_manager

    def process_batch(
        self,
        summaries: list[EmailSummary],
        max_emails: int,
        processed_so_far: int,
    ) -> int:
        """Process one batch. Returns new total processed count."""
        count = 0
        for summary in summaries:
            if processed_so_far + count >= max_emails:
                break
            try:
                email = self._repo.get_email(summary)
                result = self._classifier.classify(email)
                if result.action == Action.TRASH:
                    self._repo.move_to_trash(email.id)
                    logger.info("Trash: %s | %s", email.subject[:50], result.reason)
                else:
                    label_id = self._resolve_label(result.category, email.sender)
                    if label_id:
                        self._labels.apply_labels_to_message(email.id, [label_id])
                        self._labels.archive_message(email.id)
                    logger.info("Keep [%s]: %s", result.category.full_name() if result.category else "-", email.subject[:50])
                count += 1
            except Exception as e:
                logger.exception("Error processing %s: %s", summary.id, e)
        return count

    def _resolve_label(self, category: Optional[Category], sender: str) -> Optional[str]:
        """Resolve category to Gmail label_id (fixed or dynamic)."""
        if not category:
            return None
        name = category.name
        parent = category.parent
        if name in FIXED_CATEGORIES:
            if name == "Invoices":
                company = _company_from_sender(sender)
                return self._labels.ensure_label(company, parent_name="Invoices")
            return self._labels.ensure_label(name, parent_name=parent)
        # Dynamic category
        full = category.full_name()
        return self._labels.create_dynamic_label(full)
