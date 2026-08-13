"""Domain layer: models and interfaces (no I/O)."""

from gmail_inbox_triage.domain.models import (
    Action,
    Category,
    ClassificationResult,
    Email,
    EmailSummary,
)
from gmail_inbox_triage.domain.interfaces import (
    EmailClassifier,
    EmailRepository,
    LabelManager,
)
from gmail_inbox_triage.domain.heuristic_models import (
    EmailFilterInput,
    FilterStatus,
    HeuristicFilterResult,
)
from gmail_inbox_triage.domain.heuristic_rules import (
    AttachmentRule,
    CommercialAdRule,
    GovernmentMilitaryDomainRule,
    HeuristicRule,
    InvoiceKeywordRule,
    NewsletterRule,
    ThreadSizeRule,
    default_candidate_deletion_rules,
    default_protection_rules,
)
from gmail_inbox_triage.domain.deletion_guardian import (
    DeletionGuardianInput,
    FinalAction,
    is_critical_category,
)

__all__ = [
    "Action",
    "Category",
    "ClassificationResult",
    "Email",
    "EmailSummary",
    "EmailClassifier",
    "EmailRepository",
    "LabelManager",
    "EmailFilterInput",
    "FilterStatus",
    "HeuristicFilterResult",
    "AttachmentRule",
    "CommercialAdRule",
    "GovernmentMilitaryDomainRule",
    "HeuristicRule",
    "InvoiceKeywordRule",
    "NewsletterRule",
    "ThreadSizeRule",
    "default_candidate_deletion_rules",
    "default_protection_rules",
    "DeletionGuardianInput",
    "FinalAction",
    "is_critical_category",
]
