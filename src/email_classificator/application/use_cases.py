"""Use cases: high-level application flow."""

import logging
from typing import Optional

from email_classificator.application.batch_processor import DefaultBatchProcessor
from email_classificator.config import get_settings
from email_classificator.domain.interfaces import EmailRepository, EmailClassifier, LabelManager

logger = logging.getLogger(__name__)


class CleanInboxUseCase:
    """One-shot inbox cleanup: batch list → classify → trash or label. Can run for hours."""

    def __init__(
        self,
        repository: EmailRepository,
        classifier: EmailClassifier,
        label_manager: LabelManager,
        batch_processor: Optional[DefaultBatchProcessor] = None,
    ) -> None:
        self._repo = repository
        self._classifier = classifier
        self._label_manager = label_manager
        self._processor = batch_processor or DefaultBatchProcessor(
            repository, classifier, label_manager
        )

    def run(self) -> None:
        """Run full cleanup until max_emails or no more messages."""
        settings = get_settings()
        batch_size = settings.batch_size
        max_emails = settings.max_emails
        page_token: Optional[str] = None
        processed = 0
        logger.info("Starting cleanup: batch_size=%s, max_emails=%s", batch_size, max_emails)
        while processed < max_emails:
            summaries, next_token = self._repo.list_batch(
                max_results=batch_size,
                page_token=page_token,
                exclude_trash=True,
            )
            if not summaries:
                logger.info("No more messages.")
                break
            n = self._processor.process_batch(summaries, max_emails, processed)
            processed += n
            logger.info("Processed %s / %s", processed, max_emails)
            if not next_token:
                break
            page_token = next_token
        logger.info("Cleanup finished. Total processed: %s", processed)
