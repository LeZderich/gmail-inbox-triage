"""Models for the heuristic filter (HeuristicFilterAgent)."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class FilterStatus(str, Enum):
    """Heuristic filter decision status."""

    PROTECTED = "protected"
    CANDIDATE_FOR_DELETION = "candidate_for_deletion"
    NEEDS_AI = "needs_ai"


class EmailFilterInput(BaseModel):
    """Minimal input to evaluate an email in the heuristic filter."""

    email_id: str = Field(..., description="Unique email identifier")
    has_attachments: bool = Field(default=False, description="Whether attachments are present")
    thread_message_count: int = Field(
        default=1,
        ge=1,
        description="Number of messages in the thread",
    )
    subject: str = Field(default="", description="Email subject")
    body_snippet: str = Field(
        default="",
        description="Body snippet for keyword search",
    )
    sender_domain: Optional[str] = Field(
        default=None,
        description="Sender domain (e.g. gmail.com, gouv.fr)",
    )
    sender_email: Optional[str] = Field(
        default=None,
        description="Full sender address (fallback to extract domain)",
    )
    has_list_unsubscribe: bool = Field(
        default=False,
        description="List-Unsubscribe header present (mailing list / newsletter)",
    )
    has_list_id: bool = Field(
        default=False,
        description="List-Id header present",
    )
    precedence: str = Field(
        default="",
        description="Precedence header (bulk, list, junk)",
    )

    def get_domain(self) -> Optional[str]:
        """Return sender domain (sender_domain or extracted from sender_email)."""
        if self.sender_domain:
            return self.sender_domain.lower().strip()
        if self.sender_email and "@" in self.sender_email:
            return self.sender_email.split("@")[-1].lower().strip()
        return None

    def get_local_part(self) -> Optional[str]:
        """Local-part of the sender address (before @), lowercased."""
        if self.sender_email and "@" in self.sender_email:
            return self.sender_email.split("@")[0].lower().strip()
        return None


class HeuristicFilterResult(BaseModel):
    """HeuristicFilterAgent output (expected JSON shape)."""

    email_id: str = Field(..., description="Email identifier")
    status: FilterStatus = Field(
        ...,
        description="protected | candidate_for_deletion | needs_ai",
    )
    matched_rules: list[str] = Field(
        default_factory=list,
        description="Rules that triggered PROTECTED (or candidate match)",
    )

    def model_dump_json_serializable(self) -> dict:
        """Dict for JSON with status as a string."""
        return {
            "email_id": self.email_id,
            "status": self.status.value,
            "matched_rules": self.matched_rules,
        }
