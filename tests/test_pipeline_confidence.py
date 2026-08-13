"""Pipeline forwards LLM confidence to the deletion guardian."""

from unittest.mock import MagicMock

from gmail_inbox_triage.application.pipeline import EmailProcessingPipeline
from gmail_inbox_triage.domain.deletion_guardian import DeletionGuardianResult, FinalAction
from gmail_inbox_triage.domain.heuristic_models import FilterStatus, HeuristicFilterResult
from gmail_inbox_triage.domain.models import Action, Category, ClassificationResult, EmailSummary


def test_pipeline_passes_llm_confidence_to_guardian():
    guardian = MagicMock()
    guardian.evaluate.return_value = DeletionGuardianResult(
        email_id="msg1",
        final_action=FinalAction.ARCHIVE,
        suggested_label="Invoices",
        block_reasons=["action is 'keep', not 'delete'"],
    )
    classifier = MagicMock()
    classifier.classify.return_value = ClassificationResult(
        action=Action.KEEP,
        category=Category(name="Invoices"),
        reason="invoice",
        confidence=0.95,
    )
    heuristic_filter = MagicMock()
    heuristic_filter.evaluate.return_value = HeuristicFilterResult(
        email_id="msg1",
        status=FilterStatus.NEEDS_AI,
        matched_rules=[],
    )
    repository = MagicMock()
    pipeline = EmailProcessingPipeline(
        repository=repository,
        heuristic_filter=heuristic_filter,
        classifier=classifier,
        deletion_guardian=guardian,
        label_manager=MagicMock(),
        dry_run=False,
        skip_checkpoint=True,
        checkpoint_path=None,
    )
    summary = EmailSummary(
        id="msg1",
        thread_id="t1",
        subject="Invoice",
        sender="billing@shop.com",
        date="",
        snippet="Your invoice",
        has_attachments=False,
        label_ids=(),
    )
    pipeline._process_one(summary)
    guardian_input = guardian.evaluate.call_args.args[0]
    assert guardian_input.confidence == 0.95
    assert guardian_input.action == "keep"
