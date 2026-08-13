"""Heuristic filter rules (Strategy pattern). Each rule is independent and extensible."""

from abc import ABC, abstractmethod
import re

from email_classificator.domain.heuristic_models import EmailFilterInput


class HeuristicRule(ABC):
    """Matching strategy: True if this email matches the rule.

    The filter agent decides the outcome (PROTECTED vs CANDIDATE_FOR_DELETION)
    from which list the rule is registered on — subclasses must not change that.
    """

    @property
    @abstractmethod
    def rule_name(self) -> str:
        """Unique rule name (for matched_rules)."""
        ...

    @abstractmethod
    def matches(self, email: EmailFilterInput) -> bool:
        """Return True if this rule applies to the email."""
        ...


class AttachmentRule(HeuristicRule):
    """has_attachments == True → PROTECTED."""

    @property
    def rule_name(self) -> str:
        return "has_attachments"

    def matches(self, email: EmailFilterInput) -> bool:
        return email.has_attachments is True


class ThreadSizeRule(HeuristicRule):
    """Thread with more than one message → PROTECTED."""

    @property
    def rule_name(self) -> str:
        return "thread_multiple_messages"

    def matches(self, email: EmailFilterInput) -> bool:
        return email.thread_message_count > 1


class InvoiceKeywordRule(HeuristicRule):
    """Invoice / receipt / bill keywords (FR + EN) → PROTECTED."""

    # FR + EN, lowercased for case-insensitive search
    KEYWORDS = frozenset({
        # French
        "facture",
        "factures",
        "facturation",
        "reçu",
        "reçus",
        "recu",
        "recus",
        # English
        "invoice",
        "invoices",
        "receipt",
        "receipts",
        "bill",
        "bills",
        "billing",
    })

    # Whole-word match (avoid "billboard" for "bill")
    _word_re = re.compile(r"\b\w+\b", re.IGNORECASE)

    @property
    def rule_name(self) -> str:
        return "invoice_receipt_keywords"

    def matches(self, email: EmailFilterInput) -> bool:
        text = f"{email.subject} {email.body_snippet}".lower()
        for word in self._word_re.findall(text):
            if word.lower() in self.KEYWORDS:
                return True
        return False


class GovernmentMilitaryDomainRule(HeuristicRule):
    """Government / military domains → PROTECTED."""

    # Known suffixes / domains (FR, EN, international)
    PROTECTED_DOMAIN_PATTERNS = (
        re.compile(r"\.gov\.uk$", re.IGNORECASE),
        re.compile(r"\.gov\.scot$", re.IGNORECASE),
        re.compile(r"\.gov\.wales$", re.IGNORECASE),
        re.compile(r"\.llyw\.cymru$", re.IGNORECASE),
        re.compile(r"\.gov$", re.IGNORECASE),  # .gov (USA, etc.)
        re.compile(r"\.gouv\.fr$", re.IGNORECASE),  # France
        re.compile(r"\.gouv\.", re.IGNORECASE),  # *.gouv.*
        re.compile(r"^gouv\.", re.IGNORECASE),  # gouv.fr
        re.compile(r"\.mil$", re.IGNORECASE),  # US military
        re.compile(r"\.armee\.", re.IGNORECASE),  # France (armed forces)
        re.compile(r"\.defense\.gov", re.IGNORECASE),
        re.compile(r"\.mod\.gov\.uk$", re.IGNORECASE),  # UK Ministry of Defence
        re.compile(r"^gov\.", re.IGNORECASE),  # gov.xxx
        re.compile(r"^mail\.mil$", re.IGNORECASE),
    )

    @property
    def rule_name(self) -> str:
        return "government_military_domain"

    def matches(self, email: EmailFilterInput) -> bool:
        domain = email.get_domain()
        if not domain:
            return False
        domain = domain.strip().lower()
        for pattern in self.PROTECTED_DOMAIN_PATTERNS:
            if pattern.search(domain):
                return True
        return False


class NewsletterRule(HeuristicRule):
    """Mailing-list / newsletter signals → candidate for deletion."""

    PHRASES = frozenset({
        "newsletter",
        "désabonner",
        "desabonner",
        "désinscription",
        "desinscription",
        "unsubscribe",
        "se désinscrire",
        "se desinscrire",
        "ne plus recevoir",
        "view in browser",
        "voir dans le navigateur",
    })
    BULK_PRECEDENCE = frozenset({"bulk", "list", "junk"})

    @property
    def rule_name(self) -> str:
        return "newsletter"

    def matches(self, email: EmailFilterInput) -> bool:
        if email.has_list_id:
            return True
        if email.precedence.strip().lower() in self.BULK_PRECEDENCE:
            return True
        if email.has_list_unsubscribe:
            return True
        text = f"{email.subject} {email.body_snippet}".lower()
        return any(phrase in text for phrase in self.PHRASES)


class CommercialAdRule(HeuristicRule):
    """Promotional / marketing copy → candidate for deletion.

    Real hiring threads (candidature, entretien, recruteur, CV) are excluded
    so Applications is not starved of genuine hiring threads.
    """

    PHRASES = frozenset({
        "publicité",
        "advertisement",
        "sponsored",
        "code promo",
        "promotion",
        "promotional",
        "% de réduction",
        "soldes",
        "limited time",
        "flash sale",
    })
    MARKETING_LOCAL_MARKERS = (
        "newsletter",
        "noreply",
        "no-reply",
        "no_reply",
        "marketing",
        "promo",
        "mailer",
        "notifications",
    )
    _JOB_RE = re.compile(
        r"\b(candidature|entretien|recruteur|curriculum|cv)\b",
        re.IGNORECASE,
    )

    @property
    def rule_name(self) -> str:
        return "commercial_ad"

    def matches(self, email: EmailFilterInput) -> bool:
        text = f"{email.subject} {email.body_snippet}"
        if self._JOB_RE.search(text):
            return False
        lowered = text.lower()
        if any(phrase in lowered for phrase in self.PHRASES):
            return True
        local = email.get_local_part() or ""
        return any(marker in local for marker in self.MARKETING_LOCAL_MARKERS)


def default_protection_rules() -> list[HeuristicRule]:
    """Default protection rules (evaluation order)."""
    return [
        AttachmentRule(),
        ThreadSizeRule(),
        InvoiceKeywordRule(),
        GovernmentMilitaryDomainRule(),
    ]


def default_candidate_deletion_rules() -> list[HeuristicRule]:
    """Bulk mail that should skip the LLM and go to trash (unless protected)."""
    return [
        NewsletterRule(),
        CommercialAdRule(),
    ]
