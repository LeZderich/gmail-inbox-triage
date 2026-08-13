"""Trash is guardian TRASH or an unallowed label — two explicit gates."""

import logging
from unittest.mock import MagicMock

from email_classificator.application.pipeline import EmailProcessingPipeline
from email_classificator.domain.deletion_guardian import DeletionGuardianResult, FinalAction
from email_classificator.domain.heuristic_models import FilterStatus, HeuristicFilterResult
from email_classificator.domain.models import Action, Category, ClassificationResult, EmailSummary


def _summary(email_id: str = "msg1") -> EmailSummary:
    return EmailSummary(
        id=email_id,
        thread_id="t1",
        subject="Hello",
        sender="a@b.com",
        date="",
        snippet="hi",
        has_attachments=False,
        label_ids=(),
    )


def _pipeline(*, guardian: MagicMock) -> tuple[EmailProcessingPipeline, MagicMock, MagicMock]:
    repository = MagicMock()
    label_manager = MagicMock()
    label_manager.ensure_label.return_value = "Label_123"
    heuristic_filter = MagicMock()
    heuristic_filter.evaluate.return_value = HeuristicFilterResult(
        email_id="msg1",
        status=FilterStatus.NEEDS_AI,
        matched_rules=[],
    )
    classifier = MagicMock()
    classifier.classify.return_value = ClassificationResult(
        action=Action.KEEP,
        category=Category(name="Invoices"),
        reason="ok",
        confidence=0.5,
    )
    pipeline = EmailProcessingPipeline(
        repository=repository,
        heuristic_filter=heuristic_filter,
        classifier=classifier,
        deletion_guardian=guardian,
        label_manager=label_manager,
        dry_run=False,
        skip_checkpoint=True,
        checkpoint_path=None,
    )
    return pipeline, repository, label_manager


def test_unallowed_label_trashes_even_when_guardian_archives(caplog):
    guardian = MagicMock()
    guardian.evaluate.return_value = DeletionGuardianResult(
        email_id="msg1",
        final_action=FinalAction.ARCHIVE,
        suggested_label="Guardian-Archived",
        block_reasons=["confidence 0.50 < threshold 0.90"],
    )
    pipeline, repository, label_manager = _pipeline(guardian=guardian)
    caplog.set_level(logging.INFO, logger="email_classificator.pipeline")
    pipeline._process_one(_summary())
    repository.move_to_trash.assert_called_once_with("msg1")
    label_manager.ensure_label.assert_not_called()
    assert "TRASH | email_id=msg1 | reason=unallowed_label" in caplog.text


def test_allowed_label_is_applied_when_guardian_archives():
    guardian = MagicMock()
    guardian.evaluate.return_value = DeletionGuardianResult(
        email_id="msg1",
        final_action=FinalAction.ARCHIVE,
        suggested_label="Invoices",
        block_reasons=["action is 'keep', not 'delete'"],
    )
    pipeline, repository, label_manager = _pipeline(guardian=guardian)
    pipeline._process_one(_summary())
    repository.move_to_trash.assert_not_called()
    label_manager.ensure_label.assert_called_once_with("Invoices")
    label_manager.apply_labels_to_message.assert_called_once()
    label_manager.archive_message.assert_called_once_with("msg1")


def test_unallowed_label_dry_run_does_not_call_trash(caplog):
    guardian = MagicMock()
    guardian.evaluate.return_value = DeletionGuardianResult(
        email_id="msg1",
        final_action=FinalAction.ARCHIVE,
        suggested_label="Guardian-Archived",
        block_reasons=["confidence 0.50 < threshold 0.90"],
    )
    pipeline, repository, label_manager = _pipeline(guardian=guardian)
    pipeline._dry_run = True
    caplog.set_level(logging.INFO, logger="email_classificator.pipeline")
    pipeline._process_one(_summary())
    repository.move_to_trash.assert_not_called()
    label_manager.ensure_label.assert_not_called()
    assert "TRASH_DRY_RUN | email_id=msg1 | reason=unallowed_label" in caplog.text


def test_guardian_trash_still_trashes_allowed_category(caplog):
    guardian = MagicMock()
    guardian.evaluate.return_value = DeletionGuardianResult(
        email_id="msg1",
        final_action=FinalAction.TRASH,
        suggested_label=None,
        block_reasons=[],
    )
    pipeline, repository, label_manager = _pipeline(guardian=guardian)
    caplog.set_level(logging.INFO, logger="email_classificator.pipeline")
    pipeline._process_one(_summary())
    repository.move_to_trash.assert_called_once_with("msg1")
    label_manager.ensure_label.assert_not_called()
    assert "TRASH | email_id=msg1 | reason=guardian" in caplog.text
