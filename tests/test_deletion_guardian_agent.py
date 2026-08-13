"""Tests du DeletionGuardianAgent (déterministe, sans IA)."""

import pytest
from email_classificator.domain import (
    DeletionGuardianInput,
    FinalAction,
    FilterStatus,
    is_critical_category,
)
from email_classificator.application import DeletionGuardianAgent


def _input(
    email_id: str = "e1",
    action: str = "delete",
    confidence: float = 0.95,
    status: FilterStatus = FilterStatus.NEEDS_AI,
    has_attachments: bool = False,
    thread_message_count: int = 1,
    category: str | None = None,
) -> DeletionGuardianInput:
    return DeletionGuardianInput(
        email_id=email_id,
        action=action,
        confidence=confidence,
        status=status,
        has_attachments=has_attachments,
        thread_message_count=thread_message_count,
        category=category,
    )


# --- Corbeille autorisée : toutes les conditions remplies ---


def test_trash_allowed_when_all_conditions_met():
    agent = DeletionGuardianAgent()
    inp = _input(
        action="delete",
        confidence=0.92,
        status=FilterStatus.NEEDS_AI,
        has_attachments=False,
        thread_message_count=1,
        category=None,
    )
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.TRASH
    assert result.suggested_label is None
    assert result.block_reasons == []


def test_trash_allowed_with_candidate_for_deletion_status():
    """status peut être candidate_for_deletion (pas protected)."""
    agent = DeletionGuardianAgent()
    inp = _input(status=FilterStatus.CANDIDATE_FOR_DELETION, confidence=0.9)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.TRASH
    assert result.block_reasons == []


def test_trash_confidence_exactly_threshold():
    agent = DeletionGuardianAgent()
    inp = _input(confidence=0.9)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.TRASH


# --- Blocage : chaque critère isolé ---


def test_block_action_not_delete():
    agent = DeletionGuardianAgent()
    inp = _input(action="keep")
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert "not 'delete'" in result.block_reasons[0]
    assert result.suggested_label is not None


def test_block_confidence_below_threshold():
    agent = DeletionGuardianAgent()
    inp = _input(confidence=0.85)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert any("confidence" in r for r in result.block_reasons)


def test_block_status_protected():
    agent = DeletionGuardianAgent()
    inp = _input(status=FilterStatus.PROTECTED)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert any("protected" in r for r in result.block_reasons)


def test_block_has_attachments():
    agent = DeletionGuardianAgent()
    inp = _input(has_attachments=True)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert any("attachment" in r for r in result.block_reasons)


def test_block_thread_multiple_messages():
    agent = DeletionGuardianAgent()
    inp = _input(thread_message_count=3)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert any("thread" in r for r in result.block_reasons)


def test_block_critical_category():
    agent = DeletionGuardianAgent()
    inp = _input(category="Invoices")
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert any("critical" in r for r in result.block_reasons)


def test_block_critical_category_sublabel():
    agent = DeletionGuardianAgent()
    inp = _input(category="Invoices/Amazon")
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert any("critical" in r for r in result.block_reasons)


# --- Archive + label ---


def test_archive_suggested_label_from_category():
    agent = DeletionGuardianAgent()
    inp = _input(action="keep", category="Newsletter")
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert result.suggested_label == "Newsletter"


def test_archive_suggested_label_guardian_default_when_no_category():
    agent = DeletionGuardianAgent()
    inp = _input(action="keep", category=None)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert result.suggested_label == "Guardian-Archived"


# --- is_critical_category (domaine) ---


def test_is_critical_category_exact():
    assert is_critical_category("Invoices") is True
    assert is_critical_category("Applications") is True
    assert is_critical_category("Government") is True


def test_is_critical_category_sublabel():
    assert is_critical_category("Invoices/Amazon") is True
    assert is_critical_category("Invoices/EDF") is True


def test_is_critical_category_non_critical():
    assert is_critical_category("Newsletter") is False
    assert is_critical_category("Spam") is False
    assert is_critical_category(None) is False
    assert is_critical_category("") is False


def test_is_critical_category_custom_set():
    custom = frozenset({"VIP"})
    assert is_critical_category("VIP", critical_categories=custom) is True
    assert is_critical_category("Invoices", critical_categories=custom) is False


# --- Seuil configurable ---


def test_custom_confidence_threshold():
    agent = DeletionGuardianAgent(confidence_threshold=0.8)
    inp = _input(confidence=0.82)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.TRASH


def test_custom_confidence_threshold_blocks():
    agent = DeletionGuardianAgent(confidence_threshold=0.99)
    inp = _input(confidence=0.95)
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert any("confidence" in r for r in result.block_reasons)


# --- Cumul de raisons ---


def test_multiple_block_reasons():
    agent = DeletionGuardianAgent()
    inp = _input(
        action="delete",
        confidence=0.5,
        status=FilterStatus.PROTECTED,
        has_attachments=True,
        thread_message_count=5,
        category="Applications",
    )
    result = agent.evaluate(inp)
    assert result.final_action == FinalAction.ARCHIVE
    assert len(result.block_reasons) >= 5
