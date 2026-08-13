"""Composition helper wires the default heuristic lists."""

from email_classificator.application.factory import build_heuristic_filter
from email_classificator.domain.heuristic_models import EmailFilterInput, FilterStatus


def test_build_heuristic_filter_marks_newsletter_as_deletion_candidate():
    agent = build_heuristic_filter()
    result = agent.evaluate(
        EmailFilterInput(email_id="1", has_list_unsubscribe=True),
    )
    assert result.status == FilterStatus.CANDIDATE_FOR_DELETION
    assert "newsletter" in result.matched_rules


def test_build_heuristic_filter_protects_invoice_even_with_list_unsubscribe():
    agent = build_heuristic_filter()
    result = agent.evaluate(
        EmailFilterInput(
            email_id="1",
            subject="Votre facture",
            has_list_unsubscribe=True,
        ),
    )
    assert result.status == FilterStatus.PROTECTED
