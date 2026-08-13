"""Models for DeletionGuardianAgent: input/output and critical categories."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from email_classificator.config.settings import FIXED_CATEGORIES
from email_classificator.domain.heuristic_models import FilterStatus

# Never trash these; stay aligned with FIXED_CATEGORIES (including .env overrides).
CRITICAL_CATEGORIES: frozenset[str] = frozenset(FIXED_CATEGORIES)


class FinalAction(str, Enum):
    """Final action decided by the guardian."""

    TRASH = "trash"  # Trash allowed
    ARCHIVE = "archive"  # Archive + appropriate label


class DeletionGuardianInput(BaseModel):
    """Input for evaluating whether an email may go to trash."""

    email_id: str = Field(..., description="Unique email identifier")
    action: str = Field(..., description="Proposed action (e.g. delete, keep)")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Decision confidence score")
    status: FilterStatus = Field(..., description="Heuristic filter status")
    has_attachments: bool = Field(default=False, description="Whether attachments are present")
    thread_message_count: int = Field(default=1, ge=1, description="Number of messages in the thread")
    category: Optional[str] = Field(default=None, description="Proposed category / label (e.g. Invoices/Acme)")


class DeletionGuardianResult(BaseModel):
    """DeletionGuardianAgent output: final action and rationale."""

    email_id: str = Field(..., description="Email identifier")
    final_action: FinalAction = Field(..., description="trash or archive")
    suggested_label: Optional[str] = Field(default=None, description="Label to apply when archiving")
    block_reasons: list[str] = Field(
        default_factory=list,
        description="Why trash was refused (empty when trash is allowed)",
    )


def is_critical_category(
    category: Optional[str],
    critical_categories: Optional[frozenset[str]] = None,
) -> bool:
    """
    Return True if the category is critical (no deletion allowed).

    A category is critical if its name or top-level prefix (e.g. Invoices/Acme)
    is in critical_categories (or CRITICAL_CATEGORIES by default).
    """
    critical = critical_categories if critical_categories is not None else CRITICAL_CATEGORIES
    if not category or not category.strip():
        return False
    name = category.strip()
    if name in critical:
        return True
    top_level = name.split("/")[0].strip()
    return top_level in critical
