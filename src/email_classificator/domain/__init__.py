"""Domain layer: models and interfaces (no I/O)."""

from email_classificator.domain.models import (
    Action,
    Category,
    ClassificationResult,
    Email,
    EmailSummary,
)
from email_classificator.domain.interfaces import (
    EmailClassifier,
    EmailRepository,
    LabelManager,
)
from email_classificator.domain.heuristic_models import (
    EmailFilterInput,
    FilterStatus,
    HeuristicFilterResult,
)
from email_classificator.domain.heuristic_rules import (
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
from email_classificator.domain.deletion_guardian import (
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
