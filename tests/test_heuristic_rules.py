"""Tests des règles heuristiques (Strategy)."""

import pytest
from email_classificator.domain import (
    EmailFilterInput,
    AttachmentRule,
    CommercialAdRule,
    ThreadSizeRule,
    InvoiceKeywordRule,
    GovernmentMilitaryDomainRule,
    NewsletterRule,
)


def test_attachment_rule_matches():
    r = AttachmentRule()
    assert r.matches(EmailFilterInput(email_id="1", has_attachments=True)) is True
    assert r.matches(EmailFilterInput(email_id="2", has_attachments=False)) is False


def test_thread_size_rule_matches():
    r = ThreadSizeRule()
    assert r.matches(EmailFilterInput(email_id="1", thread_message_count=1)) is False
    assert r.matches(EmailFilterInput(email_id="2", thread_message_count=2)) is True
    assert r.matches(EmailFilterInput(email_id="3", thread_message_count=10)) is True


def test_invoice_keyword_rule_fr():
    r = InvoiceKeywordRule()
    assert r.matches(EmailFilterInput(email_id="1", subject="Votre facture n°123")) is True
    assert r.matches(EmailFilterInput(email_id="2", subject="Reçu de paiement")) is True
    assert r.matches(EmailFilterInput(email_id="3", body_snippet="Merci pour votre facturation.")) is True


def test_invoice_keyword_rule_en():
    r = InvoiceKeywordRule()
    assert r.matches(EmailFilterInput(email_id="1", subject="Your invoice #456")) is True
    assert r.matches(EmailFilterInput(email_id="2", subject="Payment receipt")) is True
    assert r.matches(EmailFilterInput(email_id="3", subject="Monthly bill")) is True
    assert r.matches(EmailFilterInput(email_id="4", body_snippet="Billing address")) is True


def test_invoice_keyword_rule_no_match():
    r = InvoiceKeywordRule()
    assert r.matches(EmailFilterInput(email_id="1", subject="Meeting tomorrow")) is False
    assert r.matches(EmailFilterInput(email_id="2", subject="Billboard ad")) is False  # "bill" as substring in word


def test_government_military_domain_rule():
    r = GovernmentMilitaryDomainRule()
    assert r.matches(EmailFilterInput(email_id="1", sender_domain="gouv.fr")) is True
    assert r.matches(EmailFilterInput(email_id="2", sender_domain="service-public.gouv.fr")) is True
    assert r.matches(EmailFilterInput(email_id="3", sender_domain="army.mil")) is True
    assert r.matches(EmailFilterInput(email_id="4", sender_domain="gov.uk")) is True
    assert r.matches(EmailFilterInput(email_id="5", sender_email="user@mail.mil")) is True
    assert r.matches(EmailFilterInput(email_id="6", sender_domain="gmail.com")) is False
    assert r.matches(EmailFilterInput(email_id="7", sender_domain="outlook.com")) is False


def test_newsletter_rule_headers():
    r = NewsletterRule()
    assert r.matches(EmailFilterInput(email_id="1", has_list_unsubscribe=True)) is True
    assert r.matches(EmailFilterInput(email_id="2", has_list_id=True)) is True
    assert r.matches(EmailFilterInput(email_id="3", precedence="bulk")) is True
    assert r.matches(EmailFilterInput(email_id="4", subject="Weekly newsletter")) is True
    assert r.matches(EmailFilterInput(email_id="5", subject="Salut, on se voit demain ?")) is False


def test_commercial_ad_rule_promo_not_job_application():
    r = CommercialAdRule()
    assert r.matches(EmailFilterInput(email_id="1", subject="Code promo -50%")) is True
    assert r.matches(EmailFilterInput(email_id="2", sender_email="marketing@shop.com")) is True
    assert r.matches(
        EmailFilterInput(email_id="3", subject="Votre candidature — convocation entretien")
    ) is False
    assert r.matches(EmailFilterInput(email_id="4", subject="Salut, on se voit demain ?")) is False
