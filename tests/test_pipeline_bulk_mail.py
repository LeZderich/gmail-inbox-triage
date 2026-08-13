"""Pipeline skips the LLM for newsletter/ad deletion candidates."""

from unittest.mock import MagicMock

from email_classificator.application.deletion_guardian_agent import DeletionGuardianAgent
from email_classificator.application.pipeline import EmailProcessingPipeline
from email_classificator.domain import EmailSummary, FilterStatus, HeuristicFilterResult


def test_newsletter_candidate_skips_classifier_and_trashes():
    repository = MagicMock()
    classifier = MagicMock()
    heuristic_filter = MagicMock()
    heuristic_filter.evaluate.return_value = HeuristicFilterResult(
        email_id="msg1",
        status=FilterStatus.CANDIDATE_FOR_DELETION,
        matched_rules=["newsletter"],
    )
    pipeline = EmailProcessingPipeline(
        repository=repository,
        heuristic_filter=heuristic_filter,
        classifier=classifier,
        deletion_guardian=DeletionGuardianAgent(),
        label_manager=MagicMock(),
        dry_run=False,
        skip_checkpoint=True,
        checkpoint_path=None,
    )
    summary = EmailSummary(
        id="msg1",
        thread_id="t1",
        subject="Weekly newsletter",
        sender="news@shop.com",
        date="",
        snippet="Unsubscribe here",
        has_attachments=False,
        label_ids=(),
        has_list_unsubscribe=True,
    )
    pipeline._process_one(summary)
    classifier.classify.assert_not_called()
    repository.get_email.assert_not_called()
    repository.move_to_trash.assert_called_once_with("msg1")
