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

__all__ = [
    "Action",
    "Category",
    "ClassificationResult",
    "Email",
    "EmailSummary",
    "EmailClassifier",
    "EmailRepository",
    "LabelManager",
]
