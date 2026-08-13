"""Tests du HeuristicFilterAgent (Chain of Responsibility)."""

import pytest
from email_classificator.domain import (
    EmailFilterInput,
    FilterStatus,
    HeuristicRule,
    AttachmentRule,
    ThreadSizeRule,
    InvoiceKeywordRule,
    GovernmentMilitaryDomainRule,
)
from email_classificator.application import HeuristicFilterAgent


def test_protected_has_attachments():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(email_id="e1", has_attachments=True)
    result = agent.evaluate(email)
    assert result.status == FilterStatus.PROTECTED
    assert "has_attachments" in result.matched_rules


def test_protected_thread_multiple():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(email_id="e2", thread_message_count=3)
    result = agent.evaluate(email)
    assert result.status == FilterStatus.PROTECTED
    assert "thread_multiple_messages" in result.matched_rules


def test_protected_invoice_keywords():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(email_id="e3", subject="Your invoice", body_snippet="Thanks")
    result = agent.evaluate(email)
    assert result.status == FilterStatus.PROTECTED
    assert "invoice_receipt_keywords" in result.matched_rules


def test_protected_government_domain():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(email_id="e4", sender_domain="gouv.fr")
    result = agent.evaluate(email)
    assert result.status == FilterStatus.PROTECTED
    assert "government_military_domain" in result.matched_rules


def test_needs_ai_when_no_rule_matches():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(
        email_id="e5",
        has_attachments=False,
        thread_message_count=1,
        subject="Salut, on se voit demain ?",
        body_snippet="Hello",
        sender_domain="gmail.com",
    )
    result = agent.evaluate(email)
    assert result.status == FilterStatus.NEEDS_AI
    assert result.matched_rules == []


def test_default_newsletter_is_candidate_for_deletion():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(
        email_id="e-news",
        subject="Weekly newsletter",
        sender_email="news@shop.com",
    )
    result = agent.evaluate(email)
    assert result.status == FilterStatus.CANDIDATE_FOR_DELETION
    assert "newsletter" in result.matched_rules


def test_output_format():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(email_id="id-123", has_attachments=True)
    result = agent.evaluate(email)
    out = result.model_dump_json_serializable()
    assert out["email_id"] == "id-123"
    assert out["status"] == "protected"
    assert "has_attachments" in out["matched_rules"]


def test_candidate_for_deletion_when_rule_added():
    """CANDIDATE_FOR_DELETION via règle optionnelle (extensibilité)."""

    class DummyCandidateRule(HeuristicRule):
        @property
        def rule_name(self) -> str:
            return "dummy_candidate"

        def matches(self, email: EmailFilterInput) -> bool:
            return "newsletter" in (email.subject + email.body_snippet).lower()

    agent = HeuristicFilterAgent(candidate_for_deletion_rules=[DummyCandidateRule()])
    email = EmailFilterInput(
        email_id="e6",
        has_attachments=False,
        thread_message_count=1,
        subject="Weekly newsletter",
        sender_domain="example.com",
    )
    result = agent.evaluate(email)
    assert result.status == FilterStatus.CANDIDATE_FOR_DELETION
    assert "dummy_candidate" in result.matched_rules


def test_protection_overrides_candidate():
    """Si une règle PROTECTED matche, on ne passe pas en CANDIDATE_FOR_DELETION."""

    class DummyCandidateRule(HeuristicRule):
        @property
        def rule_name(self) -> str:
            return "candidate"

        def matches(self, email: EmailFilterInput) -> bool:
            return True

    agent = HeuristicFilterAgent(candidate_for_deletion_rules=[DummyCandidateRule()])
    email = EmailFilterInput(email_id="e7", has_attachments=True)
    result = agent.evaluate(email)
    assert result.status == FilterStatus.PROTECTED
    assert "has_attachments" in result.matched_rules


def test_invoice_with_list_unsubscribe_stays_protected():
    agent = HeuristicFilterAgent()
    email = EmailFilterInput(
        email_id="e-invoice",
        subject="Votre facture n°12",
        has_list_unsubscribe=True,
    )
    result = agent.evaluate(email)
    assert result.status == FilterStatus.PROTECTED
    assert "invoice_receipt_keywords" in result.matched_rules


def test_add_rule_extensibility():
    agent = HeuristicFilterAgent(rules=[])
    assert agent.evaluate(EmailFilterInput(email_id="x", subject="Hi")).status == FilterStatus.NEEDS_AI
    agent.add_rule(AttachmentRule())
    result = agent.evaluate(EmailFilterInput(email_id="x", has_attachments=True))
    assert result.status == FilterStatus.PROTECTED
    assert "has_attachments" in result.matched_rules
