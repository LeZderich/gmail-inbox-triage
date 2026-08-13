"""Pipeline forwards LLM confidence to the deletion guardian."""

from unittest.mock import MagicMock

from email_classificator.application.pipeline import EmailProcessingPipeline
from email_classificator.domain.models import Action, Category, ClassificationResult, EmailSummary
from email_classificator.domain.heuristic_models import FilterStatus, HeuristicFilterResult


def test_pipeline_passes_llm_confidence_to_guardian():
    guardian = MagicMock()
    guardian.evaluate.return_value = MagicMock(
        final_action=MagicMock(value="archive"),
        suggested_label="Invoices",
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
